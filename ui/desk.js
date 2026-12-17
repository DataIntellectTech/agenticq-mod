/* The call board. No model-generated expressions run here. */
const Desk = (() => {
  const ohlc = ["open","high","low","close"];
  const finite = x => x != null && x !== "" && Number.isFinite(Number(x));
  function mapColumns(s,r) {
    if (s.kind !== "candlestick") return;
    for (const k of [...ohlc,"volume"]) {
      const col = r.columns.find(c => c.toLowerCase() === k);
      if (!(k==="volume" && s.hideVolume) && !s[k] && col) s[k] = col;
    }
    delete s.y;
    delete s.sort;
  }
  function validate(s,r,num) {
    const errors = [], rows = rowsOf(r);
    if (s.kind === "candlestick") {
      const fields = ohlc.map(k=>s[k]);
      if (fields.some(k=>!num.has(k)) || new Set(fields).size !== 4)
        errors.push("Need distinct numeric open, high, low, close. Requery ordered OHLC buckets.");
      if (s.volume && !num.has(s.volume)) errors.push("Volume must be numeric");
      if (rows.length < 2 || s.limit === 1 || new Set(rows.map(v=>v[s.x])).size !== rows.length)
        errors.push("Need at least two distinct buckets, one row per timestamp for one instrument");
      if (rows.some(v => v[s.x]==null || fields.some(k=>!finite(v[k])) ||
          +v[s.low]>Math.min(v[s.open],v[s.close]) || +v[s.high]<Math.max(v[s.open],v[s.close])))
        errors.push("Missing or inconsistent OHLC values");
    }
    if (s.kind==="boxplot" && s.x && new Set(rows.map(v=>v[s.x])).size===rows.length)
      errors.push("Boxplot needs repeated groups. Omit x for one distribution.");
    if (s.kind === "heatmap" && !s.series) errors.push("Heatmap needs series");
    if (s.kind === "scatter" && (!num.has(s.x) || (s.size && !num.has(s.size)) || (s.label && !r.columns.includes(s.label)))) errors.push("Check scatter x, size and label columns");
    const limits = {bar:[1,5],hbar:[1,3],line:[1,6],area:[1,6],combo:[2,2],dumbbell:[2,2],radar:[3,8]};
    if (s.kind in CHART_KINDS && s.kind !== "candlestick") {
      const [lo,hi] = limits[s.kind] || [1,1], n = s.y?.length || 0;
      if (n<lo || n>hi) errors.push("Expected "+lo+" to "+hi+" y columns");
    }
    if ((s.kind==="histogram" && rows.length<10)||(s.kind==="boxplot" && rows.length<5)) errors.push("Too few observations");
    return errors;
  }

  function indicator(values,kind,n,deviations=2) {
    const ema = (xs,p) => {
      let last;
      return xs.map(x => last = last == null ? x : last + 2*(x-last)/(p+1));
    };
    const rolling = fn => values.map((_,i)=>i+1<n ? null : fn(values.slice(i+1-n,i+1)));
    const mean = a => a.reduce((s,x)=>s+x,0)/a.length;
    if (kind==="EMA") return {EMA:ema(values,n)};
    if (kind==="MACD") {
      const slow = ema(values,26), line = ema(values,12).map((x,i)=>x-slow[i]);
      const Signal=ema(line,9);
      return {MACD:line,Signal,Histogram:line.map((x,i)=>x-Signal[i])};
    }
    if (kind==="RSI") {
      let gain=0,loss=0;
      return {RSI:values.map((x,i)=>{
        if (!i) return null;
        const d=x-values[i-1], factor=i<=n?1:(n-1)/n;
        gain=gain*factor+Math.max(d,0)/n;
        loss=loss*factor+Math.max(-d,0)/n;
        return i<n?null:gain+loss===0?50:100*gain/(gain+loss);
      })};
    }
    const SMA=rolling(mean);
    if (kind==="SMA") return {SMA};
    if (kind!=="Bollinger") throw Error("Unknown indicator");
    const band = sign=>rolling(a=>{
      const m=mean(a);
      return m+sign*deviations*Math.sqrt(mean(a.map(x=>(x-m)**2)));
    });
    return {SMA,Upper:band(1),Lower:band(-1)};
  }

  const axis = opt => [].concat(opt.xAxis || [])[0]?.data || [];
  function index(xs,key) {
    const exact=xs.findIndex(x=>String(x)===String(key));
    if (exact>=0) return exact;
    const hits=xs.map((x,i)=>String(x).startsWith(String(key))?i:-1).filter(i=>i>=0);
    if (hits.length!==1) throw Error("Choose a unique axis value for "+key+" between "+xs[0]+" and "+xs.at(-1));
    return hits[0];
  }
  function decorate(opt,s,res) {
    decorateLayers(opt,s,res);
    Workspace.arrange(opt,s,res);
  }
  function decorateLayers(opt,s,res) {
    if (!s.layers?.length && !s.window) return;
    const xs=axis(opt), main=opt.series[0], rows=rowsOf(res);
    if (!xs.length || !["bar","line","area","candlestick","combo"].includes(s.kind)) throw Error("Use a time or category chart");
    const pos=k=>index(xs,k);
    if (s.window) opt.dataZoom=[{type:"inside", xAxisIndex:[].concat(opt.xAxis).map((_,i)=>i),
      startValue:pos(s.window[0]),endValue:pos(s.window[1]),filterMode:"none"}];
    for (const a of s.layers || []) {
      const name=String(a.label || a.action).slice(0,80);
      if (a.action==="indicator") {
        const col=a.column || s.close || s.y?.[0], n=Math.trunc(a.period || (a.indicator==="Bollinger"?20:14));
        if (rows.length!==xs.length || rows.some((r,i)=>!finite(r[col]) || String(xLabel(r[s.x]))!==String(xs[i]) && String(r[s.x])!==String(xs[i])))
          throw Error("Need one ordered numeric "+col+" per plotted bucket. Ask the analyst.");
        if (n<2 || n>2000 || (!["column","VWAP","MACD"].includes(a.indicator) && n>rows.length-(a.indicator==="RSI"?1:0))) throw Error("Check period and history length");
        const values=rows.map(r=>+r[col]);
        let lines;
        if (a.indicator==="VWAP") {
          const weight=a.weight || s.volume, anchor=a.start?pos(a.start):0;
          if (!a.column || (s.kind==="candlestick" && ohlc.some(k=>s[k]===col)) ||
              rows.some(r=>!finite(r[weight]) || +r[weight]<0))
            throw Error("Request exact per-bucket VWAP plus volume, or individual trades");
          let total=0, size=0;
          lines={VWAP:values.map((v,i)=>{
            if (i<anchor) return null;
            const w=+rows[i][weight];
            size+=w; total+=v*w;
            return size?total/size:null;
          })};
        } else lines=a.indicator==="column"?{[col]:values}:indicator(values,a.indicator,n,a.deviations);
        const separate=["RSI","MACD"].includes(a.indicator);
        if(separate&&!["line","area","candlestick"].includes(s.kind))throw Error("Use a time series for oscillators");
        if(a.indicator==="Bollinger"){
          const {Upper,Lower}=lines;
          opt.series.push({type:"custom",silent:true,clip:true,helper:true,tooltip:{show:false},
            data:Upper.map((x,i)=>[i,x,Lower[i]]),encode:{x:0,y:[1,2]},
            renderItem:({dataIndex:i},api)=>{
              if(!i||Upper[i-1]==null)return;
              return {type:"polygon",shape:{points:[api.coord([i-1,Upper[i-1]]),api.coord([i,Upper[i]]),
                api.coord([i,Lower[i]]),api.coord([i-1,Lower[i-1]])]},style:{fill:"#469bdb",opacity:(s.opacity??1)*.16}};
            }});
        }
        for (const [key,data] of Object.entries(lines)) opt.series.push({
          type:key==="Histogram"?"bar":"line",showSymbol:false,data,pane:separate?a.indicator:null,
          lineStyle:{opacity:s.opacity??.92},itemStyle:{opacity:s.opacity??.92},
          name:key+(a.indicator==="column"?"":" · local "+(a.indicator==="MACD"?"12/26/9":a.indicator==="VWAP"?(a.start||"session"):n))});
        continue;
      }
      if (a.action==="range") {
        main.markArea ||= {data:[]};
        main.markArea.data.push([{name,xAxis:pos(a.start)},{xAxis:pos(a.end)}]);
      } else if (["point","peak","trough"].includes(a.action)) {
        main.markPoint ||= {data:[]};
        const i=a.action==="point"?pos(a.start):0;
        const y=a.value ?? rows[i]?.[s.close || s.y?.[0]];
        if (a.action==="point" && !finite(y)) throw Error("Give a price");
        main.markPoint.data.push(a.action==="point"?{name,coord:[i,+y],value:name}:
          {name,type:a.action==="peak"?"max":"min",...(s.kind==="candlestick"?{valueDim:a.action==="peak"?"highest":"lowest"}:{})});
      } else {
        main.markLine ||= {data:[]};
        if (a.action!=="vertical" && !finite(a.value)) throw Error("Give a level");
        if (a.action==="trend" && !finite(a.end_value)) throw Error("Give an end level");
        main.markLine.data.push(a.action==="trend"?[{name,coord:[pos(a.start),a.value]},{coord:[pos(a.end),a.end_value]}]:
          a.action==="vertical"?{name,xAxis:pos(a.start)}:{name,yAxis:a.value});
      }
    }
  }

  let selected=null, linked=false, mode="important", history=[], future=[], notes=[], replay=null, epoch=0;
  const views=()=>[...board.views.values()];
  function bind(inst,spec) {
    Workspace.bind(inst,spec);
    inst.on("click",p=>{
      const v=views().find(v=>v.spec===spec);
      if (!v) return;
      focusTile(v.id);
      selected={view:v.id,result:spec.result,start:p.name,series:p.seriesName};
      callStep("Selected "+v.id+" · "+p.name);
      inst.dispatchAction({type:"showTip",seriesIndex:p.seriesIndex,dataIndex:p.dataIndex});
    });
  }
  const snapshot=()=>structuredClone({specs:views().map(v=>v.spec),ids:views().map(v=>v.id),
    layout:Stage.history(),focus:board.current});
  function record() {
    stop();
    history.push(snapshot());
    if (history.length>30) history.shift();
    future=[];
  }
  function restore({specs,layout,ids,focus}) {
    // Reuse unchanged tiles on undo, including live charts beside edited notes.
    const keep=new Set(ids?.filter((id,i)=>
      JSON.stringify(board.views.get(id)?.spec)===JSON.stringify(specs[i])));
    for (const [i,s] of specs.entries()) {
      if (keep.has(ids?.[i])) continue;
      const made=makeView(s);
      if (made.error) throw Error(made.error);
    }
    stop();
    if (!ids) closeBoard();
    else for (const v of views()) if (!keep.has(v.id)) closeTile(v.id,true);
    for (const [i,s] of specs.entries()) {
      const id=ids?.[i];
      if (!keep.has(id)) showView(s,"add",null,id);
    }
    if (ids) Stage.reorder(ids);
    Stage.restore(layout);
    if (ids) focusTile(focus);
    return {board:boardList(),layout:Stage.geometry()};
  }
  function stop(restoreChart=true) {
    clearInterval(replay?.timer);
    for (const v of replay?.vs || []) if (restoreChart && v.inst && !v.inst.isDisposed()) {
      v.inst.dispatchAction({type:"hideTip"});
      const made=makeView(v.spec);
      if (made.opt) v.inst.setOption(made.opt,true);
    }
    replay=null;
  }
  function playback(a,vs) {
    if (a.action==="stop") { stop(); return {stopped:true}; }
    if (a.action==="pause") {
      if (!replay) throw Error("No replay");
      clearInterval(replay.timer);
      return {paused:replay.i};
    }
    if (!replay || a.action==="play") {
      stop();
      const xs=axis(vs[0].inst.getOption());
      if (!xs.length || vs.some(v=>JSON.stringify(axis(v.inst.getOption()))!==JSON.stringify(xs))) throw Error("Replay needs matching time axes");
      if (vs.some(v=>live.has(v.id))) throw Error("Stop live updates before replay");
      if (a.column && !vs[0].res.columns.includes(a.column)) throw Error("Choose a replay column");
      if (vs.some(v=>!["line","area","candlestick","bar","combo"].includes(v.spec.kind))) throw Error("Replay needs ordered time charts");
      replay={vs,xs,i:a.start?index(xs,a.start):0,rule:a,
        end:a.end?index(xs,a.end):xs.length-1,
        series:vs.map(v=>v.inst.getOption().series.map(s=>s.data))};
    }
    const r=replay;
    clearInterval(r.timer);
    const draw=()=>{
      if (r.vs.some(v=>!board.views.has(v.id)||v.inst?.isDisposed())) return stop();
      r.vs.forEach((v,j)=>{
        v.inst.setOption({animation:false,series:r.series[j].map(data=>({data:data.slice(0,r.i+1)}))});
        v.inst.dispatchAction({type:"showTip",seriesIndex:0,dataIndex:r.i});
      });
      const row=rowsOf(r.vs[0].res)[r.i], rule=r.rule, val=row?.[rule.column];
      if (finite(val) && (val>rule.above || val<rule.below)) {
        clearInterval(r.timer);
        tellLive("Replay paused at "+r.xs[r.i]+" on "+rule.column);
      }
    };
    if (a.action==="seek") r.i=index(r.xs,a.start);
    if (a.action==="rewind" || a.action==="step") r.i=Math.min(r.xs.length-1,Math.max(0,r.i+(a.action==="step"?1:-1)*Math.max(1,Math.floor(a.period||1))));
    if (["play","resume"].includes(a.action)) {
      const speed=Math.max(.1,Math.min(50,a.speed||r.rule.speed||1));
      r.timer=setInterval(()=>{
        if (r.i>=r.end) return clearInterval(r.timer);
        r.i++;
        draw();
      },1000/speed);
    }
    draw();
    return {at:r.xs[r.i],units:"buckets per second"};
  }

  async function api(data) {
    const res=await fetch("/api/desk",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
    const out=await res.json();
    if (!res.ok || out.error) throw Error(out.error || "Desk unavailable");
    return out;
  }
  // each view on the board as it can be run again: its query (from its receipt), its chart, the question
  // it answered, its watch, and the rows it had - so whoever opens it can be told when theirs differ
  async function definitions() {
    if (!views().length) throw Error("Show a result first");
    const layout=Stage.snapshot(), link=linked;
    const items=await Promise.all(views().map(async v=>{
      const spec=structuredClone(v.spec);
      if (spec.kind==="text") return {spec};
      const lv=live.get(v.id);
      const finding=spec.finding;
      delete spec.finding;
      const item={spec,...(finding?{finding}:{}),watch:lv?.settings,monitor:lv?.mid,question:call.results.get(spec.result)?.question,
        rows:Number.isInteger(v.res?.rows)?v.res.rows:undefined};
      const query=(await qApi("receipt",{id:v.rid})).receipt?.query;
      if (!query) throw Error("No reusable query on "+v.id);
      return {...item,query};
    }));
    return {board:items,layout,linked:link};
  }
  async function save(a) {
    const defs=await definitions();
    if (!confirm("Save queries, layout, text and watch settings on the server as "+a.name+"? This replaces that name.")) return {cancelled:true};
    return api({action:"save",name:a.name,...defs});
  }
  async function load(a) {
    const token=epoch, def=await api(a);
    if (token!==epoch) return {cancelled:true};
    if (call.on && !$("callBar").classList.contains("hidden")) $("callExpandBtn").click();
    const loaded=[], differs=[];
    try {
      for (const item of def.board) {
        if (item.spec.kind==="text") {
          loaded.push({kind:"text",title:item.spec.title,text:item.spec.text});
          continue;
        }
        await ensureSession();
        let res=await qApi("query",{query:item.query});
        if (item.finding && res.status==="ok" && res.receipt?.id) {
          const fresh=await Findings.rebuild(res.receipt.id,item.finding);
          res=fresh.chart;
          item.spec={...item.spec,finding:fresh.recipe,caption:Findings.headline(fresh)};
          if(def.from) item.spec.title=fresh.recipe.metric+" / Your scope";
          differs.push("Finding recalculated from your current access.");
        }
        if (epoch!==token || res.status!=="ok" || !res.receipt?.id) throw Error(res.reason || "Could not refresh board");
        const result="R"+(++call.resultN);
        call.results.set(result,{rid:res.receipt.id,res,question:item.question||item.spec.title});
        // a board from a colleague: the same query, run as you - your policy may show you other rows
        if (def.from && Number.isInteger(item.rows) && Number.isInteger(res.rows) && item.rows!==res.rows)
          differs.push(`${item.spec.title||item.question||"A view"}: ${def.from} saw ${item.rows.toLocaleString()} rows, you see ${res.rows.toLocaleString()}`);
        loaded.push({...item.spec,result});
      }
      record();
      // A four-chart board from before saved layouts has a sensible comparison grid.
      const fallback=loaded.length===4 ? {columns:2,sizes:loaded.map(()=>"standard")} : null;
      restore({specs:loaded,layout:def.layout || fallback});
    } catch(e) {
      if (token===epoch) for (const s of loaded) if (s.result) call.results.delete(s.result);
      throw e;
    }
    linked=def.linked;
    const warnings=[];
    for (const [i,v] of views().entries()) {
      if (v.spec.kind==="text") continue;
      keepReceipt(v.rid);
      if (def.board[i].watch && token===epoch) {
        // a monitor keeps running after a hang-up: the board's own, if it is still there, is
        // reattached - starting another would run the same query twice, and again on every load
        const r=attachMonitor(v,def.board[i]) || await startLive({...def.board[i].watch,view:v.id});
        if (r.error) warnings.push(r.error);
      }
    }
    return {board:boardList(),layout:Stage.geometry(),questions:def.board.map(b=>b.question),warnings,differs,
      ...(def.from?{from:def.from,note:def.note,name:def.name}:{})};
  }

  /* A board handed to a colleague: the definitions, never the data. Opened, each query runs again as
     them, under their own policy and with their own receipts - so nothing they may not see reaches
     them, as it would on a shared screen. Monitors are not passed on. */
  async function share(a) {
    const to=String(a.to||"").trim();
    if (!to) throw Error("Who to? Give their login");
    if (to===state.user) throw Error("Send it to someone else");
    const saved=!views().length || a.saved;
    if (saved && !a.name) throw Error("Show charts first, or name a saved board");
    const n=saved?"the saved board "+a.name:views().length+(views().length===1?" view":" views");
    if (!confirm(`Send ${n} to ${to}?\n\nThey get the layout, queries, chart settings, questions and all written text, including figures in notes and comparison labels. Bound findings are recalculated for them. `+
      `Each query runs again as them, under their own permissions, so they may see different rows.`)) return {cancelled:true};
    const req={action:"share",to,note:a.note||"",name:a.name||boardTitle()};
    if (!saved) Object.assign(req,await definitions());
    return api(req);
  }
  function boardTitle() {
    const t=views().map(v=>v.spec.finding?.metric||v.spec.title).filter(Boolean);
    return (t.length?t.slice(0,2).join(" · ")+(t.length>2?" …":""):"Board").slice(0,96);
  }
  // the boards waiting for this login, asked every 20 s while the page is in view; the page is told
  // of new ones (onShared)
  const shares={seen:null,timer:null,on:null,list:[]};
  async function checkShared() {
    if (document.hidden) return shares.list;
    let r;
    try { r=await api({action:"shared"}); } catch { return shares.list; }
    shares.list=r.boards;
    const fresh=shares.seen===null?[]:r.boards.filter(b=>!b.opened && !shares.seen.has(b.id));
    shares.seen=new Set(r.boards.map(b=>b.id));
    shares.on?.(r.boards,fresh);
    return r.boards;
  }
  function watchShared(on) {
    shares.on=on;
    if (shares.timer) return;
    checkShared();
    shares.timer=setInterval(checkShared,20000);
  }
  async function openShared(id) {
    const r=await load({action:"open_shared",id});
    checkShared();
    return r;
  }

  function output(action) {
    const vs=views();
    if (!vs.length && (!notes.length || action==="workbook")) throw Error("Nothing to export");
    if (action==="workbook") {
      const cells=xs=>"<Row>"+xs.map(x=>'<Cell><Data ss:Type="'+(typeof x==="number"?"Number":"String")+'">'+esc(x).replace(/[\x00-\x08\x0B-\x1F]/g,"")+"</Data></Cell>").join("")+"</Row>";
      const sheets=vs.map(v=>{
        if (v.spec.kind==="text") return '<Worksheet ss:Name="'+v.id+'"><Table>'+
          cells(["Note",v.spec.title])+cells([v.spec.text])+"</Table></Worksheet>";
        const cols=v.res.columns;
        return '<Worksheet ss:Name="'+v.id+'"><Table>'+cells(["Receipt",v.rid])+cells(cols)+
          rowsOf(v.res).map(r=>cells(cols.map(c=>r[c]))).join("")+"</Table></Worksheet>";
      });
      downloadText("Investigation.xml",'<?xml version="1.0"?><?mso-application progid="Excel.Sheet"?><Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">'+sheets.join("")+"</Workbook>","application/xml");
    } else {
      const slides=action==="slides";
      const sections=vs.map(v=>"<section><h2>"+esc(v.spec.title||v.id)+"</h2>"+
        (v.spec.kind==="text" ? "<p>"+esc(v.spec.text)+"</p><small>Note</small></section>" :
        (v.inst?'<img alt="Chart" src="'+v.inst.getDataURL({pixelRatio:2,backgroundColor:getComputedStyle($("viewPanel")).backgroundColor})+'">':
          "<pre>"+esc(toCsv(v.res))+"</pre>")+"<p>"+esc(v.spec.caption)+"</p><small>Receipt "+esc(v.rid)+" · Local annotations and overlays are illustrative</small></section>"));
      const summary=notes.map(n=>"<section><h2>"+esc(n.question)+"</h2><p>"+esc(n.answer)+"</p><small>"+esc(n.receipts?.join(", "))+"</small></section>").join("");
      downloadText("Investigation-"+action+".html",'<!doctype html><meta charset="utf-8"><title>Investigation</title><style>body{margin:auto;max-width:1000px;font:18px/1.5 system-ui;color:#153353}section{padding:4%;break-inside:avoid}p,pre{white-space:pre-wrap;overflow-wrap:anywhere}img{width:100%}small{color:#367076}'+
        (slides?"section{min-height:90vh;break-after:page;scroll-snap-align:start}html{scroll-snap-type:y proximity}":"")+"</style><h1>Investigation · "+esc(state.user)+"</h1>"+summary+sections.join(""),"text/html");
    }
    return {downloadRequested:action,layout:action==="workbook"?undefined:vs.map(v=>({view:v.id,issues:Workspace.inspect(v.id).active.health}))};
  }

  const seen=new Set();
  let listeningSince=0;
  let inboxTimer=null;
  async function inbox(announce) {
    const token=epoch;
    const out=await api({action:"inbox"});
    if (epoch!==token) return {};
    for (const j of out.jobs) {
      if (!j.at || seen.has(j.at)) continue;
      seen.add(j.at);
      for (const id of j.receipts||[]) keepReceipt(id,true);
      if (!announce || j.at>=listeningSince) notes.push({question:j.name,answer:j.answer||j.error,receipts:j.receipts});
      if (announce && j.at>=listeningSince && call.on && mode!=="silent") cue("briefing","[completed briefing] "+j.name+": "+(j.answer||j.error));
    }
    return out;
  }
  function listen() {
    listeningSince=Date.now()/1000;
    clearInterval(inboxTimer);
    inboxTimer=setInterval(()=>inbox(true).catch(()=>{}),15000);
  }
  function alert(lv,res,changes) {
    if (mode==="silent" || lv.mutedUntil>Date.now()) return [];
    if (["commentary","briefing"].includes(mode) && !changes.length) {
      const latest=[...standing(lv.w,res).vals].at(-1);
      if (latest) return [lv.w.col+" "+latest[0]+" "+latest[1]];
    }
    if (changes.length && mode==="analyst" && !lv.investigating) {
      lv.investigating=true;
      api({action:"background",name:lv.id+" "+Date.now(),question:"Investigate this change against the previous period: "+changes.join("; ")+". Original request: "+(call.results.get(board.views.get(lv.id)?.spec.result)?.question||"")})
        .catch(()=>toast("Investigation unavailable")).finally(()=>{lv.investigating=false;});
    }
    return changes;
  }
  async function run(a) {
    const op=a.action;
    if (replay && ["undo","redo","load","clear"].includes(op)) stop();
    if (op==="share") return share(a);
    if (op==="shared") return checkShared().then(b=>({boards:b.map(x=>({from:x.from,name:x.name,note:x.note,views:x.views,opened:x.opened,id:x.id}))}));
    if (op==="open_shared") {
      const b=a.id?{id:a.id}:shares.list.find(x=>x.name===a.name)||shares.list.find(x=>!x.opened);
      if (!b) throw Error("Nothing shared with you to open");
      return openShared(b.id);
    }
    if (op==="mode") {
      if (a.mode==="analyst" && !confirm("Automatically run an analyst turn when a watch triggers? This uses the configured model.")) return {cancelled:true};
      if (!a.mode) throw Error("Choose a mode");
      mode=a.mode;
      return {mode};
    }
    if (op==="inbox") return inbox(false);
    if (op==="schedule" || op==="background") {
      if (op==="schedule" && !(a.every_minutes>=5 && a.every_minutes<=1440)) throw Error("Choose 5 to 1440 minutes");
      if (!a.question) throw Error("Give a question");
      if (op==="schedule" && !confirm("Run "+a.question+" now and every "+a.every_minutes+" minutes for up to 24 hours, even after hanging up?")) return {cancelled:true};
      return api({...a,name:a.name||"Analysis "+Date.now()});
    }
    if (op==="cancel_schedule" || op==="list") return api(a);
    if (op==="delete") return confirm("Delete saved dashboard "+a.name+"?")?api(a):{cancelled:true};
    if (op==="load") return load({action:"load",name:a.name});
    if (op==="save" || op==="bookmark") {
      if (!a.name?.trim()) throw Error("Give this board a name");
      return save(a);
    }
    if (["slides","workbook","report"].includes(op)) return output(op);
    if (op==="link" || op==="unlink") return {linked:linked=op==="link"};
    if (op==="undo" || op==="redo") {
      const [from,to]=op==="undo"?[history,future]:[future,history];
      if (!from.length) throw Error("No more history");
      const before=snapshot(), result=restore(from.at(-1));
      from.pop(); to.push(before);
      return result;
    }
    const v=board.views.get(a.view==="all"?board.current:a.view||board.current);
    if (!v) throw Error("Choose a view");
    if (op==="inspect" && v.spec.kind==="text") return {view:v.id,...v.spec,board:boardList()};
    if (op==="inspect") return {view:v.id,selection:selected?.view===v.id && selected.result===v.spec.result?selected:null,
      question:call.results.get(v.spec.result)?.question,columns:v.res.columns,board:boardList()};
    if (op==="acknowledge") {
      const lv=live.get(v.id);
      if (!lv) throw Error("Not live");
      lv.mutedUntil=Date.now()+60000;
      return {quietSeconds:60};
    }
    const navigation=["zoom","reset","play","pause","resume","step","rewind","seek","stop"].includes(op);
    const vs=a.view==="all" || (linked && navigation)?views().filter(x=>x.inst):[v];
    if (!vs.length || vs.some(t=>!t.inst)) throw Error("Choose a chart");
    if (navigation && !["zoom","reset"].includes(op)) return playback(a,vs);
    stop();
    const specs=vs.map(t=>{
      const s=structuredClone(t.spec);
      if (op==="clear") s.layers=[];
      else if (op==="zoom") s.window=[a.start,a.end];
      else if (op==="reset") s.window=null;
      else {
        if (op==="point" && !a.start && selected?.view===t.id) a.start=selected.start;
        s.layers=[...(s.layers||[]),a];
      }
      const check=makeView(s);
      if (check.error) throw Error(check.error);
      return s;
    });
    record();
    vs.forEach((t,i)=>changeView(specs[i],t.id));
    return {updated:vs.map(t=>t.id)};
  }
  function finish(keepBoard=false) {
    epoch++; stop(keepBoard); clearInterval(inboxTimer);
    if (!keepBoard) linked=false;
    mode="important"; selected=null;
    history=[]; future=[]; notes=[]; seen.clear();
  }
  return {run,listen,finish,record,bind,decorate,validate,mapColumns,indicator,alert,share,watchShared,checkShared,openShared,request:api,
    note:({question,answer,receipts})=>notes.push({question,answer,receipts})};
})();

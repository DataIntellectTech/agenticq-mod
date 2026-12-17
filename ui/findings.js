// One investigation surface for chat, the board and realtime tools.
// The browser sends a receipt reference and a calculation, never observations.
const Findings = (() => {
  let sources=[], source, current, page="challenge", title="", previous, sequence=0;
  let saved=[], started=false, busy=false, seen=new Map();
  const visible=()=>!$("room").classList.contains("hidden");
  const fmt=n=>n==null?"Unavailable":n.toLocaleString(undefined,{maximumSignificantDigits:5});
  const when=t=>new Date(t*1000).toLocaleString();
  const opt=(value,label,active)=>`<option value="${esc(value)}" ${active?"selected":""}>${esc(label)}</option>`;
  const button=(action,label,main=false)=>`<button type="button" class="btn ${main?"btn-primary":"btn-ghost"}" data-room="${action}">${label}</button>`;
  const select=(key,label,values,value,empty="None")=>`<label>${label}<select name="${key}">${empty?opt("",empty,!value):""}${values.map(x=>opt(x,x,x===value)).join("")}</select></label>`;
  const input=(key,label,value,type="text")=>`<label>${label}<input name="${key}" type="${type}" ${type==="number"?'step="any"':'maxlength="100"'} value="${esc(value)}"></label>`;
  const names={challenge:"Challenge",scenario:"What if",replay:"Replay",journal:"Investigation"};
  const failure=e=>{ $("rmError").textContent=e.message||String(e);
    $("rmError").scrollIntoView({block:"nearest"}); };
  function headline(r) {
    const q=r.recipe, o=r.observed;
    if(o.state==="insufficient")return "Insufficient comparable observations";
    return (q.left||q.metric)+" "+({above:">",below:"<",equal:"="}[o.state])+" "+(q.right||fmt(q.threshold))+
      "  \u00b7  "+fmt(o.a)+" vs "+fmt(o.b);
  }
  async function api(d) {
    const res=await fetch("/api/findings",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(d)});
    const out=await res.json();
    if(!res.ok || out.error)throw Error(out.error||"Investigation unavailable");
    return out;
  }
  async function rebuild(receipt,recipe) {
    return api({action:"run",session:await ensureSession(),receipt,recipe,chart:true});
  }
  function start() {
    $("roomBoard").onclick=()=>open();
    $("roomOpen").onclick=()=>open();
    $("rmClose").onclick=close;
    $("rmSource").onchange=e=>choose(Number(e.target.value));
    $("rmSaved").onchange=e=>{ if(e.target.value)load(e.target.value); };
    $("room").addEventListener("click",e=>{
      const b=e.target.closest("[data-room]");
      if(b && !busy)act(b.dataset.room).catch(failure);
    });
    $("room").addEventListener("keydown",e=>{if(e.key==="Escape"){e.stopPropagation();close();}});
    $("room").addEventListener("submit",e=>{
      e.preventDefault();
      if(!busy)act(e.target.dataset.submit).catch(failure);
    });
    $("room").addEventListener("input",e=>{
      if(e.target.id==="rmTick")$("rmAt").textContent=current.ticks[e.target.value];
    });
    $("findingList").onclick=e=>{
      const b=e.target.closest("[data-fid]");
      if(b){open(null,"",true);load(b.dataset.fid);}
    };
  }
  function listen() {
    if(started)return;
    started=true;
    refresh();
    setInterval(()=>{if(!document.hidden)refresh();},30000);
  }
  async function refresh() {
    try {
      const {items}=await api({action:"list"});
      if(!Array.isArray(items))throw Error("Refresh to load your saved investigations.");
      saved=items;
      for(const f of items){
        if(f.changed && seen.has(f.id) && seen.get(f.id)!==f.changed){
          toast(f.paused?"Finding paused. Check access.":"A finding changed. Open Investigations.");
          if(call.on)cue("update","[desk] A watched finding needs review. Offer to open the investigation.");
        }
        seen.set(f.id,f.changed);
      }
      $("findingList").innerHTML=items.slice(0,5).map(f=>`<button type="button" class="rm-item" data-fid="${esc(f.id)}">
        <span>${esc(f.title)}</span><small>${f.paused?"Paused":f.changed?"Changed":f.watch?"Watching":"Saved"}</small></button>`).join("")||
        '<div class="desk-note">Challenge an answer or chart and save the finding here.</div>';
      library();
    } catch(e) { if(visible())failure(e); }
  }
  function library() {
    $("rmSaved").innerHTML=opt("","Open a finding",true)+saved.map(f=>opt(f.id,f.title+(f.paused?" / paused":f.watch?" / watching":""),current?.finding?.id===f.id)).join("");
  }
  function close() {
    if(!visible())return;
    sequence++;busy=false;current=null;source=null;sources=[];
    $("room").classList.add("hidden");
    $("rmReport").replaceChildren();
    if(previous?.isConnected)previous.focus({preventScroll:true});
  }
  function open(results,question="",defer=false) {
    if(!visible())previous=document.activeElement;
    $("rmScroll").scrollTop=0;
    sequence++;current=null;busy=false;source=null;title=question.slice(0,100);
    if(call.on && !$("callBar").classList.contains("hidden"))$("callExpandBtn").click();
    if(isMobile())closeMobileSidebar();
    $("room").classList.remove("hidden");
    $("rmClose").focus({preventScroll:true});
    $("rmError").textContent="";$("rmStatus").textContent="";
    const views=[...board.views.values()].filter(v=>v.rid);
    views.sort((a,b)=>Number(b.id===board.current)-Number(a.id===board.current));
    sources=results?[]:views.map(v=>({rid:v.rid,res:v.res,view:v.id,spec:v.spec}));
    for(const [rid,res] of (results||state.turnResults))if(!sources.some(s=>s.rid===rid))sources.push({rid,res});
    $("rmSource").innerHTML=opt("-1","Choose a result",false)+sources.map((x,i)=>opt(String(i),
      (x.view?x.view+" / ":"")+(x.spec?.title||x.res.columns.join(", ")).slice(0,62),i===0)).join("");
    $("rmReport").innerHTML='<div class="rm-empty"><h2>What would change your mind?</h2>Choose a saved finding or use Challenge on a chart or answer with a receipt.</div>';
    library();refresh();
    if(!defer && sources.length)choose(0);
    else if(!defer && saved.length)load(saved[0].id);
  }
  function infer(s) {
    if(s.spec?.finding)return s.spec.finding;
    const rows=rowsOf(s.res), cols=s.res.columns||[];
    const nums=cols.filter(k=>rows.some(x=>typeof x[k]==="number"));
    const time=cols.find(k=>/^(time|timestamp|date|bucket|ts)$/i.test(k)&&typeof rows[0]?.[k]==="string");
    const group=[s.spec?.series,s.spec?.x,...cols].find(k=>k && k!==time && !nums.includes(k) &&
      typeof rows[0]?.[k]==="string" && new Set(rows.map(r=>r[k])).size>1);
    return {metric:s.spec?.y?.find?.(k=>nums.includes(k))||s.spec?.close||nums[0],group,time,method:time&&!group?"latest":"mean"};
  }
  function choose(i) {
    sequence++;busy=false;$("rmStatus").textContent="";
    if(!sources[i]){current=source=null;$("rmReport").replaceChildren();return;}
    current=null;source=sources[i];page="challenge";
    const cfg=infer(source);
    if(!cfg.metric){$("rmReport").innerHTML='<div class="rm-empty">Choose a table with a numeric measure.</div>';return;}
    run({recipe:cfg}).catch(e=>{
      if(source!==sources[i]||current)return;
      failure(e);
      current={recipe:{metric:cfg.metric,method:"mean",threshold:0},groups:[],columns:source.res.columns};
      $("rmReport").innerHTML=fields(current);
      $("rmReport").firstElementChild.open=true;
    });
  }
  function load(id) {
    current=null;source=null;page="journal";title="";
    $("rmSource").value="-1";
    run({id}).catch(async e=>{
      const token=sequence;
      failure(e);
      try{
        const finding=await api({action:"details",id});
        if(sequence!==token)return;
        current={finding};
        render();
      }catch(err){if(sequence===token)failure(err);}
    });
  }
  async function run(args={}) {
    const token=++sequence;
    const req={action:"run",...args};
    if(!req.id && current?.finding)req.id=current.finding.id;
    if(!req.recipe && !req.id)req.recipe=current?.recipe;
    busy=true;$("rmError").textContent="";
    $("rmStatus").textContent=req.action==="counter"?"Investigating alternatives...":"Checking with QSP...";
    if(!current)$("rmReport").replaceChildren();
    try{
      if(!req.id) {
        if(!source)throw Error("Choose a result or saved finding.");
        req.receipt=source.rid;req.session=await ensureSession();
        if(token!==sequence)return;
      }
      const r=await api(req);
      if(token!==sequence)return;
      current=r;
      if(call.on){
        keepReceipt(r.receipt);
        for(const rid of r.counter?.receipts||[])keepReceipt(rid);
      }
      if(r.finding)title=r.finding.title;
      render();
      if(req.action==="save")refresh();
      if(r.scenario||r.cutoff||req.action==="save")$("rmReport").querySelector(".rm-pairs").scrollIntoView({block:"nearest"});
      return r;
    } finally {
      if(token===sequence){busy=false;$("rmStatus").textContent="";}
    }
  }
  function fields(r) {
    const c=r.recipe, cols=r.columns;
    return `<details class="rm-config"><summary>${esc(c.metric)} &middot; ${esc(c.method)}${c.group?" by "+esc(c.group):""} &nbsp; / &nbsp; Edit comparison</summary>
      <form data-submit="configure"><div class="rm-fields">
      ${select("metric","Measure",cols,c.metric,"")}
      ${select("method","Calculation",["mean","sum","weighted","latest"],c.method,"")}
      ${select("weight","Weight",cols,c.weight)}
      ${select("group","Group by",cols,c.group)}
      ${select("left","First group",r.groups,c.left,"Automatic")}
      ${select("right","Compare with",r.groups,c.right,"Threshold")}
      ${input("threshold","Threshold",c.threshold,"number")}
      ${select("stratum","Match within",cols,c.stratum)}
      ${select("time","Event time",cols,c.time)}
      ${select("known","Available at",cols,c.known)}
      </div><div class="rm-line">${button("configure","Recalculate",true)}<small>Changing groups selects the first two labels. Save edits as a new finding.</small></div></form></details>`;
  }
  function pair(o,c,label,max) {
    return `<div class="rm-pair"><strong>${esc(label)}</strong>${[o.a,o.b].map((v,i)=>`<div class="rm-value">
      <div><span>${esc(i?(c.right||"Threshold"):(c.left||c.metric))}</span><b>${esc(fmt(v))}</b></div>
      <div class="rm-track"><div style="width:${Math.abs(v||0)*100/max}%"></div></div></div>`).join("")}
      <small>${o.delta==null?"Insufficient evidence":"Difference "+fmt(o.delta)+" &middot; bar lengths show magnitude"}</small></div>`;
  }
  function table(rows) {
    return `<table><thead><tr><th>Test</th><th>First</th><th>Reference</th><th>Result</th></tr></thead><tbody>${rows.map(t=>
      `<tr><td>${esc(t.name)}</td><td>${fmt(t.a)}</td><td>${fmt(t.b)}</td><td class="${t.changed?"rm-warn":""}">${t.changed?"Changed / ":""}${esc(t.state)}</td></tr>`).join("")}</tbody></table>`;
  }
  function challenge(r) {
    const tests=[...r.tests].sort((a,b)=>Number(b.changed)-Number(a.changed));
    const changed=tests.filter(t=>t.changed).length;
    const review=r.counter;
    return `<div class="rm-line"><h3>${changed?changed+" comparisons changed direction or tied":"Sensitivity checks"}</h3>
      ${button("counter","Ask for counterevidence")}</div>
      <small>Check units and sample sizes before drawing conclusions. Independent review runs the configured analyst.${r.finding?"":" Save first to keep a link in your investigation."}</small>
      ${review?`<div class="rm-review"><b>Independent review</b><p>${esc(review.answer)}</p>
        ${review.receipts.map(sourceLink).join(" ")} <small>${esc(JSON.stringify(review.check?.summary||"Check unavailable"))}</small></div>`:""}
      ${table(tests)}${r.strata.length?"<h3>Within "+esc(r.recipe.stratum)+"</h3>"+table(r.strata):
        '<small>Select a matching column in Edit comparison to test for differences in group mix.</small>'}`;
  }
  function scenario(r) {
    return `<h3>Recalculate a hypothetical</h3>
      <form data-submit="simulate" class="rm-tools">
        ${input("change","Change first measure (%)",r.scenario?.change??-10,"number")}
        ${select("exclude","Exclude from both",r.strata.map(s=>s.name),r.scenario?.exclude)}
        ${button("simulate","Compare",true)}</form>
      <small>Other values stay fixed. This is arithmetic, without a model of how others would respond.</small>`;
  }
  function replay(r) {
    if(!r.replay)return '<h3>Replay observations</h3><p>Choose an event time in Edit comparison. Use a source with one row per observation.</p>';
    const c=r.recipe, t=r.replay;
    return `<h3>${c.known?"Availability time":"Event time only"} &middot; through <span id="rmAt">${esc(r.cutoff||r.ticks.at(-1))}</span></h3>
      <input type="range" id="rmTick" aria-label="Replay cutoff" min="0" max="${r.ticks.length-1}" value="${r.cutoff?Math.max(0,r.ticks.indexOf(r.cutoff)):r.ticks.length-1}">
      <small>Only this finding is replayed, using the current policy. Later corrections may be present. Use unaggregated, point-in-time observations.</small>
      <form data-submit="backtest"><div class="rm-fields">
      ${select("direction","Rule",["above","below"],c.direction,"")}
      ${input("threshold","Trigger value",c.threshold,"number")}
      ${input("streak","Consecutive readings",c.streak,"number")}
      ${input("gap","Max gap (s, 0 disables)",c.gap,"number")}
      ${select("second","And also",r.columns,c.second)}
      ${input("second_threshold","Above",c.second_threshold,"number")}
      ${select("event","Outcome flag (0/1)",r.columns,c.event)}
      ${input("horizon","Lead window (hours)",c.horizon,"number")}
      </div><div class="rm-line">${button("backtest","Run through cutoff",true)}${button("present","Return to present")}</div></form>
      <h3>${t.count} triggers${t.hits!=null?" &middot; "+t.hits+" hits &middot; "+t.misses+" missed &middot; "+t.unmatched+" unmatched":""}</h3>
      ${t.meanLeadMinutes!=null?"<p>Average lead "+fmt(t.meanLeadMinutes)+" minutes</p>":""}
      ${t.alerts.map(a=>`<p>${esc(a.at)} &middot; ${esc(a.group)}</p>`).join("")}
      <small>One trigger per consecutive run, separately for each group. Showing the first 30. Unmatched alerts near the cutoff may still be pending.</small>`;
  }
  const sameRecipe=(a,b)=>Object.keys({...a,...b}).every(k=>a[k]===b[k]);
  function journal(r) {
    const f=r.finding;
    if(f && r.recipe && !sameRecipe(r.recipe,f.recipe))return '<h3>Edited comparison</h3><p>Save as a new finding to start a separate investigation. Existing watches still use the saved calculation.</p>';
    if(!f)return '<h3>Keep the investigation</h3><p>Save this finding to track changes, record hypotheses and decisions, and schedule rechecks.</p>';
    const change=f.change;
    const kinds=["assumption","hypothesis","evidence","question","decision"];
    return `${change && f.changed?`<div class="rm-review"><b>Since the previous check</b>
      <p>${esc(change.previous)} to ${esc(change.state)} &middot; ${when(change.at)}</p>
      ${change.new.length?"<p>New challenges &middot; "+esc(change.new.join(", "))+"</p>":""}
      ${change.resolved.length?"<p>Resolved &middot; "+esc(change.resolved.join(", "))+"</p>":""}
      ${f.paused?"":button("ack","Mark reviewed")}</div>`:""}
      <div class="rm-line"><h3>${f.paused?"Watch paused after a failed refresh":f.watch?"Watching every "+f.watch/60+" minutes":"Watch for a change"}</h3>
      <div class="rm-tools">${input("minutes","Minutes",f.watch/60||15,"number")}${button("watch",f.watch?"Update":"Watch",true)}${f.watch?button("stop","Stop"):""}</div></div>
      <small>Rechecks the saved query and flags direction changes and new or resolved counterexamples. Watches persist after hang-up.</small>
      <h3>Investigation log</h3>
      <form data-submit="note" class="rm-tools">${select("kind","Entry",kinds,"hypothesis","")}
      <label>Private note<textarea name="body" maxlength="2000" required rows="2"></textarea></label>${button("note","Add entry")}</form>
      ${kinds.map(k=>{const entries=f.notes.filter(n=>n.kind===k);return entries.length?`<h4>${esc(k)}</h4>${entries.map(n=>`<p>${esc(n.body)} <small>${when(n.at)}</small></p>`).join("")}`:"";}).join("")}
      <h3>Evidence history</h3>
      ${[...f.history].reverse().map(e=>`<p>${esc(e.previous?e.previous+" to ":"")}${esc(e.state)} &middot; ${esc(e.objections.join(", ")||"No direction changes")} &middot; ${sourceLink(e.receipt)} <small>${when(e.at)}</small></p>`).join("")}
      ${f.reviews.map((e,i)=>`<p>${button("review-"+i,"Read review")} ${e.receipts.map(sourceLink).join(" ")} <small>${when(e.at)}</small></p><p id="rmReview${i}"></p>`).join("")}
      ${button("delete","Delete finding")}`;
  }
  function render() {
    const r=current,c=r.recipe;
    if(!r.observed && r.finding){
      library();
      $("rmReport").innerHTML='<h2>'+esc(r.finding.title)+'</h2><p>Evidence unavailable. Last saved notes and watch controls</p>'+journal(r);
      return;
    }
    const provisional=r.scenario||r.cutoff;
    const reversal=page==="challenge" && (r.tests.find(t=>t.changed && t.name==="Equal shared strata") ||
      r.tests.find(t=>t.changed && t.name!=="Totals"));
    const other=r.scenario||reversal;
    const scale=Math.max(...[r.observed.a,r.observed.b,other?.a,other?.b].map(v=>Math.abs(v||0)))||1;
    const label=r.scenario?"Hypothetical / "+fmt(r.scenario.change)+"%"+(r.scenario.exclude?" without "+r.scenario.exclude:""):
      reversal?.name==="Equal shared strata"?"Equal weight per shared "+c.stratum:reversal?.name;
    const method=({weighted:"Weighted mean",mean:"Mean",sum:"Total",latest:"Latest value"})[c.method];
    library();
    $("rmReport").innerHTML=`
      <div class="rm-summary"><div><small>${r.cutoff?"Replay through "+esc(r.cutoff):"Current observation"} &middot; ${esc(method)} of ${esc(c.metric)}</small>
      <h2>${esc(headline(r))}</h2>
      <small>${c.right?r.included.join(" / "):r.included[0]} rows compared &middot; ${r.omitted} missing or nonnumeric
      &middot; ${r.signed?"Signed":"Unsigned"} source ${sourceLink(r.receipt)} &middot; ${when(r.at)}</small></div>
      ${provisional?button("present","Use current observations"):button("pin",source?.view?"Bind to "+esc(source.view):"Add to board",true)}</div>
      ${fields(r)}
      <div class="rm-tabs">${Object.entries(names).map(([k,v])=>button(k,v,k===page)).join("")}</div>
      <div class="rm-pairs">${pair(r.observed,c,r.cutoff?"At cutoff":"Observed",scale)}
        ${other?pair(other,c,label,scale):""}</div>
      <div class="rm-panel">${({challenge,scenario,replay,journal})[page](r)}</div>
      ${provisional?"":`<form class="rm-tools rm-save" data-submit="save">
        ${input("title","Finding name",title||c.metric)}${input("measure","Business term",r.finding?.measure||c.metric)}
        ${button("save",r.finding?"Save as new finding":"Save finding",true)}</form>`}`;
  }
  async function pin() {
    if(current?.scenario||current?.cutoff)throw Error("Return to observed data before binding.");
    const target=source?.view;
    if(target && live.has(target))throw Error("Stop live updates before binding this view.");
    const r=await run({chart:true,recipe:current.recipe});
    if(!r)return;
    if(target && (board.views.get(target)?.rid!==source.rid||live.has(target)))throw Error("View changed. Select it again.");
    const result="R"+(++call.resultN),res=r.chart,rid=r.receipt;
    const spec={...(target?board.views.get(target).spec:{kind:"table",title:r.recipe.metric}),
      result,caption:headline(r),finding:r.recipe};
    call.results.set(result,{res,rid,question:title||r.recipe.metric});
    Desk.record();
    const out=showView(spec,target?"replace":"add",target);
    if(out.error){call.results.delete(result);throw Error(out.error);}
    close();
    return {view:out.view,receipt:rid,caption:spec.caption};
  }
  async function update(data) {
    const token=sequence;
    if(current?.recipe && current.finding && !sameRecipe(current.recipe,current.finding.recipe))
      throw Error("Save the edited comparison before changing the investigation.");
    const id=current?.finding?.id;
    if(!id)throw Error("Save or open a finding first.");
    busy=true;
    try{
      const result=await api({...data,id});
      if(token!==sequence)return;
      if(result.deleted)close();
      else{current.finding=result;page="journal";render();}
      await refresh();
      return {id,watch:result.watch,notes:result.notes?.slice(-5)};
    }finally{if(token===sequence)busy=false;}
  }
  async function act(action) {
    $("rmError").textContent="";
    if(Object.hasOwn(names,action)){
      page=action;
      if(current.scenario && page!=="scenario")return run({recipe:current.recipe});
      if(current.cutoff && page!=="replay")return run({recipe:current.recipe});
      render();return;
    }
    if(action.startsWith("review-")){
      const i=Number(action.slice(7)),node=$("rmReview"+i);
      if(node.textContent){node.textContent="";return;}
      const session=current.finding.reviews[i].session;
      if(!session)throw Error("Review session unavailable.");
      const messages=await qApi("messages",{session});
      const answer=messages.findLast(m=>m.role==="assistant" && m.content && !m.tool_calls?.length);
      node.textContent=answer?.content||"Review no longer in chat history.";
      return;
    }
    const form=$("rmReport").querySelector(`form[data-submit="${action}"]`);
    const values=form?Object.fromEntries(new FormData(form)):{};
    if(form)for(const input of form.querySelectorAll('input[type="number"]'))values[input.name]=input.valueAsNumber;
    switch(action){
      case "configure":{
        const c={...current.recipe,...values};
        if(c.group!==current.recipe.group){delete c.left;delete c.right;}
        if(!c.time)delete c.event;
        return run({recipe:c});
      }
      case "simulate":return run({scenario:values,recipe:current.recipe});
      case "backtest":return run({recipe:{...current.recipe,...values},cutoff:current.ticks[$("rmTick").value]});
      case "present":return run({recipe:current.recipe});
      case "save":page="journal";return run({action,...values,recipe:current.recipe});
      case "counter":return run({action,recipe:current.recipe});
      case "pin":return pin();
      case "note":return update({action,...values});
      case "ack":return update({action,changed:current.finding.changed});
      case "watch":case "stop":return update({action:"watch",minutes:action==="stop"?0:$("rmReport").querySelector('[name="minutes"]').valueAsNumber});
      case "delete":if(confirm("Permanently delete this investigation and stop its watch?"))return update({action});
    }
  }
  async function tool(args) {
    const {action,id,view,change,exclude,cutoff,title:label,measure,minutes,kind,body,...options}=args;
    if(action==="close"){close();return {closed:true};}
    if(action==="list")return api({action});
    if(busy)throw Error("A review is already running.");
    if(action==="watch" && minutes===0 && (id||current?.finding)){
      if(!id||id===current?.finding?.id)return update({action,minutes});
      const f=await api({action,id,minutes});
      refresh();
      return {id,watch:f.watch};
    }
    if(!visible()||view||id)open(null,"",true);

    if(id){
      source=null;
      $("rmSource").value="-1";
    }else if(view||!current){
      const idx=view?sources.findIndex(s=>s.view===view):0;
      source=sources[idx];$("rmSource").value=String(idx);
      if(!source)throw Error("Choose a saved finding or show a governed chart first.");
    }
    const cfg={...(current?.recipe||(source?infer(source):{})),...options};
    if(options.group && options.group!==current?.recipe.group && !options.left){delete cfg.left;delete cfg.right;}
    if(id && Object.keys(options).length){
      const savedFinding=await run({id});
      if(!savedFinding)return {cancelled:true};
      Object.assign(cfg,{...savedFinding.recipe,...options});
    }
    if(current?.scenario||current?.cutoff){
      if(["save","counter","pin"].includes(action))throw Error("Open the current comparison before continuing.");
    }
    if(action==="pin" && current?.observed && !Object.keys(options).length)return pin();
    page=({scenario:"scenario",replay:"replay",open:"journal",save:"journal",watch:"journal",note:"journal"})[action]||"challenge";
    const req={...(id?{id}:{}),...(Object.keys(cfg).length?{recipe:cfg}:{})};
    if(action==="save")Object.assign(req,{action,title:label,measure});
    if(action==="counter")req.action=action;
    if(action==="scenario")req.scenario={change,exclude};
    if(action==="replay"){
      if(!cfg.time && !id)throw Error("Choose an event time column for replay.");
      req.cutoff=cutoff;
    }
    const r=await run(req).catch(e=>{failure(e);throw e;});
    if(!r)return {cancelled:true};
    if(action==="pin")return pin();
    if(action==="watch"||action==="note")return update({action,minutes,kind,body});
    return {receipt:r.receipt,recipe:r.recipe,observed:r.observed,included:r.included,
      tests:r.tests.slice().sort((a,b)=>Number(b.changed)-Number(a.changed)).slice(0,12),
      scenario:r.scenario,cutoff:r.cutoff,replay:action==="replay"?r.replay:undefined,counter:r.counter,
      id:r.finding?.id,change:r.finding?.changed?r.finding.change:undefined,watch:r.finding?.watch,notes:r.finding?.notes.slice(-5)};
  }
  return {open,close,listen,start,refresh,headline,rebuild,tool};
})();

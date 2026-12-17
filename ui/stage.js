// Page layout for live and saved boards. Reflow existing nodes to keep chart zoom,
// selections, event bindings and monitor subscriptions intact.
const Stage = (() => {
  const sizes = ["compact", "standard", "large", "wide"];
  const grid = () => $("viewGrid");
  const views = () => [...board.views.values()];
  let dock = "auto", frame, observer, fixed = null, last = null;
  // The board array is in reading order. Save logical tracks, never browser pixels or V ids.
  function snapshot() {
    const all = views();
    return {
      columns: fixed?.columns ?? last?.columns ?? 2,
      grouped: fixed?.grouped ?? true,
      lead: all.indexOf(last?.lead),
      sizes: all.map(size)
    };
  }
  function history() {
    return {...snapshot(), automatic:!fixed, scales:views().map(v=>v.scale), growth:views().map(v=>v.growth)};
  }
  function restore(plan) {
    const all = views();
    fixed = plan && !plan.automatic ? {columns:plan.columns, grouped:plan.grouped, lead:all[plan.lead]} : null;
    all.forEach((v,i) => {
      v.scale = plan?.scales ? plan.scales[i] : plan?.sizes[i];
      v.growth = plan?.growth?.[i];
    });
    layout();
    grid().scrollTo(0,0);
    Workspace.notify();
  }
  function reorder(ids) {
    const ordered = ids.map(id => board.views.get(id));
    board.views.clear();
    for (const v of ordered) {
      board.views.set(v.id,v);
      grid().append(v.el);
    }
  }
  const validSize = value => value === "auto" || sizes.includes(value);
  function arrange(a, remember=true) {
    const all = views(), ids = all.map(v => v.id);
    if (!all.length) throw Error("Add a chart with show_view or a note with write_text first.");
    if (a.columns != null && (!Number.isInteger(a.columns) || a.columns < 1 || a.columns > 4))
      throw Error("Choose 1 to 4 columns. Use 2 for a 2 by 2 grid.");
    if (a.order != null && (!Array.isArray(a.order) || new Set(a.order).size !== a.order.length ||
        a.order.some(id => !ids.includes(id)) || !a.order.length))
      throw Error("List existing views once each in reading order: "+ids.join(", "));
    if (a.sizes != null && (!Array.isArray(a.sizes) || !a.sizes.length))
      throw Error("Provide a list of view and size pairs.");
    const edits = [...(a.sizes || [])];
    if (a.size != null) edits.push({view:a.view || board.current, size:a.size});
    for (const edit of edits) {
      if (!edit || (!ids.includes(edit.view) && edit.view !== "all"))
        throw Error("Choose a view: "+ids.join(", "));
      if (!validSize(edit.size)) throw Error("Choose auto, compact, standard, large or wide.");
    }
    if (remember) Desk.record();
    if (a.order) reorder([...a.order,...ids.filter(id => !a.order.includes(id))]);
    if (a.columns != null || a.auto_fit) {
      fixed = a.columns ? {columns:a.columns, grouped:false} : null;
      for (const v of all) {
        v.scale = fixed ? "standard" : null;
        delete v.growth;
      }
    }
    for (const {view, size} of edits) {
      for (const v of all) if (view === "all" || v.id === view) {
        v.scale = size === "auto" ? null : size;
        delete v.growth;
      }
    }
    if (fixed && (edits.length || a.order)) { fixed.lead = null; fixed.grouped = false; }
    layout();
    if (a.columns || a.order || a.auto_fit) grid().scrollTo(0,0);
    Workspace.notify();
  }
  const size = v => v.scale || v.growth || (v.spec.kind === "kpis" ? "compact" :
    v.spec.kind === "candlestick" || v.spec.volume || v.spec.layers?.length ? "large" : "standard");

  function position() {
    const host = $("callView"), active = board.views.get(board.current);
    const rect = active?.el.getBoundingClientRect(), area = host.getBoundingClientRect();
    // Reserve a rail outside all plots. Follow the focused plot without covering any data.
    const side = rect && rect.left + rect.width/2 > area.left + area.width*.55 ? "right" : "left";
    host.dataset.dock = dock === "auto" ? side : dock;
    $("dockSide").value = dock;
  }

  function layout() {
    const all = views(), el = grid(), panel = $("viewPanel");
    panel.classList.toggle("hidden", !all.length);
    $("callView").classList.toggle("has-board", !!all.length);
    $("viewCount").textContent = all.length + (all.length === 1 ? " view" : " views");
    $("boardColumns").value = fixed?.columns || "auto";
    if (!all.length) { fixed = last = null; position(); return; }
    const width = el.clientWidth;
    if (!width && last && !fixed) return; // preserve the last visible arrangement while in chat
    const columns = fixed?.columns ?? (width >= 1240 && all.length >= 5 ? 3 : width >= 600 ? 2 : 1);
    last = {columns};
    // Small screens can pan an explicitly chosen grid instead of losing its shape.
    el.style.setProperty("--track-min", fixed ? (Math.min(columns,all.length)*22-7)+"px" : "0px");
    const rows = [];
    for (const v of all) {
      const key = size(v), wide = key === "wide";
      let row = rows.at(-1);
      const kpi = v.spec.kind === "kpis";
      if (!row || row.full || wide || row.items.length >= columns || ((fixed?.grouped ?? true) && row.kpi !== kpi)) {
        row = { items: [], full: wide, kpi, height: 0, weight: 0 };
        rows.push(row);
      }
      const weight = [0.68, 1, 1.55, 1.8][sizes.indexOf(key)];
      const plot = v.el.querySelector(".echart-box");
      if (v.spec.kind === "text" && wide) {
        // A short takeaway across the top leaves room for the data underneath.
        const lines = v.spec.text.split("\n").reduce((n,line) => n+Math.max(1,Math.ceil(line.length/75)),0);
        row.height = Math.min(360,120+32*lines);
      } else {
        const min = kpi ? 164 : Math.max(224, (parseInt(plot?.style.minHeight) || 0) + 92);
        row.height = Math.max(row.height, min, Math.round((kpi ? 180 : fixed ? 228 : 290) * weight));
        row.weight = Math.max(row.weight, kpi ? 0 : weight);
      }
      row.items.push({v, weight});
      v.el.dataset.size = key;
      v.el.querySelector(".tile-size").value = v.scale || "auto";
    }
    // On a wide page keep one detailed plot beside two supporting views.
    // A full-width request or a second complex plot still gets its own row.
    if ((fixed ? fixed.lead : width >= 980) && all.length === 3 && !rows.some(r => r.full)) {
      const lead = fixed?.lead || all.find(v => size(v) === "large") || all.find(v => v.spec.kind !== "kpis" && size(v) !== "compact");
      const rest = all.filter(v => v !== lead);
      if (all.includes(lead) && rest.every(v => size(v) !== "large")) {
        last.lead = lead;
        const heights = rest.map(v => v.spec.kind === "kpis" ? "164px" : "minmax(248px,1fr)");
        el.style.gridTemplateRows = heights.join(" ");
        lead.el.style.gridArea = "1 / 1 / 3 / 8";
        rest.forEach((v,i) => { v.el.style.gridArea = (i+1)+" / 8 / auto / 13"; });
        position();
        return;
      }
    }
    // Divide spare vertical space by importance. Keep readable minimums and
    // scroll the page when the data needs more space than the viewport offers.
    el.style.gridTemplateRows = rows.map(r => r.weight && !(rows.length === 1 && r.weight < 1)
      ? "minmax("+r.height+"px,"+r.weight+"fr)" : r.height+"px").join(" ");
    rows.forEach((row, i) => {
      let total = row.items.reduce((s, x) => s+x.weight, 0);
      let left = 1;
      row.items.forEach(({v, weight}, j) => {
        const span = j === row.items.length-1 ? 13-left :
          Math.max(2, Math.min(13-left-2*(row.items.length-j-1), Math.round((13-left)*weight/total)));
        total -= weight;
        v.el.style.gridArea = (i+1)+" / "+left+" / auto / span "+span;
        left += span;
      });
    });
    position();
  }

  function start() {
    if (observer) return;
    observer = new ResizeObserver(() => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => { layout(); Workspace.notify(); });
    });
    observer.observe(grid());
    let dragged;
    function move(id, index) {
      const ids = [...board.views.keys()], from = ids.indexOf(id);
      if (from<0 || index<0 || index>=ids.length || from===index) return;
      ids.splice(from,1);
      ids.splice(index,0,id);
      arrange({order:ids});
      board.views.get(id).el.querySelector(".tile-id").focus();
    }
    grid().addEventListener("keydown", e => {
      if (!e.target.matches(".tile-id") || !["ArrowLeft","ArrowRight"].includes(e.key)) return;
      e.preventDefault();
      const id=e.target.closest(".tile").dataset.view;
      move(id,[...board.views.keys()].indexOf(id)+(e.key==="ArrowRight"?1:-1));
    });
    grid().addEventListener("dragstart", e => {
      if (!e.target.matches(".tile-id")) return;
      dragged=e.target.closest(".tile").dataset.view;
      e.dataTransfer.setData("text/plain",dragged);
      e.dataTransfer.effectAllowed="move";
    });
    grid().addEventListener("dragover", e => {
      if (!dragged) return;
      e.preventDefault();
      const target=e.target.closest(".tile");
      for (const v of views()) v.el.classList.toggle("drop-target",v.el===target && v.id!==dragged);
    });
    const clearDrag=()=>{
      dragged=null;
      for (const v of views()) v.el.classList.remove("drop-target");
    };
    grid().addEventListener("dragend",clearDrag);
    grid().addEventListener("drop", e => {
      if (!dragged) return;
      e.preventDefault();
      move(dragged,[...board.views.keys()].indexOf(e.target.closest(".tile")?.dataset.view));
      clearDrag();
    });
    grid().addEventListener("scroll", () => { if (call.on) Workspace.notify(); }, {passive:true});
    $("dockSide").onchange = e => setDock(e.target.value);
    $("fitBoard").onclick = () => arrange({auto_fit:true});
    $("boardColumns").onchange = e => arrange(e.target.value === "auto"
      ? {auto_fit:true} : {columns:Number(e.target.value)});
    grid().addEventListener("change", e => {
      if (e.target.matches(".tile-size")) resize(board.views.get(e.target.closest(".tile").dataset.view), e.target.value);
    });
  }
  function setDock(value) {
    if (!["auto","left","right"].includes(value)) throw Error("Choose auto, left or right");
    dock = value;
    position();
    Workspace.notify();
  }
  function resize(v, value) {
    if (!v || (value !== "auto" && !sizes.includes(value))) throw Error("Choose a view and a valid size");
    arrange({view:v.id, size:value});
  }
  function step(targets, delta) {
    arrange({sizes:targets.map(v => ({view:v.id,
      size:sizes[Math.max(0, Math.min(sizes.length-1, sizes.indexOf(size(v))+delta))]}))});
  }
  function improve(v, issues) {
    if (fixed || board.views.size >= 4 || !v?.inst || v.scale || v.growth || !v.el.offsetWidth) return;
    if (!issues.some(x => ["overlap","clipping","legend","crowded"].includes(x))) return;
    v.growth = v.el.offsetWidth < grid().clientWidth*.8 || size(v) === "large" ? "wide" : "large";
    layout();
    Workspace.notify();
  }
  function rect(el) {
    const r = el.getBoundingClientRect(), base = $("callView").getBoundingClientRect();
    return [r.left-base.left,r.top-base.top,r.width,r.height].map(Math.round);
  }
  function geometry() {
    // Layout coordinates stay stable even while the cloud flies into place.
    const dockBox=rect($("voiceDock")), orb=$("callOrb");
    const cloud=[dockBox[0]+orb.offsetLeft,dockBox[1]+orb.offsetTop,orb.offsetWidth,orb.offsetHeight];
    const columnsByRow=[];
    const tiles=views().map(v=>{
      const row=Number(v.el.style.gridRowStart);
      const column=last?.lead ? (last.lead===v ? 1 : 2) : (columnsByRow[row]||0)+1;
      columnsByRow[row]=Math.max(column,columnsByRow[row]||0);
      return {id:v.id,size:size(v),row,column,automatic:!v.scale,bounds:rect(v.el)};
    });
    return {columns:Math.max(0,...columnsByRow.filter(Boolean)),rows:Math.max(0,columnsByRow.length-1),fixed:!!fixed,
      viewport:rect($("callView")).slice(2),visible:!!grid().offsetWidth,
      agent:{id:"VOICE",dock,side:$("callView").dataset.dock,bounds:cloud},
      views:tiles};
  }
  return { start, validSize, snapshot, history, restore, arrange, reorder, layout, position, resize, step, improve, geometry, setDock, size };
})();

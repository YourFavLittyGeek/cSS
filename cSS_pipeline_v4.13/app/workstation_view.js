/* MRI Workstation (2026-12-02 redesign; replaces the checkbox launcher). A reading hub:
   - top bar: who is reading, mode (Review with AI support / Blind read), viewer settings
   - status facets: To read / In progress / Needs re-review / Reviewed / All (counts from the call ledger's review state, /api/results)
   - "Up next": the first study still to read, one button to start; "Read all to-read" opens the reviewer on every open study
   - worklist: search, cohort filter, sortable columns, per-study progress (calls / candidates), open one, or select several
   - blind read: packets panel; reader results (cSS called, reviewers, scores) are not shown in blind mode
   Every number comes from /api/results or /api/packets; nothing is estimated. Opening uses the app's own review() / /api/blind. */
(function () {
  const WS = window.WS = window.WS || { f: localStorage.getItem("ws_f") || "open", coh: "all", q: "", sort: { k: "state", d: 1 }, sel: new Set(),
    mode: localStorage.getItem("ws_mode") || "review", arch: false };
  const STATE = {
    not_started: { l: "To read", c: "var(--mut)", o: 0 }, in_progress: { l: "In progress", c: "var(--acc)", o: 1 },
    needs_rereview: { l: "Needs re-review", c: "var(--warn)", o: 2 }, reviewed: { l: "Reviewed", c: "var(--ok)", o: 3 }
  };
  const FACETS = [["open", "To read", r => r.st === "not_started" || r.st === "in_progress" || r.st === "needs_rereview"],
    ["not_started", "Not started", r => r.st === "not_started"], ["in_progress", "In progress", r => r.st === "in_progress"],
    ["needs_rereview", "Needs re-review", r => r.st === "needs_rereview"], ["reviewed", "Reviewed", r => r.st === "reviewed"], ["all", "All", () => true]];
  const e = s => (typeof esc === "function" ? esc(s) : String(s == null ? "" : s));
  const sh = c => (typeof sidH === "function" ? sidH(c) : e(c));
  const who = () => localStorage.getItem("cssapp_reviewer") || "";
  const reader = () => localStorage.getItem("cssapp_reader") || "READER1";

  function rowsOf(R) {
    return R.filter(r => !r.retired && r.candidates != null && (WS.arch || !r.archived)).map(r => {
      const st = STATE[r.review_state] ? r.review_state : (r.reviewed ? "in_progress" : "not_started");
      const n = +r.candidates || 0, k = Math.min(n, +r.reviewed || 0);
      return { r, code: r.code, cohort: r.cohort || "", st, n, k, pct: n ? Math.round(100 * k / n) : 0, css: r.css_called, rv: (r.reviewers || []).length };
    });
  }
  const CMP = {
    state: (a, b) => STATE[a.st].o - STATE[b.st].o || a.code.localeCompare(b.code, undefined, { numeric: true }),
    code: (a, b) => a.code.localeCompare(b.code, undefined, { numeric: true }), cohort: (a, b) => a.cohort.localeCompare(b.cohort) || CMP.code(a, b),
    cand: (a, b) => a.n - b.n, prog: (a, b) => a.pct - b.pct, css: (a, b) => (+a.css || 0) - (+b.css || 0)
  };

  async function workstationView(v, reuse) {
    if (!reuse || !WS.R) [WS.R, WS.pk] = await Promise.all([api("/api/results"), api("/api/packets").catch(() => [])]);   // filters / selection redraw from memory
    const R = WS.R, pk = WS.pk;
    if (typeof V !== "undefined" && V !== "read") return;
    const all = rowsOf(Array.isArray(R) ? R : []), blind = WS.mode === "blind";
    const coh = ["all", ...new Set(all.map(x => x.cohort).filter(Boolean))].sort((a, b) => a === "all" ? -1 : b === "all" ? 1 : a.localeCompare(b));
    if (!coh.includes(WS.coh)) WS.coh = "all";
    const inCoh = all.filter(x => WS.coh === "all" || x.cohort === WS.coh);
    const fac = FACETS.find(f => f[0] === WS.f) || FACETS[0], q = WS.q.trim().toLowerCase();
    const vis = inCoh.filter(fac[2]).filter(x => !q || (x.code + " " + x.cohort + " " + STATE[x.st].l).toLowerCase().includes(q))
      .sort((a, b) => (CMP[WS.sort.k] || CMP.state)(a, b) * WS.sort.d);
    [...WS.sel].forEach(c => { if (!all.some(x => x.code === c)) WS.sel.delete(c) });
    const todo = inCoh.filter(FACETS[0][2]).sort(CMP.state), next = todo[0];
    const left = todo.reduce((s, x) => s + Math.max(0, x.n - x.k), 0);
    const th = (k, l, w) => `<th style="${w ? "width:" + w : ""}" class="wsh" data-k="${k}" title="sort">${l}${WS.sort.k === k ? (WS.sort.d > 0 ? " ▴" : " ▾") : ""}</th>`;
    v.innerHTML = `
<div class="wsbar card">
  <div class="wsid"><span class="note">Reading as</span>${blind
      ? `<input id="wsrd" value="${e(reader())}" title="reader code recorded with a blind read" style="width:130px">`
      : `<input id="wsrn" value="${e(who())}" placeholder="your reviewer name" title="saved with every call you make" style="width:160px">`}</div>
  <div class="seg" role="tablist" aria-label="reading mode"><button data-m="review" class="${blind ? "" : "on"}" role="tab" aria-selected="${!blind}">Review with AI support</button><button data-m="blind" class="${blind ? "on" : ""}" role="tab" aria-selected="${blind}">Blind read</button></div>
  <span class="sp"></span>
  <button class="b" id="wsvset" title="viewer layout, auto-next, comparison before the final save">Viewer settings</button>
</div>
${blind ? `<div class="banner w" style="margin-bottom:12px"><b>Blind read</b><span>The reader sees no detector output, AI meter or score. Earlier reads are hidden here too.</span></div>` : ""}
<div class="wsnext card">${next ? `
  <div><div class="note">Up next${WS.coh !== "all" ? " in " + e(WS.coh) : ""}</div>
    <div class="wsnc">${sh(next.code)}</div>
    <div class="note">${e(next.cohort || "no cohort")} · ${next.n} candidate${next.n === 1 ? "" : "s"} · ${e(STATE[next.st].l.toLowerCase())}${next.k ? ` (${next.k} called)` : ""} · QC ${next.r.qc_grade ? e(next.r.qc_grade) : "—"}</div></div>
  <span class="sp"></span>
  <div class="wsnb">${blind ? "" : `<button class="b pri" id="wsgo">Start reading ${e(next.code)} ▸</button>`}
    ${blind ? "" : `<button class="b" id="wsall" title="opens the reviewer on every study still to read${WS.coh !== "all" ? " in this cohort" : ""}; ◂ ▸ moves between them">Read all ${todo.length} to read ▸</button>`}
    ${blind ? "" : `<label class="note" data-ws="trainrev" title="the reviewer shows the top 30 by rank plus a seeded 5 of ranks 31-60 and 5 of ranks above 60 (saved per exam); not used for blind or validation reads"><input type="checkbox" id="wstr" ${localStorage.getItem("cssapp_train_review") === "1" ? "checked" : ""}> Training-review mode (top 30 + 5 + 5)</label>`}
    <div class="note" style="text-align:right">${todo.length} stud${todo.length === 1 ? "y" : "ies"} · ${left} candidate${left === 1 ? "" : "s"} without a call</div></div>`
      : `<div><div class="wsnc">Nothing left to read${WS.coh !== "all" ? " in " + e(WS.coh) : ""}</div><div class="note">${all.length ? "Every processed study has a finished review." : "No processed study yet: studies appear here when their processing finishes."}</div></div>`}
</div>
${blind ? `<div class="card"><h2 style="margin-top:0">Blind-read packets</h2>
  ${(pk || []).length ? `<div class="wspk">${pk.map(p => `<button class="b" data-pk="${e(p)}" title="open this packet for reader ${e(reader())}">${e(p)} ▸</button>`).join("")}</div>` : `<div class="empty">No packet yet. Select studies in the list below, name a packet and create it.</div>`}
  <div class="row" style="margin-top:8px"><input id="wsnp" placeholder="new packet name, e.g. W2" style="width:200px"><button class="b pri" id="wsmk">Create from ${WS.sel.size} selected ▸</button></div></div>` : ""}
<div class="card wslist">
  <div class="tiles facets" role="tablist">${FACETS.map(f => `<div class="tile ${f[0] === WS.f ? "on" : ""}" data-fl="${f[0] === "reviewed" ? "done" : f[0] === "all" ? "all" : f[0] === "needs_rereview" ? "att" : f[0] === "in_progress" ? "proc" : "ready"}" data-f="${f[0]}" role="tab" aria-selected="${f[0] === WS.f}"><span class="t">${f[1]}</span><span class="n">${inCoh.filter(f[2]).length}</span></div>`).join("")}</div>
  <div class="fbar"><input id="wsq" type="search" placeholder="Find a study…" value="${e(WS.q)}" style="width:200px">
    <select id="wscoh" title="cohort" style="min-width:150px">${coh.map(c => `<option value="${e(c)}" ${c === WS.coh ? "selected" : ""}>${c === "all" ? "All cohorts" : e(c)}</option>`).join("")}</select>
    <label class="note wschk"><input type="checkbox" id="wsarch" ${WS.arch ? "checked" : ""}> include studies in Pensieve</label>
    <span class="sp"></span><span class="note">${vis.length} shown</span></div>
  ${vis.length ? `<table class="fix wst"><colgroup><col style="width:34px"><col style="width:150px"><col style="width:130px"><col style="width:56px"><col style="width:96px"><col><col style="width:130px">${blind ? "" : '<col style="width:92px"><col style="width:90px">'}<col style="width:84px"></colgroup>
    <thead><tr><th><input type="checkbox" id="wsselall" title="select all shown" ${vis.length && vis.every(x => WS.sel.has(x.code)) ? "checked" : ""}></th>${th("code", "Study")}${th("cohort", "Cohort")}<th>QC</th>${th("cand", "Candidates")}${th("prog", "Progress")}${th("state", "State")}${blind ? "" : th("css", "cSS called") + "<th>Reviewers</th>"}<th></th></tr></thead>
    <tbody>${vis.map(x => `<tr data-code="${e(x.code)}" class="${WS.sel.has(x.code) ? "wssel" : ""}">
      <td><input type="checkbox" class="wsc" value="${e(x.code)}" ${WS.sel.has(x.code) ? "checked" : ""} aria-label="select ${e(x.code)}"></td>
      <td><b>${sh(x.code)}</b></td><td class="note">${e(x.cohort || "—")}</td><td>${typeof grade === "function" ? grade(x.r.qc_grade, x.r.qc_tip) : e(x.r.qc_grade || "—")}</td><td>${x.n}</td>
      <td>${blind ? `<span class="note">hidden</span>` : `<div class="wsprog"><div class="bar"><i style="width:${x.pct}%;background:${STATE[x.st].c}"></i></div><span class="note">${x.k} / ${x.n}</span></div>`}</td>
      <td><span class="pill"><i class="wsdot" style="background:${STATE[x.st].c}"></i>${e(STATE[x.st].l)}</span></td>
      ${blind ? "" : `<td>${x.css != null ? e(x.css) : "—"}</td><td class="note" title="${e((x.r.reviewers || []).join(", "))}">${x.rv || "—"}</td>`}
      <td style="text-align:right">${blind ? "" : `<button class="b sm" data-open="${e(x.code)}">Open ▸</button>`}</td></tr>`).join("")}</tbody></table>`
      : `<div class="empty">${all.length ? "No study matches this filter." : "No processed study yet."}</div>`}
</div>
<div class="wsact ${WS.sel.size ? "on" : ""}" role="region" aria-label="selected studies"><b>${WS.sel.size} selected</b>
  ${blind ? `<span class="note">name a packet above and create it</span>` : `<button class="b pri" id="wsopensel">Open ${WS.sel.size} in the reviewer ▸</button>`}
  <button class="b" id="wsclr">Clear</button></div>`;
    bind(v, vis, todo, blind);
  }

  function saveName(blind) {
    const a = document.getElementById(blind ? "wsrd" : "wsrn"); if (!a) return;
    localStorage.setItem(blind ? "cssapp_reader" : "cssapp_reviewer", a.value.trim());
  }
  function bind(v, vis, todo, blind) {
    const $q = s => v.querySelector(s), redraw = () => workstationView(v, true);
    v.querySelectorAll(".seg [data-m]").forEach(b => b.onclick = () => { WS.mode = b.dataset.m; localStorage.setItem("ws_mode", WS.mode); redraw() });
    const nm = $q(blind ? "#wsrd" : "#wsrn"); if (nm) nm.onchange = () => saveName(blind);
    $q("#wsvset").onclick = () => typeof vsetDlg === "function" && vsetDlg();
    v.querySelectorAll(".tile[data-f]").forEach(t => t.onclick = () => { WS.f = t.dataset.f; localStorage.setItem("ws_f", WS.f); redraw() });
    const qi = $q("#wsq"); let tq = 0;
    qi.oninput = () => { clearTimeout(tq); tq = setTimeout(() => { WS.q = qi.value; const p = qi.selectionStart; redraw().then(() => { const n = v.querySelector("#wsq"); if (n) { n.focus(); n.setSelectionRange(p, p) } }) }, 180) };
    $q("#wscoh").onchange = ev => { WS.coh = ev.target.value; redraw() };
    $q("#wsarch").onchange = ev => { WS.arch = ev.target.checked; redraw() };
    v.querySelectorAll(".wsh").forEach(h => h.onclick = () => { const k = h.dataset.k; WS.sort = { k, d: WS.sort.k === k ? -WS.sort.d : 1 }; redraw() });
    const sa = $q("#wsselall"); if (sa) sa.onchange = () => { vis.forEach(x => sa.checked ? WS.sel.add(x.code) : WS.sel.delete(x.code)); redraw() };
    v.querySelectorAll(".wsc").forEach(c => c.onchange = () => { c.checked ? WS.sel.add(c.value) : WS.sel.delete(c.value); redraw() });
    v.querySelectorAll("tbody tr[data-code]").forEach(tr => tr.ondblclick = () => { if (!blind) { saveName(false); review([tr.dataset.code]) } });
    v.querySelectorAll("[data-open]").forEach(b => b.onclick = () => { saveName(false); review([b.dataset.open]) });
    const tr = $q("#wstr"); if (tr) tr.onchange = () => localStorage.setItem("cssapp_train_review", tr.checked ? "1" : "0");   // P2.2b
    const go = $q("#wsgo"); if (go) go.onclick = () => { saveName(false); review([todo[0].code]) };
    const al = $q("#wsall"); if (al) al.onclick = () => { saveName(false); review(todo.map(x => x.code), WS.coh === "all" ? "" : WS.coh) };
    const os = $q("#wsopensel"); if (os) os.onclick = () => { saveName(false); review([...WS.sel].sort((a, b) => a.localeCompare(b, undefined, { numeric: true }))) };
    $q("#wsclr").onclick = () => { WS.sel.clear(); redraw() };
    const blindOpen = async body => {
      saveName(true); toast("starting the blind viewer…");
      const r = await api("/api/blind", Object.assign({ reader: reader() }, body)); if (!r.ok) return toast(e(r.error), 1); window.open(r.url, "_blank")
    };
    v.querySelectorAll("[data-pk]").forEach(b => b.onclick = () => blindOpen({ packet: b.dataset.pk }));
    const mk = $q("#wsmk"); if (mk) mk.onclick = () => {
      const n = ($q("#wsnp").value || "").trim(), c = [...WS.sel];
      if (!c.length || !n) return toast("select studies and name the packet", 1); blindOpen({ packet: n, codes: c, new_packet: true })
    };
  }
  window.workstationView = workstationView;
})();

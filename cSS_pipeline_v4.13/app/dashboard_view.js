// Dashboard (Phase 1 mockup, user decision 2026-11-29: the start screen). Read-only: every number comes from endpoints the app
// already uses (/api/results + /api/proc/studies via loadStudies, /api/percival/readiness, /state, /architecture, /api/storage/overview).
// Nothing here starts, changes or trains anything; buttons only navigate.
async function dashView(v) {
  v.innerHTML = '<div class="dash"><div class="empty">Loading the research overview…</div></div>';
  const safe = p => p.then(r => r, () => null);
  const [D, R, P, A, ST] = await Promise.all([safe(loadStudies()), safe(api("/api/percival/readiness")), safe(api("/api/percival/state")),
    safe(api("/api/percival/architecture")), safe(api("/api/storage/overview"))]);
  if (V !== "dash") return;
  const rows = (D && D.rows) || [], n = rows.length;
  const cnt = k => { const f = FIL.find(x => x[0] === k); return f ? rows.filter(f[2]).length : 0 };
  const sum = f => rows.reduce((a, x) => a + (+f(x) || 0), 0);
  const processed = rows.filter(x => x.p && x.p.status === "done").length;
  const cands = sum(x => x.r && x.r.candidates), calls = sum(x => x.r && x.r.reviewed), reviewed = cnt("done");
  const gateOk = R && R.training_permitted, gateOpen = R ? (R.stages || []).filter(s => !s.ok && s.blocks !== false).length : null;
  const model = P && P.active ? P.active.version : null;
  const NA = (x, f) => x == null ? '<span class="mut" title="not available">—</span>' : (f ? f(x) : esc(String(x)));
  const pct = (a, b) => b ? Math.round(100 * a / b) : 0;
  const stage = (k, num, sub, fill, cls) => `<div class="fs ${cls || ""}"><div class="fk">${k}</div><div class="fn ${typeof num === "string" && !/^\d/.test(num) ? "txt" : ""}">${num}</div><div class="fsub">${sub}</div><div class="bar"><i style="width:${fill}%;background:var(--${fill >= 100 ? "ok" : fill > 0 ? "warn" : "line2"})"></i></div></div>`;
  const cur = reviewed < n ? 4 : !gateOk ? 6 : 7;
  const F = [
    ["1 · Studies", n, "in project", n ? 100 : 0], ["2 · Imported", rows.filter(x => x.p).length, "with MRI series", pct(rows.filter(x => x.p).length, n)],
    ["3 · Processed", processed, `${cnt("proc")} running · ${cnt("att")} need attention`, pct(processed, n)],
    ["4 · Detected", cands, "ALBUS candidates", processed ? 100 : 0],
    ["5 · Expert review", `${reviewed}<span class="mut" style="font-size:14px"> / ${n}</span>`, "studies reviewed", pct(reviewed, n)],
    ["6 · Ground truth", calls, "expert calls", pct(calls, cands)],
    ["7 · Training", R ? (gateOk ? "Permitted" : "Gate blocked") : "—", R ? (gateOk ? "every gate passed" : `${gateOpen} gate${gateOpen === 1 ? "" : "s"} open`) : "readiness not available", gateOk ? 100 : 0],
    ["8 · Results", model ? esc(model) : "No model", model ? "active PERCIVAL model" : "ALBUS rule meter only", model ? 100 : 0]];
  const todo = [];
  if (cnt("att")) todo.push(["warn", `${cnt("att")} stud${cnt("att") === 1 ? "y needs" : "ies need"} attention`, "processing problem or a decision waiting", "Study Manager", () => nav("studies")]);
  if (cnt("ready")) todo.push(["scan", `Review ${cnt("ready")} stud${cnt("ready") === 1 ? "y" : "ies"}`, "ready for the expert read - blind initial read first", "MRI Workstation", () => nav("read")]);
  if (R && !gateOk) todo.push(["lock", "Training gate blocked", `${gateOpen} gate${gateOpen === 1 ? "" : "s"} open - see what is missing`, "Training Center", () => { if (typeof PV !== "undefined") PV.tab = "center"; nav("intel") }]);
  const vault = ST && ST.external_vault;
  if (vault && !vault.connected) todo.push(["drive", "Data Vault drive not connected", "Pensieve moves and backups wait until it is mounted", "File Manager", () => nav("files")]);
  const recent = rows.slice().sort((a, b) => ((b.p && b.p.started) || 0) - ((a.p && a.p.started) || 0) || a.code.localeCompare(b.code, undefined, { numeric: true })).slice(0, 6);   // state() carries started (not added / finished)
  const mac = ST && ST.mac_internal;
  const comps = (A && A.components) || [];
  const ROLE = { ALBUS: "Adaptive mathematical cSS detector", NOX: "Quantitative candidate characteristics", LUMOS: "Image appearance & visual pattern",
    PERCIVAL: "Decision-maker · final Percival Score", PENSIEVE: "Research memory · history · provenance", SHADOW: "Experimental sandbox · never deploys" };
  const ICO = { warn: '<path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18v.5"/>', scan: '<rect x="3" y="3" width="18" height="18" rx="1.5"/><circle cx="12" cy="12" r="5"/>', lock: '<rect x="5" y="11" width="14" height="10" rx="1.5"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>', drive: '<rect x="3" y="13" width="18" height="7" rx="1.5"/><path d="M5 13l2-8h10l2 8"/>' };
  v.innerHTML = `<div class="dash">
   <div class="dhead"><div><div class="eyebrow">Project · ${esc((S.project || {}).name || "")}</div><h1 class="dtitle">Research overview</h1></div><span class="sp"></span>
     <button class="b" data-go="add">Import MRI</button>${cnt("ready") ? `<button class="b pri" data-go="read">Continue review · ${cnt("ready")} stud${cnt("ready") === 1 ? "y" : "ies"}</button>` : ""}</div>
   <div class="funnel">${F.map((f, i) => stage(f[0], f[1], f[2], f[3], i === cur ? "cur" : "")).join("")}</div>
   <div class="dgrid"><div class="dcol">
     <div class="card dp"><div class="dph"><h3>Needs you</h3>${todo.length ? `<span class="pill warn">${todo.length}</span>` : ""}</div>
       ${todo.length ? todo.map((t, i) => `<div class="todo"><span class="ti"><svg viewBox="0 0 24 24">${ICO[t[0]]}</svg></span><div style="flex:1;min-width:0"><b>${esc(t[1])}</b><small>${esc(t[2])}</small></div><button class="b sm" data-todo="${i}">${esc(t[3])}</button></div>`).join("") : '<div class="empty">Nothing needs you right now.</div>'}</div>
     <div class="card dp"><div class="dph"><h3>Recent studies</h3><span class="sp"></span><button class="b sm q" data-go="studies">Study Manager ›</button></div>
       ${recent.length ? `<table><tr><th>Study</th><th>Cohort</th><th>Status</th><th style="text-align:right">Candidates</th><th style="text-align:right">Reviewed</th></tr>${recent.map(x => `<tr class="drow" data-code="${esc(x.code)}"><td class="code">${esc(x.code)}</td><td>${esc(x.cohort || "—")}</td><td><span class="st ${x.st.k || ""}"><i></i>${esc(x.st.l || "")}</span></td><td style="text-align:right">${NA(x.r && x.r.candidates)}</td><td style="text-align:right">${NA(x.r && x.r.reviewed)}</td></tr>`).join("")}</table>` : '<div class="empty">No studies yet - start with Import MRI.</div>'}</div>
   </div><div class="dcol">
     <div class="card dp"><div class="dph"><h3>Intelligence</h3><span class="mut" style="font-size:11.5px">ALBUS → NOX + LUMOS → PERCIVAL</span><span class="sp"></span>${P ? (P.authorized ? '<span class="pill ok">local learning on</span>' : '<span class="pill">local learning off</span>') : ""}</div>
       ${comps.length ? `<div class="comp">${comps.map(c => `<div><b>${esc(c.key || c.name)}</b><div class="cr">${esc(ROLE[c.key] || (c.name || ""))}</div>${typeof arPillV === "function" ? arPillV(c.state, (((A.described || {})[c.key]) || {}).version) : esc(c.state || "")}</div>`).join("")}</div>` : '<div class="empty">Component states not available.</div>'}
       <div style="margin-top:8px"><button class="b sm" data-go="intel">Open Percival ›</button></div></div>
     <div class="card dp"><div class="dph"><h3>Storage</h3></div>
       <div class="srow"><span>Mac workspace</span><span class="mut">${mac ? `${NA(mac.available_gb)} GB free of ${NA(mac.total_gb)} GB` : NA(null)}</span></div><div class="bar"><i style="width:${mac ? Math.min(100, 100 - (mac.free_pct || 0)) : 0}%;background:var(--${mac && mac.available_gb < 35 ? "warn" : "ok"})"></i></div>
       <div class="srow"><span>Data Vault (external)</span><span class="mut">${vault ? (vault.connected ? `${NA(vault.available_gb)} GB free` : "not connected") : NA(null)}</span></div><div class="bar"><i style="width:${vault && vault.connected ? Math.min(100, 100 - (vault.free_pct || 0)) : 0}%"></i></div>
       <div class="note" style="margin-top:8px">Processing pauses below 20 GB free · import keeps a 15 GB reserve</div></div>
     <div class="card dp"><div class="dph"><h3>Processing</h3><span class="sp"></span><button class="b sm q" data-go="act">Processing ›</button></div>
       <div class="note">${S.queue && S.queue.n ? `${S.queue.n} in the queue${S.queue.running ? ` · running ${esc(S.queue.running)}` : ""}` : "Queue empty - nothing running or waiting."}</div></div>
   </div></div></div>`;
  v.querySelectorAll("[data-go]").forEach(b => b.onclick = () => nav(b.dataset.go));
  v.querySelectorAll("[data-todo]").forEach(b => b.onclick = () => todo[+b.dataset.todo][4]());
  v.querySelectorAll(".drow").forEach(r => r.onclick = () => { nav("studies"); setTimeout(() => { if (typeof openSheet === "function") openSheet(r.dataset.code) }, 250) });
}

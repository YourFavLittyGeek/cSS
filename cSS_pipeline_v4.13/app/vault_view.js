// Data Vault (Phase 1 mockup, user 2026-11-30): ONE screen for storage - Overview (Mac workspace / Data Vault drive / Pensieve store +
// where each study lives) and the existing File Manager and Transfer Center as tabs (their own code, unchanged). Read-only overview:
// numbers from /api/storage/overview and /api/storage/studies; buttons only navigate or call the existing actions.
const DV = { tab: "overview" };
async function vaultView(v) {
  const T = [["overview", "Overview"], ["files", "Files"], ["transfers", "Transfers"]];
  v.innerHTML = `<div class="subtabs pvtabs dvtabs">${T.map(([k, l]) => `<button data-dvt="${k}" class="${DV.tab === k ? "on" : ""}">${l}</button>`).join("")}</div><div id="dvb"></div>`;
  v.querySelectorAll("[data-dvt]").forEach(b => b.onclick = () => { DV.tab = b.dataset.dvt; vaultView(v); if (typeof navHL === "function") navHL() });
  const el = $("#dvb");
  if (DV.tab === "files") return typeof filesView === "function" ? filesView(el) : (el.innerHTML = '<div class="card">File Manager not loaded.</div>');
  if (DV.tab === "transfers") return typeof transferView === "function" ? transferView(el) : (el.innerHTML = '<div class="card">Transfer Center not loaded.</div>');
  el.innerHTML = '<div class="empty">Reading storage…</div>';
  const safe = p => p.then(r => r, () => null);
  const [ov, st] = await Promise.all([safe(api("/api/storage/overview")), safe(api("/api/storage/studies"))]);
  if (V !== "vault" || DV.tab !== "overview") return;
  const mac = (ov && ov.mac_internal) || null, vault = (ov && ov.external_vault) || null, list = (st && st.studies) || [];
  const NA = (x, f, why) => x == null || x === "" ? `<span class="mut" title="${esc(why || "not available")}">—</span>` : (f ? f(x) : esc(String(x)));
  const pv = {}; ((S && S.patients) || []).forEach(p => pv[p.code] = p.pensieve || "on_mac");   // css_app pv_state(): on_mac / in_pensieve / copied / moving / restoring / failed
  const loc = s => { const P = pv[s.study_code] || "on_mac", inP = P === "in_pensieve" || P === "copied";
    return `<span class="loc"><i class="${s.local_present ? "m" : ""}" title="${s.local_present ? "on this Mac" : "not on this Mac"}">M</i><i class="${s.vault_present ? "y" : ""}" title="${s.vault_present ? "in the Data Vault" : "not in the Data Vault"}">V</i><i class="${inP ? "y" : ""}" title="${inP ? "in the Pensieve store" : "not in the Pensieve store"}">P</i></span>` };
  const lifecycle = s => ({ LOCAL_ONLY: "Mac only", SYNCHRONIZED: "Mac + Vault", ARCHIVED: "archived in Vault", ARCHIVED_DRIVE_REQUIRED: "archived · drive required", STAGED: "staged for compute" })[s.status] || esc(s.status || "—");
  el.innerHTML = `
   <div class="tiers">
    <div><h3>Mac workspace ${mac ? `<span class="pill ok">active</span>` : ""}</h3><div class="mono">${esc((S.project || {}).path || "")}</div>
      ${mac ? `<div class="srow"><span>${NA(mac.available_gb)} GB free of ${NA(mac.total_gb)} GB</span><span class="${mac.available_gb < 35 ? "warn" : ""}">${NA(mac.free_pct)} %</span></div><div class="bar"><i style="width:${Math.min(100, 100 - (mac.free_pct || 0))}%;background:var(--${mac.available_gb < 35 ? "warn" : "ok"})"></i></div>` : NA(null)}
      <div class="note">Processing pauses below 20 GB free · import keeps a 15 GB reserve</div></div>
    <div><h3>Data Vault ${vault ? (vault.connected ? '<span class="pill ok">connected</span>' : '<span class="pill warn">not connected</span>') : ""}</h3><div class="mono">${esc((vault && (vault.root_path || vault.mount_point)) || "no drive chosen")}</div>
      ${vault && vault.connected ? `<div class="srow"><span>${NA(vault.available_gb)} GB free of ${NA(vault.total_gb)} GB</span></div><div class="bar"><i style="width:${Math.min(100, 100 - (vault.free_pct || 0))}%"></i></div>` : '<div class="note" style="margin:6px 0">Immutable originals and backups. The drive is not mounted.</div>'}
      <div class="acts" style="justify-content:flex-start;margin-top:8px"><button class="b sm" data-dvgo="files">Files</button><button class="b sm" data-set="c_vault">Vault settings…</button></div></div>
    <div><h3>Pensieve store</h3><div class="mono">&lt;Vault&gt;/studies/&lt;code&gt;/&lt;version&gt;</div>
      <div class="note" style="margin:6px 0">Processed files move here after the final review (SHA-256 read-back before anything is removed from the Mac). Policy: Settings › Pensieve.</div>
      <div class="acts" style="justify-content:flex-start"><button class="b sm" data-set="d_pensieve">Pensieve policy…</button><button class="b sm" data-dvgo="transfers">Transfers</button></div></div>
   </div>
   <div class="card dp" style="margin-top:16px;padding:0;overflow:hidden"><div class="dph"><h3>Where each study lives</h3><span class="sp"></span><span class="mut" style="font-size:11.5px">M Mac · V Vault · P Pensieve store</span></div>
    ${list.length ? `<table><tr><th>Study</th><th>Location</th><th>Lifecycle</th><th style="text-align:right">On Mac</th><th style="text-align:right">In Vault</th></tr>${list.map(s => `<tr><td class="code">${esc(s.study_code)}</td><td>${loc(s)}</td><td><span class="pill">${lifecycle(s)}</span></td><td style="text-align:right">${NA(s.local_size_mb, x => x + " MB", "size not measured yet")}</td><td style="text-align:right">${s.vault_present ? NA(s.vault_size_mb, x => x + " MB") : '<span class="mut">—</span>'}</td></tr>`).join("")}</table>` : '<div class="empty">No studies tracked yet.</div>'}
   </div>`;
  el.querySelectorAll("[data-dvgo]").forEach(b => b.onclick = () => { DV.tab = b.dataset.dvgo; vaultView(v); if (typeof navHL === "function") navHL() });
  el.querySelectorAll("[data-set]").forEach(b => b.onclick = () => { if (window.SV) SV.currentSection = b.dataset.set; nav("set", b.dataset.set) });
}

// selection_view.js - Study selection (train / test / hold / exclude roles; PERCIVAL's split reads the held-out roles).
// Moved unchanged out of the retired uScore screen (unified_view.js) on 2026-12-12. Talks to /api/sel/* only.
// The training gate and auto-train switches here governed only the retired uScore trainer; they no longer start anything.
const U={step:"selection"};
async function uniView(v){U.step="selection";v.innerHTML=`<div class="card"><div id="u-step"></div></div>`;await selView(v.querySelector("#u-step"))}
// ---------------- step 0: study selection & training gate (v5.14.2-rc4, sketches v2 + v3)
U.pend={};U.selF="all";U.selChk=new Set();
const RL={train:["Train","#2e6b47"],test:["Test","#7a6418"],hold:["Hold","#245089"],exclude:["Excl","#4a4f5a"]};
const LBC={trained:"ok",stale:"bad",conflict:"bad",test:"warn",spent:"warn",hold:"",exclude:"mut",unread:"mut"};
function askText(title,label,def){return new Promise(res=>{$("#dlg").innerHTML=`<h2>${title}</h2><p class="note">${label}</p><input id="atx" style="width:100%" value="${esc(def||"")}"><div class="acts" style="margin-top:10px"><button class="b" data-v="no">Cancel</button><button class="b pri" data-v="ok">OK</button></div>`;
  $("#shade").style.display="flex";const i=$("#atx");i.focus();i.select();const done=v=>{$("#shade").style.display="none";res(v)};
  $("#dlg").querySelectorAll("button").forEach(b=>b.onclick=()=>done(b.dataset.v==="ok"?i.value.trim():null));i.onkeydown=e=>{if(e.key==="Enter")done(i.value.trim());if(e.key==="Escape")done(null)}})}
async function setRole(rows,ids,role,reasonDef){if(!ids.length)return;let reason="";
  if(role==="exclude"||role==="hold"){reason=await askText(role==="exclude"?"Exclude from training and test":"Hold (temporarily out of training)",`Reason for ${ids.join(", ")} (required, kept in the record)`,reasonDef||"");if(!reason)return}
  for(const id of ids){const r=rows.find(x=>x.study===id);const cur=(U.pend[id]||{}).role??r.role;if(cur===role&&!reason)continue;U.pend[id]={...(U.pend[id]||{}),role,...(reason?{reason}:{})};if(r.role===role&&!reason&&!U.pend[id].patient)delete U.pend[id]}}
async function selView(el){const R=await api("/api/sel/status");if(U.step!=="selection")return;const rows=R.rows,P=U.pend,G=R.gate,A=R.autotrain;
  const eff=r=>(P[r.study]&&P[r.study].role)||r.role;
  const vis=rows.filter(r=>U.selF==="all"||(U.selF==="reviewed"&&r.calls)||(U.selF==="unread"&&!r.calls)||(U.selF==="nofeat"&&!r.features)||(U.selF==="rec"&&r.recommendation));
  const coh=[...new Set(rows.map(r=>r.cohort).filter(Boolean))];
  const cnt=k=>rows.filter(r=>eff(r)===k).length;
  const pendN=Object.keys(P).length;
  el.innerHTML=`<h2>0 · Study selection &amp; training gate</h2>
   <div class="card" style="margin:0 0 10px"><div class="row"><b style="width:170px">Training gate</b>${seg("gate",[["1","OPEN"],["0","CLOSED"]],G.open?"1":"0")}<span class="note">${G.configured===false?"not configured yet — training allowed (legacy); close it to block training":`${G.open?"opened":"closed"} ${esc(G.at||"")} by ${esc(G.by||"")}`} · selection v${R.version??"— (manifest roles)"} · ${cnt("train")} train / ${cnt("test")} test / ${cnt("hold")} hold / ${cnt("exclude")} excluded</span></div>
    <div class="row"><b style="width:170px">Auto-train after review</b>${seg("autot",[["0","Off"],["1","On"]],A.on?"1":"0")}<span class="note">when a Train study's read is saved and at least</span><input id="athr" type="number" min="1" max="50" value="${A.threshold}" style="width:60px"><span class="note">new / changed Train studies are waiting (now: ${R.pending.length}) → training starts in the background, only if the gate is open. The result is a <b>trained model, never active</b>; freezing stays manual.</span></div></div>
   <div class="note" style="margin-bottom:6px"><b>Train</b> = learns from it · <b>Test</b> = held out to judge the model (labels locked) · <b>Hold</b> = temporarily out of training · <b>Excl</b> = takes no part (reason required) · ★ = recommended by the app, never applied by itself</div>
   <div class="row" style="flex-wrap:wrap;gap:6px"><span class="note">Show</span>${seg("self",[["all","all"],["reviewed","reviewed"],["unread","not reviewed"],["nofeat","features missing"],["rec","★ recommendations"]],U.selF)}
    <span class="note" style="margin-left:8px">Quick</span>${coh.length?`<select id="qcoh">${coh.map(c=>`<option>${esc(c)}</option>`).join("")}</select><button class="b" data-q="coh-train">cohort → Train</button><button class="b" data-q="coh-test">cohort → Test</button>`:""}<button class="b" data-q="m-train">M01–M26 → Train</button><button class="b" data-q="m-test">M27–M36 → Test</button><button class="b" data-q="rand">Random 20 % test (by patient)</button></div>
   <div class="row" style="gap:6px"><span class="note">Selected (${U.selChk.size})</span><button class="b" data-bt="train">Train</button><button class="b" data-bt="test">Test</button><button class="b" data-bt="hold">Hold</button><button class="b" data-bt="exclude">Exclude</button><button class="b" id="selnone">clear selection</button></div>
   <div style="overflow-x:auto"><table class="fix" style="min-width:900px"><colgroup><col style="width:30px"><col style="width:62px"><col style="width:90px"><col style="width:96px"><col style="width:220px"><col><col style="width:78px"></colgroup>
   <tr><th><input type="checkbox" id="selall"></th><th>Study</th><th>Cohort</th><th>Patient key</th><th>Role</th><th>Status · recommendation</th><th>Calls / cSS</th></tr>
   ${vis.map(r=>{const e=eff(r),rec=r.recommendation,ch=P[r.study];
     const segs=["train","test","hold","exclude"].map(k=>`<span data-rs="${r.study}" data-r="${k}" style="padding:2px 7px;cursor:pointer;font-size:11.5px;${e===k?`background:${RL[k][1]};color:#fff`:""}${rec&&rec.kind===k&&e!==k?";outline:2px dashed var(--warn);outline-offset:-2px":""}">${RL[k][0]}${rec&&rec.kind===k?" ★":""}</span>`).join("");
     return `<tr${ch?' style="background:color-mix(in srgb,var(--acc) 9%,transparent)"':""}><td><input type="checkbox" data-ck="${r.study}" ${U.selChk.has(r.study)?"checked":""}></td><td><b>${esc(r.study)}</b></td><td class="note">${esc(r.cohort||"—")}</td>
      <td><input data-pk="${r.study}" value="${esc((ch&&ch.patient!==undefined)?ch.patient:r.patient)}" placeholder="PT-…" style="width:84px;min-width:0;padding:2px 5px"></td>
      <td><span style="display:inline-flex;border:1px solid var(--line);border-radius:7px;overflow:hidden">${segs}</span>${ch&&ch.role&&ch.role!==r.role?`<div class="note warn">${r.role} → ${ch.role} (pending)</div>`:""}</td>
      <td>${r.labels.map(l=>`<span class="pill ${LBC[l.kind]||""}" style="margin:1px;font-size:11px">${esc(l.text)}</span>${l.kind==="stale"?` <button class="b" data-stale="retrain" data-s="${r.study}" style="font-size:11px;padding:1px 7px">Retrain</button><button class="b" data-stale="hold" data-s="${r.study}" style="font-size:11px;padding:1px 7px">Hold</button><button class="b" data-stale="keep" data-s="${r.study}" style="font-size:11px;padding:1px 7px">Keep</button>`:""}`).join("")}
       ${rec&&e!==rec.kind?`<div class="note" style="margin-top:3px"><span class="pill warn" style="font-size:11px">★ ${rec.kind==="exclude"?"Exclude":"Hold"} recommended</span> ${esc(rec.why)} <button class="b" data-acc="${r.study}" data-k="${rec.kind}" style="font-size:11px;padding:1px 7px">Accept</button></div>`:""}</td>
      <td>${r.calls!=null?`${r.calls} / ${r.css}`:'<span class="mut">—</span>'}</td></tr>`}).join("")||'<tr><td colspan="7" class="mut">no studies</td></tr>'}</table></div>
   <div class="card" style="margin-top:10px;${pendN?"border-color:var(--acc)":""}"><h2>Pending changes (${pendN}) ${pendN?"— nothing has changed yet":""}</h2>
    ${pendN?`<table>${Object.entries(P).map(([k,v])=>{const r=rows.find(x=>x.study===k)||{};return `<tr><td style="width:70px"><b>${esc(k)}</b></td><td>${v.role&&v.role!==r.role?`${esc(r.role)} → <b>${esc(v.role)}</b>`:""}${v.patient!==undefined&&v.patient!==r.patient?` patient key → <b>${esc(v.patient||"(none)")}</b>`:""}${v.reason?` <span class="note">reason: ${esc(v.reason)}</span>`:""}${(r.labels||[]).some(l=>l.kind==="spent")&&v.role==="train"?' <span class="warn">spent test study: needs your confirmation</span>':""}</td><td style="width:60px"><button class="b" data-un="${k}" style="font-size:11px;padding:1px 7px">undo</button></td></tr>`}).join("")}</table>
    <div class="row"><input id="selnote" placeholder="note for this version (optional)" style="flex:1">${Object.keys(P).some(k=>(rows.find(x=>x.study===k)||{labels:[]}).labels.some(l=>l.kind==="spent")&&P[k].role==="train")?'<label><input type="checkbox" id="selspent"> I confirm moving spent test studies to Train</label>':""}</div>`:'<div class="note">Change roles above (one by one, ticked rows, or the quick buttons). Nothing is saved until you press Apply.</div>'}
    <div class="note" style="margin:6px 0">Apply checks: a reason for Hold / Exclude · the same patient may not be on both Train and Test · spent test studies need a confirmation. Every Apply creates a new selection version; older versions stay restorable; each trained model records the version it used.</div>
    <div class="row"><button class="b pri" id="selap" ${pendN?"":"disabled"}>Apply changes (creates v${(R.version||0)+1})</button><button class="b" id="seldis" ${pendN?"":"disabled"}>Discard</button><button class="b" id="selhist">History of versions…</button></div></div>`;
  const re=()=>selView(el);
  bindSeg("gate",async x=>{if(x==="1"&&await ask("Open the training gate?","While open, training can run (from the app, auto-train or the command line). Every open / close is logged.",[["no","Cancel"],["yes","Open","pri"]])!=="yes")return re();
    const r=await api("/api/sel/gate",{open:x==="1"});toast(r.ok?`training gate ${x==="1"?"opened":"closed"}`:esc(r.error),!r.ok);re()});
  bindSeg("autot",async x=>{await api("/api/sel/autotrain",{on:x==="1",threshold:+$("#athr").value||3});toast(`auto-train ${x==="1"?"on":"off"}`);re()});
  $("#athr").onchange=async e=>{await api("/api/sel/autotrain",{on:A.on,threshold:+e.target.value||3});toast("auto-train threshold saved")};
  bindSeg("self",x=>{U.selF=x;re()});
  el.querySelectorAll("[data-ck]").forEach(c=>c.onchange=()=>{c.checked?U.selChk.add(c.dataset.ck):U.selChk.delete(c.dataset.ck);re()});
  $("#selall").onchange=e=>{vis.forEach(r=>e.target.checked?U.selChk.add(r.study):U.selChk.delete(r.study));re()};$("#selnone").onclick=()=>{U.selChk.clear();re()};
  el.querySelectorAll("[data-rs]").forEach(b=>b.onclick=async()=>{await setRole(rows,[b.dataset.rs],b.dataset.r);re()});
  el.querySelectorAll("[data-bt]").forEach(b=>b.onclick=async()=>{await setRole(rows,[...U.selChk],b.dataset.bt);re()});
  el.querySelectorAll("[data-pk]").forEach(i=>i.onchange=()=>{const id=i.dataset.pk,r=rows.find(x=>x.study===id);U.pend[id]={...(U.pend[id]||{}),patient:i.value.trim()};if(U.pend[id].patient===r.patient&&!U.pend[id].role)delete U.pend[id];re()});
  el.querySelectorAll("[data-acc]").forEach(b=>b.onclick=async()=>{const r=rows.find(x=>x.study===b.dataset.acc);await setRole(rows,[r.study],b.dataset.k,r.recommendation.why.slice(0,120));re()});
  el.querySelectorAll("[data-un]").forEach(b=>b.onclick=()=>{delete U.pend[b.dataset.un];re()});
  el.querySelectorAll("[data-stale]").forEach(b=>b.onclick=async()=>{const s_=b.dataset.s,a=b.dataset.stale;
    if(a==="hold"){await setRole(rows,[s_],"hold","calls changed after training");return re()}
    if(a==="keep"){toast(`${s_}: kept — the existing model stays as it is (label stays until you retrain)`);const n=await api("/api/notif/list");const it=(n.items||[]).find(i=>i.key===`stale:${s_}`);if(it)await api("/api/notif/act",{id:it.id,op:"remove",minutes:1440});return}
    if(!G.open)return toast("the training gate is closed — open it first",1);
    if(await ask("Retrain with all current calls?","A new trained model (not active) is made from the Train studies of the current selection.",[["no","Cancel"],["yes","Retrain","pri"]])==="yes"){await api("/api/u/train",{});toast("training started")}});
  el.querySelectorAll("[data-q]").forEach(b=>b.onclick=async()=>{const q=b.dataset.q;const num=s=>+String(s).replace(/\D/g,"");
    let ids=[],role="";
    if(q==="coh-train"||q==="coh-test"){const c=$("#qcoh").value;ids=rows.filter(r=>r.cohort===c).map(r=>r.study);role=q==="coh-train"?"train":"test"}
    if(q==="m-train"){ids=rows.filter(r=>/^M\d+$/.test(r.study)&&num(r.study)>=1&&num(r.study)<=26).map(r=>r.study);role="train"}
    if(q==="m-test"){ids=rows.filter(r=>/^M\d+$/.test(r.study)&&num(r.study)>=27&&num(r.study)<=36).map(r=>r.study);role="test"}
    if(q==="rand"){const pool=rows.filter(r=>["train","test"].includes(eff(r)));const grp={};pool.forEach(r=>{const k=(P[r.study]&&P[r.study].patient)||r.patient||r.study;(grp[k]=grp[k]||[]).push(r.study)});
      const keys=Object.keys(grp).sort(()=>Math.random()-0.5);let n=0;const want=Math.max(1,Math.round(pool.length*0.2)),test=new Set();for(const k of keys){if(n>=want)break;grp[k].forEach(s=>test.add(s));n+=grp[k].length}
      await setRole(rows,pool.filter(r=>test.has(r.study)).map(r=>r.study),"test");await setRole(rows,pool.filter(r=>!test.has(r.study)).map(r=>r.study),"train");toast(`random split: ${test.size} test / ${pool.length-test.size} train (patients kept together)`);return re()}
    await setRole(rows,ids,role);re()});
  $("#seldis").onclick=()=>{U.pend={};re()};
  $("#selap").onclick=async()=>{const r=await api("/api/sel/apply",{changes:U.pend,note:($("#selnote")||{}).value||"",confirm_spent:!!($("#selspent")||{}).checked});
    if(r.ok){U.pend={};toast(`selection v${r.version} applied`);re()}else{$("#dlg").innerHTML=`<h2 class="warn">⚠ Not applied</h2><ul>${r.errors.map(e=>`<li>${esc(e)}</li>`).join("")}</ul><div class="acts"><button class="b pri">OK</button></div>`;$("#shade").style.display="flex";$("#dlg").querySelector("button").onclick=()=>$("#shade").style.display="none"}};
  $("#selhist").onclick=async()=>{const h=await api("/api/sel/versions");$("#dlg").innerHTML=`<h2>Selection versions</h2><div style="max-height:55vh;overflow:auto"><table>${h.versions.slice().reverse().map(v=>`<tr><td><b>v${v.version}</b>${v.version===h.current?" ★ current":""}</td><td class="note">${esc(v.at)} · ${esc(v.by)}${v.note?" · "+esc(v.note):""}<div>${Object.entries(v.changes||{}).map(([k,c])=>`${esc(k)} ${esc(c)}`).join("; ")||"—"}</div></td><td>${v.version!==h.current?`<button class="b" data-rv="${v.version}" style="font-size:11px">Restore</button>`:""}</td></tr>`).join("")||'<tr><td class="mut">no versions yet (manifest roles in force)</td></tr>'}</table></div><div class="acts"><button class="b pri" id="hclose">Close</button></div>`;
    $("#shade").style.display="flex";$("#hclose").onclick=()=>$("#shade").style.display="none";
    $("#dlg").querySelectorAll("[data-rv]").forEach(b=>b.onclick=async()=>{const r=await api("/api/sel/restore",{version:+b.dataset.rv});$("#shade").style.display="none";toast(r.ok?`restored as v${r.version}`:esc(r.errors.join("; ")),!r.ok);re()})}}

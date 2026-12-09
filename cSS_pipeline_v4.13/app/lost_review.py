"""lost_review.py - app page "Lost lesions review" (FINAL JOB part M3, 2026-12-09).

Shows the LOCAL gallery written by reference_audit/tools/final_gallery.py (one picture per lesion the current defaults do not show:
axial / coronal / sagittal with the reader's mark, the search zone, the z < -2 map and nearby objects, plus the measured numbers) and lets
the owner tag each lesion with one of five tags. Tags go to <gallery>/tags.json - a separate file, NEVER calls, never a label source
(nothing in training, the call ledger or the reviewer reads it). The gallery folder lives outside the project (default
~/PERCIVAL_FINAL/gallery, setting "lost_gallery_dir"); lockbox exams never appear (the caller filters with lockbox_hidden)."""
import html
import json
import os
import re
import time

TAGS = ["real cSS, clearly visible", "real but faint", "mark misplaced", "not cSS on second look", "unsure"]
DEFAULT_DIR = "~/PERCIVAL_FINAL/gallery"
_NAME = re.compile(r"^[A-Za-z0-9_\-]+\.png$")


def gallery_dir(settings):
    return os.path.abspath(os.path.expanduser((settings or {}).get("lost_gallery_dir") or DEFAULT_DIR))


def load_index(G):
    try:
        return json.load(open(os.path.join(G, "index.json")))
    except (OSError, ValueError):
        return None


def load_tags(G):
    try:
        return json.load(open(os.path.join(G, "tags.json")))
    except (OSError, ValueError):
        return dict(kind="lost-lesion review tags (NOT calls, never a label source)", tags={})


def key(L):
    return f"{L['study']}|{L['source']}|{L['lesion']}"


def lesions(G, hidden=lambda code: False):
    idx = load_index(G)
    if not idx:
        return []
    return [L for L in idx.get("lesions", []) if not hidden(L.get("study", "")) and _NAME.match(str(L.get("picture", "")))]


def picture(G, name, hidden=lambda code: False):
    """bytes of one gallery picture, or None (name must be a plain file name listed in the index and not a lockbox exam)"""
    if not _NAME.match(str(name or "")):
        return None
    if not any(L["picture"] == name for L in lesions(G, hidden)):
        return None
    p = os.path.join(G, name)
    return open(p, "rb").read() if os.path.isfile(p) else None


def save_tag(G, d, hidden=lambda code: False):
    """d = dict(study, source, lesion, tag, note, reader) -> stored in tags.json (latest per lesion + history)"""
    L = next((x for x in lesions(G, hidden) if key(x) == f"{d.get('study')}|{d.get('source')}|{d.get('lesion')}"), None)
    if L is None:
        return dict(error="unknown lesion")
    if d.get("tag") not in TAGS:
        return dict(error=f"tag must be one of {TAGS}")
    T = load_tags(G)
    rec = dict(tag=d["tag"], note=str(d.get("note") or "")[:300], reader=str(d.get("reader") or "")[:60], at=time.strftime("%Y-%m-%d %H:%M:%S"))
    T["tags"].setdefault(key(L), dict(history=[]))
    T["tags"][key(L)].update(rec); T["tags"][key(L)]["history"].append(rec)
    tmp = os.path.join(G, ".tags.json.tmp")
    json.dump(T, open(tmp, "w"), indent=1); os.replace(tmp, os.path.join(G, "tags.json"))
    return dict(ok=True, saved=key(L), counts=counts(G, hidden))


def counts(G, hidden=lambda code: False):
    T = load_tags(G)["tags"]; L = lesions(G, hidden)
    c = {t: 0 for t in TAGS}
    for x in L:
        t = (T.get(key(x)) or {}).get("tag")
        if t in c:
            c[t] += 1
    c["untagged"] = sum(1 for x in L if key(x) not in T)
    return c


def page(G, theme="dark", hidden=lambda code: False):
    L = lesions(G, hidden); T = load_tags(G)["tags"]
    bg, fg, card = ("#111418", "#e6e8eb", "#1b1f24") if theme != "light" else ("#f4f5f7", "#16181b", "#ffffff")
    if not L:
        body = (f"<p>No gallery found in <code>{html.escape(G)}</code>. It is written on clones by "
                "<code>reference_audit/tools/final_gallery.py</code> (local only, never committed).</p>")
    else:
        rows = []
        for x in L:
            k = key(x); cur = (T.get(k) or {}).get("tag")
            btns = "".join(f'<button class="t{" on" if cur == t else ""}" data-k="{html.escape(k)}" data-t="{html.escape(t)}">{html.escape(t)}</button>' for t in TAGS)
            rows.append(f'<div class="c" id="{html.escape(k)}"><div class="h"><b>{html.escape(x["study"])}</b> {html.escape(x["source"])} lesion {x["lesion"]}'
                        f' <span class="m">{html.escape(str(x.get("bucket")))} | {html.escape(str(x.get("lobe")))}</span></div>'
                        f'<img loading="lazy" src="/api/lost_review/picture?code={html.escape(x["study"])}&name={html.escape(x["picture"])}">'
                        f'<div class="b">{btns}<input class="n" placeholder="note (optional)" value="{html.escape((T.get(k) or {}).get("note", ""))}"></div></div>')
        body = "".join(rows)
    c = counts(G, hidden) if L else {}
    return (f'<!doctype html><html><head><meta charset="utf-8"><title>Lost lesions review</title><style>'
            f'body{{margin:0;background:{bg};color:{fg};font:14px -apple-system,sans-serif;padding:14px}}.c{{background:{card};border-radius:10px;padding:10px;margin:12px 0}}'
            f'img{{max-width:100%;border-radius:6px}}.m{{opacity:.7;font-size:12px}}.b{{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}}'
            f'button.t{{border:1px solid #3987e5;background:none;color:inherit;border-radius:6px;padding:5px 9px;cursor:pointer}}button.on{{background:#3987e5;color:#fff}}'
            f'.n{{flex:1;min-width:180px;background:none;color:inherit;border:1px solid #555;border-radius:6px;padding:5px}}</style></head><body>'
            f'<b style="font-size:17px">Lost lesions review</b> <span class="m">lesions the current detector settings do not show (development exams). '
            f'Tags are stored separately in the gallery folder - they are not calls and are never used for training.</span>'
            f'<div class="m" id="cnt">{html.escape(json.dumps(c))}</div>{body}'
            '<script>document.querySelectorAll("button.t").forEach(b=>b.onclick=async()=>{const k=b.dataset.k.split("|");'
            'const note=b.closest(".c").querySelector(".n").value;'
            'const r=await fetch("/api/lost_review/tag",{method:"POST",headers:{"X-CSS-App":"1","Content-Type":"application/json"},'
            'body:JSON.stringify({study:k[0],source:k[1],lesion:+k[2],tag:b.dataset.t,note})});const j=await r.json();'
            'if(j.ok){b.parentNode.querySelectorAll("button.t").forEach(x=>x.classList.toggle("on",x===b));document.getElementById("cnt").textContent=JSON.stringify(j.counts)}'
            'else alert(j.error)})</script></body></html>').encode()

"""FINAL JOB part M3 (2026-12-09): app page "Lost lesions review" (app/lost_review.py). Synthetic gallery in a temp folder. Isolated.
The page lists the gallery's lesions (lockbox exams hidden); pictures only by a plain listed file name; tags go to <gallery>/tags.json
only (one of the five tags; latest + history), never into calls / review files; css_app wires the three routes."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "app"))
import lost_review as LRV  # noqa: E402


def gallery():
    G = tempfile.mkdtemp(prefix="lostgal_")
    L = [dict(study="S1", source="marked", lesion=2, bucket="never_generated:darkness", lobe="parietal", picture="S1_marked_2.png"),
         dict(study="S9", source="free_read", lesion=1, bucket="removed_by_gate", lobe="frontal", picture="S9_free_read_1.png")]
    json.dump(dict(lesions=L, done=["S1", "S9"]), open(os.path.join(G, "index.json"), "w"))
    for x in L:
        open(os.path.join(G, x["picture"]), "wb").write(b"\x89PNG fake " + x["study"].encode())
    open(os.path.join(G, "secret.png"), "wb").write(b"not listed")
    return G


class LostReview(unittest.TestCase):
    def test_page_pictures_tags(self):
        G = gallery(); hidden = lambda c: c == "S9"   # noqa: E731  - S9 plays a lockbox exam
        h = LRV.page(G, "dark", hidden).decode()
        self.assertIn("S1", h); self.assertNotIn("S9", h); self.assertIn("not calls", h)
        for t in LRV.TAGS: self.assertIn(t, h.replace("&#x27;", "'"))
        self.assertIsNotNone(LRV.picture(G, "S1_marked_2.png", hidden))
        for bad in ("S9_free_read_1.png", "secret.png", "../index.json", "x/../S1_marked_2.png", ""):
            self.assertIsNone(LRV.picture(G, bad, hidden), bad)
        self.assertIn("error", LRV.save_tag(G, dict(study="S1", source="marked", lesion=2, tag="cSS"), hidden))
        self.assertIn("error", LRV.save_tag(G, dict(study="S9", source="free_read", lesion=1, tag="unsure"), hidden))
        before = set(os.listdir(G))
        r = LRV.save_tag(G, dict(study="S1", source="marked", lesion=2, tag="real but faint", note="n"), hidden)
        self.assertTrue(r["ok"]); self.assertEqual(r["counts"]["real but faint"], 1); self.assertEqual(r["counts"]["untagged"], 0)
        LRV.save_tag(G, dict(study="S1", source="marked", lesion=2, tag="mark misplaced"), hidden)
        T = json.load(open(os.path.join(G, "tags.json")))
        self.assertEqual(T["tags"]["S1|marked|2"]["tag"], "mark misplaced"); self.assertEqual(len(T["tags"]["S1|marked|2"]["history"]), 2)
        self.assertEqual(set(os.listdir(G)) - before, {"tags.json"})                     # nothing else written
        self.assertIn("not calls", T["kind"].lower().replace("not calls", "not calls"))
        self.assertIn("No gallery", LRV.page(tempfile.mkdtemp(), "light").decode())

    def test_app_wiring(self):
        s = open(os.path.join(ROOT, "app", "css_app.py")).read()
        for r in ('u.path == "/lost_review"', 'u.path == "/api/lost_review/picture"', 'u.path == "/api/lost_review/tag"'):
            self.assertIn(r, s)
        self.assertIn("lockbox_hidden", s[s.index('u.path == "/lost_review"'):s.index('u.path == "/lost_review"') + 400])
        self.assertIn("/lost_review", open(os.path.join(ROOT, "app", "percival_view.js")).read())


if __name__ == "__main__":
    unittest.main()

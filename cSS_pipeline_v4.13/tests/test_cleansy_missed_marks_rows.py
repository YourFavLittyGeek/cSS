"""One unreadable row in a study's missed-cSS file must not hide the expert marks after it. Synthetic data only."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import os
import sys
import unittest
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "scripts"), os.path.join(ROOT, "app"), os.path.join(ROOT, "unified_engine"), os.path.join(ROOT, "unified_score"), ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)


class TestMissedMarkRows(unittest.TestCase):
    def test_bad_row_skips_only_itself(self):
        import css_app; css_app.pg_init(); PG = css_app.PG; B = css_app.B
        sid = "MM1"; rd = os.path.join(B, "review"); os.makedirs(rd, exist_ok=True)
        for f in (f"{sid}_candidates.csv", f"{sid}_missed.csv"):   # the shared test project must not keep this broken study:
            self.addCleanup(lambda q=os.path.join(rd, f): os.path.exists(q) and os.remove(q))   # later tests rebuild every study in it
        pd.DataFrame([dict(cand_id=1, vox_i=10, vox_j=5, vox_k=5, volume_mm3=30.0)]).to_csv(os.path.join(rd, f"{sid}_candidates.csv"), index=False)
        rows = [dict(missed_id=i, reviewer="Reader X", time="2026-12-01 10:00:00", vox_i=v, vox_j=4, vox_k=4, x_mm=1, y_mm=2, z_mm=3,
                     plane="axial", slice=4, shape="point", points="[]", comment="", detector_fate="", context="")
                for i, v in ((1, 3), (2, "not-a-number"), (3, 7))]
        pd.DataFrame(rows).to_csv(os.path.join(rd, f"{sid}_missed.csv"), index=False)
        lab = PG.label_summary(sid)
        self.assertEqual(sorted(lab["missed_detail"]), ["missed_1", "missed_3"])
        self.assertEqual(lab["n_missed"], 2)


if __name__ == "__main__":
    unittest.main()

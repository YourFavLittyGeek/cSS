"""Every pinned source file matches its sha256 (provenance and imaging pins), so an unreviewed change to a pinned file fails the main suite."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # must stay first
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "unified_engine"))
from uengine import provenance as P, imaging as I          # noqa: E402


class SourcePins(unittest.TestCase):
    def test_provenance_pins(self):
        self.assertEqual(P.verify_sources(), [])

    def test_imaging_pins(self):
        self.assertEqual(I.verify_sources(), [])

    def test_pin_history_records_the_current_hash(self):
        for h in P.SOURCE_PIN_HISTORY:
            self.assertEqual(P.PINNED.get(h["file"], I.PINNED.get(h["file"])), h["new"], h["file"])


if __name__ == "__main__":
    unittest.main()

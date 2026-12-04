"""lockbox_evaluate.py - P0.5 command line for the sealed lockbox (no GUI route on purpose).

  status    : historical test-group classification (from percival/split/test_consultations.jsonl) + lockbox seal state.
              Read-only.
  seal      : seal a NEW cohort from a file of pseudonymous patient keys (one per line) + the pre-registered plan file.
              Writes only <CSS_BASE>/percival/lockbox/. Refuses development patients (current split).
  authorize : one-time authorisation of the final evaluation (frozen model hash from percival/registry/<v>/model.json,
              plan file whose sha256 must match the seal, named person, typed phrase). A second authorisation is refused.
              The metric computation itself is a later milestone (it needs the sealed reads); this records the opening.

Examples:
  python tools/lockbox_evaluate.py status --base ~/Percival_project
  python tools/lockbox_evaluate.py seal --base ~/Percival_project --patients lockbox_keys.txt --plan plan.json --by "<name>" --reason "..." --confirm "SEAL LOCKBOX"
  python tools/lockbox_evaluate.py authorize --base ~/Percival_project --model v004 --plan plan.json --by "<name>" --reason "..." --confirm "OPEN LOCKBOX ONCE"
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "unified_engine"))
from uengine.percival import lockbox as LB  # noqa: E402


def jlines(p):
    if not os.path.exists(p):
        return []
    with open(p) as f:
        return [json.loads(x) for x in f if x.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["status", "seal", "authorize"])
    ap.add_argument("--base", default=os.environ.get("CSS_BASE", os.path.expanduser("~/Percival_project")))
    ap.add_argument("--patients", default="")
    ap.add_argument("--plan", default="")
    ap.add_argument("--model", default="")
    ap.add_argument("--by", default="")
    ap.add_argument("--reason", default="")
    ap.add_argument("--confirm", default="")
    a = ap.parse_args(argv)
    B = os.path.abspath(os.path.expanduser(a.base))
    cons = jlines(os.path.join(B, "percival", "split", "test_consultations.jsonl"))
    if a.cmd == "status":
        S = LB.sealed(B)
        out = dict(historical_test_group=LB.historical_test_status(cons, S),
                   lockbox=dict(sealed=bool(S), n_patients=(S or {}).get("n_patients"), plan_sha256=(S or {}).get("plan_sha256"),
                                sealed_at=(S or {}).get("sealed_at"),
                                opened=any(e.get("kind") == "evaluation_authorized" for e in LB.events(B))))
        print(json.dumps(out, indent=1))
        return 0
    try:
        if a.cmd == "seal":
            with open(a.patients) as f:
                pts = [x.strip() for x in f if x.strip()]
            cur = (json.load(open(os.path.join(B, "percival", "split", "current.json"))) or {}).get("version") if os.path.exists(os.path.join(B, "percival", "split", "current.json")) else None
            dev = []
            if cur:
                asg = (json.load(open(os.path.join(B, "percival", "split", f"{cur}.json"))) or {}).get("assignment") or {}
                dev = [p for p, part in asg.items() if part == "development"]
            r = LB.seal(pts, a.plan, a.by, a.reason, a.confirm, base=B, development_patients=dev)
            print(json.dumps({k: v for k, v in r.items() if k != "patient_hashes"}, indent=1))
        else:
            mp = os.path.join(B, "percival", "registry", a.model, "model.json")
            if not os.path.exists(mp):
                raise LB.LockboxViolation(f"model {a.model} not in the registry")
            mh = (json.load(open(mp)) or {}).get("model_hash")
            print(json.dumps(LB.authorize_evaluation(mh, a.plan, a.by, a.reason, a.confirm, base=B), indent=1))
    except LB.LockboxViolation as e:
        print(f"REFUSED: {e}")
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())

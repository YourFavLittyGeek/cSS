"""vault_m_overlap.py - P0 follow-up 2, T8b: counts ORPHANED identity-vault entries (patients / studies the registry no longer
references, or patients in a backup but not in the current vault) and matches their patient keys against the Percival
partitions and the planned lockbox.

LIMITS (from app/identity.py, app/study_admin.py, app/css_app.py):
- the vault stores patients {uuid: mrn, name}, studies {uuid: accession, institution, dicom_study_uid, library_rel} and an
  audit history; it stores NO study code. Codes live only in the plaintext registry.
- studies brought in with "link" (cohort 'linked', how M-series studies entered) are written to patients.json only; they
  never get a registry or vault entry.
- so this tool CANNOT find M02-M11 identities and CANNOT detect a re-import (one person under an old M code and a current
  Study code): a re-import is invisible to it. It can only find orphaned entries.

RUN BY THE PROJECT OWNER ONLY. It decrypts the identity vault (and its backups) in memory with this Mac's device key,
READ-ONLY: it never writes the vault, the registry or anything inside the project. Output is COUNTS ONLY - no MRN, name,
accession, UID, study code or UUID is printed or written.

Leftover ("residue") patients = vault patients that the current registry does not reference, patients of vault studies the
registry does not reference, and patients present in a backup vault but absent from the current one. M02-M11 were removed
from the project, so any M02-M11 identity that survives must be residue. Each residue patient key (normalised MRN) is
matched against the patient keys of the current split's partitions and of the sealed lockbox (if any).

Usage (owner):
  ~/miniforge3/envs/css/bin/python reference_audit/tools/vault_m_overlap.py --base ~/Percival_project [--out <folder outside the project>]
"""
import argparse
import base64
import glob
import hashlib
import json
import os
import re
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(os.path.dirname(HERE))
VAULT_SCHEMA = "percival-identity-vault/1.0"
M_DEV = re.compile(r"\bM(0[2-9]|1[01])\b")


def norm(x):
    return re.sub(r"\s+", " ", str(x or "").strip()).upper()


def decrypt(path):
    """read-only decryption of one device-key vault file (same method as app/identity.py _read_local)"""
    sys.path.insert(0, os.path.join(PKG, "app"))
    import keystore as KS
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    with open(path, "rb") as f:
        h = json.loads(f.read())
    if h.get("schema") != VAULT_SCHEMA or (h.get("kdf") or {}).get("name") != "device_key":
        raise ValueError("not a device-key identity vault")
    st = KS.store()
    if st is None:
        raise RuntimeError("no key store on this computer")
    key = st.get(h["kdf"]["key_id"])
    if key is None:
        raise RuntimeError("the device key is not in this computer's key store")
    return json.loads(AESGCM(key).decrypt(base64.b64decode(h["nonce"]), base64.b64decode(h["data"]), VAULT_SCHEMA.encode()))


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def guarded_files(B):
    """the vault, every vault backup and the identity registry: hashed before and after the run"""
    return ([os.path.join(B, "private", "identity_vault.local.enc")] + sorted(glob.glob(os.path.join(B, "private", "vault_backups", "*")))
            + [os.path.join(B, "app_data", "identity", "registry.json")])


def strings(x):
    if isinstance(x, dict):
        for k, v in x.items():
            yield str(k)
            yield from strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from strings(v)
    elif isinstance(x, str):
        yield x


def analyse(current, backups, registry, assignment, lockbox_keys=None):
    """counts only. current / backups: decrypted vault dicts; registry: app_data/identity/registry.json;
    assignment: {patient_uuid: partition} of the current split; lockbox_keys: set of normalised MRNs or None (none sealed)"""
    Rp, Rs = registry.get("patients") or {}, registry.get("studies") or {}
    Vp, Vs = current.get("patients") or {}, current.get("studies") or {}
    key_of = {u: norm(p.get("mrn")) for u, p in Vp.items()}
    part_keys = {}
    for u, part in assignment.items():
        k = key_of.get(u)
        if k:
            part_keys.setdefault(part, set()).add(k)
    study_patient = {u: s.get("patient_uuid") for u, s in Rs.items()}
    orphan_p = [u for u in Vp if u not in Rp]
    orphan_s = [u for u in Vs if u not in Rs]
    residue = {}                                   # source -> list of patient keys
    residue["vault_patient_not_in_registry"] = [key_of[u] for u in orphan_p]
    residue["patient_of_vault_study_not_in_registry"] = [key_of.get((Vs[u] or {}).get("patient_uuid"), "") for u in orphan_s]
    out = dict(current_vault=dict(patients=len(Vp), studies=len(Vs), history=len(current.get("history") or []),
                                  history_entry_types=dict(Counter(str(h.get("action") or h.get("field") or "?") for h in current.get("history") or [])),
                                  patients_not_in_registry=len(orphan_p), studies_not_in_registry=len(orphan_s),
                                  strings_naming_M02_M11=sum(1 for s in strings(current) if M_DEV.search(s)),
                                  patients_without_key=sum(1 for k in key_of.values() if not k)),
               registry=dict(patients=len(Rp), studies=len(Rs), studies_mapped_to_patients=sum(1 for v in study_patient.values() if v)),
               backups=[])
    cur_keys = set(k for k in key_of.values() if k)
    for i, b in enumerate(backups):
        bp = b.get("patients") or {}
        gone = [norm(p.get("mrn")) for u, p in bp.items() if u not in Vp]
        gone_key = [k for k in gone if k and k not in cur_keys]
        residue[f"backup_{i + 1}_patient_absent_from_current"] = gone
        out["backups"].append(dict(patients=len(bp), studies=len(b.get("studies") or {}), patients_absent_from_current=len(gone),
                                   of_which_key_absent_from_current=len(gone_key),
                                   strings_naming_M02_M11=sum(1 for s in strings(b) if M_DEV.search(s))))
    res_keys = set(k for L in residue.values() for k in L if k)
    out["residue"] = dict(by_source={k: len(v) for k, v in residue.items()}, distinct_patient_keys=len(res_keys),
                          without_key=sum(1 for L in residue.values() for k in L if not k))
    out["overlap_of_residue_patient_keys"] = {f"partition_{p}": len(res_keys & ks) for p, ks in sorted(part_keys.items())}
    out["overlap_of_residue_patient_keys"]["planned_lockbox"] = ("no lockbox sealed: no planned lockbox cohort exists" if lockbox_keys is None
                                                                 else len(res_keys & lockbox_keys))
    out["partition_sizes"] = {p: len(ks) for p, ks in sorted(part_keys.items())}
    if not res_keys and not out["current_vault"]["strings_naming_M02_M11"] and not any(b["strings_naming_M02_M11"] for b in out["backups"]):
        out["verdict"] = ("NO ORPHANED ENTRY: the vault holds no residue patient and no M02-M11 string. This does not show the absence of "
                          "M02-M11 patients: the vault never held M-coded identities, and a re-import is invisible to this tool")
    else:
        out["verdict"] = ("ORPHANED ENTRIES FOUND: residue patient keys exist. They cannot be tied to M02-M11 (the vault stores no study "
                          "codes; linked M studies never had vault entries); the overlap counts describe orphans only")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.path.expanduser("~/Percival_project"))
    ap.add_argument("--out", default="")
    a = ap.parse_args(argv)
    B = os.path.realpath(os.path.expanduser(a.base))
    if a.out:
        o = os.path.realpath(os.path.expanduser(a.out))
        if o == B or o.startswith(B + os.sep):
            sys.exit("refusing: --out must be outside the project")
    files = guarded_files(B)
    before = {p: sha256(p) for p in files}
    registry = json.load(open(os.path.join(B, "app_data", "identity", "registry.json")))
    splits = sorted(glob.glob(os.path.join(B, "percival", "split", "v*.json")))
    assignment = (json.load(open(splits[-1])).get("assignment") or {}) if splits else {}
    current = decrypt(os.path.join(B, "private", "identity_vault.local.enc"))
    backups = [decrypt(p) for p in sorted(glob.glob(os.path.join(B, "private", "vault_backups", "*.enc")))]
    lockbox_keys = None                            # sealed.json stores salted hashes of patient UUIDs; none is sealed today
    if os.path.exists(os.path.join(B, "percival", "lockbox", "sealed.json")):
        sys.exit("a lockbox is sealed: extend this tool to match its patients before running (not needed today)")
    out = analyse(current, backups, registry, assignment, lockbox_keys)
    del current, backups
    files_after = guarded_files(B)
    after = {p: sha256(p) for p in files_after if os.path.exists(p)}
    changed = sorted(os.path.basename(p) for p in set(before) | set(files_after) if before.get(p) != after.get(p))
    if changed:
        print("REFUSED: identity files changed during the run (nothing written): " + ", ".join(changed), file=sys.stderr)
        return 6
    out.update(tool="vault_m_overlap/1.1", split=os.path.basename(splits[-1]) if splits else None, counts_only=True,
               file_integrity=[dict(file=os.path.relpath(p, B), sha256_before=before[p], sha256_after=after[p]) for p in files])
    txt = json.dumps(out, indent=1)
    print(txt)
    if a.out:
        os.makedirs(o, exist_ok=True)
        with open(os.path.join(o, "vault_m_overlap.json"), "w") as f:
            f.write(txt)
    return 0


if __name__ == "__main__":
    sys.exit(main())

# Measurement validation report

## Pre-registered rule

The Revision 1 rule is inherited:
- **KEEP** requires test–retest ICC ≥ 0.90 and slice-3 mm ICC ≥ 0.75.
- **RESTRICT** applies if the slice-2 mm ICC is ≥ 0.75.
- Otherwise **EXCLUDE**, and also EXCLUDE when a validity bias is ≥ 1 mm.
- **NOISE-ROBUST** additionally requires ICC ≥ 0.5 at noise 0.12.

The admission set used by the models is the v1 phantom verdicts (34 features). The v3 verdicts are a falsification
check only. They were not used for admission, to avoid tuning on the independent generator.

## Results

- **Admitted:** 34 features, listed in `run_log.txt`.
- **Thickness:** m_thickness bias +2.9 mm, r_thick_n_mm bias +4.5 mm. Both remain EXCLUDE on validity.
- **v3 disagreements with v1 verdicts:**
  - EXCLUDE on v3: r_tan_aniso, r_normal_compact, wr_normal_compact.
  - Downgraded to RESTRICT on v3: wr_mass_log, wr_wid_mm, ll_mass_log, r_depth_sd.
- **Phantom verdicts do not fully transfer to new anatomy.** This is the central measurement finding. It directly
  motivates real-data re-validation (REAL_MRI_READINESS §3).

## Deviations

- The examination of RESTRICT features in the gate uses the v1 verdicts as registered.
- The v3 verdicts are reported, not used.

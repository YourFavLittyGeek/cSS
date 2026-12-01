# Signal-deficit validation report

## Definition

d(x) = 1 − I(x) / B(x). B is the laminar background, a robust profile in surface-distance shells. Revision 2 changes the
background as follows:

1. **Noise-scaled exclusion** max(0.08, 3σ_R). This removes the low-SNR upward bias (MATHEMATICAL_RELIABILITY §2).
2. **Re-centring:** d ← d − median(d beyond 10 mm).
3. **Noise-floored support:** thr = max(0.25·peak, 2.5·σ(d_s)).
4. **Wiener weights:** w = d₊³/(d₊² + σ_d²). This suppresses noise-level voxels without a hard cut.
5. **Local-laminar mass** within a 10 mm sphere (ll_*), to tolerate varying cortical thickness.

## Checks

| check | result |
|---|---|
| Lesion-free bias at low SNR | removed (unit test; median d ≈ 0) |
| Mass stable across SNR on the same phantom | |Δ| < 0.5 log units (test); phantom median −0.12 |
| v1 phantom ICC (wr_*, ll_mass_log) | KEEP and noise-robust, all 7 |
| v3 independent anatomy ICC | wr_len, wr_depth, wr_csf **KEEP**; wr_mass, wr_wid, ll_mass **RESTRICT (≤ 2 mm)**; wr_normal_compact **EXCLUDE** |
| **H4: lesion-free folded cortex with varying thickness** | **FAILS.** Median spurious wr_mass 3.13 vs cSS 3.60. Correlation with thickness range 0.73 (global laminar) and 0.74 (local laminar). |

## Interpretation

The deficit field is **valid where its model is valid**: laminar tissue whose intensity depends on surface distance only.
On the v3 anatomy, cortical thickness varies between 1.5 and 4 mm. A fixed-distance shell then mixes grey and white
matter, and B is wrong. That error appears as a deficit of the same order as a real lesion.

The local-laminar variant (10 mm sphere) **did not fix it** (ρ 0.74), so the hypothesis that local estimation is
sufficient is falsified. A thickness-aware background, B(s/t(p)) with t measured independently, is the obvious next step.
Revision 1 showed, however, that t is not identifiable below the PSF. This is an unresolved structural limitation.

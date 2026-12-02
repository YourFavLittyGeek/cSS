# V. Percival vs SHiVAi / SHIVA-CMB: architecture and pipeline comparison

Sources:
- **Percival:** baseline `3466ecb` (`docs/implementation_2026-11-28/ARCHITECTURE_REPORT.md`, `HANDOVER.md`, code) [V].
- **SHiVAi / SHIVA-CMB:** the READMEs of github.com/pboutinaud/SHiVAi and github.com/pboutinaud/SHIVA_CMB, read 2026-12-02 [V from README].
- **Paper:** Tsuchida et al., *Sci Rep* 14:30901 (2024). **Not opened**, so its training-set size and reported metrics are unknown here [U].

**Different targets.** SHIVA-CMB segments **cerebral microbleeds** (small round foci). Percival detects and grades **cortical superficial siderosis** (cSS: curvilinear, gyral, surface-following). Nothing in either README says SHIVA handles siderosis. The comparison is therefore about design, not a head-to-head accuracy contest.

## 1. Architecture

| Aspect | Percival | SHIVA-CMB / SHiVAi |
|---|---|---|
| Core detector | **ALBUS**: hand-engineered 3-D mathematical detector (`detect_css.py`): ridge/dark-core candidates, cortex/sulcal compartments from the parcellation, rule tiers, dark map, extent outline | **3-D ResUNet** (v5: ResUnet3D-8.7.2, ~8.4 M parameters) predicting voxel probabilities |
| Learning | Modular. **NOX** (30 quantitative measures), **LUMOS** (patch/CNN appearance model), **PERCIVAL CORE** (the only combiner, nested CV, calibration, locked test) | End-to-end segmentation. **5-fold ensemble** averaged |
| Unit of decision | A **candidate object** with a score (0–100), a grade and a patient-level decision | Voxel mask, then clusters |
| Human in the loop | Central: blind expert review, calls, missed-cSS marks, outline correction, re-detection of marks, SHADOW governed features | None in the pipeline (inference tool) |
| Memory / provenance | **PENSIEVE**: expert-vs-AI tables, per-study manifests, model registry with human promotion | Output folders plus a PDF report. No review or learning history |
| Model status | Learned parts are small-n and **not yet accepted** (v002: slope 2.31, patient AUC unreliable) | Pretrained, published, versioned models (v1/v2/v5) |

## 2. Pipeline

| Step | Percival | SHiVAi (CMB) |
|---|---|---|
| Input | SWI (plus T1/FLAIR for anatomy), DICOM import with series detection and repair | SWI (T2*GRE also usable), NIfTI or DICOM via dcm2niix. T1 optional for registration |
| Anatomy | SynthSeg or recon-all (FreeSurfer 8.2), with pathway rules and fallbacks | SynthSeg/FreeSurfer parcellation or an AI brain mask |
| Registration | Rigid SWI → T1 | ANTs SWI → T1 |
| Normalisation | Robust-SD intensity statistics inside the brain/cortex, native resolution | Resample to 1 mm iso, crop to 160×214×176, min–max scaled to the 99th percentile |
| Detection | Rule-based candidates + NOX/LUMOS scoring + CORE fusion | Ensemble probability map, threshold (0.5) + minimum cluster size |
| Localisation | Cortex/sulcal/hemisphere compartments, mid-sagittal plane, 3-D morphology | MARS-scale regions via SynthSeg (with hemisphere, cerebellum and brainstem splitting in v0.6.4) |
| Output | Candidate maps, scores, grade, review workstation, xlsx, provenance | Segmentation, a cluster census (label, size, region), `Shiva_report.pdf` |
| Runtime | macOS desktop app, CPU, single user (Windows/Linux-worker plan in reports D/R) | Linux + GPU (≥ 9 GB VRAM recommended; CPU possible), Docker/Apptainer, Nipype, SLURM |
| Licence | Private research code | Code AGPLv3. Models CC BY-NC-SA 4.0, "not for clinical purposes" |

## 3. Where each one is stronger

**SHIVA-CMB is stronger at:**
1. **Learned image representation from large multi-source data.** It was trained on multi-site SWI and T2*GRE (per the paper title). Percival's learned parts are trained on dozens of local patients.
2. **Deployment and scale:** containers, Nipype, SLURM, GPU batch inference, and a one-command run. This is exactly what Percival's Linux-worker plan still has to build.
3. **Reproducible packaged models:** versioned weights and an ensemble, with a standard preprocessing contract.
4. **Ready-made reporting:** regional census (MARS) and a PDF report per subject.
5. **The breadth of the SHiVAi suite:** PVS, WMH, CMB and lacunes in one framework.

**Percival is stronger at:**
1. **Task fit for cSS.** Siderosis is thin, surface-following and gyral. Percival models it explicitly (cortex/sulcal compartments, ridge cores, extent, 3-D morphology, mimic rules). SHIVA has no siderosis model.
2. **Interpretability:** every candidate has measurable reasons (NOX's 30 features, ALBUS rules, extent outline). A U-Net gives a probability map.
3. **Scientific safeguards:** patient-level splits, nested CV, within-fold calibration, a locked test cohort, like-for-like comparison with ALBUS, a no-harm rule, and missing data kept as missing.
4. **Expert-in-the-loop learning and ground truth:** blind review, missed-lesion marks, outline correction (Dice/HD95 reference masks), adjudication-ready ledgers.
5. **Provenance and governance:** Pensieve, the registry with human promotion, SHADOW for controlled feature proposals.
6. **Data efficiency:** the rule-based core works with no training data. The learned modules are adopted only when shown to improve.

**Both are weak or unknown at:**
- External validation of Percival (none yet).
- SHIVA's numbers (not read here).
- Neither handles both CMB and cSS jointly.

## 4. Useful ideas from SHIVA for Percival (proposals only; frozen-science rules apply)
- **A CMB/cSS mimic channel:** run SHIVA-CMB as a separate, read-only **SHADOW** feature, e.g. "candidate overlaps a CMB cluster". Adopt it into NOX only through the paired no-harm validation. Check the licence (CC BY-NC-SA: non-commercial, share-alike) first.
- **Packaging pattern:** Apptainer + Nipype/SLURM as a reference design for the Linux workers (report R).
- **Report pattern:** a regional census and a per-study PDF as a template for Percival exports.
- **No change to ALBUS/NOX/LUMOS/CORE during the migration (D8).** This is only a candidate for a later, separately approved experiment.

# G. Multiple Training Dataset Architecture [R]

## 1. Model
- A **dataset** is a named, owned container. A **dataset version** is an immutable snapshot: a list of `(study_id, processing_run_id, annotation_set_revision, feature_version)` references plus a partition table. **No imaging is copied.** Members point to published vault objects.
- A study can belong to any number of datasets. Membership is versioned (`dataset_members.version_id`).

```mermaid
erDiagram
  DATASET ||--o{ DATASET_VERSION : has
  DATASET_VERSION ||--o{ MEMBER : lists
  MEMBER }o--|| STUDY : references
  MEMBER }o--|| PROCESSING_RUN : "pinned output"
  MEMBER }o--|| ANNOTATION_SET : "pinned labels"
  DATASET_VERSION ||--o{ PARTITION : "patient-level groups"
  EXPERIMENT }o--|| DATASET_VERSION : trains_on
  EXPERIMENT ||--o{ ARTIFACT : produces
  MODEL_VERSION }o--|| EXPERIMENT : from
```

## 2. Per-version fields
ID, owner, permissions, purpose (e.g. ALBUS-math, NOX-features, LUMOS-patterns, fusion, external validation), inclusion/exclusion criteria (machine-readable plus text), annotation eligibility (expert role, finalized only, which is the current rule), processing version, feature version, patient-group assignments, a `parent_version`, and the snapshot manifest hash.

## 3. Leakage safeguards
- **Partitions are assigned per patient (RID), never per study or candidate.** This reuses `uengine/percival/validation.py` stratified patient folds and the balanced locked test group (`split.balance`, hash order) [V in the baseline].
- **Global locked cohorts:** a patient placed in a sealed test or external-validation cohort is registered in a `sealed_patients` table. Creating a development version that includes them is **refused** unless the PI records an override, which is logged.
- Every test consultation is counted against a milestone. This keeps the baseline rule "every test consultation uses the milestone".
- Missing data stays NULL with a `missing_reason`. It never defaults to negative. The baseline's like-for-like rule (ALBUS on the same candidates) is kept.

## 4. Experiment record (mandatory before a run starts)
Dataset version, partition, seed, model architecture and hyperparameters, preprocessing/pathway version, feature definitions version, git commit (must be clean), environment lock hash, worker image digest. Outputs: metrics (fold, nested, test at candidate, patient and lesion level), checkpoint SHA-256 values, validation report. Experiments are namespaced by owner, so two researchers can never write to the same experiment folder.

## 5. Promotion
`development → candidate → validated → (production | retired)`. Validation is a separate approved job on a sealed cohort. Approval needs the model approver plus the PI, and the promoter must not be the author. This extends today's human-only promotion (`registry.py`).

## 6. Scientific identity
The datasets are organised **by purpose, not by new architectures**. ALBUS, NOX, LUMOS and PERCIVAL CORE stay as they are in `uengine/percival/*`. Only the data source changes, from project folders to dataset-version references.

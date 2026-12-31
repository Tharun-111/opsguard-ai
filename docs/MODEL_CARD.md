# Model card: BGL annotation ranking study

**Artifact:** `artifacts/sample_evaluation.json`; selected model:
message-plus-metadata logistic regression, with hashed normalized message
features and categorical metadata. No trained weights are publicly served or
used by the fictional operations interface.

**Intended use:** educational and portfolio demonstration of reproducible,
temporally separated log-annotation classification.

**Out of scope:** identifying current operational outages; predicting future
failures; asserting diagnoses, causes or recommended remediation; applying
the model to the unrelated fictional demonstration; making staffing,
financial or safety decisions.

**Data:** official LogHub BGL 2k sample, fetched from a pinned upstream commit;
SHA-256 checked. Dates 2005-06-03—2006-01-03, 2,000 records, 143 non-dash
annotation labels. The full BGL archive was not retrieved (403). Data and
attribution are detailed in [DATA_LICENSE.md](DATA_LICENSE.md).

**Training/evaluation:** target is a non-dash first-field annotation. Features
exclude the target, timestamp and node labels. Date boundaries define the
train/validation/test split; transformations and fitting are training-only,
validation AP selects the model, validation F2 selects the decision threshold,
and test is held out. See the aggregate file for exact dates, counts,
thresholds and subgroup diagnostics.

| Held-out model | AP | Precision | Recall | Positives | FP |
|---|---:|---:|---:|---:|---:|
| Severity-rate baseline | 0.3103 | 0.3103 | 1.0 | 9 | 20 |
| Message + metadata | 1.0 | 0.6429 | 1.0 | 9 | 5 |

**Limitations:** nine positive test labels are a very small denominator. The
labels relate to already-emitted events and may reflect text/metadata patterns.
The old and sparse sample does not establish deployment accuracy, causality,
calibration, performance on modern systems or anomaly detection in another
domain. Normalization is limited and does not guarantee sensitive information
removal. The project publishes only aggregate metrics and separately authored
fictional events.

**Before production:** obtain authorized representative data; define incident
ground truth independently of existing alert annotations; evaluate prospective
time and system holdouts, template leakage, calibration, confidence intervals,
cost and error slices; protect telemetry and deploy a scoped, monitored
human-in-the-loop workflow.

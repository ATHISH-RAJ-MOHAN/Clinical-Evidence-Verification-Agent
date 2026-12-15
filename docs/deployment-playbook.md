# Forward deployment playbook (illustrative)

## Discovery

- Map how a facility receives an upstream alert, reviews the resident chart and documents its response. Identify the clinical owner, IT owner and integration owner.
- Agree on what evidence is useful, what source metadata must remain visible, and how missing or conflicting observations are handled. Never equate an absent observation with a normal finding.
- Identify source systems, data owners, patient identity mapping, time zones, timestamps, units, allowable processing and retention requirements.

## Pilot readiness

- Use a sandbox and synthetic or appropriately authorized test data. Do not connect this prototype to real systems.
- Define patient and facility scoping, authenticated access, role-based authorization, logging, encryption, secrets handling and monitoring before any real deployment.
- Map approved EHR fields into a normalized observation model. A production adapter could use approved HL7/FHIR or vendor APIs, depending on actual access and customer requirements.
- Test malformed feeds, duplicate observations, late arrivals, missing values, inconsistent units and patient mapping errors. Define explicit exception routing and a rollback plan.

## Acceptance and evaluation

| Measure | Proposed definition |
|---|---|
| Source grounding | Fraction of displayed claims matching authorized source records |
| Evidence completeness | Fraction of expected relevant records retained in curated cases |
| Data-quality detection | Recall and false positive rate on labeled missing/stale/conflict fixtures |
| Scope violations | Count of unauthorized cross-patient or cross-facility outputs; target zero in testing |
| Review efficiency | Time to find supporting evidence compared with the existing workflow, evaluated with staff |
| Reliability | API success rate, latency, and fallback behavior under integration outages |

Use clinician-reviewed test cases before any clinical pilot. These are proposed measures, not measured clinical outcomes or claims of product performance.

## Rollout and feedback

Start in read-only shadow mode after approvals. Compare evidence results with the existing workflow. Keep clinical decisions and EHR write-back outside this demo. Collect feedback from clinical and operational stakeholders, log data-quality issues, and maintain a reusable mapping/configuration playbook for subsequent facilities.

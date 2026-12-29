# ForenRecover v1.0.0

## Release classification

Research laboratory prototype for digital forensics
and isolated ransomware recovery validation.

All experimental evidence and incident simulations
use synthetic laboratory data.

## Verified experimental results

| Metric | Result |
| --- | ---: |
| Synthetic forensic cases | 3 |
| Evidence items verified | 100 |
| Custody chains verified | 100 |
| Custody records | 400 |
| Timeline events | 100 |
| Temporal associations | 97 |
| Formal recovery drills | 3 |
| Recovered files | 100/100 |
| Historical recovery success rate | 100% |
| Backend automated tests | 572 |
| Frontend automated tests | 39 |
| Total automated tests | 611 |

The regression tests passed before the final CLI
report destination correction. The corrected CLI
was subsequently tested separately.

## Installation and reproduction

Follow `docs/setup/INSTALLATION.md`.

New synthetic dataset reports are written to:

`lab/recovery_workspace/synthetic_dataset_report.json`

The original historical report remains at:

`reports/synthetic_dataset_report.json`

The historical report describes the original
experiment, not a newly initialized database.

Newly generated case and evidence identifiers
may differ from the historical identifiers.

Duplicate generation is rejected when cases,
synthetic source files or a runtime report
already exist.

The corrected CLI reproduced 3 cases,
100 evidence items, 100 timeline events,
97 temporal associations and 100 verified
custody chains in an isolated temporary project.

Existing installed dependencies were reused.
A clean-machine dependency installation was
not independently performed.

## Recovery measurement limitations

Historical recovery experiments used an isolated
Ubuntu VirtualBox clean-room environment.

Nominal end-to-end recovery durations include
operator activity and cross-machine clock uncertainty.

Guest measurements were transcribed from terminal
output rather than independently imported and
hash-verified on the Windows host.

A fresh installation does not automatically
reproduce the historical recovery experiments.

## Security and distribution

The application implements role-based access
control, Argon2id password hashing, server-side
sessions, CSRF protection and security audit logging.

This research prototype is not production-certified.

Runtime databases, evidence vaults, passwords,
backup repositories, virtual machines and private
safety backups are excluded from source distribution.

No open-source license has been selected.
Public distribution requires appropriate authorization.

## Acceptance records

- `reports/phase_14_system_acceptance.json`
- `reports/phase_15_git_security_acceptance.json`
- `reports/phase_15_release_compatibility.json`

The 17 original documentation files retain their
historical acceptance fingerprints.

These release notes clarify the corrected runtime
report destination without rewriting historical
documentation or experimental reports.

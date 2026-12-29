# Formal Recovery Experiments

## 1. Experimental Objective

Evaluate whether encrypted backups can restore
disposable synthetic files in an isolated recovery
environment with independent integrity verification.

## 2. Experimental Environment

- Windows 11 host.
- Restic 0.20.0 backup engine.
- Oracle VirtualBox.
- Ubuntu clean-room guest.
- Offline recovery media.
- SHA-256 and file-size verification.

## 3. Methodology

1. Generate disposable synthetic recovery files.
2. Build an expected-file integrity manifest.
3. Create an encrypted Restic snapshot.
4. Verify repository integrity.
5. Simulate file impact in a separate incident workspace.
6. Preserve the original synthetic source files.
7. Transfer recovery materials using offline media.
8. Verify guest isolation.
9. Restore the selected snapshot.
10. Compare restored files with the expected manifest.
11. Record recovery timing and integrity results.

No real ransomware or destructive malware was executed.

## 4. Incident Impact and Restoration

| Drill | Expected | Unavailable | Altered | Unchanged | Restored |
|---|---:|---:|---:|---:|---:|
| DRILL-001 | 40 | 14 | 13 | 13 | 40 |
| DRILL-002 | 30 | 10 | 10 | 10 | 30 |
| DRILL-003 | 30 | 10 | 10 | 10 | 30 |
| Total | 100 | 34 | 33 | 33 | 100 |

## 5. Recovery Integrity Results

- Formal experiments completed: 3.
- Repositories verified: 3.
- Expected files: 100.
- Verified restored files: 100.
- Historical recovery success: 100 percent.

The recorded restoration results reported no missing,
modified or unexpected restored files.

## 6. Experimental Interpretation

The tested backup snapshots successfully restored
all expected files in the synthetic laboratory workload.

The experiment does not establish recovery performance
for large enterprise datasets or real ransomware attacks.

## 7. Measurement Provenance

Guest recovery results were transcribed from terminal
output by the operator. The original guest report was
not independently imported and hash-verified on the host.

Final repository checks did not repeat the original
clean-room restoration experiments.

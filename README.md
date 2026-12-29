# ForenRecover

### Digital Forensics and Ransomware Recovery Platform

![Version](https://img.shields.io/badge/version-1.0.0-blue)
![Python](https://img.shields.io/badge/Python-3.13-blue)
![FastAPI](https://img.shields.io/badge/backend-FastAPI-009688)
![React](https://img.shields.io/badge/frontend-React-61DAFB)
![Tests](https://img.shields.io/badge/automated_tests-611_passed-brightgreen)
![Recovery](https://img.shields.io/badge/lab_recovery-100%25-brightgreen)
![Scope](https://img.shields.io/badge/scope-research_prototype-orange)

ForenRecover is a digital forensic investigation and isolated
ransomware recovery research platform. It integrates forensic
evidence management, cryptographic integrity verification,
chain-of-custody tracking, timeline reconstruction, encrypted
backup repositories and controlled clean-room recovery.

The platform was developed as a cybersecurity research and
development internship project associated with RedKross
Research Foundation.

All experiments use synthetic evidence and disposable laboratory
files. No real malware is executed.

---

## Table of Contents

- [Project Overview](#project-overview)
- [Objectives](#objectives)
- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [Technology Stack](#technology-stack)
- [Experimental Results](#experimental-results)
- [Recovery Experiments](#recovery-experiments)
- [Security Architecture](#security-architecture)
- [Role-Based Access Control](#role-based-access-control)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [API Overview](#api-overview)
- [Testing and Validation](#testing-and-validation)
- [Research Limitations](#research-limitations)
- [Responsible Use](#responsible-use)

---

## Project Overview

Digital forensic investigations require trustworthy evidence,
traceable handling procedures and reliable reconstruction of
security incidents. Ransomware recovery additionally requires
verified backups, isolated restoration and independent integrity
checks.

ForenRecover combines these requirements into a unified
laboratory platform for investigating synthetic security
incidents and evaluating controlled recovery workflows.

## Objectives

- Preserve digital evidence through SHA-256 integrity verification.
- Maintain traceable, hash-linked chain-of-custody records.
- Reconstruct incident timelines from structured forensic evidence.
- Identify temporal associations between security events.
- Create and validate encrypted backup repositories.
- Simulate file availability and integrity impacts safely.
- Restore synthetic files inside an isolated Ubuntu virtual machine.
- Measure recovery point age and recovery execution times.
- Enforce authenticated access and role-based authorization.
- Present investigation and recovery results through a web dashboard.

## Key Features

### Digital Forensics

- Investigation case creation and lifecycle management.
- Evidence acquisition and metadata registration.
- SHA-256 hashing and file-size verification.
- Dedicated evidence vault.
- Evidence tamper detection.
- Hash-linked custody records.
- Append-only custody controls at the application database level.
- JSON, CSV and JSONL timeline event extraction.
- Chronological event reconstruction.
- Configurable temporal correlation windows.

### Backup and Recovery

- Encrypted Restic backup repositories.
- Snapshot creation and repository integrity checks.
- Non-destructive synthetic incident simulation.
- Independent expected-file manifests.
- Offline recovery media.
- Isolated Ubuntu clean-room restoration.
- Restored-file SHA-256 and size verification.
- Recovery point age and nominal recovery time reporting.

### Security and Administration

- Argon2id password hashing.
- Opaque session tokens with hashed server-side storage.
- Session expiration and revocation.
- HttpOnly and SameSite session cookies.
- CSRF protection.
- Trusted-origin validation.
- Login rate limiting.
- Role-based access control.
- Authenticated investigator attribution.
- Security audit logging.
- Administrative user lifecycle management.

### Web Dashboard

The React frontend provides nine application modules:

1. Overview Dashboard
2. Case Management
3. Evidence Vault
4. Chain of Custody
5. Forensic Timeline
6. Recovery Center
7. Acceptance Reports
8. User Management
9. Security Audit

## System Architecture

```mermaid
flowchart TD
    U[Authenticated User] --> UI[React Web Dashboard]
    UI --> API[FastAPI REST API]
    API --> AUTH[Authentication and RBAC]
    AUTH --> FS[Forensic Services]
    AUTH --> RS[Recovery Reporting]
    AUTH --> AUDIT[Security Audit Service]
    FS --> DB[(SQLite Database)]
    FS --> EV[Evidence Vault]
    FS --> TL[Timeline and Correlation Engine]
    TL --> DB
    AUDIT --> DB
    RS --> DB
    RS --> REPORTS[Experimental Reports]
    SYN[Synthetic Recovery Files] --> RESTIC[Restic Backup Engine]
    RESTIC --> REPO[Encrypted Backup Repository]
    SYN --> SIM[Non-destructive Incident Simulation]
    REPO --> ISO[Offline Recovery Media]
    ISO --> VM[Isolated Ubuntu Clean Room]
    VM --> VERIFY[SHA-256 Restoration Verification]
    VERIFY -. Operator-recorded results .-> REPORTS
```

Recovery experiments are executed through laboratory workflows.
The recovery dashboard presents recorded experiment results;
it does not remotely execute ransomware or control the virtual
machine.

## Technology Stack

| Layer | Technology |
|---|---|
| Programming language | Python 3.13 |
| Backend | FastAPI |
| ASGI server | Uvicorn |
| Database | SQLite |
| Frontend | React |
| Frontend tooling | Vite |
| Data visualization | Recharts |
| Icons | Lucide React |
| Backup engine | Restic 0.20.0 |
| Evidence integrity | SHA-256 |
| Password hashing | Argon2id |
| Virtualization | Oracle VirtualBox |
| Recovery environment | Ubuntu Linux |
| Host environment | Windows 11 |
| Backend testing | Pytest |
| Frontend testing | Node.js test runner |
| Static analysis | Oxlint |
| Version control | Git |

## Experimental Results

The following results were recorded during the completed
synthetic laboratory experiments and system acceptance.

| Metric | Verified result |
|---|---:|
| Investigation cases | 3 |
| Synthetic evidence items | 100 |
| Evidence integrity verification | 100/100 |
| Verified custody chains | 100 |
| Custody records | 400 |
| Timeline events | 100 |
| Temporal associations | 97 |
| Original forensic records preserved | 606 |
| Backend automated tests | 572 |
| Frontend automated tests | 39 |
| Total automated tests passed | 611 |
| Integrated HTTP requests | 328 |
| Formal recovery drills | 3 |
| Recovered files | 100 |
| Historical laboratory recovery success | 100% |

These results describe the tested synthetic dataset and are
not a guarantee of equivalent performance against real-world
ransomware incidents.

## Recovery Experiments

Three formal recovery experiments were performed using
encrypted Restic repositories and an isolated Ubuntu
clean-room environment.

| Drill | Expected files | Verified files | Recovery |
|---|---:|---:|---:|
| DRILL-001 | 40 | 40 | 100% |
| DRILL-002 | 30 | 30 | 100% |
| DRILL-003 | 30 | 30 | 100% |

### Recovery Timing

| Metric | Recorded average |
|---|---:|
| Recovery point age | 106.131079 seconds |
| Nominal end-to-end recovery time | 702.483566 seconds |
| Restore and independent verification | 0.817837 seconds |
| Guest recovery workflow | 1.760633 seconds |

Recovery point age represents the elapsed time between the
backup snapshot and the simulated incident. It is not a
predefined recovery point objective.

Nominal recovery time includes preparation, transfer and
operator workflow delays. Cross-system clock uncertainty
limits its precision.

Guest recovery and restore-and-verification durations are
reported separately.

## Security Architecture

The platform implements defense-in-depth controls for its
local research environment.

| Security control | Implementation |
|---|---|
| Evidence integrity | SHA-256 and size verification |
| Custody integrity | Sequential hash-linked records |
| Password storage | Argon2id |
| Session storage | Hashed opaque tokens |
| Session protection | Expiration and revocation |
| Request protection | CSRF and trusted-origin checks |
| Authorization | Role-based access control |
| Authentication abuse | Login rate limiting |
| Accountability | Security audit records |
| Backup confidentiality | Encrypted Restic repositories |
| Recovery isolation | Network-disconnected virtual machine |

## Role-Based Access Control

| Operation | Admin | Analyst | Viewer |
|---|---|---|---|
| View dashboard | Yes | Yes | Yes |
| View cases and evidence | Yes | Yes | Yes |
| Create and update cases | Yes | Yes | No |
| Acquire evidence | Yes | Yes | No |
| Verify evidence and record custody | Yes | Yes | No |
| Verify existing custody chains | Yes | Yes | Yes |
| Extract timeline events | Yes | Yes | No |
| View timelines and correlations | Yes | Yes | Yes |
| View recovery reports | Yes | Yes | Yes |
| Manage user accounts | Yes | No | No |
| View security audit | Yes | No | No |

Authorization is application-wide. Case-specific access
segmentation is outside the current implementation.

## Project Structure

```text
ForenRecover/
??? backend/
?   ??? app/
?   ?   ??? api/
?   ?   ??? core/
?   ?   ??? models/
?   ?   ??? repositories/
?   ?   ??? services/
?   ?   ??? main.py
?   ??? tests/
??? forensics/
?   ??? acquisition/
?   ??? custody/
?   ??? timeline/
??? recovery/
?   ??? backup/
?   ??? orchestration/
?   ??? simulation/
?   ??? validation/
??? frontend/
?   ??? src/
?   ??? tests/
?   ??? package.json
?   ??? package-lock.json
??? scripts/
?   ??? generate_synthetic_cases.py
?   ??? provision_admin.py
??? docs/
??? reports/
??? requirements.in
??? requirements.txt
??? .gitignore
??? README.md
```

Runtime databases, evidence vault contents, recovery repository
secrets, virtual environments, local backup copies and generated
frontend builds are intentionally excluded from version control.

## Getting Started

### Prerequisites

- Python 3.13
- Node.js compatible with the pinned frontend dependencies
- npm
- Git
- Restic 0.20.0 for backup and recovery experiments
- VirtualBox and an Ubuntu guest for isolated recovery experiments

### Backend Environment

From the project root on Windows PowerShell:

```powershell
py -3.13 -m venv .venv

& ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt

& ".\.venv\Scripts\python.exe" -m pip check
```

### Start the Backend

```powershell
& ".\.venv\Scripts\python.exe" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8001
```

Backend endpoints:

- Application: http://127.0.0.1:8001/
- API health: http://127.0.0.1:8001/api/health
- API documentation: http://127.0.0.1:8001/docs

### Frontend Environment

In a separate PowerShell terminal:

```powershell
Set-Location frontend

npm.cmd ci

npm.cmd run dev -- --host 127.0.0.1 --port 5174 --strictPort
```

Open http://127.0.0.1:5174/ in a browser.

### Administrator Provisioning

The initial administrator is provisioned interactively using
the repository's administrator provisioning script. No default
password is distributed.

### Production Frontend Build

From the frontend directory:

```powershell
npm.cmd run build

npm.cmd run preview -- --host 127.0.0.1 --port 4174 --strictPort
```

The preview server is intended for local build validation,
not public production hosting.

A fresh installation does not automatically contain the
historical recovery experiments. Synthetic dataset generation
and recovery experiments require separate initialization and
laboratory procedures.

## API Overview

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Application health |
| POST | `/api/auth/login` | Authenticate |
| GET | `/api/auth/me` | Current identity |
| POST | `/api/auth/logout` | Revoke current session |
| POST | `/api/auth/logout-all` | Revoke user sessions |
| GET | `/api/dashboard` | Dashboard metrics |
| GET | `/api/cases` | List cases |
| POST | `/api/cases` | Create case |
| GET | `/api/cases/{case_id}` | Case details |
| PATCH | `/api/cases/{case_id}/status` | Update case status |
| GET | `/api/cases/{case_id}/evidence` | List evidence |
| POST | `/api/cases/{case_id}/evidence` | Acquire evidence |
| GET | `/api/evidence/{evidence_id}` | Evidence details |
| POST | `/api/evidence/{evidence_id}/verify` | Verify evidence |
| GET | `/api/evidence/{evidence_id}/custody` | Custody history |
| GET | `/api/evidence/{evidence_id}/custody/verify` | Verify custody |
| POST | `/api/evidence/{evidence_id}/timeline` | Extract events |
| GET | `/api/cases/{case_id}/timeline` | Case timeline |
| GET | `/api/cases/{case_id}/correlations` | Temporal associations |
| GET | `/api/recovery/drills` | Recovery experiments |
| GET | `/api/recovery/statistics` | Recovery statistics |
| GET | `/api/reports/acceptance` | Acceptance report |
| GET | `/api/users` | List users |
| POST | `/api/users` | Create user |
| GET | `/api/security/audit` | Security audit records |

Protected endpoints require authentication and appropriate
permissions. State-changing authenticated requests additionally
require CSRF protection.

## Testing and Validation

The recorded validation campaign included:

- 572 passing backend automated tests.
- 39 passing frontend automated tests.
- 328 integrated HTTP requests.
- 48 final system sign-off checks.
- Zero reported lint errors and warnings.
- Successful production frontend compilation.
- Evidence and custody integrity verification.
- Three formal clean-room recovery experiments.
- Administrator, analyst and viewer authorization testing.

### Backend Tests

From the project root:

```powershell
& ".\.venv\Scripts\python.exe" -m pytest backend/tests -q
```

### Frontend Validation

From the frontend directory:

```powershell
node --test tests/*.test.mjs

npm.cmd run lint

npm.cmd run build
```

Historical acceptance reports are stored in the reports
directory of the original laboratory project. Public release
copies are subject to privacy and sensitive-data review.

## Research Limitations

- This is a research laboratory prototype, not a certified
  forensic or production disaster recovery product.
- Experiments use synthetic evidence and disposable files.
- No real ransomware samples were executed.
- Temporal associations do not establish causation.
- Unkeyed custody hash chains cannot prevent every privileged
  database rewriting or record truncation attack.
- Authorization is application-wide rather than case-specific.
- Recovery measurements were transcribed from guest terminal
  output by the operator.
- The original guest recovery report was not independently
  imported and hash-verified on the host.
- Nominal recovery time includes cross-system clock uncertainty.
- Browser acceptance includes operator-confirmed checks.
- Historical validation results are not fresh-install results.
- Local HTTP deployment requires HTTPS and additional security
  hardening before any external deployment.
- Recovery orchestration is a laboratory workflow, not an
  automated production disaster recovery service.

## Responsible Use

ForenRecover is intended for authorized cybersecurity research,
digital forensic education and controlled recovery experiments.

Use only synthetic datasets or evidence that you are legally
authorized to process. Do not execute malware, upload sensitive
evidence to public repositories or expose backup credentials.

---

**Project version:** 1.0.0

**Development context:** Cybersecurity Research and Development
Internship

**Project classification:** Research laboratory prototype

# ForenRecover System Architecture

## 1. Purpose and Scope

ForenRecover v1.0.0 is a local research laboratory prototype
for digital forensic investigation and isolated ransomware
recovery evaluation.

The system processes synthetic evidence and disposable recovery
files. It does not execute real malware.

## 2. Architectural Style

The application uses a layered client-server architecture.

- Presentation layer: React and Vite.
- API layer: FastAPI and Uvicorn.
- Security layer: authentication, authorization and auditing.
- Service layer: forensic evidence and timeline processing.
- Persistence layer: SQLite and a filesystem evidence vault.
- Recovery layer: Restic and offline virtual machine workflows.
- Reporting layer: stored experimental and acceptance results.

The recovery laboratory is separate from the interactive web
application. Recovery API endpoints expose recorded results
rather than executing incident simulations or controlling VMs.

## 3. Component Architecture

```mermaid
flowchart TD
    USER[Authenticated user] --> UI[React dashboard]
    UI --> API[FastAPI API]
    API --> AUTH[Authentication and authorization]
    AUTH --> CASES[Case management]
    AUTH --> EVIDENCE[Evidence service]
    AUTH --> TIMELINE[Timeline engine]
    AUTH --> REPORTS[Recovery and acceptance reporting]
    AUTH --> ADMIN[User administration]
    AUTH --> AUDIT[Security auditing]
    CASES --> DB[(SQLite)]
    EVIDENCE --> DB
    EVIDENCE --> VAULT[Evidence vault]
    TIMELINE --> DB
    TIMELINE --> VAULT
    ADMIN --> DB
    AUDIT --> DB
    REPORTS --> DB
    REPORTS --> JSON[JSON reports]
    SOURCE[Synthetic recovery source] --> RESTIC[Restic backup]
    SOURCE --> SIM[Non-destructive simulation]
    RESTIC --> REPO[Encrypted repository]
    REPO --> MEDIA[Offline ISO media]
    MEDIA --> VM[Isolated Ubuntu VM]
    VM --> VERIFY[Restoration verification]
    VERIFY -. Operator-recorded results .-> JSON
```

## 4. Component Responsibilities

| Component | Responsibility |
|---|---|
| React dashboard | Investigation and reporting interface |
| FastAPI | Request validation and REST endpoints |
| Authentication service | Identity and session lifecycle |
| Authorization dependencies | Permission enforcement |
| Forensic service | Case, evidence and custody operations |
| Timeline engine | Event extraction and temporal associations |
| Audit service | Security event accountability |
| SQLite | Structured application persistence |
| Evidence vault | Stored evidence bytes |
| Restic | Encrypted backup and restoration |
| Recovery orchestration | Synthetic experiment preparation |
| Ubuntu clean room | Isolated restoration execution |
| Verification engine | Manifest and SHA-256 comparisons |

## 5. Deployment Architecture

The tested host environment is Windows 11.

| Service | Binding | Purpose |
|---|---|---|
| FastAPI | 127.0.0.1:8001 | Backend |
| Vite development | 127.0.0.1:5174 | Development UI |
| Vite preview | 127.0.0.1:4174 | Compiled frontend validation |

The frontend proxies API requests to the backend.

Development and preview servers do not need to operate
simultaneously for normal local application use.

The clean-room VM is separate from the web application.
The recorded laboratory configuration used 4096 MB RAM,
two virtual CPUs and disabled virtual network adapters.

## 6. Trust Boundaries

1. Browser to application API.
2. API to authentication and authorization services.
3. Application services to database and evidence storage.
4. Host recovery workspace to offline transfer media.
5. Offline media to isolated guest environment.
6. Guest measurements to host experimental reports.

Each boundary requires appropriate validation. The guest
measurement transfer currently relies on operator transcription.

## 7. Design Constraints

- Localhost-only research deployment.
- Synthetic laboratory evidence.
- SQLite persistence.
- Application-wide role-based authorization.
- Separate offline recovery execution.
- Historical recovery results are not fresh-install results.
- No production availability or forensic certification claim.

## 8. Validation

The completed system acceptance recorded 611 passing automated
tests, 328 integrated HTTP requests, 100 verified evidence items,
100 verified custody chains and three successful recovery drills.

The historical experiments restored 100 of 100 synthetic files.

These results apply only to the tested environment and dataset.

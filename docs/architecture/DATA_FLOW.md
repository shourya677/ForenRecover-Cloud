# ForenRecover Data Flow

## 1. Authentication Flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as API
    participant S as Auth Service
    participant D as SQLite
    B->>A: Login credentials
    A->>S: Validate origin and authenticate
    S->>D: Retrieve password hash and account status
    S->>S: Verify Argon2id password hash
    S->>D: Store hashed session token
    S-->>A: Identity and session information
    A-->>B: Session cookie and CSRF information
    B->>A: Authenticated request
    A->>S: Resolve session and permission
    S-->>A: Authorized identity or denial
```

Passwords are not stored in plaintext. State-changing
authenticated requests require CSRF validation.

## 2. Evidence Acquisition Flow

```mermaid
flowchart TD
    A[Authorized evidence upload] --> B[Validate case and input]
    B --> C[Compute SHA-256]
    C --> D[Write evidence vault file]
    D --> E[Verify stored bytes]
    E --> F[Register evidence metadata]
    F --> G[Append acquisition custody record]
    G --> H[Return evidence identity]
```

Evidence metadata and custody records are written through
database transactions. Filesystem and database operations
are not fully crash-atomic across both storage systems.

## 3. Evidence Verification Flow

```mermaid
flowchart TD
    A[Authorized verification request] --> B[Load expected metadata]
    B --> C[Validate stored file location]
    C --> D[Recalculate hash and size]
    D --> E{Integrity matches}
    E -->|Yes| F[Record verified]
    E -->|No| G[Record tamper detected]
    F --> H[Return verification result]
    G --> H
```

Evidence verification appends a custody record. It is
therefore a state-changing operation.

## 4. Chain of Custody

Each custody record includes an evidence identity, sequence
number, action, actor, timestamp, details, previous hash
and current record hash.

```mermaid
flowchart LR
    A[Genesis hash] --> B[Acquisition record]
    B --> C[Verification record]
    C --> D[Timeline extraction record]
    D --> E[Subsequent custody record]
```

The chain verifier checks record ordering, hash links and
acquisition metadata consistency.

Unkeyed hash chains do not provide independent protection
against every privileged database rewriting or truncation attack.

## 5. Timeline Processing

```mermaid
flowchart TD
    A[Stored evidence] --> B[Integrity verification]
    B --> C[Parse structured events]
    C --> D[Normalize timestamps to UTC]
    D --> E[Validate event fields]
    E --> F[Generate deterministic event identifiers]
    F --> G[Store timeline events]
    G --> H[Chronological ordering]
    H --> I[Temporal association analysis]
```

Correlation examines consecutive events from the same source
within a configurable time window. A temporal association
does not establish causation.

## 6. Recovery Workflow

```mermaid
flowchart TD
    A[Create disposable synthetic files] --> B[Build expected manifest]
    B --> C[Create encrypted Restic snapshot]
    C --> D[Verify backup repository]
    D --> E[Simulate file impact in separate workspace]
    E --> F[Prepare offline transfer media]
    F --> G[Verify guest isolation]
    G --> H[Restore inside Ubuntu VM]
    H --> I[Compare restored hashes and sizes]
    I --> J[Record recovery measurements]
    J --> K[Operator records results on host]
    K --> L[Recovery reporting dashboard]
```

The simulation creates separate incident-state files and
does not modify the original synthetic source.

The three formal experiments restored 40, 30 and 30 files.

## 7. Recovery Measurement Boundaries

Recovery point age measures the interval from the snapshot
timestamp to the simulated incident timestamp.

Nominal RTO measures the interval from incident occurrence
to verified recovery completion. Host and guest clock
uncertainty limits the precision of this measurement.

Guest workflow duration and restore-and-verification duration
are separately measured within the guest environment.

The original guest report was not independently imported
and hash-verified on the host.

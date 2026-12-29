# ForenRecover Database Design

## 1. Database Architecture

The application uses SQLite with foreign key enforcement,
transactional writes and WAL configuration.

This schema inventory was generated directly from the
implemented database using read-only metadata queries.
No user passwords, password hashes, session tokens or
evidence contents are included.

## 2. Logical Relationships

```mermaid
erDiagram
    CASES ||--o{ EVIDENCE : contains
    CASES ||--o{ TIMELINE_EVENTS : records
    CASES ||--o{ RECOVERY_DRILLS : evaluates
    EVIDENCE ||--o{ CUSTODY_RECORDS : tracks
    EVIDENCE o|--o{ TIMELINE_EVENTS : supports
    AUTH_USERS ||--o{ AUTH_SESSIONS : owns
```

## 3. Implemented Tables

### auth_login_attempts

| Column | Type | NOT NULL flag | Primary key position |
|---|---|---:|---:|
| id | INTEGER | 0 | 1 |
| username_key | TEXT | 1 | 0 |
| source_ip | TEXT | 1 | 0 |
| attempted_at | TEXT | 1 | 0 |
| successful | INTEGER | 1 | 0 |


### auth_sessions

| Column | Type | NOT NULL flag | Primary key position |
|---|---|---:|---:|
| token_hash | TEXT | 0 | 1 |
| user_id | TEXT | 1 | 0 |
| csrf_token_hash | TEXT | 1 | 0 |
| created_at | TEXT | 1 | 0 |
| expires_at | TEXT | 1 | 0 |
| revoked_at | TEXT | 0 | 0 |

- Foreign key: `user_id` references `auth_users.id`.

### auth_users

| Column | Type | NOT NULL flag | Primary key position |
|---|---|---:|---:|
| id | TEXT | 0 | 1 |
| username | TEXT | 1 | 0 |
| password_hash | TEXT | 1 | 0 |
| role | TEXT | 1 | 0 |
| is_active | INTEGER | 1 | 0 |
| created_at | TEXT | 1 | 0 |
| updated_at | TEXT | 1 | 0 |


### cases

| Column | Type | NOT NULL flag | Primary key position |
|---|---|---:|---:|
| id | TEXT | 0 | 1 |
| title | TEXT | 1 | 0 |
| description | TEXT | 1 | 0 |
| investigator | TEXT | 1 | 0 |
| status | TEXT | 1 | 0 |
| created_at | TEXT | 1 | 0 |
| updated_at | TEXT | 1 | 0 |


### custody_records

| Column | Type | NOT NULL flag | Primary key position |
|---|---|---:|---:|
| id | INTEGER | 0 | 1 |
| evidence_id | TEXT | 1 | 0 |
| sequence | INTEGER | 1 | 0 |
| action | TEXT | 1 | 0 |
| actor | TEXT | 1 | 0 |
| timestamp | TEXT | 1 | 0 |
| details | TEXT | 1 | 0 |
| previous_hash | TEXT | 1 | 0 |
| record_hash | TEXT | 1 | 0 |

- Foreign key: `evidence_id` references `evidence.id`.

### evidence

| Column | Type | NOT NULL flag | Primary key position |
|---|---|---:|---:|
| id | TEXT | 0 | 1 |
| case_id | TEXT | 1 | 0 |
| original_name | TEXT | 1 | 0 |
| stored_name | TEXT | 1 | 0 |
| sha256 | TEXT | 1 | 0 |
| size_bytes | INTEGER | 1 | 0 |
| source | TEXT | 1 | 0 |
| acquired_by | TEXT | 1 | 0 |
| acquired_at | TEXT | 1 | 0 |

- Foreign key: `case_id` references `cases.id`.

### recovery_drills

| Column | Type | NOT NULL flag | Primary key position |
|---|---|---:|---:|
| id | TEXT | 0 | 1 |
| case_id | TEXT | 1 | 0 |
| snapshot_id | TEXT | 0 | 0 |
| started_at | TEXT | 1 | 0 |
| completed_at | TEXT | 0 | 0 |
| rpo_seconds | REAL | 0 | 0 |
| rto_seconds | REAL | 0 | 0 |
| files_expected | INTEGER | 1 | 0 |
| files_verified | INTEGER | 1 | 0 |
| status | TEXT | 1 | 0 |
| details | TEXT | 1 | 0 |

- Foreign key: `case_id` references `cases.id`.

### schema_migrations

| Column | Type | NOT NULL flag | Primary key position |
|---|---|---:|---:|
| version | TEXT | 0 | 1 |
| applied_at | TEXT | 1 | 0 |


### security_audit_logs

| Column | Type | NOT NULL flag | Primary key position |
|---|---|---:|---:|
| id | INTEGER | 0 | 1 |
| user_id | TEXT | 0 | 0 |
| action | TEXT | 1 | 0 |
| outcome | TEXT | 1 | 0 |
| timestamp | TEXT | 1 | 0 |
| source_ip | TEXT | 1 | 0 |
| details | TEXT | 1 | 0 |

- Foreign key: `user_id` references `auth_users.id`.

### timeline_events

| Column | Type | NOT NULL flag | Primary key position |
|---|---|---:|---:|
| id | TEXT | 0 | 1 |
| case_id | TEXT | 1 | 0 |
| evidence_id | TEXT | 0 | 0 |
| event_time | TEXT | 1 | 0 |
| event_type | TEXT | 1 | 0 |
| source | TEXT | 1 | 0 |
| description | TEXT | 1 | 0 |
| severity | TEXT | 1 | 0 |

- Foreign key: `evidence_id` references `evidence.id`.
- Foreign key: `case_id` references `cases.id`.

## 4. Database Triggers

- `custody_no_delete`
- `custody_no_update`
- `evidence_no_delete`
- `evidence_no_update`
- `security_audit_no_delete`
- `security_audit_no_update`

Database triggers provide application-level append-only
protections for selected evidence, custody and audit data.

A privileged database administrator can potentially
circumvent these protections. Independent external
anchoring is not implemented.

## 5. Verified Forensic Dataset

| Table | Original records |
|---|---:|
| cases | 3 |
| evidence | 100 |
| custody_records | 400 |
| timeline_events | 100 |
| recovery_drills | 3 |
| Total | 606 |

Authentication and audit records are excluded from
the original forensic record total.

## 6. Persistence Limitations

- SQLite is suitable for the tested local research workload.
- Distributed database availability is not implemented.
- Database and filesystem writes are not jointly crash-atomic.
- Runtime database files are excluded from version control.
- External custody hash anchoring is not implemented.

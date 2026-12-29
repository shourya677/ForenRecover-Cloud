# ForenRecover Security Controls

## 1. Authentication

- Argon2id password hashing.
- Interactive initial administrator provisioning.
- No distributed default administrator password.
- Opaque session credentials.
- Hashed session token storage.
- Session expiration and revocation.
- Login rate limiting.

The implemented session lifetime is eight hours.

## 2. Authorization

The application defines three roles:

| Role | Scope |
|---|---|
| ADMIN | Investigation, reporting and administration |
| ANALYST | Investigation and reporting |
| VIEWER | Read-only investigation and reporting |

Authorization is enforced by backend permission checks.
Frontend control visibility is a usability measure rather
than the primary security boundary.

User role changes and account deactivation revoke existing
sessions. Self-administration and last-active-administrator
protections reduce administrative lockout risks.

## 3. Request Security

- Trusted-host restrictions.
- Trusted-origin validation.
- CSRF protection for authenticated writes.
- Security response headers.
- Request and evidence size limits.
- Structured input validation.

## 4. Session Security

The session cookie is HttpOnly and uses SameSite protection.

The tested deployment uses localhost HTTP. Secure cookies
and HTTPS must be configured for external production use.

## 5. Evidence Integrity

Evidence acquisition records the SHA-256 digest and file size.
Verification recalculates both values and compares them with
the registered metadata.

Custody records preserve sequential hash links and authenticated
actor information.

The implementation does not provide independent digital
signatures or external custody anchoring.

## 6. Audit Controls

Security audit records cover authentication, authorization
denials, investigation operations and user administration.

Audit access is restricted to administrators.

The audit implementation includes append-only database
controls. Some audit operations are best-effort, so logging
is not guaranteed under every storage failure.

## 7. Recovery Controls

- Encrypted Restic repositories.
- Repository integrity checking.
- Snapshot identity validation.
- Disposable synthetic incident states.
- Independent expected-file manifests.
- Offline recovery media.
- Network-isolated Ubuntu recovery environment.
- Restored-file hash and size verification.
- Temporary guest password cleanup.

The laboratory ISO and host recovery workspace may retain
disposable repository credentials. These files must not
be included in public source releases.

## 8. Validation Evidence

The completed acceptance campaign recorded:

| Validation category | Result |
|---|---:|
| Backend automated tests | 572 passed |
| Frontend automated tests | 39 passed |
| Total automated tests | 611 passed |
| Original evidence integrity | 100/100 |
| Original custody chains | 100/100 |
| Original custody records | 400 |
| Formal recovery experiments | 3/3 |
| Synthetic recovered files | 100/100 |

The isolated role-based authorization campaign exercised
administrator, analyst and viewer permissions. Temporary
test accounts were disabled and isolated sessions revoked.

## 9. Production Hardening Requirements

Before any external deployment:

- Configure HTTPS and Secure session cookies.
- Introduce dedicated secret management.
- Enforce restrictive filesystem permissions.
- Add case-specific authorization where required.
- Establish external audit and custody anchoring.
- Implement storage quotas and operational monitoring.
- Perform independent penetration testing.
- Define recovery objectives and repeat representative drills.
- Establish incident response and retention policies.

## 10. Security Classification

ForenRecover is a research laboratory prototype. The documented
controls and passing tests do not constitute production security
certification, legal evidence admissibility certification or
guaranteed ransomware resilience.

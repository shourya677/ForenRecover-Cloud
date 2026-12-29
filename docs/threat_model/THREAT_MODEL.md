# ForenRecover Threat Model

## 1. Scope

This threat model covers the local ForenRecover research
application, evidence storage, authentication services,
backup repositories and isolated recovery laboratory.

It is a qualitative STRIDE assessment, not an independent
penetration test or formal security certification.

## 2. Protected Assets

- Digital evidence bytes.
- Evidence hashes and acquisition metadata.
- Chain-of-custody records.
- Investigation timelines.
- User authentication information.
- Session credentials and CSRF tokens.
- Security audit records.
- Backup repositories and recovery credentials.
- Recovery manifests and experimental reports.

## 3. Threat Actors

| Actor | Potential capability |
|---|---|
| Unauthenticated user | Unauthorized API access |
| Malicious authenticated user | Abuse of granted permissions |
| Compromised account | Actions using stolen credentials |
| Privileged local operator | Direct filesystem or database changes |
| Untrusted evidence source | Malformed or oversized input |
| Compromised recovery media | Repository or manifest tampering |

## 4. STRIDE Assessment

| ID | Category | Threat | Implemented mitigation | Residual risk |
|---|---|---|---|---|
| S-01 | Spoofing | Account impersonation | Argon2id and session authentication | Credential theft remains possible |
| S-02 | Spoofing | Investigator identity forgery | Authenticated actor attribution | Compromised account can act as its owner |
| T-01 | Tampering | Evidence modification | SHA-256 and size verification | Privileged metadata rewriting |
| T-02 | Tampering | Custody record modification | Hash chaining and database triggers | Privileged rewriting or truncation |
| T-03 | Tampering | Backup repository corruption | Restic integrity checks | Repository deletion or key compromise |
| T-04 | Tampering | Cross-site state changes | CSRF and trusted-origin checks | Same-origin script compromise |
| R-01 | Repudiation | Denial of investigation actions | Custody and security audit records | No independent external timestamp authority |
| R-02 | Repudiation | Recovery measurement disputes | Stored experimental reports | Operator transcription and clock uncertainty |
| I-01 | Information disclosure | Unauthorized evidence access | Authentication and RBAC | No case-specific access segmentation |
| I-02 | Information disclosure | Password database exposure | Argon2id password hashes | Offline password guessing |
| I-03 | Information disclosure | Session credential exposure | HttpOnly cookies and hashed tokens | Local host compromise |
| I-04 | Information disclosure | Backup credential exposure | Encrypted repositories and excluded secret files | Privileged local access |
| D-01 | Denial of service | Repeated login attempts | Login rate limiting | Distributed or sustained resource exhaustion |
| D-02 | Denial of service | Oversized evidence input | Request and evidence size limits | Storage exhaustion across many requests |
| D-03 | Denial of service | Database or disk failure | Transactions and integrity checks | No high-availability deployment |
| E-01 | Elevation of privilege | Viewer performs write operations | Backend permission enforcement | Undiscovered authorization defects |
| E-02 | Elevation of privilege | Unauthorized account administration | Administrator-only permissions | Administrator compromise |
| E-03 | Elevation of privilege | Continued use after role changes | Session revocation | Host-level compromise |

## 5. Trust Boundary Assessment

### Browser and API

Authentication, authorization, request validation and CSRF
controls reduce unauthorized application operations.

The local deployment uses HTTP. External deployment requires
HTTPS and production cookie configuration.

### API and Persistence

The application uses validated service operations and database
constraints. Evidence and custody integrity checks identify
tested forms of modification.

Direct privileged access to the database or evidence filesystem
remains outside the application's complete control.

### Host and Recovery Guest

The recorded clean-room configuration disables network adapters
and shared folders. Offline media transfers encrypted backup
repositories and verification materials.

The setup included a documented temporary clipboard exception.
Continuous uninterrupted isolation is therefore not claimed.

## 6. Residual Risk Priorities

| Priority | Risk | Recommended future treatment |
|---|---|---|
| High | Privileged evidence or custody rewriting | External signed hash anchoring and immutable storage |
| High | External deployment over HTTP | HTTPS, Secure cookies and deployment hardening |
| High | Backup credential compromise | Dedicated secret management and restrictive ACLs |
| Medium | Cross-case information access | Case-specific authorization |
| Medium | Resource exhaustion | Quotas and operational monitoring |
| Medium | Recovery measurement uncertainty | Synchronized clocks and authenticated report import |
| Medium | Filesystem crash consistency | Recovery journals and reconciliation |
| Medium | Audit integrity under privileged access | External append-only audit storage |

Priorities are qualitative engineering judgments. They are
not measured exploit probabilities or CVSS scores.

## 7. Security Assumptions

- The host operator is authorized.
- Experiments use synthetic files.
- The host and hypervisor are not already compromised.
- Recovery credentials are protected by the operator.
- The application is bound to localhost.
- Public repository publication excludes sensitive runtime data.

## 8. Conclusion

The implemented controls provide meaningful protection against
the tested laboratory threats. They do not establish complete
protection against malicious administrators, compromised hosts
or all real-world ransomware techniques.

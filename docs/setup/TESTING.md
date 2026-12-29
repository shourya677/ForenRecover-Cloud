# ForenRecover Testing Guide

## 1. Backend Tests

From the project root:

```powershell
& ".\.venv\Scripts\python.exe" -m pytest backend/tests -q
```

The recorded regression campaign passed 572 backend tests.

Test coverage includes forensic operations, evidence
integrity, custody, timeline processing, recovery components,
authentication, authorization and user administration.

## 2. Frontend Tests

From the frontend directory:

```powershell
node --test tests/*.test.mjs
```

The recorded frontend regression campaign passed 39 tests.

## 3. Static Analysis

```powershell
npm.cmd run lint
```

The recorded final regression reported zero lint errors
and zero lint warnings.

## 4. Production Compilation

```powershell
npm.cmd run build
```

The recorded production build completed successfully.

## 5. Integration Validation

Start the backend and one frontend server.

Verify:

- Application health.
- Administrator authentication.
- Dashboard navigation.
- Case and evidence access.
- Custody verification.
- Timeline and correlation display.
- Recovery report availability.
- User management permissions.
- Security audit visibility.
- Logout and session revocation.

Fresh installations will not automatically display the
historical recovery drill records.

## 6. Recorded Acceptance Results

| Category | Historical result |
|---|---:|
| Backend automated tests | 572/572 |
| Frontend automated tests | 39/39 |
| Total automated tests | 611/611 |
| Integrated API checks | 41 |
| Integrated HTTP requests | 328 |
| Production automated checks | 36 |
| Operator-confirmed browser checks | 18 |
| Final system sign-off checks | 48 |

The cumulative validation counts may overlap.

Historical reports must not be presented as new test results.

## 7. Safe Testing

Use temporary databases and disposable synthetic evidence
for destructive or state-changing tests.

Never perform tamper simulations against original evidence.

Do not run real malware to demonstrate recovery features.

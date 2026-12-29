# ForenRecover Troubleshooting Guide

## 1. Python Version Mismatch

Use the project virtual environment explicitly.

```powershell
& ".\.venv\Scripts\python.exe" --version
```

The recorded backend environment used Python 3.13.

## 2. PowerShell Blocks npm.ps1

Use npm.cmd rather than changing system-wide execution policy.

```powershell
npm.cmd --version
```

## 3. Backend Unavailable

Check whether port 8001 is listening.

```powershell
Get-NetTCPConnection -LocalPort 8001 -State Listen -ErrorAction SilentlyContinue
```

Check the backend terminal for startup errors.

## 4. Frontend Connection Refused

Verify the backend health endpoint first.

```powershell
Invoke-RestMethod http://127.0.0.1:8001/api/health
```

Then start the required frontend server from the
frontend directory.

```powershell
npm.cmd run dev -- --host 127.0.0.1 --port 5174 --strictPort
```

Keep the server process running.

## 5. Port Already Occupied

Inspect the listening process before taking action.

Do not terminate unrelated services.

The tested ForenRecover ports are 8001, 5174 and 4174.

Only the backend and one healthy frontend are required
for ordinary local application use.

## 6. Authentication Failure

Confirm that the initial administrator was provisioned.

Use the username and password selected during provisioning.

There is no distributed default password.

Repeated unsuccessful login attempts can trigger
temporary rate limiting.

## 7. CSRF or Origin Rejection

Use the configured localhost frontend addresses.

Do not mix arbitrary hostnames or ports without reviewing
the trusted-origin configuration.

Refresh the authenticated session when appropriate.

## 8. Synthetic Generator Refuses Execution

The generator protects existing investigation data.

Use a fresh independent workspace rather than deleting
the original database or evidence vault.

## 9. Recovery Center Has No Experiments

A fresh installation does not automatically contain the
historical recovery drill records.

Complete the separate laboratory recovery procedure
before expecting newly measured recovery results.

## 10. Restic Executable Missing

Verify that the expected executable exists at:

.tools/restic.exe

Obtain the correct official release and verify its checksum.

Do not download untrusted backup executables.

## 11. Windows Temporary SQLite File Lock

Ensure that all SQLite connections are explicitly closed
before deleting temporary database directories.

A transaction context manager does not necessarily close
the underlying SQLite connection.

## 12. Public Repository Safety

Never upload:

- Authentication databases.
- Evidence vault contents.
- Recovery passwords.
- Backup repositories.
- Offline recovery ISO files.
- Virtual machine disk images.
- Local safety backups.
- Session credentials.
- Private environment configuration.

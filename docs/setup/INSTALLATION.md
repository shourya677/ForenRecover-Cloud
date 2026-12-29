# ForenRecover Installation Guide

## 1. Supported Research Environment

The recorded development and acceptance environment used:

- Windows 11.
- Python 3.13.
- Node.js and npm.
- Git.
- Restic 0.20.0 for recovery experiments.
- Oracle VirtualBox and Ubuntu for clean-room recovery.

The ordinary web application does not require a running
VirtualBox guest.

## 2. Obtain the Project

Obtain an authorized copy of the ForenRecover source repository
or submission archive.

Extract the project into a dedicated directory and open
PowerShell at its root.

Do not overwrite an existing investigation workspace.

## 3. Backend Dependencies

```powershell
py -3.13 -m venv .venv

& ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt

& ".\.venv\Scripts\python.exe" -m pip check
```

The pinned dependency file describes the recorded development
environment. Package availability may change over time.

## 4. Initialize the Administrator

From the project root:

```powershell
& ".\.venv\Scripts\python.exe" -m scripts.provision_admin
```

Follow the interactive prompts.

Choose a unique administrator username and strong password.

The initial administrator provisioning procedure is intended
for an application database with no existing user accounts.

Do not share administrator passwords or include them in Git.

## 5. Generate Synthetic Data

For a fresh laboratory database with no existing cases:

```powershell
& ".\.venv\Scripts\python.exe" -m scripts.generate_synthetic_cases
```

Do not run the generator against an existing investigation
dataset. It is intended for initial synthetic dataset creation.

See REPRODUCIBILITY.md for the independently tested isolated
dataset generation procedure.

## 6. Start the Backend

```powershell
& ".\.venv\Scripts\python.exe" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8001
```

Keep the backend process running.

Health endpoint:

http://127.0.0.1:8001/api/health

API documentation:

http://127.0.0.1:8001/docs

## 7. Install and Start the Frontend

Open a separate PowerShell terminal at the project root.

```powershell
Set-Location frontend

npm.cmd ci

npm.cmd run dev -- --host 127.0.0.1 --port 5174 --strictPort
```

Open:

http://127.0.0.1:5174/

Authenticate using the administrator credentials you created.

## 8. Production Build Validation

From the frontend directory:

```powershell
npm.cmd run build

npm.cmd run preview -- --host 127.0.0.1 --port 4174 --strictPort
```

Open:

http://127.0.0.1:4174/

The preview server is a local build validation tool,
not a hardened public production server.

## 9. Recovery Dependencies

Recovery experiments require a separately installed,
verified Restic executable.

The recorded Windows project configuration expects:

.tools/restic.exe

Obtain Restic from its official distribution:

https://github.com/restic/restic/releases

Verify the release checksum before use.

The clean-room workflow additionally requires a separately
prepared Ubuntu virtual machine and offline transfer media.

## 10. Fresh Installation Expectations

A fresh installation can generate three synthetic forensic
cases, 100 evidence items and 100 timeline events.

It does not automatically contain the original historical
recovery drill records or original administrator credentials.

Historical JSON acceptance reports, if distributed, describe
the original experiment and not the fresh installation.

## 11. Security Notice

Keep the application bound to localhost.

Do not expose the local HTTP deployment to the internet.

Production deployment requires HTTPS, secure cookie
configuration, additional filesystem controls and independent
security review.

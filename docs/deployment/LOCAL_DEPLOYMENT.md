# Native local startup and recovery

Use a checkout of the candidate, Python 3.12, Node 24 and npm. Store the exercise workspace in an operator-only directory outside Git and outside synchronized folders. The [environment template](../../.env.example) lists configuration. Set environment variables in the shell. The application does not load the template.

## Recommended Windows One-Click Launcher (`START_GOTHI.bat`)

From the root of the intended verified checkout (never an outdated branch), double-click `START_GOTHI.bat` or run:

```powershell
.\scripts\start_local.ps1
```

Supported flags:
- `-Mode dev` (default, `http://127.0.0.1:5173`) or `-Mode preview` (fresh production build on `http://127.0.0.1:4173`)
- `-ApiPort 8000` / `-WebPort 5173` (custom loopback ports)
- `-StopStale` (explicitly stops only positively identified stale GOTHI Uvicorn/Vite processes holding target ports; never terminates unrelated processes)
- `-Update` (explicit opt-in `git pull --ff-only`, refused automatically if uncommitted changes exist)
- `-DbPath <path>` (optional SQLite path override; preserves `%LOCALAPPDATA%\GOTHI-Intelligence\synthetic-runs.sqlite3` when omitted)
- `-NoBrowser` (starts servers and validates `/health` + `/v1/version` without opening a browser tab)

## Manual Windows PowerShell Startup

From the repository root in the server terminal:

```powershell
py -3.12 -m venv .venv312
$python = '.\.venv312\Scripts\python.exe'
& $python -m pip install -r requirements-dev.txt
$workspace = Join-Path $env:LOCALAPPDATA ('gothi-demo-' + [guid]::NewGuid().ToString('N'))
& $python -m scripts.executive_demo prepare $workspace
$env:GOTHI_BOOTSTRAP_ADMIN = 'demo-admin'
$demoSecret = Read-Host 'Choose a local password (14 characters minimum)' -AsSecureString
$env:GOTHI_BOOTSTRAP_PASSWORD = [Net.NetworkCredential]::new('', $demoSecret).Password
try { & $python -m scripts.executive_demo serve $workspace } finally {
  Remove-Item Env:GOTHI_BOOTSTRAP_PASSWORD
  $demoSecret.Dispose()
}
```

## Linux Bash

From the repository root in the server terminal:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
umask 077
workspace="$(mktemp -d "${TMPDIR:-/tmp}/gothi-demo.XXXXXXXX")/demo"
python -m scripts.executive_demo prepare "$workspace"
read -rsp 'Choose a local password (14 characters minimum): ' demo_secret
printf '\n'
GOTHI_BOOTSTRAP_ADMIN=demo-admin GOTHI_BOOTSTRAP_PASSWORD="$demo_secret" \
  python -m scripts.executive_demo serve "$workspace"
unset demo_secret
```

Open a second terminal at the repository root on either OS. Install and start the client. Choose the development URL or build and start the production preview.

```text
npm --prefix frontend ci
npm --prefix frontend run dev
```

```text
npm --prefix frontend run build
npm --prefix frontend run preview
```

Use `http://127.0.0.1:5173` for development or `http://127.0.0.1:4173` for preview. Backend health is `http://127.0.0.1:8000/health` and should return status `ok` and mode `synthetic_only`. Serve binds to loopback, caps concurrent HTTP connections and uses deterministic mode regardless of ambient provider settings. If selecting a different backend port with `--port`, set `GOTHI_API_PORT` to the same value before starting the frontend. The final interactive walkthrough used Windows. Linux CI exercises the tests and production build.

## Reset, backup, restore and migrate

Reseed by running `prepare` with a new directory and starting against it. Keep the old workspace until its synthetic evidence is no longer needed. Bootstrap applies only to a database with no users. Close the server with Ctrl+C and restart with the same workspace to preserve data.

After replacing the absolute paths, use the same Python interpreter from the startup steps:

```text
python -m scripts.executive_demo backup /local/demo/demo.sqlite3 /local/backups/demo-v3.sqlite3
python -m scripts.executive_demo prepare /local/recovery/demo
python -m scripts.executive_demo restore /local/backups/demo-v3.sqlite3 /local/recovery/demo/demo.sqlite3
python -m scripts.executive_demo serve /local/recovery/demo
```

Use trusted snapshots and protect them like the live database. Backup can run while the demo is active. It copies a consistent SQLite snapshot to a fresh filename and checks version, required tables, database integrity and foreign keys. Restore invalidates saved sessions. Before allowing access, review restored roles and account activations since these roll back to the backup point. Sign in again and compare evidence hashes for an approved report. SQLite consistency checks give no protection against operator tampering. On Windows restrict access with the parent directory ACL. On Linux use an account-owned directory with 0700 access.

Before upgrading, back up the existing database. On first startup the application migrates supported v1 and v2 databases to v3. If rollback is required, restore the pre-upgrade copy into a fresh workspace and run the matching older checkout. Preserve the upgraded copy for review.

| Symptom | Check |
| --- | --- |
| Old UI appears on `5173` | Open `http://127.0.0.1:5173/v1/version` or **الإعدادات والصلاحيات → عن المنصة** to check active Git branch & commit SHA. Re-run `.\scripts\start_local.ps1 -StopStale` from the up-to-date workspace. |
| Connection refused / proxy error | Confirm backend health, port match and Vite startup output. |
| 401 or bootstrap failure | Confirm the workspace path. Use the first account and password for an existing database. |
| 429 during sign-in | Stop retries and verify credentials. Rehearse all demo logins in advance. Allow the five-minute throttle window to clear or use a fresh synthetic rehearsal workspace. Restarting the same database retains the throttle state. |
| 403 | Verify selected role, browser origin, CSRF session and Copilot facility grants. Sign in again after restoration. |
| 429 or transient 503 | Let in-flight work finish, then retry. Avoid running load benchmarks alongside an executive session. |
| Upload rejected | Use the generated CSV or a single-sheet XLSX with the mapped columns, supported facilities and scope. The manual study workbook has two sheets. |
| Backup refused | Check the source is a trusted GOTHI synthetic DB, the destination is new and both paths have appropriate access. |

[Arabic demo script](../demo/EXECUTIVE_DEMO_SCRIPT_AR.md) · [Release candidate notes](../../CHANGELOG.md)

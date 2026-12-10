<#
.SYNOPSIS
    Reliable local Windows launcher for GOTHI Intelligence (loopback-only).

.DESCRIPTION
    Resolves the repository root from its own path, displays active Git branch and commit,
    warns about uncommitted changes without altering or discarding them, validates Python,
    Node.js, npm, and application dependencies, detects port conflicts and stale GOTHI
    processes, clears stale Vite caches when the commit changes, starts backend (127.0.0.1:8000)
    and frontend (127.0.0.1:5173 dev or 127.0.0.1:4173 preview), verifies /health and /v1/version,
    opens the verified URL, and shuts down cleanly on Ctrl+C.

    NEVER silently switches branches, resets, stashes, installs system software, deletes databases,
    or terminates unrelated processes.

.PARAMETER Mode
    Frontend serving mode: 'dev' (Vite dev server on 127.0.0.1:5173) or 'preview' (built dist on 127.0.0.1:4173).
.PARAMETER ApiPort
    Loopback backend API port (default: 8000).
.PARAMETER WebPort
    Loopback frontend port (default: 5173 for dev, 4173 for preview).
.PARAMETER Update
    Explicit opt-in to run 'git pull --ff-only' ONLY when the working tree is completely clean.
.PARAMETER StopStale
    Explicit opt-in to stop positively identified stale GOTHI Uvicorn/Vite processes holding target ports.
.PARAMETER NoBrowser
    Do not automatically launch the default browser after readiness checks pass.
.PARAMETER DbPath
    Optional explicit SQLite database path (preserves existing default/GOTHI_DB_PATH when omitted).
#>
[CmdletBinding()]
param(
    [ValidateSet('dev', 'preview')]
    [string]$Mode = 'dev',
    [int]$ApiPort = 8000,
    [int]$WebPort = 0,
    [switch]$Update,
    [switch]$StopStale,
    [switch]$NoBrowser,
    [string]$DbPath = ''
)

$ErrorActionPreference = 'Stop'

if ($WebPort -eq 0) {
    if ($Mode -eq 'preview') { $WebPort = 4173 } else { $WebPort = 5173 }
}

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$FrontendDir = Join-Path $RepoRoot 'frontend'
$BackendUrl = "http://127.0.0.1:$ApiPort"
$FrontendUrl = "http://127.0.0.1:$WebPort"

Write-Host ''
Write-Host '============================================================' -ForegroundColor Yellow
Write-Host '  GOTHI Intelligence - Local Institutional Runtime Launcher' -ForegroundColor White
Write-Host '============================================================' -ForegroundColor Yellow
Write-Host "Workspace : $RepoRoot"
Write-Host "Mode      : $Mode"
Write-Host "Backend   : $BackendUrl"
Write-Host "Frontend  : $FrontendUrl"
Write-Host ''

# 1. Inspect Git state (read-only unless explicit -Update on clean tree)
$GitBranch = 'unavailable'
$GitCommit = 'unavailable'
$GitShort = 'unavailable'
$GitCmd = Get-Command git -ErrorAction SilentlyContinue
if ($GitCmd) {
    $b = (& git -C $RepoRoot rev-parse --abbrev-ref HEAD 2>$null)
    if ($LASTEXITCODE -eq 0 -and $b) { $GitBranch = $b.Trim() }
    $c = (& git -C $RepoRoot rev-parse HEAD 2>$null)
    if ($LASTEXITCODE -eq 0 -and $c) {
        $GitCommit = $c.Trim()
        if ($GitCommit.Length -ge 7) { $GitShort = $GitCommit.Substring(0, 7) }
    }
    $dirty = (& git -C $RepoRoot status --porcelain 2>$null)
    Write-Host "Git Branch: $GitBranch" -ForegroundColor Cyan
    Write-Host "Git Commit: $GitShort ($GitCommit)" -ForegroundColor Cyan
    if ($dirty) {
        Write-Warning 'Uncommitted local changes detected. Preserving working tree untouched (no reset, stash, or branch switch).'
        if ($Update) {
            throw 'Refusing -Update because uncommitted changes exist. Commit or review your changes first.'
        }
    } elseif ($Update) {
        Write-Host 'Explicit -Update requested on clean working tree: running git pull --ff-only...' -ForegroundColor Yellow
        & git -C $RepoRoot -c http.sslBackend=openssl pull --ff-only
        if ($LASTEXITCODE -ne 0) {
            throw 'git pull --ff-only failed. Resolve upstream synchronization manually.'
        }
        $GitCommit = (& git -C $RepoRoot rev-parse HEAD 2>$null).Trim()
        if ($GitCommit.Length -ge 7) { $GitShort = $GitCommit.Substring(0, 7) }
    }
} else {
    Write-Warning 'Git CLI not found on PATH; runtime build identity will report Git metadata as unavailable.'
}

# Verify this workspace actually contains the White & Gold institutional UI
if (-not (Test-Path (Join-Path $FrontendDir 'src\institutionalTheme.css'))) {
    Write-Warning 'This workspace does NOT contain frontend\src\institutionalTheme.css (it may be an older branch prior to develop ac6979a).'
}

# 2. Resolve Python interpreter (prefer repo .venv, never install system software)
function Resolve-PythonExe {
    param([string]$Root)
    $candidates = @(
        (Join-Path $Root '.venv\Scripts\python.exe')
    )
    # In linked Git worktrees, also check sibling primary/scratch .venv if local .venv absent
    $parent = Split-Path -Parent $Root
    $siblingVenv = Join-Path $parent 'GOTHI-Intelligence\.venv\Scripts\python.exe'
    if (Test-Path $siblingVenv) { $candidates += $siblingVenv }
    $pyCmd = Get-Command python -ErrorAction SilentlyContinue
    if ($pyCmd) { $candidates += $pyCmd.Source }

    foreach ($cand in $candidates) {
        if (Test-Path $cand) {
            $check = & $cand -c "import fastapi, uvicorn, openpyxl, fpdf, pptx, argon2, pydantic; print('OK')" 2>$null
            if ($LASTEXITCODE -eq 0 -and $check -eq 'OK') {
                return $cand
            }
        }
    }
    return $null
}

$PythonExe = Resolve-PythonExe -Root $RepoRoot
if (-not $PythonExe) {
    Write-Host ''
    Write-Host 'ERROR: No Python 3.12+ environment with GOTHI dependencies was found.' -ForegroundColor Red
    Write-Host 'Required packages: fastapi, uvicorn, openpyxl, fpdf2, python-pptx, argon2-cffi, pydantic.' -ForegroundColor Yellow
    Write-Host 'Setup instructions (from repository root):' -ForegroundColor White
    Write-Host '  python -m venv .venv' -ForegroundColor Gray
    Write-Host '  .\.venv\Scripts\python.exe -m pip install -r requirements.txt' -ForegroundColor Gray
    exit 1
}
Write-Host "Python    : $PythonExe" -ForegroundColor Green

# 3. Validate Node.js, npm, and frontend dependencies
$NodeCmd = Get-Command node -ErrorAction SilentlyContinue
$NpmCmd = Get-Command npm.cmd -ErrorAction SilentlyContinue
if (-not $NpmCmd) { $NpmCmd = Get-Command npm -ErrorAction SilentlyContinue }
if (-not $NodeCmd -or -not $NpmCmd) {
    Write-Host 'ERROR: Node.js and npm are required on PATH to run the GOTHI Intelligence frontend.' -ForegroundColor Red
    exit 1
}
Write-Host "Node.js   : $($NodeCmd.Source)" -ForegroundColor Green

if (-not (Test-Path (Join-Path $FrontendDir 'node_modules\vite\bin\vite.js'))) {
    Write-Host 'ERROR: Frontend dependencies are not installed in this workspace.' -ForegroundColor Red
    Write-Host "Run: npm --prefix `"$FrontendDir`" ci" -ForegroundColor Yellow
    exit 1
}

# 4. Invalidate stale Vite dependency cache when Git commit changes
$ViteCacheDir = Join-Path $FrontendDir 'node_modules\.vite'
$CommitMarker = Join-Path $FrontendDir 'node_modules\.gothi-vite-commit'
$PrevCommit = ''
if (Test-Path $CommitMarker) { $PrevCommit = (Get-Content $CommitMarker -Raw).Trim() }
if ($PrevCommit -ne $GitCommit -and (Test-Path $ViteCacheDir)) {
    Write-Host 'Clearing stale Vite cache after commit change...' -ForegroundColor Yellow
    Remove-Item -Recurse -Force $ViteCacheDir -ErrorAction SilentlyContinue
}
Set-Content -Path $CommitMarker -Value $GitCommit -Encoding UTF8 -NoNewline

# If preview mode, ensure dist exists or rebuild cleanly
if ($Mode -eq 'preview') {
    Write-Host 'Building fresh production frontend bundle for preview mode...' -ForegroundColor Cyan
    Push-Location $RepoRoot
    try {
        & $NpmCmd.Source --prefix frontend run build
        if ($LASTEXITCODE -ne 0) { throw 'Frontend production build failed.' }
    } finally {
        Pop-Location
    }
}

# 5. Detect port conflicts & positively identified stale GOTHI processes
function Test-PortConflict {
    param([int]$Port)
    $conns = Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object { $_.LocalPort -eq $Port }
    if (-not $conns) { return }
    $pids = $conns | Select-Object -ExpandProperty OwningProcess -Unique
    foreach ($procId in $pids) {
        $proc = Get-CimInstance Win32_Process -Filter "ProcessId = $procId" -ErrorAction SilentlyContinue
        $cmd = if ($proc) { [string]$proc.CommandLine } else { '<unknown>' }
        $isGothi = ($cmd -match 'GOTHI-Intelligence') -and ($cmd -match 'uvicorn|vite|executive_demo|gothi\.api')
        if ($isGothi -and $StopStale) {
            Write-Warning "Stopping positively identified stale GOTHI process PID $procId on port ${Port}: $cmd"
            Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
            Start-Sleep -Milliseconds 600
        } elseif ($isGothi) {
            Write-Host ''
            Write-Host "ERROR: Port $Port is held by a stale GOTHI process (PID $procId)." -ForegroundColor Red
            Write-Host "Command: $cmd" -ForegroundColor Gray
            Write-Host "Re-run with -StopStale to stop only positively identified stale GOTHI processes, or stop PID $procId manually." -ForegroundColor Yellow
            exit 1
        } else {
            Write-Host ''
            Write-Host "ERROR: Port $Port is in use by an UNRELATED process (PID $procId)." -ForegroundColor Red
            Write-Host "Command: $cmd" -ForegroundColor Gray
            Write-Host 'GOTHI will NOT terminate unrelated processes. Free the port or specify -ApiPort / -WebPort.' -ForegroundColor Yellow
            exit 1
        }
    }
}

Test-PortConflict -Port $ApiPort
Test-PortConflict -Port $WebPort

# 6. Prepare environment (preserving existing DB/auth settings & loopback isolation)
$env:NO_PROXY = '127.0.0.1,localhost'
$env:HTTP_PROXY = ''
$env:HTTPS_PROXY = ''
$env:GOTHI_API_PORT = "$ApiPort"
$env:GOTHI_GIT_BRANCH = $GitBranch
$env:GOTHI_GIT_COMMIT = $GitCommit
if ($DbPath) {
    $env:GOTHI_DB_PATH = $DbPath
}

$ApiProc = $null
$WebProc = $null

function Stop-ManagedProcesses {
    Write-Host ''
    Write-Host 'Shutting down GOTHI Intelligence local runtime safely...' -ForegroundColor Yellow
    foreach ($p in @($WebProc, $ApiProc)) {
        if ($p -and -not $p.HasExited) {
            try {
                Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
            } catch {}
        }
    }
}

try {
    # Start Backend (Uvicorn on 127.0.0.1:$ApiPort)
    Write-Host "Starting backend API on $BackendUrl ..." -ForegroundColor Cyan
    $ApiArgs = @('-m', 'uvicorn', 'backend.gothi.api:app', '--host', '127.0.0.1', '--port', "$ApiPort")
    $ApiProc = Start-Process -FilePath $PythonExe -ArgumentList $ApiArgs -WorkingDirectory $RepoRoot -PassThru -NoNewWindow

    # Bounded backend readiness probe
    $apiReady = $false
    for ($i = 0; $i -lt 40; $i++) {
        if ($ApiProc.HasExited) {
            throw "Backend process exited prematurely with code $($ApiProc.ExitCode)."
        }
        try {
            $h = Invoke-RestMethod -Uri "$BackendUrl/health" -TimeoutSec 2 -ErrorAction Stop
            if ($h.status -eq 'ok') {
                $apiReady = $true
                break
            }
        } catch {}
        Start-Sleep -Milliseconds 400
    }
    if (-not $apiReady) {
        throw "Backend did not pass /health readiness check on $BackendUrl within timeout."
    }

    $ver = Invoke-RestMethod -Uri "$BackendUrl/v1/version" -TimeoutSec 3
    Write-Host "Backend READY  : v$($ver.app_version) | schema v$($ver.schema_version) | branch=$($ver.git_branch) | commit=$($ver.git_commit_short) | id=$($ver.backend_runtime_id)" -ForegroundColor Green

    # Start Frontend (Vite dev or preview on 127.0.0.1:$WebPort)
    $ViteBin = Join-Path $FrontendDir 'node_modules\vite\bin\vite.js'
    if ($Mode -eq 'preview') {
        $WebArgs = @($ViteBin, 'preview', '--host', '127.0.0.1', '--port', "$WebPort", '--strictPort')
    } else {
        $WebArgs = @($ViteBin, '--host', '127.0.0.1', '--port', "$WebPort", '--strictPort')
    }
    Write-Host "Starting frontend ($Mode) on $FrontendUrl ..." -ForegroundColor Cyan
    $WebProc = Start-Process -FilePath $NodeCmd.Source -ArgumentList $WebArgs -WorkingDirectory $FrontendDir -PassThru -NoNewWindow

    # Bounded frontend readiness probe
    $webReady = $false
    for ($i = 0; $i -lt 40; $i++) {
        if ($WebProc.HasExited) {
            throw "Frontend process exited prematurely with code $($WebProc.ExitCode)."
        }
        try {
            $resp = Invoke-WebRequest -Uri $FrontendUrl -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop
            if ($resp.StatusCode -eq 200) {
                $webReady = $true
                break
            }
        } catch {}
        Start-Sleep -Milliseconds 400
    }
    if (-not $webReady) {
        throw "Frontend did not respond on $FrontendUrl within timeout."
    }

    # Verify proxy /v1/version through frontend origin
    $proxiedVer = Invoke-RestMethod -Uri "$FrontendUrl/v1/version" -TimeoutSec 3
    if ($proxiedVer.backend_runtime_id -ne $ver.backend_runtime_id) {
        Write-Warning 'Frontend /v1/version proxy returned a different backend runtime ID than expected.'
    } else {
        Write-Host "Frontend READY : $FrontendUrl (verified proxy to backend $($proxiedVer.backend_runtime_id))" -ForegroundColor Green
    }

    Write-Host ''
    Write-Host '============================================================' -ForegroundColor Green
    Write-Host "  GOTHI Intelligence is running at: $FrontendUrl" -ForegroundColor White
    Write-Host "  API Health / Version          : $BackendUrl/v1/version" -ForegroundColor Gray
    Write-Host '  Press Ctrl+C in this window to stop both servers safely.' -ForegroundColor Yellow
    Write-Host '============================================================' -ForegroundColor Green
    Write-Host ''

    if (-not $NoBrowser) {
        Start-Process $FrontendUrl
    }

    while (-not $ApiProc.HasExited -and -not $WebProc.HasExited) {
        Start-Sleep -Milliseconds 500
    }
    if ($ApiProc.HasExited) {
        Write-Warning "Backend process exited with code $($ApiProc.ExitCode)."
    }
    if ($WebProc.HasExited) {
        Write-Warning "Frontend process exited with code $($WebProc.ExitCode)."
    }
} finally {
    Stop-ManagedProcesses
}

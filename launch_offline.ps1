# EchoMind AI — 100% Offline Complete Launcher (Ollama + FastAPI + Frontend + SOS)
$ErrorActionPreference = "Stop"

$BaseDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $BaseDir

Write-Host "========================================================================" -ForegroundColor Cyan
Write-Host "  ECHOMIND AI - 100% OFFLINE AI ASSISTANT + WOMEN'S SAFETY LAUNCHER" -ForegroundColor Cyan
Write-Host "========================================================================" -ForegroundColor Cyan
Write-Host "Workspace:   $BaseDir"
Write-Host "Entry Point: server.py (FastAPI + Local Frontend + Covert SOS)"
Write-Host ""

if (-not (Test-Path (Join-Path $BaseDir "server.py"))) {
    Write-Host "[ERROR] server.py not found in $BaseDir" -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    Write-Host "[ERROR] Python is not installed or not in PATH." -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

# -------------------------------------------------------------------------
# 1. Check / Start Local Ollama (Avoid Duplicate Processes)
# -------------------------------------------------------------------------
Write-Host "[1/4] Checking Local Ollama Runtime..."
$ollamaUrl = "http://127.0.0.1:11434/api/tags"
$ollamaReady = $false
$installedModels = @()

try {
    $tags = Invoke-RestMethod -Uri $ollamaUrl -TimeoutSec 2
    $ollamaReady = $true
    $installedModels = @($tags.models | ForEach-Object { $_.name })
    Write-Host "[OK] Ollama is already running on http://127.0.0.1:11434" -ForegroundColor Green
} catch {
    $ollamaExe = $null
    $cmdOllama = Get-Command ollama -ErrorAction SilentlyContinue
    if ($cmdOllama) { $ollamaExe = $cmdOllama.Source }
    if (-not $ollamaExe) {
        $candidates = @(
            (Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"),
            (Join-Path $env:ProgramFiles "Ollama\ollama.exe"),
            (Join-Path ${env:ProgramFiles(x86)} "Ollama\ollama.exe")
        )
        foreach ($cand in $candidates) {
            if ($cand -and (Test-Path $cand)) {
                $ollamaExe = $cand
                break
            }
        }
    }

    if (-not $ollamaExe) {
        Write-Host "[WARN] Ollama executable not found. Local AI will show Not Running, while SOS & Local DB remain usable offline." -ForegroundColor Yellow
    } else {
        Write-Host "[INFO] Starting Ollama locally ($ollamaExe serve)..."
        Start-Process -FilePath $ollamaExe -ArgumentList "serve" -WindowStyle Minimized | Out-Null
        for ($i = 0; $i -lt 15; $i++) {
            Start-Sleep -Seconds 1
            try {
                $tags = Invoke-RestMethod -Uri $ollamaUrl -TimeoutSec 2
                $ollamaReady = $true
                $installedModels = @($tags.models | ForEach-Object { $_.name })
                Write-Host "[OK] Ollama started and responded on http://127.0.0.1:11434" -ForegroundColor Green
                break
            } catch {}
        }
        if (-not $ollamaReady) {
            Write-Host "[WARN] Ollama did not respond within 15s. Continuing startup for SOS & Local UI..." -ForegroundColor Yellow
        }
    }
}

if ($ollamaReady) {
    if ($installedModels.Count -eq 0) {
        Write-Host "[WARN] No Ollama models installed locally. Run 'ollama pull qwen2.5:0.5b' when online." -ForegroundColor Yellow
    } else {
        Write-Host ("[OK] Installed models: " + ($installedModels -join ", ")) -ForegroundColor Green
    }
}

# -------------------------------------------------------------------------
# 2. Check / Start FastAPI Backend (Avoid Duplicate Processes)
# -------------------------------------------------------------------------
Write-Host "[2/4] Checking EchoMind FastAPI Backend (http://127.0.0.1:8000)..."
$healthUrl = "http://127.0.0.1:8000/api/health"
$backendReady = $false

try {
    $h = Invoke-RestMethod -Uri $healthUrl -TimeoutSec 2
    if ($h.ok -and $h.backendOnline) {
        $backendReady = $true
        Write-Host "[OK] FastAPI backend is already running (duplicate process prevented)." -ForegroundColor Green
    }
} catch {}

if (-not $backendReady) {
    $portInUse = $false
    try {
        $tcp = New-Object System.Net.Sockets.TcpClient("127.0.0.1", 8000)
        $tcp.Close()
        $portInUse = $true
    } catch {}

    if ($portInUse) {
        Write-Host "[ERROR] Port 8000 is occupied by another process that does not respond to /api/health." -ForegroundColor Red
        Write-Host "        Close that process and run START_ECHOMIND_OFFLINE.bat again." -ForegroundColor Yellow
        Read-Host "Press Enter to exit"
        exit 1
    }

    Write-Host "[INFO] Starting EchoMind AI Backend (python -m uvicorn server:app)..."
    Start-Process -FilePath $pythonCmd.Source -ArgumentList @("-m", "uvicorn", "server:app", "--host", "127.0.0.1", "--port", "8000") -WorkingDirectory $BaseDir -WindowStyle Minimized | Out-Null

    for ($i = 0; $i -lt 25; $i++) {
        Start-Sleep -Seconds 1
        try {
            $h = Invoke-RestMethod -Uri $healthUrl -TimeoutSec 2
            if ($h.ok) {
                $backendReady = $true
                Write-Host "[OK] FastAPI backend health verified (HTTP 200 /api/health)." -ForegroundColor Green
                break
            }
        } catch {}
    }

    if (-not $backendReady) {
        Write-Host "[ERROR] FastAPI backend did not respond on http://127.0.0.1:8000/api/health within 25s." -ForegroundColor Red
        Write-Host "        Run 'python -m uvicorn server:app --host 127.0.0.1 --port 8000' directly to see the traceback." -ForegroundColor Yellow
        Read-Host "Press Enter to exit"
        exit 1
    }
}

# -------------------------------------------------------------------------
# 3. Verify Frontend Accessibility, Selected Model & Android SMS Gateway
# -------------------------------------------------------------------------
Write-Host "[3/4] Verifying Frontend Pages, Selected Model & Android SMS Gateway..."
$frontendOk = $false
try {
    $rHome = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:8000/home.html" -TimeoutSec 3
    $rChat = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:8000/chat.html" -TimeoutSec 3
    if ($rHome.StatusCode -ne 200 -or $rChat.StatusCode -ne 200) {
        throw "Unexpected HTTP status"
    }
    $frontendOk = $true
    Write-Host "[OK] Frontend verified (home.html & chat.html HTTP 200)." -ForegroundColor Green
} catch {
    Write-Host "[ERROR] Frontend pages did not return HTTP 200 on http://127.0.0.1:8000." -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

$finalHealth = Invoke-RestMethod -Uri $healthUrl -TimeoutSec 3
$olConnected = [bool]$finalHealth.ollama.connected
$activeModel = [string]$finalHealth.ollama.activeModel
$installedList = @($finalHealth.ollama.models)
$modelAvail = ($olConnected -and $activeModel -and ($installedList -contains $activeModel))

# Probe configured Android SMS Gateway endpoint(s) saved in SQLite without touching tokens
$gwStatusText = "Not Configured"
$gwEndpoints = @()
$dbFile = Join-Path $BaseDir "data\echomind.db"
if (Test-Path $dbFile) {
    try {
        $env:ECHOMIND_PROBE_DB = $dbFile
        $pyProbe = @'
import os, sqlite3
c = sqlite3.connect(os.environ["ECHOMIND_PROBE_DB"])
rows = c.execute(
    "SELECT DISTINCT sms_bridge_endpoint FROM sos_settings "
    "WHERE sms_bridge_endpoint IS NOT NULL AND TRIM(sms_bridge_endpoint) != ''"
).fetchall()
print("\n".join(r[0] for r in rows))
'@
        $rawEps = $pyProbe | & $pythonCmd.Source - 2>$null
        Remove-Item Env:ECHOMIND_PROBE_DB -ErrorAction SilentlyContinue
        foreach ($ep in ($rawEps -split "`n")) {
            $trimEp = $ep.Trim()
            if ($trimEp) { $gwEndpoints += $trimEp }
        }
    } catch {
        Remove-Item Env:ECHOMIND_PROBE_DB -ErrorAction SilentlyContinue
    }
}
if ($gwEndpoints.Count -gt 0) {
    $anyGwUp = $false
    foreach ($ep in $gwEndpoints) {
        if ($ep -match "^COM\d+$") {
            $gwStatusText = "Configured USB COM ($ep)"
            $anyGwUp = $true
            break
        }
        $probeTarget = $ep.TrimEnd("/") + "/health"
        try {
            $gwResp = Invoke-RestMethod -Uri $probeTarget -TimeoutSec 2 -ErrorAction Stop
            $gwStatusText = "Connected ($ep)"
            $anyGwUp = $true
            break
        } catch {
            $statusCode = $null
            if ($_.Exception.Response) {
                $statusCode = [int]$_.Exception.Response.StatusCode
            }
            if ($statusCode -eq 401) {
                $gwStatusText = "Connected (Token Protected: $ep)"
                $anyGwUp = $true
                break
            }
        }
    }
    if (-not $anyGwUp) {
        $gwStatusText = "Disconnected ($($gwEndpoints -join ', '))"
    }
}

$olState = if ($olConnected) { "Connected ($activeModel)" } else { "Disconnected" }
$modelState = if ($modelAvail) { "Available ($activeModel)" } else { "Missing ($activeModel)" }
$sosState = if ($finalHealth.sosReady -and $finalHealth.databaseReady) { "Ready" } else { "Error" }
$dbState = if ($finalHealth.databaseReady) { "Ready" } else { "Error" }
$feState = if ($frontendOk) { "Ready" } else { "Error" }

$ramLine = "Unknown"
try {
    $osInfo = Get-CimInstance Win32_OperatingSystem -ErrorAction Stop
    $freeGb = [math]::Round($osInfo.FreePhysicalMemory / 1MB, 2)
    $totGb = [math]::Round($osInfo.TotalVisibleMemorySize / 1MB, 2)
    $ramLine = "$freeGb GB free / $totGb GB total"
} catch {}

Write-Host ""
Write-Host "========================================================================" -ForegroundColor Cyan
Write-Host "  ECHOMIND AI LIVE STATUS" -ForegroundColor Cyan
Write-Host "  - FastAPI Backend:     Running (http://127.0.0.1:8000)" -ForegroundColor Green
Write-Host "  - Frontend UI:         $feState (http://127.0.0.1:8000/chat.html)"
Write-Host "  - Ollama Daemon:       $olState"
Write-Host "  - Selected Model:      $modelState"
Write-Host "  - Available RAM:       $ramLine"
Write-Host "  - Android SMS Gateway: $gwStatusText"
Write-Host "  - SOS Local Core:      $sosState"
Write-Host "  - Local Database:      $dbState"
Write-Host "========================================================================" -ForegroundColor Cyan
if (-not $olConnected) {
    Write-Host "[ATTENTION] Ollama is disconnected. Chat requires 'ollama serve'; SOS still works." -ForegroundColor Yellow
} elseif (-not $modelAvail) {
    Write-Host "[ATTENTION] Selected model '$activeModel' is missing locally. Run 'ollama pull $activeModel' when online." -ForegroundColor Yellow
} elseif ($installedList -notcontains "qwen2.5:1.5b" -and $installedList -notcontains "qwen2.5:3b") {
    Write-Host "[TIP] Optional quality upgrade when online: 'ollama pull qwen2.5:1.5b' (~986 MB)." -ForegroundColor DarkCyan
}
if ($gwStatusText -like "Disconnected*") {
    Write-Host "[ATTENTION] Android SMS Gateway is unreachable. Start termux_sms_gateway.py on your phone on port 8082." -ForegroundColor Yellow
}

# -------------------------------------------------------------------------
# 4. Open Default Browser
# -------------------------------------------------------------------------
Write-Host "[4/4] Opening EchoMind AI in your default browser..."
Start-Process "http://127.0.0.1:8000/chat.html"
Write-Host ""
Write-Host "Keep the minimized Python/Ollama windows open while using EchoMind AI." -ForegroundColor DarkGray
Read-Host "Press Enter to close this launcher summary (services keep running)"

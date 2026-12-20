# EchoMind AI — Mobile HTTPS + Laptop Synchronized Launcher (Ollama + FastAPI + PWA)
$ErrorActionPreference = "Stop"

$BaseDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $BaseDir

Write-Host "========================================================================" -ForegroundColor Cyan
Write-Host "  ECHOMIND AI - WINDOWS LAPTOP + ANDROID/IOS HTTPS PWA LAUNCHER" -ForegroundColor Cyan
Write-Host "========================================================================" -ForegroundColor Cyan
Write-Host "Workspace: $BaseDir"
Write-Host ""

$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    Write-Host "[ERROR] Python is not installed or not in PATH." -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

# 1. Ensure PWA raster PNG icons & splash screens exist (works 100% offline)
if (-not (Test-Path (Join-Path $BaseDir "assets\icons\icon-192.png")) -or -not (Test-Path (Join-Path $BaseDir "assets\icons\icon-512.png")) -or -not (Test-Path (Join-Path $BaseDir "assets\icons\apple-touch-icon-180.png"))) {
    Write-Host "[1/4] Generating mobile PNG icons, maskable icon & splash screens..."
    & $pythonCmd.Source (Join-Path $BaseDir "generate_pwa_assets.py")
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[WARN] Icon generator failed; SVG fallback remains active." -ForegroundColor Yellow
    }
} else {
    Write-Host "[1/4] Mobile PNG icons & splash screens already present." -ForegroundColor Green
}

# 2. Ensure local HTTPS TLS certificate exists (required for phone mic, GPS & PWA install)
$certPath = Join-Path $BaseDir "data\certs\echomind-local.pem"
$keyPath = Join-Path $BaseDir "data\certs\echomind-local-key.pem"
if (-not (Test-Path $certPath) -or -not (Test-Path $keyPath)) {
    Write-Host "[2/4] Generating local HTTPS certificate for mobile mic, GPS & PWA..."
    & $pythonCmd.Source (Join-Path $BaseDir "generate_local_https_cert.py")
    if ($LASTEXITCODE -ne 0) {
        Read-Host "Press Enter to exit"
        exit 1
    }
} else {
    Write-Host "[2/4] Local HTTPS certificate found." -ForegroundColor Green
}

# 3. Check / start local Ollama daemon (so phone & laptop share the exact same AI brain)
Write-Host "[3/4] Checking Local Ollama Runtime..."
$ollamaReady = $false
try {
    $null = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 2
    $ollamaReady = $true
    Write-Host "[OK] Ollama is already running on http://127.0.0.1:11434" -ForegroundColor Green
} catch {
    $ollamaExe = $null
    $cmdOllama = Get-Command ollama -ErrorAction SilentlyContinue
    if ($cmdOllama) { $ollamaExe = $cmdOllama.Source }
    if (-not $ollamaExe) {
        foreach ($cand in @(
            (Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"),
            (Join-Path $env:ProgramFiles "Ollama\ollama.exe")
        )) {
            if ($cand -and (Test-Path $cand)) { $ollamaExe = $cand; break }
        }
    }
    if ($ollamaExe) {
        Write-Host "[INFO] Starting Ollama locally..."
        Start-Process -FilePath $ollamaExe -ArgumentList "serve" -WindowStyle Minimized | Out-Null
        for ($i = 0; $i -lt 15; $i++) {
            Start-Sleep -Seconds 1
            try {
                $null = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 2
                $ollamaReady = $true
                Write-Host "[OK] Ollama started." -ForegroundColor Green
                break
            } catch {}
        }
    } else {
        Write-Host "[WARN] Ollama not found in PATH; install or start Ollama for AI chat." -ForegroundColor Yellow
    }
}

# Detect laptop LAN IPv4 addresses for phone access
$lanIps = @()
try {
    $lanIps = @(
        Get-NetIPAddress -AddressFamily IPv4 -ErrorAction Stop |
        Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" } |
        Select-Object -ExpandProperty IPAddress -Unique
    )
} catch {}
if ($lanIps.Count -eq 0) {
    $lanIps = @("YOUR_LAPTOP_IP")
}

# 4. Prevent silent port collision on 8000
$portBusy = $false
try {
    $tcp = New-Object System.Net.Sockets.TcpClient("127.0.0.1", 8000)
    $tcp.Close()
    $portBusy = $true
} catch {}
if ($portBusy) {
    Write-Host "[WARN] Port 8000 is already in use (maybe START_ECHOMIND_OFFLINE.bat HTTP server is running)." -ForegroundColor Yellow
    Write-Host "       Stop the existing server on port 8000 first so HTTPS can bind cleanly." -ForegroundColor Yellow
    Read-Host "Press Enter to exit"
    exit 1
}

$env:ECHOMIND_HOST = "0.0.0.0"
$env:ECHOMIND_PORT = "8000"
$env:ECHOMIND_SSL_CERT = $certPath
$env:ECHOMIND_SSL_KEY = $keyPath

Write-Host ""
Write-Host "========================================================================" -ForegroundColor Cyan
Write-Host "  [4/4] ECHOMIND AI HTTPS SERVER READY (Laptop + Mobile Synchronized)" -ForegroundColor Green
Write-Host "  - Windows Laptop URL:  https://127.0.0.1:8000/chat.html" -ForegroundColor White
foreach ($ip in $lanIps) {
    Write-Host "  - Android / iOS URL:   https://$($ip):8000/chat.html" -ForegroundColor Cyan
}
Write-Host ""
Write-Host "  Phone Tips:" -ForegroundColor Yellow
Write-Host "  1. Connect your phone to the SAME Wi-Fi or laptop mobile hotspot."
Write-Host "  2. If using self-signed cert, tap Advanced -> Proceed once."
Write-Host "  3. Sign in with the SAME account to sync chats between laptop & phone."
Write-Host "  4. If phone cannot connect, run once in Admin PowerShell:"
Write-Host "     New-NetFirewallRule -DisplayName 'EchoMind 8000' -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow -Profile Private"
Write-Host "========================================================================" -ForegroundColor Cyan
Write-Host ""

& $pythonCmd.Source (Join-Path $BaseDir "server.py")
Read-Host "Server stopped. Press Enter to exit"

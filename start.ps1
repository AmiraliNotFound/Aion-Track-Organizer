Write-Host "================================================" -ForegroundColor Cyan
Write-Host "      AION TRACK ARCHIVE ORGANIZER BOOT" -ForegroundColor Cyan
Write-Host "================================================" -ForegroundColor Cyan

# Check if virtual env is ready
if (-not (Test-Path ".venv")) {
    Write-Host "Error: Virtual environment (.venv) not found. Please setup first." -ForegroundColor Red
    Exit 1
}

# Start FastAPI backend in background
Write-Host "[1/3] Starting Python FastAPI Backend on port 8000..." -ForegroundColor Green
$BackendProcess = Start-Process -NoNewWindow -PassThru -FilePath ".venv\Scripts\python" -ArgumentList "-m uvicorn backend.main:app --host 127.0.0.1 --port 8000"

# Start Vite Frontend in background
Write-Host "[2/3] Starting React Dev Server..." -ForegroundColor Green
$FrontendProcess = Start-Process -NoNewWindow -PassThru -FilePath "cmd" -ArgumentList "/c npm run dev --prefix frontend"

# Wait a moment for boot
Start-Sleep -Seconds 3

# Launch web interface
Write-Host "[3/3] Launching Web Interface..." -ForegroundColor Green
Start-Process "http://localhost:5173"

Write-Host "================================================" -ForegroundColor Cyan
Write-Host "Services are running! Press Ctrl+C in this terminal to stop." -ForegroundColor Yellow
Write-Host "================================================" -ForegroundColor Cyan

# Trap Ctrl+C to kill background processes on exit
try {
    while ($true) {
        Start-Sleep 1
    }
}
finally {
    Write-Host "Shutting down servers..." -ForegroundColor Red
    if ($BackendProcess) { Stop-Process -Id $BackendProcess.Id -Force -ErrorAction SilentlyContinue }
    if ($FrontendProcess) { Stop-Process -Id $FrontendProcess.Id -Force -ErrorAction SilentlyContinue }
    Write-Host "Terminated successfully." -ForegroundColor Green
}

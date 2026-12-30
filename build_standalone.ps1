param(
    [string]$OutputPath = "D:\MUSICS\Aion-Track-Organizer.exe",
    [switch]$SkipBackend,
    [switch]$SkipTauri
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$MingwBin = "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\BrechtSanders.WinLibs.POSIX.UCRT_Microsoft.Winget.Source_8wekyb3d8bbwe\mingw64\bin"
$CargoBin = "$env:USERPROFILE\.cargo\bin"

if (Test-Path $MingwBin) { $env:PATH = "$MingwBin;$env:PATH" }
if (Test-Path $CargoBin) { $env:PATH = "$CargoBin;$env:PATH" }

if (-not $SkipBackend) {
    Write-Host "[1/4] Building Python backend sidecar (aion-backend.exe)..."
    Push-Location $RepoRoot
    try {
        & "$RepoRoot\.venv\Scripts\pyinstaller.exe" --noconfirm "$RepoRoot\Aion-Track-Organizer.spec"
        if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed" }
        Copy-Item "$RepoRoot\dist\Aion-Track-Organizer.exe" "$RepoRoot\dist\aion-backend.exe" -Force
    } finally { Pop-Location }
}

if (-not $SkipTauri) {
    Write-Host "[2/4] Building Tauri desktop binary (aion-track-organizer.exe)..."
    Push-Location "$RepoRoot\src-tauri"
    try {
        cargo +stable-gnu build --release --offline
        if ($LASTEXITCODE -ne 0) { throw "Tauri cargo build failed" }
    } finally { Pop-Location }
}

Write-Host "[3/4] Building standalone SFX stub..."
Push-Location "$RepoRoot\src-standalone"
try {
    cargo +stable-gnu build --release --offline
    if ($LASTEXITCODE -ne 0) { throw "Standalone stub build failed" }
} finally { Pop-Location }

Write-Host "[4/4] Packing single standalone exe -> $OutputPath"
$StubExe = "$RepoRoot\src-standalone\target\release\aion-standalone-stub.exe"
$TauriExe = "$RepoRoot\src-tauri\target\release\aion-track-organizer.exe"
$WebViewDll = Join-Path (Split-Path -Parent $TauriExe) "WebView2Loader.dll"
$BackendExe = "$RepoRoot\dist\Aion-Track-Organizer.exe"
if (-not (Test-Path $BackendExe)) {
    $BackendExe = "$RepoRoot\dist\aion-backend.exe"
}

foreach ($f in @($StubExe, $TauriExe, $WebViewDll, $BackendExe)) {
    if (-not (Test-Path $f)) { throw "Missing build artifact: $f" }
}

$Files = @(
    @{ Name = "aion-track-organizer.exe"; Path = $TauriExe },
    @{ Name = "WebView2Loader.dll";       Path = $WebViewDll },
    @{ Name = "aion-backend.exe";         Path = $BackendExe }
)

# Compute combined SHA-256 hash (first 16 hex chars)
$sha = [System.Security.Cryptography.SHA256]::Create()
$hashInput = New-Object System.IO.MemoryStream
foreach ($entry in $Files) {
    $fh = (Get-FileHash -Path $entry.Path -Algorithm SHA256).Hash
    $bytes = [System.Text.Encoding]::UTF8.GetBytes("$($entry.Name):$fh;")
    $hashInput.Write($bytes, 0, $bytes.Length)
}
$buildHash = ([BitConverter]::ToString($sha.ComputeHash($hashInput.ToArray())) -replace "-", "").ToLower().Substring(0, 16)
$sha.Dispose()
$hashInput.Dispose()

$TempOut = "$OutputPath.tmp"
$outStream = [System.IO.File]::Open($TempOut, [System.IO.FileMode]::Create, [System.IO.FileAccess]::Write)
try {
    # 1. Copy stub PE executable
    $stubStream = [System.IO.File]::OpenRead($StubExe)
    try { $stubStream.CopyTo($outStream) } finally { $stubStream.Dispose() }

    $payloadOffset = [uint64]$outStream.Position

    # 2. Write each embedded file
    foreach ($entry in $Files) {
        $nameBytes = [System.Text.Encoding]::UTF8.GetBytes($entry.Name)
        $outStream.Write([BitConverter]::GetBytes([uint32]$nameBytes.Length), 0, 4)
        $outStream.Write($nameBytes, 0, $nameBytes.Length)

        $fileInfo = Get-Item $entry.Path
        $outStream.Write([BitConverter]::GetBytes([uint64]$fileInfo.Length), 0, 8)

        $inStream = [System.IO.File]::OpenRead($entry.Path)
        try { $inStream.CopyTo($outStream) } finally { $inStream.Dispose() }
    }

    # 3. Write 40-byte footer: payload_offset (8) + file_count (4) + build_hash (16) + magic (12)
    $outStream.Write([BitConverter]::GetBytes($payloadOffset), 0, 8)
    $outStream.Write([BitConverter]::GetBytes([uint32]$Files.Count), 0, 4)
    $hashBytes = [System.Text.Encoding]::ASCII.GetBytes($buildHash)
    $outStream.Write($hashBytes, 0, 16)
    $magicBytes = [System.Text.Encoding]::ASCII.GetBytes("AION_SFX_V1`0")
    $outStream.Write($magicBytes, 0, 12)
} finally {
    $outStream.Dispose()
}

Move-Item -Path $TempOut -Destination $OutputPath -Force
$finalSizeMB = [Math]::Round((Get-Item $OutputPath).Length / 1MB, 2)
Write-Host "Done! Standalone exe built: $OutputPath ($finalSizeMB MB, hash=$buildHash)"

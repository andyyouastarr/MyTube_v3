$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$VendorBin = Join-Path $ProjectRoot "vendor\bin"
$SpecPath = Join-Path $ProjectRoot "MyTube.spec"

New-Item -ItemType Directory -Force -Path $VendorBin | Out-Null

function Copy-ToolFromPath {
    param(
        [Parameter(Mandatory = $true)]
        [string] $Name
    )

    $ToolPath = (Get-Command $Name -ErrorAction SilentlyContinue).Source
    if (-not $ToolPath) {
        Write-Warning "$Name was not found in PATH. The app may not work reliably without it."
        return
    }

    Copy-Item -LiteralPath $ToolPath -Destination (Join-Path $VendorBin $Name) -Force
    Write-Host "Bundled $Name from $ToolPath"
}

Copy-ToolFromPath "ffmpeg.exe"
Copy-ToolFromPath "deno.exe"

Push-Location $ProjectRoot
try {
    python -m pip install -U -r requirements.txt
    python -m PyInstaller --clean --noconfirm $SpecPath
}
finally {
    Pop-Location
}

$ExePath = Join-Path $ProjectRoot "dist\MyTube\MyTube.exe"
if (-not (Test-Path $ExePath)) {
    throw "Build failed: $ExePath was not created."
}

Write-Host ""
Write-Host "Built: $ExePath"

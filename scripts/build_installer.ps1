$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$AppExe = Join-Path $ProjectRoot "dist\MyTube\MyTube.exe"
$InstallerScript = Join-Path $ProjectRoot "installer\MyTube.iss"

function Find-InnoCompiler {
    $Command = Get-Command "ISCC.exe" -ErrorAction SilentlyContinue
    if ($Command) {
        return $Command.Source
    }

    $RegistryRoots = @(
        "HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*",
        "HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*",
        "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*"
    )

    foreach ($Root in $RegistryRoots) {
        $Install = Get-ItemProperty $Root -ErrorAction SilentlyContinue |
            Where-Object { $_.DisplayName -like "*Inno Setup*" } |
            Select-Object -First 1

        if ($Install -and $Install.InstallLocation) {
            $Candidate = Join-Path $Install.InstallLocation "ISCC.exe"
            if (Test-Path $Candidate) {
                return $Candidate
            }
        }
    }

    $Candidates = @(
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
    )

    foreach ($Candidate in $Candidates) {
        if (Test-Path $Candidate) {
            return $Candidate
        }
    }

    return $null
}

if (-not (Test-Path $AppExe)) {
    & (Join-Path $PSScriptRoot "build_exe.ps1")
}

$Iscc = Find-InnoCompiler
if (-not $Iscc) {
    throw "Inno Setup compiler ISCC.exe was not found. Install Inno Setup, then run this script again."
}

Push-Location (Join-Path $ProjectRoot "installer")
try {
    & $Iscc $InstallerScript
}
finally {
    Pop-Location
}

$InstallerExe = Join-Path $ProjectRoot "release\MyTube.exe"
if (-not (Test-Path $InstallerExe)) {
    throw "Installer build failed: $InstallerExe was not created."
}

Write-Host ""
Write-Host "Built installer: $InstallerExe"

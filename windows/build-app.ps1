# Build the Windows app: FreeMail-v<VERSION>-windows-x64-portable.exe (single file, no install) and
# ...-setup.exe (per-user installer, Start Menu shortcut, in-app update).
# Run on Windows, from PowerShell 5.1+:   windows\build-app.ps1 [-Python .venv\Scripts\python.exe]
# Neither file is Authenticode-signed: Windows SmartScreen shows "unknown publisher" for a copy downloaded
# with a browser (More info > Run anyway). The in-app update downloads the setup itself, so it is not flagged.
param([string]$Python = ".venv\Scripts\python.exe")
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

function Run([string]$what, [scriptblock]$cmd) {
    & $cmd
    if ($LASTEXITCODE -ne 0) { throw "$what failed (exit code $LASTEXITCODE)" }
}

$version = (Get-Content VERSION -Raw).Trim()
$portable = "FreeMail-v$version-windows-x64-portable.exe"
$setup = "FreeMail-v$version-windows-x64-setup.exe"

Run "pip install" { & $Python -m pip install -q -r requirements.txt -r windows/requirements.txt }
Remove-Item build\win, dist-win -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory build\win -Force | Out-Null
Run "icon" { & $Python windows/make_icon.py web/icons/icon-512.png build/win/FreeMail.ico }

$here = $PWD.Path
Run "PyInstaller" {
    # --onefile: a single portable exe (no folder to unzip); --noupx avoids the extra antivirus false positives
    # that UPX-packed executables are prone to. sys._MEIPASS (see macapp.BUNDLE) resolves the same way as --onedir.
    & $Python -m PyInstaller --noconfirm --clean --onefile --windowed --noupx --name FreeMail `
        --icon "$here\build\win\FreeMail.ico" `
        --distpath dist-win --workpath build\win\work --specpath build\win `
        --add-data "$here\web;web" --add-data "$here\VERSION;." `
        --add-data "$here\rules.example.yaml;." --add-data "$here\filters.example.yaml;." --add-data "$here\config.example.yaml;." `
        --collect-submodules keyring --hidden-import keyring.backends.Windows `
        --exclude-module playwright `
        winapp.py
}

Remove-Item $portable -ErrorAction SilentlyContinue
Copy-Item dist-win\FreeMail.exe $portable
Write-Host "built: $portable"

$iscc = (Get-Command iscc -ErrorAction SilentlyContinue).Source
if (-not $iscc) {
    $iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe", "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") |
        Where-Object { Test-Path $_ } | Select-Object -First 1
}
if (-not $iscc) {
    if (Get-Command choco -ErrorAction SilentlyContinue) {
        Run "choco install innosetup" { choco install innosetup -y --no-progress }
        $iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
    } else {
        Write-Warning "Inno Setup 6 not found (https://jrsoftware.org/isdl.php): only the portable exe was built"
        exit 0
    }
}
Run "Inno Setup" { & $iscc "/DAppVersion=$version" windows\freemail.iss }
Write-Host "built: $setup"

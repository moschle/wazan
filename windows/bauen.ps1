# Builds the Windows installer windows\dist\wazan-setup-<version>.exe (run by
# .github/workflows/windows.yml on windows-latest; works on any Windows with Python 3.12 and Git).
#
#   python   a copy of the Python that runs this script (must be 3.12, 64 bit)
#   git      MinGit, newest release of Git for Windows
#   wazan    a shallow Git checkout of this repository on the branch main, so that the
#            self-update of wazan_app.py works as on the Mac
#   pakete   wheels of everything in requirements.txt: the first start needs no internet
#   ocr      Tesseract (tgk, fas, rus, ara, eng) and Poppler from conda-forge, optional component
param(
    [string]$Bau = "$PSScriptRoot\bau",
    [string]$Ausgabe = "$PSScriptRoot\dist",
    [switch]$OhneOcr
)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$Repo = (Resolve-Path "$PSScriptRoot\..").Path

function Pruefen($was) { if ($LASTEXITCODE) { throw "$was fehlgeschlagen (Exit $LASTEXITCODE)" } }

if (Test-Path $Bau) { Remove-Item -Recurse -Force $Bau }
New-Item -ItemType Directory -Force $Bau, $Ausgabe | Out-Null

# --- Python
$basis = (python -c "import sys; print(sys.base_prefix)").Trim()
$pyver = (python -c "import sys; print('%d.%d' % sys.version_info[:2])").Trim()
if ($pyver -ne "3.12") { throw "Python 3.12 erwartet, gefunden $pyver" }
Copy-Item -Recurse $basis "$Bau\python"
foreach ($weg in "Lib\test", "Lib\idlelib\idle_test", "Lib\site-packages\*") {
    Remove-Item -Recurse -Force "$Bau\python\$weg" -ErrorAction SilentlyContinue
}
& "$Bau\python\python.exe" -c "import venv, ensurepip, ssl, sqlite3"; Pruefen "Python-Kopie"

# --- MinGit
$kopf = if ($env:GH_TOKEN) { @{ Authorization = "Bearer $env:GH_TOKEN" } } else { @{} }
$gitrel = Invoke-RestMethod "https://api.github.com/repos/git-for-windows/git/releases/latest" -Headers $kopf
$mingit = $gitrel.assets | Where-Object { $_.name -match '^MinGit-[\d.]+-64-bit\.zip$' } | Select-Object -First 1
if (-not $mingit) { throw "MinGit nicht gefunden" }
Invoke-WebRequest $mingit.browser_download_url -OutFile "$Bau\mingit.zip"
Expand-Archive "$Bau\mingit.zip" "$Bau\git"
Remove-Item "$Bau\mingit.zip"
Write-Host "MinGit: $($mingit.name)"

# --- checkout: LF line endings as in the repository, branch main, origin on GitHub
# (fetch HEAD rather than clone: the workflow's checkout of a release tag has a detached HEAD)
git init --quiet "$Bau\wazan"; Pruefen "git init"
git -C "$Bau\wazan" config core.autocrlf false
git -C "$Bau\wazan" fetch --quiet --depth 1 "file:///$($Repo -replace '\\','/')" HEAD; Pruefen "git fetch"
git -C "$Bau\wazan" checkout --quiet -B main FETCH_HEAD; Pruefen "git checkout"
git -C "$Bau\wazan" remote add origin https://github.com/moschle/wazan.git
$version = (Select-String -Path "$Bau\wazan\src\wazan\corpus_core.py" -Pattern '^__version__ = "(.+)"').Matches[0].Groups[1].Value
Write-Host "wazan $version, $(git -C "$Bau\wazan" rev-parse --short HEAD)"

# --- wheels
& "$Bau\python\python.exe" -m pip wheel --quiet --wheel-dir "$Bau\pakete" -r "$Bau\wazan\requirements.txt"; Pruefen "pip wheel"
& "$Bau\python\python.exe" -m pip download --quiet --dest "$Bau\pakete" pip; Pruefen "pip download"

# --- try the offline setup once, as the installer will run it; build the icon with its Pillow
& "$Bau\python\python.exe" "$Bau\wazan\wazan_app.py" --nur-einrichten "$Bau\pakete"; Pruefen "Einrichten aus den Wheels"
& "$Bau\wazan\.venv\Scripts\python.exe" -c @"
from PIL import Image
Image.open(r'$Bau\wazan\assets\wazan_1024.png').save(r'$Bau\wazan.ico', sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
"@; Pruefen "Symbol"
Remove-Item -Recurse -Force "$Bau\wazan\.venv"
Get-ChildItem -Recurse -Directory -Filter __pycache__ "$Bau\python", "$Bau\wazan" | Remove-Item -Recurse -Force

# --- OCR
if (-not $OhneOcr) {
    $mm = "$Bau\micromamba.exe"
    Invoke-WebRequest "https://github.com/mamba-org/micromamba-releases/releases/latest/download/micromamba-win-64" -OutFile $mm
    $env:MAMBA_ROOT_PREFIX = "$Bau\mamba"
    & $mm create --yes --quiet -p "$Bau\ocrumgebung" -c conda-forge tesseract poppler; Pruefen "micromamba"
    New-Item -ItemType Directory -Force "$Bau\ocr\tessdata" | Out-Null
    Copy-Item -Recurse "$Bau\ocrumgebung\Library\bin" "$Bau\ocr\bin"
    foreach ($sprache in "tgk", "fas", "rus", "ara", "eng", "osd") {
        Invoke-WebRequest "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/$sprache.traineddata" -OutFile "$Bau\ocr\tessdata\$sprache.traineddata"
    }
    New-Item -ItemType Directory -Force "$Bau\ocr\lizenzen" | Out-Null
    Get-ChildItem "$Bau\ocrumgebung\pkgs", "$Bau\mamba\pkgs" -Recurse -Filter "LICENSE*" -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -match '\\(tesseract|poppler|leptonica)[-\\]' } |
        ForEach-Object { Copy-Item $_.FullName "$Bau\ocr\lizenzen\$($_.Directory.Parent.Parent.Name)-$($_.Name)" -ErrorAction SilentlyContinue }
    & "$Bau\ocr\bin\tesseract.exe" --list-langs; Pruefen "tesseract"
    & "$Bau\ocr\bin\pdftoppm.exe" -v; Pruefen "pdftoppm"
    Remove-Item -Recurse -Force "$Bau\ocrumgebung", "$Bau\mamba", $mm -ErrorAction SilentlyContinue
}

# --- installer
$iscc = (Get-Command iscc -ErrorAction SilentlyContinue).Source
if (-not $iscc) { $iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" }
if (-not (Test-Path $iscc)) { choco install innosetup --yes --no-progress | Out-Null; $iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" }
$isccArgs = @("/Q", "/DVersion=$version", "/DBau=$Bau", "/O$Ausgabe")
if ($OhneOcr) { $isccArgs += "/DOhneOcr" }
& $iscc @isccArgs "$PSScriptRoot\wazan.iss"; Pruefen "Inno Setup"
Get-ChildItem $Ausgabe

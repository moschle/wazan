# Builds the Windows installer windows\dist\wazan-setup-<version>.exe (run by
# .github/workflows/windows.yml on windows-latest; works on any Windows with Python 3.12 and Git).
#
#   python   a copy of the Python that runs this script (must be 3.12, 64 bit)
#   git      MinGit from Git for Windows (fixed version, checked by SHA-256)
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

# Fixed versions with their SHA-256: a new version is taken over by changing these lines.
$MinGitUrl = "https://github.com/git-for-windows/git/releases/download/v2.56.1.windows.2/MinGit-2.56.1.2-64-bit.zip"
$MinGitSha = "e9a9cad9be796c049d2bf709aadb728d85615011675b8e0c67548bda66f30d28"
$MicromambaUrl = "https://github.com/mamba-org/micromamba-releases/releases/download/2.10.0-0/micromamba-win-64"
$MicromambaSha = "f8b4284bd4eb1134122eaf93b3ea6c7be567e596de5829e1a6f478e34e41974a"
$TessdataCommit = "87416418657359cb625c412a48b6e1d6d41c29bd"  # tesseract-ocr/tessdata_fast
$Tessdata = @{
    tgk = "7b32ed1374649b9b44b9a20ed07f1e86c1e1004c3bd11ce182496a47a18cb321"
    fas = "db1c0a91208aff00d3cf1ed2c1d23f76419afd5f024688b4f71adc3f2ce4a505"
    rus = "e16e5e036cce1d9ec2b00063cf8b54472625b9e14d893a169e2b0dedeb4df225"
    ara = "e3206d3dc87fd50c24a0fb9f01838615911d25168f4e64415244b67d2bb3e729"
    eng = "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2"
    osd = "9cf5d576fcc47564f11265841e5ca839001e7e6f38ff7f7aacf46d15a96b00ff"
}
$OcrPakete = @("tesseract>=5.5,<6", "poppler>=25,<27")  # conda-forge; the exact builds are listed in ocr\pakete.txt

function Pruefen($was) { if ($LASTEXITCODE) { throw "$was fehlgeschlagen (Exit $LASTEXITCODE)" } }

function Laden($url, $ziel, $sha) {
    Invoke-WebRequest $url -OutFile $ziel
    $ist = (Get-FileHash -Algorithm SHA256 $ziel).Hash.ToLower()
    if ($ist -ne $sha) { throw "Prüfsumme falsch: $url ($ist)" }
}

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
Laden $MinGitUrl "$Bau\mingit.zip" $MinGitSha
Expand-Archive "$Bau\mingit.zip" "$Bau\git"
Remove-Item "$Bau\mingit.zip"

# --- checkout: LF line endings as in the repository, branch main, origin on GitHub
# (fetch HEAD rather than clone: the workflow's checkout of a release tag has a detached HEAD)
git init --quiet "$Bau\wazan"; Pruefen "git init"
git -C "$Bau\wazan" config core.autocrlf false
git -C "$Bau\wazan" fetch --quiet --depth 1 "file:///$($Repo -replace '\\','/')" HEAD; Pruefen "git fetch"
git -C "$Bau\wazan" checkout --quiet -B main FETCH_HEAD; Pruefen "git checkout"
git -C "$Bau\wazan" remote add origin https://github.com/moschle/wazan.git
# git marks .git as hidden on Windows, and Inno Setup leaves hidden files out
(Get-Item -Force "$Bau\wazan\.git").Attributes = "Directory"
$version = (Select-String -Path "$Bau\wazan\src\wazan\corpus_core.py" -Pattern '^__version__ = "(.+)"').Matches[0].Groups[1].Value
Write-Host "wazan $version, $(git -C "$Bau\wazan" rev-parse --short HEAD)"

# --- wheels
# (with the Python running this script: the copy has no pip of its own, its venvs get pip from ensurepip)
python -m pip wheel --quiet --wheel-dir "$Bau\pakete" -r "$Bau\wazan\requirements.txt"; Pruefen "pip wheel"

# --- try the offline setup once, as the installer will run it; build the icon with its Pillow
& "$Bau\python\python.exe" "$Bau\wazan\wazan_app.py" --nur-einrichten; Pruefen "Einrichten aus den Wheels"
& "$Bau\wazan\.venv\Scripts\python.exe" -c @"
from PIL import Image
Image.open(r'$Bau\wazan\assets\wazan_1024.png').save(r'$Bau\wazan.ico', sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
"@; Pruefen "Symbol"
Remove-Item -Recurse -Force "$Bau\wazan\.venv"
Get-ChildItem -Recurse -Directory -Filter __pycache__ "$Bau\python", "$Bau\wazan" | Remove-Item -Recurse -Force

# --- OCR
if (-not $OhneOcr) {
    $mm = "$Bau\micromamba.exe"
    Laden $MicromambaUrl $mm $MicromambaSha
    $env:MAMBA_ROOT_PREFIX = "$Bau\mamba"
    & $mm create --yes --quiet -p "$Bau\ocrumgebung" --override-channels -c conda-forge @OcrPakete; Pruefen "micromamba"
    New-Item -ItemType Directory -Force "$Bau\ocr\tessdata" | Out-Null
    Copy-Item -Recurse "$Bau\ocrumgebung\Library\bin" "$Bau\ocr\bin"
    # exact builds with their MD5 from conda-forge, for the record
    & $mm env export -p "$Bau\ocrumgebung" --explicit --md5 | Set-Content -Encoding utf8 "$Bau\ocr\pakete.txt"; Pruefen "micromamba export"
    Get-Content "$Bau\ocr\pakete.txt" | Select-String "tesseract|poppler"
    foreach ($sprache in $Tessdata.Keys) {
        Laden "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/$TessdataCommit/$sprache.traineddata" "$Bau\ocr\tessdata\$sprache.traineddata" $Tessdata[$sprache]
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

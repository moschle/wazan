; Installer for wazan on Windows (Inno Setup 6). Built by windows\bauen.ps1, which passes
; /DVersion=<x.y.z> and /DBau=<folder with python, git, wazan, pakete, ocr, wazan.ico>.
;
; Installs for the current user only (no administrator rights) into
; %LOCALAPPDATA%\Programs\wazan. The app folder is a Git checkout on main, so wazan updates
; itself from published releases as on the Mac. The corpus and other files the user adds to it
; are left in place on uninstall.

#ifndef Version
  #define Version "0.0.0"
#endif
#ifndef Bau
  #define Bau "bau"
#endif

[Setup]
AppId={{8E0B9C6E-3C55-4B8B-9E61-0A7D3F6B2C41}
AppName=wazan
AppVersion={#Version}
AppVerName=wazan {#Version}
AppPublisher=Moritz Schlenstedt
AppPublisherURL=https://github.com/moschle/wazan
AppSupportURL=https://github.com/moschle/wazan/issues
AppUpdatesURL=https://github.com/moschle/wazan/releases
AppCopyright=Copyright (c) 2026 Moritz Schlenstedt
VersionInfoVersion={#Version}
VersionInfoProductName=wazan
VersionInfoProductVersion={#Version}
VersionInfoDescription=wazan installer
VersionInfoCompany=Moritz Schlenstedt
DefaultDirName={localappdata}\Programs\wazan
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputBaseFilename=wazan-setup-{#Version}
SetupIconFile={#Bau}\wazan.ico
UninstallDisplayIcon={app}\wazan.ico
UninstallDisplayName=wazan
LicenseFile={#Bau}\wazan\LICENSE
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ShowLanguageDialog=auto

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"

[CustomMessages]
en.Einrichten=Setting up wazan (Python packages)...
de.Einrichten=wazan wird eingerichtet (Python-Pakete) ...
ru.Einrichten=Настройка wazan (пакеты Python)...
en.EinrichtenFehler=Setting up the Python packages failed (exit code %1). Details: %2
de.EinrichtenFehler=Die Python-Pakete konnten nicht eingerichtet werden (Exit-Code %1). Einzelheiten: %2
ru.EinrichtenFehler=Не удалось установить пакеты Python (код %1). Подробности: %2
en.Ocr=Text recognition for scanned PDFs (Tesseract with Tajik, Poppler)
de.Ocr=Texterkennung für gescannte PDFs (Tesseract mit Tadschikisch, Poppler)
ru.Ocr=Распознавание текста в отсканированных PDF (Tesseract с таджикским, Poppler)
en.Kern=wazan with Python and Git
de.Kern=wazan mit Python und Git
ru.Kern=wazan с Python и Git
en.OhneWebView2=Microsoft Edge WebView2 was not found on this computer. wazan will open in your web browser instead of its own window. WebView2 can be installed from https://developer.microsoft.com/microsoft-edge/webview2/
de.OhneWebView2=Microsoft Edge WebView2 wurde auf diesem Rechner nicht gefunden. wazan öffnet sich darum im Webbrowser statt im eigenen Fenster. WebView2 gibt es unter https://developer.microsoft.com/microsoft-edge/webview2/
ru.OhneWebView2=Microsoft Edge WebView2 не найден на этом компьютере. wazan откроется в веб-браузере вместо собственного окна. WebView2: https://developer.microsoft.com/microsoft-edge/webview2/
en.Starten=Start wazan
de.Starten=wazan starten
ru.Starten=Запустить wazan

[Types]
Name: "voll"; Description: "{cm:Kern} + OCR"
Name: "kern"; Description: "{cm:Kern}"
Name: "eigen"; Description: "Custom"; Flags: iscustom

[Components]
Name: "kern"; Description: "{cm:Kern}"; Types: voll kern eigen; Flags: fixed
#ifndef OhneOcr
Name: "ocr"; Description: "{cm:Ocr}"; Types: voll
#endif

[Tasks]
Name: "desktop"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#Bau}\wazan.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Bau}\python\*"; DestDir: "{app}\python"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Bau}\git\*"; DestDir: "{app}\git"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Bau}\pakete\*"; DestDir: "{app}\pakete"; Flags: ignoreversion
Source: "{#Bau}\wazan\*"; DestDir: "{app}\wazan"; Flags: ignoreversion recursesubdirs createallsubdirs
#ifndef OhneOcr
Source: "{#Bau}\ocr\*"; DestDir: "{app}\ocr"; Components: ocr; Flags: ignoreversion recursesubdirs createallsubdirs
#endif

[Icons]
Name: "{autoprograms}\wazan"; Filename: "{app}\wazan\.venv\Scripts\pythonw.exe"; Parameters: """{app}\wazan\wazan_app.py"""; WorkingDir: "{app}\wazan"; IconFilename: "{app}\wazan.ico"
Name: "{autodesktop}\wazan"; Filename: "{app}\wazan\.venv\Scripts\pythonw.exe"; Parameters: """{app}\wazan\wazan_app.py"""; WorkingDir: "{app}\wazan"; IconFilename: "{app}\wazan.ico"; Tasks: desktop

[Run]
Filename: "{app}\wazan\.venv\Scripts\pythonw.exe"; Parameters: """{app}\wazan\wazan_app.py"""; WorkingDir: "{app}\wazan"; Description: "{cm:Starten}"; Flags: postinstall nowait skipifsilent; Check: EinrichtungGelungen

[UninstallDelete]
; what setup and the app created; the user's corpus in {app}\wazan stays
Type: filesandordirs; Name: "{app}\wazan\.venv"
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\git"
Type: filesandordirs; Name: "{app}\pakete"
Type: filesandordirs; Name: "{app}\ocr"

[Code]
var
  EinrichtungOk: Boolean;

function EinrichtungGelungen(): Boolean;
begin
  Result := EinrichtungOk;
end;

function GetCustomSetupExitCode(): Integer;
begin
  if EinrichtungOk then Result := 0 else Result := 1;
end;

function WebView2Vorhanden(): Boolean;
var
  V: String;
begin
  Result :=
    (RegQueryStringValue(HKLM, 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', V) and (V <> '') and (V <> '0.0.0.0')) or
    (RegQueryStringValue(HKCU, 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', V) and (V <> '') and (V <> '0.0.0.0'));
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Code: Integer;
  Log: String;
begin
  if CurStep = ssPostInstall then
  begin
    WizardForm.StatusLabel.Caption := CustomMessage('Einrichten');
    Log := ExpandConstant('{localappdata}\wazan\wazan.log');
    { wazan_app.py creates .venv and installs the wheels shipped in pakete, without internet }
    ForceDirectories(ExtractFileDir(Log));
    if not Exec(ExpandConstant('{cmd}'),
                '/c ""' + ExpandConstant('{app}\python\python.exe') + '" "' + ExpandConstant('{app}\wazan\wazan_app.py') +
                '" --nur-einrichten >> "' + Log + '" 2>&1"',
                ExpandConstant('{app}\wazan'), SW_HIDE, ewWaitUntilTerminated, Code) or (Code <> 0) then
    begin
      { setup stops here: no launch, exit code of the installer non-zero; a new run of the
        installer or a start of wazan (which installs from the same wheels) repairs it }
      EinrichtungOk := False;
      SuppressibleMsgBox(FmtMessage(CustomMessage('EinrichtenFehler'), [IntToStr(Code), Log]), mbCriticalError, MB_OK, IDOK);
      Exit;
    end;
    EinrichtungOk := True;
    if not WebView2Vorhanden() then
      SuppressibleMsgBox(CustomMessage('OhneWebView2'), mbInformation, MB_OK, IDOK);
  end;
end;

; Per-user installer of Free Mail (no administrator rights). Built by windows/build-app.ps1:
;   iscc /DAppVersion=1.2.3 windows\freemail.iss   ->  FreeMail-v1.2.3-windows-x64-setup.exe at the repo root
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6F3B5C1E-8B7A-4C57-9A0E-2D1F4B6C7E93}
AppName=Free Mail
AppVersion={#AppVersion}
AppPublisher=jabassou
AppPublisherURL=https://github.com/jabassou/free-mail
DefaultDirName={localappdata}\Programs\Free Mail
DefaultGroupName=Free Mail
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..
OutputBaseFilename=FreeMail-v{#AppVersion}-windows-x64-setup
SetupIconFile=..\build\win\FreeMail.ico
UninstallDisplayIcon={app}\FreeMail.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "Créer un raccourci sur le Bureau"; Flags: unchecked

[Files]
Source: "..\dist-win\FreeMail\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Free Mail"; Filename: "{app}\FreeMail.exe"
Name: "{autodesktop}\Free Mail"; Filename: "{app}\FreeMail.exe"; Tasks: desktopicon

[Run]
; interactive install: offer to start the app
Filename: "{app}\FreeMail.exe"; Description: "Lancer Free Mail"; Flags: nowait postinstall skipifsilent
; silent install = in-app update (winupdate.py): relaunch the app that was closed
Filename: "{app}\FreeMail.exe"; Flags: nowait runasoriginaluser; Check: WizardSilent
; user data (%APPDATA%\FreeMail) and the stored password are deliberately kept on uninstall

; Instalador do JoyDeck (Inno Setup)
[Setup]
AppId={{7B1D9C52-4E0A-4F2B-9C57-D0152C0717A1}
AppName=JoyDeck
AppVersion=2.4
DefaultDirName={autopf}\JoyDeck
UsePreviousAppDir=no
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=instalador
OutputBaseFilename=JoyDeck-Instalar
SetupIconFile=icone.ico
UninstallDisplayIcon={app}\JoyDeck.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "br"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Files]
Source: "dist\JoyDeck.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "drivers\ViGEmBus_1.22.0_x64_x86_arm64.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall; Check: FaltaViGEm
Source: "drivers\HidHide_1.5.230_x64.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall; Check: FaltaHidHide

[InstallDelete]
; limpa os nomes anteriores
Type: files; Name: "{autodesktop}\PSJoys.lnk"
Type: files; Name: "{autoprograms}\PSJoys.lnk"
Type: filesandordirs; Name: "{autopf}\PSJoys"
Type: files; Name: "{autodesktop}\Dois Controles.lnk"
Type: files; Name: "{autoprograms}\Dois Controles.lnk"
Type: filesandordirs; Name: "{autopf}\Dois Controles"

[Icons]
Name: "{autodesktop}\JoyDeck"; Filename: "{app}\JoyDeck.exe"
Name: "{autoprograms}\JoyDeck"; Filename: "{app}\JoyDeck.exe"

[Run]
Filename: "{tmp}\ViGEmBus_1.22.0_x64_x86_arm64.exe"; Parameters: "/exenoui /qn /norestart"; StatusMsg: "Instalando o ViGEmBus..."; Check: FaltaViGEm
Filename: "{tmp}\HidHide_1.5.230_x64.exe"; Parameters: "/exenoui /qn /norestart"; StatusMsg: "Instalando o HidHide..."; Check: FaltaHidHide
Filename: "{app}\JoyDeck.exe"; Description: "Abrir o JoyDeck"; Flags: postinstall nowait skipifsilent runasoriginaluser; Check: NaoPrecisaReiniciar

[Code]
var
  SemViGEm, SemHidHide: Boolean;

function InitializeSetup(): Boolean;
begin
  { decide uma vez, antes de instalar, o que falta }
  SemViGEm := not RegKeyExists(HKLM, 'SYSTEM\CurrentControlSet\Services\ViGEmBus');
  SemHidHide := not RegKeyExists(HKLM, 'SYSTEM\CurrentControlSet\Services\HidHide');
  Result := True;
end;

function FaltaViGEm(): Boolean;
begin
  Result := SemViGEm;
end;

function FaltaHidHide(): Boolean;
begin
  Result := SemHidHide;
end;

function NaoPrecisaReiniciar(): Boolean;
begin
  Result := not (SemViGEm or SemHidHide);
end;

function NeedRestart(): Boolean;
begin
  { so pede para reiniciar se um driver foi instalado; o usuario escolhe quando }
  Result := SemViGEm or SemHidHide;
end;

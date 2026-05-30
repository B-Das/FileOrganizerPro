; Inno Setup Script for File Organizer Pro
; This script is configured to build a professional Windows Installer 
; that requires ZERO administrator permissions to install.

[Setup]
AppId={{9F7B39E8-6228-4BF2-A9F7-7B12C2360E2A}
AppName=File Organizer Pro
AppVersion=1.0
AppPublisher=Antigravity Tech
DefaultDirName={userappdata}\Programs\FileOrganizerPro
DefaultGroupName=File Organizer Pro
OutputDir=installer_output
OutputBaseFilename=FileOrganizerPro_Setup
Compression=lzma
SolidCompression=yes
; CRITICAL DIRECTIVE: Bypass standard UAC prompts and target current User's AppData profile folders
PrivilegesRequired=lowest
ChangesAssociations=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "dist\FileOrganizerPro.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\File Organizer Pro"; Filename: "{app}\FileOrganizerPro.exe"
Name: "{group}\{cm:UninstallProgram,File Organizer Pro}"; Filename: "{uninstallexe}"
Name: "{userdesktop}\File Organizer Pro"; Filename: "{app}\FileOrganizerPro.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\FileOrganizerPro.exe"; Description: "{cm:LaunchProgram,File Organizer Pro}"; Flags: nowait postinstall skipifsilent

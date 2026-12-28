Unicode true
!include MUI2.nsh
!include x64.nsh
!include WordFunc.nsh
!include WinVer.nsh
!define UNKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\org.byob.digital"
Name "BYOB: Bring Your Own Brain"
OutFile "byob-windows-${VERSION}.exe"
RequestExecutionLevel user
InstallDir "$LOCALAPPDATA\Programs\BYOB"
SetCompressor /SOLID lzma
VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "BYOB Digital"
VIAddVersionKey "CompanyName" "Campbell John Douglas"
VIAddVersionKey "LegalCopyright" "Copyright 2026 Campbell John Douglas"
VIAddVersionKey "FileDescription" "BYOB Digital Setup"
VIAddVersionKey "FileVersion" "${VERSION}"
!define MUI_ICON BYOB.ico
!define MUI_UNICON BYOB.ico
!define MUI_FINISHPAGE_RUN "$INSTDIR\BYOB.exe"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE English
Function .onInit
  ${IfNot} ${AtLeastWin10}
    Abort "BYOB requires Windows 10 or later."
  ${EndIf}
  ${IfNot} ${IsNativeAMD64}
  ${AndIfNot} ${IsNativeARM64}
    Abort "BYOB requires an x64 or ARM64 processor."
  ${EndIf}
  ReadRegStr $0 HKCU "${UNKEY}" "DisplayVersion"
  ${If} $0 != ""
    ${VersionCompare} $0 "${VERSION}" $1
    ${If} $1 == 1
      Abort "A newer version of BYOB is already installed."
    ${EndIf}
  ${EndIf}
FunctionEnd
Section "BYOB Digital" Main
  SectionIn RO
  SetShellVarContext current
  SetOutPath "$INSTDIR"
  ${If} ${IsNativeARM64}
    File /oname=BYOB.exe "BYOB-arm64.exe"
  ${Else}
    File /oname=BYOB.exe "BYOB-x64.exe"
  ${EndIf}
  File "byob-windows.cmd"
  SetOutPath "$INSTDIR\byob-files"
  File "byob-files\*"
  SetOutPath "$INSTDIR"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\BYOB.lnk" "$INSTDIR\BYOB.exe"
  WriteRegStr HKCU "${UNKEY}" "DisplayName" "BYOB: Bring Your Own Brain"
  WriteRegStr HKCU "${UNKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNKEY}" "Publisher" "Campbell John Douglas"
  WriteRegStr HKCU "${UNKEY}" "DisplayIcon" "$INSTDIR\BYOB.exe"
  WriteRegStr HKCU "${UNKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
SectionEnd
Section /o "Desktop shortcut"
  CreateShortcut "$DESKTOP\BYOB.lnk" "$INSTDIR\BYOB.exe"
SectionEnd
Section "Uninstall"
  SetShellVarContext current
  Delete "$SMPROGRAMS\BYOB.lnk"
  Delete "$DESKTOP\BYOB.lnk"
  Delete "$INSTDIR\BYOB.exe"
  Delete "$INSTDIR\byob-windows.cmd"
  Delete "$INSTDIR\byob-files\byob.pyz"
  Delete "$INSTDIR\byob-files\byob-address.txt"
  Delete "$INSTDIR\byob-files\LICENSE.txt"
  Delete "$INSTDIR\byob-files\loader-arm64.dll"
  Delete "$INSTDIR\byob-files\loader-x64.dll"
  Delete "$INSTDIR\byob-files\WebView2-LICENSE.txt"
  Delete "$INSTDIR\byob-files\WebView2-NOTICE.txt"
  RMDir "$INSTDIR\byob-files"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${UNKEY}"
SectionEnd

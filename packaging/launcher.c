#include <windows.h>
#include <wchar.h>
#include <strsafe.h>

// Use the system command processor with a fixed command and a private working directory.
int WINAPI wWinMain(HINSTANCE h,HINSTANCE old,PWSTR args,int show) {
    WCHAR dir[32768],system[MAX_PATH],cmd[]=L"cmd.exe /d /v:off /c .\\byob-windows.cmd";
    STARTUPINFOW si={0};
    PROCESS_INFORMATION pi={0};
    DWORD code=1,n=GetModuleFileNameW(NULL,dir,32768);
    if(!n || n>=32768 || !wcsrchr(dir,L'\\'))goto fail;
    *wcsrchr(dir,L'\\')=0;
    n=GetSystemDirectoryW(system,MAX_PATH);
    if(!n || n>=MAX_PATH || FAILED(StringCchCatW(system,MAX_PATH,L"\\cmd.exe")))goto fail;
    si.cb=sizeof(si);
    if(!CreateProcessW(system,cmd,NULL,NULL,FALSE,CREATE_NO_WINDOW,NULL,dir,&si,&pi))goto fail;
    CloseHandle(pi.hThread);
    WaitForSingleObject(pi.hProcess,INFINITE);
    GetExitCodeProcess(pi.hProcess,&code);
    CloseHandle(pi.hProcess);
    if(!code)return 0;
fail:
    if(GetEnvironmentVariableW(L"BYOB_NO_BROWSER",NULL,0)) return code ? (int)code : 1;
    MessageBoxW(NULL,L"BYOB could not start. Check your connection and free disk space, then reopen BYOB. Your models are saved.",L"BYOB",MB_OK|MB_ICONERROR);
    return 1;
}

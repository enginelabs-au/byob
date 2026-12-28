#include <windows.h>
#include <wchar.h>
#include <strsafe.h>

// The same pinned Python archives selected by src/windows.
static WCHAR partial[32768], estimate[80];
static ULONGLONG total, started, sampled, advanced, baseline, previous;

static void sample(void) {
    ULONGLONG now = GetTickCount64();
    LARGE_INTEGER size = {0};
    HANDLE f = CreateFileW(partial, FILE_READ_ATTRIBUTES, FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,
                           NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (f != INVALID_HANDLE_VALUE) {
        GetFileSizeEx(f, &size);
        CloseHandle(f);
    }
    ULONGLONG bytes = (ULONGLONG)size.QuadPart;
    if (!bytes || !previous || bytes < previous) {
        sampled = now;
        baseline = bytes;
    }
    if (bytes > previous) advanced = now;
    previous = bytes;
    estimate[0] = 0;
    if (bytes <= baseline || bytes >= total || now-sampled < 750 || now-advanced >= 2000) return;
    ULONGLONG left = (total-bytes)*(now-sampled)/(bytes-baseline) + 1000;
    if (now-started+left <= 5000) return;
    DWORD unit = left >= 60000 ? 60000 : 1000;
    StringCchPrintfW(estimate, 80, L"About %llu %ls left", (left+unit-1)/unit, unit==60000?L"min":L"s");
}

static LRESULT CALLBACK spinner(HWND w, UINT msg, WPARAM wp, LPARAM lp) {
    if (msg == WM_TIMER) {
        if (wp == 2) sample();
        InvalidateRect(w, NULL, FALSE);
        return 0;
    }
    if (msg == WM_PAINT) {
        static const int offset[12] = {0,8,14,16,14,8,0,-8,-14,-16,-14,-8};
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(w, &ps);
        RECT r;
        GetClientRect(w, &r);
        HDC frame = CreateCompatibleDC(dc);
        HBITMAP bmp = CreateCompatibleBitmap(dc, r.right, r.bottom);
        HGDIOBJ old = SelectObject(frame, bmp);
        HBRUSH brush = (HBRUSH)GetStockObject(DC_BRUSH);
        SetDCBrushColor(frame, RGB(248,248,240));
        FillRect(frame, &r, brush);
        SelectObject(frame, brush);
        SelectObject(frame, GetStockObject(NULL_PEN));
        int tick = (int)((GetTickCount64()/75)%12);
        for (int i=0; i<12; ++i) {
            int x = r.right/2 + offset[(i+tick)%12];
            int y = r.bottom/2 - offset[(i+tick+3)%12];
            SetDCBrushColor(frame, RGB(205-i*17,225-i*15,207-i*14));
            Ellipse(frame, x-3, y-3, x+3, y+3);
        }
        RECT text = {0,r.bottom/2+32,r.right,r.bottom};
        SetBkMode(frame, TRANSPARENT);
        SetTextColor(frame, RGB(18,60,50));
        SelectObject(frame, GetStockObject(DEFAULT_GUI_FONT));
        DrawTextW(frame, estimate, -1, &text, DT_CENTER|DT_SINGLELINE);
        BitBlt(dc, 0, 0, r.right, r.bottom, frame, 0, 0, SRCCOPY);
        SelectObject(frame, old);
        DeleteObject(bmp);
        DeleteDC(frame);
        EndPaint(w, &ps);
        return 0;
    }
    return DefWindowProcW(w,msg,wp,lp);
}

static HWND loading(HINSTANCE instance) {
    SYSTEM_INFO system;
    WCHAR data[32768];
    GetNativeSystemInfo(&system);
    BOOL arm = system.wProcessorArchitecture == PROCESSOR_ARCHITECTURE_ARM64;
    total = arm ? 47085118 : 50270697;
    DWORD len = GetEnvironmentVariableW(L"LOCALAPPDATA",data,32768);
    if (len && len < 32768)
        StringCchPrintfW(partial,32768,L"%ls\\byob-digital\\%ls.partial",data,arm ?
            L"b7af5a4655fcf919f00ef9426f9737637de73062bf9953cc0c13e50e516f282a" :
            L"60739023ce2d9dee1dfde665c73bc61735cd8ecc5e0277345f1dc0ba6c0fc9ba");
    WNDCLASSW wc = {0};
    wc.lpfnWndProc=spinner;
    wc.hInstance=instance;
    wc.hIcon=LoadIconW(instance,MAKEINTRESOURCEW(1));
    wc.hCursor=LoadCursorW(NULL,IDC_ARROW);
    wc.lpszClassName=L"BYOBStartup";
    if (!RegisterClassW(&wc)) return NULL;
    RECT work;
    SystemParametersInfoW(SPI_GETWORKAREA,0,&work,0);
    HWND w=CreateWindowW(wc.lpszClassName,L"BYOB",WS_CAPTION|WS_VISIBLE|WS_SYSMENU,
                         (work.right+work.left-360)/2,(work.top+work.bottom-220)/2,360,220,
                         NULL,NULL,instance,NULL);
    if (w) {
        started=GetTickCount64();
        sample();
        SetTimer(w,1,75,NULL);
        SetTimer(w,2,250,NULL);
    }
    return w;
}

int WINAPI wWinMain(HINSTANCE h,HINSTANCE old,PWSTR args,int show) {
    WCHAR dir[32768],system[MAX_PATH],cmd[]=L"cmd.exe /d /v:off /c .\\byob-windows.cmd";
    STARTUPINFOW si={0};
    PROCESS_INFORMATION pi={0};
    HANDLE ready=NULL, job=NULL;
    HWND w=NULL;
    DWORD code=1,n=GetModuleFileNameW(NULL,dir,32768);
    if(!n || n>=32768 || !wcsrchr(dir,L'\\'))goto fail;
    *wcsrchr(dir,L'\\')=0;
    n=GetSystemDirectoryW(system,MAX_PATH);
    if(!n || n>=MAX_PATH || FAILED(StringCchCatW(system,MAX_PATH,L"\\cmd.exe")))goto fail;
    if(!GetEnvironmentVariableW(L"BYOB_NO_BROWSER",NULL,0)){
        WCHAR name[80];
        StringCchPrintfW(name,80,L"Local\\BYOBReady%lu",GetCurrentProcessId());
        ready=CreateEventW(NULL,TRUE,FALSE,name);
        job=CreateJobObjectW(NULL,NULL);
        if(!ready || !job || !SetEnvironmentVariableW(L"BYOB_READY_EVENT",name))goto fail;
        w=loading(h);
        if(!w)goto fail;
    }
    si.cb=sizeof(si);
    if(!CreateProcessW(system,cmd,NULL,NULL,FALSE,CREATE_NO_WINDOW|CREATE_SUSPENDED,NULL,dir,&si,&pi))goto fail;
    if(job && !AssignProcessToJobObject(job,pi.hProcess)){
        TerminateProcess(pi.hProcess,1);
        goto fail;
    }
    ResumeThread(pi.hThread);
    CloseHandle(pi.hThread);
    if(w){
        HANDLE handles[]={pi.hProcess,ready};
        MSG msg;
        while(MsgWaitForMultipleObjects(2,handles,FALSE,INFINITE,QS_ALLINPUT)==WAIT_OBJECT_0+2){
            while(PeekMessageW(&msg,NULL,0,0,PM_REMOVE)){
                TranslateMessage(&msg);
                DispatchMessageW(&msg);
                if(!IsWindow(w)){
                    TerminateJobObject(job,0);
                    return 0;
                }
            }
        }
        DestroyWindow(w);
        w=NULL;
        CloseHandle(ready);
        CloseHandle(job);
    }
    WaitForSingleObject(pi.hProcess,INFINITE);
    GetExitCodeProcess(pi.hProcess,&code);
    CloseHandle(pi.hProcess);
    if(!code)return 0;
fail:
    if(w)DestroyWindow(w);
    if(GetEnvironmentVariableW(L"BYOB_NO_BROWSER",NULL,0)) return code ? (int)code : 1;
    MessageBoxW(NULL,L"BYOB could not start. Check your connection and free disk space, then reopen BYOB. Your models are saved.",L"BYOB",MB_OK|MB_ICONERROR);
    return 1;
}

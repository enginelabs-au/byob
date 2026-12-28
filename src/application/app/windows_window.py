"""Native WebView2 host. ABI offsets are from Microsoft.Web.WebView2 1.0.4443.33 WebView2.h."""
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
import os,uuid
from core import ARCH,ROOT,filehash,require

P,I,U,S=c.c_void_p,c.c_long,c.c_uint,c.c_wchar_p
F=c.WINFUNCTYPE
HASH={'arm64':'15afef357461db3a8e775c924f709b6d57c721227b9ae01ac9dc87ea4d02f0f3',
      'x64':'dd047a017443d2464760e48a135908e95a87d4b2a08e12e2b60ce54d94596044'}
user=c.windll.user32
ole=c.windll.ole32
def bind(lib,name,result,*types):
    fn=getattr(lib,name);fn.restype=result;fn.argtypes=types;return fn
def method(ptr,idx,result,*types):
    address=c.cast(ptr,c.POINTER(c.POINTER(P)))[0][idx]
    return F(result,P,*types)(address)
def invoke(ptr,idx,types,*args):
    result=method(ptr,idx,I,*types)(ptr,*args)
    if result<0:raise OSError('WebView2 operation failed: %08X'%(result&0xffffffff))
def out(ptr,idx):
    result=P();invoke(ptr,idx,[c.POINTER(P)],c.byref(result));return result
def uri(args):
    address=out(args,3)
    try:return c.wstring_at(address)
    finally:ole.CoTaskMemFree(address)
def run(url,stopping):
    dll=Path(os.environ['BYOB_WINDOW_DIR'])/('loader-'+ARCH+'.dll')
    require(dll.is_absolute() and filehash(dll)==HASH[ARCH],'Repair the BYOB installation.')
    loader=c.WinDLL(str(dll))
    if ole.CoInitializeEx(None,2)<0:raise OSError('COM initialization failed')
    keep=[];controllers=[];errors=[]
    create=bind(user,'CreateWindowExW',P,U,S,S,U,I,I,I,I,P,P,P,P)
    hwnd=create(0,'STATIC','BYOB · Bring Your Own Brain',0x00cf0000|0x02000000,-2147483648,0,1040,760,None,None,None,None)
    if not hwnd:raise c.WinError()
    hwnd=P(hwnd)
    bind(user,'GetForegroundWindow',P)
    post=bind(user,'PostMessageW',I,P,U,w.WPARAM,w.LPARAM)
    def stop():post(hwnd,0x10,0,0)
    def callback(fn,completion=False):
        # Each handler is pinned until the controller has closed.
        guid = {'environment':'4e8a3389-c9d8-4bd2-b6b5-124fee6cc14d',
                'created':'6c4819f3-c9b7-4260-8127-c9f5bde7f68c',
                'navigation':'9adbe429-f36d-432b-9ddc-f8881fbd76e3',
                'popup':'d4c185fe-c81c-4989-97af-2d3fa7ab5651'}[fn.__name__]
        interfaces={uuid.UUID(guid).bytes_le,uuid.UUID('00000000-0000-0000-c000-000000000046').bytes_le}
        def query(this,iid,result):
            if c.string_at(iid,16) not in interfaces:
                result[0]=None
                return -2147467262
            result[0]=this
            return 0
        def call(this,first,second):
            try:
                if completion and (first<0 or not second):raise OSError('WebView2 is unavailable')
                fn(first,second)
                return 0
            except Exception as exc:
                errors.append(exc);stop();return -2147467259
        funcs=(F(I,P,P,c.POINTER(P))(query),F(U,P)(lambda x:2),F(U,P)(lambda x:1),F(I,P,I if completion else P,P)(call))
        table=(P*4)(*[c.cast(f,P) for f in funcs])
        obj=P(c.addressof(table));keep.append((funcs,table,obj))
        return c.byref(obj)
    def navigation(sender,args):
        if uri(args).split('#')[0]!=url.split('#')[0]:invoke(args,8,[I],1)
    def popup(sender,args):
        invoke(args,6,[I],1)
        clicked=I();invoke(args,8,[c.POINTER(I)],c.byref(clicked))
        link=uri(args)
        if clicked.value and link.startswith('https://'):os.startfile(link)
    def resize():
        if controllers:
            rect=w.RECT()
            user.GetClientRect(hwnd,c.byref(rect))
            if rect.right and rect.bottom:invoke(controllers[0],6,[w.RECT],rect)
    def created(hr,control):
        method(control,1,U)(control)
        controllers.append(control)
        web=out(control,25);settings=out(web,3)
        for idx in (10,12):invoke(settings,idx,[I],0)
        for idx,fn in [(7,navigation),(44,popup)]:
            token=c.c_longlong()
            invoke(web,idx,[P,P],callback(fn),c.byref(token))
        resize();invoke(control,4,[I],1)
        invoke(web,5,[S],url)
        user.ShowWindow(hwnd,5)
        event=os.environ.pop('BYOB_READY_EVENT','')
        if event.startswith('Local\\BYOBReady'):
            kernel=c.windll.kernel32
            handle=bind(kernel,'OpenEventW',P,U,I,S)(2,False,event)
            if handle:
                bind(kernel,'SetEvent',I,P)(handle)
                bind(kernel,'CloseHandle',I,P)(handle)
        if user.GetForegroundWindow()==hwnd.value:invoke(control,12,[I],0)
    def environment(hr,env):
        invoke(env,3,[P,P],hwnd,callback(created,True))
    old=P()
    callold=bind(user,'CallWindowProcW',c.c_ssize_t,P,P,U,w.WPARAM,w.LPARAM)
    @F(c.c_ssize_t,P,U,w.WPARAM,w.LPARAM)
    def window(h,msg,a,b):
        if msg==2:user.PostQuitMessage(0)
        if msg==5:
            try:resize()
            except Exception as exc:errors.append(exc);stop()
        if msg==0x113 and stopping.is_set():stop()
        return callold(old,h,msg,a,b)
    old.value=bind(user,'SetWindowLongPtrW',P,P,I,P)(hwnd,-4,window)
    if not old.value:raise c.WinError()
    user.SetTimer(hwnd,1,250,None)
    init=bind(loader,'CreateCoreWebView2EnvironmentWithOptions',I,S,S,P,P)
    try:
        if init(None,str(ROOT/'window'),None,callback(environment,True))<0:
            user.MessageBoxW(hwnd,'BYOB requires Microsoft Edge WebView2 Runtime. Install it from Microsoft and reopen BYOB.','BYOB',16)
            raise OSError('Missing WebView2 runtime')
        msg=w.MSG()
        while user.GetMessageW(c.byref(msg),None,0,0)>0:
            user.TranslateMessage(c.byref(msg));user.DispatchMessageW(c.byref(msg))
        if errors:raise errors[0]
    finally:
        if controllers:invoke(controllers[0],24,[])
        ole.CoUninitialize()

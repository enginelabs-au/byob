"""Per-user integration. The daily one-shot task is explicitly opt-in."""
from core import *
import shlex,plistlib
PYREL='python/python.exe' if WIN else 'python/bin/python3'
LABEL='org.byob.digital.daily'
def launch_path():
    if MAC:return Path('/Applications/BYOB.app')
    if WIN:return Path(os.environ['LOCALAPPDATA'])/'Programs/BYOB/BYOB.exe'
    return Path('/usr/lib/byob-digital/byob-linux.sh')
def current_py():
    conf=ROOT/'runtime.json'
    if conf.exists():
        p=Path(json.loads(conf.read_text('utf-8'))['exe'])
        if p.resolve().is_relative_to(ROOT.resolve()) and p.exists():return p
    return ROOT/PYREL
def shortcut():
    path=launch_path()
    require(path.exists(),'Install BYOB before adding a shortcut.')
    if WIN:
        env=cleanenv()|{'BYOB_DIR':str(path.parent),'BYOB_LAUNCH':str(path)}
        c="""$ErrorActionPreference='Stop';$file=Join-Path ([Environment]::GetFolderPath('Desktop')) 'BYOB Digital.lnk'; $s=(New-Object -ComObject WScript.Shell).CreateShortcut($file);if((Test-Path -LiteralPath $file) -and ($s.TargetPath -ne $env:BYOB_LAUNCH) -and ($s.TargetPath -ne (Join-Path $env:LOCALAPPDATA "byob-digital\\byob.cmd"))){exit 1};$s.TargetPath=$env:BYOB_LAUNCH;$s.WorkingDirectory=$env:BYOB_DIR;$s.Save()"""
        command(['powershell.exe','-NoProfile','-NonInteractive','-Command',c],env=env)
    else:
        desk=Path.home()/'Desktop'
        require(desk.is_dir(),'Your desktop folder is unavailable.')
        if MAC:
            dest=desk/'BYOB.app'
            if dest.is_symlink() and dest.resolve()==path:return
            dest.symlink_to(path,target_is_directory=True)
        else:
            dest=desk/'BYOB Digital.desktop'
            entry=Path('/usr/share/applications/org.byob.digital.desktop').read_bytes()
            if dest.is_file() and dest.read_bytes()==entry:return
            with dest.open('xb') as f:f.write(entry)
            dest.chmod(0o700)
def schedule(on):
    program=[str(ROOT/PYREL),str('-I'),str('-B'),str(ROOT/'start.py'),'--daily']
    if MAC:
        p=Path.home()/'Library/LaunchAgents'/(LABEL+'.plist')
        domain='gui/'+str(os.getuid())
        if p.exists():
            with contextlib.suppress(subprocess.CalledProcessError):command(['/bin/launchctl','bootout',domain+'/'+LABEL])
            p.unlink()
        if on:
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(plistlib.dumps(dict(Label=LABEL,ProgramArguments=program,StartCalendarInterval={'Hour':12,'Minute':15},ProcessType='Background')))
            try:command(['/bin/launchctl','bootstrap',domain,str(p)])
            except Exception:p.unlink(missing_ok=True);raise
    elif WIN:
        p=Path(os.environ['SystemRoot'])/'System32/schtasks.exe'
        task='BYOB Digital Daily '+hashlib.sha256(str(ROOT).encode()).hexdigest()[:8]
        if on:
            program[0]=str((ROOT/'python/pythonw.exe') if (ROOT/'python/pythonw.exe').exists() else ROOT/PYREL)
            command([p,'/Create','/SC','DAILY','/ST','12:15','/TN',task,'/TR',subprocess.list2cmdline(program),'/RL','LIMITED','/IT','/F'])
        else:command([p,'/Delete','/TN',task,'/F'])
    else:
        svc=Path.home()/'.config/systemd/user';p=svc/(LABEL+'.service');q=svc/(LABEL+'.timer')
        ctl=['/usr/bin/systemctl','--user']
        if on:
            svc.mkdir(parents=True,exist_ok=True)
            invocation=' '.join(json.dumps(a,ensure_ascii=False).replace('%','%%').replace('$','$$') for a in program)
            p.write_text('[Unit]\nDescription=BYOB update check\n[Service]\nType=oneshot\nExecStart='+invocation+'\n')
            q.write_text('[Unit]\nDescription=BYOB daily update check\n[Timer]\nOnCalendar=*-*-* 12:15:00\nPersistent=true\n[Install]\nWantedBy=timers.target\n')
            command(ctl+['daemon-reload']);command(ctl+['enable','--now',q.name])
        else:
            command(ctl+['disable','--now',q.name]);p.unlink(missing_ok=True);q.unlink(missing_ok=True);command(ctl+['daemon-reload'])
def lockfile(filename):
    f=filename.open('ab+')
    try:
        if WIN:
            import msvcrt
            if not f.tell():f.write(b'1');f.flush()
            f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        return f
    except OSError:f.close();return None
def load_json(path,default):
    return json.loads(path.read_text(encoding='utf8')) if path.is_file() else default
def audit():
    if OS=='linux':
        libc,ver=platform.libc_ver()
        if libc!='glibc':return 'This Linux build needs glibc.'
        if ARCH=='arm64' and tuple(map(int,ver.split('.')[:2]))<(2,38):
            return 'This ARM64 engine needs newer system libraries. Use Debian 13, Ubuntu 24.04 or a compatible release.'
    if platform.machine().lower() not in ('arm64','aarch64','x86_64','amd64'):return 'A 64-bit Intel, AMD or ARM computer is needed.'
    if sys.maxsize<2**32:return 'A 64-bit operating system is needed.'
    return ''
def share_url():
    url=(ROOT/'address').read_text(encoding='utf8').strip() if (ROOT/'address').exists() else ''
    return url if url.startswith(('https://','http://')) and not urlsplit(url).username else ''


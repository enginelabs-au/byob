"""Install one checked release while leaving the model library and settings in place."""
import os,sys,hashlib,zipfile,tempfile,shutil,subprocess,json,re,time
from urllib.parse import urlsplit,urlunsplit
from pathlib import Path
os.umask(0o077)
archive=Path(sys.argv[0]).resolve()
root=Path(sys.argv[1]).resolve()
origin=(archive.parent/'byob-address.txt').read_text(encoding='utf-8').strip()
u=urlsplit(origin)
if u.scheme not in ('http','https') or not u.hostname or u.username or u.password or len(origin)>1800:
    origin=''
else:origin=urlunsplit((u.scheme,u.netloc,u.path,'',''))
fingerprint=hashlib.sha256(archive.read_bytes()).hexdigest()
releases=root/'releases'
if releases.is_symlink():raise ValueError('Unexpected application folder link.')
releases.mkdir(exist_ok=True)
dest=releases/fingerprint[:16]
def write(name,data):
    with tempfile.NamedTemporaryFile(mode='w',dir=root,encoding='utf8',delete=False) as f:
        tmp=Path(f.name);f.write(data);f.flush();os.fsync(f.fileno())
    if os.name!='nt':tmp.chmod(0o700)
    tmp.replace(root/name)
def launch():
    args=[sys.executable,'-I','-B',str(root/'start.py')]
    if os.name!='nt':
        os.chdir(root)
        os.execv(sys.executable,args)
    sys.exit(subprocess.call(args,cwd=root))
def lock():
    path=root/'session.lock'
    if path.is_symlink():raise ValueError('Unexpected session link.')
    f=path.open('ab+')
    try:
        if os.name=='nt':
            import msvcrt
            if not f.tell():f.write(b'1');f.flush()
            f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        return f
    except OSError:f.close()
def version(raw):
    match=re.search(rb'(?m)^VERSION=["\'](\d+\.\d+\.\d+)["\']',raw)
    if not match:raise ValueError('Unrecognised BYOB release. Keep this folder and download a current installer.')
    return tuple(map(int,match[1].split(b'.')))
def matches(path,files):
    if not path.is_dir() or path.is_symlink():return False
    found=set()
    for p in path.rglob('*'):
        if p.is_symlink():return False
        if p.is_dir():continue
        name=p.relative_to(path).as_posix()
        if name not in files or not p.is_file() or p.stat().st_size!=len(files[name]) or p.read_bytes()!=files[name]:return False
        found.add(name)
    return found==set(files)
def stage():
    global dest
    with zipfile.ZipFile(archive) as z:
        if z.testzip():raise ValueError('The installer is damaged. Download another copy.')
        files={i.filename:z.read(i) for i in z.infolist() if i.filename.startswith('app/') and not i.is_dir()}
    for name in ('core.py','main.py','service.py','catalogue.py','byob.html','byob.js','byob.css','models.json','bootstrap.json'):
        if 'app/'+name not in files:raise ValueError('The installer is incomplete. Download another copy.')
    release=version(files['app/core.py'])
    current=(root/'current').read_text().strip() if (root/'current').is_file() else ''
    if re.fullmatch('[0-9a-f]{16}',current):
        old=releases/current
        if matches(old,files):return old
        if old!=dest and (old/'app/core.py').is_file() and version((old/'app/core.py').read_bytes())>release:
            raise SystemExit('A newer version of BYOB is already installed. Open your existing BYOB shortcut.')
    if matches(dest,files):return dest
    if dest.is_symlink() or dest.exists():
        # Leave the original directory intact even during a repair.
        dest=releases/os.urandom(8).hex()
    d=Path(tempfile.mkdtemp(dir=releases))
    try:
        for name,raw in files.items():
            p=d/name
            if not p.resolve().is_relative_to(d):raise ValueError('Unexpected file in the installer.')
            p.parent.mkdir(parents=True,exist_ok=True)
            with p.open('xb') as f:f.write(raw)
        if not matches(d,files):raise ValueError('Could not verify the new installation.')
        probe="import sys;sys.path.insert(0,sys.argv[1]);import main;assert callable(main.serve)"
        subprocess.run([sys.executable,'-I','-B','-c',probe,str(d/'app')],cwd=d,check=True,timeout=45)
        d.rename(dest)
    finally:
        if d.exists():shutil.rmtree(d)
    return dest
def publish(dest):
    # Keep the selected software version separate from the user's model files.
    write('start.py',"""import sys,os,runpy,json,subprocess
from pathlib import Path
d=Path(__file__).resolve().parent
if (d/'runtime.json').is_file() and '--inside' not in sys.argv:
    exe=Path(json.loads((d/'runtime.json').read_text(encoding='utf8'))['exe'])
    if exe.is_file() and exe.resolve().is_relative_to(d) and exe.resolve()!=Path(sys.executable).resolve():
        args=[str(exe),'-I','-B',__file__,'--inside',*sys.argv[1:]]
        if os.name!='nt':os.execv(str(exe),args)
        sys.exit(subprocess.call(args))
build=(d/'current').read_text().strip()
if len(build)!=16 or any(c not in 'abcdef0123456789' for c in build):raise ValueError('Invalid release')
p=d/'releases'/build/'app'
sys.path.insert(0,str(p))
os.chdir(d)
runpy.run_path(str(p/'main.py'),run_name='__main__')
""")
    if origin:write('address',origin)
    if os.name=='nt':
        write('byob.cmd','@echo off\nstart "" "%LOCALAPPDATA%\\Programs\\BYOB\\BYOB.exe"\n')
    elif sys.platform=='darwin':
        write('byob.command','#!/bin/sh\nexec /usr/bin/open /Applications/BYOB.app\n')
    else:
        write('byob.sh','#!/bin/sh\nexec /usr/lib/byob-digital/byob-linux.sh\n')
    write('current',dest.name)

handle=lock()
if not handle:
    if (root/'start.py').is_file() and (root/'running.json').is_file():
        print('BYOB is already open. Quit it before installing an update.',flush=True)
        launch()
    raise SystemExit('BYOB is starting. Wait for its window to open, then try again.')
with handle:
    dest=stage()
    publish(dest)
launch()

"""Small installers for optional local engines. Do not run package install scripts."""
import tomllib,shlex,ctypes.util
from catalogue import *
from network import Transfer,Paused,tag,allowed
from resolution import failure,lock_folder,python_stage,npm_stage
import signal
def external(t,args,cwd,env,kind):
    t.check()
    logs=ROOT/'logs';logs.mkdir(exist_ok=True)
    log=logs/(t.job['id']+'-'+kind+'-'+secrets.token_hex(5)+'.log')
    t.status(log=str(log))
    with log.open('wb') as stream:
        p=subprocess.Popen(list(map(str,args)),env=env,cwd=cwd,stdin=subprocess.DEVNULL,stdout=stream,stderr=stream,
                start_new_session=not WIN,creationflags=subprocess.CREATE_NO_WINDOW if WIN else 0)
        start=time.monotonic()
        try:
            while p.poll() is None:
                t.check();time.sleep(.33)
                require(time.monotonic()-start<1800,'The package installer timed out. Retry when the connection improves.')
        except Exception:
            if WIN:stopproc(p)
            else:
                with contextlib.suppress(ProcessLookupError):os.killpg(p.pid,signal.SIGTERM)
                stopproc(p)
            raise
        if p.returncode:failure(log,t,kind)
def validate_engine(exe):
    command([exe,'--version'],env=binenv(exe),cwd=exe.parent,timeout=45)
def support(src,dest):
    for f in src.rglob('*'):
        if f.is_file() and (f.name=='libgomp.so.1' or (WIN and f.name.lower().endswith('.dll') and f.name.lower().startswith(('msvcp','vcruntime','concrt','vcomp')))):
            if not (dest/f.name).exists():shutil.copy2(f,dest/f.name)
def copy_gpu(src,dest):
    for f in src.rglob('*'):
        if f.is_file() and ('.so' in f.name or f.name.lower().endswith('.dll')):
            if not (dest/f.name).exists():shutil.copy2(f,dest/f.name)
def locked_env():
    env=cleanenv()
    env.update(UV_CACHE_DIR=str(ROOT/'cache/uv'),UV_NO_CONFIG='1',UV_PYTHON_DOWNLOADS='never',UV_INDEX_URL='https://pypi.org/simple',
        PIP_CONFIG_FILE=os.devnull, npm_config_cache=str(ROOT/'cache/npm'),npm_config_registry='https://registry.npmjs.org/',
        npm_config_userconfig=str(ROOT/'empty.npmrc'),npm_config_globalconfig=str(ROOT/'empty-global.npmrc'),CI='true')
    if 'SSL_CERT_FILE' in os.environ:env['SSL_CERT_FILE']=os.environ['SSL_CERT_FILE']
    return env
def build(t,k,s,installed):
    t.check();o=t.o
    if s['kind']=='model':
        paths=[]
        for idx,f in enumerate(s['files']):
            t.status(position=idx+1,count=len(s['files']))
            local=o.locate_file(k,f)
            try:path=t.file(f,o.library/f['sha'],local)
            except ValueError as e:
                if not str(e).startswith(('The publisher changed','The publisher could not','Checksum mismatch')):raise
                t.check();t.status(detail='Looking for the verified publisher revision')
                from updates import original_file
                match=original_file(s,f)
                if not match:raise
                f.update(match);path=t.file(f,o.library/f['sha'])
            paths.append(str(path))
        return dict(spec=s,paths=paths)
    sources=[]
    for i,f in enumerate(s['files']):
        t.status(position=i+1,count=len(s['files']))
        if OS=='linux' and f['file'].endswith('.deb') and ctypes.util.find_library('gomp'):continue
        sources.append(t.archive(f))
        if hasattr(o,'persist'):o.persist()
    t.check();t.status(detail='Installing and checking',rate=0,file=s['name'],position=0,total=0,received=0)
    d=ROOT/'bin'/k/(key(s)[:10]+'-'+secrets.token_hex(3))
    d.mkdir(parents=True)
    try:
        result=stage(k,s,t,d,sources,installed)
        return dict(spec=s,directory=str(d),**result)
    except Exception:
        # Only discard incomplete, reproducible scratch. Locks, logs and verified source objects remain.
        shutil.rmtree(d,ignore_errors=True)
        raise
def stage(k,s,t,d,src,installed):
    if k in ('engine','voice') and s.get('variant')!='py':
        extract(src[0],d)
        exe=executable(d,'llama-server' if k=='engine' else 'whisper-cli')
        if len(src)>1:
            extract(src[1],d/'libs');support(d/'libs',exe.parent)
        if k=='engine':validate_engine(exe)
        else:command([exe,'--help'],cwd=exe.parent,env=binenv(exe))
        return dict(exe=str(exe))
    if k=='cuda':
        engine=installed['engine']
        require(s['version']==engine['spec']['version'],'This NVIDIA build is for a different engine.')
        exe=Path(engine['exe']);target=d/'gpu'
        shutil.copytree(exe.parent,target,symlinks=False)
        for i,p in enumerate(src):
            part=d/str(i);extract(p,part);copy_gpu(part,target);shutil.rmtree(part)
        ex=target/exe.name
        validate_engine(ex)
        devices=command([ex,'--list-devices'],cwd=target,env=binenv(ex))
        require(re.search('CUDA[0-9]+:',devices,re.I),'NVIDIA libraries could not find a compatible driver. CPU mode is still available.')
        return dict(exe=str(ex))
    if k=='python':
        extract(src[0],d)
        exe=d/('python/python.exe' if WIN else 'python/bin/python3')
        require(command([exe,'-I','-c','import sys,ssl,tarfile,tomllib; print(sys.version_info.minor)']).strip()=='14','Unsupported Python version.')
        return dict(exe=str(exe))
    if k in ('voice','hermes'):
        extract(src[1],d/'builder')
        uv=executable(d/'builder','uv')
        env=locked_env()
        plan=lock_folder(k,s)
        desc=python_stage(t,k,s,d,src,env,external,uv,plan)
        shutil.rmtree(d/'builder',ignore_errors=True)
        return desc
    if k=='qmd':
        extract(src[1],d/'runtime')
        node_bin=executable(d/'runtime','node')
        cli=next(a for a in (d/'runtime').rglob('npm-cli.js') if a.parent.name=='bin' and a.parent.parent.name=='npm')
        env=locked_env();env['PATH']=str(node_bin.parent)+os.pathsep+env.get('PATH','')
        return npm_stage(t,s,d,src,env,external,node_bin,cli,lock_folder(k,s))
    raise ValueError('No installer for this component.')

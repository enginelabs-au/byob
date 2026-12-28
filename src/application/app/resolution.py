"""Lock dependency graphs for this target before installing native extensions."""
from core import *
from catalogue import Unsupported,permits,here,semver,numbers
import tomllib
from network import SpaceError
from email.parser import BytesParser

def lock_folder(k,s,base=None):
    target=dict(component=k,platform=PLAT,python=platform.python_version(),version=s['version'],
                sources=[(x['url'],x['sha'],x.get('integrity','')) for x in s['files']],
                node=s.get('node',''),sqlite=s.get('sqlite',''),revision=1)
    digest=hashlib.sha256(json.dumps(target,sort_keys=True).encode()).hexdigest()
    p=(base or ROOT/'plans')/k/digest
    p.mkdir(exist_ok=True,parents=True)
    if not (p/'plan.json').exists():save(p/'plan.json',target)
    return p

def copy_lock(src,dst,pinned=''):
    require(src.is_file() and not src.is_symlink(),'The saved dependency plan is unavailable.')
    h=filehash(src)
    if pinned:require(h==pinned,'The saved dependency plan changed. Use a fresh compatibility check.')
    t=dst.with_suffix('.tmp-'+secrets.token_hex(5))
    shutil.copyfile(src,t);t.replace(dst)
    return h

def failure(log,t,kind):
    # Only show safe categories and package names. Keep the exact solver report locally.
    with log.open('rb') as f:
        f.seek(max(0,log.stat().st_size-45000));body=f.read().decode('utf-8','replace').lower()
    if re.search(r'enospc|no space left|disk quota|not enough space on the disk',body):raise SpaceError('The package installer ran out of space. Free some disk space and retry.')
    if re.search(r'failed to fetch|connection refused|timed out|temporary failure|dns error|econnreset|eai_again|certificate verify|network is unreachable|econnrefused',body):
        raise ValueError('The package registry could not be reached. Check your connection and retry the saved plan.')
    if 'hash mismatch' in body or 'eintegrity' in body or 'does not match the hash' in body:
        raise ValueError('A dependency failed verification. The saved versions are unchanged. Check the release before retrying.')
    if 'resolve' in kind:
        if re.search(r'\bpillow\b',body) and 'browser-harness' in body and ('incompatible' in body or 'unsatisfiable' in body or 'conflict' in body):
            raise Unsupported('Hermes and browser-harness need incompatible Pillow versions. Try a different Hermes release.')
        packages=[k for k in ('cryptography','pywhispercpp','firecrawl-anydoc','pillow','numpy','psutil','browser-harness') if re.search(r'(?<![\w-])'+re.escape(k)+r'\b',body)]
        if any(x in body for x in ('no wheels','no usable wheels','no compatible wheels','no matching distribution','no distributions','no usable distribution','no matching wheel','without a source distribution','no binary','no solution found','unsatisfiable','incompatible requirements','eresolve','ebadplatform','etarget','e404','not compatible with')):
            if 'npm' in kind:raise Unsupported('No compatible QMD dependency set for '+PLAT+'. Try an earlier release or use chat without notes.')
            detail=' for '+', '.join(packages[:3]) if packages else ''
            raise Unsupported('No compatible set of prebuilt Python packages'+detail+' on '+here()+'. Try another release or leave this tool out.')
    raise ValueError('A dependency check failed on '+PLAT+'. See the saved log for this step and retry.')

def requirements(archive,code):
    project=tomllib.loads((code/'pyproject.toml').read_text(encoding='utf8'))['project']
    require(project['name']=='hermes-agent','Unexpected Hermes project.')
    req=[]
    for dep in project['dependencies']+project.get('optional-dependencies',{}).get('mcp',[]):
        if re.search(r"""sys_platform\s*==\s*['"]android['"]""",dep) and 'git+' in dep and ' or ' not in dep:continue
        require(re.match('^[a-zA-Z0-9]',dep) and not any(t in dep for t in ('@','://','\r','\n','\\','#')),'This release references an external package that requires review.')
        if not re.match(r'^hermes-agent(?:\[|[<>= ;]|$)',dep,re.I):req.append(dep)
    require(req,'This release has no dependency manifest.')
    return req

def verify_py_lock(path,local=None):
    spec=path.read_text('utf8').replace('\\\n',' ')
    entries=[l.strip() for l in spec.splitlines() if l.strip() and not l.lstrip().startswith('#')]
    require(entries,'Python returned an empty dependency plan.')
    for entry in entries:
        first=entry.split('--hash=',1)[0].strip()
        if local and first.startswith('pywhispercpp @ '):
            require(first.split(' @ ',1)[1].split('#')[0]==local.as_uri(),'Unexpected local voice source.')
        else:
            require(re.fullmatch(r'[A-Za-z0-9._-]+(?:\[[\w,.-]+\])?==[a-zA-Z0-9_.+!-]+(?:\s*;[^@\r\n]*)?',first) and ' --' not in first,'A Python dependency is not pinned to a registry release.')
        hashes=entry.split('--hash=')[1:]
        require(hashes and all(re.fullmatch('sha256:[0-9a-f]{64}',h.strip()) for h in hashes),'Python package checksums are missing.')
    return len(entries)

def python_stage(t,k,s,d,src,env,external,uv,plan):
    desc={};local=None
    if k=='hermes':
        extract(src[0],d/'source')
        code=next((p for p in (d/'source').iterdir() if (p/'hermes_cli/main.py').is_file()),None)
        require(code,'Hermes is missing its command entry point.')
        commit=s['files'][0]['url'].split('/')[-1]
        if re.fullmatch('[a-f0-9]{40}',commit):require(code.name.endswith(commit),'Hermes returned a different source revision.')
        req=requirements(src[0],code);desc['code']=str(code)
    else:
        local=src[0].resolve()
        require(filehash(local)==s['files'][0]['sha'],'Voice package changed during preparation.')
        req=['pywhispercpp @ '+local.as_uri()+'#sha256='+s['files'][0]['sha']]
    fp=d/'requirements.in';fp.write_text('\n'.join(req)+'\n',encoding='utf8')
    lock=d/'requirements.lock';cache=plan/lock.name
    args=['--python',sys.executable,'--no-build','--no-progress','--index-url','https://pypi.org/simple']
    t.status(detail='Checking prebuilt packages on '+here(),url='https://pypi.org/simple/')
    if cache.is_file():digest=copy_lock(cache,lock,s.get('depHash'))
    else:
        require(not s.get('depHash'),'The original Python dependency lock is missing. Check the release again.')
        external(t,[uv,'pip','compile',fp,*args,'--generate-hashes','--no-header','--no-annotate','--output-file',lock],d,env,'python-resolve')
        verify_py_lock(lock,local);digest=copy_lock(lock,cache)
    desc['packages']=verify_py_lock(lock,local);desc['lock']=str(lock)
    s['depHash']=digest
    t.status(detail='Installing verified Python packages')
    external(t,[uv,'pip','install','--target',d/'site',*args,'--no-deps','--require-hashes','--link-mode','copy','-r',lock],d,env,'python-install')
    desc['site']=str(d/'site')
    if k=='voice':
        command([sys.executable,'-I','-B','-c','import sys,site;sys.path.append(sys.argv[1]);import numpy;from pywhispercpp.model import Model',d/'site'],cwd=d,env=env,timeout=90)
    return desc

def native_names():
    plat='win-'+ARCH if WIN else ('mac-'+ARCH+('-metal' if ARCH=='arm64' else '') if MAC else PLAT)
    return '@node-llama-cpp/'+plat,'sqlite-vec-'+('windows-'+ARCH if WIN else PLAT)
def qmd_manifest(s):
    backend,vec=native_names()
    deps=s['deps']
    sq=s['sqlite']
    require(permits(deps['better-sqlite3'],sq),'The SQLite version is outside the published QMD requirements.')
    driver=deps['node-llama-cpp'].lstrip('^~');vector=deps['sqlite-vec'].lstrip('^~')
    require(permits(deps['node-llama-cpp'],driver) and permits(deps['sqlite-vec'],vector),'QMD uses an unsupported native dependency range.')
    dependencies={'@tobilu/qmd':s['version'],'better-sqlite3':sq,'node-llama-cpp':driver,'sqlite-vec':vector,backend:driver,vec:vector}
    return {'name':'byob-search','version':'1.0.0','private':True,'dependencies':dependencies,
            'overrides':{'better-sqlite3':'$better-sqlite3','node-llama-cpp':'$node-llama-cpp','sqlite-vec':'$sqlite-vec'}}

def verify_npm_lock(data,s,manifest):
    pkgs=data['packages']
    require(data.get('lockfileVersion',0)>=2 and pkgs['']['dependencies']==manifest['dependencies'],'The QMD dependency lock belongs to another target.')
    for name,v in manifest['dependencies'].items():
        require(pkgs.get('node_modules/'+name,{}).get('version')==v,'The dependency lock changed the requested version of '+name+'.')
    q=pkgs['node_modules/@tobilu/qmd']
    require(q.get('integrity')==s['files'][0]['integrity'] and q.get('resolved')==s['files'][0]['url'],'The QMD package changed during setup.')
    for path,item in pkgs.items():
        if not path:continue
        require(item.get('resolved','').startswith('https://registry.npmjs.org/') and re.fullmatch('sha512-[a-zA-Z0-9+/]{86}==',item.get('integrity','')) and not item.get('link'),'A dependency has no trusted registry checksum.')
        if path.endswith('node_modules/better-sqlite3'):
            require(item.get('version')==s['sqlite'] and path=='node_modules/better-sqlite3','A nested SQLite version would load the wrong binary.')
    return len(pkgs)-1
def sqlite_test(node_bin,d,env):
    program="""const DB=require('better-sqlite3');
const db=new DB(':memory:');
if(db.prepare('select 6*7 as test').get().test!==42)process.exit(3);
require('sqlite-vec').load(db);
if(!db.prepare('select vec_version() AS v').get().v)process.exit(4);
db.close();"""
    try:command([node_bin,'-e',program],cwd=d,env=env,timeout=45)
    except subprocess.CalledProcessError as ex:raise Unsupported('SQLite could not load on '+PLAT+'. Try another QMD release.') from ex
def npm_stage(t,s,d,src,env,external,node_bin,cli,plan):
    actual=command([node_bin,'-p','[process.version,process.platform,process.arch,process.versions.modules].join(" ")'],cwd=d,env=env).strip()
    require(actual==' '.join([s['node'],OS,ARCH,str(s.get('abi',137))]),'The Node runtime does not match this computer and SQLite binary.')
    manifest=qmd_manifest(s);save(d/'package.json',manifest)
    t.status(detail='Locking search dependencies for '+PLAT,url='https://registry.npmjs.org/@tobilu/qmd')
    lock=d/'package-lock.json';cache=plan/lock.name
    flags=['--ignore-scripts','--no-bin-links','--no-fund','--no-audit','--omit=optional','--prefer-offline','--fetch-retries=3']
    if cache.is_file():digest=copy_lock(cache,lock,s.get('depHash'))
    else:
        require(not s.get('depHash'),'The original QMD lock is missing. Check the release again.')
        external(t,[node_bin,cli,'install','--package-lock-only',*flags],d,env,'npm-resolve')
        verify_npm_lock(json.loads(lock.read_text('utf8')),s,manifest);digest=copy_lock(lock,cache)
    count=verify_npm_lock(json.loads(lock.read_text('utf8')),s,manifest);s['depHash']=digest
    t.status(detail='Installing the locked search packages')
    external(t,[node_bin,cli,'ci',*flags],d,env,'npm-install')
    require(filehash(lock)==digest,'The QMD dependency plan changed during installation.')
    for name,v in manifest['dependencies'].items():
        require(json.loads((d/'node_modules'/name/'package.json').read_text('utf8'))['version']==v,'Installed release does not match the dependency lock for '+name+'.')
    db=d/'node_modules/better-sqlite3';extract(src[2],db)
    addon=db/'build/Release/better_sqlite3.node'
    require(addon.is_file(),'The selected SQLite release did not contain its native library.')
    t.status(detail='Testing SQLite and local search')
    sqlite_test(node_bin,d,env)
    cli=d/'node_modules/@tobilu/qmd/dist/cli/qmd.js'
    require(cli.is_file(),'This QMD release has a different command layout.')
    return dict(node=str(node_bin),cli=str(cli),addon=str(addon),lock=str(lock),packages=count)

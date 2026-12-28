"""Compatibility-aware manifests. Publisher URLs only. No user prompts are sent."""
from core import *
from network import asset,pin,fmeta,read,items,allowed
from urllib.parse import quote
from copy import deepcopy
from datetime import datetime,timezone
from functools import lru_cache
ORIGIN='https://huggingface.co/'
GH='https://github.com/'
LLAMA='ggml-org/llama.cpp'
HERMES='NousResearch/hermes-agent'
WHISP='ggml-org/whisper.cpp'
QMD='https://registry.npmjs.org/@tobilu%2fqmd'
def release(repo,tag):return GH+repo+'/releases/tag/'+tag
def numbers(v):return tuple(int(a) for a in re.findall(r'\d+',str(v)))
def listify(x):return x if isinstance(x,list) else [x]
def semver(s):return bool(re.fullmatch(r'v?\d+\.\d+\.\d+',s))
def key(obj):
    return hashlib.sha256(json.dumps([obj.get('version'),obj.get('repo'),[(f.get('sha') or f.get('url')) for f in obj.get('files',[])]],sort_keys=True).encode()).hexdigest()[:20]
def size(obj):return sum(f.get('bytes',0) for f in obj['files'])
def module(name,role,url,version,files,estimate=0,**extras):
    return dict(name=name,role=role,repo=url,version=version,files=files,estimate=estimate,tier=0,kind='software',**extras)
def baseline():
    m=deepcopy(ORIGINAL)
    for k,r in m.items():
        r.update(tier={'lite':8,'general':16,'code':16,'writer':16,'maths':24,'reason':32,'agent':32,'moe':32}.get(k,8),
                 kind='model',version=r['name'],estimate=0)
    m['lite'].update(role='Starter chat, explanations and setup help',quant='Q4_K_M')
    m['vision']=deepcopy(m['lite'])
    m['vision'].update(name='Starter vision',role='Read screenshots and pictures with the starter assistant',quant='F16',files=m['lite']['files'][1:])
    m['lite']['files']=m['lite']['files'][:1]
    m['judge']['role']='Route tasks and review answers locally'
    m['whisper']['role']='Speech model for whisper.cpp. Choose whisper.cpp for complete dictation.'
    m['embed']['role']='Find relevant documents in QMD'
    m['rerank']['role']='Rank matching passages in QMD'
    m['expand']['role']='Find related terms in QMD'
    m['asr']['role']='Alternative voice input with multilingual transcription'
    m['moe']['role']='Reduced safeguards. Only used when explicitly selected.'
    return m
BASE=baseline()
def locked(k):
    f=BOOT[k];return list(map(pin,listify(f['assets'][PLAT])))
def cpu():
    fs=locked('llamacpp-cpu')
    return module('llama.cpp','Run your models on this device',GH+LLAMA,'b'+BOOT['llamacpp-cpu']['version'],fs,85_000_000)
def currentpython():
    return module('Python','Private application runtime',GH+'astral-sh/python-build-standalone',BOOT['python']['version'],locked('python'),35_000_000)
def optionals():
    return {
     'hermes':module('Hermes Agent','Tools, projects and multi-step tasks',GH+HERMES,'1.0.8',
        [fmeta('https://codeload.github.com/NousResearch/hermes-agent/tar.gz/refs/tags/v1.0.8'),*locked('uv')],520_000_000),
     'qmd':module('QMD','Index and search a selected folder of Markdown notes',GH+'tobi/qmd','2.9.0',[fmeta('https://registry.npmjs.org/@tobilu/qmd/-/qmd-2.9.0.tgz'),fmeta('https://nodejs.org/dist/index.json')],320_000_000),
     'voice':module('whisper.cpp','Turn microphone audio into editable text',GH+WHISP,'v1.9.6',
         [fmeta('https://pypi.org/project/pywhispercpp/') if MAC else fmeta(GH+WHISP+'/releases')],110_000_000),
     'cuda':module('NVIDIA acceleration','Use a compatible NVIDIA GPU for faster responses',GH+LLAMA+'/releases','Matching build',[fmeta(GH+LLAMA+'/releases')],740_000_000)}
DEPS={'vision':['lite'],'qmd':SEARCH,'voice':['whisper'],'whisper':[],'cuda':['engine']}
CATALOG={'python':currentpython(),'engine':cpu(),'lite':BASE['lite'],**BASE,**optionals()}
ORDER=['python','engine','lite','general','vision','judge','voice','whisper','hermes','code','writer','maths','reason','agent','asr','qmd','embed','rerank','expand','moe','cuda']
def category(k,ram):
    if k in ['python','engine','lite']:return 'Required'
    if k in ['vision','general','judge','voice','hermes'] or (ram>=32 and k=='reason'):return 'Suggested'
    return 'Optional'
def availability(k,ram,gpu):
    if k=='cuda' and (ARCH!='x64' or not gpu or MAC):return 'Needs an x64 PC with an NVIDIA driver'
    if ram and CATALOG[k]['tier']>ram+1:return 'Recommended for '+str(CATALOG[k]['tier'])+' GB or more'
    return ''
def gh_asset(r,expression):
    a=next((a for a in r.get('assets',[]) if re.fullmatch(expression,a['name'],re.I) and a.get('digest')),None)
    return asset(a) if a else None
def engine_choices(rels):
    p={'darwin':'macos','linux':'ubuntu','win32':'win-cpu'}[OS]+'-'+ARCH
    for r in sorted([a for a in rels if re.fullmatch('b[0-9]+',a['tag_name']) and not a.get('draft')],key=lambda r:numbers(r['tag_name']),reverse=True):
        t=r['tag_name'];f=gh_asset(r,'llama-'+t+'-bin-'+p+r'\.(zip|tar\.gz)')
        if f:
            m=cpu();m.update(version=t,files=[f]+m['files'][1:],estimate=0,repo=release(LLAMA,t));yield m
def cuda_for(tag):
    require(re.fullmatch('b[0-9]+',tag),'Invalid engine version.')
    r=read('https://api.github.com/repos/'+LLAMA+'/releases/tags/'+tag)
    # CUDA 12 is generally compatible with a wider range of drivers.
    for version in (['12.4','13.5'] if WIN else ['12.8','13.5']):
        suffix=('win' if WIN else 'ubuntu')+'-cuda-'+version+'-x64'+('.zip' if WIN else '.tar.gz')
        found=[]
        for pattern in ['llama-'+tag+'-bin-'+suffix,'cudart-llama-'+tag+'-bin-'+suffix,'cudart-llama-bin-'+suffix]:
            a=gh_asset(r,re.escape(pattern))
            if a:found.append(a)
        if len(found)>=2 and found[0]['file'].startswith('llama-'):
            return optionals()['cuda']|dict(files=found[:2],version=tag,repo=release(LLAMA,tag),estimate=0)
    raise ValueError('No matching NVIDIA build. The CPU engine is available.')
def voice_choices(rels):
    pattern={'win32':r'(?:win-)?(?:cpu-)?','linux':'ubuntu-','darwin':'macos-'}[OS]
    for r in rels:
        tag=r['tag_name']
        if r.get('draft') or not (semver(tag) or re.fullmatch('b[0-9]+',tag)):continue
        f=gh_asset(r,r'whisper-(?:[bv][\d.]+-)?bin-'+pattern+ARCH+r'\.(zip|tar\.gz)')
        if f:
            yield optionals()['voice']|dict(version=tag,files=[f]+locked('llamacpp-cpu')[1:],estimate=0,repo=release(WHISP,tag),variant='cli',date=r.get('published_at',''))
class Unsupported(ValueError):pass

def here():
    return PLAT+' · Python '+platform.python_version()

def wheel_matches(filename):
    # Reject incompatible architecture and ABI before downloading the wheel.
    # uv makes the final compatibility decision against the running interpreter.
    if not filename.lower().endswith('.whl'):return False
    parts=filename[:-4].lower().rsplit('-',3)
    if len(parts)!=4:return False
    _,py,abi,tags=parts
    ver=sys.version_info.major*100+sys.version_info.minor
    cp='cp'+str(sys.version_info.major)+str(sys.version_info.minor)
    def stable(tag):
        m=re.fullmatch(r'cp3(\d+)',tag)
        return m and 300+int(m[1])<=ver and abi=='abi3'
    if not any((t==cp and abi in (cp,'abi3','none')) or stable(t) or (t=='py3' and abi=='none') for t in py.split('.')):return False
    for tag in tags.split('.'):
        if tag=='any' and abi=='none':return True
        if WIN and tag==('win_arm64' if ARCH=='arm64' else 'win_amd64'):return True
        if MAC:
            m=re.fullmatch(r'macosx_(\d+)_(\d+)_(\w+)',tag)
            if m and m[3] in ('universal2','arm64' if ARCH=='arm64' else 'x86_64'):
                if numbers(platform.mac_ver()[0])[:2]>=(int(m[1]),int(m[2])):return True
        if OS=='linux':
            arch='aarch64' if ARCH=='arm64' else 'x86_64'
            if tag in ('manylinux2014_'+arch,'linux_'+arch):return True
            m=re.fullmatch(r'manylinux_(\d+)_(\d+)_'+arch,tag)
            if m and numbers(platform.libc_ver()[1])[:2]>=(int(m[1]),int(m[2])):return True
    return False

def bindings():
    response=read('https://pypi.org/pypi/pywhispercpp/json')
    for v in sorted(filter(semver,response['releases']),key=numbers,reverse=True):
        for r in response['releases'][v]:
            if wheel_matches(r['filename']) and not r.get('yanked') and re.fullmatch('[a-f0-9]{64}',r['digests']['sha256']):
                return optionals()['voice']|dict(variant='py',version=v,repo='https://pypi.org/project/pywhispercpp/'+v+'/',files=[fmeta(r['url'],r['digests']['sha256'],r['size']),*locked('uv')])
    raise Unsupported('No compatible Whisper wheel for '+here()+'. Choose Qwen3-ASR for voice input or keep typing.')

def node():
    plat=('win-'+ARCH) if WIN else PLAT
    for r in read('https://nodejs.org/dist/index.json'):
        v=r['version']
        if not semver(v) or not v.startswith('v24.') or not r.get('lts'):continue
        url='https://nodejs.org/dist/'+v+'/'
        name='node-'+v+'-'+plat+('.zip' if WIN else '.tar.gz')
        sums=read(url+'SHASUMS256.txt',False)
        sha=next((line.split()[0] for line in sums.splitlines() if line.split()[-1:]==[name]),None)
        if sha and re.fullmatch('[0-9a-f]{64}',sha):return v,fmeta(url+name,sha)
    raise Unsupported('No published Node 24 runtime for '+PLAT+'. Check again later.')

def permits(expr,version):
    # Only ranges we can prove. npm independently checks the chosen lock.
    if not re.fullmatch(r'[\^~]?\d+\.\d+\.\d+',expr) or not semver(version):return False
    low=numbers(expr);v=numbers(version)
    if v==low:return True
    if v<low:return False
    if expr.startswith('~'):return v[:2]==low[:2]
    if expr.startswith('^'):
        if low[0]:return v[0]==low[0]
        return bool(low[1]) and v[:2]==low[:2]
    return False

def qmd_spec(pkg=None,installed=None,older=False):
    latest=pkg or read(QMD+'/latest')
    top=latest['version'];require(semver(top) and latest['name']=='@tobilu/qmd','Invalid QMD version.')
    arch='win32-'+ARCH if WIN else PLAT
    sqlrepo='WiseLibs/better-sqlite3'
    @lru_cache(None)
    def prebuilt(sq):
        try:release_data=read('https://api.github.com/repos/'+sqlrepo+'/releases/tags/v'+sq)
        except urllib.error.HTTPError as ex:
            if ex.code==404:return
            raise
        if release_data.get('prerelease') or release_data.get('draft') or release_data.get('tag_name','v'+sq)!='v'+sq:return
        if not release_data.get('assets'):return
        sql=gh_asset(release_data,r'better-sqlite3-v'+re.escape(sq)+'-node-v137-'+re.escape(arch)+r'\.tar\.gz')
        if sql and sql['url'].startswith(GH+sqlrepo+'/releases/download/v'+sq+'/') and sql['bytes']>0:return sql
    @lru_cache(None)
    def sqlite_versions():
        return sorted({r['tag_name'].lstrip('v') for r in items(sqlrepo) if semver(r.get('tag_name','')) and not r.get('draft') and not r.get('prerelease')},key=numbers,reverse=True)
    def releases():
        if not older:yield latest
        index=read(QMD)
        releases=index.get('versions') or {}
        bound=installed['version'] if installed else top
        versions=sorted((v for v in releases if semver(v) and numbers(v)<numbers(bound) and numbers(v)[0]==2),key=numbers,reverse=True)
        for v in versions[:8]:yield releases[v]
    for r in releases():
        v=r['version']
        if r.get('deprecated') or r.get('name')!='@tobilu/qmd' or not semver(v) or numbers(v)[0]!=2:continue
        if installed and not older and numbers(v)<numbers(installed['version']):continue
        deps=r.get('dependencies') or {}
        if not all(deps.get(q) for q in ('better-sqlite3','node-llama-cpp','sqlite-vec')):continue
        expr=deps['better-sqlite3'];minimum=expr.lstrip('^~')
        if not permits(expr,minimum):continue
        sq=minimum;sql=prebuilt(sq)
        if not sql and expr!=minimum:
            for candidate in sqlite_versions():
                if candidate!=minimum and permits(expr,candidate):
                    sql=prebuilt(candidate)
                    if sql:sq=candidate;break
        if not sql:continue
        z=r['dist']
        require(re.fullmatch('sha512-[a-zA-Z0-9+/]{86}==',z['integrity']) and z['tarball'].startswith('https://registry.npmjs.org/@tobilu/qmd/-/'),'Unverified QMD package.')
        nodename,n=node()
        if installed and not older and numbers(nodename)<numbers(installed.get('node','')):continue
        f=fmeta(z['tarball'])|dict(integrity=z['integrity'])
        return optionals()['qmd']|dict(version=v,files=[f,n,sql],node=nodename,sqlite=sq,deps=deps,abi=137,compatibility=v!=top)
    raise Unsupported('QMD needs a verified SQLite build for '+arch+' and Node 24 (ABI 137). None matched the supported releases. Check again later.')

def hermes_choices(rels,before=None):
    choices=[r for r in rels if semver(r['tag_name']) and not r.get('prerelease') and not r.get('draft') and (not before or numbers(r['tag_name'])<numbers(before))]
    return sorted(choices,key=lambda a:numbers(a['tag_name']),reverse=True)
HERMES_ARCHIVES={'4f19896848cf7d09d934ec99c12f1c2e6c7de6ec':'a9048560355b4ab52b4929cda78390a6798ad1b75307d037516359d313ddd40e'}
def get_hermes(r):
    t=r['tag_name']
    require(semver(t),'Expected a stable Hermes release.')
    commit=read('https://api.github.com/repos/'+HERMES+'/commits/'+t)['sha']
    require(re.fullmatch('[0-9a-f]{40}',commit),'Unverified Hermes revision.')
    require(commit in HERMES_ARCHIVES,'This Hermes release is awaiting verification. You can keep using local chat.')
    return optionals()['hermes']|dict(version=t.lstrip('v'),files=[fmeta('https://codeload.github.com/'+HERMES+'/tar.gz/'+commit,HERMES_ARCHIVES[commit]),*locked('uv')],repo=release(HERMES,t))
def resolve(k,installed,compat=False):
    if k=='engine':
        return cpu()  # Reviewed baseline. New versions require explicit update approval.
    if k=='voice':
        if not compat:
            try:return next(voice_choices(items(WHISP)))
            except (StopIteration,urllib.error.URLError,TimeoutError):pass
            if PLAT in BOOT['whispercpp-cpu']['assets']:
                return optionals()['voice']|dict(variant='cli',version=BOOT['whispercpp-cpu']['version'],files=locked('whispercpp-cpu'),date='',compatibility=True)
        return bindings()
    if k=='hermes':
        eligible=hermes_choices(items(HERMES))
        if not eligible:raise Unsupported('No stable Hermes release was found. Check again later.')
        candidate=next((r for r in eligible if r['tag_name'].lstrip('v')=='1.1.1'),None)
        require(candidate,'The verified Hermes release is unavailable.')
        return get_hermes(candidate)
    if k=='qmd':return qmd_spec()
    if k=='cuda':return cuda_for(installed['engine']['spec']['version'])
    return deepcopy(CATALOG[k])


"""One report per local calendar day. Never execute metadata or arbitrary model code."""
from catalogue import *
from network import *
import contextlib,datetime as dt,urllib.request
from html.parser import HTMLParser

def datekey():return dt.date.today().isoformat()
def rawrepo(s):
    require(s.startswith(ORIGIN),'Unknown model publisher.')
    name=s[len(ORIGIN):].split('/tree/')[0]
    require(re.fullmatch(r'[\w.-]+/[\w.-]+',name),'Unexpected repository.')
    return name
def metadata(repo):
    result=read(ORIGIN+'api/models/'+repo+'?blobs=true')
    require(result.get('id','').lower()==repo.lower() and not (result.get('disabled') or result.get('private') or result.get('gated')),'No public release.')
    require(re.fullmatch('[0-9a-f]{40}',result.get('sha','')),'Incomplete revision.')
    return result
def lfs(meta,f):
    blob=next((b for b in meta['siblings'] if b['rfilename']==f),None)
    if not blob:return
    data=blob.get('lfs',{})
    h=data.get('sha256',data.get('oid',''));n=data.get('size',blob.get('size'))
    if not re.fullmatch('[0-9a-f]{64}',h) or not isinstance(n,int) or n<1024 or n>28*GB:return
    if not re.fullmatch(r'[\w.+@() -]+\.(?:gguf|bin)',f):return
    return fmeta(ORIGIN+rawrepo(ORIGIN+meta['id'])+'/resolve/'+meta['sha']+'/'+quote(f),h,n)|{'file':f}
def fit_upgrade(spec,files,ram):
    n=sum(f['bytes'] for f in files)
    return 0.35*size(spec)<n<=max(size(spec)*1.8,size(spec)+300000000) and (not ram or n<ram*GB*.71)
def same_revision(spec,meta,ram):
    files=[lfs(meta,f['file']) for f in spec['files']]
    if not all(files) or not fit_upgrade(spec,files,ram):return
    if [x['sha'] for x in files]==[x['sha'] for x in spec['files']]:return
    return spec|dict(files=files,version=spec['name']+' · '+meta['sha'][:8],revision=meta['sha'])
def clean(s):return re.sub(r'[^a-z0-9]','',s.lower())
def param(s):
    p=re.search(r'(?i)(?:^|[-_ ])(\d+(?:\.\d+)?)b(?:[-_ ]|$)',s)
    return float(p[1]) if p else 0
def family(k,s):
    s=s.lower().replace(' ','-')
    if re.search('(?:preview|test|chatml|distill|draft|abliterated|lora|base$|instruct-\\d{3}|awq|fp8|gptq|mlx|gguf|embedding-vl)',s):return
    if k in ['lite','general','reason','vision','embed','rerank','asr']:
        m=re.fullmatch(r'qwen[-_]?(\d+(?:\.\d+)?)(?:-(vl|omni|embedding|reranker|asr|coder|math|thinking))?-(\d+(?:\.\d+)?)b(?:-a\d+b)?(?:-it|-instruct|-thinking)?',s)
        if not m:return
        role={'embed':'embedding','rerank':'reranker','asr':'asr'}.get(k)
        if (role and m[2]!=role) or (not role and m[2] not in (None,'vl','omni','thinking')):return
        return numbers(m[1])+(0,)
    expr={'maths':r'gpt-oss(?:[-_]?v?(\d+(?:\.\d+)?))?-\d+b','code':r'ornith[-_]?v?(\d+(?:\.\d+)?)-\d+b','writer':r'hermes[-_]?(\d+(?:\.\d+)?)-\d+b(?:-instruct)?','agent':r'muse-glimmer[-_]?(\d+(?:\.\d+)?)-\d+b','moe':r'gemma-(\d+(?:\.\d+)?)-\d+b-a\d+b-it-ultra-uncensored-heretic','whisper':r'whisper-large-v(\d+)-turbo'}.get(k)
    if expr:
        m=re.fullmatch(expr,s)
        if m:return numbers(m[1] or '1')+(0,)
def candidates(k,spec,rows):
    owner,old=rawrepo(spec['base']).split('/')
    previous=family(k,old);p=param(old)
    if not previous:return []
    found=[]
    for row in rows:
        ident=row.get('id','')
        if not ident.lower().startswith(owner.lower()+'/') or row.get('private') or row.get('gated') or row.get('disabled'):continue
        model=ident.split('/')[-1];v=family(k,model)
        if not v or v<=previous:continue
        if p and not .62*p<=param(model)<=1.43*p:continue
        if not re.fullmatch('[a-zA-Z0-9_.-]+',model):continue
        found.append((v,-abs(param(model)-p),model))
    return sorted(found,reverse=True)
def same_series(k,spec,meta,ram):
    if k not in ['judge','expand','whisper']:return
    fmt={'judge':r'jevos-v(\d+)-q8_0\.gguf','expand':r'qmd-query-expansion-v(\d+)-1\.7b-q4_k_m\.gguf','whisper':r'ggml-large-v(\d+)-turbo-q5_0\.bin'}[k]
    def seq(n):
        m=re.fullmatch(fmt,n,re.I)
        return int(m[1]) if m else 0
    old=seq(spec['files'][0]['file'])
    newest=max([r['rfilename'] for r in meta['siblings']],key=seq,default='')
    if seq(newest)<=old:return
    f=lfs(meta,newest)
    if f and fit_upgrade(spec,[f],ram):
        name={'judge':'JevOS','expand':'QMD Query Expansion','whisper':'Whisper Large'}[k]+' v'+str(seq(newest))
        return spec|dict(files=[f],version=name,name=name,revision=meta['sha'])
def successor(k,spec,new,parent,meta,ram):
    owner=rawrepo(spec['base']).split('/')[0];source=rawrepo(spec['repo']).split('/')[0]
    if parent.get('id','').lower()!=(owner+'/'+new).lower() or meta['id'].split('/')[0].lower()!=source.lower():return
    card=meta.get('cardData') or {};orig=parent.get('cardData') or {}
    license=card.get('license') or orig.get('license')
    if str(license).lower() not in ['apache-2.0','mit']:return
    if source.lower()!=owner.lower():
        ids=listify(card.get('base_model',[]))
        if not any(str(i).lower()==(owner+'/'+new).lower() for i in ids):return
    names=[b['rfilename'] for b in meta.get('siblings',[]) if b['rfilename'].lower().endswith('.gguf')]
    newfiles=[]
    for f in spec['files']:
        old=f['file'].lower();proj='mmproj' in old
        quant=re.search(r'(ud-q4_k_m|q4_k_m|q5_k_m|q8_0|q4_k|mxfp4|f16)\.gguf$',old)
        if not quant and not proj:return
        matches=[n for n in names if ('mmproj' in n.lower())==proj and (not quant or n.lower().endswith(quant[0])) and (proj or clean(new) in clean(n)) and '-of-' not in n]
        if len(matches)!=1:return
        a=lfs(meta,matches[0])
        if not a:return
        newfiles.append(a)
    if not fit_upgrade(spec,newfiles,ram) or [f['sha'] for f in newfiles]==[f['sha'] for f in spec['files']]:return
    name=new.replace('-',' ')
    return {k:v for k,v in spec.items() if k!='vision_adapter'}|dict(name=name,version=name,files=newfiles,repo=ORIGIN+meta['id'],base=ORIGIN+parent['id'],lic=license,revision=meta['sha'])
def find_successor(k,spec,ram,meta_for,search):
    if k in ('judge','whisper','expand','vision'):return
    owner,old=rawrepo(spec['base']).split('/')
    quantizer,qr=rawrepo(spec['repo']).split('/')
    suffix=qr[len(old):] if qr.lower().startswith(old.lower()) else '-GGUF'
    options=[]
    # A publisher can explicitly point at a renamed successor in its own model card.
    # Same owner, known task, compatible file size and quantizer are still required.
    try:
        prior=meta_for(owner+'/'+old)
        task=prior.get('pipeline_tag','')
        for ref in listify((prior.get('cardData') or {}).get('new_version',[])):
            if isinstance(ref,str) and ref.startswith(owner+'/') and ref!=owner+'/'+old:
                new=ref.split('/')[-1]
                if not re.fullmatch(r'[a-zA-Z0-9_.-]+',new) or re.search(r'(base$|preview|gptq|distill|lora|gguf|mlx)',new,re.I):continue
                if param(old) and param(new) and not .62*param(old)<=param(new)<=1.43*param(old):continue
                other=meta_for(ref)
                if task and task==other.get('pipeline_tag') and other.get('createdAt','')>prior.get('createdAt',''):options.append(new)
    except Exception:pass
    if family(k,old):options.extend(v[2] for v in candidates(k,spec,search(owner))[:3])
    for new in dict.fromkeys(options):
        try:
            parent=meta_for(owner+'/'+new)
            for suffix2 in dict.fromkeys([suffix,'-GGUF']):
                try:newmeta=meta_for(quantizer+'/'+new+suffix2)
                except Exception:continue
                candidate=successor(k,spec,new,parent,newmeta,ram)
                if candidate:return candidate
        except Exception:continue
def published_version(url):
    if not url.startswith('https://'):return
    class Fixed(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*a):return None
    with urllib.request.build_opener(Fixed()).open(url,timeout=10) as r:s=r.read(4096).decode('utf8','ignore')
    m=re.search(r'<meta name="byob-version" content="(\d+\.\d+\.\d+)">',s)
    if m and numbers(m[1])>numbers(VERSION):
        return module('BYOB Digital','Application update',url,m[1],[])
def python_patch(spec):
    repo='astral-sh/python-build-standalone'
    latest=read('https://api.github.com/repos/'+repo+'/releases/latest')
    require(not (latest.get('draft') or latest.get('prerelease')),'Not a stable Python release.')
    tail=locked('python')[0]['file'].split('-',2)[-1]
    prefix=GH+repo+'/releases/download/'
    for a in latest.get('assets',[]):
        m=re.fullmatch(r'cpython-(3\.14\.\d+\+\d{8})-'+re.escape(tail),a.get('name',''))
        if not m or numbers(m[1])<=numbers(spec['version']):continue
        f=asset(a)
        if f['url'].startswith(prefix) and f['sha']!=spec['files'][0]['sha']:
            return currentpython()|dict(files=[f],version=m[1])
def matching_vision(cand,ram,info=metadata):
    if cand.get('vision_adapter'):return cand['vision_adapter']
    meta=info(rawrepo(cand['repo']))
    matches=[a['rfilename'] for a in meta['siblings'] if re.fullmatch(r'mmproj(?:[-.].+)?[-.]f16\.gguf',a['rfilename'],re.I)]
    f=lfs(meta,matches[0]) if len(matches)==1 else None
    if f and fit_upgrade(BASE['vision'],[f],ram):
        return BASE['vision']|dict(repo=cand['repo'],base=cand['base'],lic=cand['lic'],version=cand['version']+' vision',revision=meta['sha'],files=[f])
def original_file(spec,f):
    """Find an older copy only by matching the shipped hash and byte length."""
    repo=rawrepo(spec['repo'])
    if not f['url'].startswith(ORIGIN+repo+'/resolve/main/'):return
    commits=read(ORIGIN+'api/models/'+repo+'/commits/main')
    for commit in commits[:7]:
        v=commit['id']
        if not re.fullmatch('[0-9a-f]{40}',v):continue
        meta=read(ORIGIN+'api/models/'+repo+'/revision/'+v+'?blobs=true')
        if meta['id']!=repo or meta['sha']!=v:continue
        match=lfs(meta,f['file'])
        if match and match['sha']==f['sha'] and match['bytes']==f['bytes']:return match
def scan(installed,ram,url,check=lambda:False):
    changes={};errors=[];recommend={}
    @lru_cache(maxsize=48)
    def info(repo):return metadata(repo)
    @lru_cache(maxsize=12)
    def search(owner):
        return read(ORIGIN+'api/models?author='+quote(owner)+'&sort=createdAt&direction=-1&limit=100&full=false')
    def offer(k,t,why):
        if t and (k not in installed or key(installed[k]['spec'])!=key(t)):
            changes[k]=dict(spec=t,why=why,id=key(t))
    for k,entry in list(installed.items()):
        if check():raise InterruptedError()
        spec=entry['spec']
        try:
            if spec['kind']=='model':
                meta=info(rawrepo(spec['repo']))
                candidate=same_series(k,spec,meta,ram) or find_successor(k,spec,ram,info,search)
                if candidate:
                    offer(k,candidate,'Newer model from the same publisher')
                else:offer(k,same_revision(spec,meta,ram),'Verified file revision')
            if k=='engine':
                candidate=next(engine_choices(items(LLAMA)),None)
                if candidate and numbers(candidate['version'])>numbers(spec['version']):
                    if 'cuda' in installed:
                        runtime=cuda_for(candidate['version'])
                        offer('cuda',runtime,'Matching NVIDIA libraries')
                    offer(k,candidate,'New compatible build')
            if k=='hermes':
                eligible=[a for a in items(HERMES) if not a.get('draft') and not a.get('prerelease') and semver(a['tag_name'])]
                if eligible:
                    r=max(eligible,key=lambda a:numbers(a['tag_name']))
                    if numbers(r['tag_name'])>numbers(spec['version']):offer(k,get_hermes(r),'Stable release')
            if k=='qmd':
                pkg=read(QMD+'/latest');nv,_=node()
                if numbers(pkg['version'])>numbers(spec['version']) or numbers(nv)>numbers(spec['node']):
                    candidate=qmd_spec(pkg,installed=spec)
                    if numbers(candidate['version'])>numbers(spec['version']) or numbers(candidate['node'])>numbers(spec['node']):offer(k,candidate,'QMD or its bundled Node.js runtime')
            if k=='voice':
                if spec.get('variant')=='py':
                    newer=bindings()
                    if numbers(newer['version'])>numbers(spec['version']):offer(k,newer,'New Whisper bindings')
                else:
                    newer=next(voice_choices(items(WHISP)),None)
                    if newer and newer['version']!=spec['version'] and newer['files'][0]['sha']!=spec['files'][0]['sha'] and newer.get('date','')>spec.get('date',''):offer(k,newer,'New voice engine')
            if k=='python':offer(k,python_patch(spec),'Compatible Python patch')
        except Exception:errors.append(k)
    if url:
        try:offer('gateway',published_version(url),'New version of BYOB')
        except Exception:errors.append('gateway')
    # A starter projector and its language model must always refer to the same release.
    if 'lite' in changes and changes['lite']['spec']['repo']!=installed['lite']['spec']['repo']:
        cand=changes['lite']['spec']
        try:
            adapter=matching_vision(cand,ram,info)
            if adapter:
                cand['vision_adapter']=adapter
                if 'vision' in installed:offer('vision',adapter,'Matching vision adapter')
            elif 'vision' in installed:changes.pop('lite',None)
        except Exception:
            if 'vision' in installed:changes.pop('lite',None)
    elif 'lite' in changes and 'vision_adapter' in installed['lite']['spec']:
        changes['lite']['spec']['vision_adapter']=installed['lite']['spec']['vision_adapter']
    return changes,errors
def combine(prior,installed,changes,errors):
    for k in errors:
        if k in prior.get('items',{}):changes.setdefault(k,prior['items'][k])
    entries={k:c for k,c in changes.items() if k=='gateway' or (k in installed and key(installed[k]['spec'])!=c['id'])}
    signature=hashlib.sha256(json.dumps({k:v['id'] for k,v in entries.items()},sort_keys=True).encode()).hexdigest()
    return dict(items=entries,errors=errors,checked=int(time.time()),day=datekey(),signature=signature,shown=prior.get('shown',''),shownDay=prior.get('shownDay',''))
def should_signal(s):
    return bool(s.get('items') and s.get('shown')!=s.get('signature') and s.get('shownDay')!=datekey())


from packages import *
from platforms import *
from updates import combine,scan,should_signal,datekey
from network import fingerprint,pathfile,storage_error,model_space,free_check
from copy import deepcopy
import collections
PROFILE=ROOT/'digital.json'
UPDATES=ROOT/'updates.json'
def check_for_updates(database,manual=False,stop=lambda:False):
    handle=lockfile(ROOT/'updates.lock')
    if not handle:return
    with handle:
        old=load_json(UPDATES,{})
        if old.get('day')==datekey() and not manual:return
        installed=database.get('installed',{})
        if not installed:return
        changes,errors=scan(installed,round(memory()[0]/2**30),share_url(),stop)
        if stop():return
        old=load_json(UPDATES,{})
        latest=load_json(PROFILE,database).get('installed',{})
        valid={k:e for k,e in latest.items() if k in installed and key(e['spec'])==key(installed[k]['spec'])}
        save(UPDATES,combine(old,valid,changes,errors))
def daily_only():
    db=load_json(PROFILE,{})
    if db.get('profile',{}).get('closedChecks') and db['profile'].get('updates'):check_for_updates(db)
def error_text(e):
    if storage_error(e):return 'The disk is full. Free some space and retry the saved plan.'
    if isinstance(e,subprocess.CalledProcessError):return 'The system could not run this component. Try compatibility mode or another build.'
    if isinstance(e,subprocess.TimeoutExpired):return 'The component took too long to respond. Close other apps and retry.'
    if isinstance(e,PermissionError):return 'Access denied. Choose a folder you can write to and keep your security settings enabled.'
    if isinstance(e,urllib.error.HTTPError):return 'The publisher returned HTTP '+str(e.code)+'. Check the source and try again later.'
    if isinstance(e,(urllib.error.URLError,TimeoutError)):return 'Publisher unavailable. Reconnect to the internet and retry.'
    if isinstance(e,(KeyError,IndexError,StopIteration,FileNotFoundError)):return 'A required file or supported build is missing. Check its source, then retry.'
    return (str(e) or 'Could not finish this step. Please retry.')[:300]
def describe(e):
    r=e['spec']
    return {k:r[k] for k in ('name','role','files','repo','version','tier','kind','estimate','quant','base','lic','node','variant','compatibility','sqlite') if k in r}
def actual_files(entry):
    return [Path(f) for f in entry.get('paths',[])]+[Path(entry[k]) for k in ('exe','node','cli','site','code','addon','lock') if k in entry]
def intact(entry):
    if entry.get('failedVerification'):return False
    if not all(f.exists() for f in actual_files(entry)):return False
    if entry['spec']['kind']=='model':
        return len(entry['paths'])==len(entry['spec']['files']) and all(Path(p).stat().st_size==f['bytes'] for p,f in zip(entry['paths'],entry['spec']['files']))
    return True
class Digital(Conversation):
    def __init__(self):
        self.root=ROOT;self.temp=ROOT/'session';self.cache=ROOT/'cache';self.temp.mkdir(exist_ok=True);self.cache.mkdir(exist_ok=True)
        self.live={};self.http=None;self.closed=False;self.cloud=None;self.failed=set();self.features={};self.info={};self.last=None
        self.lock=threading.RLock();self.busy=threading.Lock();self.models_lock=threading.RLock();self.stopping=threading.Event()
        self.events=[];self.warnings=[];self.title='';self.working=False;self.checking=False;self.speed=0;self.lastAudit='';self.jobs={};self.last_error='';self.provisional=None
        self.hw,self.available=memory();self.gpu=nvidia();self.ram=round(self.hw/2**30);self.platform_issue=audit()
        self.config=dict(name='',style='balanced',focus='',team=True,adapt=True,preference='automatic',version='auto',notePath='',notes=False,updates=True,closedChecks=False,onboard=False,stats={},begun=False,importPath='',library=str(ROOT/'models'))
        db=load_json(PROFILE,{})
        self.config.update(db.get('profile',{}));self.installed=db.get('installed',{'python':dict(spec=currentpython(),exe=str(ROOT/PYREL))})
        py=self.installed['python']
        if not py.get('checks') and Path(py['exe']).is_file():py['checks']=dict(exe=filehash(Path(py['exe'])))
        self.previous=db.get('previous',{});self.library=Path(self.config['library']);self.url=share_url()
        self.done=False;self.phase='welcome';self.update_notice=False;self.judging=False
        self.jobs={a['id']:a for a in db.get('jobs',[]) if a.get('id') in CATALOG}
        for job in self.jobs.values():
            if job.get('state')=='active':job.update(state='paused' if job.get('pause') else 'queued',detail='Paused' if job.get('pause') else 'Resuming',pause=False)
        self.refresh()
        if self.config['begun']:self.phase='starting'
        self.worker=None
    def begin(self):
        self.worker=threading.Thread(target=self.loop,daemon=True);self.worker.start()
        threading.Thread(target=self.daily_loop,daemon=True).start()
    def persist(self):
        with self.lock:
            jobs=[a for a in self.jobs.values() if not a.get('committed') and a['state'] in ('paused','error','queued','active')]
            inst,old,profile=self.provisional or (self.installed,self.previous,self.config)
            save(PROFILE,dict(profile=profile,installed=inst,previous=old,jobs=jobs))
    def refresh(self):
        self.paths={};self.features={};self.info={};self.engines=[];MODELS.clear();MODELS.update(deepcopy(BASE))
        valid={k:v for k,v in self.installed.items() if intact(v)}
        for k,a in valid.items():
            if a['spec']['kind']=='model':
                MODELS[k]=a['spec'];self.paths[k]=list(map(Path,a['paths']))
        if 'lite' in self.paths and 'vision' in self.paths and MODELS['vision']['repo']==MODELS['lite']['repo']:self.paths['lite']+=self.paths['vision']
        if 'engine' in valid:
            if 'cuda' in valid and self.config['version']=='auto' and valid['cuda']['spec']['version']==valid['engine']['spec']['version']:
                self.engines.append((Path(valid['cuda']['exe']),True))
            self.engines.append((Path(valid['engine']['exe']),False))
        for k in ('voice','qmd','hermes'):
            e=valid.get(k)
            if not e or any(i not in valid for i in DEPS.get(k,[])):continue
            if k=='voice':self.info[k]=['cli',e['exe']] if 'exe' in e else ['py',e['site']]
            if k=='hermes':self.info[k]=[e['code'],e['site']]
            if k=='qmd':self.info[k]=[e['node'],e['cli']]
            self.features[k]=True
        self.judging='judge' in self.paths
        self.features.update(asr='asr' in self.paths,judge=self.judging,notes=bool('qmd' in self.info and self.config['notes']),pictures=any(len(self.paths.get(k,[]))==2 for k in TEXT))
    def locate_file(self,k,f):
        p=self.config.get('importPath')
        if not p:return None
        # The USB catalogue keeps starter vision in lite, Digital stores by content hash.
        base=Path(p).resolve();keys=[f['sha'],k]+(['lite'] if k=='vision' else [])
        for parent in [base,base/'models',base/'byob-models']:
            for folder in [parent/key for key in keys]+[parent]:
                z=pathfile(folder,f)
                if z.is_file() and z.resolve().is_relative_to(base) and z.stat().st_size==f['bytes']:return z
    def report(self):
        with self.lock:
            update=load_json(UPDATES,{})
            notice=should_signal(update) and self.config['updates']
            news={k:dict(spec=describe(e),why=e['why'],id=e['id']) for k,e in update.get('items',{}).items() if k=='gateway' or (k in self.installed and key(self.installed[k]['spec'])!=e['id'])}
            lib=self.library
            while not lib.exists() and lib.parent!=lib:lib=lib.parent
            disk=shutil.disk_usage(lib).free
            catalog={}
            for k in ORDER:
                entry=self.installed.get(k);obj=entry or {'spec':CATALOG[k]}
                if k=='vision' and not entry and self.installed.get('lite',{}).get('spec',{}).get('vision_adapter'):obj={'spec':self.installed['lite']['spec']['vision_adapter']}
                s=describe(obj)
                enabled=bool(entry and intact(entry))
                if not enabled and k=='vision' and 'lite' in self.installed and self.installed['lite']['spec']['repo']!=BASE['lite']['repo']:
                    s['role']='Read pictures with your updated starter model' if self.installed['lite']['spec'].get('vision_adapter') else 'No matching vision adapter. Choose a general model with image support instead.'
                problem=availability(k,self.ram,self.gpu)
                if k=='vision' and not entry and self.installed.get('lite',{}).get('spec',{}).get('repo',s['repo'])!=s['repo']:problem='Unavailable for this starter release'
                catalog[k]=s|dict(id=k,status=enabled,checked=(entry or {}).get('checked'),fileCount=(entry or {}).get('fileCount',len(s['files'])),diskBytes=(entry or {}).get('diskBytes',size(s)),readiness=(entry or {}).get('readiness',''),damaged=bool(entry and not enabled),previous=k in self.previous,category='Optional' if problem and k not in ['lite','engine','python'] else category(k,self.ram),blocked=problem,
                    deps=DEPS.get(k,[]),bytes=size(s),sourceBytes=size(s) if s['kind']=='model' else max(s.get('estimate',0),size(s)))
            return dict(phase=self.phase,condition=self.condition(catalog),ready=self.done,working=self.working,activity=self.title,events=self.events,issues=self.warnings[-5:],error=self.last_error,
                platform=PLAT,system=platform.system().replace('Darwin','macOS'),cpu=CPU,ram=self.ram,available=round(memory()[1]/GB,1),gpu=self.gpu,space=disk,audit=self.platform_issue,
                folder=str(self.library),root=str(ROOT),reopen=str(launch_path()),speed=self.speed,catalog=catalog,features=dict(self.features),hosted=bool(self.cloud),
                settings={k:v for k,v in self.config.items() if k!='stats'},jobs=[self.job_view(j) for j in self.jobs.values()],
                url=self.url,version=VERSION,updates=news,notify=bool(notice and news),stamp=update.get('signature'),checked=update.get('checked'),checking=self.checking,incomplete=update.get('errors',[]),lastAudit=self.lastAudit)
    def queue(self,k,action='install',targets=None,compat=False):
        require(self.config['begun'],'Start setup first.')
        require(k in CATALOG and k!='python' or k=='python' and action in ('upgrade','rollback','check'),'Choose a component from the library.')
        with self.lock:
            require(not self.closed,'This session is closing.')
            if action in ('install','upgrade'):
                require(not availability(k,self.ram,self.gpu),availability(k,self.ram,self.gpu))
                if action=='install' and k in self.installed and intact(self.installed[k]) and not compat:return
                for dep in ([] if k in ('voice','qmd') else DEPS.get(k,[])):
                    if dep not in self.installed or not intact(self.installed[dep]):self.queue(dep)
            if self.jobs.get(k,{}).get('state') in ('active','queued'):return
            self.jobs.pop(k,None)
            self.jobs[k]=dict(id=k,state='queued',detail='Waiting',action=action,targets=targets or {},compat=bool(compat),received=0,total=0,rate=0,position=0,count=0,file='',pause=False)
            self.persist()
    def setup(self,x):
        require(not self.config['begun'],'Setup has already started.')
        require(not self.platform_issue and (not self.ram or self.ram>=7),'A compatible 64-bit computer with at least 8 GB memory is required.')
        loc=Path(x.get('folder') or ROOT/'models').expanduser()
        require(loc.is_absolute() and loc.parent!=loc,'Choose a folder for models.')
        loc=loc.resolve()
        if loc!=ROOT/'models':loc=loc/'byob-models'
        require(not loc.is_relative_to(ROOT/'bin') and not loc.is_relative_to(ROOT/'releases'),'Choose a different folder.')
        loc.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=loc):pass
        starter=model_space(loc,[BASE['lite']])
        require(shutil.disk_usage(loc).free>starter+GB and shutil.disk_usage(ROOT).free>GB,'Please free space or choose another folder. Allow 4 GB for setup.')
        source=str(x.get('importPath') or '').strip()
        if source:require(Path(source).is_absolute() and Path(source).is_dir(),'Select your previous model library.')
        self.library=loc
        self.config.update(library=str(loc),importPath=source,begun=True,updates=bool(x.get('updates')),version='compat' if x.get('compat') else 'auto')
        if x.get('shortcut'):
            try:shortcut()
            except Exception:self.warn('No desktop shortcut was created. Reopen BYOB from '+str(launch_path()))
        if self.config['updates'] and x.get('closedChecks'):
            try:schedule(True);self.config['closedChecks']=True
            except Exception:self.warn('Daily checks will run while BYOB is open.')
        self.phase='starting'
        with self.lock:
            self.queue('engine',compat=x.get('compat'));self.queue('lite');self.persist()
    def control(self,x):
        k=x['id'];action=x['action']
        require(k in CATALOG,'Unknown component.')
        if action in ('install','check','rollback','repair'):
            if action=='check':require(k in self.installed,'Install this first.')
            if action=='rollback':require(k in self.previous,'No restore point.')
            if action=='repair':require(k in self.installed and k!='python','Install this component first.')
            return self.queue(k,action,compat=x.get('compat'))
        if action=='remove':
            require(k not in ('python','lite','engine') and k in self.installed,'This is required for local chat.')
            require(not any(k in DEPS.get(a,[]) for a in self.installed),'Remove the feature that uses this file first.')
            return self.queue(k,'remove')
        with self.lock:
            job=self.jobs.get(k)
            require(job,'This task has already finished.')
            if action=='pause':
                if job['state']=='active':job['pause']=True;job['detail']='Pausing safely'
                elif job['state']=='queued':job['state']='paused'
            elif action in ('resume','remote') and job['state'] in ('paused','error'):
                if action=='remote':
                    require(job.get('importIssue'),'This file is not waiting for a local copy.')
                    job['remoteFor']=job['importIssue']
                job.pop('importIssue',None)
                self.jobs.pop(k);self.jobs[k]=job
                job.update(state='queued',detail='Resuming',pause=False,rate=0)
            elif action=='alternative' and job['state']=='error':
                require(job.get('alternative') and k in ('qmd','hermes','voice') and job['action']=='install','No compatible alternative to try.')
                parent=job['targets'][k]
                job.update(state='queued',pause=False,detail='Looking for a different compatible release',targets={},earlier=parent,prepared={},alternative=False,rate=0)
            elif action=='dismiss' and job['state']!='active':
                self.jobs.pop(k)
                for saved in job.get('prepared',{}).values():self.clean_component(saved)
            self.persist()
    def verify_all(self):
        with self.lock:
            require(self.done and not self.jobs,'Finish or dismiss pending downloads before checking the installation.')
            self.lastAudit=''
            for k in ORDER:
                if k in self.installed:self.queue(k,'check')
    def start_scan(self,manual=False):
        with self.lock:
            if self.checking:return
            self.checking=True
            db=deepcopy(dict(installed=self.installed))
        def worker():
            try:check_for_updates(db,manual,self.stopping.is_set)
            except InterruptedError:pass
            except Exception:self.warn('Could not refresh releases. Local chat is still available.')
            finally:self.checking=False
        threading.Thread(target=worker,daemon=True).start()
    def daily_loop(self):
        while not self.stopping.wait(20):
            if self.done and self.config['updates'] and load_json(UPDATES,{}).get('day')!=datekey():self.start_scan()
    def upgrades(self,x):
        u=load_json(UPDATES,{})
        require(x['stamp']==u.get('signature'),'Refresh this page to see the latest updates.')
        with self.lock:
            for k in x['ids']:
                if k=='gateway' or k not in u['items'] or k not in self.installed:continue
                if k in ('cuda','vision') and ({'cuda':'engine','vision':'lite'}[k] in x['ids']):continue
                targets={k:u['items'][k]['spec']}
                pair={'engine':'cuda','lite':'vision'}.get(k)
                if pair and pair in u['items']:targets[pair]=u['items'][pair]['spec']
                self.queue(k,'upgrade',targets)
    def notice(self,x):
        with self.lock:
            u=load_json(UPDATES,{})
            if u and x.get('stamp')==u.get('signature'):
                u.update(shownDay=datekey(),shown=u['signature']);save(UPDATES,u)
    def index(self,p):
        require('qmd' in self.info,'Install QMD first.')
        old=self.config['notePath']
        if p:
            path=Path(p).expanduser().resolve()
            require(path.is_dir() and path!=Path.home() and path.parent!=path and not path.is_relative_to(ROOT),'Choose a specific folder outside the app.')
            p=str(path)
        if p!=old:
            self.config['notes']=False
            if old:
                # Do not let results from a previous collection leak into a different one.
                cache=ROOT/'cache/qmd'
                if cache.exists() and not cache.is_symlink():shutil.rmtree(cache)
        self.config['notePath']=p;self.features['notes']=False;self.configure();self.persist()
        if not p:return
        self.say('Indexing the selected Markdown folder');self.stopall()
        self.qmd(['update']);self.qmd(['embed']);self.features['notes']=self.config['notes']=True;self.persist()
    def preferences(self,x):
        enabled=bool(x.get('updates',self.config['updates']))
        bg=enabled and bool(x.get('closedChecks',self.config['closedChecks']))
        if bg!=self.config['closedChecks']:
            try:schedule(bg);self.config['closedChecks']=bg
            except Exception:raise ValueError('The system could not change background checks. Try while-open checks instead.')
        if x.get('shortcut'):shortcut()
        if x.get('version') in ('auto','cpu'):
            self.config['version']=x['version'];self.stopall();self.failed.clear();self.refresh()
        if x.get('finish'):require(self.done,'Wait for the first local response.')
        return super().preferences(x)
    def launch_check(self):
        require('lite' in self.paths and self.engines,'The starter files are incomplete.')
        self.say('Testing your first local reply')
        self.complete('lite',[{'role':'user','content':'Reply with just OK.'}],96)
        self.done=True;self.phase='chat' if self.config['onboard'] else 'onboard'
        self.say('Ready');self.last_error=''
    def guide(self,q):
        require(self.done,'The local guide is still starting.')
        p='You are the BYOB setup assistant. Give a concise explanation in plain language. This computer has '+str(self.ram)+' GB of RAM. Only starter chat is required. The library downloads optional tools directly from publishers. Never request passwords, commands or elevated access. You can explain but cannot perform actions. Installed: '+', '.join(e['spec']['name'] for e in self.installed.values())
        return self.complete('lite',[{'role':'system','content':p},{'role':'user','content':str(q)[:1500]}],225)


    def clean_component(self,entry):
        if not entry:return
        keep=[Path(path) for item in list(self.installed.values())+list(self.previous.values()) for path in item.get('paths',[])]
        for p in map(Path,entry.get('paths',[])):
            if p not in keep and p.resolve().is_relative_to(self.library.resolve()) and re.fullmatch('[a-f0-9]{64}',p.parent.name):
                p.unlink(missing_ok=True)
                with contextlib.suppress(OSError):p.parent.rmdir()
        if entry.get('directory'):
            d=Path(entry['directory'])
            if d.resolve().is_relative_to((ROOT/'bin').resolve()) and d.exists() and not any(e.get('directory')==str(d) for e in [*self.installed.values(),*self.previous.values()]):
                shutil.rmtree(d,ignore_errors=True)
    def check_entry(self,k,entry):
        require(intact(entry),'A file is missing or has changed. Use Repair.')
        def verify_hash(p,total):
            digest=hashlib.sha256()
            with p.open('rb') as inp:
                while chunk:=inp.read(4*1024*1024):
                    if self.stopping.is_set() or self.jobs.get(k,{}).get('pause'):raise Paused()
                    digest.update(chunk)
                    if self.jobs.get(k,{}).get('action')=='check':
                        with self.lock:
                            self.jobs[k].update(file=p.name,received=inp.tell(),total=total,lastMotion=time.time())
            return digest.hexdigest()
        for f,p in zip(entry['spec']['files'],entry.get('paths',[])):
            require(verify_hash(Path(p),f['bytes'])==f['sha'],'The file has changed. Use Repair to download a verified copy.')
        for name,h in entry.get('checks',{}).items():
            require(filehash(Path(entry[name]))==h,'The program has changed. Repair the installation.')
        if entry.get('inventory'):
            inventory=Path(entry['inventory'])
            require(inventory.is_file() and filehash(inventory)==entry['inventoryHash'],'The installation inventory has changed. Use Repair.')
            base=Path(entry['directory'])
            for item in load_json(inventory,{}).get('files',[]):
                if self.stopping.is_set() or self.jobs.get(k,{}).get('pause'):raise Paused()
                q=safe(base,item['path'])
                require(q.is_file() and q.stat().st_size==item['bytes'] and filehash(q)==item['sha256'],'A program file changed. Use Repair to restore the selected version.')
        if k in ('engine','cuda'):validate_engine(Path(entry['exe']))
        self.lastAudit=entry['spec']['name']+' files verified'
    def test(self,k):
        if k in ('engine','lite','vision','cuda') and 'lite' in self.paths and self.engines:self.launch_check()
        elif k=='judge':
            self.judge('A cup of tea','Is this a drink?')
        elif k in ('hermes','voice'):
            if k=='voice' and 'exe' in self.installed[k]:
                binary=Path(self.installed[k]['exe'])
                command([binary,'--help'],cwd=binary.parent,env=binenv(binary));return
            args=['hermes','--help'] if k=='hermes' else ['voice-test']
            command([sys.executable,'-I','-B',APP/'byob-tools.py',ROOT,*args],env=cleanenv(),cwd=ROOT,timeout=120)
        elif k=='qmd':self.qmd(['status'])
        elif k in TEXT and self.fit(k):
            self.complete(k,[{'role':'user','content':'Reply with just OK.'}],80)
        elif k=='asr' and self.ram>=12:self.load('asr');self.detach('asr')
    def apply(self,tx,k,changes):
        # Weights are immutable. Publish a new pointer only after its health test succeeds.
        with self.busy:
            tx.check()
            prev=self.installed.copy();back=self.previous.copy();was=(self.done,self.phase,deepcopy(self.config))
            self.provisional=prev,back,was[2]
            for name in changes:
                if name in ('engine','cuda'):self.stopall()
                else:self.detach('lite' if name=='vision' else name)
            self.failed.clear()
            try:
                with self.lock:
                    for name,e in changes.items():
                        if e:self.installed[name]=e
                        else:self.installed.pop(name,None)
                        if prev.get(name) and e and prev[name]!=e and intact(prev[name]):self.previous[name]=prev[name]
                        elif not e:self.previous.pop(name,None)
                        if not e and name==self.config.get('preference'):self.config['preference']='automatic'
                        if name in SEARCH or name=='qmd':self.config['notes']=False
                        if name=='qmd' and not e:self.config['notePath']=''
                    self.refresh();self.configure()
                tx.status(detail='Running a local check')
                if changes.get(k):
                    deferred=(k in TEXT and k!='lite' and not self.fit(k)) or (k=='asr' and self.ram<12)
                    self.test(k)
                    tx.check()
                    for name,e in changes.items():
                        if e:
                            e['readiness']='deferred' if name==k and deferred else ('file' if name in SEARCH+['whisper'] else 'checked')
                            e['checked']=int(time.time())
                    if k=='python':save(ROOT/'runtime.json',dict(exe=self.installed[k]['exe']))
                with self.lock:
                    self.provisional=None
                    tx.job['committed']=True
                    self.persist()
                with contextlib.suppress(OSError,ValueError):
                    u=load_json(UPDATES,{})
                    for z in changes:u.get('items',{}).pop(z,None)
                    if u:save(UPDATES,u)
            except Exception:
                self.stopall()
                with self.lock:
                    self.installed,self.previous=prev,back
                    self.provisional=None;tx.job.pop('committed',None)
                    self.done,self.phase,self.config=was
                    self.refresh();self.configure();self.failed.clear();self.persist()
                raise
            for name in changes:
                with contextlib.suppress(OSError):
                    self.clean_component(back.get(name));self.clean_component(prev.get(name))
            self.say('Ready' if self.done else 'Preparing the starter assistant')
    def plan(self,job):
        k=job['id'];action=job['action']
        if job.get('targets'):return job['targets']
        if action=='repair' and not job['compat']:spec=deepcopy(self.installed[k]['spec'])
        elif k=='vision' and self.installed['lite']['spec']['repo']!=BASE['lite']['repo']:
            spec=deepcopy(self.installed['lite']['spec'].get('vision_adapter'))
            require(spec,'The publisher did not supply a matching vision adapter.')
        elif job.get('earlier'):
            parent=job['earlier']
            if k=='hermes':
                choices=hermes_choices(items(HERMES),parent['version'])
                if not choices:raise Unsupported('No earlier stable Hermes build is available. Keep using local chat.')
                spec=get_hermes(choices[0]);spec['compatibility']=True
            elif k=='qmd':spec=qmd_spec(installed=parent,older=True)
            else:spec=bindings()
        else:spec=resolve(k,self.installed,job['compat'])
        with self.lock:
            job['targets']={k:spec};self.persist()
        return job['targets']
    def prepared(self,tx,name,spec,staged):
        j=tx.job
        ready=j.get('prepared',{}).get(name)
        if ready and key(ready['spec'])==key(spec) and intact(ready):
            tx.status(detail='Checking saved preparation')
            try:self.check_entry(name,ready)
            except (ValueError,FileNotFoundError) as e:
                # Retain the rejected staging directory, but do not retry it indefinitely.
                with self.lock:
                    j['prepared'].pop(name,None)
                    j['recovery']=ready.get('directory','')
                    self.persist()
                raise ValueError('A prepared file changed. Retry to rebuild it from the saved plan.') from e
            return ready
        require(name in CATALOG and spec['kind']==CATALOG[name]['kind'],'Unexpected component type.')
        if spec['kind']=='model':
            require(all(re.fullmatch('[a-f0-9]{64}',f['sha']) and type(f['bytes']) is int and f['bytes']>0 and f['file'].lower().endswith(('.gguf','.bin')) for f in spec['files']),'Invalid model metadata.')
        entry=build(tx,name,spec,self.installed|staged)
        if spec['kind']=='software':
            if 'directory' in entry:
                tx.status(detail='Recording installed files')
                base=Path(entry['directory']);files=[]
                inventory=base/'byob-inventory.json'
                for path in sorted(base.rglob('*')):
                    if path==inventory or not path.is_file() or '__pycache__' in path.parts or path.suffix=='.pyc':continue
                    if not path.resolve().is_relative_to(base.resolve()):raise ValueError('Unexpected external file in package.')
                    files.append(dict(path=path.relative_to(base).as_posix(),bytes=path.stat().st_size,sha256=filehash(path)))
                save(inventory,dict(files=files,version=spec['version'],platform=PLAT))
                entry.update(inventory=str(inventory),inventoryHash=filehash(inventory),fileCount=len(files),diskBytes=sum(q['bytes'] for q in files))
            entry['checks']={z:filehash(Path(entry[z])) for z in ('exe','node','cli','addon','lock') if z in entry}
            with self.lock:
                j.setdefault('prepared',{})[name]=entry
                self.persist()
        return entry
    def perform(self,job):
        tx=Transfer(self,job);k=job['id'];action=job['action']
        if action=='check':
            tx.status(detail='Verifying files')
            try:self.check_entry(k,self.installed[k])
            except (ValueError,FileNotFoundError):
                with self.busy:
                    self.stopall()
                    with self.lock:
                        self.installed[k]['failedVerification']=True
                        self.refresh();self.configure()
                        if k in ('lite','engine'):
                            self.done=False;self.phase='starting'
                            self.last_error='A required file failed verification. Choose Repair below.'
                        self.persist()
                raise
            tx.check()
            with self.busy:
                tx.status(detail='Checking local operation',rate=0,total=0,received=0)
                if k in ('hermes','voice','qmd'):
                    actual=load_json(ROOT/'tools.json',{})
                    require(k in self.info and actual.get(k)==self.info[k],'An associated tool or model is missing. Use Repair.')
                if k=='hermes':
                    bridge=load_json(ROOT/'bridge.json',{})
                    require(bridge.get('token')==BRIDGE and bridge.get('endpoint')=='http://127.0.0.1:'+str(self.http.server_port)+'/v1','The local Hermes connection needs repair.')
                if k=='qmd':
                    from resolution import sqlite_test
                    e=self.installed[k]
                    sqlite_test(Path(e['node']),Path(e['directory']),cleanenv())
                if k in TEXT and not self.fit(k):
                    raise ValueError('Close unused applications and retry this model check.')
                self.test(k)
                if k not in SEARCH+['whisper'] and not (k=='asr' and self.ram<12):
                    self.installed[k]['readiness']='checked'
                self.installed[k]['checked']=int(time.time())
            self.lastAudit=self.installed[k]['spec']['name']+' checked successfully'
            return
        if action=='remove':
            require(not any(k in DEPS.get(a,[]) for a in self.installed),'Remove dependent features first.')
            self.apply(tx,k,{k:None});return
        if action=='rollback':
            restore={k:self.previous[k]}
            pair={'lite':'vision','engine':'cuda'}.get(k)
            if pair in self.installed and pair in self.previous:restore[pair]=self.previous[pair]
            result=self.installed|restore
            if 'vision' in result:require(result['vision']['spec']['repo']==result['lite']['spec']['repo'],'Restore the matching starter release or remove vision first.')
            if 'cuda' in result:require(result['cuda']['spec']['version']==result['engine']['spec']['version'],'Restore the matching engine release or remove acceleration first.')
            for a,e in restore.items():self.check_entry(a,e)
            self.apply(tx,k,restore);return
        if action=='install' and k in self.installed and intact(self.installed[k]) and not job['compat']:return
        targets=self.plan(job);staged={}
        for dep in DEPS.get(k,[]):
            if dep in self.installed and intact(self.installed[dep]):continue
            require(k in ('voice','qmd') and self.jobs.get(dep,{}).get('state') not in ('paused','error'),'First finish installing '+CATALOG[dep]['name']+'.')
            with self.lock:
                if dep not in targets:targets[dep]=deepcopy(CATALOG[dep]);self.persist()
        # Check all model files in a request together, including multi-file models
        # and search dependencies, before spending bandwidth on any of them.
        requested=[s for name,s in targets.items() if not (name!=k and action=='install' and name in self.installed and intact(self.installed[name]))]
        if any(s['kind']=='model' for s in requested):
            if self.library==ROOT/'models':self.library.mkdir(exist_ok=True)
            require(self.library.is_dir(),'Reconnect your model drive and retry. Your saved files are unchanged.')
            needed=model_space(self.library,requested)
            tx.status(detail='Checking model storage',storageNeeded=needed)
            if needed:free_check(self.library,needed)
        # Prepare and test the native program before downloading optional weights.
        for name,spec in targets.items():
            tx.check()
            tx.status(current=spec['name'],release=spec['version'],compatibility=bool(spec.get('compatibility')))
            if name!=k and action=='install' and name in self.installed and intact(self.installed[name]):continue
            try:e=self.prepared(tx,name,spec,staged)
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as ex:
                if name=='engine' and action=='install' and spec['version']!=cpu()['version']:
                    tx.status(detail='Trying compatibility mode')
                    with self.lock:
                        targets[name]=cpu()|dict(compatibility=True);self.persist()
                    e=self.prepared(tx,name,targets[name],staged)
                elif name=='voice' and spec.get('variant')=='cli':raise Unsupported('The voice engine could not start on '+PLAT+'. Try the alternative build or Qwen3-ASR.') from ex
                else:raise
            staged[name]=e
        tx.status(detail='Waiting for the current conversation',rate=0,total=0,received=0)
        self.apply(tx,k,staged)
        # Reclaim only specific verified runtime archives after activation. Recovery
        # folders, partial files, source locks and all other jobs stay untouched.
        for entry in staged.values():
            if entry['spec']['kind']!='software':continue
            for f in entry['spec']['files']:
                with contextlib.suppress(Exception):
                    d=self.cache/f.get('cacheKey',tag(f))
                    if not d.is_dir() or d.is_symlink() or d.resolve().parent!=self.cache.resolve():continue
                    obj=pathfile(d,f);rec=d/(obj.name+'.verified.json')
                    if not obj.is_symlink() and load_json(rec,{}).get('sha256')==f['sha'] and obj.stat().st_size==f['bytes']:
                        obj.unlink()
    def job_view(self,j):
        out={k:v for k,v in j.items() if k not in ('targets','prepared','earlier','attempts','lastMotion','started','remoteFor','importIssue')}
        if j.get('importIssue'):out['importIssue']=True
        if j.get('state')=='active':
            out['elapsed']=max(0,int(time.time()-j.get('started',time.time())))
            quiet=int(time.time()-j.get('lastMotion',time.time()))
            if j['detail']=='Downloading' and quiet>=15:out.update(stall=quiet,rate=0)
        return out
    def condition(self,catalog):
        needed=('python','engine','lite')
        if not self.config.get('begun'):return 'checking'
        if not self.done:
            if self.last_error or any(self.jobs.get(k,{}).get('state')=='error' for k in needed):return 'failed'
            return 'preparing'
        if any(not catalog[k]['status'] or (self.jobs.get(k,{}).get('action')=='check' and self.jobs[k]['state']=='error') for k in needed):return 'failed'
        if any(a['state']=='error' for a in self.jobs.values()) or any(s['damaged'] for s in catalog.values()):return 'limited'
        if self.jobs:return 'pending'
        if any(k in self.installed and not self.features.get(k) for k in ('qmd','voice','hermes')):return 'limited'
        if any(v.get('readiness')=='deferred' for v in self.installed.values()):return 'limited'
        if self.config.get('notePath') and 'qmd' in self.installed and not self.config.get('notes'):return 'limited'
        return 'complete' if self.config['onboard'] else 'onboard'
    def loop(self):
        if self.config['begun']:
            try:
                self.configure()
                if 'lite' in self.paths and self.engines:
                    with self.busy:self.launch_check()
                else:
                    for k in ['engine','lite']:
                        if k not in self.jobs and (k not in self.installed or not intact(self.installed[k])):self.queue(k)
            except Exception as e:self.last_error=error_text(e)
        while not self.stopping.is_set():
            with self.lock:
                job=next((j for j in self.jobs.values() if j['state']=='queued' and (self.done or j['id'] in ('lite','engine'))),None)
                if job:job.update(state='active',detail='Checking publisher',started=time.time(),lastMotion=time.time(),alternative=False)
            if not job:self.stopping.wait(.35);continue
            try:
                self.perform(job)
                with self.lock:
                    self.jobs.pop(job['id'],None)
                    if job['action']=='check':self.say(self.lastAudit)
            except Paused:
                with self.lock:job.update(state='paused',detail='Paused',rate=0,pause=False)
            except Exception as e:
                with contextlib.suppress(OSError):self.logissue(job['id']+': '+error_text(e))
                target=job.get('targets',{}).get(job['id'])
                alt=bool(job['action']=='install' and isinstance(e,Unsupported) and target and (job['id'] in ('qmd','hermes') or (job['id']=='voice' and target.get('variant')=='cli')))
                with self.lock:job.update(state='error',detail=error_text(e),rate=0,pause=False,alternative=alt)
            finally:
                try:self.persist()
                except OSError:self.warn('Settings could not be saved. Check the available disk space, then retry.')
    def shutdown(self):
        self.closed=True;self.stopping.set()
        self.stopall()
        if self.worker:self.worker.join(timeout=3)
        if self.config.get('begun'):
            with contextlib.suppress(OSError):self.persist()
        (self.root/'bridge.json').unlink(missing_ok=True)


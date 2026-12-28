"""Publisher metadata, resumable verified transfers and private storage."""
import base64,hashlib,json,os,re,shutil,time,urllib.request,urllib.error,http.client,threading
from pathlib import Path
from urllib.parse import urlsplit,quote
from core import ROOT,GB,require,filehash

PUBLISHERS=('github.com','githubusercontent.com','huggingface.co','hf.co','nodejs.org','npmjs.org','pypi.org','pythonhosted.org','ubuntu.com','download.visualstudio.microsoft.com','download.microsoft.com','blob.core.windows.net')
def allowed(url):
    u=urlsplit(url)
    return u.scheme=='https' and u.port in (443,None) and '@' not in u.netloc and not u.fragment and any(u.hostname==name or (u.hostname or '').endswith('.'+name) for name in PUBLISHERS)
class TrustedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        require(allowed(newurl),'Unexpected download host. Check the publisher link.')
        return super().redirect_request(req,fp,code,msg,headers,newurl)
opener=urllib.request.build_opener(TrustedRedirect())
def fetch(url,start=0,timeout=32,method='GET'):
    require(allowed(url),'Unknown publisher address.')
    headers={'Accept-Encoding':'identity','User-Agent':'BYOB-Digital/1.3.0'}
    if start:headers['Range']='bytes=%d-'%start
    return opener.open(urllib.request.Request(url,method=method,headers=headers),timeout=timeout)
def read(url,as_json=True):
    with fetch(url,timeout=18) as r:
        b=r.read(16*1024*1024+1)
    require(len(b)<=16*1024*1024,'Publisher list too large.')
    return json.loads(b) if as_json else b.decode('utf-8')
def items(repo):
    return read('https://api.github.com/repos/'+repo+'/releases?per_page=15')
def fmeta(url,h='',n=0):
    require(allowed(url),'Unknown publisher.')
    return dict(url=url,sha=h,bytes=int(n),file=urlsplit(url).path.split('/')[-1])
def asset(a):
    d=a.get('digest','') or ''
    require(re.fullmatch('sha256:[0-9a-f]{64}',d),'Publisher checksum missing.')
    return fmeta(a['browser_download_url'],d[7:],a['size'])
def pin(a):return fmeta(a['url'],a['sha256'])
def pathfile(d,f):
    name=f['file']
    require(re.fullmatch(r'[\w+.%()@ -]{1,220}',name) and not name.endswith((' ','.')) and not re.fullmatch(r'(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?',name,re.I),'Invalid file name.')
    return d/name
def tag(f):
    return f.get('sha') or hashlib.sha256(f['url'].encode()).hexdigest()
def fingerprint(f):return (tag(f),f.get('bytes'))
from core import save
from platforms import lockfile
import errno,secrets,contextlib,socket
class Paused(Exception):pass
class IntegrityError(ValueError):pass
class ResumeRejected(ValueError):pass
class SpaceError(ValueError):pass
class ImportUnavailable(ValueError):pass
CHUNK=1024*1024
RESERVE=250_000_000
def storage_error(e):
    return isinstance(e,OSError) and (e.errno in (errno.ENOSPC,getattr(errno,'EDQUOT',-1)) or getattr(e,'winerror',0) in (39,112))
def free_check(d,more):
    need=max(0,more)+RESERVE
    if shutil.disk_usage(d).free<need:
        raise SpaceError(f'Free up space on the destination disk. Allow {need/GB:.2f} GB free to continue. Your saved data is intact.')
def writable_part(p):
    require(not p.is_symlink() and (not p.exists() or (p.is_file() and p.stat().st_nlink==1)),'Unexpected transfer link.')
def identity(f):
    sig=f.get('sha') or f.get('integrity') or f['url']
    return hashlib.sha256(sig.encode()).hexdigest()
def good_source(f):
    s=f.get('sha','')
    return allowed(f['url']) and (bool(re.fullmatch('[a-f0-9]{64}',s)) if s else bool(
        (f['url'].startswith('https://registry.npmjs.org/@tobilu/qmd/') and re.fullmatch('sha512-[a-zA-Z0-9+/]{86}==',f.get('integrity','')))))
def _existing_state(p):
    if not p.is_file():return {}
    try:
        if p.stat().st_size>65536:return {'invalid':True}
        s=json.loads(p.read_text('utf8'))
        if isinstance(s,dict) and type(s.get('total',0)) is int and s.get('total',0)>=0 and isinstance(s.get('sha256',''),str):return s
    except (UnicodeError,ValueError):pass
    return {'invalid':True}

def model_space(library,specs):
    # Lower bound for this transaction. Every existing file still has to pass its hash check.
    remaining=0;seen=set()
    for spec in specs:
        if spec['kind']!='model':continue
        for f in spec['files']:
            sha=f['sha'];size=f['bytes']
            require(re.fullmatch('[0-9a-f]{64}',sha) and type(size) is int and size>0,'Invalid model plan.')
            dest=pathfile(library/sha,f)
            if dest in seen:continue
            seen.add(dest)
            require(not dest.parent.is_symlink() and not dest.is_symlink(),'Unexpected model folder or link.')
            if dest.is_file() and dest.stat().st_size==size:continue
            part=dest.with_name(dest.name+'.partial')
            saved=0
            if part.is_file() and not part.is_symlink() and part.stat().st_nlink==1:
                meta=_existing_state(part.with_name(part.name+'.json'))
                if not meta or (meta.get('identity')==identity(f) and meta.get('total',0) in (0,size)):
                    saved=part.stat().st_size
            remaining+=size-(saved if saved<=size else 0)
    return remaining

class Transfer:
    def __init__(self,owner,job):
        self.o,self.job=owner,job
        self.rate=0;self.t=time.monotonic();self.n=0
    def status(self,**kw):
        if 'detail' in kw and kw['detail']!=self.job.get('detail'):kw['lastMotion']=time.time()
        with self.o.lock:self.job.update(kw)
    def check(self):
        if self.o.stopping.is_set() or self.job.get('pause'):raise Paused()
    def tick(self,n,total,delta=0):
        self.n+=delta;t=time.monotonic()
        if t-self.t>.5:
            s=self.n/(t-self.t);self.rate=self.rate*.65+s*.35 if self.rate else s
            if s>0 and self.job.get('detail')=='Downloading':self.o.speed=self.rate
            self.t=t;self.n=0
        self.status(received=n,total=total,rate=self.rate,lastMotion=time.time())
    def file(self,f,d,existing=None):
        self.check();dest=pathfile(d,f)
        require(good_source(f),'A trusted publisher and a valid integrity check are required.')
        d.mkdir(exist_ok=True,parents=True)
        require(not d.is_symlink() and (d.resolve().is_relative_to(self.o.cache.resolve()) or d.resolve().is_relative_to(self.o.library.resolve())),'Unexpected storage folder.')
        lock=dest.with_name('.'+dest.name+'.lock');writable_part(lock)
        h=lockfile(lock)
        require(h,'This file is already being prepared. Retry after it finishes.')
        with h:
            try:return self._file(f,d,existing,dest)
            except OSError as e:
                if storage_error(e):raise SpaceError('The disk is full. Free some space and retry. Saved bytes will be reused.') from e
                raise
    def _file(self,f,d,existing,dest):
        require(not dest.is_symlink() and (not dest.exists() or dest.is_file()),'Unexpected file link.')
        partial=d/(f['file']+'.partial')
        journal=d/(partial.name+'.json');receipt=d/(dest.name+'.verified.json')
        for p in (partial,journal,receipt):writable_part(p)
        size=f.get('bytes') or 0;expected=f.get('sha','');initial_key=identity(f)
        self.status(file=f['file'],url=f['url'],total=size,received=0,rate=0,detail='Checking files',attempt=1,lastMotion=time.time(),importIssue=False)
        self.rate=self.n=0;self.t=time.monotonic()
        last=_existing_state(journal)
        def bytes_here():return partial.stat().st_size if partial.is_file() else 0
        def record(phase,strict=True):
            rec={'source':f['url'],'identity':initial_key,'file':dest.name,'total':size,'received':bytes_here(),'sha256':expected,'integrity':f.get('integrity',''),'state':phase,'time':int(time.time())}
            try:save(journal,rec)
            except OSError:
                if strict:raise
        def preserve(p,side,why):
            if not p.exists() and not side.exists():return
            folder=d/'recovery';require(not folder.is_symlink(),'Unexpected recovery folder.')
            folder.mkdir(exist_ok=True)
            folder=folder/(time.strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(5))
            folder.mkdir()
            if p.exists():p.rename(folder/p.name)
            if side.exists():side.rename(folder/side.name)
            save(folder/'reason.json',dict(reason=why,url=f['url'],expected_sha256=expected))
            self.status(recovery=str(folder))
        def verified(p):
            if not p.is_file() or not p.stat().st_size or (size and p.stat().st_size!=size):return ''
            sha=hashlib.sha256();sri=hashlib.sha512() if f.get('integrity') else None
            self.status(received=0,rate=0);last_tick=time.monotonic()
            with p.open('rb') as r:
                while b:=r.read(4*CHUNK):
                    self.check();sha.update(b)
                    if sri:sri.update(b)
                    if time.monotonic()-last_tick>=.25:
                        last_tick=time.monotonic();self.status(received=r.tell(),lastMotion=time.time())
            result=sha.hexdigest()
            if expected and result!=expected:return ''
            if sri and 'sha512-'+base64.b64encode(sri.digest()).decode()!=f['integrity']:return ''
            return result
        def finish(digest):
            f.update(sha=digest,bytes=dest.stat().st_size)
            save(receipt,dict(sha256=digest,bytes=f['bytes'],url=f['url'],verified=int(time.time()),integrity=f.get('integrity','')))
            self.status(received=f['bytes'],total=f['bytes'],rate=0,lastMotion=time.time());return dest
        if dest.is_file():
            old=_existing_state(receipt)
            if not expected and old.get('url')==f['url'] and re.fullmatch('[a-f0-9]{64}',old.get('sha256','')):expected=old['sha256']
            if expected or f.get('integrity'):
                h=verified(dest)
                if h:return finish(h)
        if last and (last.get('identity')!=initial_key or (last.get('total') and size and size!=last['total'])):
            preserve(partial,journal,'Different source or manifest')
        elif not size and last.get('total') and 0<last['total']<=4*GB:size=last['total']
        if size and bytes_here()>size:preserve(partial,journal,'Partial file is larger than the verified release')
        prefer_local=expected and size and self.job.get('remoteFor')!=expected
        pending=last.get('identity')==initial_key and last.get('state') in ('copying','copy paused','copied')
        if prefer_local and bytes_here()<size and (existing or pending):
            def unavailable(message):
                self.status(importIssue=expected,rate=0)
                raise ImportUnavailable(message+' Retry with your original folder or choose Download instead.')
            if not existing or existing==dest or not existing.is_file():unavailable('The original file is unavailable.')
            self.status(detail='Verifying local copy')
            try:
                if not verified(existing):unavailable('The local file does not match this release.')
            except OSError:unavailable('Could not read the original file.')
            n=bytes_here()
            if n:
                self.status(detail='Matching saved bytes',received=0)
                with partial.open('rb') as prev,existing.open('rb') as src:
                    matched=True
                    while b:=prev.read(4*CHUNK):
                        self.check()
                        if b!=src.read(len(b)):matched=False;break
                        self.status(received=prev.tell(),lastMotion=time.time())
                if not matched:
                    free_check(d,size);preserve(partial,journal,'Saved bytes differ from the verified local file');n=0
            free_check(d,size-n)
            self.status(detail='Copying verified local file',received=n)
            self.rate=self.n=0;self.t=checkpoint=time.monotonic()
            record('copying')
            try:
                with existing.open('rb') as src,partial.open('ab') as out:
                    require(out.tell()==n,'The saved copy changed. Retry to recheck it.')
                    src.seek(n)
                    while n<size:
                        self.check();b=src.read(min(size-n,CHUNK))
                        if not b:unavailable('The original file changed during the copy.')
                        out.write(b);n+=len(b);self.tick(n,size,len(b))
                        if time.monotonic()-checkpoint>3:
                            out.flush();record('copying');checkpoint=time.monotonic()
                    out.flush();os.fsync(out.fileno())
            finally:record('copied' if bytes_here()==size else 'copy paused',False)
        for attempt in range(1,7):
            self.check();n=bytes_here()
            if size and n==size:break
            free_check(d,size-n);self.status(detail='Downloading',attempt=attempt,received=n,lastMotion=time.time(),rate=0)
            record('fetching');self.rate=0;self.n=0;self.t=time.monotonic()
            try:
                with fetch(f['url'],n) as r:
                    length=int(r.headers.get('Content-Length') or 0)
                    require(length>=0,'The source sent an invalid object length.')
                    if r.status==206:
                        m=re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',r.headers.get('Content-Range',''))
                        if not m or int(m[1])!=n or not n<=int(m[2])<int(m[3]) or (length and length!=int(m[2])-n+1):
                            raise ResumeRejected('The publisher sent a different range. Your saved bytes were kept. Retry later.')
                        if size and int(m[3])!=size:raise IntegrityError('The publisher changed this file. Check for updates.')
                        size=int(m[3]);end=int(m[2])+1
                    else:
                        require(r.status==200,'Unexpected file response.')
                        if size and length and size!=length:raise IntegrityError('The publisher changed this file. Check for updates.')
                        size=size or length;end=size
                        if n:
                            free_check(d,size);preserve(partial,journal,'Publisher restarted the transfer instead of resuming')
                            n=0;self.status(detail='Downloading',restart='This source requires a fresh transfer. Your earlier data is saved.')
                    if not f.get('bytes'):require(size<=4*GB,'Unexpected package size.')
                    free_check(d,size-n);record('downloading');self.tick(n,size)
                    checkpoint=time.monotonic()
                    with partial.open('ab') as out:
                        require(out.tell()==n,'The saved transfer changed. Retry to recheck it.')
                        while True:
                            self.check();b=r.read(CHUNK)
                            if not b:break
                            self.check()
                            if n+len(b)>(end or size or 4*GB):raise IntegrityError('Unexpected download size. The original transfer was preserved.')
                            out.write(b);n+=len(b);self.tick(n,size,len(b))
                            if time.monotonic()-checkpoint>3:
                                out.flush();record('downloading');checkpoint=time.monotonic()
                        out.flush();os.fsync(out.fileno())
                    if not n or (size and size!=n):raise http.client.IncompleteRead(b'',size-n)
                    size=n;break
            except (urllib.error.URLError,OSError,http.client.HTTPException) as ex:
                if storage_error(ex) or isinstance(ex,(PermissionError,FileNotFoundError,IsADirectoryError)):raise
                if isinstance(ex,urllib.error.HTTPError):
                    if ex.code==416 and n:
                        match=re.fullmatch(r'bytes \*/(\d+)',(ex.headers or {}).get('Content-Range',''))
                        if match and int(match[1])==n and (not size or n==size) and (expected or f.get('integrity')):
                            size=n;break
                        free_check(d,size);preserve(partial,journal,'Publisher declined the byte range')
                        self.status(restart='The source declined resume. Your earlier data is saved.');continue
                    if ex.code in (401,403,404,410):raise ValueError('The publisher could not provide this file. Check the source or try a later release.') from ex
                if attempt==6:raise ValueError('The transfer stopped after six attempts. Check your connection and retry to resume.') from ex
                self.status(detail='Reconnecting',rate=0)
                for _ in range(min(150,10*2**(attempt-1))):
                    self.check();time.sleep(.1)
            finally:
                if partial.exists():record('saved',False)
        self.check();self.status(detail='Verifying integrity',received=bytes_here(),total=size,rate=0)
        require(partial.exists() and size and bytes_here()==size,'Incomplete download. Retry to continue.')
        record('verifying');h=verified(partial)
        if not h:
            record('checksum failed');preserve(partial,journal,'Checksum did not match the selected release')
            if prefer_local and existing:
                self.status(importIssue=expected)
                raise ImportUnavailable('The saved copy failed verification. The original file is unchanged. Retry or choose Download instead.')
            raise IntegrityError('Checksum mismatch. The file was set aside and will not run. Retry for a verified copy.')
        self.check()
        if dest.exists():preserve(dest,receipt,'Existing file did not pass verification')
        partial.replace(dest);result=finish(h);journal.unlink(missing_ok=True)
        return result
    def archive(self,f):
        archivekey=f.setdefault('cacheKey',tag(f))
        require(re.fullmatch('[0-9a-f]{64}',archivekey),'Unsupported archive key.')
        return self.file(f,self.o.cache/archivekey)

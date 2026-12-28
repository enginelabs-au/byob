import sys,unittest,tempfile,threading,io,zipfile,hashlib,types
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path('src/application/app').resolve()))
import network as n,core,catalogue as c,platforms
class Release(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.d=Path(t.name)
    def test_publisher_urls(self):
        for u in ['https://github.com.example.org','https://@github.com','http://github.com','https://evil.example','https://github.com:444']:
            self.assertFalse(n.allowed(u))
    def test_archive(self):
        a=self.d/'bad.zip'
        with zipfile.ZipFile(a,'w') as z:z.writestr('../outside','x')
        with self.assertRaises(ValueError):core.extract(a,self.d/'tmp')
        self.assertFalse((self.d/'outside').exists())
    def test_names(self):
        for name in ['..','../bad','NUL','a:b','CON.txt','x.','x ','a/b','a\\b']:
            with self.assertRaises(ValueError):n.pathfile(self.d,dict(file=name))
    def test_linux_floor(self):
        with patch.multiple(platforms,ARCH='arm64',OS='linux'),patch.object(platforms.platform,'libc_ver',return_value=('glibc','2.36')):
            self.assertIn('Debian 13',platforms.audit())
    def test_offline_baseline(self):
        with patch.object(c,'items',side_effect=AssertionError):
            self.assertEqual(c.resolve('engine',{}),c.cpu())
class Transfer(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.d=Path(t.name)
        self.tx=n.Transfer(types.SimpleNamespace(cache=self.d,library=self.d,stopping=threading.Event(),lock=threading.Lock()),{})
        self.f=n.fmeta('https://github.com/example/file',hashlib.sha256(b'hello').hexdigest(),5)
        self.partial=self.d/'file.partial'
    def fetch(self,b=b'hello',status=200,range_=''):
        res=io.BytesIO(b);res.status=status;res.headers={'Content-Length':str(len(b)),'Content-Range':range_}
        with patch.object(n,'fetch',return_value=res):return self.tx.file(self.f,self.d)
    def test_pause(self):
        self.tx.job['pause']=True
        with self.assertRaises(n.Paused):self.fetch()
    def test_resume(self):
        self.partial.write_bytes(b'he')
        self.assertEqual(self.fetch(b'llo',206,'bytes 2-4/5').read_bytes(),b'hello')
    def test_wrong_range(self):
        self.partial.write_bytes(b'he')
        with self.assertRaises(n.ResumeRejected):self.fetch(b'llo',206,'bytes 1-3/5')
        self.assertEqual(self.partial.read_bytes(),b'he')
    def test_rejected_resume(self):
        self.partial.write_bytes(b'he');self.fetch()
        self.assertEqual(next(self.d.glob('recovery/*/file.partial')).read_bytes(),b'he')
    def test_corruption(self):
        with self.assertRaises(n.IntegrityError):self.fetch(b'xxxxx')
        self.assertEqual(next(self.d.glob('recovery/*/file.partial')).read_bytes(),b'xxxxx')
    def test_space(self):
        with patch.object(n.shutil,'disk_usage',return_value=types.SimpleNamespace(free=0)),self.assertRaises(n.SpaceError):self.fetch()
    def test_symlink(self):
        self.partial.symlink_to(self.d/'other')
        with self.assertRaises(ValueError):self.fetch()
    def test_reuse(self):
        original=self.d/'prior';original.write_bytes(b'hello')
        with patch.object(n,'fetch',side_effect=AssertionError):
            self.assertEqual(self.tx.file(self.f,self.d,original).read_bytes(),b'hello')
            self.assertEqual(self.tx.file(self.f,self.d).read_bytes(),original.read_bytes())
    def test_interruption(self):
        class Broken(io.BytesIO):
            def read(self,*a):
                if self.tell():raise OSError('drop')
                return super().read(2)
        one=Broken(b'hello');one.status=200;one.headers={'Content-Length':'5'}
        two=io.BytesIO(b'llo');two.status=206;two.headers={'Content-Length':'3','Content-Range':'bytes 2-4/5'}
        with patch.object(n,'fetch',side_effect=[one,two]),patch.object(n.time,'sleep'):
            self.assertEqual(self.tx.file(self.f,self.d).read_bytes(),b'hello')

class SourceDelivery(unittest.TestCase):
    def test_metadata_isolation(self):
        self.assertFalse(n.good_source({'url':'https://codeload.github.com/NousResearch/hermes-agent/tar.gz/'+'0'*40}))
        self.assertFalse(n.good_source({'url':'https://github.com/foo','sha':'0'*63}))
    def test_wheel_lock(self):
        import resolution
        with tempfile.TemporaryDirectory() as td:
            lock=Path(td)/'lock'
            lock.write_text('example==1.0 --hash=sha256:'+'a'*64)
            self.assertEqual(resolution.verify_py_lock(lock),1)
            for invalid in ('example','example==1.0','example @ https://example.org/archive.zip','--index-url https://example.org'):
                lock.write_text(invalid)
                with self.assertRaises(ValueError):resolution.verify_py_lock(lock)

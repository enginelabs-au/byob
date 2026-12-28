import argparse,base64,hashlib,html,io,json,os,platform,plistlib,re,shutil,subprocess,sys,zipfile
from pathlib import Path
from urllib.parse import urlsplit
EXT={'mac':'pkg','windows':'exe','deb':'deb','rpm':'rpm'}
EXPECTED={'mac':b'xar!', 'windows':b'MZ', 'deb':b'!<arch>\n', 'rpm':bytes.fromhex('edabeedb')}
def check(condition,reason):
    if not condition:raise ValueError(reason)
def sha(b):return hashlib.sha256(b).hexdigest()
def b64(b):return base64.b64encode(b).decode()
def run(*args,cwd=None,capture=False):
    res=subprocess.run([str(a) for a in args],cwd=cwd,check=True,stdout=subprocess.PIPE if capture else None)
    return res.stdout.decode('utf8','replace') if capture else ''
def write(file,data,mode=0o644):
    file.parent.mkdir(parents=True,exist_ok=True)
    with file.open('xb') as stream:stream.write(data if isinstance(data,bytes) else data.encode('utf8'))
    file.chmod(mode)
def stage(root,target,url,data,payload):
    family='linux' if target in ('deb','rpm') else target
    launch={'mac':'byob-mac.sh','windows':'byob-windows.cmd','linux':'byob-linux.sh'}[family]
    code=data['bin'][family].replace('Extract the entire ZIP and check your connection and free space.','Check the internet connection and available disk space.')
    if family=='mac':write(root/'BYOB.icns',base64.b64decode(data['packaging']['BYOB.icns']))
    if family=='windows':
        for n in ('loader-arm64.dll', 'loader-x64.dll', 'WebView2-LICENSE.txt', 'WebView2-NOTICE.txt'):write(root/'byob-files'/n,base64.b64decode(data['packaging'][n]))
        code=code.replace('pause\r\n','')
    write(root/launch,code,0o755)
    write(root/'byob-files'/'byob.pyz',payload)
    write(root/'byob-files'/'byob-address.txt',url+'\n')
    write(root/'byob-files'/'LICENSE.txt',zipfile.ZipFile(io.BytesIO(payload)).read('app/notices/BYOB.txt'))
    if family=='linux':
        write(root.parent.parent/'share/applications/org.byob.digital.desktop','''[Desktop Entry]
Type=Application
Name=BYOB — Bring Your Own Brain
Comment=Local chat and model library
Exec=/usr/lib/byob-digital/byob-linux.sh
Icon=org.byob.digital
Terminal=false
Categories=Utility;
''')
        write(root.parent.parent/'share/icons/hicolor/scalable/apps/org.byob.digital.svg',base64.b64decode(data['icon'],validate=True).replace(b'<svg ',b'<svg xmlns="http://www.w3.org/2000/svg" ',1))
    return launch

def linux(args,folder,v,data,payload,out):
    check(sys.platform=='linux','Build Linux packages on a Linux runner.')
    fp='0'*40
    check(re.fullmatch(r'[0-9A-F]{40}|[0-9A-F]{64}',fp),'Select the full fingerprint of the release signing key.')
    root=folder/'root'
    stage(root/'usr/lib/byob-digital',args.target,args.url,data,payload)
    for directory in [root,*root.rglob('*')]:
        if directory.is_dir():directory.chmod(0o755)
    if args.target=='deb':
        check(re.fullmatch(r"[\w .'’-]+ <[\w+.-]+@[\w.-]+>",args.maintainer),'Provide the package maintainer and contact email.')
        write(root/'DEBIAN/control',f'''Package: byob-digital
Version: {v}
Architecture: all
Maintainer: {args.maintainer}
Section: utils
Priority: optional
Depends: ca-certificates, curl | wget, tar, gzip, coreutils, xdg-utils, libstdc++6, libgomp1, python3-gi, gir1.2-gtk-3.0, gir1.2-webkit2-4.1
Description: BYOB local AI workspace
 A per-user setup assistant for x86-64 and ARM64 computers with glibc.
''')
        (root/'DEBIAN').chmod(0o755)
        run('dpkg-deb','--root-owner-group','--build',root,out)
        run('dpkg-deb','--info',out)
        run('dpkg-deb','--extract',out,folder/'check')
        for p in (root/'usr').rglob('*'):
            if p.is_file():check((folder/'check'/p.relative_to(root)).read_bytes()==p.read_bytes(),'Debian package content mismatch.')
    else:
        check(not re.search(r'[^A-Za-z0-9_./-]',str(folder)),'Choose a simple RPM working path without spaces.')
        license_id=args.license_id
        check(re.fullmatch(r'[A-Za-z0-9 .()+-]+',license_id),'Use an accurate RPM license identifier.')
        spec=folder/'byob.spec'
        write(spec,f'''Name: byob-digital
Version: {v}
Release: 1
Summary: BYOB local AI workspace
License: {license_id}
BuildArch: noarch
Requires: curl, ca-certificates, bsdtar, gzip, coreutils, xdg-utils, libstdc++, libgomp, python3-gobject, gtk3, webkit2gtk4.1, gobject-introspection
%description
A per-user setup assistant for x86-64 and ARM64 computers with glibc.
%install
mkdir -p "%{{buildroot}}"
cp -a "{root}/usr" "%{{buildroot}}/"
%files
/usr/lib/byob-digital
/usr/share/applications/org.byob.digital.desktop
/usr/share/icons/hicolor/scalable/apps/org.byob.digital.svg
''')
        run('rpmbuild','-bb','--define','_topdir '+str(folder),spec)
        files=list((folder/'RPMS').rglob('*.rpm'));check(len(files)==1,'Expected a single RPM package.')
        shutil.copyfile(files[0],out)
        if getattr(args,'stage_only',False):return
# Appended to the shared staging functions in the source distribution.
def community():
    from types import SimpleNamespace
    v=Path('VERSION').read_text().strip()
    root=Path('src/application')
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        for p in sorted(root.rglob('*')):
            if p.is_file() and p.suffix in {'.py','.json','.js','.css','.html','.webp','.txt'}:
                z.writestr(zipfile.ZipInfo(p.relative_to(root).as_posix()),p.read_bytes(),zipfile.ZIP_DEFLATED,9)
    payload=buf.getvalue()
    code={k:(Path('src')/k).read_bytes().decode().replace('@@SHA@@',sha(payload)) for k in ('mac','windows','linux')}
    data={'bin':code,'icon':b64(Path('src/icon.svg').read_bytes()),'packaging':{'BYOB.icns':b64(Path('packaging/BYOB.icns').read_bytes())}}
    for name in ('loader-arm64.dll', 'loader-x64.dll', 'WebView2-LICENSE.txt', 'WebView2-NOTICE.txt'):data['packaging'][name]=b64((Path('packaging')/name).read_bytes())
    url='https://www.camdouglas.com/byob'
    dest=Path('stage').resolve();dest.mkdir()
    stage(dest/'windows','windows',url,data,payload)
    app=dest/'BYOB.app/Contents'
    stage(app/'Resources','mac',url,data,payload)
    (app/'MacOS').mkdir()
    write(app/'Info.plist',plistlib.dumps(dict(CFBundleName='BYOB',CFBundleIconFile='BYOB.icns',CFBundleExecutable='BYOB',CFBundleIdentifier='org.byob.digital',CFBundlePackageType='APPL',CFBundleVersion=v,CFBundleShortVersionString=v,LSMinimumSystemVersion='11.0',NSMicrophoneUsageDescription='Dictate messages to your local assistant.')))
    if sys.platform=='linux':
        for fmt in ('deb','rpm'):
            folder=dest/fmt;folder.mkdir()
            args=SimpleNamespace(stage_only=True,target=fmt,url=url,maintainer='Campbell John Douglas <support@enginelabs.com.au>',license_id='GPL-3.0-only')
            linux(args,folder,v,data,payload,dest/('byob-linux-'+v+'.'+fmt))
if __name__=='__main__':community()

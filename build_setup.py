import subprocess,tempfile,zipfile,shutil
from pathlib import Path
from PyQt6.QtGui import QImage
from PyQt6.QtCore import Qt
def build():
    import json, hashlib, re
    version = re.search(r"^VERSION = '([0-9.]+)'",Path('updates.py').read_text(encoding='utf8'),re.M)[1]
    assert f'"DisplayVersion","{version}"' in Path('Setup.cs').read_text(encoding='utf8')
    compiler = r'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe'
    with tempfile.TemporaryDirectory() as d:
        signer = Path(d)/'Sign.exe'
        subprocess.run([compiler,'/nologo','/r:System.Security.dll','/define:SIGN','/out:'+str(signer),'Release.cs'],check=True)
        public = Path('release-public-v2.xml')
        key = subprocess.check_output([signer]).strip()
        if not public.exists() or public.read_bytes().strip()!=key:
            raise RuntimeError('Signing key mismatch')

        stamp = Path(d)/'Version.cs'
        stamp.write_text(f'[assembly:System.Reflection.AssemblyVersion("{version}.0")]')
        subprocess.run([compiler,'/nologo','/target:winexe','/resource:release-public-v2.xml,public',
                        '/out:dist/Murteka/app/VerifyRelease.exe','Release.cs',str(stamp)],check=True)
    shutil.make_archive('dist/Murteka-Windows','zip','dist','Murteka')
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)
        ico=path/'icon.ico'
        assert QImage('images/logo.png').scaled(256,256,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation).save(str(ico),'ICO')
        files=path/'files.txt'
        with zipfile.ZipFile('dist/Murteka-Windows.zip') as archive:
            names=[n[8:] for n in archive.namelist() if not n.endswith('/')]
            assert 'Murteka.exe' in names and 'app/main.py' in names
            files.write_text('\n'.join(names+['Uninstall.exe']),encoding='utf8')
        args=[r'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe','/nologo','/target:winexe','/optimize+','/r:System.IO.Compression.dll','/win32icon:'+str(ico),'/resource:'+str(files)+',files']
        remove=path/'Uninstall.exe'
        subprocess.run(args+['/define:REMOVE','/out:'+str(remove),'Setup.cs'],check=True)
        subprocess.run(args+['/resource:'+str(remove)+',remove','/resource:dist/Murteka-Windows.zip,package','/out:dist/MurtekaSetup.exe','Setup.cs'],check=True)
    folder = Path('dist/updates')
    folder.mkdir(exist_ok=True)
    file = folder/f'MurtekaSetup-{version}.exe'
    shutil.copyfile('dist/MurtekaSetup.exe',file)
    from updates import RELEASE_NOTES
    info = dict(version=version,size=file.stat().st_size,sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                notes=RELEASE_NOTES)
    with tempfile.TemporaryDirectory() as d:
        signer = Path(d)/'Sign.exe'
        subprocess.run([compiler,'/nologo','/r:System.Security.dll','/define:SIGN','/out:'+str(signer),'Release.cs'],check=True)
        message = '{version}|{size}|{sha256}'.format(**info)
        info['signature'] = subprocess.check_output([signer,message]).decode().strip()
        subprocess.run(['dist/Murteka/app/VerifyRelease.exe',message,info['signature']],check=True)
    previous = Path('dist/previous/Murteka/app/VerifyRelease.exe')
    subprocess.run([str(previous),message,info['signature'],str(file)],check=True)
    (folder/'latest.json').write_text(json.dumps(info),encoding='utf8')

if __name__=='__main__':build()


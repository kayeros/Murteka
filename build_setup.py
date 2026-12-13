import subprocess,tempfile,zipfile,shutil
from pathlib import Path
from PyQt6.QtGui import QImage
from PyQt6.QtCore import Qt
def build():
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
if __name__=='__main__':build()


import ast, shutil, subprocess, sys, tempfile
from pathlib import Path
from PyQt6.QtGui import QImage
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImageWriter

base=Path(sys.base_prefix)
qt=Path(sys.prefix)/'Lib/site-packages/PyQt6'
out=Path('dist/Murteka')
app=out/'app'
runtime=app/'runtime'
def copy(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(src,dst)
def tree(src,dst):
    shutil.copytree(src,dst,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','site-packages','test','idlelib','tkinter','ensurepip','*.pyc','originals'))
for f in ['pythonw.exe','python3.dll','python314.dll','vcruntime140.dll','vcruntime140_1.dll','LICENSE.txt']:
    copy(base/f,runtime/f)
for d in ['Lib','DLLs']:
    tree(base/d,runtime/d)
(runtime/'python314._pth').write_text('.\nLib\nDLLs\n..\n',encoding='ascii')
for pattern in ['__init__.py','sip*.pyd','QtCore.pyd','QtGui.pyd','QtWidgets.pyd','Qt6/bin/Qt6Core.dll','Qt6/bin/Qt6Widgets.dll','Qt6/bin/Qt6Gui.dll','Qt6/bin/Qt6Svg.dll','Qt6/bin/*140*.dll','Qt6/bin/opengl32sw.dll']:
    for f in qt.glob(pattern):
        copy(f,runtime/f.relative_to(qt.parent))
for d in ['uic','Qt6/plugins/platforms','Qt6/plugins/styles','Qt6/plugins/imageformats','Qt6/plugins/iconengines']:
    tree(qt/d,runtime/'PyQt6'/d)
for d in qt.parent.glob('pyqt6*.dist-info'):
    if (d/'licenses').exists(): tree(d/'licenses',runtime/'licenses'/d.name)
for d in ['fonts','images','sounds']:
    tree(Path(d),app/d)
for pattern in ['*.ui','*.qss','*.py']:
    for f in Path('.').glob(pattern):
        if f.name.startswith('test_') or f.stem in ('server','server_backup','server_mail','wsgi','catalog_transfer','build_windows'):continue
        copy(f,app/f)
m=ast.parse(Path('test_data.py').read_text(encoding='utf8'))
for node in m.body:
    if isinstance(node,ast.Assign) and isinstance(node.value,ast.List):node.value.elts=[]
(app/'test_data.py').write_text(ast.unparse(m),encoding='utf8')
with tempfile.TemporaryDirectory() as tmp:
    ico=Path(tmp)/'logo.ico'
    img=QImage('images/logo.png')
    assert img.scaled(256,256,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation).save(str(ico),'ICO')
    compiler=Path('C:/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe')
    subprocess.run([compiler,'/nologo','/target:winexe','/win32icon:'+str(ico),'/out:'+str(out/'Murteka.exe'),'Murteka.cs'],check=True)

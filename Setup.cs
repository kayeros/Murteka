using System;
using System.IO;
using System.IO.Compression;
using System.Drawing;
using System.Diagnostics;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;
[assembly:AssemblyTitle("Муртека")]
[assembly:AssemblyProduct("Муртека")]
[assembly:AssemblyVersion("1.3.10.0")]

class Wizard : Form {
    const string key = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\Murteka";
    static string installed = Registry.GetValue(@"HKEY_CURRENT_USER\"+key,"InstallLocation",null) as string;
    static string root = installed ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","Murteka");
    static string exe { get {return Path.Combine(root,"Murteka.exe");} }
    static string remove { get {return Path.Combine(root,"Uninstall.exe");} }
    static string link(bool desktop) {
        return Path.Combine(Environment.GetFolderPath(desktop ? Environment.SpecialFolder.DesktopDirectory : Environment.SpecialFolder.Programs),"Муртека.lnk");
    }
    static void shortcut(bool desktop,bool create) {
        string file=link(desktop);
        if (!create && !File.Exists(file)) return;
        dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic item=shell.CreateShortcut(file);
        if (File.Exists(file) && !String.Equals(item.TargetPath,exe,StringComparison.OrdinalIgnoreCase)) {
            if(create) throw new IOException("Ярлык «Муртека» уже занят другой программой.");
            return;
        }
        if(!create){File.Delete(file);return;}
        item.TargetPath=exe; item.WorkingDirectory=root; item.IconLocation=exe+",0"; item.Save();
    }
    static Stream resource(string name) {return Assembly.GetExecutingAssembly().GetManifestResourceStream(name);}
    static void checkClosed(){
        foreach(var p in Process.GetProcessesByName("Murteka"))
            using(p) {try {if(String.Equals(p.MainModule.FileName,exe,StringComparison.OrdinalIgnoreCase))
                throw new IOException("Закройте Муртеку и повторите попытку.");}catch(InvalidOperationException){}}
    }
    static string safe(string dir,string name) {
        string path=Path.GetFullPath(Path.Combine(dir,name));
        if(!path.StartsWith(dir+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase)) throw new IOException("Недопустимый путь.");
        return path;
    }
    static void clearKnown(string dir){
        using(var reader=new StreamReader(resource("files"))){
            string line;
            while((line=reader.ReadLine())!=null){
                string path=safe(dir,line);
                if(File.Exists(path))File.Delete(path);
                for(string d=Path.GetDirectoryName(path);d!=dir && d!=null;d=Path.GetDirectoryName(d)){
                    if(!Directory.Exists(d) || Directory.GetFileSystemEntries(d).Length!=0)break;
                    Directory.Delete(d);
                }
            }
        }
        if(Directory.Exists(dir)&&Directory.GetFileSystemEntries(dir).Length==0)Directory.Delete(dir);
    }
    static void uninstall(){
        checkClosed();
        shortcut(false,false);shortcut(true,false);
        clearKnown(root);
        Registry.CurrentUser.DeleteSubKey(key,false);
        MessageBox.Show("Муртека удалена с компьютера. Данные на сервере сохранены.","Муртека");
    }
    static void extract(string dir,Action<int> progress){
        using(var zip=new ZipArchive(resource("package"),ZipArchiveMode.Read)){
            int i=0;
            foreach(var e in zip.Entries){
                if(!e.FullName.StartsWith("Murteka/"))throw new InvalidDataException();
                if(e.Name.Length==0)continue;
                string path=safe(dir,e.FullName.Substring(8));
                Directory.CreateDirectory(Path.GetDirectoryName(path));
                using(var output=File.Create(path))using(var input=e.Open())input.CopyTo(output);
                if(++i%10==0)progress(i*95/zip.Entries.Count);
            }
        }
        using(var f=File.Create(Path.Combine(dir,"Uninstall.exe")))using(var s=resource("remove"))s.CopyTo(f);
    }
    static void install(bool desktop,bool menu,Action<int> progress){
        checkClosed();
        bool update=Directory.Exists(root);
        if(update && (!File.Exists(remove) || (string)Registry.GetValue(@"HKEY_CURRENT_USER\"+key,"InstallLocation","")!=root))
            throw new IOException("В папке уже есть другие файлы. Установка остановлена.");
        string stage=root+"-"+Guid.NewGuid().ToString("N"),backup=stage+"-old";
        Directory.CreateDirectory(stage);
        try {
            extract(stage,progress);
            checkClosed();
            if(update)Directory.Move(root,backup);
            try {
                Directory.Move(stage,root);
                shortcut(false,menu);shortcut(true,desktop);
                using(var r=Registry.CurrentUser.CreateSubKey(key)){
                    r.SetValue("DisplayName","Муртека");r.SetValue("DisplayVersion","1.3.10");
                    r.SetValue("InstallLocation",root);r.SetValue("DisplayIcon",exe);
                    r.SetValue("UninstallString","\""+remove+"\"");
                    r.SetValue("NoModify",1);r.SetValue("NoRepair",1);r.SetValue("EstimatedSize",104000);
                }
            }catch{
                if(Directory.Exists(root))Directory.Move(root,stage);
                if(update)Directory.Move(backup,root);
                else {shortcut(false,false);shortcut(true,false);Registry.CurrentUser.DeleteSubKey(key,false);}
                throw;
            }
            if(update)clearKnown(backup);
        }finally{if(Directory.Exists(stage))clearKnown(stage);}
    }
    Button go=new Button(); CheckBox option=new CheckBox(); Label title=new Label(),info=new Label();
    ProgressBar bar=new ProgressBar(); bool busy,done;
    Wizard(){
        Text="Установка Муртеки";Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        Font=new Font("Segoe UI",10); BackColor=Color.White; ForeColor=Color.FromArgb(32,55,88);
        AutoScaleMode=AutoScaleMode.Dpi;AutoScaleDimensions=new SizeF(96,96);
        ClientSize=new Size(556,342);FormBorderStyle=FormBorderStyle.FixedDialog;MaximizeBox=false;
        StartPosition=FormStartPosition.CenterScreen;
        var logo=new PictureBox{Image=Icon.ToBitmap(),SizeMode=PictureBoxSizeMode.Zoom};
        logo.SetBounds(30,30,46,46);title.SetBounds(92,30,450,50);title.Font=new Font(Font.FontFamily,20,FontStyle.Bold);
        ClientSize=new Size(604,360);
        var path=new TextBox{Text=root,ReadOnly=true};
        path.SetBounds(34,154,416,32);
        var browse=new Button{Text="Обзор…",Enabled=installed==null};
        browse.SetBounds(460,150,110,34);
        browse.Click+=(sender,ev)=>{
            using(var picker=new FolderBrowserDialog()){
                picker.Description="Выберите папку, в которой будет создана папка Murteka";
                if(picker.ShowDialog(this)!=DialogResult.OK)return;
                var parent=new DirectoryInfo(picker.SelectedPath);
                root=String.Equals(parent.Name,"Murteka",StringComparison.OrdinalIgnoreCase)
                    ? parent.FullName : Path.Combine(parent.FullName,"Murteka");
                path.Text=root;path.SelectionStart=root.Length;path.ScrollToCaret();
            }
        };
        info.SetBounds(34,96,540,54);
        var hint=new Label{Text="Для текущего пользователя  •  Требуется 110 МБ"};
        hint.SetBounds(34,202,530,38);
        option.SetBounds(32,156,520,34);option.Checked=true;option.Text="Создать ярлык на рабочем столе";
        var menu=new CheckBox{Checked=false,Text="Добавить ярлык в меню «Пуск»"};
        menu.SetBounds(32,196,520,34);
        if(installed!=null){option.Checked=File.Exists(link(true));menu.Checked=File.Exists(link(false));}
        bar.SetBounds(34,200,536,12);bar.Visible=false;
        go.SetBounds(390,284,180,44);go.BackColor=Color.FromArgb(34,101,194);
        go.FlatStyle=FlatStyle.Flat;go.ForeColor=Color.White;go.Cursor=Cursors.Hand;
        var back=new Button{Text="Назад"};
        back.SetBounds(258,284,120,44);
        var cancel=new Button{Text="Отмена",DialogResult=DialogResult.Cancel,FlatStyle=FlatStyle.Flat};
        cancel.SetBounds(32,284,114,44);cancel.FlatAppearance.BorderSize=0;
        Controls.AddRange(new Control[]{logo,title,info,path,browse,hint,option,menu,bar,cancel,back,go});
        AcceptButton=go;CancelButton=cancel;
        FormClosing+=(sender,e)=>e.Cancel=busy;
        int step=0;
        Action<int> showPage=n=>{
            step=n;
            path.Visible=browse.Visible=hint.Visible=n==0;
            option.Visible=menu.Visible=back.Visible=n==1;
            title.Text=n==0?"Папка установки":"Создание ярлыков";
            info.Text=n==1?"Выберите, откуда хотите запускать Муртеку.":
                installed==null?"Установщик создаст папку Murteka по указанному пути.\nЧтобы изменить расположение, нажмите «Обзор».":
                "Найдена установленная версия. Для смены папки сначала удалите её через параметры Windows.";
            go.Text=n==0?"Далее":"Установить";
        };
        showPage(0);
        back.Click+=(sender,e)=>showPage(0);
        go.Click+=async (sender,e)=>{
            if(done){if(option.Checked)Process.Start(exe);Close();return;}
            if(step==0){
                if(installed==null && (Directory.Exists(root)||File.Exists(root))){
                    MessageBox.Show("Этот путь уже занят. Выберите другую папку через «Обзор».",Text);return;
                }
                showPage(1);return;
            }
            bool desktop=option.Checked,startMenu=menu.Checked;busy=true;
            go.Enabled=cancel.Enabled=false;option.Visible=menu.Visible=back.Visible=false;bar.Visible=true;
            title.Text="Устанавливаем Муртеку";info.Text=root;
            try{
                await System.Threading.Tasks.Task.Run(()=>install(desktop,startMenu,n=>BeginInvoke(new Action(()=>bar.Value=n))));
                done=true;title.Text="Муртека установлена";info.Text="Папка программы\n"+root;
                option.Text="Запустить Муртеку";option.Checked=true;option.Visible=true;
                go.Text="Готово";cancel.Visible=false;
                var open=new Button{Text="Открыть папку"};
                open.SetBounds(34,204,182,36);open.Click+=(o,args)=>Process.Start(root);Controls.Add(open);
            }catch(Exception err){MessageBox.Show(err.Message,Text);showPage(1);}
            finally{busy=false;go.Enabled=cancel.Enabled=true;bar.Visible=false;}
        };
    }
    [STAThread] static void Main(string[] args){
        Application.EnableVisualStyles();
        try{
#if REMOVE
            if(String.Equals(Application.ExecutablePath,remove,StringComparison.OrdinalIgnoreCase)){
                checkClosed();
                if(MessageBox.Show("Удалить Муртеку с этого компьютера?","Муртека",MessageBoxButtons.YesNo)!=DialogResult.Yes)return;
                string temp=Path.Combine(Path.GetTempPath(),"Murteka-"+Guid.NewGuid().ToString("N")+".exe");
                File.Copy(remove,temp);Process.Start(temp,Process.GetCurrentProcess().Id.ToString());
            }else if(args.Length==1){
                try{Process.GetProcessById(int.Parse(args[0])).WaitForExit(5000);}catch(ArgumentException){}
                uninstall();
            }
#else
            if(args.Length==2 && args[0]=="--update"){
                if(installed==null || !File.Exists(exe) || !File.Exists(remove))
                    throw new IOException("Сначала установите Муртеку.");
                try{
                    using(var parent=Process.GetProcessById(int.Parse(args[1]))){
                        if(!parent.WaitForExit(60000))throw new IOException("Муртека ещё открыта. Повторите обновление.");
                    }
                }catch(ArgumentException){}
                checkClosed();
                install(File.Exists(link(true)),File.Exists(link(false)),n=>{});
                Process.Start(exe);
                return;
            }
            Application.Run(new Wizard());
#endif
        }catch(Exception e){MessageBox.Show(e.Message,"Муртека");}
    }
}

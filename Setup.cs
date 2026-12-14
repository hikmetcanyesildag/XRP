using System;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Windows.Forms;
using System.Drawing;
using System.Diagnostics;
using System.Threading.Tasks;
class Setup {
 static string extract(string root) {
  Directory.CreateDirectory(root);
  using(var src=Assembly.GetExecutingAssembly().GetManifestResourceStream("studio"))
  using(var zip=new ZipArchive(src,ZipArchiveMode.Read)){
   foreach(var e in zip.Entries){
    var path=Path.GetFullPath(Path.Combine(root,e.FullName));
    if(!path.StartsWith(root+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new IOException();
    Directory.CreateDirectory(Path.GetDirectoryName(path));
    if(e.Name!="") e.ExtractToFile(path,true);
   }
  }
  var exe=Path.Combine(root,"TranskriptStudio.exe");
  if(!File.Exists(exe))throw new IOException("Uygulama dosyası eksik.");
  return exe;
 }
 static void shortcut(Environment.SpecialFolder folder,string path) {
  dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
  dynamic link=shell.CreateShortcut(Path.Combine(Environment.GetFolderPath(folder),"Transkript Studio.lnk"));
  link.TargetPath=path; link.WorkingDirectory=Path.GetDirectoryName(path); link.IconLocation=path+",0"; link.Save();
 }
 [STAThread] static int Main(string[] args) {
  if(args.Length==1 && args[0]=="--test"){extract(Path.Combine(Environment.CurrentDirectory,"InstallerTest"));return 0;}
  Application.EnableVisualStyles();
  string root=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","Transkript Studio","1.1");
  var f=new Form{Text="Transkript Studio  •  Kurulum",ClientSize=new Size(520,250),StartPosition=FormStartPosition.CenterScreen,FormBorderStyle=FormBorderStyle.FixedDialog,MaximizeBox=false,BackColor=Color.FromArgb(22,28,44),ForeColor=Color.White,Font=new Font("Segoe UI",10),Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath)};
  var title=new Label{Text="Transkript Studio",Left=26,Top=23,Width=465,Height=48,Font=new Font("Segoe UI",21,FontStyle.Bold)};
  var msg=new Label{Text="Uygulama bu kullanıcı için kurulacak. Masaüstüne ve Başlat menüsüne kısayol eklenecek. Mevcut kayıtlarınız korunacak.",Left=29,Top=83,Width=460,Height=76};
  var btn=new Button{Text="Kur ve aç",Left=305,Top=174,Width=180,Height=44,FlatStyle=FlatStyle.Flat,BackColor=Color.FromArgb(103,82,220)};
  var label=new Label{Text="Sürüm 1.1   /   Windows x64",Left=30,Top=186,Width=255,ForeColor=Color.LightSteelBlue};
  f.Controls.AddRange(new Control[]{title,msg,btn,label});
  btn.Click+=async delegate {
   btn.Enabled=false;f.ControlBox=false;msg.Text="Dosyalar hazırlanıyor. Lütfen bekleyin…";
   try{
    if(Process.GetProcessesByName("TranskriptStudio").Length>0)throw new Exception("Açık Transkript Studio pencerelerini kapatıp tekrar deneyin.");
    var exe=await Task.Run(()=>extract(root));
    shortcut(Environment.SpecialFolder.DesktopDirectory,exe); shortcut(Environment.SpecialFolder.Programs,exe);
    Process.Start(new ProcessStartInfo(exe){WorkingDirectory=root});f.Close();
   }catch(Exception e){msg.Text=e.Message;btn.Enabled=true;f.ControlBox=true;}
  };
  Application.Run(f);return 0;
 }
}

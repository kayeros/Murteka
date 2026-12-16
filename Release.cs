using System;
using System.IO;
using System.Text;
using System.Diagnostics;
using System.Security.Cryptography;
using System.Reflection;
class Release {
    static int Main(string[] a) {
        try {
            var csp = new CspParameters(24);
#if SIGN
            csp.Flags=CspProviderFlags.CreateEphemeralKey;
            using(var key=new RSACryptoServiceProvider(3072,csp)){
                const string path=".release-local/signing.dpapi";
                if(File.Exists(path)){
                    key.ImportCspBlob(ProtectedData.Unprotect(File.ReadAllBytes(path),null,DataProtectionScope.CurrentUser));
                }else{
                    if(a.Length!=0 || File.Exists("release-public-v2.xml")) return 3;
                    Directory.CreateDirectory(".release-local");
                    byte[] blob=ProtectedData.Protect(key.ExportCspBlob(true),null,DataProtectionScope.CurrentUser);
                    using(var output=File.Open(path,FileMode.CreateNew,FileAccess.Write,FileShare.None))
                        output.Write(blob,0,blob.Length);
                }
                if (a.Length==0) Console.WriteLine(key.ToXmlString(false));
                else Console.WriteLine(Convert.ToBase64String(key.SignData(Encoding.ASCII.GetBytes(a[0]),"SHA256")));
                return 0;
            }
#else
            csp.Flags=CspProviderFlags.CreateEphemeralKey;
            using(var key=new RSACryptoServiceProvider(csp))
            using(var reader=new StreamReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("public"))){
                key.FromXmlString(reader.ReadToEnd());
                if(!key.VerifyData(Encoding.ASCII.GetBytes(a[0]),"SHA256",Convert.FromBase64String(a[1])))return 1;
                if(a.Length==2)return 0;
                var fields=a[0].Split('|');
                if(new Version(fields[0])<=Assembly.GetExecutingAssembly().GetName().Version)return 1;
                using(var file=File.Open(a[2],FileMode.Open,FileAccess.Read,FileShare.Read))
                using(var sha=SHA256.Create()){
                    if(file.Length!=long.Parse(fields[1]) || BitConverter.ToString(sha.ComputeHash(file)).Replace("-","").ToLowerInvariant()!=fields[2])return 1;
                    if(a.Length==3)return 0;
                    var start=new ProcessStartInfo(Path.GetFullPath(a[2]),"--update "+int.Parse(a[3]));
                    start.WorkingDirectory=Path.GetDirectoryName(start.FileName);
                    start.UseShellExecute=false;
                    using(var updater=Process.Start(start))return updater==null?1:0;
                }
            }
#endif
        } catch(Exception){return 2;}
    }
}

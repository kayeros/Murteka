using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;
[assembly:System.Reflection.AssemblyProduct("Муртека")]
[assembly:System.Reflection.AssemblyTitle("Муртека")]
class Murteka {
    [STAThread] static void Main() {
        string dir = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "app");
        try {
            var start = new ProcessStartInfo(Path.Combine(dir, @"runtime\pythonw.exe"), "-B main.py");
            start.WorkingDirectory = dir;
            start.UseShellExecute = false;
            start.EnvironmentVariables["MURTEKA_URL"] = "https://murteka.pythonanywhere.com";
            start.EnvironmentVariables["MURTEKA_LAUNCHER"] = Process.GetCurrentProcess().Id.ToString();
            using (var p = Process.Start(start)) {
                p.WaitForExit();
                if (p.ExitCode == 0) return;
            }
        } catch (Exception) {}
        MessageBox.Show("Не удалось запустить Муртеку. Распакуйте архив целиком и оставьте папку app рядом с Murteka.exe.", "Муртека", MessageBoxButtons.OK, MessageBoxIcon.Error);
    }
}

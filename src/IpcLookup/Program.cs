using System;
using System.Windows.Forms;

namespace IpcLookup;

internal static class Program
{
    [STAThread]
    private static void Main()
    {
        // 单实例：重复双击时只提示，不再开新窗口
        using var mutex = new System.Threading.Mutex(true, "IPCFind.SingleInstance.v1", out var createdNew);
        if (!createdNew)
        {
            MessageBox.Show("IPCFind 已经在运行。", "IPCFind",
                MessageBoxButtons.OK, MessageBoxIcon.Information);
            return;
        }

        Application.SetHighDpiMode(HighDpiMode.PerMonitorV2);
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new MainForm());
    }
}

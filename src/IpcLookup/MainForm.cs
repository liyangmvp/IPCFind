using System;
using System.Drawing;
using System.IO;
using System.Text;
using System.Text.Json;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace IpcLookup;

internal sealed class MainForm : Form
{
    private const string Host = "https://app.local/";

    private readonly WebView2 _web = new() { Dock = DockStyle.Fill };
    private readonly StartupOverlay _overlay = new();
    private readonly DatasetStore _store = new();
    private CoreWebView2Environment? _env;

    private static string StateDir =>
        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "IPCFind");

    public MainForm()
    {
        Text = "IPCFind";
        StartPosition = FormStartPosition.CenterScreen;
        MinimumSize = new Size(900, 600);
        Size = new Size(1200, 800);
        BackColor = Color.FromArgb(244, 246, 249);
        Icon = LoadAppIcon();

        Controls.Add(_web);
        Controls.Add(_overlay);
        _overlay.BringToFront();
        LoadState();

        Load += async (_, _) => await InitWebViewAsync();
        FormClosing += (_, _) => SaveState();
    }

    private static Icon? LoadAppIcon()
    {
        try
        {
            var stream = typeof(MainForm).Assembly
                .GetManifestResourceStream("IpcLookup.Resources.web.app.ico");
            return stream is null ? null : new Icon(stream);
        }
        catch { return null; }
    }

    private async System.Threading.Tasks.Task InitWebViewAsync()
    {
        try
        {
            var userData = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "IPCFind", "WebView2");
            Directory.CreateDirectory(userData);

            _env = await CoreWebView2Environment.CreateAsync(null, userData);
            _overlay.SetStatus("正在准备界面…");
            await _web.EnsureCoreWebView2Async(_env);

            // 让 WebView2 在首帧之前就与页面同色，避免闪白
            _web.DefaultBackgroundColor = Color.FromArgb(244, 246, 249);

            var core = _web.CoreWebView2;
            core.Settings.AreDefaultContextMenusEnabled = false;
            core.Settings.IsStatusBarEnabled = false;
            core.Settings.AreDevToolsEnabled = false;
            core.Settings.IsGeneralAutofillEnabled = false;
            core.Settings.IsPasswordAutosaveEnabled = false;

            core.AddWebResourceRequestedFilter(Host + "*", CoreWebView2WebResourceContext.All);
            core.WebResourceRequested += OnWebResourceRequested;

            _overlay.SetStatus("正在载入分类数据…");
            core.NavigationCompleted += (_, _) => BeginInvoke(new Action(HideOverlayAfterPaint));

            core.Navigate(Host + "index.html");
        }
        catch (Exception ex)
        {
            MessageBox.Show(
                "初始化界面失败：" + ex.Message +
                "\n\n如果系统较旧，请先安装 Microsoft Edge WebView2 运行时。",
                "IPCFind", MessageBoxButtons.OK, MessageBoxIcon.Error);
            Close();
        }
    }

    /// <summary>导航完成后稍等一拍再撤遮罩，避开 WebView2 首帧合成的空窗。</summary>
    private async void HideOverlayAfterPaint()
    {
        try
        {
            await System.Threading.Tasks.Task.Delay(220);
            if (!IsDisposed) _overlay.Finish();
        }
        catch { /* 窗口已关闭，忽略 */ }
    }

    private void OnWebResourceRequested(object? sender, CoreWebView2WebResourceRequestedEventArgs e)
    {
        var uri = new Uri(e.Request.Uri);
        var path = uri.AbsolutePath.TrimStart('/');
        if (string.IsNullOrEmpty(path)) path = "index.html";

        try
        {
            if (path.Equals("versions", StringComparison.OrdinalIgnoreCase))
            {
                var json = JsonSerializer.Serialize(_store.Versions);
                Respond(e, Encoding.UTF8.GetBytes(json), "application/json");
                return;
            }

            if (path.StartsWith("data/", StringComparison.OrdinalIgnoreCase))
            {
                var version = Uri.UnescapeDataString(path[5..]);
                var bytes = _store.GetBytes(version);
                if (bytes is null)
                {
                    Respond(e, Encoding.UTF8.GetBytes("{\"error\":\"version not found\"}"),
                            "application/json", 404);
                    return;
                }
                Respond(e, bytes, "application/json");
                return;
            }

            // 其余按界面静态文件处理
            var resName = "IpcLookup.Resources.web." + path.Replace('/', '.');
            var asm = typeof(MainForm).Assembly;
            using var stream = asm.GetManifestResourceStream(resName);
            if (stream is null)
            {
                Respond(e, Array.Empty<byte>(), "text/plain", 404);
                return;
            }

            using var ms = new MemoryStream();
            stream.CopyTo(ms);
            Respond(e, ms.ToArray(), ContentTypeFor(path));
        }
        catch (Exception ex)
        {
            Respond(e, Encoding.UTF8.GetBytes("{\"error\":\"" + ex.Message.Replace("\"", "'") + "\"}"),
                    "application/json", 500);
        }
    }

    private void Respond(CoreWebView2WebResourceRequestedEventArgs e, byte[] body,
                         string contentType, int status = 200)
    {
        var headers = $"Content-Type: {contentType}\r\nCache-Control: no-store\r\n";
        e.Response = _env!.CreateWebResourceResponse(new MemoryStream(body), status, "OK", headers);
    }

    private static string ContentTypeFor(string path)
    {
        var ext = Path.GetExtension(path).ToLowerInvariant();
        return ext switch
        {
            ".html" => "text/html; charset=utf-8",
            ".css" => "text/css; charset=utf-8",
            ".js" => "application/javascript; charset=utf-8",
            ".ico" => "image/x-icon",
            ".png" => "image/png",
            ".svg" => "image/svg+xml",
            _ => "application/octet-stream",
        };
    }

    // ---- 窗口状态 ----
    private void LoadState()
    {
        try
        {
            var file = Path.Combine(StateDir, "window.json");
            if (!File.Exists(file)) return;
            using var doc = JsonDocument.Parse(File.ReadAllText(file));
            var r = doc.RootElement;
            var x = r.GetProperty("x").GetInt32();
            var y = r.GetProperty("y").GetInt32();
            var w = r.GetProperty("w").GetInt32();
            var h = r.GetProperty("h").GetInt32();

            var screen = Screen.FromPoint(new Point(x + w / 2, y + h / 2)).WorkingArea;
            if (w < MinimumSize.Width) w = MinimumSize.Width;
            if (h < MinimumSize.Height) h = MinimumSize.Height;
            if (x < screen.Left - 20 || y < screen.Top - 20) { x = 100; y = 100; }

            StartPosition = FormStartPosition.Manual;
            Bounds = new Rectangle(x, y, w, h);
        }
        catch { /* 状态文件损坏时忽略，使用默认尺寸 */ }
    }

    private void SaveState()
    {
        try
        {
            Directory.CreateDirectory(StateDir);
            var b = WindowState == FormWindowState.Normal ? Bounds : RestoreBounds;
            File.WriteAllText(Path.Combine(StateDir, "window.json"),
                JsonSerializer.Serialize(new { x = b.X, y = b.Y, w = b.Width, h = b.Height }));
        }
        catch { /* 退出时写失败不提示 */ }
    }
}

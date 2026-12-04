using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.Windows.Forms;

namespace IpcLookup;

/// <summary>
/// 启动遮罩。WebView2 从创建到画出第一帧之间会有短暂空白，这里先用品牌图形和
/// 骨架条占位，避免用户看到一块白板。
/// </summary>
internal sealed class StartupOverlay : Control
{
    private readonly System.Windows.Forms.Timer _timer = new() { Interval = 33 };
    private readonly Image? _mark;
    private float _phase;
    private string _status = "正在准备界面…";

    public StartupOverlay()
    {
        SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer |
                 ControlStyles.UserPaint | ControlStyles.ResizeRedraw, true);
        Dock = DockStyle.Fill;
        BackColor = Color.FromArgb(244, 246, 249);
        _mark = LoadMark();
        _timer.Tick += (_, _) => { _phase = (_phase + 0.022f) % 1f; Invalidate(); };
        _timer.Start();
    }

    public void SetStatus(string text)
    {
        _status = text;
        Invalidate();
    }

    /// <summary>界面已就绪，停掉动画并隐藏。</summary>
    public void Finish()
    {
        _timer.Stop();
        Visible = false;
    }

    private static Image? LoadMark()
    {
        try
        {
            using var stream = typeof(StartupOverlay).Assembly
                .GetManifestResourceStream("IpcLookup.Resources.web.brand.png");
            if (stream is null) return null;
            using var tmp = Image.FromStream(stream);
            return new Bitmap(tmp);
        }
        catch { return null; }
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        var g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.TextRenderingHint = TextRenderingHint.ClearTypeGridFit;
        g.Clear(BackColor);

        const int markSize = 64;
        int cx = Width / 2;
        int top = Height / 2 - 84;

        if (_mark is not null)
        {
            var rect = new Rectangle(cx - markSize / 2, top, markSize, markSize);
            g.DrawImage(_mark, rect);
        }

        using (var titleFont = new Font("Segoe UI", 17f, FontStyle.Bold, GraphicsUnit.Pixel))
        using (var titleBrush = new SolidBrush(Color.FromArgb(31, 36, 48)))
        using (var caption = new StringFormat { Alignment = StringAlignment.Center })
        {
            g.DrawString("IPCFind", titleFont, titleBrush,
                new RectangleF(0, top + markSize + 6, Width, 24), caption);
        }

        using (var statusFont = new Font("Microsoft YaHei UI", 12f, FontStyle.Regular, GraphicsUnit.Pixel))
        using (var statusBrush = new SolidBrush(Color.FromArgb(154, 163, 178)))
        using (var caption = new StringFormat { Alignment = StringAlignment.Center })
        {
            g.DrawString(_status, statusFont, statusBrush,
                new RectangleF(0, top + markSize + 34, Width, 20), caption);
        }

        // 骨架条：模拟左侧清单与右侧详情，带一道移动的高光
        int barTop = top + markSize + 76;
        int leftW = 200, leftX = cx - 160;
        int rightW = 150, rightX = cx + 14;

        var widths = new[] { leftW, leftW - 42, leftW - 18, leftW - 70 };
        for (int i = 0; i < widths.Length; i++)
            DrawShimmer(g, new Rectangle(leftX, barTop + i * 18, widths[i], 8));

        int cardH = 26;
        for (int i = 0; i < 3; i++)
            DrawShimmer(g, new Rectangle(rightX, barTop + i * 16, rightW - i * 20, 8));
        DrawShimmer(g, new Rectangle(rightX, barTop + 66, rightW, Math.Max(8, cardH)));
    }

    private void DrawShimmer(Graphics g, Rectangle r)
    {
        if (r.Width <= 2 || r.Height <= 0) return;

        int radius = r.Height / 2;
        using var path = Round(r, radius);
        using var baseBrush = new SolidBrush(Color.FromArgb(237, 240, 245));
        g.FillPath(baseBrush, path);

        // 高光条：宽度约 60px，随相位从左侧滑到右侧
        int travel = r.Width + 80;
        int hx = r.X - 80 + (int)(_phase * travel);
        using var oldClip = g.Clip;
        g.SetClip(path, CombineMode.Intersect);
        using (var glow = new LinearGradientBrush(
                   new Rectangle(hx, r.Y, 80, r.Height),
                   Color.FromArgb(0, 255, 255, 255),
                   Color.FromArgb(210, 255, 255, 255),
                   LinearGradientMode.Horizontal))
        {
            g.FillRectangle(glow, hx, r.Y, 80, r.Height);
        }
        g.SetClip(oldClip, CombineMode.Replace);
    }

    private static GraphicsPath Round(Rectangle r, int radius)
    {
        var path = new GraphicsPath();
        int d = radius * 2;
        if (d <= 0) { path.AddRectangle(r); return path; }
        path.AddArc(r.X, r.Y, d, d, 180, 90);
        path.AddArc(r.Right - d, r.Y, d, d, 270, 90);
        path.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90);
        path.AddArc(r.X, r.Bottom - d, d, d, 90, 90);
        path.CloseFigure();
        return path;
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing)
        {
            _timer.Stop();
            _timer.Dispose();
            _mark?.Dispose();
        }
        base.Dispose(disposing);
    }
}

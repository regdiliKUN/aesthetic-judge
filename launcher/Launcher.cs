// 审美裁判 桌面程序：独立窗口（内嵌 WebView2，不经过浏览器），后台启动本地服务，关窗即退出。
using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net.Sockets;
using System.Runtime.InteropServices;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

static class Program
{
    public const string Title = "审美裁判";
    public static string Root = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');

    [DllImport("user32.dll")] static extern bool SetProcessDpiAwarenessContext(IntPtr ctx);
    [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] static extern IntPtr FindWindow(string cls, string title);
    [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int cmd);
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);

    [STAThread]
    static void Main()
    {
        // 高 DPI：按物理像素清晰渲染（否则 200% 缩放下整个窗口被位图拉伸、发糊）
        try { if (!SetProcessDpiAwarenessContext(new IntPtr(-4))) SetProcessDPIAware(); }
        catch { try { SetProcessDPIAware(); } catch { } }
        bool isNew;
        using (var mutex = new Mutex(true, "AestheticJudge_App_Mutex", out isNew))
        {
            if (!isNew)
            {   // 已经开着：把已有窗口叫到前台
                IntPtr h = FindWindow(null, Title);
                if (h != IntPtr.Zero) { ShowWindow(h, 9); SetForegroundWindow(h); }
                return;
            }
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new MainForm());
        }
    }
}

class MainForm : Form
{
    static readonly Color Ink = Color.FromArgb(14, 20, 36);
    static readonly Color Gold = Color.FromArgb(240, 196, 104);

    int port = 7860;
    Process server;
    WebView2 web;
    Panel splash;
    PictureBox logo;
    Label status;
    System.Windows.Forms.Timer poll;
    bool webReady, navigated;
    DateTime startAt;

    string Url { get { return "http://127.0.0.1:" + port; } }
    string LogPath { get { return Path.Combine(Program.Root, "data\\server.log"); } }

    [DllImport("user32.dll")] static extern uint GetDpiForSystem();
    float S = 1f;  // DPI 缩放系数
    int Px(float v) { return (int)Math.Round(v * S); }

    public MainForm()
    {
        try { S = GetDpiForSystem() / 96f; } catch { S = 1f; }
        AutoScaleMode = AutoScaleMode.None;
        Text = Program.Title;
        Icon = new Icon(Path.Combine(Program.Root, "launcher\\icon.ico"), Px(32), Px(32));
        var wa = Screen.PrimaryScreen.WorkingArea;
        // 默认：逻辑尺寸 1240x780，且不超过工作区的 70% x 76%
        Size = new Size(Math.Min(Px(1240), (int)(wa.Width * 0.70)), Math.Min(Px(780), (int)(wa.Height * 0.76)));
        MinimumSize = new Size(Px(960), Px(640));
        StartPosition = FormStartPosition.CenterScreen;
        RestoreWindow();
        BackColor = Ink;

        web = new WebView2();
        web.Dock = DockStyle.Fill;
        web.Visible = false;
        web.DefaultBackgroundColor = Ink;

        splash = new Panel();
        splash.Dock = DockStyle.Fill;
        splash.BackColor = Ink;
        logo = new PictureBox();
        logo.SizeMode = PictureBoxSizeMode.Zoom;
        logo.Size = new Size(168, 168);
        string logoPath = Path.Combine(Program.Root, "static\\logo.png");
        if (File.Exists(logoPath)) logo.Image = Image.FromFile(logoPath);
        status = new Label();
        status.AutoSize = false;
        status.TextAlign = ContentAlignment.MiddleCenter;
        status.ForeColor = Color.FromArgb(200, 206, 220);
        status.Font = new Font("Microsoft YaHei UI", 11f);
        status.Size = new Size(600, 60);
        status.Text = "正在启动…";
        var name = new Label();
        name.AutoSize = false;
        name.TextAlign = ContentAlignment.MiddleCenter;
        name.ForeColor = Gold;
        name.Font = new Font("Microsoft YaHei UI", 20f, FontStyle.Bold);
        name.Size = new Size(600, 50);
        name.Text = Program.Title;
        splash.Controls.Add(logo);
        splash.Controls.Add(name);
        splash.Controls.Add(status);
        nameLabel = name;
        splash.Resize += delegate { LayoutSplash(); };

        Controls.Add(web);
        Controls.Add(splash);
        ReadPort();
    }

    Label nameLabel;
    string WinFile { get { return Path.Combine(Program.Root, "data\\window.txt"); } }

    // 记住上次关闭时的窗口位置/大小/是否最大化
    void RestoreWindow()
    {
        try
        {
            if (!File.Exists(WinFile)) return;
            var p = File.ReadAllText(WinFile).Trim().Split(',');
            var r = new Rectangle(int.Parse(p[0]), int.Parse(p[1]), int.Parse(p[2]), int.Parse(p[3]));
            bool visible = false;
            foreach (var sc in Screen.AllScreens)
                if (sc.WorkingArea.IntersectsWith(new Rectangle(r.X + 40, r.Y + 10, Math.Max(1, r.Width - 80), 40))) visible = true;
            if (!visible || r.Width < 300 || r.Height < 200) return;  // 显示器变了就用默认
            StartPosition = FormStartPosition.Manual;
            Bounds = r;
            if (p.Length > 4 && p[4] == "1") WindowState = FormWindowState.Maximized;
        }
        catch { }
    }

    protected override void OnFormClosing(FormClosingEventArgs e)
    {
        try
        {
            var r = WindowState == FormWindowState.Normal ? Bounds : RestoreBounds;
            Directory.CreateDirectory(Path.GetDirectoryName(WinFile));
            File.WriteAllText(WinFile, r.X + "," + r.Y + "," + r.Width + "," + r.Height + "," +
                (WindowState == FormWindowState.Maximized ? "1" : "0"));
        }
        catch { }
        base.OnFormClosing(e);
    }

    void LayoutSplash()
    {
        logo.Size = new Size(Px(150), Px(150));
        nameLabel.Size = new Size(Px(600), Px(50));
        status.Size = new Size(Px(600), Px(40));
        int cx = splash.Width / 2, cy = splash.Height / 2;
        logo.Location = new Point(cx - logo.Width / 2, cy - Px(140));
        nameLabel.Location = new Point(cx - nameLabel.Width / 2, cy + Px(24));
        status.Location = new Point(cx - status.Width / 2, cy + Px(78));
    }

    protected override void WndProc(ref Message m)
    {
        const int WM_DPICHANGED = 0x02E0;
        if (m.Msg == WM_DPICHANGED)
        {   // 拖到不同缩放的显示器：按系统建议的新尺寸调整
            S = (m.WParam.ToInt64() & 0xFFFF) / 96f;
            var r = (RECT)Marshal.PtrToStructure(m.LParam, typeof(RECT));
            SetBounds(r.L, r.T, r.R - r.L, r.B - r.T);
            MinimumSize = new Size(Px(960), Px(640));
            LayoutSplash();
            m.Result = IntPtr.Zero;
            return;
        }
        base.WndProc(ref m);
    }

    [StructLayout(LayoutKind.Sequential)] struct RECT { public int L, T, R, B; }

    void ReadPort()
    {
        try
        {
            string cfg = Path.Combine(Program.Root, "config.json");
            if (File.Exists(cfg))
            {
                var m = Regex.Match(File.ReadAllText(cfg), "\"port\"\\s*:\\s*(\\d+)");
                if (m.Success) port = int.Parse(m.Groups[1].Value);
            }
        }
        catch { }
    }

    [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr h, int attr, ref int val, int size);

    protected override void OnHandleCreated(EventArgs e)
    {
        base.OnHandleCreated(e);
        int on = 1;  // 深色标题栏，与界面统一（Win10 1809+；旧系统忽略）
        if (DwmSetWindowAttribute(Handle, 20, ref on, 4) != 0) DwmSetWindowAttribute(Handle, 19, ref on, 4);
    }

    protected override async void OnShown(EventArgs e)
    {
        base.OnShown(e);
        startAt = DateTime.Now;
        if (!PortOpen() && !StartServer()) return;

        poll = new System.Windows.Forms.Timer();
        poll.Interval = 400;
        poll.Tick += delegate { Tick(); };
        poll.Start();

        try
        {
            string udf = Path.Combine(Program.Root, "data\\webview2");
            var env = await CoreWebView2Environment.CreateAsync(null, udf, null);
            await web.EnsureCoreWebView2Async(env);
            var s = web.CoreWebView2.Settings;
            s.AreDevToolsEnabled = false;
            s.IsStatusBarEnabled = false;
            s.IsZoomControlEnabled = true;
            s.AreBrowserAcceleratorKeysEnabled = true;
            // 页面里的外部链接用系统浏览器打开，不在程序里乱开新窗口
            web.CoreWebView2.NewWindowRequested += (o, a) =>
            {
                a.Handled = true;
                try { Process.Start(a.Uri); } catch { }
            };
            web.CoreWebView2.NavigationCompleted += (o, a) =>
            {
                if (!a.IsSuccess) return;
                splash.Visible = false;
                web.Visible = true;
                web.Focus();
            };
            webReady = true;
        }
        catch (Exception ex)
        {
            if (poll != null) poll.Stop();
            var r = MessageBox.Show(this, "内嵌浏览器组件（WebView2）初始化失败：\n" + ex.Message +
                "\n\n是否改用系统浏览器打开？", Program.Title, MessageBoxButtons.YesNo, MessageBoxIcon.Warning);
            if (r == DialogResult.Yes) { WaitAndOpenBrowser(); }
            else Close();
        }
    }

    void Tick()
    {
        if (server != null && server.HasExited)
        {
            poll.Stop();
            MessageBox.Show(this, "后台服务启动失败。\n\n" + ReadTail(LogPath), Program.Title,
                MessageBoxButtons.OK, MessageBoxIcon.Error);
            Close();
            return;
        }
        int sec = (int)(DateTime.Now - startAt).TotalSeconds;
        if (!PortOpen())
        {
            status.Text = sec < 4 ? "正在启动…" : "正在加载模型（" + sec + " 秒）…";
            if (sec > 180) { poll.Stop(); status.Text = "启动超时，请查看 data\\server.log"; }
            return;
        }
        if (webReady && !navigated)
        {
            navigated = true;
            poll.Stop();
            status.Text = "打开界面…";
            web.CoreWebView2.Navigate(Url);
        }
    }

    bool StartServer()
    {
        string py = Path.Combine(Program.Root, ".venv\\Scripts\\pythonw.exe");
        string script = Path.Combine(Program.Root, "run_server.py");
        if (!File.Exists(py))
        {
            MessageBox.Show(this, "找不到 Python 环境：\n" + py + "\n\n请确认 .venv 文件夹还在软件目录里。",
                Program.Title, MessageBoxButtons.OK, MessageBoxIcon.Error);
            Close();
            return false;
        }
        var psi = new ProcessStartInfo(py, "\"" + script + "\"");
        psi.WorkingDirectory = Program.Root;
        psi.UseShellExecute = false;
        psi.CreateNoWindow = true;
        psi.EnvironmentVariables["AJ_NO_BROWSER"] = "1";
        psi.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
        psi.EnvironmentVariables["AJ_PARENT_PID"] = Process.GetCurrentProcess().Id.ToString();
        server = Process.Start(psi);
        return true;
    }

    void WaitAndOpenBrowser()
    {
        var t = new Thread(delegate ()
        {
            for (int i = 0; i < 360 && !PortOpen(); i++) Thread.Sleep(500);
            try { Process.Start(Url); } catch { }
        });
        t.IsBackground = true;
        t.Start();
        WindowState = FormWindowState.Minimized;
    }

    static string ReadTail(string path)
    {
        try
        {
            using (var fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite))
            using (var sr = new StreamReader(fs))
            {
                string s = sr.ReadToEnd();
                return s.Length > 1500 ? s.Substring(s.Length - 1500) : s;
            }
        }
        catch { return "（没有日志）"; }
    }

    bool PortOpen()
    {
        try
        {
            using (var c = new TcpClient())
            {
                var ar = c.BeginConnect("127.0.0.1", port, null, null);
                bool ok = ar.AsyncWaitHandle.WaitOne(150);
                if (ok) c.EndConnect(ar);
                return ok && c.Connected;
            }
        }
        catch { return false; }
    }

    protected override void OnFormClosed(FormClosedEventArgs e)
    {
        try { if (server != null && !server.HasExited) server.Kill(); } catch { }
        base.OnFormClosed(e);
    }
}

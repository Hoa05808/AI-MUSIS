using System.Diagnostics;
using System.Drawing;
using System.Windows.Forms;

namespace AIMusicStudio.Desktop;

/// <summary>AI studio main window: 4 steps (trends -> music -> street -> video) plus a hands-off auto run.</summary>
public sealed class MainForm : Form
{
    private readonly AppSettings _settings = AppSettings.Load();
    private ApiClient? _api;
    private readonly CancellationTokenSource _closing = new();
    private StudioStateDto? _state;
    private int _page;
    private int _runningStep = -1;
    private bool _busy;
    private bool _loadingProjects;
    private static readonly TimeSpan PollInterval = TimeSpan.FromSeconds(2);
    private static readonly TimeSpan MaxWait = TimeSpan.FromHours(3);

    // header
    private readonly Badge _conn = new("Chưa kết nối");
    private readonly Badge _pTrends = new("Xu hướng"), _pBrief = new("Ý tưởng"), _pMusic = new("Nhạc"), _pStreet = new("Cảnh phố");
    private readonly RoundButton _btnSettings = new("Cài đặt", ButtonKind.Ghost);
    private readonly RoundButton _btnAuto = new("Chạy tự động cả 4 bước", ButtonKind.Primary);

    // sidebar
    private readonly StepItem[] _steps =
    {
        new(1, "Xu hướng và dự án", "AI tìm nhạc đang hot"),
        new(2, "Nhạc AI", "Tạo bài nhạc theo cảm hứng"),
        new(3, "Cảnh phố", "Một thành phố cho mỗi bài"),
        new(4, "Xuất và duyệt", "Render video và xem lại"),
    };
    private readonly ProjectListBox _projects = new() { Height = 238, Margin = new Padding(0, 4, 0, 8) };

    // pages
    private readonly Panel[] _pages = new Panel[4];
    private readonly List<Action<int>>[] _fit = { new(), new(), new(), new() };

    // step 1
    private readonly ComboBox _region = DarkCombo(200);
    private readonly RoundButton _btnTrend = new("Tìm xu hướng và tạo dự án", ButtonKind.Primary);
    private readonly ListView _trendList = new();
    private readonly ListView _genreList = new();
    private readonly ComboBox _genre = DarkCombo(220);
    private readonly ComboBox _style = DarkCombo(260);
    private readonly CheckBox _fx = new()
    {
        Text = "Thêm hiệu ứng sóng nhạc (mặc định: không, để cảnh phố hiện rõ)", Checked = false, AutoSize = true,
        ForeColor = Theme.Text, Font = Theme.Bold, FlatStyle = FlatStyle.Flat, Cursor = Cursors.Hand,
        Margin = new Padding(0, 4, 0, 8),
    };
    private static readonly string[] Genres = { "Vinahouse", "Lofi Chill", "Ballad", "Rap / Hip-hop", "EDM", "V-Pop" };
    private static readonly (string key, string label)[] Styles =
        { ("ring", "Vòng tròn 7 màu"), ("player", "Trình phát nhạc"), ("line", "Đường sáng giữa"),
          ("neon", "Cột neon cầu vồng"), ("mirror", "Cột neon phản chiếu"), ("wave", "Sóng neon") };
    private readonly Label _trendSource = Theme.Label("", Theme.Small, Theme.Muted);
    private readonly Label _bTitle = Theme.Label("—", Theme.Big, Color.White);
    private readonly Label _bMeta = Theme.Label("", Theme.Bold, Theme.Accent2);
    private readonly Label _bReason = Theme.Label("Chưa có dự án. Bấm \"Tìm xu hướng và tạo dự án\" để AI chọn phong cách đang hot.", Theme.Body, Theme.Muted);

    // step 2
    private readonly RoundButton _btnMusic = new("Tạo nhạc AI", ButtonKind.Primary);
    private readonly RoundButton _btnPlay = new("▶  Nghe thử");
    private readonly RoundButton _btnUploadMusic = new("Dùng nhạc của tôi");
    private readonly RoundButton _btnAnalyze = new("Phân tích BPM");
    private readonly Label _musicStatus = Theme.Label("Chưa có nhạc", Theme.H2, Color.White);
    private readonly Label _musicPrompt = Theme.Label("", Theme.Body, Theme.Muted);
    private readonly Label _analysis = Theme.Label("", Theme.Body, Theme.Accent2);
    private readonly ComboBox _vocals = DarkCombo(300);
    private readonly RoundButton _btnNewLyrics = new("Viết lời khác + tạo lại");
    private readonly Label _lyrics = Theme.Label("", Theme.Body, Theme.Text);

    // step 3
    private readonly ComboBox _aspect = DarkCombo(240);
    private readonly RoundButton _btnStreet = new("Tìm cảnh phố", ButtonKind.Primary);
    private readonly RoundButton _btnNewCity = new("Đổi thành phố khác");
    private readonly RoundButton _btnPreviewStreet = new("▶  Xem cảnh");
    private readonly Label _cityBig = Theme.Label("—", Theme.Big, Color.White);
    private readonly Label _streetInfo = Theme.Label("Thành phố được chọn ngẫu nhiên theo không khí bài nhạc và không lặp lại giữa các bài.", Theme.Body, Theme.Muted);

    // step 4
    private readonly RoundButton _btnRender = new("Xuất video", ButtonKind.Primary);
    private readonly RoundButton _btnWatch = new("▶  Xem 16:9");
    private readonly RoundButton _btnSave = new("Lưu 16:9…");
    private readonly RoundButton _btnWatchP = new("▶  Xem 9:16");
    private readonly RoundButton _btnSaveP = new("Lưu 9:16…");
    private readonly RoundButton _btnSaveAll = new("Lưu tất cả…", ButtonKind.Primary);
    private readonly SlimProgress _progress = new();
    private readonly Label _renderStatus = Theme.Label("Chưa xuất video", Theme.H2, Color.White);
    private readonly Label _renderHint = Theme.Label("", Theme.Body, Theme.Muted);

    private readonly TextBox _log = new()
    {
        Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical, Dock = DockStyle.Fill,
        BackColor = Color.FromArgb(10, 12, 22), ForeColor = Theme.Muted, Font = Theme.Mono, BorderStyle = BorderStyle.None,
    };

    public MainForm()
    {
        Text = "AI Music Studio";
        StartPosition = FormStartPosition.CenterScreen;
        MinimumSize = new Size(1100, 760);
        Size = new Size(1280, 860);
        BackColor = Theme.Bg;
        ForeColor = Theme.Text;
        Font = Theme.Body;
        DoubleBuffered = true;

        _region.Items.AddRange(new object[] { "VN · Việt Nam", "US · Mỹ", "KR · Hàn Quốc", "JP · Nhật Bản" });
        _region.SelectedIndex = 0;
        _vocals.Items.AddRange(new object[] { "Không lời · chỉ beat", "Có giọng hát · Tiếng Việt", "Có giọng hát · Tiếng Anh" });
        _vocals.SelectedIndex = 1;
        _aspect.Items.AddRange(new object[] { "Cả hai · 16:9 + 9:16", "16:9 · YouTube", "9:16 · TikTok / Shorts / Reels" });
        _aspect.SelectedIndex = 0;
        _genre.Items.Add("Tự động · hot nhất");
        _genre.Items.AddRange(Genres);
        _genre.SelectedIndex = 0;
        foreach (var st in Styles) _style.Items.Add(st.label);
        _style.SelectedIndex = 0;

        BuildLayout();
        WireEvents();
        ShowPage(0);
        ApplyState(null);
        Log("AI Music Studio đã khởi động.");
        _watch.Tick += async (_, _) => await WatchActiveAsync();
        _watch.Start();
    }

    private string TrendRegion => _region.Text.Split(' ')[0];
    private bool _vocalsTouched;
    // Follows runs started outside this window (Telegram /tao, "Sửa lại", schedule) like a manual run.
    private readonly System.Windows.Forms.Timer _watch = new() { Interval = 4000 };
    private bool _watching;
    private int _followedRun = -1;

    private async Task WatchActiveAsync()
    {
        if (_watching || _busy || _api == null || _loadingProjects) return;
        _watching = true;
        try
        {
            var a = await _api.GetActiveAsync(_closing.Token);
            if (a.ProjectId == null || _busy) return;
            bool working = a.Step is "music" or "street" or "rendering";
            if (a.Run != _followedRun)
            {
                _followedRun = a.Run;
                Log(a.Kind switch
                {
                    "redo:music" => "Telegram: đang tạo nhạc lại…",
                    "redo:street" => "Telegram: đang đổi cảnh thành phố…",
                    "redo:render" => "Telegram: đang xuất video lại…",
                    _ => "Đang chạy tự động (Telegram / lịch)…",
                } + (a.Queued > 0 ? $" Còn {a.Queued} bài đang chờ." : ""));
                if (a.ProjectId != _state?.Project.Id) await RefreshProjectsAsync(a.ProjectId);
                else if (working) await LoadProjectAsync(a.ProjectId);
            }
            else if (working && a.ProjectId == _state?.Project.Id)
                await LoadProjectAsync(a.ProjectId);   // resume following after a pause
        }
        catch (Exception ex) when (ex is not OperationCanceledException) { }
        finally { _watching = false; }
    }
    private static string VocalName(string? v) => v switch { "vi" => " · giọng hát tiếng Việt", "en" => " · giọng hát tiếng Anh", _ => " · không lời" };
    private string Vocals => _vocals.SelectedIndex switch { 1 => "vi", 2 => "en", _ => "none" };
    private string Aspect => _aspect.SelectedIndex switch { 1 => "16:9", 2 => "9:16", _ => "both" };
    private static string AspectName(string a) => a == "both" ? "16:9 + 9:16" : a;
    private string? Genre => _genre.SelectedIndex <= 0 ? null : Genres[_genre.SelectedIndex - 1];
    private string Style => _fx.Checked ? Styles[Math.Max(0, _style.SelectedIndex)].key : "none";

    private static ComboBox DarkCombo(int width) => new DarkComboBox { Width = width, Margin = new Padding(0, 4, 12, 10) };

    [System.Runtime.InteropServices.DllImport("uxtheme.dll", CharSet = System.Runtime.InteropServices.CharSet.Unicode)]
    private static extern int SetWindowTheme(IntPtr hwnd, string appName, string? idList);

    /// <summary>Dark scrollbars for a scrollable control (Windows 10 1809+; ignored elsewhere).</summary>
    private static void DarkScrollbars(Control c) =>
        c.HandleCreated += (_, _) => { try { SetWindowTheme(c.Handle, "DarkMode_Explorer", null); } catch { } };

    [System.Runtime.InteropServices.DllImport("dwmapi.dll")]
    private static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int value, int size);

    protected override void OnHandleCreated(EventArgs e)
    {
        base.OnHandleCreated(e);
        try { int on = 1; DwmSetWindowAttribute(Handle, 20, ref on, sizeof(int)); } catch { } // dark title bar (Windows 10 2004+)
    }

    /// <summary>Set by the screenshot mode so the window does not try to reach a backend.</summary>
    internal bool PreviewMode { get; set; }

    // ------------------------------------------------------------------ layout
    private void BuildLayout()
    {
        var root = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 2, RowCount = 3, BackColor = Theme.Bg, Margin = Padding.Empty };
        root.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 290));
        root.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        root.RowStyles.Add(new RowStyle(SizeType.Absolute, 78));
        root.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        root.RowStyles.Add(new RowStyle(SizeType.Absolute, 120));
        Controls.Add(root);

        var header = BuildHeader();
        root.Controls.Add(header, 0, 0);
        root.SetColumnSpan(header, 2);
        root.Controls.Add(BuildSidebar(), 0, 1);

        var host = new Panel { Dock = DockStyle.Fill, BackColor = Theme.Bg, Margin = Padding.Empty };
        _pages[0] = BuildTrendPage();
        _pages[1] = BuildMusicPage();
        _pages[2] = BuildStreetPage();
        _pages[3] = BuildRenderPage();
        foreach (var p in _pages) host.Controls.Add(p);
        root.Controls.Add(host, 1, 1);

        var logPanel = new Panel { Dock = DockStyle.Fill, BackColor = Color.FromArgb(10, 12, 22), Padding = new Padding(20, 10, 20, 8), Margin = Padding.Empty };
        logPanel.Controls.Add(_log);
        DarkScrollbars(_log);
        root.Controls.Add(logPanel, 0, 2);
        root.SetColumnSpan(logPanel, 2);
    }

    private Control BuildHeader()
    {
        var header = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 3, RowCount = 1, BackColor = Theme.Surface, Padding = new Padding(24, 0, 20, 0), Margin = Padding.Empty };
        header.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        header.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        header.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        header.Paint += (_, e) => { using var pen = new Pen(Theme.Border); e.Graphics.DrawLine(pen, 0, header.Height - 1, header.Width, header.Height - 1); };

        var brand = new FlowLayoutPanel { AutoSize = true, FlowDirection = FlowDirection.TopDown, WrapContents = false, BackColor = Theme.Surface, Anchor = AnchorStyles.Left, Margin = Padding.Empty };
        var title = Theme.Label("AI MUSIC STUDIO", new Font("Segoe UI Black", 15f), Color.White);
        title.Margin = new Padding(0, 0, 0, 0);
        brand.Controls.Add(title);
        brand.Controls.Add(Theme.Label("Xu hướng  →  Nhạc AI  →  Cảnh phố  →  Video", Theme.Small, Theme.Accent2));

        var badges = new FlowLayoutPanel { AutoSize = true, WrapContents = false, BackColor = Theme.Surface, Anchor = AnchorStyles.None, Margin = Padding.Empty };
        badges.Controls.AddRange(new Control[] { _conn, _pTrends, _pBrief, _pMusic, _pStreet });

        var actions = new FlowLayoutPanel { AutoSize = true, WrapContents = false, BackColor = Theme.Surface, Anchor = AnchorStyles.Right, Margin = Padding.Empty };
        _btnSettings.Margin = _btnAuto.Margin = new Padding(8, 0, 0, 0);
        actions.Controls.AddRange(new Control[] { _btnSettings, _btnAuto });

        header.Controls.Add(brand, 0, 0);
        header.Controls.Add(badges, 1, 0);
        header.Controls.Add(actions, 2, 0);
        return header;
    }

    private Control BuildSidebar()
    {
        var side = new FlowLayoutPanel { Dock = DockStyle.Fill, FlowDirection = FlowDirection.TopDown, WrapContents = false, BackColor = Theme.Bg, Padding = new Padding(16, 22, 12, 12), Margin = Padding.Empty };
        side.Controls.Add(Theme.Label("QUY TRÌNH", Theme.Small, Theme.Muted));
        for (int i = 0; i < _steps.Length; i++)
        {
            var index = i;
            _steps[i].Width = 258;
            _steps[i].Click += (_, _) => ShowPage(index);
            side.Controls.Add(_steps[i]);
        }
        var sep = Theme.Label("DỰ ÁN", Theme.Small, Theme.Muted);
        sep.Margin = new Padding(0, 22, 0, 6);
        side.Controls.Add(sep);
        _projects.Width = 258;
        DarkScrollbars(_projects);
        side.Controls.Add(_projects);
        var hint = Theme.Label("Bấm vào dự án để mở, bấm \"Xóa\" để xóa.", Theme.Small, Theme.Muted);
        hint.Margin = new Padding(0, 0, 0, 6);
        side.Controls.Add(hint);
        var refresh = new RoundButton("Làm mới danh sách", ButtonKind.Ghost) { Width = 258 };
        refresh.Click += async (_, _) => await RefreshProjectsAsync(_state?.Project.Id);
        side.Controls.Add(refresh);
        return side;
    }

    /// <summary>Scrollable page with a title and a vertical stack of cards that stretch to the page width.</summary>
    private (Panel page, FlowLayoutPanel stack) Page(int index, string title, string description)
    {
        var page = new Panel { Dock = DockStyle.Fill, AutoScroll = false, BackColor = Theme.Bg, Padding = new Padding(28, 22, 28, 10), Visible = false };
        page.HorizontalScroll.Maximum = 0;
        page.HorizontalScroll.Visible = false;
        page.AutoScroll = true;
        DarkScrollbars(page);
        var stack = new FlowLayoutPanel { FlowDirection = FlowDirection.TopDown, WrapContents = false, AutoSize = true, BackColor = Theme.Bg, Location = new Point(28, 22) };
        stack.Controls.Add(Theme.Label($"BƯỚC {index + 1}", Theme.Small, Theme.Accent));
        stack.Controls.Add(Theme.Label(title, Theme.H1, Color.White));
        var desc = Theme.Label(description, Theme.Body, Theme.Muted);
        desc.Margin = new Padding(0, 0, 0, 18);
        stack.Controls.Add(desc);
        WrapLabel(index, desc, 0);
        page.Controls.Add(stack);
        page.Resize += (_, _) =>
        {
            foreach (var f in _fit[index]) f(PageWidth(page));
        };
        return (page, stack);
    }

    private (Card card, FlowLayoutPanel body) AddCard(int index, FlowLayoutPanel stack, string? heading = null)
    {
        var card = new Card { AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink };
        var body = new FlowLayoutPanel { FlowDirection = FlowDirection.TopDown, WrapContents = false, AutoSize = true, BackColor = Theme.Surface, Location = new Point(22, 18), Margin = Padding.Empty };
        if (heading != null) body.Controls.Add(Theme.Label(heading, Theme.Bold, Theme.Muted));
        card.Controls.Add(body);
        stack.Controls.Add(card);
        _fit[index].Add(w => { card.MinimumSize = card.MaximumSize = new Size(w, 0); body.MaximumSize = new Size(w - 44, 0); });
        return (card, body);
    }

    private void WrapLabel(int index, Label label, int inset) => _fit[index].Add(w => label.MaximumSize = new Size(w - inset, 0));

    private static FlowLayoutPanel Row(params Control[] controls)
    {
        var row = new FlowLayoutPanel { AutoSize = true, WrapContents = true, BackColor = Theme.Surface, Margin = new Padding(0, 4, 0, 4) };
        row.Controls.AddRange(controls);
        return row;
    }

    private Panel BuildTrendPage()
    {
        var (page, stack) = Page(0, "Xu hướng và dự án",
            "Đo độ hot của từng thể loại (Vinahouse, Lofi Chill, Ballad, Rap / Hip-hop, EDM, V-Pop) theo lượt xem video 30 ngày gần nhất, rồi viết định hướng cho một bài mới lấy cảm hứng từ thể loại đó (không sao chép bài có sẵn).");

        var (_, actions) = AddCard(0, stack, "THỊ TRƯỜNG VÀ THỂ LOẠI");
        actions.Controls.Add(Row(_region, _genre, _btnTrend));

        var (_, brief) = AddCard(0, stack, "ĐỊNH HƯỚNG BÀI MỚI");
        brief.Controls.Add(_bTitle);
        brief.Controls.Add(_bMeta);
        brief.Controls.Add(_bReason);
        WrapLabel(0, _bReason, 44);
        WrapLabel(0, _bTitle, 44);

        var (_, ranking) = AddCard(0, stack, "ĐỘ HOT CỦA CÁC THỂ LOẠI");
        ranking.Controls.Add(_trendSource);
        SetupList(_genreList, 214, ("#", 40, false), ("Thể loại", 170, false), ("Lượt xem 30 ngày", 150, true), ("Video nổi bật", 300, false));
        ranking.Controls.Add(_genreList);
        _fit[0].Add(w => FitList(_genreList, w - 44, 3));

        var (_, videos) = AddCard(0, stack, "VIDEO HOT CỦA THỂ LOẠI ĐƯỢC CHỌN");
        SetupList(_trendList, 250, ("#", 40, false), ("Video", 520, false), ("Lượt xem", 130, true));
        videos.Controls.Add(_trendList);
        _fit[0].Add(w => FitList(_trendList, w - 44, 1));
        return page;
    }

    /// <summary>Dark owner-drawn details list. Columns: (title, width, rightAligned).</summary>
    private void SetupList(ListView list, int height, params (string title, int width, bool right)[] columns)
    {
        list.View = View.Details;
        list.FullRowSelect = true;
        list.HeaderStyle = ColumnHeaderStyle.Nonclickable;
        list.BorderStyle = BorderStyle.None;
        list.BackColor = Theme.Surface;
        list.ForeColor = Theme.Text;
        list.Height = height;
        list.OwnerDraw = true;
        foreach (var (title, width, right) in columns)
            list.Columns.Add(title, width, right ? HorizontalAlignment.Right : HorizontalAlignment.Left);
        var align = columns.Select(c => c.right).ToArray();
        list.DrawColumnHeader += (_, e) =>
        {
            using var bg = new SolidBrush(Theme.Surface2);
            e.Graphics.FillRectangle(bg, e.Bounds);
            var flags = TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix | (align[e.ColumnIndex] ? TextFormatFlags.Right : TextFormatFlags.Left);
            TextRenderer.DrawText(e.Graphics, e.Header?.Text, Theme.Small, Rectangle.Inflate(e.Bounds, -8, 0), Theme.Muted, flags);
        };
        list.DrawItem += (_, e) => e.DrawDefault = false;
        list.DrawSubItem += (_, e) =>
        {
            var highlight = e.Item?.Tag is true;   // row of the selected genre
            using var bg = new SolidBrush(highlight ? Theme.Surface2 : Theme.Surface);
            e.Graphics.FillRectangle(bg, e.Bounds);
            var color = e.ColumnIndex == 0 ? Theme.Muted : highlight && e.ColumnIndex == 1 ? Theme.Accent2 : Theme.Text;
            TextRenderer.DrawText(e.Graphics, e.SubItem?.Text, highlight ? Theme.Bold : Theme.Body, Rectangle.Inflate(e.Bounds, -8, 0), color,
                TextFormatFlags.VerticalCenter | TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix |
                (align[e.ColumnIndex] ? TextFormatFlags.Right : TextFormatFlags.Left));
        };
        DarkScrollbars(list);
    }

    /// <summary>Set list width and let one column take the remaining space.</summary>
    private static void FitList(ListView list, int width, int stretch)
    {
        list.Width = width;
        var others = 0;
        for (int i = 0; i < list.Columns.Count; i++) if (i != stretch) others += list.Columns[i].Width;
        list.Columns[stretch].Width = Math.Max(160, list.ClientSize.Width - others);
    }

    private Panel BuildMusicPage()
    {
        var (page, stack) = Page(1, "Nhạc AI",
            "Tạo một bài nhạc mới theo thể loại, BPM và cảm xúc trong định hướng: chỉ beat, hoặc có giọng hát với lời gốc do AI viết. Bạn cũng có thể dùng file nhạc của riêng bạn.");
        var (_, card) = AddCard(1, stack, "BÀI NHẠC");
        card.Controls.Add(Row(_vocals));
        card.Controls.Add(_musicStatus);
        card.Controls.Add(_musicPrompt);
        WrapLabel(1, _musicPrompt, 44);
        card.Controls.Add(Row(_btnMusic, _btnPlay, _btnUploadMusic, _btnAnalyze));
        card.Controls.Add(_analysis);
        var (_, lyr) = AddCard(1, stack, "LỜI BÀI HÁT");
        lyr.Controls.Add(_lyrics);
        WrapLabel(1, _lyrics, 44);
        lyr.Controls.Add(Row(_btnNewLyrics));
        var (_, note) = AddCard(1, stack, "LƯU Ý BẢN QUYỀN");
        var text = Theme.Label("Nhạc được tạo mới, chỉ lấy cảm hứng từ thể loại đang hot. Trước khi kiếm tiền trên YouTube/TikTok, hãy kiểm tra điều khoản sử dụng thương mại của dịch vụ tạo nhạc bạn dùng.", Theme.Body, Theme.Muted);
        note.Controls.Add(text);
        WrapLabel(1, text, 44);
        return page;
    }

    private Panel BuildStreetPage()
    {
        var (page, stack) = Page(2, "Cảnh phố",
            "Mỗi bài nhạc là một con phố khác nhau trên thế giới. Hệ thống chọn ngẫu nhiên thành phố hợp với không khí bài nhạc, rồi lấy video phố thật làm nền.");
        var (_, fmt) = AddCard(2, stack, "KHUNG HÌNH");
        fmt.Controls.Add(Row(_aspect));
        var (_, card) = AddCard(2, stack, "THÀNH PHỐ");
        card.Controls.Add(_cityBig);
        card.Controls.Add(_streetInfo);
        WrapLabel(2, _streetInfo, 44);
        card.Controls.Add(Row(_btnStreet, _btnNewCity, _btnPreviewStreet));
        return page;
    }

    private Panel BuildRenderPage()
    {
        var (page, stack) = Page(3, "Xuất và duyệt",
            "Ghép nhạc với cảnh phố, thêm tên bài, tên thành phố và hiệu ứng sóng nhạc. Xem lại video trước khi đăng.");
        var (_, look) = AddCard(3, stack, "HIỆU ỨNG SÓNG NHẠC");
        look.Controls.Add(_fx);
        look.Controls.Add(Row(_style));
        _style.Enabled = false;
        _fx.CheckedChanged += (_, _) => _style.Enabled = _fx.Checked;
        var styleNote = Theme.Label("Vòng tròn 7 màu: vòng sóng cầu vồng quanh khung tròn, tên bài và sóng cột trắng bên dưới. "
            + "Trình phát nhạc: tên bài góc trái, nhịp tim trắng ở giữa, thanh sóng âm chạy ở dưới. "
            + "Đường sáng giữa: sóng đối xứng, đĩa nhạc phát sáng, hạt sáng bay ra. Mọi kiểu đều nhảy theo bass và có hiệu ứng mờ dần 1 giây ở đầu video.", Theme.Body, Theme.Muted);
        look.Controls.Add(styleNote);
        WrapLabel(3, styleNote, 44);
        var (_, card) = AddCard(3, stack, "VIDEO");
        card.Controls.Add(_renderStatus);
        _progress.Margin = new Padding(0, 6, 0, 12);
        card.Controls.Add(_progress);
        _fit[3].Add(w => _progress.Width = w - 44);
        card.Controls.Add(_renderHint);
        WrapLabel(3, _renderHint, 44);
        card.Controls.Add(Row(_btnRender, _btnSaveAll));
        card.Controls.Add(Row(_btnWatch, _btnSave, _btnWatchP, _btnSaveP));
        return page;
    }

    // ------------------------------------------------------------------ events
    private void WireEvents()
    {
        Shown += async (_, _) => { ApplyFit(); if (!PreviewMode) await ConnectAsync(); };
        FormClosing += (_, _) => _closing.Cancel();
        FormClosed += (_, _) => { _api?.Dispose(); _closing.Dispose(); };
        _btnSettings.Click += async (_, _) => await OpenSettingsAsync();
        _btnAuto.Click += async (_, _) => await RunAutoAsync();
        _btnTrend.Click += async (_, _) => await Step(0, "Đang tìm xu hướng và viết định hướng…",
            ct => _api!.CreateStudioProjectAsync(TrendRegion, Genre, Style, ct), s => $"Dự án mới: {s.Brief.Title} ({s.Brief.Genre}) — {s.Brief.City}", refreshProjects: true);
        _btnMusic.Click += async (_, _) => await Step(1, "Đang tạo nhạc (có thể mất 1–3 phút)…",
            ct => _api!.MakeMusicAsync(_state!.Project.Id, Vocals, false, ct), s => $"Đã tạo nhạc ({SourceName(s.MusicSource)}{VocalName(s.Brief.Vocals)}).");
        _btnNewLyrics.Click += async (_, _) => await Step(1, "Đang viết lời mới và tạo lại nhạc (1–3 phút)…",
            ct => _api!.MakeMusicAsync(_state!.Project.Id, Vocals, true, ct), s => $"Đã tạo lại nhạc với lời mới{VocalName(s.Brief.Vocals)}.");
        _btnStreet.Click += async (_, _) => await Step(2, "Đang tìm cảnh phố…",
            ct => _api!.MakeStreetAsync(_state!.Project.Id, Aspect, false, ct), s => $"Cảnh phố: {s.Brief.City} ({SourceName(s.Street?.Source)}).");
        _btnNewCity.Click += async (_, _) => await Step(2, "Đang đổi sang thành phố khác…",
            ct => _api!.MakeStreetAsync(_state!.Project.Id, Aspect, true, ct), s => $"Thành phố mới: {s.Brief.City}.");
        _btnRender.Click += async (_, _) => await RenderAsync();
        _btnPlay.Click += async (_, _) => await OpenAssetAsync("audio");
        _btnPreviewStreet.Click += async (_, _) => await OpenAssetAsync("video");
        _btnWatch.Click += async (_, _) => await WatchVideoAsync("16:9");
        _btnSave.Click += async (_, _) => await SaveVideoAsync("16:9");
        _btnWatchP.Click += async (_, _) => await WatchVideoAsync("9:16");
        _btnSaveP.Click += async (_, _) => await SaveVideoAsync("9:16");
        _btnSaveAll.Click += async (_, _) => await SaveAllAsync();
        _btnUploadMusic.Click += async (_, _) => await UploadMusicAsync();
        _btnAnalyze.Click += async (_, _) => await AnalyzeAsync();
        _vocals.SelectionChangeCommitted += (_, _) => { _vocalsTouched = true; UpdateButtons(); };
        _projects.DeleteClicked += async item => { if (item is ProjectDto p) await DeleteProjectAsync(p); };
        _projects.SelectedIndexChanged += async (_, _) =>
        {
            if (_loadingProjects || _projects.SelectedItem is not ProjectDto p || p.Id == _state?.Project.Id) return;
            await LoadProjectAsync(p.Id);
        };
    }

    private void ApplyFit()
    {
        for (int i = 0; i < _pages.Length; i++) foreach (var f in _fit[i]) f(PageWidth(_pages[i]));
    }

    private static int PageWidth(Panel page) => Math.Max(500, page.ClientSize.Width - 56 - SystemInformation.VerticalScrollBarWidth - 8);

    private void ShowPage(int index)
    {
        _page = index;
        for (int i = 0; i < _pages.Length; i++)
        {
            _pages[i].Visible = i == index;
            _steps[i].Selected = i == index;
        }
        _pages[index].BringToFront();
    }

    // ------------------------------------------------------------------ state -> UI
    private void ApplyState(StudioStateDto? s)
    {
        if (s?.Project.Id != _state?.Project.Id) _vocalsTouched = false;  // another project: show its own choice
        _state = s;
        bool hasProject = s != null;
        bool hasAudio = s?.Assets.Any(a => a.Kind == "audio") == true;
        bool hasStreet = s?.Assets.Any(a => a.Kind is "video" or "image") == true;
        bool rendered = s?.Render?.Status == "completed";
        bool rendering = s?.Render?.Status is "queued" or "running" or "retrying";
        int errorStep = s?.Step == "error" ? ErrorStep(s.Error) : -1;

        StepState St(int i, bool done)
        {
            if (_runningStep == i || (i == 3 && rendering)) return StepState.Running;
            if (errorStep == i) return StepState.Error;
            if (done) return StepState.Done;
            return i == NextStep(hasProject, hasAudio, hasStreet, rendered) ? StepState.Active : StepState.Pending;
        }
        _steps[0].State = St(0, hasProject);
        _steps[1].State = St(1, hasAudio);
        _steps[2].State = St(2, hasStreet);
        _steps[3].State = St(3, rendered);

        _steps[0].Subtitle = hasProject ? s!.Brief.Title : "AI tìm nhạc đang hot";
        _steps[1].Subtitle = hasAudio ? $"{s!.Brief.Genre} · {s.Brief.Bpm} BPM" : "Tạo bài nhạc theo cảm hứng";
        _steps[2].Subtitle = hasStreet ? s!.Brief.City : (hasProject ? $"Gợi ý: {s!.Brief.City}" : "Một thành phố cho mỗi bài");
        _steps[3].Subtitle = rendered ? "Đã xong — xem và duyệt" : rendering ? $"Đang render {s!.Render!.Progress}%" : "Render video và xem lại";
        foreach (var st in _steps) st.Invalidate();

        // step 1
        if (s != null)
        {
            _bTitle.Text = s.Brief.Title;
            _bMeta.Text = $"{s.Brief.Genre}   ·   {s.Brief.Bpm} BPM   ·   {s.Brief.Mood}   ·   {s.Brief.City}, {s.Brief.Country}";
            _bReason.Text = s.Brief.Reasoning + (s.Brief.Source == "claude" ? "  (Claude viết)" : "  (chế độ thử: quy tắc có sẵn)");
            _trendSource.Text = (s.Trends.Source == "youtube"
                ? $"Nguồn: YouTube · {s.Trends.Region} · video đăng trong 30 ngày, xếp theo lượt xem"
                : "Nguồn: dữ liệu mẫu (chưa có YouTube API key)")
                + (s.Trends.Mode == "chosen" ? " · thể loại do bạn chọn" : " · tự chọn thể loại hot nhất");
            _genreList.BeginUpdate();
            _genreList.Items.Clear();
            int rank = 1;
            foreach (var g in s.Trends.GenreScores)
                _genreList.Items.Add(new ListViewItem(new[] { (rank++).ToString(), g.Genre, g.Views.ToString("N0"), g.TopTitle })
                    { Tag = g.Genre == s.Brief.Genre });
            _genreList.EndUpdate();
            _trendList.BeginUpdate();
            _trendList.Items.Clear();
            int n = 1;
            foreach (var t in s.Trends.Items)
                _trendList.Items.Add(new ListViewItem(new[] { (n++).ToString(), t.Title, t.Views.ToString("N0") }));
            _trendList.EndUpdate();
            var styleIndex = Array.FindIndex(Styles, x => x.key == s.Brief.VisualStyle);
            if (!_busy)
            {
                _fx.Checked = styleIndex >= 0;          // "none" (or unknown) = no sound-wave effect
                if (styleIndex >= 0) _style.SelectedIndex = styleIndex;
            }
        }

        // step 2
        _musicStatus.Text = hasAudio ? $"Đã có nhạc · {SourceName(s!.MusicSource ?? "upload")}" : "Chưa có nhạc";
        _musicPrompt.Text = hasProject ? "Mô tả gửi cho AI: " + s!.Brief.MusicPrompt : "";
        if (hasProject && !_busy && !_vocalsTouched)
            _vocals.SelectedIndex = s!.Brief.Vocals switch { "vi" => 1, "en" => 2, "none" => 0, _ => _vocals.SelectedIndex };
        var lyr = s?.Brief.Lyrics;
        _lyrics.Text = lyr == null || s!.Brief.Vocals == "none"
            ? "Chọn \"Có giọng hát\" rồi bấm \"Tạo nhạc AI\": AI sẽ viết lời gốc (không chép bài nào) và ElevenLabs hát theo lời đó."
            : (lyr.Source == "claude" ? "Lời do Claude viết" : "Lời mẫu có sẵn (thêm key Claude để AI viết lời riêng cho từng bài)")
              + "\r\n\r\n" + string.Join("\r\n\r\n", lyr.Sections.Select(x => $"[{x.Name}]\r\n" + string.Join("\r\n", x.Lines)));

        // step 3
        _cityBig.Text = hasProject ? $"{s!.Brief.City}, {s.Brief.Country}" : "—";
        _streetInfo.Text = s?.Street == null
            ? "Thành phố được chọn ngẫu nhiên theo không khí bài nhạc và không lặp lại giữa các bài."
            : s.Street.Source != "demo"
                ? $"Ghép {Math.Max(1, s.Street.Clips)} cảnh phố quay thật{(s.Street.Cities.Count > 1 ? " ở " + string.Join(", ", s.Street.Cities) : "")} từ {SourceName(s.Street.Source)}, đủ cả bài không lặp cảnh, đổi cảnh theo nhịp (đã lọc bỏ hoạt hình/3D, ưu tiên Full HD){(string.IsNullOrEmpty(s.Street.Credit) ? "" : " · quay bởi " + s.Street.Credit)}. Miễn phí, được dùng thương mại."
                : "Chế độ thử: nền chuyển động tự tạo (thêm Pexels hoặc Pixabay API key để dùng video phố thật).";

        // step 4
        _progress.Value = s?.Render?.Progress ?? 0;
        _renderStatus.Text = s?.Render?.Status switch
        {
            "completed" => "Video đã sẵn sàng",
            "failed" => "Render thất bại",
            "retrying" => "Đang thử lại…",
            "queued" => "Đang chờ render…",
            "running" => $"Đang render… {s.Render.Progress}%",
            _ => "Chưa xuất video",
        };
        if (s?.Renders.Count > 1)
            _renderStatus.Text += "   (" + string.Join(" · ", s.Renders.Select(r => $"{r.Aspect}: " + (r.Status switch
            {
                "completed" => "xong", "failed" => "lỗi", "running" => $"{r.Progress}%", "retrying" => "thử lại", _ => "chờ",
            }))) + ")";
        _renderStatus.ForeColor = s?.Render?.Status == "failed" ? Theme.Error : s?.Render?.Status == "completed" ? Theme.Success : Color.White;
        _renderHint.Text = s?.Render?.Status == "failed" ? (s.Render.Error ?? "")
            : rendered ? "Xem lại video. Nếu chưa ưng, đổi thành phố ở bước 3 hoặc tạo lại nhạc ở bước 2, rồi xuất lại."
            : rendering ? "Đang ghép nhạc với cảnh phố, thêm tên bài và hiệu ứng sóng nhạc…"
            : hasAudio && hasStreet ? "Đã đủ nhạc và cảnh phố. Bấm \"Xuất video\"."
            : "Cần có nhạc (bước 2) và cảnh phố (bước 3).";
        if (s?.Step == "error" && !string.IsNullOrEmpty(s.Error) && errorStep != 3) _renderHint.Text = "Lỗi: " + s.Error;

        UpdateButtons();
    }

    private static int NextStep(bool project, bool audio, bool street, bool rendered)
        => !project ? 0 : !audio ? 1 : !street ? 2 : rendered ? -1 : 3;

    private static int PageFor(StudioStateDto s)
    {
        var next = NextStep(true, s.Assets.Any(a => a.Kind == "audio"), s.Assets.Any(a => a.Kind is "video" or "image"),
            s.Render?.Status == "completed");
        return next < 0 ? 3 : next;
    }

    private static int ErrorStep(string? error) => error switch
    {
        null => -1,
        var e when e.StartsWith("Tạo nhạc") => 1,
        var e when e.StartsWith("Cảnh phố") => 2,
        var e when e.StartsWith("Render") => 3,
        _ => 0,
    };

    private void UpdateButtons()
    {
        var s = _state;
        bool connected = _api != null, idle = connected && !_busy;
        bool hasProject = s != null;
        bool hasAudio = s?.Assets.Any(a => a.Kind == "audio") == true;
        bool hasStreet = s?.Assets.Any(a => a.Kind is "video" or "image") == true;
        bool rendered = s?.Render?.Status == "completed";
        _btnAuto.Enabled = _btnTrend.Enabled = idle;
        _btnNewLyrics.Enabled = idle && hasProject && Vocals != "none";
        _btnMusic.Enabled = _btnUploadMusic.Enabled = _btnStreet.Enabled = _btnNewCity.Enabled = idle && hasProject;
        _btnPlay.Enabled = _btnAnalyze.Enabled = idle && hasAudio;
        _btnPreviewStreet.Enabled = idle && s?.Assets.Any(a => a.Kind == "video") == true;
        bool rendering = s?.Render?.Status is "queued" or "running" or "retrying";
        _btnRender.Enabled = idle && hasAudio && hasStreet && !rendering;
        _btnWatch.Enabled = _btnSave.Enabled = idle && Done("16:9") != null;
        _btnWatchP.Enabled = _btnSaveP.Enabled = idle && Done("9:16") != null;
        _btnSaveAll.Enabled = idle && s?.Renders.Any(r => r.Status == "completed") == true;
        _projects.Enabled = _btnSettings.Enabled = !_busy;
    }

    private void SetBusy(bool busy, int runningStep = -1)
    {
        _busy = busy;
        _runningStep = busy ? runningStep : -1;
        Cursor = busy ? Cursors.AppStarting : Cursors.Default;
        ApplyState(_state);
    }

    private static string SourceName(string? source) => source switch
    {
        "elevenlabs" => "ElevenLabs",
        "pexels" => "Pexels",
        "pixabay" => "Pixabay",
        "pexels+pixabay" => "Pexels + Pixabay",
        "youtube" => "YouTube",
        "claude" => "Claude",
        "upload" => "nhạc của bạn",
        _ => "chế độ thử",
    };

    // ------------------------------------------------------------------ actions
    private async Task ConnectAsync()
    {
        try
        {
            _api?.Dispose();
            _api = new ApiClient(_settings.BackendUrl, _settings.ApiKey);
            await _api.CheckHealthAsync(_closing.Token);
            var providers = await _api.GetProvidersAsync(_closing.Token);
            _conn.Set("Đã kết nối", Theme.Success);
            ShowProvider(_pTrends, "Xu hướng", providers.Trends);
            ShowProvider(_pBrief, "Ý tưởng", providers.Brief);
            ShowProvider(_pMusic, "Nhạc", providers.Music);
            ShowProvider(_pStreet, "Cảnh phố", providers.Street);
            Log($"Đã kết nối {_settings.BackendUrl}.");
            if (new[] { providers.Trends, providers.Brief, providers.Music, providers.Street }.Contains("demo"))
                Log("Một số bước đang ở chế độ thử (chưa có API key). Thêm key vào file .env của Backend để dùng dịch vụ thật.");
            await RefreshProjectsAsync(null);
        }
        catch (OperationCanceledException) when (_closing.IsCancellationRequested) { }
        catch (Exception ex)
        {
            _api?.Dispose();
            _api = null;
            _conn.Set("Mất kết nối", Theme.Error);
            Log("Không kết nối được Backend: " + ex.Message + " — bấm Cài đặt để kiểm tra địa chỉ và API Key.");
        }
        UpdateButtons();
    }

    private static void ShowProvider(Badge badge, string label, string provider)
        => badge.Set($"{label}: {(provider == "demo" ? "thử" : SourceName(provider))}", provider == "demo" ? Theme.Warn : Theme.Success);

    private async Task OpenSettingsAsync()
    {
        using var dlg = new SettingsForm(_settings);
        if (dlg.ShowDialog(this) != DialogResult.OK) return;
        _settings.BackendUrl = dlg.BackendUrl;
        _settings.ApiKey = dlg.ApiKey;
        _settings.Save();
        await ConnectAsync();
    }

    private async Task RefreshProjectsAsync(string? selectId)
    {
        if (_api == null) return;
        try
        {
            var list = await _api.GetProjectsAsync(_closing.Token);
            _loadingProjects = true;
            _projects.DataSource = null;
            _projects.DataSource = list;
            _projects.DisplayMember = nameof(ProjectDto.Name);
            var target = list.FirstOrDefault(p => p.Id == selectId) ?? (selectId == null ? list.FirstOrDefault() : null);
            _projects.SelectedItem = target;
            _loadingProjects = false;
            if (target != null && target.Id != _state?.Project.Id) await LoadProjectAsync(target.Id);
        }
        catch (Exception ex) { _loadingProjects = false; Log("Lỗi tải danh sách dự án: " + ex.Message); }
    }

    private async Task DeleteProjectAsync(ProjectDto p)
    {
        if (_api == null || _busy) return;
        var answer = MessageBox.Show(this,
            $"Xóa dự án \"{p.Name}\"?\r\n\r\nNhạc, cảnh phố và video của dự án trong phần mềm sẽ bị xóa hẳn, không khôi phục được.\r\nVideo bạn đã lưu ra ngoài (ví dụ thư mục exports) vẫn giữ nguyên.",
            "Xóa dự án", MessageBoxButtons.YesNo, MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2);
        if (answer != DialogResult.Yes) return;
        try
        {
            await _api.DeleteStudioProjectAsync(p.Id, _closing.Token);
            Log($"Đã xóa dự án \"{p.Name}\".");
            if (_state?.Project.Id == p.Id) ApplyState(null);
            await RefreshProjectsAsync(null);
        }
        catch (Exception ex)
        {
            MessageBox.Show(this, ex.Message, "AI Music Studio", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }

    private async Task LoadProjectAsync(string projectId)
    {
        try
        {
            var s = await _api!.GetStudioStateAsync(projectId, _closing.Token);
            ApplyState(s);
            ShowPage(PageFor(s));
            if (s.Step is "rendering" || s.Render?.Status is "queued" or "running" or "retrying" || (s.Auto && s.Step is "music" or "street"))
                await PollAsync(st => st.Step is "done" or "error");
        }
        catch (Exception ex) when (ex.Message.Contains("404"))
        {
            ApplyState(null);
            Log("Dự án này được tạo thủ công (bản cũ), không có định hướng AI.");
        }
        catch (Exception ex) when (ex is not OperationCanceledException) { Log("Lỗi tải dự án: " + ex.Message); }
    }

    /// <summary>Runs one pipeline step with busy state, logging and error handling.</summary>
    private async Task Step(int step, string startMessage, Func<CancellationToken, Task<StudioStateDto>> action,
        Func<StudioStateDto, string> doneMessage, bool refreshProjects = false)
    {
        if (_api == null) return;
        SetBusy(true, step);
        Log(startMessage);
        try
        {
            var s = await action(_closing.Token);
            _state = s;
            Log(doneMessage(s));
            if (refreshProjects) await RefreshProjectsAsync(s.Project.Id);
            SetBusy(false);
            ShowPage(Math.Min(3, step + 1));
        }
        catch (OperationCanceledException) when (_closing.IsCancellationRequested) { }
        catch (Exception ex)
        {
            SetBusy(false);
            Log("Lỗi: " + ex.Message);
            if (_state != null) await ReloadAsync();
            MessageBox.Show(this, ex.Message, "AI Music Studio", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }

    private async Task ReloadAsync()
    {
        try { if (_state != null) ApplyState(await _api!.GetStudioStateAsync(_state.Project.Id, _closing.Token)); }
        catch (Exception ex) when (ex is not OperationCanceledException) { Log("Lỗi tải trạng thái: " + ex.Message); }
    }

    private async Task PollAsync(Func<StudioStateDto, bool> finished)
    {
        if (_state == null || _api == null) return;
        var id = _state.Project.Id;
        var started = DateTime.UtcNow;
        string last = "";
        SetBusy(true, -1);
        try
        {
            while (!_closing.IsCancellationRequested)
            {
                await Task.Delay(PollInterval, _closing.Token);
                var s = await _api.GetStudioStateAsync(id, _closing.Token);
                var key = $"{s.Step}|{s.Render?.Status}|{s.Assets.Count}";
                if (key != last)
                {
                    LogProgress(s);
                    last = key;
                    ShowPage(PageFor(s));
                }
                _runningStep = s.Step switch { "music" => 1, "street" => 2, _ => -1 };
                if (!s.Auto && _runningStep != 3) _runningStep = -1;
                ApplyState(s);
                if (finished(s)) break;
                if (DateTime.UtcNow - started > MaxWait) { Log("Đã chờ quá lâu, ngừng theo dõi. Bấm Làm mới để xem lại."); break; }
            }
        }
        catch (OperationCanceledException) when (_closing.IsCancellationRequested) { return; }
        catch (Exception ex) { Log("Lỗi theo dõi tiến độ: " + ex.Message); }
        if (!IsDisposed) SetBusy(false);
    }

    private void LogProgress(StudioStateDto s)
    {
        string msg = s.Step switch
        {
            "music" => "Đang tạo nhạc…",
            "street" => $"Đang tìm cảnh phố {s.Brief.City}…",
            "rendering" => s.Render?.Status == "retrying" ? "Render gặp lỗi tạm thời, đang thử lại…" : "Đang render video…",
            "done" => "Hoàn tất! Video đã sẵn sàng để xem và duyệt.",
            "error" => "Dừng lại: " + s.Error,
            _ => s.Step,
        };
        Log(msg);
    }

    private async Task RunAutoAsync()
    {
        if (_api == null) return;
        SetBusy(true, 0);
        Log($"Chạy tự động: {(Genre ?? "thể loại hot nhất")} · {TrendRegion} → tạo nhạc → cảnh phố → xuất video {AspectName(Aspect)} ({(_fx.Checked ? _style.Text : "không hiệu ứng")})…");
        try
        {
            var s = await _api.StartAutoAsync(TrendRegion, Aspect, Genre, Style, Vocals, _closing.Token);
            _state = s;
            Log($"Dự án: {s.Brief.Title} ({s.Brief.Genre}, {s.Brief.Bpm} BPM) — {s.Brief.City}, {s.Brief.Country}");
            await RefreshProjectsAsync(s.Project.Id);
            SetBusy(false);
            await PollAsync(st => st.Step is "done" or "error");
            if (_state?.Step == "done")
                MessageBox.Show(this, $"Đã tạo xong video \"{_state.Brief.Title}\" tại {_state.Brief.City}.\nHãy xem lại ở bước 4.", "Hoàn tất", MessageBoxButtons.OK, MessageBoxIcon.Information);
        }
        catch (OperationCanceledException) when (_closing.IsCancellationRequested) { }
        catch (Exception ex)
        {
            SetBusy(false);
            Log("Lỗi chạy tự động: " + ex.Message);
            MessageBox.Show(this, ex.Message, "AI Music Studio", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }

    private async Task RenderAsync()
    {
        if (_state == null) return;
        await Step(3, $"Bắt đầu xuất video {AspectName(Aspect)}…", ct => _api!.StartStudioRenderAsync(_state.Project.Id, Aspect, Style, ct), _ => "Đã gửi yêu cầu render.");
        ShowPage(3);
        await PollAsync(s => s.Render?.Status is "completed" or "failed");
        if (_state?.Render?.Status == "completed") Log("Video đã sẵn sàng. Bấm \"Xem video\" để duyệt.");
    }

    private string TempPath(string name)
    {
        var dir = Path.Combine(Path.GetTempPath(), "AIMusicStudio");
        Directory.CreateDirectory(dir);
        return Path.Combine(dir, name);
    }

    private static void OpenWithDefaultApp(string path) => Process.Start(new ProcessStartInfo(path) { UseShellExecute = true });

    private async Task OpenAssetAsync(string kind)
    {
        var asset = _state?.Assets.FirstOrDefault(a => a.Kind == kind);
        if (asset == null) return;
        try
        {
            var ext = Path.GetExtension(asset.Filename);
            var path = TempPath(asset.Id + (string.IsNullOrEmpty(ext) ? (kind == "audio" ? ".mp3" : ".mp4") : ext));
            if (!File.Exists(path)) await _api!.DownloadAssetAsync(asset.Id, path, _closing.Token);
            OpenWithDefaultApp(path);
        }
        catch (Exception ex) when (ex is not OperationCanceledException) { Log("Không mở được file: " + ex.Message); }
    }

    /// <summary>Completed render of the given format (falls back to the single latest render for old projects).</summary>
    private RenderJobDto? Done(string aspect)
    {
        var s = _state;
        if (s == null) return null;
        var r = s.Renders.FirstOrDefault(x => x.Aspect == aspect && x.Status == "completed");
        if (r != null) return r;
        return s.Renders.Count == 0 && aspect == "16:9" && s.Render?.Status == "completed" ? s.Render : null;
    }

    private async Task WatchVideoAsync(string aspect)
    {
        var job = Done(aspect);
        if (job == null) return;
        try
        {
            var path = TempPath($"video-{job.Id}.mp4");
            if (!File.Exists(path)) { Log("Đang tải video để xem…"); await _api!.DownloadRenderAsync(job.Id, path, _closing.Token); }
            OpenWithDefaultApp(path);
        }
        catch (Exception ex) when (ex is not OperationCanceledException) { Log("Không mở được video: " + ex.Message); }
    }

    private string SafeName(string aspect) =>
        string.Concat((_state!.Brief.Title + " - " + _state.Brief.City + " - " + aspect.Replace(':', 'x'))
            .Split(Path.GetInvalidFileNameChars()));

    private async Task SaveAllAsync()
    {
        var done = _state?.Renders.Where(r => r.Status == "completed").ToList() ?? new();
        if (done.Count == 0) return;
        using var dlg = new FolderBrowserDialog { Description = "Chọn thư mục lưu video", UseDescriptionForTitle = true };
        if (dlg.ShowDialog(this) != DialogResult.OK) return;
        foreach (var r in done)
        {
            var file = Path.Combine(dlg.SelectedPath, SafeName(r.Aspect) + ".mp4");
            try
            {
                await _api!.DownloadRenderAsync(r.Id, file, _closing.Token);
                Log($"Đã lưu {r.Aspect}: {file}");
            }
            catch (Exception ex) when (ex is not OperationCanceledException) { Log($"Lỗi lưu {r.Aspect}: " + ex.Message); }
        }
    }

    private async Task SaveVideoAsync(string aspect)
    {
        var job = Done(aspect);
        if (job == null) return;
        using var save = new SaveFileDialog { Filter = "MP4 Video|*.mp4", FileName = SafeName(aspect) + ".mp4" };
        if (save.ShowDialog(this) != DialogResult.OK) return;
        try
        {
            await _api!.DownloadRenderAsync(job.Id, save.FileName, _closing.Token);
            Log("Đã lưu video: " + save.FileName);
        }
        catch (Exception ex) when (ex is not OperationCanceledException) { Log("Lỗi lưu video: " + ex.Message); }
    }

    private async Task UploadMusicAsync()
    {
        if (_state == null) return;
        using var dialog = new OpenFileDialog { Title = "Chọn file nhạc", Filter = "Audio|*.mp3;*.wav;*.m4a;*.flac;*.ogg" };
        if (dialog.ShowDialog(this) != DialogResult.OK) return;
        await Step(1, "Đang tải nhạc lên…", async ct =>
        {
            await _api!.UploadAssetAsync(_state.Project.Id, "audio", dialog.FileName, ct);
            return await _api.GetStudioStateAsync(_state.Project.Id, ct);
        }, _ => "Đã tải nhạc của bạn lên.");
    }

    private async Task AnalyzeAsync()
    {
        var audio = _state?.Assets.FirstOrDefault(a => a.Kind == "audio");
        if (audio == null) return;
        SetBusy(true, 1);
        try
        {
            var r = await _api!.AnalyzeAsync(audio.Id, _closing.Token);
            _analysis.Text = $"Thời lượng {TimeSpan.FromSeconds(r.DurationSeconds):m\\:ss}   ·   BPM đo được ≈ {r.Bpm:0}";
            Log("Phân tích: " + _analysis.Text);
        }
        catch (Exception ex) when (ex is not OperationCanceledException) { Log("Lỗi phân tích: " + ex.Message); }
        if (!IsDisposed) SetBusy(false);
    }

    private void Log(string message)
    {
        if (IsDisposed) return;
        if (InvokeRequired) { BeginInvoke(new Action(() => Log(message))); return; }
        _log.AppendText($"[{DateTime.Now:HH:mm:ss}]  {message}{Environment.NewLine}");
    }

    // ------------------------------------------------------------------ screenshot mode (for checking the design)
    internal void ShowPreview(StudioStateDto state, int page)
    {
        _api ??= new ApiClient("http://127.0.0.1:1", "preview");
        _conn.Set("Đã kết nối", Theme.Success);
        ShowProvider(_pTrends, "Xu hướng", "demo"); ShowProvider(_pBrief, "Ý tưởng", "claude");
        ShowProvider(_pMusic, "Nhạc", "demo"); ShowProvider(_pStreet, "Cảnh phố", "pexels");
        ApplyState(state);
        ShowPage(page);
        ApplyFit();
    }
}

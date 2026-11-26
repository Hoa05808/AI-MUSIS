using System.Drawing;
using System.Windows.Forms;

namespace AIMusicStudio.Desktop;

public sealed class MainForm : Form
{
    private readonly AppSettings _settings = AppSettings.Load();
    private ApiClient? _api;
    private readonly TextBox _backendUrl = new() { Width = 260 };
    private readonly TextBox _apiKey = new() { Width = 260, UseSystemPasswordChar = true };
    private readonly Label _connection = new() { AutoSize = true, Text = "Chưa kết nối" };
    private readonly TextBox _projectName = new() { Width = 250, PlaceholderText = "Tên dự án mới" };
    private readonly ComboBox _genre = new() { Width = 170, DropDownStyle = ComboBoxStyle.DropDownList };
    private readonly ComboBox _projects = new() { Width = 390, DropDownStyle = ComboBoxStyle.DropDownList };
    private readonly ComboBox _audioAssets = new() { Width = 390, DropDownStyle = ComboBoxStyle.DropDownList };
    private readonly ComboBox _imageAssets = new() { Width = 390, DropDownStyle = ComboBoxStyle.DropDownList };
    private readonly ComboBox _aspect = new() { Width = 150, DropDownStyle = ComboBoxStyle.DropDownList };
    private readonly Label _audioInfo = new() { AutoSize = true, Text = "Chưa phân tích âm thanh" };
    private readonly ProgressBar _progress = new() { Width = 500, Height = 20 };
    private readonly TextBox _log = new() { Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical, Dock = DockStyle.Fill, BackColor = Color.FromArgb(22, 26, 34), ForeColor = Color.Gainsboro, Font = new Font("Consolas", 9) };
    private readonly Button _connect = new() { Text = "Kết nối Backend", AutoSize = true };
    private readonly Button _createProject = new() { Text = "Tạo dự án", AutoSize = true };
    private readonly Button _uploadAudio = new() { Text = "Tải nhạc lên", AutoSize = true };
    private readonly Button _uploadImage = new() { Text = "Tải ảnh nền lên", AutoSize = true };
    private readonly Button _analyze = new() { Text = "Phân tích nhạc", AutoSize = true };
    private readonly Button _render = new() { Text = "Tạo video", AutoSize = true };
    private readonly Button _refresh = new() { Text = "Làm mới danh sách", AutoSize = true };

    public MainForm()
    {
        Text = "AI Music Studio — Desktop";
        StartPosition = FormStartPosition.CenterScreen;
        MinimumSize = new Size(900, 700);
        Size = new Size(1100, 820);
        BackColor = Color.FromArgb(31, 36, 46);
        ForeColor = Color.White;
        Font = new Font("Segoe UI", 9.5f);

        _backendUrl.Text = _settings.BackendUrl;
        _apiKey.Text = _settings.ApiKey;
        _genre.Items.AddRange(new object[] { "Vinahouse", "EDM / Dance", "AI Original", "Chill / Lofi", "Pop" });
        _genre.SelectedIndex = 0;
        _aspect.Items.AddRange(new object[] { "16:9", "9:16" });
        _aspect.SelectedIndex = 0;

        BuildLayout();
        _connect.Click += async (_, _) => await ConnectAsync();
        _createProject.Click += async (_, _) => await CreateProjectAsync();
        _refresh.Click += async (_, _) => await RefreshProjectsAsync();
        _projects.SelectedIndexChanged += async (_, _) => await RefreshAssetsAsync();
        _uploadAudio.Click += async (_, _) => await UploadAsync("audio");
        _uploadImage.Click += async (_, _) => await UploadAsync("image");
        _analyze.Click += async (_, _) => await AnalyzeAsync();
        _render.Click += async (_, _) => await RenderAsync();
        FormClosed += (_, _) => _api?.Dispose();
        Log("AI Music Studio Desktop đã khởi động.");
        Log("Nhập URL Backend và API Key, sau đó bấm Kết nối Backend.");
    }

    private void BuildLayout()
    {
        var root = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 4, Padding = new Padding(16) };
        root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        root.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        Controls.Add(root);

        var header = new Label { Text = "AI MUSIC STUDIO", Font = new Font("Segoe UI", 20, FontStyle.Bold), AutoSize = true, ForeColor = Color.FromArgb(115, 190, 255), Padding = new Padding(0, 0, 0, 12) };
        root.Controls.Add(header);

        var connectionPanel = new FlowLayoutPanel { Dock = DockStyle.Top, AutoSize = true, WrapContents = true, Padding = new Padding(0, 0, 0, 12) };
        connectionPanel.Controls.AddRange(new Control[] {
            MakeLabel("Backend URL"), _backendUrl, MakeLabel("API Key"), _apiKey, _connect, _connection
        });
        root.Controls.Add(connectionPanel);

        var work = new TableLayoutPanel { Dock = DockStyle.Top, AutoSize = true, ColumnCount = 2, RowCount = 1, Padding = new Padding(0, 8, 0, 14) };
        work.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 50));
        work.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 50));
        var left = new FlowLayoutPanel { Dock = DockStyle.Fill, AutoSize = true, FlowDirection = FlowDirection.TopDown, WrapContents = false };
        var right = new FlowLayoutPanel { Dock = DockStyle.Fill, AutoSize = true, FlowDirection = FlowDirection.TopDown, WrapContents = false };
        left.Controls.Add(Section("1. DỰ ÁN"));
        left.Controls.Add(_projectName);
        left.Controls.Add(_genre);
        left.Controls.Add(_createProject);
        left.Controls.Add(new Label { Text = "Dự án đang chọn", AutoSize = true, Padding = new Padding(0, 8, 0, 2) });
        left.Controls.Add(_projects);
        left.Controls.Add(_refresh);
        right.Controls.Add(Section("2. TÀI NGUYÊN"));
        right.Controls.Add(new Label { Text = "Tệp nhạc", AutoSize = true });
        right.Controls.Add(_audioAssets);
        right.Controls.Add(_uploadAudio);
        right.Controls.Add(new Label { Text = "Ảnh nền", AutoSize = true, Padding = new Padding(0, 8, 0, 2) });
        right.Controls.Add(_imageAssets);
        right.Controls.Add(_uploadImage);
        right.Controls.Add(_analyze);
        right.Controls.Add(_audioInfo);
        work.Controls.Add(left, 0, 0);
        work.Controls.Add(right, 1, 0);
        root.Controls.Add(work);

        var output = new FlowLayoutPanel { Dock = DockStyle.Top, AutoSize = true, WrapContents = true, Padding = new Padding(0, 0, 0, 10) };
        output.Controls.Add(Section("3. KẾT XUẤT VIDEO"));
        output.Controls.Add(MakeLabel("Tỷ lệ khung hình"));
        output.Controls.Add(_aspect);
        output.Controls.Add(_render);
        output.Controls.Add(_progress);
        root.Controls.Add(output);
        root.Controls.Add(_log);
    }

    private static Label MakeLabel(string text) => new() { Text = text, AutoSize = true, Padding = new Padding(0, 7, 4, 0) };
    private static Label Section(string text) => new() { Text = text, AutoSize = true, Font = new Font("Segoe UI", 11, FontStyle.Bold), ForeColor = Color.FromArgb(115, 190, 255), Padding = new Padding(0, 0, 0, 7) };

    private void Log(string message)
    {
        if (InvokeRequired) { BeginInvoke(new Action(() => Log(message))); return; }
        _log.AppendText($"[{DateTime.Now:HH:mm:ss}] {message}{Environment.NewLine}");
    }

    private void SetBusy(bool busy)
    {
        foreach (var button in new[] { _connect, _createProject, _uploadAudio, _uploadImage, _analyze, _render, _refresh })
            button.Enabled = !busy;
        Cursor = busy ? Cursors.WaitCursor : Cursors.Default;
    }

    private async Task ConnectAsync()
    {
        SetBusy(true);
        try
        {
            _api?.Dispose();
            _settings.BackendUrl = _backendUrl.Text.Trim();
            _settings.ApiKey = _apiKey.Text;
            _settings.Save();
            _api = new ApiClient(_settings.BackendUrl, _settings.ApiKey);
            await _api.CheckHealthAsync();
            _connection.Text = "Backend hoạt động";
            _connection.ForeColor = Color.LightGreen;
            Log("Kết nối Backend thành công.");
            await RefreshProjectsAsync();
        }
        catch (Exception ex)
        {
            _connection.Text = "Kết nối thất bại";
            _connection.ForeColor = Color.Salmon;
            Log("Lỗi kết nối: " + ex.Message);
            MessageBox.Show(ex.Message, "Không thể kết nối", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
        finally { SetBusy(false); }
    }

    private async Task CreateProjectAsync()
    {
        if (!EnsureConnected()) return;
        if (string.IsNullOrWhiteSpace(_projectName.Text)) { MessageBox.Show("Nhập tên dự án."); return; }
        try
        {
            var project = await _api!.CreateProjectAsync(new CreateProjectRequest(_projectName.Text.Trim(), _genre.Text, null));
            Log($"Đã tạo dự án: {project.Name} — {project.Id}");
            _projectName.Clear();
            await RefreshProjectsAsync();
            _projects.SelectedItem = ((List<ProjectDto>)_projects.DataSource!).FirstOrDefault(p => p.Id == project.Id);
        }
        catch (Exception ex) { ShowError(ex); }
    }

    private async Task RefreshProjectsAsync()
    {
        if (!EnsureConnected()) return;
        try
        {
            var selectedId = (_projects.SelectedItem as ProjectDto)?.Id;
            var list = await _api!.GetProjectsAsync();
            _projects.DataSource = null;
            _projects.DataSource = list;
            _projects.DisplayMember = nameof(ProjectDto.Name);
            if (selectedId != null) _projects.SelectedItem = list.FirstOrDefault(p => p.Id == selectedId);
            if (_projects.SelectedIndex < 0 && list.Count > 0) _projects.SelectedIndex = 0;
            Log($"Đã tải {list.Count} dự án.");
        }
        catch (Exception ex) { ShowError(ex); }
    }

    private async Task RefreshAssetsAsync()
    {
        if (_api == null || _projects.SelectedItem is not ProjectDto project) return;
        try
        {
            var assets = await _api.GetAssetsAsync(project.Id);
            _audioAssets.DataSource = assets.Where(a => a.Kind == "audio").ToList();
            _imageAssets.DataSource = assets.Where(a => a.Kind == "image").ToList();
            _audioAssets.DisplayMember = nameof(AssetDto.Filename);
            _imageAssets.DisplayMember = nameof(AssetDto.Filename);
            Log($"Dự án có {assets.Count} tài nguyên.");
        }
        catch (Exception ex) { ShowError(ex); }
    }

    private async Task UploadAsync(string kind)
    {
        if (!EnsureConnected() || _projects.SelectedItem is not ProjectDto project) { MessageBox.Show("Hãy chọn dự án trước."); return; }
        using var dialog = new OpenFileDialog
        {
            Title = kind == "audio" ? "Chọn tệp nhạc" : "Chọn ảnh nền",
            Filter = kind == "audio"
                ? "Audio|*.mp3;*.wav;*.m4a;*.flac;*.ogg|All files|*.*"
                : "Images|*.png;*.jpg;*.jpeg;*.webp|All files|*.*"
        };
        if (dialog.ShowDialog(this) != DialogResult.OK) return;
        try
        {
            var asset = await _api!.UploadAssetAsync(project.Id, kind, dialog.FileName);
            Log($"Đã tải lên {kind}: {asset.Filename} — {asset.Id}");
            await RefreshAssetsAsync();
            var combo = kind == "audio" ? _audioAssets : _imageAssets;
            combo.SelectedItem = ((List<AssetDto>)combo.DataSource!).FirstOrDefault(a => a.Id == asset.Id);
        }
        catch (Exception ex) { ShowError(ex); }
    }

    private async Task AnalyzeAsync()
    {
        if (!EnsureConnected() || _audioAssets.SelectedItem is not AssetDto audio) { MessageBox.Show("Chọn tệp nhạc trước."); return; }
        try
        {
            var result = await _api!.AnalyzeAsync(audio.Id);
            _audioInfo.Text = $"Thời lượng: {TimeSpan.FromSeconds(result.DurationSeconds):hh\\:mm\\:ss} | BPM ước tính: {result.Bpm:0.0}";
            Log($"Phân tích hoàn tất: {result.DurationSeconds:0.0}s, BPM {result.Bpm:0.0}");
        }
        catch (Exception ex) { ShowError(ex); }
    }

    private async Task RenderAsync()
    {
        if (!EnsureConnected() || _projects.SelectedItem is not ProjectDto project ||
            _audioAssets.SelectedItem is not AssetDto audio || _imageAssets.SelectedItem is not AssetDto image)
        {
            MessageBox.Show("Cần chọn dự án, tệp nhạc và ảnh nền trước khi kết xuất.");
            return;
        }

        SetBusy(true);
        _progress.Value = 0;
        try
        {
            var job = await _api!.CreateRenderAsync(new CreateRenderRequest(project.Id, audio.Id, image.Id, _aspect.Text));
            Log($"Đã gửi yêu cầu render: {job.Id}");
            while (true)
            {
                await Task.Delay(2500);
                job = await _api.GetRenderJobAsync(job.Id);
                _progress.Value = Math.Clamp(job.Progress, 0, 100);
                Log($"Render {job.Id}: {job.Status} — {job.Progress}%");
                if (job.Status == "completed") break;
                if (job.Status == "failed")
                    throw new InvalidOperationException(job.Error ?? "Render thất bại, không có chi tiết lỗi.");
            }

            using var save = new SaveFileDialog { Filter = "MP4 Video|*.mp4", FileName = $"AI-Music-Studio-{DateTime.Now:yyyyMMdd-HHmm}.mp4" };
            if (save.ShowDialog(this) == DialogResult.OK)
            {
                await _api.DownloadRenderAsync(job.Id, save.FileName);
                Log("Đã tải video: " + save.FileName);
                MessageBox.Show("Kết xuất và tải video hoàn tất.", "Thành công", MessageBoxButtons.OK, MessageBoxIcon.Information);
            }
        }
        catch (Exception ex) { ShowError(ex); }
        finally { SetBusy(false); }
    }

    private bool EnsureConnected()
    {
        if (_api != null) return true;
        MessageBox.Show("Hãy kết nối Backend trước.");
        return false;
    }

    private void ShowError(Exception ex)
    {
        Log("Lỗi: " + ex.Message);
        MessageBox.Show(ex.Message, "AI Music Studio", MessageBoxButtons.OK, MessageBoxIcon.Warning);
    }
}

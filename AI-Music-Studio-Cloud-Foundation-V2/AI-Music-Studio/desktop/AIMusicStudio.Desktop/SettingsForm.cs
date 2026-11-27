using System.Drawing;
using System.Windows.Forms;

namespace AIMusicStudio.Desktop;

/// <summary>Backend URL + API key dialog.</summary>
public sealed class SettingsForm : Form
{
    private readonly TextBox _url = new() { Width = 380 };
    private readonly TextBox _key = new() { Width = 380, UseSystemPasswordChar = true };

    public string BackendUrl => _url.Text.Trim();
    public string ApiKey => _key.Text;

    public SettingsForm(AppSettings settings)
    {
        Text = "Cài đặt kết nối";
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = MinimizeBox = false;
        StartPosition = FormStartPosition.CenterParent;
        BackColor = Theme.Surface;
        ForeColor = Theme.Text;
        Font = Theme.Body;
        ClientSize = new Size(440, 270);
        _url.Text = settings.BackendUrl;
        _key.Text = settings.ApiKey;
        foreach (var tb in new[] { _url, _key })
        {
            tb.BackColor = Theme.Surface2; tb.ForeColor = Theme.Text; tb.BorderStyle = BorderStyle.FixedSingle;
            tb.Margin = new Padding(0, 0, 0, 14);
        }

        var ok = new RoundButton("Lưu và kết nối", ButtonKind.Primary) { DialogResult = DialogResult.OK };
        var cancel = new RoundButton("Hủy") { DialogResult = DialogResult.Cancel };
        var buttons = new FlowLayoutPanel { AutoSize = true, FlowDirection = FlowDirection.LeftToRight, BackColor = Theme.Surface, Margin = new Padding(0, 6, 0, 0) };
        buttons.Controls.AddRange(new Control[] { ok, cancel });

        var flow = new FlowLayoutPanel { Dock = DockStyle.Fill, FlowDirection = FlowDirection.TopDown, WrapContents = false, Padding = new Padding(24, 20, 24, 10), BackColor = Theme.Surface };
        flow.Controls.Add(Theme.Label("Địa chỉ Backend", Theme.Bold));
        flow.Controls.Add(_url);
        flow.Controls.Add(Theme.Label("API Key", Theme.Bold));
        flow.Controls.Add(_key);
        flow.Controls.Add(buttons);
        Controls.Add(flow);
        AcceptButton = ok;
        CancelButton = cancel;
    }
}

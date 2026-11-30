using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace AIMusicStudio.Desktop;

/// <summary>Colours, fonts and the custom-drawn controls of the dark studio theme.</summary>
public static class Theme
{
    public static readonly Color Bg = Color.FromArgb(13, 16, 28);
    public static readonly Color Surface = Color.FromArgb(22, 26, 44);
    public static readonly Color Surface2 = Color.FromArgb(31, 36, 60);
    public static readonly Color Border = Color.FromArgb(44, 50, 82);
    public static readonly Color Accent = Color.FromArgb(124, 92, 255);
    public static readonly Color Accent2 = Color.FromArgb(34, 211, 238);
    public static readonly Color Text = Color.FromArgb(232, 234, 245);
    public static readonly Color Muted = Color.FromArgb(140, 146, 172);
    public static readonly Color Success = Color.FromArgb(52, 211, 153);
    public static readonly Color Warn = Color.FromArgb(251, 191, 36);
    public static readonly Color Error = Color.FromArgb(248, 113, 113);

    public static readonly Font Body = new("Segoe UI", 10f);
    public static readonly Font Small = new("Segoe UI", 9f);
    public static readonly Font Bold = new("Segoe UI Semibold", 10.5f);
    public static readonly Font H1 = new("Segoe UI Semibold", 20f);
    public static readonly Font H2 = new("Segoe UI Semibold", 14f);
    public static readonly Font Big = new("Segoe UI Semibold", 26f);
    public static readonly Font Mono = new("Consolas", 9f);

    public static GraphicsPath Rounded(Rectangle r, int radius)
    {
        var path = new GraphicsPath();
        int d = Math.Max(1, radius * 2);
        path.AddArc(r.X, r.Y, d, d, 180, 90);
        path.AddArc(r.Right - d, r.Y, d, d, 270, 90);
        path.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90);
        path.AddArc(r.X, r.Bottom - d, d, d, 90, 90);
        path.CloseFigure();
        return path;
    }

    public static Label Label(string text, Font? font = null, Color? color = null, int maxWidth = 0) => new()
    {
        Text = text, AutoSize = true, UseMnemonic = false, Font = font ?? Body, ForeColor = color ?? Text, BackColor = Color.Transparent,
        MaximumSize = maxWidth > 0 ? new Size(maxWidth, 0) : Size.Empty, Margin = new Padding(0, 0, 0, 6)
    };
}

/// <summary>Dark drop-down list (owner-drawn so the closed box and the list match the theme).</summary>
public sealed class DarkComboBox : ComboBox
{
    public DarkComboBox()
    {
        DropDownStyle = ComboBoxStyle.DropDownList;
        DrawMode = DrawMode.OwnerDrawFixed;
        FlatStyle = FlatStyle.Flat;
        BackColor = Theme.Surface2;
        ForeColor = Theme.Text;
        Font = Theme.Body;
        ItemHeight = 26;
    }

    protected override void OnDrawItem(DrawItemEventArgs e)
    {
        var selected = (e.State & DrawItemState.Selected) != 0 && (e.State & DrawItemState.ComboBoxEdit) == 0;
        using var bg = new SolidBrush(selected ? Theme.Accent : Theme.Surface2);
        e.Graphics.FillRectangle(bg, e.Bounds);
        if (e.Index >= 0)
            TextRenderer.DrawText(e.Graphics, GetItemText(Items[e.Index]), Font, Rectangle.Inflate(e.Bounds, -6, 0),
                selected ? Color.White : Theme.Text, TextFormatFlags.VerticalCenter | TextFormatFlags.Left | TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix);
    }
}

public enum ButtonKind { Primary, Secondary, Ghost }

/// <summary>Rounded, flat button with hover/pressed states.</summary>
public sealed class RoundButton : Button
{
    private bool _hover, _down;
    public ButtonKind Kind { get; set; }

    public RoundButton(string text, ButtonKind kind = ButtonKind.Secondary)
    {
        SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer |
                 ControlStyles.SupportsTransparentBackColor, true);
        Kind = kind;
        Text = text;
        Font = Theme.Bold;
        Cursor = Cursors.Hand;
        FlatStyle = FlatStyle.Flat;
        FlatAppearance.BorderSize = 0;
        BackColor = Color.Transparent;
        Margin = new Padding(0, 0, 10, 10);
        var size = TextRenderer.MeasureText(text, Font);
        Size = new Size(size.Width + 36, 40);
    }

    protected override void OnMouseEnter(EventArgs e) { _hover = true; Invalidate(); base.OnMouseEnter(e); }
    protected override void OnMouseLeave(EventArgs e) { _hover = false; _down = false; Invalidate(); base.OnMouseLeave(e); }
    protected override void OnMouseDown(MouseEventArgs e) { _down = true; Invalidate(); base.OnMouseDown(e); }
    protected override void OnMouseUp(MouseEventArgs e) { _down = false; Invalidate(); base.OnMouseUp(e); }
    protected override void OnEnabledChanged(EventArgs e) { Invalidate(); base.OnEnabledChanged(e); }

    protected override void OnPaint(PaintEventArgs e)
    {
        var g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.Clear(Parent?.BackColor ?? Theme.Surface);
        var rect = new Rectangle(0, 0, Width - 1, Height - 1);
        Color fill = Kind switch
        {
            ButtonKind.Primary => Theme.Accent,
            ButtonKind.Secondary => Theme.Surface2,
            _ => Parent?.BackColor ?? Theme.Surface,
        };
        if (!Enabled) fill = Color.FromArgb(40, 44, 66);
        else if (_down) fill = ControlPaint.Dark(fill, 0.1f);
        else if (_hover) fill = ControlPaint.Light(fill, Kind == ButtonKind.Primary ? 0.25f : 0.35f);

        using var path = Theme.Rounded(rect, 10);
        if (Kind == ButtonKind.Primary && Enabled)
        {
            using var brush = new LinearGradientBrush(rect, fill, ControlPaint.Light(Theme.Accent2, _hover ? 0.1f : 0f), 0f);
            var blend = new ColorBlend { Positions = new[] { 0f, 0.65f, 1f }, Colors = new[] { fill, fill, Color.FromArgb(70, 150, 255) } };
            brush.InterpolationColors = blend;
            g.FillPath(brush, path);
        }
        else
        {
            using var brush = new SolidBrush(fill);
            g.FillPath(brush, path);
            if (Kind != ButtonKind.Primary)
            {
                using var pen = new Pen(Theme.Border);
                g.DrawPath(pen, path);
            }
        }
        var color = Enabled ? (Kind == ButtonKind.Primary ? Color.White : Theme.Text) : Theme.Muted;
        TextRenderer.DrawText(g, Text, Font, rect, color,
            TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.SingleLine | TextFormatFlags.NoPrefix);
        if (Focused && ShowFocusCues)
        {
            using var pen = new Pen(Theme.Accent2, 1.5f);
            using var inner = Theme.Rounded(Rectangle.Inflate(rect, -2, -2), 8);
            g.DrawPath(pen, inner);
        }
    }
}

/// <summary>Rounded surface panel.</summary>
public sealed class Card : Panel
{
    public Card()
    {
        SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
        BackColor = Theme.Surface;
        ForeColor = Theme.Text;
        Padding = new Padding(22, 18, 22, 14);
        Margin = new Padding(0, 0, 0, 16);
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        var g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.Clear(Parent?.BackColor ?? Theme.Bg);
        var rect = new Rectangle(0, 0, Width - 1, Height - 1);
        using var path = Theme.Rounded(rect, 14);
        using var brush = new SolidBrush(BackColor);
        using var pen = new Pen(Theme.Border);
        g.FillPath(brush, path);
        g.DrawPath(pen, path);
    }
}

public enum StepState { Pending, Active, Running, Done, Error }

/// <summary>One entry of the left-hand step list.</summary>
public sealed class StepItem : Control
{
    private bool _hover;
    public int Number { get; }
    public string Title { get; }
    public string Subtitle { get; set; }
    private StepState _state;
    public StepState State { get => _state; set { _state = value; Invalidate(); } }
    private bool _selected;
    public bool Selected { get => _selected; set { _selected = value; Invalidate(); } }

    public StepItem(int number, string title, string subtitle)
    {
        SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
        Number = number; Title = title; Subtitle = subtitle;
        Height = 68;
        Cursor = Cursors.Hand;
        Margin = new Padding(0, 0, 0, 6);
    }

    protected override void OnMouseEnter(EventArgs e) { _hover = true; Invalidate(); base.OnMouseEnter(e); }
    protected override void OnMouseLeave(EventArgs e) { _hover = false; Invalidate(); base.OnMouseLeave(e); }

    protected override void OnPaint(PaintEventArgs e)
    {
        var g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.Clear(Parent?.BackColor ?? Theme.Bg);
        var rect = new Rectangle(0, 0, Width - 1, Height - 1);
        if (Selected || _hover)
        {
            using var path = Theme.Rounded(rect, 12);
            using var brush = new SolidBrush(Selected ? Theme.Surface2 : Theme.Surface);
            g.FillPath(brush, path);
            if (Selected)
            {
                using var bar = new SolidBrush(Theme.Accent);
                g.FillRectangle(bar, 0, 14, 3, Height - 28);
            }
        }

        var circle = new Rectangle(16, (Height - 34) / 2, 34, 34);
        Color ring = State switch
        {
            StepState.Done => Theme.Success,
            StepState.Running => Theme.Accent2,
            StepState.Error => Theme.Error,
            StepState.Active => Theme.Accent,
            _ => Theme.Border,
        };
        using (var fill = new SolidBrush(State is StepState.Done or StepState.Active or StepState.Running or StepState.Error ? ring : Theme.Surface2))
            g.FillEllipse(fill, circle);
        string mark = State switch { StepState.Done => "✓", StepState.Error => "!", StepState.Running => "…", _ => Number.ToString() };
        TextRenderer.DrawText(g, mark, Theme.Bold, circle, State == StepState.Pending ? Theme.Muted : Color.White,
            TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter);

        var textX = circle.Right + 14;
        TextRenderer.DrawText(g, Title, Theme.Bold, new Point(textX, 14), Selected ? Color.White : Theme.Text, TextFormatFlags.NoPrefix);
        TextRenderer.DrawText(g, Subtitle, Theme.Small, new Rectangle(textX, 36, Width - textX - 8, 20), Theme.Muted,
            TextFormatFlags.EndEllipsis | TextFormatFlags.SingleLine | TextFormatFlags.NoPrefix);
    }
}

/// <summary>Thin rounded progress bar.</summary>
public sealed class SlimProgress : Control
{
    private int _value;
    public int Value { get => _value; set { _value = Math.Clamp(value, 0, 100); Invalidate(); } }

    public SlimProgress()
    {
        SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
        Height = 10;
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        var g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.Clear(Parent?.BackColor ?? Theme.Surface);
        var rect = new Rectangle(0, 0, Width - 1, Height - 1);
        using (var track = Theme.Rounded(rect, Height / 2))
        using (var brush = new SolidBrush(Theme.Surface2))
            g.FillPath(brush, track);
        if (Value <= 0) return;
        var w = Math.Max(Height, (int)(rect.Width * Value / 100.0));
        var bar = new Rectangle(0, 0, w, rect.Height);
        using var path = Theme.Rounded(bar, Height / 2);
        using var grad = new LinearGradientBrush(new Rectangle(0, 0, Math.Max(1, rect.Width), rect.Height), Theme.Accent, Theme.Accent2, 0f);
        g.FillPath(grad, path);
    }
}

/// <summary>Small rounded label used for provider / status badges.</summary>
public sealed class Badge : Label
{
    public Color Tone { get; set; } = Theme.Muted;

    public Badge(string text)
    {
        SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.SupportsTransparentBackColor, true);
        Text = text; Font = Theme.Small; AutoSize = false; Height = 26;
        Margin = new Padding(0, 0, 8, 0);
        FitWidth();
    }

    public void Set(string text, Color tone) { Text = text; Tone = tone; FitWidth(); Invalidate(); }
    private void FitWidth() => Width = TextRenderer.MeasureText(Text, Font).Width + 26;

    protected override void OnPaint(PaintEventArgs e)
    {
        var g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.Clear(Parent?.BackColor ?? Theme.Bg);
        var rect = new Rectangle(0, 0, Width - 1, Height - 1);
        using var path = Theme.Rounded(rect, Height / 2);
        using var brush = new SolidBrush(Color.FromArgb(38, Tone));
        using var pen = new Pen(Color.FromArgb(110, Tone));
        g.FillPath(brush, path);
        g.DrawPath(pen, path);
        using var dot = new SolidBrush(Tone);
        g.FillEllipse(dot, 10, Height / 2 - 3, 6, 6);
        TextRenderer.DrawText(g, Text, Font, new Rectangle(20, 0, Width - 22, Height), Theme.Text,
            TextFormatFlags.VerticalCenter | TextFormatFlags.Left | TextFormatFlags.SingleLine);
    }
}

/// <summary>Dark project list. The selected row shows a red "Xóa" pill; clicking it raises DeleteClicked.</summary>
public sealed class ProjectListBox : ListBox
{
    private const int WM_LBUTTONDOWN = 0x0201;
    private int _prevSelected = -1, _hoverPill = -1;
    public event Action<object>? DeleteClicked;

    public ProjectListBox()
    {
        DrawMode = DrawMode.OwnerDrawFixed;
        ItemHeight = 34;
        BorderStyle = BorderStyle.None;
        BackColor = Theme.Surface;
        ForeColor = Theme.Text;
        Font = Theme.Body;
        IntegralHeight = false;
        SetStyle(ControlStyles.OptimizedDoubleBuffer, true);
    }

    private Rectangle PillRect(int index)
    {
        var r = GetItemRectangle(index);
        return new Rectangle(r.Right - 52, r.Top + 6, 44, r.Height - 12);
    }

    protected override void WndProc(ref Message m)
    {
        if (m.Msg == WM_LBUTTONDOWN) _prevSelected = SelectedIndex;  // selection before this click
        base.WndProc(ref m);
    }

    protected override void OnMouseUp(MouseEventArgs e)
    {
        base.OnMouseUp(e);
        int i = IndexFromPoint(e.Location);
        if (e.Button == MouseButtons.Left && i >= 0 && i == SelectedIndex && i == _prevSelected
            && PillRect(i).Contains(e.Location) && Enabled)
            DeleteClicked?.Invoke(Items[i]);
    }

    protected override void OnMouseMove(MouseEventArgs e)
    {
        base.OnMouseMove(e);
        int i = IndexFromPoint(e.Location);
        int hover = i >= 0 && i == SelectedIndex && PillRect(i).Contains(e.Location) ? i : -1;
        Cursor = hover >= 0 ? Cursors.Hand : Cursors.Default;
        if (hover != _hoverPill) { _hoverPill = hover; Invalidate(); }
    }

    protected override void OnMouseLeave(EventArgs e)
    {
        base.OnMouseLeave(e);
        if (_hoverPill >= 0) { _hoverPill = -1; Invalidate(); }
    }

    protected override void OnSelectedIndexChanged(EventArgs e) { base.OnSelectedIndexChanged(e); Invalidate(); }

    protected override void OnDrawItem(DrawItemEventArgs e)
    {
        if (e.Index < 0) return;
        var g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        bool sel = (e.State & DrawItemState.Selected) != 0;
        using (var bg = new SolidBrush(sel ? Theme.Surface2 : Theme.Surface)) g.FillRectangle(bg, e.Bounds);
        if (sel) using (var bar = new SolidBrush(Theme.Accent)) g.FillRectangle(bar, e.Bounds.Left, e.Bounds.Top + 6, 3, e.Bounds.Height - 12);
        int textRight = sel ? e.Bounds.Right - 58 : e.Bounds.Right - 6;
        TextRenderer.DrawText(g, GetItemText(Items[e.Index]), Font,
            new Rectangle(e.Bounds.Left + 12, e.Bounds.Top, textRight - e.Bounds.Left - 12, e.Bounds.Height),
            sel ? Color.White : Theme.Text,
            TextFormatFlags.VerticalCenter | TextFormatFlags.Left | TextFormatFlags.SingleLine | TextFormatFlags.EndEllipsis);
        if (!sel) return;
        var pill = PillRect(e.Index);
        bool hot = _hoverPill == e.Index;
        using var path = Theme.Rounded(pill, pill.Height / 2);
        using var fill = new SolidBrush(hot ? Theme.Error : Color.FromArgb(45, Theme.Error));
        using var pen = new Pen(Color.FromArgb(150, Theme.Error));
        g.FillPath(fill, path);
        g.DrawPath(pen, path);
        TextRenderer.DrawText(g, "Xóa", Theme.Small, pill, hot ? Color.White : Theme.Error,
            TextFormatFlags.VerticalCenter | TextFormatFlags.HorizontalCenter | TextFormatFlags.SingleLine);
    }
}

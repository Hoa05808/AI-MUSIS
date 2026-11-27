using System.Drawing;
using System.Drawing.Imaging;

namespace AIMusicStudio.Desktop;

internal static class Program
{
    [STAThread]
    static void Main(string[] args)
    {
        ApplicationConfiguration.Initialize();
        if (args.Length == 2 && args[0] == "--screenshot")
        {
            SaveScreenshots(args[1]);
            return;
        }
        Application.Run(new MainForm());
    }

    /// <summary>Developer aid: renders each page with sample data to PNG files (no backend needed).</summary>
    private static void SaveScreenshots(string folder)
    {
        Directory.CreateDirectory(folder);
        var state = new StudioStateDto
        {
            Project = new ProjectDto { Id = "preview", Name = "Đêm Nay Không Ngủ", Genre = "Vinahouse" },
            Brief = new BriefDto
            {
                Title = "Đêm Nay Không Ngủ", Genre = "Vinahouse", Bpm = 132, Mood = "sôi động, phấn khích",
                City = "Tokyo", Country = "Nhật Bản", Source = "claude",
                MusicPrompt = "Energetic Vietnamese vinahouse dance track, punchy four-on-the-floor kick, rolling bassline, bright synth lead hook, instrumental",
                Reasoning = "Vinahouse remix chiếm 3/8 video hot nhất tuần; phố đêm neon Tokyo hợp nhịp 132 BPM.",
            },
            Trends = new TrendsDto
            {
                Source = "sample", Region = "VN", Mode = "auto", SelectedGenre = "Vinahouse",
                GenreScores = new()
                {
                    new() { Genre = "Vinahouse", Views = 9_400_000, TopTitle = "Nonstop Vinahouse 2026 - Bass Cực Căng Bay Phòng" },
                    new() { Genre = "Lofi Chill", Views = 7_100_000, TopTitle = "Lofi Chill Việt - Nhạc Thư Giãn Học Bài Mùa Mưa" },
                    new() { Genre = "Rap / Hip-hop", Views = 5_300_000, TopTitle = "Rap Việt Mới - Trap Beat Cực Chất" },
                    new() { Genre = "V-Pop", Views = 4_800_000, TopTitle = "V-Pop Hit Mùa Hè - Nhạc Trẻ Sôi Động" },
                    new() { Genre = "EDM", Views = 3_900_000, TopTitle = "EDM Festival Mix 2026" },
                    new() { Genre = "Ballad", Views = 2_600_000, TopTitle = "Ballad Buồn Tâm Trạng - Acoustic Cover" },
                },
                Items = new()
                {
                    new() { Title = "Nonstop Vinahouse 2026 - Bass Cực Căng Bay Phòng", Views = 4200000 },
                    new() { Title = "Lofi Chill Việt - Nhạc Thư Giãn Học Bài Mùa Mưa", Views = 2900000 },
                    new() { Title = "Remix DJ Hot TikTok - Vinahouse Mới Nhất", Views = 2600000 },
                    new() { Title = "Ballad Buồn Tâm Trạng - Acoustic Cover", Views = 1800000 },
                },
            },
            Street = new StreetDto { Source = "pexels", City = "Tokyo", Credit = "Pexels creator", Clips = 3 },
            MusicSource = "demo", Step = "rendering",
            Assets = new() { new AssetDto { Id = "a", Kind = "audio", Filename = "x.wav" }, new AssetDto { Id = "v", Kind = "video", Filename = "x.mp4" } },
            Render = new RenderJobDto { Id = "r", Status = "running", Progress = 62 },
            Renders = new()
            {
                new RenderJobDto { Id = "r1", Aspect = "16:9", Status = "completed", Progress = 100 },
                new RenderJobDto { Id = "r2", Aspect = "9:16", Status = "running", Progress = 24 },
            },
        };
        using var form = new MainForm { PreviewMode = true, StartPosition = FormStartPosition.Manual, Location = new Point(-4000, -4000), ShowInTaskbar = false };
        form.Show();
        for (int page = 0; page < 4; page++)
        {
            form.ShowPreview(state, page);
            for (int i = 0; i < 5; i++) Application.DoEvents();
            using var bmp = new Bitmap(form.Width, form.Height);
            form.DrawToBitmap(bmp, new Rectangle(0, 0, form.Width, form.Height));
            bmp.Save(Path.Combine(folder, $"page{page + 1}.png"), ImageFormat.Png);
        }
        form.Close();
    }
}

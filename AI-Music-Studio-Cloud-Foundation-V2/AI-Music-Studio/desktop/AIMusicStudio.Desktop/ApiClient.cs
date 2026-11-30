using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;

namespace AIMusicStudio.Desktop;

public sealed class ApiClient : IDisposable
{
    private readonly HttpClient _http;
    // Backend uses snake_case JSON (project_id, duration_seconds, download_url...).
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNameCaseInsensitive = true,
        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
    };

    public ApiClient(string baseUrl, string apiKey)
    {
        var normalized = baseUrl.Trim().TrimEnd('/') + "/";
        _http = new HttpClient { BaseAddress = new Uri(normalized), Timeout = TimeSpan.FromMinutes(30) };
        _http.DefaultRequestHeaders.Add("X-API-Key", apiKey);
    }

    public async Task<bool> CheckHealthAsync(CancellationToken ct = default)
    {
        using var response = await _http.GetAsync("health", ct);
        response.EnsureSuccessStatusCode();
        return true;
    }

    public async Task<List<ProjectDto>> GetProjectsAsync(CancellationToken ct = default)
        => await GetAsync<List<ProjectDto>>("api/projects", ct) ?? new();

    public async Task<ProjectDto> CreateProjectAsync(CreateProjectRequest request, CancellationToken ct = default)
        => await PostAsync<ProjectDto>("api/projects", request, ct);

    public async Task<List<AssetDto>> GetAssetsAsync(string projectId, CancellationToken ct = default)
        => await GetAsync<List<AssetDto>>($"api/projects/{Uri.EscapeDataString(projectId)}/assets", ct) ?? new();

    public async Task<AssetDto> UploadAssetAsync(string projectId, string kind, string filePath, CancellationToken ct = default)
    {
        using var form = new MultipartFormDataContent();
        await using var stream = File.OpenRead(filePath);
        using var file = new StreamContent(stream);
        file.Headers.ContentType = new MediaTypeHeaderValue(GetMimeType(filePath));
        form.Add(file, "file", Path.GetFileName(filePath));
        using var response = await _http.PostAsync(
            $"api/projects/{Uri.EscapeDataString(projectId)}/assets?kind={Uri.EscapeDataString(kind)}", form, ct);
        await EnsureSuccessAsync(response);
        return (await response.Content.ReadFromJsonAsync<AssetDto>(JsonOptions, ct))
            ?? throw new InvalidOperationException("Backend returned an empty upload response.");
    }

    public async Task<AudioAnalysisDto> AnalyzeAsync(string assetId, CancellationToken ct = default)
        => await PostEmptyAsync<AudioAnalysisDto>($"api/assets/{Uri.EscapeDataString(assetId)}/analyze", ct);

    public async Task<RenderJobDto> CreateRenderAsync(CreateRenderRequest request, CancellationToken ct = default)
        => await PostAsync<RenderJobDto>("api/render-jobs", request, ct);

    public async Task<RenderJobDto> GetRenderJobAsync(string jobId, CancellationToken ct = default)
        => await GetAsync<RenderJobDto>($"api/render-jobs/{Uri.EscapeDataString(jobId)}", ct)
           ?? throw new InvalidOperationException("Render job not found.");

    public Task DownloadRenderAsync(string jobId, string destination, CancellationToken ct = default)
        => DownloadAsync($"api/render-jobs/{Uri.EscapeDataString(jobId)}/download", destination, ct);

    public Task DownloadAssetAsync(string assetId, string destination, CancellationToken ct = default)
        => DownloadAsync($"api/assets/{Uri.EscapeDataString(assetId)}/file", destination, ct);

    // ---- AI studio ----
    public Task<ProvidersDto> GetProvidersAsync(CancellationToken ct = default)
        => GetAsync<ProvidersDto>("api/studio/providers", ct);

    public Task<StudioStateDto> CreateStudioProjectAsync(string region, string? genre, string style, CancellationToken ct = default)
        => PostAsync<StudioStateDto>("api/studio/projects", new { Region = region, Genre = genre, Style = style }, ct);

    public Task<StudioStateDto> GetStudioStateAsync(string projectId, CancellationToken ct = default)
        => GetAsync<StudioStateDto>($"api/studio/projects/{Uri.EscapeDataString(projectId)}", ct);

    public Task<StudioStateDto> MakeMusicAsync(string projectId, string vocals, bool newLyrics, CancellationToken ct = default)
        => PostAsync<StudioStateDto>($"api/studio/projects/{Uri.EscapeDataString(projectId)}/music",
            new { Vocals = vocals, NewLyrics = newLyrics }, ct);

    public Task<StudioStateDto> MakeStreetAsync(string projectId, string aspect, bool newCity, CancellationToken ct = default)
        => PostAsync<StudioStateDto>($"api/studio/projects/{Uri.EscapeDataString(projectId)}/street?new_city={(newCity ? "true" : "false")}",
            new { Aspect = aspect }, ct);

    public Task<StudioStateDto> StartStudioRenderAsync(string projectId, string aspect, string style, CancellationToken ct = default)
        => PostAsync<StudioStateDto>($"api/studio/projects/{Uri.EscapeDataString(projectId)}/render", new { Aspect = aspect, Style = style }, ct);

    public Task<StudioStateDto> StartAutoAsync(string region, string aspect, string? genre, string style, string vocals, CancellationToken ct = default)
        => PostAsync<StudioStateDto>("api/studio/auto", new { Region = region, Aspect = aspect, Genre = genre, Style = style, Vocals = vocals }, ct);

    public Task<ActiveDto> GetActiveAsync(CancellationToken ct = default)
        => GetAsync<ActiveDto>("api/studio/active", ct);

    public async Task DeleteStudioProjectAsync(string projectId, CancellationToken ct = default)
    {
        using var response = await _http.DeleteAsync($"api/studio/projects/{Uri.EscapeDataString(projectId)}", ct);
        await EnsureSuccessAsync(response);
    }

    private async Task DownloadAsync(string path, string destination, CancellationToken ct)
    {
        using var response = await _http.GetAsync(path, HttpCompletionOption.ResponseHeadersRead, ct);
        await EnsureSuccessAsync(response);
        await using var input = await response.Content.ReadAsStreamAsync(ct);
        await using var output = File.Create(destination);
        await input.CopyToAsync(output, ct);
    }

    private async Task<T> GetAsync<T>(string path, CancellationToken ct)
    {
        using var response = await _http.GetAsync(path, ct);
        await EnsureSuccessAsync(response);
        return (await response.Content.ReadFromJsonAsync<T>(JsonOptions, ct))
            ?? throw new InvalidOperationException("Backend returned an empty response.");
    }

    private async Task<T> PostAsync<T>(string path, object body, CancellationToken ct)
    {
        using var response = await _http.PostAsJsonAsync(path, body, JsonOptions, ct);
        await EnsureSuccessAsync(response);
        return (await response.Content.ReadFromJsonAsync<T>(JsonOptions, ct))
            ?? throw new InvalidOperationException("Backend returned an empty response.");
    }

    private async Task<T> PostEmptyAsync<T>(string path, CancellationToken ct)
    {
        using var response = await _http.PostAsync(path, content: null, ct);
        await EnsureSuccessAsync(response);
        return (await response.Content.ReadFromJsonAsync<T>(JsonOptions, ct))
            ?? throw new InvalidOperationException("Backend returned an empty response.");
    }

    private static async Task EnsureSuccessAsync(HttpResponseMessage response)
    {
        if (response.IsSuccessStatusCode) return;
        var body = await response.Content.ReadAsStringAsync();
        string message;
        try
        {
            using var doc = JsonDocument.Parse(body);
            message = doc.RootElement.TryGetProperty("detail", out var detail) ? detail.ToString() : body;
        }
        catch { message = body; }
        throw new HttpRequestException($"Backend trả lỗi {(int)response.StatusCode}: {message}");
    }

    private static string GetMimeType(string path) => Path.GetExtension(path).ToLowerInvariant() switch
    {
        ".mp3" => "audio/mpeg", ".wav" => "audio/wav", ".m4a" => "audio/mp4",
        ".flac" => "audio/flac", ".ogg" => "audio/ogg", ".png" => "image/png",
        ".jpg" or ".jpeg" => "image/jpeg", ".webp" => "image/webp", _ => "application/octet-stream"
    };

    public void Dispose() => _http.Dispose();
}

public sealed record CreateProjectRequest(string Name, string Genre, string? Description);
public sealed record CreateRenderRequest(string ProjectId, string AudioAssetId, string ImageAssetId, string Aspect);
public sealed class ProjectDto { public string Id { get; set; } = ""; public string Name { get; set; } = ""; public string Genre { get; set; } = ""; public string Status { get; set; } = ""; public override string ToString() => $"{Name} ({Genre})"; }
public sealed class AssetDto { public string Id { get; set; } = ""; public string Kind { get; set; } = ""; public string Filename { get; set; } = ""; public string LicenseStatus { get; set; } = ""; public override string ToString() => $"{Filename} [{Kind}]"; }
public sealed class AudioAnalysisDto { public double DurationSeconds { get; set; } public double Bpm { get; set; } }
public sealed class ProvidersDto { public string Trends { get; set; } = ""; public string Brief { get; set; } = ""; public string Music { get; set; } = ""; public string Street { get; set; } = ""; }
public sealed class TrendItemDto { public string Title { get; set; } = ""; public string Channel { get; set; } = ""; public long Views { get; set; } }
public sealed class GenreScoreDto { public string Genre { get; set; } = ""; public long Views { get; set; } public string TopTitle { get; set; } = ""; }
public sealed class TrendsDto
{
    public string Source { get; set; } = ""; public string Region { get; set; } = ""; public string Mode { get; set; } = "";
    public string SelectedGenre { get; set; } = ""; public List<GenreScoreDto> GenreScores { get; set; } = new();
    public List<TrendItemDto> Items { get; set; } = new();
}
public sealed class BriefDto
{
    public string Title { get; set; } = ""; public string Genre { get; set; } = ""; public int Bpm { get; set; }
    public string Mood { get; set; } = ""; public string MusicPrompt { get; set; } = ""; public string City { get; set; } = "";
    public string Country { get; set; } = ""; public string StreetSearchQuery { get; set; } = ""; public string Scene { get; set; } = "";
    public string Reasoning { get; set; } = ""; public string Source { get; set; } = "";
    public string VisualStyle { get; set; } = "ring"; public List<string> Palette { get; set; } = new();
    public string Vocals { get; set; } = "none"; public LyricsDto? Lyrics { get; set; }
}
public sealed class LyricsDto { public string Lang { get; set; } = ""; public string Source { get; set; } = ""; public List<LyricSectionDto> Sections { get; set; } = new(); }
public sealed class LyricSectionDto { public string Name { get; set; } = ""; public List<string> Lines { get; set; } = new(); }
public sealed class StreetDto { public string Source { get; set; } = ""; public string City { get; set; } = ""; public string? PageUrl { get; set; } public string? Credit { get; set; } public int Clips { get; set; } public List<string> Cities { get; set; } = new(); }
public sealed class StudioStateDto
{
    public ProjectDto Project { get; set; } = new(); public BriefDto Brief { get; set; } = new(); public TrendsDto Trends { get; set; } = new();
    public StreetDto? Street { get; set; } public string? MusicSource { get; set; } public string Step { get; set; } = "";
    public string? Error { get; set; } public bool Auto { get; set; } public List<AssetDto> Assets { get; set; } = new();
    public RenderJobDto? Render { get; set; }
    public List<RenderJobDto> Renders { get; set; } = new();
}
public sealed class ActiveDto { public int Run { get; set; } public string? ProjectId { get; set; } public string? Kind { get; set; } public string? Step { get; set; } public int Queued { get; set; } }
public sealed class RenderJobDto { public string Aspect { get; set; } = ""; public string Id { get; set; } = ""; public string Status { get; set; } = ""; public int Progress { get; set; } public string? Error { get; set; } public string? DownloadUrl { get; set; } }

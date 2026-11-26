using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;

namespace AIMusicStudio.Desktop;

public sealed class ApiClient : IDisposable
{
    private readonly HttpClient _http;
    private static readonly JsonSerializerOptions JsonOptions = new() { PropertyNameCaseInsensitive = true };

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

    public async Task DownloadRenderAsync(string jobId, string destination, CancellationToken ct = default)
    {
        using var response = await _http.GetAsync($"api/render-jobs/{Uri.EscapeDataString(jobId)}/download",
            HttpCompletionOption.ResponseHeadersRead, ct);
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
public sealed class RenderJobDto { public string Id { get; set; } = ""; public string Status { get; set; } = ""; public int Progress { get; set; } public string? Error { get; set; } public string? DownloadUrl { get; set; } }

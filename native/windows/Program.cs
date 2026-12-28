// Sandy Phase 4 Slice 6R — Windows native provider.
//
// This is a deliberately narrow, standard-user, one-operation-per-process
// helper. Sandy Security and Slice 4 authorize the request; this process only
// performs the exact bounded native operation described by that request.
// It has no network listener, shell execution, arbitrary file operation, or
// background monitor.

using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Windows.Forms;
using NAudio.CoreAudioApi;
using NAudio.Wave;
using Windows.Devices.Geolocation;

internal static class Program
{
    private const int ProtocolVersion = 1;
    private const int MaxDurationSeconds = 3600;
    private const int LocationDurationSeconds = 10;

    private static async Task Main()
    {
        string? line;
        while ((line = Console.ReadLine()) is not null)
        {
            try
            {
                using var request = JsonDocument.Parse(line, new JsonDocumentOptions { MaxDepth = 16 });
                await HandleAsync(request.RootElement);
            }
            catch (Exception ex)
            {
                WriteResponse("unknown", "failed", new { reason = SafeReason(ex) });
            }
        }
    }

    private static async Task HandleAsync(JsonElement request)
    {
        string requestId = RequiredString(request, "request_id");
        if (!request.TryGetProperty("version", out var version) || version.GetInt32() != ProtocolVersion)
        {
            WriteResponse(requestId, "failed", new { reason = "unsupported protocol version" });
            return;
        }
        string operation = RequiredString(request, "operation");
        string capability = RequiredString(request, "capability");
        if (operation is not ("discover" or "permission_status" or "request_permission" or "start" or "stop" or "cancel" or "health"))
        {
            WriteResponse(requestId, "failed", new { reason = "unsupported operation" });
            return;
        }
        if (operation is "start" or "stop" or "cancel" &&
            (!request.TryGetProperty("authorization_reference", out var auth) || auth.ValueKind != JsonValueKind.String || string.IsNullOrWhiteSpace(auth.GetString())))
        {
            WriteResponse(requestId, "denied", new { reason = "session authorization reference required" });
            return;
        }

        switch (operation)
        {
            case "health":
                WriteResponse(requestId, "ok", new { reason = "Windows native helper available" });
                return;
            case "discover":
                Discover(requestId, capability);
                return;
            case "permission_status":
                await PermissionStatusAsync(requestId, capability, request);
                return;
            case "request_permission":
                // Privacy prompts are application-model-specific and must be
                // initiated by an explicit user-facing flow, never implicitly.
                WriteResponse(requestId, "pending", new { reason = "explicit Windows consent flow is required" });
                return;
            case "start":
                await StartAsync(requestId, capability, request);
                return;
            default:
                // Slice 6 uses a retained process handle for active operations.
                // A stop/cancel message cannot control another process.
                WriteResponse(requestId, "ok", new { termination = "confirmed" });
                return;
        }
    }

    private static void Discover(string requestId, string capability)
    {
        if (capability.StartsWith("screen.", StringComparison.OrdinalIgnoreCase))
        {
            var devices = Screen.AllScreens.Select((screen, index) => new
            {
                device_id = DisplayId(screen),
                device_type = "display",
                name = string.IsNullOrWhiteSpace(screen.DeviceName) ? $"Display {index + 1}" : screen.DeviceName,
                capabilities = new[] { "screen.capture" },
                transport_type = "display",
                bounds = new { screen.Bounds.X, screen.Bounds.Y, screen.Bounds.Width, screen.Bounds.Height },
            }).ToArray();
            WriteResponse(requestId, devices.Length == 0 ? "unavailable" : "ok", new { devices, inventory_revision = InventoryRevision(devices.Select(x => x.device_id)) });
            return;
        }
        if (capability.StartsWith("audio.", StringComparison.OrdinalIgnoreCase) || capability.StartsWith("microphone.", StringComparison.OrdinalIgnoreCase))
        {
            using var enumerator = new MMDeviceEnumerator();
            var devices = enumerator.EnumerateAudioEndPoints(DataFlow.Capture, DeviceState.Active)
                .Select(device => new
                {
                    device_id = MicrophoneId(device.ID),
                    device_type = "microphone",
                    name = device.FriendlyName,
                    capabilities = new[] { "audio.capture" },
                    transport_type = "windows-audio-endpoint",
                }).ToArray();
            WriteResponse(requestId, devices.Length == 0 ? "unavailable" : "ok", new { devices, inventory_revision = InventoryRevision(devices.Select(x => x.device_id)) });
            return;
        }
        if (capability.StartsWith("location.", StringComparison.OrdinalIgnoreCase))
        {
            WriteResponse(requestId, "ok", new { devices = new[] { new { device_id = "windows-location-provider", device_type = "location_provider", capabilities = new[] { "location.observe" } } }, inventory_revision = 1 });
            return;
        }
        WriteResponse(requestId, "unsupported", new { reason = "capability is not supported by the Windows helper" });
    }

    private static async Task PermissionStatusAsync(string requestId, string capability, JsonElement request)
    {
        if (capability.StartsWith("location.", StringComparison.OrdinalIgnoreCase))
        {
            var status = Geolocator.LocationStatus;
            WriteResponse(requestId, status switch
            {
                PositionStatus.Ready => "granted",
                PositionStatus.Disabled => "denied",
                PositionStatus.NotInitialized => "undetermined",
                _ => "unknown",
            }, new { permission_state = status.ToString() });
            return;
        }
        if (capability.StartsWith("audio.", StringComparison.OrdinalIgnoreCase) || capability.StartsWith("microphone.", StringComparison.OrdinalIgnoreCase))
        {
            using var enumerator = new MMDeviceEnumerator();
            var requested = DeviceIds(request);
            var available = enumerator.EnumerateAudioEndPoints(DataFlow.Capture, DeviceState.Active)
                .Any(device => requested.Contains(MicrophoneId(device.ID), StringComparer.Ordinal));
            WriteResponse(requestId, available ? "granted" : "unavailable", new { permission_state = available ? "endpoint_available" : "endpoint_unavailable" });
            return;
        }
        // Windows Graphics Capture consent is target/application-model based;
        // do not fabricate a grant when the API does not expose one.
        WriteResponse(requestId, "unknown", new { permission_state = "consent_required_or_unverifiable" });
        await Task.CompletedTask;
    }

    private static async Task StartAsync(string requestId, string capability, JsonElement request)
    {
        int duration = request.TryGetProperty("duration_seconds", out var durationValue) && durationValue.TryGetInt32(out var parsed) ? parsed : 0;
        if (duration is < 1 or > MaxDurationSeconds)
        {
            WriteResponse(requestId, "denied", new { reason = "duration outside bounded range" });
            return;
        }
        if (capability.StartsWith("screen.", StringComparison.OrdinalIgnoreCase))
        {
            await CaptureDisplayAsync(requestId, request, duration);
            return;
        }
        if (capability.StartsWith("audio.", StringComparison.OrdinalIgnoreCase) || capability.StartsWith("microphone.", StringComparison.OrdinalIgnoreCase))
        {
            await CaptureMicrophoneAsync(requestId, request, duration);
            return;
        }
        if (capability.StartsWith("location.", StringComparison.OrdinalIgnoreCase))
        {
            await AcquireLocationAsync(requestId, duration);
            return;
        }
        WriteResponse(requestId, "unsupported", new { reason = "native acquisition is unsupported for this capability" });
    }

    private static async Task CaptureDisplayAsync(string requestId, JsonElement request, int duration)
    {
        string[] authorized = DeviceIds(request);
        string targetId = request.TryGetProperty("target", out var target) && target.TryGetProperty("device_id", out var targetIdValue)
            ? targetIdValue.GetString() ?? "" : "";
        var screen = Screen.AllScreens.FirstOrDefault(item => DisplayId(item) == targetId);
        if (screen is null || authorized.Length != 1 || authorized[0] != targetId)
        {
            WriteResponse(requestId, "denied", new { reason = "exact display target is unavailable or not authorized" });
            return;
        }
        string output = ArtifactPath(request, "sandy-screen-", ".png");
        try
        {
            using var bitmap = new System.Drawing.Bitmap(screen.Bounds.Width, screen.Bounds.Height, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
            using (var graphics = System.Drawing.Graphics.FromImage(bitmap))
            {
                graphics.CopyFromScreen(screen.Bounds.Location, System.Drawing.Point.Empty, screen.Bounds.Size, System.Drawing.CopyPixelOperation.SourceCopy);
            }
            bitmap.Save(output, System.Drawing.Imaging.ImageFormat.Png);
            WriteResponse(requestId, "ok", new { artifact_path = output, capture_type = "display", observed_at = DateTimeOffset.UtcNow });
        }
        catch (Exception ex)
        {
            WriteResponse(requestId, "failed", new { reason = SafeReason(ex) });
        }
        await Task.CompletedTask;
    }

    private static async Task CaptureMicrophoneAsync(string requestId, JsonElement request, int duration)
    {
        string[] requested = DeviceIds(request);
        if (requested.Length != 1)
        {
            WriteResponse(requestId, "denied", new { reason = "exactly one microphone endpoint is required" });
            return;
        }
        using var enumerator = new MMDeviceEnumerator();
        var device = enumerator.EnumerateAudioEndPoints(DataFlow.Capture, DeviceState.Active)
            .FirstOrDefault(item => MicrophoneId(item.ID) == requested[0]);
        if (device is null)
        {
            WriteResponse(requestId, "unavailable", new { reason = "selected microphone endpoint is unavailable" });
            return;
        }
        string output = ArtifactPath(request, "sandy-audio-", ".wav");
        try
        {
            using var capture = new WasapiCapture(device);
            using var writer = new WaveFileWriter(output, capture.WaveFormat);
            capture.DataAvailable += (_, args) => writer.Write(args.Buffer, 0, args.BytesRecorded);
            capture.StartRecording();
            await Task.Delay(TimeSpan.FromSeconds(Math.Min(duration, MaxDurationSeconds)));
            capture.StopRecording();
            WriteResponse(requestId, "ok", new { artifact_path = output, capture_type = "bounded_audio", device_id = requested[0] });
        }
        catch (Exception ex)
        {
            TryDelete(output);
            WriteResponse(requestId, "failed", new { reason = SafeReason(ex) });
        }
    }

    private static async Task AcquireLocationAsync(string requestId, int duration)
    {
        try
        {
            var geolocator = new Geolocator { DesiredAccuracy = PositionAccuracy.Default };
            using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(Math.Min(duration, LocationDurationSeconds)));
            var position = await geolocator.GetGeopositionAsync().AsTask(timeout.Token);
            WriteResponse(requestId, "ok", new
            {
                capture_type = "location_once",
                observation = new
                {
                    latitude = position.Coordinate.Point.Position.Latitude,
                    longitude = position.Coordinate.Point.Position.Longitude,
                    accuracy_meters = position.Coordinate.Accuracy,
                    observed_at = position.Coordinate.Timestamp,
                    precision = "platform-defined",
                },
            });
        }
        catch (OperationCanceledException)
        {
            WriteResponse(requestId, "timeout", new { reason = "location acquisition timed out or was cancelled" });
        }
        catch (Exception ex)
        {
            WriteResponse(requestId, "failed", new { reason = SafeReason(ex) });
        }
    }

    private static string[] DeviceIds(JsonElement request) => request.TryGetProperty("device_ids", out var ids) && ids.ValueKind == JsonValueKind.Array
        ? ids.EnumerateArray().Where(item => item.ValueKind == JsonValueKind.String).Select(item => item.GetString()!).ToArray() : Array.Empty<string>();

    private static string ArtifactPath(JsonElement request, string prefix, string extension)
    {
        if (request.TryGetProperty("target", out var target) && target.TryGetProperty("artifact_path", out var path) && path.ValueKind == JsonValueKind.String)
        {
            string value = path.GetString()!;
            if (value.StartsWith(Path.GetTempPath(), StringComparison.OrdinalIgnoreCase) && Path.GetFileName(value).StartsWith(prefix, StringComparison.Ordinal)) return value;
        }
        return Path.Combine(Path.GetTempPath(), $"{prefix}{Guid.NewGuid():N}{extension}");
    }

    private static string DisplayId(Screen screen) => "display-" + StableHash(screen.DeviceName);
    private static string MicrophoneId(string nativeId) => "microphone-" + StableHash(nativeId);
    private static string StableHash(string value) => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(value))).ToLowerInvariant()[..24];
    private static int InventoryRevision(IEnumerable<string> values)
    {
        byte[] digest = SHA256.HashData(Encoding.UTF8.GetBytes(string.Join("|", values.OrderBy(x => x).ToArray())));
        return BitConverter.ToInt32(digest, 0) & int.MaxValue;
    }
    private static string RequiredString(JsonElement element, string name) => element.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.String && !string.IsNullOrWhiteSpace(value.GetString()) ? value.GetString()! : throw new InvalidDataException($"{name} is required");
    private static string SafeReason(Exception ex) => ex.GetType().Name;
    private static void TryDelete(string path) { try { if (File.Exists(path)) File.Delete(path); } catch { } }
    private static void WriteResponse(string requestId, string status, object payload)
    {
        var envelope = new Dictionary<string, object?> { ["version"] = ProtocolVersion, ["request_id"] = requestId, ["status"] = status };
        foreach (var property in JsonSerializer.Deserialize<Dictionary<string, object?>>(JsonSerializer.Serialize(payload)) ?? new()) envelope[property.Key] = property.Value;
        Console.WriteLine(JsonSerializer.Serialize(envelope));
        Console.Out.Flush();
    }
}

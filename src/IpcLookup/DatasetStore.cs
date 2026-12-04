using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Text.Json;

namespace IpcLookup;

/// <summary>
/// 内嵌数据集：资源名形如 IpcLookup.Resources.data.ipc_2026.01.json.gz
/// 只在首次请求时解压并缓存。
/// </summary>
internal sealed class DatasetStore
{
    private readonly Dictionary<string, byte[]> _cache = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<string, string> _resources = new(StringComparer.OrdinalIgnoreCase);

    public DatasetStore()
    {
        var asm = Assembly.GetExecutingAssembly();
        foreach (var name in asm.GetManifestResourceNames())
        {
            // IpcLookup.Resources.data.ipc_2026.01.json.gz  ->  2026.01
            if (!name.Contains(".Resources.data.ipc_", StringComparison.OrdinalIgnoreCase)) continue;
            var tail = name[(name.LastIndexOf("ipc_", StringComparison.OrdinalIgnoreCase) + 4)..];
            if (tail.EndsWith(".json.gz", StringComparison.OrdinalIgnoreCase))
                tail = tail[..^".json.gz".Length];
            _resources[tail] = name;
        }
    }

    public IReadOnlyList<string> Versions =>
        _resources.Keys.OrderByDescending(v => v, StringComparer.Ordinal).ToList();

    /// <summary>返回某个版本的完整数据集 JSON（UTF-8 文本，未压缩）。</summary>
    public string? GetJson(string version)
    {
        var res = _resources.FirstOrDefault(kv => kv.Key.Equals(version, StringComparison.OrdinalIgnoreCase));
        if (res.Value is null) return null;

        var asm = Assembly.GetExecutingAssembly();
        using var raw = asm.GetManifestResourceStream(res.Value);
        if (raw is null) return null;

        using var gz = new GZipStream(raw, CompressionMode.Decompress);
        using var reader = new StreamReader(gz, System.Text.Encoding.UTF8);
        var json = reader.ReadToEnd();

        // 轻量校验，避免把坏数据送进界面
        try
        {
            using var doc = JsonDocument.Parse(json);
            if (!doc.RootElement.TryGetProperty("records", out _))
                throw new InvalidDataException("数据集缺少 records 字段");
        }
        catch (Exception ex)
        {
            throw new InvalidDataException($"数据集 {version} 解析失败: {ex.Message}", ex);
        }

        return json;
    }

    public byte[]? GetBytes(string version)
    {
        var json = GetJson(version);
        return json is null ? null : System.Text.Encoding.UTF8.GetBytes(json);
    }
}

// FEAT-424 (Unity port M-4): reads a pack with the Unity repo's C# PackReader and compares it with the golden samples
// conformance/golden.py wrote from the same pack with the pipeline's readers. Heights and record values must match
// within 1/256 m, mask bytes exactly, and every count must be equal. Exit 0 on a match, 1 on any mismatch.
//   dotnet run --project conformance/csharp -p:UnityRepo=<checkout> -- <pack_dir> <golden.json>
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using SnowboardAnywhere.Pack;

static class Program
{
    const double Tol = 1.0 / 256;
    static int failures;

    static void Check(bool ok, string what)
    {
        if (ok) return;
        if (failures++ < 20) Console.WriteLine($"  MISMATCH {what}");
    }

    static double? Num(JsonElement e) => e.ValueKind == JsonValueKind.Null ? (double?)null : e.GetDouble();

    static int Main(string[] args)
    {
        if (args.Length != 2) { Console.Error.WriteLine("usage: PackConformance <pack_dir> <golden.json>"); return 2; }
        var pack = PackReader.Load(args[0]);
        using var doc = JsonDocument.Parse(File.ReadAllText(args[1]));
        var g = doc.RootElement;
        Check(pack.Meta.Build == g.GetProperty("build").GetString(), $"build: golden {g.GetProperty("build")}, pack {pack.Meta.Build}");
        pack.LoadAllTiles();

        var sets = new Dictionary<string, HeightSet> { ["fine"] = pack.Fine, ["coarse"] = pack.Coarse, ["mid"] = pack.Mid, ["far"] = pack.Far };
        foreach (var kv in sets.Where(kv => kv.Value != null))
            Check(g.GetProperty("heights").TryGetProperty(kv.Key, out _), $"height set {kv.Key}: C# has it, the golden samples do not");
        foreach (var hs in g.GetProperty("heights").EnumerateObject())
        {
            var set = sets.TryGetValue(hs.Name, out var s) ? s : null;
            Check(set != null, $"height set {hs.Name}: in the golden samples, not in the C# reader");
            if (set == null) continue;
            int n = 0, voids = 0, over = 0;
            double worst = 0;
            foreach (var r in hs.Value.EnumerateArray())
            {
                double x = r[0].GetDouble(), y = r[1].GetDouble();
                double? want = Num(r[2]);
                double got = set.SampleNearest(x, y);
                n++;
                if (want == null || double.IsNaN(got))
                {
                    if (want == null) voids++;
                    Check(want == null && double.IsNaN(got), $"{hs.Name} ({x:R}, {y:R}): Python {want?.ToString("R") ?? "void"}, C# {got:R}");
                    continue;
                }
                double d = Math.Abs(got - want.Value);
                worst = Math.Max(worst, d);
                if (d > Tol) over++;
                Check(d <= Tol, $"{hs.Name} ({x:R}, {y:R}): Python {want:R}, C# {got:R}, off by {d:R} m");
            }
            Console.WriteLine($"heights {hs.Name,-6} {n} reads ({voids} void), max |C# - Python| {worst:G6} m, {over} over 1/256 m");
        }

        var masks = pack.MaskSets().ToDictionary(m => Path.GetFileName(m.Dir));
        foreach (var name in masks.Keys)
            Check(g.GetProperty("masks").TryGetProperty(name, out _), $"mask set {name}: C# has it, the golden samples do not");
        var px = new double[4];
        foreach (var ms in g.GetProperty("masks").EnumerateObject())
        {
            Check(masks.TryGetValue(ms.Name, out var set), $"mask set {ms.Name}: in the golden samples, not in the C# reader");
            if (set == null) continue;
            int n = 0, bad = 0;
            foreach (var r in ms.Value.EnumerateArray())
            {
                double x = r[0].GetDouble(), y = r[1].GetDouble();
                var want = r[2].EnumerateArray().Select(v => v.GetInt32()).ToArray();
                set.Sample(x, y, px);
                var got = px.Take(want.Length).Select(v => (int)Math.Round(v * 255)).ToArray();
                n++;
                bool ok = got.SequenceEqual(want) && (set.Single ? want.Length == 1 : want.Length == 4);
                if (!ok) bad++;
                Check(ok, $"{ms.Name} ({x:R}, {y:R}): Python [{string.Join(", ", want)}], C# [{string.Join(", ", got)}]");
            }
            Console.WriteLine($"masks   {ms.Name,-6} {n} reads, {bad} differ");
        }

        var inst = pack.Meta.Instances;
        var metaCounts = new Dictionary<string, double?> { ["trees"] = inst?.TreeCount, ["shrubs"] = inst?.ShrubCount, ["rocks"] = inst?.RockCount };
        foreach (var ks in g.GetProperty("instances").EnumerateObject())
        {
            string kind = ks.Name;
            long total = 0;
            var cache = new Dictionary<string, float[]>();
            float[] Records(string cell) => cache.TryGetValue(cell, out var f) ? f : cache[cell] = pack.ReadRecords(kind, cell);
            foreach (var c in ks.Value.GetProperty("cells").EnumerateObject())
            {
                int got = Records(c.Name).Length / PackReader.RecordFloats;
                total += got;
                Check(got == c.Value.GetInt32(), $"{kind} {c.Name}: Python {c.Value.GetInt32()} records, C# {got}");
            }
            metaCounts.TryGetValue(kind, out double? meta);
            Check(Num(ks.Value.GetProperty("metaCount")) == meta, $"{kind}: meta count Python {ks.Value.GetProperty("metaCount")}, C# {meta}");
            int recs = 0, over = 0;
            double worst = 0;
            foreach (var r in ks.Value.GetProperty("records").EnumerateArray())
            {
                var f = Records(r[0].GetString());
                int i = r[1].GetInt32();
                recs++;
                if (!(i < f.Length / PackReader.RecordFloats)) { Check(false, $"{kind} {r[0]} record {i}: C# has no such record"); continue; }
                for (int k = 0; k < PackReader.RecordFloats; k++)
                {
                    double d = Math.Abs(f[i * PackReader.RecordFloats + k] - r[2 + k].GetDouble());
                    worst = Math.Max(worst, d);
                    if (d > Tol) over++;
                    Check(d <= Tol, $"{kind} {r[0]} record {i} value {k}: Python {r[2 + k]}, C# {f[i * PackReader.RecordFloats + k]:R}");
                }
            }
            Console.WriteLine($"records {kind,-6} {total} in {cache.Count} cells (meta {meta?.ToString() ?? "none"}), {recs} records checked, max |diff| {worst:G6}, {over} over 1/256");
        }

        var features = pack.Features;
        var lines = pack.LoadTreeLines();
        var csCounts = new Dictionary<string, long>
        {
            ["lifts"] = features.Lifts.Count, ["runs"] = features.Runs.Count, ["buildings"] = features.Buildings.Count, ["roads"] = features.Roads.Count,
            ["water"] = features.Water.Count, ["peaks"] = features.Peaks.Count, ["labels"] = features.Labels.Count, ["boundary"] = features.Boundary.Count,
            ["runPoints"] = features.Runs.Sum(r => (long)(r.Points?.Length ?? 0)),
            ["liftTowers"] = features.Lifts.Sum(l => (long)(l.Towers?.Length ?? 0)),
        };
        if (lines != null)
        {
            csCounts["treeLines"] = lines.Lines.Length;
            csCounts["treeLineFloats"] = lines.Lines.Sum(l => (long)l.P.Length);
        }
        var pyCounts = g.GetProperty("counts").EnumerateObject().ToDictionary(p => p.Name, p => p.Value.GetInt64());
        foreach (var k in pyCounts.Keys.Union(csCounts.Keys))
        {
            bool ok = pyCounts.TryGetValue(k, out var py) & csCounts.TryGetValue(k, out var cs) && py == cs;
            Check(ok, $"count {k}: Python {(pyCounts.ContainsKey(k) ? py.ToString() : "none")}, C# {(csCounts.ContainsKey(k) ? cs.ToString() : "none")}");
        }
        Console.WriteLine("counts  " + string.Join(", ", csCounts.Select(kv => $"{kv.Key} {kv.Value}")));

        Console.WriteLine(failures == 0 ? "conformance: the C# PackReader matches the Python golden samples"
                                        : $"conformance: {failures} mismatches");
        return failures == 0 ? 0 : 1;
    }
}

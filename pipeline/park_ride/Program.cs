using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using SnowboardAnywhere.Pack;
using SnowboardAnywhere.ParkCheck;
using SnowboardAnywhere.Sim;

/// <summary>
/// The game's park check, and whole lanes ridden: a question with "ride": true is answered with each lane from a stand above its
/// first jump over every jump in turn, by the game's own rider. The check rides one jump at a time, at the speed the jump was built
/// for, so it can't tell when the line brings a rider faster than that. The steering is ParkFlowTests' (Unity repo).
/// Its command line is the check's (Command.cs there).
/// </summary>
static class Program
{
    sealed class Over
    {
        /// <summary>what the jump was built for, and what he had at the lip (m/s); where he came down and the good landing (m along it)</summary>
        public double Built, Lip, Down, From, To;
        public string Quality;
    }

    static int Main(string[] args)
    {
        // on Windows the console's code page would garble a park's accents, and the reader takes UTF-8
        Console.SetOut(new StreamWriter(Console.OpenStandardOutput(), new UTF8Encoding(false)) { AutoFlush = true });
        Console.SetError(new StreamWriter(Console.OpenStandardError(), new UTF8Encoding(false)) { AutoFlush = true });
        if (args.Length != 2 || args[1] != "--questions") return Command.Run(args, Console.OpenStandardInput(), Console.Out, Console.Error);
        var pack = new LoadedPack(PackReader.Load(args[0], PackFormats.Load(AppContext.BaseDirectory)));
        pack.Boot();
        using var questions = new StreamReader(Console.OpenStandardInput(), Encoding.UTF8);
        while (questions.ReadLine() is string question)
        {
            string answer;
            try
            {
                var block = Candidates.Parse(question, pack.Pack.Features.Parks);
                bool ride = (bool?)JObject.Parse(question)["ride"] == true;
                answer = ride ? Ridden(pack, block) : Checker.Check(pack, block, true).Json(Formatting.None);
            }
            catch (Exception e) { answer = Report.ErrorJson(e.Message); } // the next question is still answered
            Console.WriteLine(answer);
        }
        return 0;
    }

    static string Ridden(LoadedPack pack, ParksBlock block)
    {
        var ride = new ParkRide(pack, new Features { Parks = block });
        ride.Build(ride.Parks.Jumps);
        return JsonConvert.SerializeObject(new
        {
            parks = block.Parks.Select(p => new
            {
                name = p.Name,
                lines = p.Lines.Select(l => new
                {
                    name = l.Name,
                    pointed = Lane(ride, l, false),
                    carved = Lane(ride, l, true),
                }),
            }),
        });
    }

    /// <summary>each feature of a lane as he rode it; null for a rail, a box, a jump that is not built and one he never got to</summary>
    static Over[] Lane(ParkRide ride, ParkLine line, bool carve)
    {
        var got = new Over[line.Features.Count];
        var jumps = new List<(JumpShape Shape, int At)>();
        for (int i = 0; i < got.Length; i++) if (ride.Parks.Built(line.Features[i]) is JumpShape j) jumps.Add((j, i));
        if (jumps.Count == 0) return got;
        var from = ride.Parks.DropIn(line.Features[jumps[0].At]);
        var way = new Way(from[0], from[1], jumps.Select(j => j.Shape).ToList(), carve);
        var r = new Rider(ride.Ground, null) { PressMode = PressMode.Off, Pipes = ride.Parks.Pipes, PumpTune = ride.Pump };
        r.Reset(from[0], from[1], from[2]);
        LandingQuality? quality = null;
        r.Landed += l => quality = l.Quality;
        double along = 0;
        int k = 0;
        for (double t = 0; t < 120 && r.Crashed <= 0 && k < jumps.Count; t += Tuning.Step)
        {
            var j = jumps[k].Shape;
            var now = got[jumps[k].At] ??= new Over { Built = j.FlowSpeed, From = j.LandingS, To = j.RunOutS };
            j.Local(r.X, r.Y, out double s, out _);
            along = way.Nearest(along, r.X, r.Y);
            way.At(along + Math.Max(4, 0.5 * r.Speed), out double ax, out double ay);
            double travel = r.Speed > 1 ? Math.Atan2(r.Vx, r.Vy) : r.Heading;
            double off = Math.IEEERemainder(Math.Atan2(ax - r.X, ay - r.Y) - travel, 2 * Math.PI);
            if (r.OnGround && s < j.LipS) now.Lip = Geom2D.Length(r.Vx, r.Vy);
            bool air = !r.OnGround;
            if (air) quality = null;
            r.Update(Tuning.Step, new Input { Steer = r.OnGround ? Math.Clamp(4 * off, -1, 1) : 0 });
            j.Local(r.X, r.Y, out s, out _);
            if (air && quality != null && s > j.LipS && now.Quality == null) { now.Down = s; now.Quality = quality.ToString(); }
            if (r.OnGround && s > j.EndS - 0.5) k++;
        }
        return got;
    }

    /// <summary>straight over each jump, and between them straight or in turns 3 m to a side</summary>
    sealed class Way
    {
        readonly List<(double X, double Y)> _p = new List<(double X, double Y)>();
        readonly double[] _at;
        readonly bool _carve;

        public Way(double x, double y, List<JumpShape> jumps, bool carve)
        {
            _carve = carve;
            _p.Add((x, y));
            for (int i = 0; i < jumps.Count; i++) { Add(jumps[i], i == 0 ? -10 : -6); Add(jumps[i], jumps[i].EndS); }
            Add(jumps[^1], jumps[^1].EndS + 60);
            _at = new double[_p.Count];
            for (int i = 1; i < _at.Length; i++) _at[i] = _at[i - 1] + Geom2D.Length(_p[i].X - _p[i - 1].X, _p[i].Y - _p[i - 1].Y);
        }

        void Add(JumpShape j, double s) { j.PointAt(s, out double x, out double y); _p.Add((x, y)); }

        public void At(double d, out double x, out double y)
        {
            int i = 1;
            while (i < _at.Length - 1 && _at[i] < d) i++;
            double length = _at[i] - _at[i - 1], u = (d - _at[i - 1]) / length, side = 0;
            double ux = (_p[i].X - _p[i - 1].X) / length, uy = (_p[i].Y - _p[i - 1].Y) / length;
            if (_carve && i % 2 == 1 && i < _at.Length - 1 && length > 16)
                side = 3 * Math.Sin(Math.PI * u * Math.Max(1, Math.Round(length / 20)));
            x = _p[i - 1].X + ux * length * u + uy * side; y = _p[i - 1].Y + uy * length * u - ux * side;
        }

        public double Nearest(double from, double x, double y)
        {
            double best = double.PositiveInfinity, at = from;
            for (double d = from; d < from + 6; d += 0.2)
            {
                At(d, out double px, out double py);
                double off = Geom2D.Length(px - x, py - y);
                if (off < best) { best = off; at = d; }
            }
            return at;
        }
    }
}

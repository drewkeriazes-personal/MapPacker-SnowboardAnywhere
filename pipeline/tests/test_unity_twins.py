"""FEAT-696: the tree formulas the pipeline and the Unity game each hold, pinned against the C# twins in the Unity
checkout (unity/Assets/Game/Trees/Generation/, unity/Packages/com.snowboardanywhere.pack/Runtime/,
unity/Packages/com.snowboardanywhere.sim/Runtime/). Values both sides read from contract/pack-contract.json are
test_contract.py's; these are the ones written down twice. Skipped without the Unity checkout (paths.unity_repo:
SBA_UNITY_REPO); format-check runs them against the Unity game's main.

species.py has no twin here: the game reads species ids from the records, and its hash is its own (widths.py)."""
import math
import os
import re
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import cover  # noqa: E402
import stands  # noqa: E402
import widths  # noqa: E402

GENERATION = ("unity", "Assets", "Game", "Trees", "Generation")
PACK_RUNTIME = ("unity", "Packages", "com.snowboardanywhere.pack", "Runtime")
NUM = r"(\d+(?:\.\d+)?)"


def source(unity_file, *parts):
    with open(unity_file(*parts), encoding="utf-8") as f:
        return f.read()


def found(pattern, text, what):
    m = re.search(pattern, text, re.S)
    assert m, f"the Unity twin no longer has {what} (pattern {pattern!r}): update this test and its Python side"
    return m


def test_stems_mean_height_is_the_mean_of_the_games_draw(unity_file):
    """the game draws a stem at lo + span * hash of the stand height; STEM_H is that draw's mean (the area's mean
    square is BUG-234, #337)"""
    m = found(NUM + r" \+ " + NUM + r" \* TreeSpecies\.Hash01\(cx, cy, S_H\)", source(unity_file, *GENERATION, "Stands.cs"),
              "the stems' height draw")
    assert stands.STEM_H == pytest.approx(float(m[1]) + float(m[2]) / 2)


def test_the_record_nudge_clamp_is_the_games(unity_file):
    """a record's crown pulls the drawn radius toward it within the game's clamp (Species.cs CrownRadius)"""
    m = found(r"Math\.Max\(" + NUM + r", Math\.Min\(" + NUM + r", k\)\)", source(unity_file, *GENERATION, "Species.cs"),
              "the record nudge clamp in CrownRadius")
    nat = cover.CROWN_RATIO[0] * 10.0
    r = cover.crown_radii(np.zeros(2), np.full(2, 10.0), np.array([nat * 100, nat / 100]))
    assert r == pytest.approx([nat * float(m[2]), nat * float(m[1])])


def test_the_width_draws_area_is_the_games(unity_file):
    """E[draw^2] of the widened trees' own draw, 1 - J .. 1 + J (Stands.cs CrownWidths.DrawArea)"""
    m = found(r"DrawArea => ([^;]+);", source(unity_file, *GENERATION, "Stands.cs"), "CrownWidths.DrawArea")
    expr = m[1].replace("Meta.Jitter", repr(widths.JITTER))
    assert re.fullmatch(r"[\d.+*/() -]+", expr), f"DrawArea is not plain arithmetic of the jitter: {m[1]}"
    assert widths.draw_area() == pytest.approx(eval(expr, {"__builtins__": {}}))


def read_keys(unity_file, cls):
    """the meta keys a PackMeta.cs class reads: [JsonProperty("res")] on its typed members (Unity FEAT-498), or the
    hand reader's o.Num("res"), o.Texts("cells") before it"""
    body = found(r"class " + cls + r"\b(.*?)\n    }", source(unity_file, *PACK_RUNTIME, "PackMeta.cs"), f"class {cls}")[1]
    return set(re.findall(r'(?:JsonProperty|o\.\w+)\("(\w+)"', body))


def test_the_game_reads_only_stands_keys_the_pipeline_writes(unity_file, tmp_path):
    reads = read_keys(unity_file, "StandsMeta")
    p = np.zeros((4, 4), np.float32); p[0, 0] = 0.5
    wrote = set(stands.write(str(tmp_path), p, np.full((4, 4), 10.0), np.zeros((4, 4), int), np.full((4, 4), 2400.0),
                             16.0, 0.0, 0.0, 1, 1, 2300.0))
    assert reads and reads <= wrote, f"StandsMeta reads keys stands.write does not write: {reads - wrote}"


def test_the_game_reads_only_crown_widths_keys_the_pipeline_writes(unity_file):
    reads = read_keys(unity_file, "CrownWidthsMeta")
    wrote = set(widths.meta_block(np.ones(len(stands.CROWN_RATIO)), 1.0))
    assert reads and reads <= wrote, f"CrownWidthsMeta reads keys meta_block does not write: {reads - wrote}"


def test_the_solid_rock_size_is_the_games(unity_file):
    """BUG-331: the tree lines go round the rocks the game gives a collider"""
    import tree_line_rocks
    m = found(r"SolidOver = " + NUM, source(unity_file, *GENERATION, "RockPlacer.cs"), "RockPlacer.SolidOver")
    assert float(m[1]) == tree_line_rocks.SOLID_OVER


SIM_RUNTIME = ("unity", "Packages", "com.snowboardanywhere.sim", "Runtime")


def test_the_line_speed_board_is_the_games(unity_file):
    """FEAT-768: the board and snow numbers line_speed.py traces the tree lines' speeds with (Tuning.cs, the chop row of
    SnowConditions.cs, Brake.cs's snow cut, Ride.cs's chop share of powder)"""
    import line_speed
    tuning = source(unity_file, *SIM_RUNTIME, "Rider", "Tuning.cs")
    assert float(found(r"double G = " + NUM, tuning, "G")[1]) == line_speed.G
    assert float(found(r"PhiMax = " + NUM + r" \* D2R", tuning, "PhiMax")[1]) == pytest.approx(math.degrees(line_speed.PHI_MAX))
    feel = found(r"FeelBoard = new Feel\(([^)]*)\)", tuning, "FeelBoard")[1].replace("* D2R", "").split(",")
    board = [float(v) for v in feel[:8]]
    assert board[4] == pytest.approx(math.degrees(line_speed.PSI_MAX))
    assert board[5] == pytest.approx(math.degrees(line_speed.PSI_POWDER))
    assert board[7] == line_speed.ANGULATION and float(feel[12]) == line_speed.AERO
    snow = source(unity_file, *SIM_RUNTIME, "SnowConditions.cs")
    kinds = found(r"enum SnowKind \{([^}]*)\}", snow, "SnowKind")[1].replace(" ", "").split(",")
    rows = re.findall(r"new\[\] \{ ([^}]*) \}", found(r"static readonly double\[\]\[\] K =(.*?)};", snow, "the K table")[1])
    _, drag0, drag1, turn = (float(v) for v in rows[kinds.index("chop")].split(",")[:4])
    assert (drag0, drag1, turn) == (line_speed.DRAG0, line_speed.DRAG1, line_speed.TURN)
    ride = source(unity_file, *SIM_RUNTIME, "Rider", "Ride.cs")
    assert float(found(NUM + r" \* snow\.chop", ride, "the chop share of powder")[1]) == line_speed.CHOP_POWDER
    brake = source(unity_file, *SIM_RUNTIME, "Rider", "Brake.cs")
    found(r"double cutMax = Steepest\(r\);\s*double cut = Shallow \+ \(cutMax - Shallow\) \* swing;", brake, "the snow cut")
    shallow = float(found(r"double Shallow = " + NUM + r" \* D2R;", brake, "the snow cut's start")[1])
    steepest = found(r"double Steepest\(Rider r\) => Math\.Min\(Deepest, Math\.Max\(" + NUM + r", r\.SlopeDeg \+ " + NUM + r"\)\) \* D2R;",
                     brake, "the snow cut's full swing")
    assert math.degrees(line_speed.BRAKE_CUT) == pytest.approx(shallow + (float(steepest[1]) - shallow) * 0.5)

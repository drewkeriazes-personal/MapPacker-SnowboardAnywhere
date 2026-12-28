"""BUG-250: the stems the game draws from a stand image (stand_stems.py), held to what the TS game's own generateStems gave
(game/src/world/trees/stands.ts at ed7c65a, bundled with esbuild and run in Node on `stand_img`), and to the constants of
the Unity twin. Then the lead ones, which the tree lines go round on a pack with no lidar."""
import json
import os
import re
import sys

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import stand_stems  # noqa: E402

N, ST = 32, {"size": 32, "res": 4.0, "zBase": 2100.0, "zScale": 32.0, "hStep": 0.25}
WIDTHS = {"jitter": 0.35, "widen": [0, 3, 5, 9]}
# of the game's COUNT stems at (-300, 1200): place in the list, x, y, z, height, crown radius, species; and every column's mean
COUNT = 568
GAME = [
    (0, -290.7219, 1325.2194, 2234.0288, 11.7233, 1.2125, 0),
    (50, -201.9604, 1316.2775, 2237.5977, 21.6012, 1.1665, 4),
    (100, -289.1119, 1308.1521, 2228.8662, 15.2766, 1.7919, 1),
    (150, -183.785, 1295.7173, 2232.3274, 17.0433, 4.4739, 6),
    (200, -175.4056, 1287.976, 2230.623, 9.7235, 2.0225, 8),
    (250, -180.9074, 1274.5435, 2226.0764, 8.646, 1.8208, 8),
    (300, -224.7852, 1261.8455, 2218.9026, 17.8737, 0.5541, 7),
    (350, -297.2612, 1249.9249, 2210.0574, 23.9001, 1.6993, 4),
    (400, -294.3516, 1237.6508, 2100, 10.1983, 1.0309, 5),
    (450, -285.821, 1224.5232, 2100, 18.3679, 5.8502, 6),
    (500, -204.4326, 1219.0779, 2207.0396, 8.8755, 0.6747, 0),
    (550, -186.2223, 1207.688, 2204.6462, 17.5039, 18.4841, 2),
]
MEAN = [-228.8185, 1265.5128, 2216.5549, 15.3117, 3.4189, 4.6092]


def stand_img():
    """a made-up stand: every chance from open to closed, a run through it, a closed side with another, a corner with no ground stored"""
    i, j = np.mgrid[0:N, 0:N]
    p = (i * 37 + j * 91 + i * j * 5) % 256
    p[(j > 14) & (j < 18)] = 0
    p[:, 20:] = 230
    p[:, 25:27] = 0
    z = 3000 + 40 * (N - i) + 9 * j + (i * j) % 7
    z[(i > 20) & (j < 5)] = 0
    top = np.stack([p, 40 + (i * 3 + j * 7) % 60, (i // 4 + j // 5) % 10], -1)
    bot = np.stack([z >> 8, z & 255, np.where(p > 0, 60 + (i + 2 * j) % 50, 0)], -1)
    return np.concatenate([top, bot]).astype(np.uint8)


def test_the_stems_are_the_games():
    s = stand_stems.generate(stand_stems.Stand(stand_img(), ST, -300.0, 1200.0), WIDTHS)
    want = np.array(GAME)
    assert len(s) == COUNT
    assert s[want[:, 0].astype(int)] == pytest.approx(want[:, 1:], abs=2e-4)
    assert s.mean(0) == pytest.approx(MEAN, abs=2e-4)


def test_without_crown_widths_a_stem_has_its_species_radius():
    sd = stand_stems.Stand(stand_img(), ST, -300.0, 1200.0)
    s = stand_stems.generate(sd)
    assert s[:, 4] == pytest.approx(stand_stems.stands.CROWN_RATIO[s[:, 5].astype(int)] * s[:, 3])
    assert s[:, :4] == pytest.approx(stand_stems.generate(sd, WIDTHS)[:, :4])


def test_the_generator_is_the_unity_games(unity_file):
    """the numbers of Unity's Stands.cs, by name (its JITTER is this one's too)"""
    with open(unity_file("unity", "Assets", "Game", "Trees", "Generation", "Stands.cs"), encoding="utf-8") as f:
        cs = dict(re.findall(r"\b([A-Z][A-Z_]+) = ([\d.]+)", f.read()))
    names = ["S_KEEP", "S_JX", "S_JY", "S_H", "S_SINGLE", "S_CN", "S_CX", "S_CY", "S_WIDTH", "JITTER", "CLUMP_CELL", "CLUMP_ALONG",
             "CLUMP_SINGLE", "CLUMP_OPEN", "CLUMP_CLOSED", "CLUMP_PULL", "CLUMP_PULL_MAX"]
    assert {k: float(cs[k]) for k in names} == {k: getattr(stand_stems, k) for k in names}
    assert (float(cs["CLUMP_DOWN"]), float(cs["CLUMP_REACH_E"]), float(cs["CLUMP_PARENTS"])) == (stand_stems.CLUMP_ACROSS, stand_stems.CLUMP_REACH2, 1)


def test_a_lead_stem_is_the_tallest_round_it():
    s = stand_stems.generate(stand_stems.Stand(stand_img(), ST, -300.0, 1200.0))
    top = stand_stems.lead(s)
    assert 0 < len(top) < len(s) / 4
    d = np.hypot(*(top[:, None, :2] - s[None, :, :2]).transpose(2, 0, 1))
    assert not ((d < 6) & (s[None, :, 3] > top[:, None, 3])).any()   # within 6 m is always inside the window
    assert len(stand_stems.lead(s[:0])) == 0


def test_a_lead_stem_is_the_tallest_across_an_image_seam(tmp_path):
    os.makedirs(tmp_path / "stands")
    for nm in ("0_0", "1_0"):
        Image.fromarray(stand_img()).save(tmp_path / "stands" / f"{nm}.png")
    meta = {"stands": {**ST, "cells": ["0_0", "1_0"]}, "instances": {"minX": 0, "minY": 0, "cellSize": 128}}
    each = [stand_stems.generate(stand_stems.Stand(stand_img(), ST, x0, 0)) for x0 in (0, 128)]
    top, s = stand_stems.lead_stems(str(tmp_path), meta), np.concatenate(each)
    d = np.hypot(*(top[:, None, :2] - s[None, :, :2]).transpose(2, 0, 1))
    assert not ((d < 6) & (s[None, :, 3] > top[:, None, 3])).any()
    assert 0 < len(top) < sum(len(stand_stems.lead(e)) for e in each)   # the seam has stems only the neighbour's beat


def test_a_missing_stand_image_raises(tmp_path):
    os.makedirs(tmp_path / "stands")
    Image.fromarray(stand_img()).save(tmp_path / "stands" / "0_0.png")
    meta = {"stands": {**ST, "cells": ["0_0"]}, "instances": {"minX": 0, "minY": 0, "cellSize": 128}}
    assert len(stand_stems.lead_stems(str(tmp_path), meta)) > 0
    meta["stands"]["cells"].append("1_0")
    with pytest.raises(FileNotFoundError):
        stand_stems.lead_stems(str(tmp_path), meta)
    assert len(stand_stems.lead_stems(str(tmp_path), {"instances": {}})) == 0

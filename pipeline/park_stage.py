"""build_resort.py's `parks` stage (FEAT-824, FEAT-890): when park_gen.py makes a resort's terrain parks (r: its Resort), and the one
refit after the build has groomed them.

A park's first lineup is fitted to snow no build has groomed, and grooming moves it: Keystone's second Large on I-70 landed sketchy
until it was fitted again. So the state remembers which parks were laid on which build (LAID), and the first run of the stage on a
later build makes those again, and never a second time."""
import copy
import hashlib
import json
import os

from stages import Failed

LAID = "parks_laid"                       # {"build": the pack's build they were fitted to, "names": [their entries]}


def _build(r):
    try:
        with open(os.path.join(r.out, "meta.json"), encoding="utf-8") as f:
            return json.load(f).get("build")
    except (OSError, ValueError):
        return None


def _refit(r):
    """the entries that were laid before their ground was groomed, now that it is"""
    laid = r.state.get(LAID)
    return laid["names"] if laid and laid["build"] != _build(r) else []


def parks_inputs(r):
    """once: a park stays put between builds, and park_gen.done says when one is missing or no longer stands"""
    return hashlib.sha256(json.dumps(r.slug).encode()).hexdigest()[:16]


def parks_present(r):
    import park_gen           # here and below: a build that stops before this stage needs none of it
    return not _refit(r) and park_gen.done(r.out, r.slug, r.resorts)


def parks_run(r, ctx):
    import pack_content
    import park_gen
    old, forced = pack_content.read_parks(r.slug, r.resorts), ctx.forced("parks")
    again = [] if forced else _refit(r)   # a forced run makes every park as new
    try:
        done = park_gen.make(r.out, r.slug, r.resorts, log=lambda s: print("  " + s), force=forced, again=again)
    except Failed:                        # the file is written all the same
        _remember(r, old, forced, again)
        raise
    if done is not False:
        _remember(r, old, forced, again)
    return done


def _remember(r, old, forced, again):
    """keep which entries this run laid on ground that is groomed only from the next build; none after a refit"""
    import pack_content
    import parks
    new = pack_content.read_parks(r.slug, r.resorts)
    before = {p["name"]: p for p in (old or {}).get("parks") or []}
    names = {p["name"] for p in (new or {}).get("parks") or []
             if any(p.get(k) != before.get(p["name"], {}).get(k) for k in ("osm", "line", "width", "lines"))}
    waiting = r.state.pop(LAID, None)
    if again or not (new or {}).get("generated") or parks.build_key(new) == parks.build_key(old):
        names = set()
    if waiting and not again and not forced:
        names |= set(waiting["names"])
    if names:
        r.state[LAID] = {"build": _build(r), "names": sorted(names)}
    r.save()


def refit(r, ctx, build, out):
    """after the stage in a run that builds too: groom the parks it laid and fit them once more"""
    if LAID in r.state and not getattr(ctx, "refitting", False):
        out("[parks] laid on snow no build has groomed: build and fit once more")
        ctx = copy.copy(ctx)
        ctx.force, ctx.refitting = set(), True      # only those parks, not every one again, and never a second time
        build(r, ctx, "build", "parks", out=out)

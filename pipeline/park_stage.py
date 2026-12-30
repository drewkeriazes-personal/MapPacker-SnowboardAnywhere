"""build_resort.py's `parks` stage (FEAT-824, FEAT-890): when park_gen.py makes a resort's terrain parks (r: its Resort)."""
import hashlib
import json


def parks_inputs(r):
    """once: a park stays put between builds, and park_gen.done says when one is missing or no longer stands"""
    return hashlib.sha256(json.dumps(r.slug).encode()).hexdigest()[:16]


def parks_present(r):
    import park_gen           # here: a build that stops before this stage needs none of it
    return park_gen.done(r.out, r.slug, r.resorts)


def parks_run(r, ctx):
    import park_gen
    return park_gen.make(r.out, r.slug, r.resorts, log=lambda s: print("  " + s), force=ctx.forced("parks"))

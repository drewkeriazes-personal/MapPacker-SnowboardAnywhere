"""Ski area names and slugs from OpenSkiData's ski_areas.geojson: the short name, the slug, the id build-pack
takes, and FEAT-289's one slug per ski area (area_slugs). resort.py imports these; the tests reach them through it."""
import collections, json, os, re, unicodedata

import paths

MAX_SLUG = 60   # the longest slug build-pack takes (build_pack_ci.check_inputs); the Unity game's ResortService.MaxSlug
SUFFIXES = ("ski resort", "ski area", "ski center", "ski centre", "ski hill", "resort")


def norm(s):
    """lower case, no accents, punctuation to spaces"""
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def short_name(name):
    """the name without a trailing "(...)" and "Ski Resort", "Resort" and the like: "Big Sky Resort" -> "Big Sky",
    "Beaver Creek Resort (Arrowhead Mountain)" -> "Beaver Creek". The parenthesis stays when nothing before it has a
    letter or digit: OpenSkiData puts the Latin form of a Cyrillic name there ("Уязы-Тау (Uyazy-Tau)")."""
    n = (name or "").strip()
    m = re.fullmatch(r"(.*\S)\s*\([^()]*\)", n)
    if m and norm(m.group(1)):
        n = m.group(1)
    for suf in SUFFIXES:
        if norm(n).endswith(" " + suf):
            words = n.split()
            n = " ".join(words[:len(words) - len(suf.split())])
            break
    return n


def cut(slug, tail=""):
    """BUG-232: `slug`, then "-" and `tail`, in at most MAX_SLUG characters: `slug` loses words from its end (cut at
    its last hyphen at or before the limit, hard only when there is none) and `tail` stays whole"""
    room = MAX_SLUG - (len(tail) + 1 if tail else 0)
    if len(slug) > room:
        slug = slug[:room + 1].rpartition("-")[0] or slug[:room]
    return f"{slug}-{tail}" if slug and tail else slug or tail


def slugify(name, short=True):
    """the slug of the short name, or of the whole name with `short=False`, cut to MAX_SLUG"""
    return cut("-".join(norm(short_name(name) if short else name).split()))


def counts(props):
    """(runs, lifts) from an OpenSkiData ski area's statistics"""
    st = props.get("statistics") or {}
    runs = sum(d.get("count", 0) for a in (st.get("runs", {}).get("byActivity") or {}).values()
               for d in (a.get("byDifficulty") or {}).values())
    lifts = sum(d.get("count", 0) for d in (st.get("lifts", {}).get("byType") or {}).values())
    return runs, lifts


def place(props):
    """(region, ISO 3166-2, country alpha-2) of the first place OpenSkiData gives"""
    for p in props.get("places") or []:
        loc = ((p.get("localized") or {}).get("en") or {})
        return loc.get("region"), p.get("iso3166_2"), p.get("iso3166_1Alpha2")
    return None, None, None


def osm_way(props):
    for s in props.get("sources") or []:
        if s.get("type") == "openstreetmap" and str(s.get("id", "")).startswith("way/"):
            return int(s["id"].split("/")[1])
    return None


def osm_key(osm):
    """FEAT-245: "123", "way/123" or "relation/123" -> "way/123" / "relation/123" (a bare number is a way);
    FEAT-286: "skimap/497" -> "skimap/497", a ski area OpenSkiData knows only from Skimap.org; None for anything else"""
    m = re.fullmatch(r"(?:(way|relation|skimap)/)?(\d+)", str(osm).strip())
    return f"{m.group(1) or 'way'}/{int(m.group(2))}" if m else None


def source_key(src):
    """an OpenSkiData `sources` entry in osm_key's form ("way/123", "relation/123", "skimap/497"), or None"""
    if src.get("type") == "openstreetmap":
        return osm_key(src.get("id", ""))
    if src.get("type") == "skimap.org" and re.fullmatch(r"\d+", str(src.get("id", ""))):
        return f"skimap/{int(src['id'])}"
    return None


def osm_source(props):
    """FEAT-279: the OSM way or relation the ski area is built from, in the form build-pack's `osm_id` input and
    `resort.py add --osm` take ("way/123", "relation/123"); a way first; None for an area from skimap.org only"""
    keys = [osm_key(s.get("id", "")) for s in props.get("sources") or [] if s.get("type") == "openstreetmap"]
    keys = [k for k in keys if k]
    return next((k for k in keys if k.startswith("way/")), keys[0] if keys else None)


def build_source(props):
    """FEAT-286: the id build-pack's `osm_id` input and `resort.py add --osm` take for this ski area: its OSM way or
    relation (osm_source), else its Skimap.org id ("skimap/497": Beaver Creek, which has no OSM outline; the pack
    is built on the box of its runs and lifts, which are in OSM). None when OpenSkiData names neither."""
    return osm_source(props) or next((k for k in map(source_key, props.get("sources") or []) if k), None)


def buildable(props):
    """build-pack can build the area: an id its `osm_id` input takes, and runs or lifts to put in a pack"""
    return bool(build_source(props)) and sum(counts(props)) > 0


def configs(resorts_dir=None):
    """(slug, config) of every resorts/<slug>/<slug>.json, by slug"""
    root = resorts_dir or paths.RESORTS
    for slug in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        if os.path.isfile(paths.config_path(slug, resorts_dir)):
            with open(paths.config_path(slug, resorts_dir), encoding="utf-8") as f:
                yield slug, json.load(f)


def area_slugs(features, resorts_dir=None):
    """FEAT-289: {OpenSkiData id: slug} of every buildable ski area, so a slug names one ski area and Build it on
    one area never rebuilds another's config. An area a config claims gets that config's slug: its
    `openskidata.ids[0]` and the OpenSkiData twins of it in `ids` (same slug: Atzmännig's way and relation), else
    the area of its `osm_ski_area_way` (the hand configs), else, as before, every area whose slug is the config's
    (breckenridge). A sold-with neighbour in `ids` (Brandywine) is not claimed: build-pack builds it alone. Each
    other area takes the first of these that no other area left wants and nobody holds: its slug, the slug of its
    whole name (a twin keeps its "(...)" or "Ski Area"), plus its ISO 3166-2 subdivision (pine-crest-co), plus its
    build source (pine-crest-way-11; the source alone for a name with no Latin letter or digit)."""
    areas = {}
    for f in features:
        p = f.get("properties") or {}
        if p.get("type") == "skiArea" and p.get("name") and buildable(p):
            areas[p["id"]] = p
    claims, held = {}, set()
    for slug, cfg in configs(resorts_dir):
        ids, way = (cfg.get("openskidata") or {}).get("ids") or [], cfg.get("osm_ski_area_way")
        if ids:
            first = areas.get(ids[0])
            mine = [i for i in ids if first and i in areas and slugify(areas[i]["name"]) == slugify(first["name"])]
        elif way:
            mine = [i for i, p in areas.items() if osm_way(p) == way]
        else:
            mine = [i for i, p in areas.items() if slugify(p["name"]) == slug]
        if ids or way:
            held.add(slug)                    # even when its area left the index: no other area gets the slug
        for i in mine:
            claims.setdefault(i, []).append(slug)
    out = {}
    for i, slugs in claims.items():           # boston-mills and ohio-hills both start with Boston Mills
        own = (slugify(areas[i]["name"]), slugify(areas[i]["name"], short=False))
        out[i] = next((s for s in slugs if s in own), slugs[0])
    held |= set(out.values())

    def tries(p):
        base, sub = slugify(p["name"]), slugify((place(p)[1] or "").partition("-")[2])
        src = build_source(p).replace("/", "-")
        return [base, slugify(p["name"], short=False), cut(base, sub) if base and sub else "", cut(base, src)]
    pending = [i for i in areas if i not in out]
    for level in range(4):
        want = {i: tries(areas[i])[level] for i in pending}
        wanted = collections.Counter(want.values())
        for i, s in want.items():
            if s and wanted[s] == 1 and s not in held:
                out[i] = s
                held.add(s)
        pending = [i for i in pending if i not in out]
    for i in pending:                         # another area is named like this one's build source
        out[i] = cut(slugify(areas[i]["name"]), f"{build_source(areas[i]).replace('/', '-')}-{i[:8]}")
    return out


def config_named(name, resorts_dir=None):
    """the slug of the one config whose name or OpenSkiData names is `name`, else None"""
    hits = [slug for slug, cfg in configs(resorts_dir)
            if norm(name) in {norm(n) for n in [cfg.get("name")] + ((cfg.get("openskidata") or {}).get("names") or [])}]
    return hits[0] if len(hits) == 1 else None

"""Inline retries (FEAT-314): the one set of rules (retry.json, beside this file) for the calls a build makes, so a
one-second blip is retried in the call instead of failing the job. tools/ci/probe_hosts.py uses this module;
fetch.ps1 reads the same retry.json and does the same in PowerShell.

    transient(code, host)        retry this answer? (code 0: no answer at all)
    status(text)                 the HTTP status a failed gh call printed (0: none, so no answer)
    wait(tool, k, retry_after)   seconds before retry k (1 = the first retry)
    Tally                        per host: calls, retried, recovered, failed; save() appends them to $SBA_RETRY_LOG
    demoted(path)                FEAT-350: the mirror hosts host-tuning.json ($SBA_HOST_TUNING) moves to the back
    mirror_order(urls, demoted)  a mirror list with the demoted hosts last, otherwise in its order
    log_mirror(host, ok)         one try of a mirror, for build_failures.py's demotion ($SBA_RETRY_LOG)
"""
import json, os, random, re
from urllib.parse import urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "retry.json"), encoding="utf-8") as _f:
    RULES = json.load(_f)


def transient(code: int, host: str = "") -> bool:
    """no answer (0), a 2xx or 3xx whose body failed the check, 408, 429, 5xx, or a host's listed one-off 4xx"""
    if code < 400 or code >= 500 or code in RULES["transient_status"]:
        return True
    return code in RULES["one_off_4xx"].get(host, [])


def status(text: str) -> int:
    """gh prints `HTTP 502: Bad Gateway (url)` or `gh: Not Found (HTTP 404)`; 0 when it names none"""
    m = re.search(r"HTTP (\d{3})", text or "")
    return int(m.group(1)) if m else 0


def wait(tool: str, k: int, retry_after=None, rand=random.random) -> float:
    waits = RULES[tool]["waits_s"]
    s = float(waits[min(k, len(waits)) - 1])
    if retry_after:
        s = max(s, min(float(retry_after), RULES["max_retry_after_s"]))
    return s * (1 + RULES["jitter"] * (2 * rand() - 1))


def worst_wait(tool: str, tries: int | None = None) -> float:
    """the most one call can sleep between its tries (jitter included)"""
    n = (tries or RULES[tool]["tries"]) - 1
    waits = RULES[tool]["waits_s"]
    total = sum(waits[min(k, len(waits)) - 1] for k in range(1, n + 1))
    return total * (1 + RULES["jitter"])


def caps_md() -> str:
    p, f = RULES["probe"], RULES["fetch"]
    return (f"Inline retry caps (`pipeline/retry.json`): probe {p['tries']} tries per host, waits "
            f"{', '.join(map(str, p['waits_s']))} s, at most {p['budget_s']} s of waiting per run; fetch "
            f"{f['tries']} tries per download, waits {', '.join(map(str, f['waits_s']))} s "
            f"(at most {worst_wait('fetch'):.0f} s per download). Never a 4xx, except "
            + ", ".join(f"{h} {'/'.join(map(str, c))}" for h, c in RULES["one_off_4xx"].items()) + ".")


class Tally:
    def __init__(self):
        self.hosts = {}

    def add(self, host: str, tries: int, ok: bool):
        """one call to `host` that took `tries` tries and ended ok or not"""
        t = self.hosts.setdefault(host, {"calls": 0, "retried": 0, "recovered": 0, "failed": 0})
        t["calls"] += 1
        t["retried"] += tries > 1
        t["recovered"] += tries > 1 and ok
        t["failed"] += not ok

    def save(self, tool: str, path: str | None = None):
        """one JSON line per host to `path` (default $SBA_RETRY_LOG; nothing when unset)"""
        path = path or os.environ.get("SBA_RETRY_LOG")
        if not path:
            return
        with open(path, "a", encoding="utf-8") as f:
            for h, t in sorted(self.hosts.items()):
                f.write(json.dumps({"tool": tool, "host": h, **t}) + "\n")


def demoted(path: str | None = None) -> set[str]:
    """the hosts build_failures.tuning marked `demote` in host-tuning.json (default $SBA_HOST_TUNING); none when
    there is no such file or it can't be read"""
    path = path or os.environ.get("SBA_HOST_TUNING")
    try:
        with open(path, encoding="utf-8") as f:
            return {h for h, t in json.load(f).items() if isinstance(t, dict) and t.get("demote") is True}
    except (OSError, TypeError, ValueError, AttributeError):
        return set()


def mirror_order(urls: list[str], hosts: set[str]) -> list[str]:
    """`urls` with those on a demoted host after the rest, each group in its own order (fetch.ps1 does the same)"""
    return sorted(urls, key=lambda u: urlsplit(u).hostname in hosts)


def log_mirror(host: str, ok: bool, path: str | None = None):
    """one try of one mirror, as fetch.ps1 writes them; a log it can't write is skipped (a check must not fail on
    it)"""
    path = path or os.environ.get("SBA_RETRY_LOG")
    if not path:
        return
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"tool": "mirror", "host": host, "tries": 1, "failed": int(not ok)}) + "\n")
    except OSError:
        pass

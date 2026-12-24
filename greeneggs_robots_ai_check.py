#!/usr/bin/env python3
"""
greeneggs_robots_ai_check.py
MIT License | GreenEggs.ai (https://greeneggs.ai/geo/llms-txt-robots-txt)

Python 3.9+ CLI using only the standard library. Check selected robots.txt
tokens against a path using a subset of RFC 9309. Results describe rules,
not actual crawler behaviour.

Usage:
  python3 greeneggs_robots_ai_check.py --url https://greeneggs.ai/robots.txt --path /
  python3 greeneggs_robots_ai_check.py --file ./robots.txt --path /pricing --json
"""
import argparse
import json
import re
import signal
import sys
import urllib.request
from http.client import HTTPException
from pathlib import Path
from urllib.parse import quote, urlsplit

BOTS = [
    ("OAI-SearchBot", "OpenAI", "AI Search"),
    ("ChatGPT-User", "OpenAI", "User fetch"),
    ("Claude-SearchBot", "Anthropic", "AI Search"),
    ("Claude-User", "Anthropic", "User fetch"),
    ("PerplexityBot", "Perplexity", "AI Search"),
    ("Perplexity-User", "Perplexity", "User fetch"),
    ("GPTBot", "OpenAI", "AI Training"),
    ("ClaudeBot", "Anthropic", "AI Training"),
    ("Google-Extended", "Google", "Use control"),
    ("CCBot", "Common Crawl", "Web archive"),
]


def parse_robots(text: str) -> list[dict]:
    groups = []
    cur = None
    for raw in re.split(r"\r\n?|\n", text.removeprefix("\ufeff")):
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        key, val = line.split(":", 1)
        key = key.strip().lower()
        val = val.strip()
        if key == "user-agent":
            if cur is None or cur["rules"]:
                cur = {"agents": [], "rules": []}
                groups.append(cur)
            cur["agents"].append(val.lower())
        elif key in ("allow", "disallow") and cur is not None:
            cur["rules"].append((key, val))
    return groups


def matches_rule(test_path: str, pattern: str) -> bool:
    if not pattern:
        return False
    end_anchor = pattern.endswith("$")
    core = pattern[:-1] if end_anchor else pattern
    parts = core.split("*")
    if end_anchor and len(parts) == 1:
        return test_path == core
    if not test_path.startswith(parts[0]):
        return False
    # Reserve an anchored suffix, then take each literal at its first fit.
    start, stop = len(parts[0]), len(test_path)
    if end_anchor:
        suffix = parts.pop()
        if not test_path.endswith(suffix):
            return False
        stop -= len(suffix)
    for part in parts[1:]:
        pos = test_path.find(part, start, stop)
        if pos < 0:
            return False
        start = pos + len(part)
    return start <= stop


def normalized(path: str) -> str:
    # Compare ASCII octets. Keep encoded delimiters (e.g. %2F) distinct.
    def escape(match):
        char = chr(int(match[1], 16))
        if char.isascii() and (char.isalnum() or char in "-._~"):
            return char
        return "%" + match[1].upper()

    encoded = quote(path, safe="/?:@!$&'()*+,;=%[]")
    return re.sub(r"%([0-9a-fA-F]{2})", escape, encoded)


def evaluate_bot(groups: list[dict], ua: str, test_path: str) -> dict:
    test_path = normalized(test_path)
    if test_path == "/robots.txt":
        return {"allowed": True, "rule": "implicit /robots.txt", "matched_by": "implicit"}
    target = ua.lower()
    matched = [g for g in groups if target in g["agents"]]
    matched_by = ua
    if not matched:
        matched = [g for g in groups if "*" in g["agents"]]
        matched_by = "*"
    if not matched:
        return {"allowed": True, "rule": "default allow", "matched_by": "default"}

    best = None
    for g in matched:
        for rtype, rpath in g["rules"]:
            if not rpath.startswith("/"):
                continue
            pattern = normalized(rpath)
            if matches_rule(test_path, pattern):
                rank = (len(pattern), rtype == "allow")
                if best is None or rank > best[2]:
                    best = (rtype, rpath, rank)

    if best is None:
        return {"allowed": True, "rule": f"no matching rule ({matched_by})", "matched_by": matched_by}
    return {
        "allowed": best[0] == "allow",
        "rule": f"{best[0].capitalize()}: {best[1]} ({matched_by})",
        "matched_by": matched_by,
    }


LIMIT = 512 * 1024


def expired(signum, frame):
    raise TimeoutError("15 s fetch deadline exceeded")


def require_https(url):
    parts = urlsplit(url)
    if (parts.scheme != "https" or not parts.hostname or parts.username is not None
            or not url.isprintable() or "\\" in url):
        raise ValueError("expected an HTTPS URL without credentials")


class HTTPSRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        fp.close()  # urllib would otherwise read the entire redirect body.
        require_https(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def main() -> int:
    ap = argparse.ArgumentParser(description="Check robots.txt rules for selected product tokens.")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--url", help="HTTPS URL to robots.txt (e.g. https://greeneggs.ai/robots.txt)")
    src.add_argument("--file", help="Path to local robots.txt file")
    ap.add_argument("--path", default="/", help="URL path to test (default: /)")
    ap.add_argument("--json", action="store_true", help="Emit JSON output")
    args = ap.parse_args()

    try:
        if args.url is not None:
            require_https(args.url)
            req = urllib.request.Request(args.url, headers={"User-Agent": "GreenEggsRobotsAICheck/1.0"})
            if hasattr(signal, "SIGALRM"):
                previous = signal.signal(signal.SIGALRM, expired)
                signal.alarm(15)
            try:
                with urllib.request.build_opener(HTTPSRedirect).open(req, timeout=15) as r:
                    data = r.read(LIMIT + 1)
            finally:
                if hasattr(signal, "SIGALRM"):
                    signal.alarm(0)
                    signal.signal(signal.SIGALRM, previous)
        else:
            path = Path(args.file)
            if not path.is_file():
                raise ValueError("expected an existing regular file")
            with path.open("rb") as r:
                data = r.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError("robots.txt exceeds 512 KiB")
        text = data.decode("utf-8")
    except (OSError, ValueError, HTTPException) as exc:
        print(f"Cannot read robots.txt: {str(exc)!a}", file=sys.stderr)
        return 1

    test_path = args.path if args.path.startswith("/") else "/" + args.path
    groups = parse_robots(text)
    rows = []
    for ua, owner, role in BOTS:
        res = evaluate_bot(groups, ua, test_path)
        rows.append({"bot": ua, "owner": owner, "role": role, **res})

    if args.json:
        print(json.dumps({"path": test_path, "results": rows}, indent=2))
        return 0

    print(f"robots.txt Token Report for path: {ascii(test_path)[1:-1]}")
    print(f"{'Token':18s} {'Role':12s} {'Status':8s} Rule")
    print("-" * 72)
    for r in rows:
        st = "ALLOWED" if r["allowed"] else "BLOCKED"
        print(f"{r['bot']:18s} {r['role']:12s} {st:8s} {ascii(r['rule'])[1:-1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

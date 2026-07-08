from __future__ import annotations

import re
import sys
import urllib.request
from urllib.parse import urljoin


KEYWORDS = ("m3u8", "mp4", "video", "resource", "course", "lesson", "api", "play")


def fetch(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 RAG video probe",
            "Accept-Language": "zh-CN,zh;q=0.9",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", "ignore")


def page_scripts(url: str) -> list[str]:
    html = fetch(url)
    scripts = re.findall(r"<script[^>]+src=[\"']?([^\"' >]+)", html, flags=re.I)
    return [urljoin(url, src) for src in scripts]


def main() -> None:
    for page_url in sys.argv[1:]:
        print(f"\n### page {page_url}")
        try:
            scripts = page_scripts(page_url)
        except Exception as exc:
            print(f"page_failed={type(exc).__name__}: {exc}")
            continue
        for script_url in scripts:
            print(f"\n-- script {script_url}")
            try:
                js = fetch(script_url)
            except Exception as exc:
                print(f"script_failed={type(exc).__name__}: {exc}")
                continue
            print(f"length={len(js)}")
            lower = js.lower()
            for keyword in KEYWORDS:
                idx = lower.find(keyword)
                if idx >= 0:
                    snippet = js[max(0, idx - 160):idx + 260].replace("\n", " ")
                    print(f"hit[{keyword}]={snippet}")
            endpoints = sorted(set(re.findall(r"""["']((?:https?:)?//[^"']+|/[^"']{3,120})["']""", js)))
            interesting = [
                ep for ep in endpoints
                if any(keyword in ep.lower() for keyword in KEYWORDS)
            ]
            for ep in interesting[:80]:
                print(f"endpoint={urljoin(script_url, ep)}")


if __name__ == "__main__":
    main()

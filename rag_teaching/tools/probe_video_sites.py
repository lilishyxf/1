from __future__ import annotations

import re
import sys
import urllib.request
from urllib.parse import urljoin


SITES = [
    "https://basic.smartedu.cn/",
    "https://www.xuetangx.com/",
    "https://www.icourse163.org/",
]


def fetch(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 RAG video probe",
            "Accept-Language": "zh-CN,zh;q=0.9",
        },
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        return resp.read().decode("utf-8", "ignore")


def main() -> None:
    for url in (sys.argv[1:] or SITES):
        print(f"\n### {url}")
        try:
            html = fetch(url)
        except Exception as exc:
            print(f"failed={type(exc).__name__}: {exc}")
            continue
        print(f"html_length={len(html)}")
        links = re.findall(r"""(?:src|href)=["']([^"']+)["']""", html)
        for link in links[:120]:
            print(urljoin(url, link))

        lower = html.lower()
        hits = [kw for kw in ("mp4", "m3u8", "video", "course", "resource", "api") if kw in lower]
        print("keyword_hits=", ", ".join(hits) or "none")
        scripts = re.findall(r"<script[^>]+src=[\"']?([^\"' >]+)", html, flags=re.I)
        if scripts:
            print("scripts=")
            for script in scripts[:80]:
                print(urljoin(url, script))
        for keyword in ("mp4", "m3u8", "video", "course", "resource", "api"):
            idx = lower.find(keyword)
            if idx >= 0:
                snippet = html[max(0, idx - 120):idx + 220].replace("\n", " ")
                print(f"snippet[{keyword}]={snippet}")


if __name__ == "__main__":
    main()

from __future__ import annotations

import re
import sys
import urllib.request
from urllib.parse import urljoin


BASE = "https://basic.smartedu.cn/"
APP_JS = "https://basic.smartedu.cn/js/app-c64e61b7.js"
CHUNK_IDS = ["7937", "7167", "8208", "1562", "5182", "5197", "8797", "6506", "1809", "731809", "335292", "5292"]


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 RAG video probe"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", "ignore")


def main() -> None:
    app_url = sys.argv[1] if len(sys.argv) > 1 else APP_JS
    js = fetch(app_url)
    print(f"app_length={len(js)}")
    for chunk_id in CHUNK_IDS:
        print(f"\n### {chunk_id}")
        start = 0
        for _ in range(3):
            idx = js.find(chunk_id, start)
            if idx < 0:
                break
            snippet = js[max(0, idx - 500):idx + 1200].replace("\n", " ")
            print(snippet.encode("unicode_escape").decode("ascii"))
            start = idx + len(chunk_id)

    files = sorted(set(re.findall(r"""js/[^"']+?\.js""", js)))
    print("\n### js_files")
    for file in files[:200]:
        print(urljoin(BASE, file))


if __name__ == "__main__":
    main()

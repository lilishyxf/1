from __future__ import annotations

import re
import urllib.request


APP_JS = "https://basic.smartedu.cn/js/app-c64e61b7.js"
BASE = "https://basic.smartedu.cn/js/"
ROUTE_CHUNKS = ["7937", "7167", "8208", "1562", "5182", "5197", "8797", "6506", "1809", "5292"]
KEYWORDS = [
    "m3u8",
    "mp4",
    "ti_items",
    "teaching_lesson",
    "micro_lesson_video",
    "resources/details",
    "ndrv2/resources",
    "elearning_library",
    "catalogs",
    "resource-gateway",
    "course-arrangement",
    "syncClassroom",
]


def fetch(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 RAG video probe",
            "Referer": "https://basic.smartedu.cn/",
            "Origin": "https://basic.smartedu.cn",
            "Accept": "*/*",
        },
    )
    with urllib.request.urlopen(req, timeout=40) as resp:
        return resp.read().decode("utf-8", "ignore")


def extract_hash_map(app_js: str) -> dict[str, str]:
    matches = re.findall(r"(\d+):\"([a-f0-9]{8})\"", app_js)
    return dict(matches)


def main() -> None:
    app_js = fetch(APP_JS)
    chunk_hashes = extract_hash_map(app_js)
    for chunk_id in ROUTE_CHUNKS:
        chunk_hash = chunk_hashes.get(chunk_id)
        if not chunk_hash:
            print(f"\n### {chunk_id} missing_hash")
            continue
        url = f"{BASE}{chunk_id}.{chunk_hash}.js"
        print(f"\n### {url}")
        try:
            js = fetch(url)
        except Exception as exc:
            print(f"failed={type(exc).__name__}: {exc}")
            continue
        print(f"length={len(js)}")
        lower = js.lower()
        for keyword in KEYWORDS:
            idx = lower.find(keyword.lower())
            if idx >= 0:
                snippet = js[max(0, idx - 300):idx + 600].replace("\n", " ")
                print(f"hit[{keyword}]={snippet.encode('unicode_escape').decode('ascii')}")
        endpoints = sorted(set(re.findall(r"""["']((?:https?:)?//[^"']+|/[^"']{3,160})["']""", js)))
        for ep in endpoints:
            if any(keyword.lower() in ep.lower() for keyword in KEYWORDS):
                print(f"endpoint={ep.encode('unicode_escape').decode('ascii')}")


if __name__ == "__main__":
    main()

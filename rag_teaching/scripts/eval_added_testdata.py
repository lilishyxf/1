from __future__ import annotations

import json
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEST_DATA = ROOT / "test_data"
BASE_URL = "http://127.0.0.1:8000/api/v1"

PATTERNS = [
    "Cooling*",
    "Air Conditioning*",
    "Experimental Handbook for Nozzle*",
]

QUESTIONS = [
    ("cooling-summary", "Summarize the cooling capacity test report and list the key test steps."),
    ("cooling-cn", "\u5236\u51b7\u91cf\u6d4b\u8bd5\u62a5\u544a\u7684\u5b9e\u9a8c\u76ee\u7684\u3001\u6b65\u9aa4\u548c\u7ed3\u8bba\u662f\u4ec0\u4e48\uff1f"),
    ("nozzle-summary", "What are the objective, procedure, and measured parameters in the nozzle characteristics handbook?"),
    ("nozzle-cn", "\u55b7\u5634\u7279\u6027\u6d4b\u8bd5\u6307\u5bfc\u4e66\u91cc\u7684\u5b9e\u9a8c\u76ee\u7684\u548c\u6d4b\u91cf\u53c2\u6570\u662f\u4ec0\u4e48\uff1f"),
]


def post_json(path: str, payload: dict) -> dict:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=data,
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    with urllib.request.urlopen(request, timeout=180) as response:
        return json.loads(response.read().decode("utf-8"))


def find_files() -> list[Path]:
    files: list[Path] = []
    for pattern in PATTERNS:
        files.extend(TEST_DATA.glob(pattern))
    return sorted({path.resolve() for path in files})


def main() -> None:
    files = find_files()
    print("FILES")
    for path in files:
        print(f"  {path.name} ({path.suffix}, {path.stat().st_size} bytes)")

    print("INGEST")
    for path in files:
        result = post_json("/ingest", {"path": str(path)})
        print(f"  {path.name}: ok={result.get('ok')} chunks={result.get('chunks')} sources={result.get('sources')}")
        if result.get("error"):
            print(f"    error={result.get('error')}")

    print("RETRIEVE")
    for label, question in QUESTIONS:
        result = post_json("/retrieve", {"question": question, "k": 3})
        print(f"CASE {label}")
        for item in result.get("results", [])[:3]:
            preview = " ".join((item.get("content_preview") or "").split())[:160]
            print(f"  score={item.get('score')} source={item.get('source')}")
            print(f"  preview={preview}")


if __name__ == "__main__":
    main()

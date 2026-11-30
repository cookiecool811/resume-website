"""一次性测试各候选 API 在 PythonAnywhere 上的连通性，运行后可删除"""
import json
import urllib.request

TARGETS = [
    ("dictionaryapi", "https://api.dictionaryapi.dev/api/v2/entries/en/hello"),
    ("datamuse", "https://api.datamuse.com/words?sp=hello&max=1"),
    ("wiktionary", "https://en.wiktionary.org/wiki/hello"),
    ("mymemory", "https://api.mymemory.translated.net/get?q=hello&langpair=en|zh-CN"),
    ("gutenberg", "https://www.gutenberg.org/"),
]

for name, url in TARGETS:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            body = resp.read(200)
            print(f"[OK]   {name}: HTTP {resp.status}, {len(body)} bytes")
    except Exception as exc:
        print(f"[FAIL] {name}: {type(exc).__name__} {exc}")

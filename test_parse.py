"""验证 Wiktionary 解析器对多个词的提取效果"""
from wiktionary import lookup_wiktionary

WORDS = ["hello", "run", "book", "serendipity", "resilient", "look forward to"]

for word in WORDS:
    print("=" * 60)
    print("单词:", word)
    try:
        r = lookup_wiktionary(word)
    except Exception as exc:
        print("  异常:", type(exc).__name__, exc)
        continue
    if not r:
        print("  未查到")
        continue
    print("  音标:", r["phonetics"])
    for m in r["meanings"]:
        print(f"  [{m['pos']}] {len(m['definitions'])} 条:")
        for d in m["definitions"][:3]:
            print("     -", d[:100])
    print("  例句:")
    for ex in r["examples"][:3]:
        print("     *", ex[:110])

"""探查 Wiktionary 定义 ol 中 li 的 class，区分定义与引用"""
import json
import urllib.parse
import urllib.request
from collections import Counter

URL = ("https://en.wiktionary.org/w/api.php?action=parse&page=run"
       "&prop=text&format=json&redirects=1")
req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
data = json.loads(urllib.request.urlopen(req, timeout=20).read().decode())
html = data["parse"]["text"]["*"]

# 统计所有 li 的 class
li_classes = Counter()
import re
for m in re.finditer(r"<li([^>]*)>", html):
    attrs = m.group(1)
    cm = re.search(r'class="([^"]*)"', attrs)
    li_classes[cm.group(1) if cm else "(no-class)"] += 1
print("=== li class 统计 ===")
for cls, n in li_classes.most_common(20):
    print(f"{n:4d}  {cls}")

# 统计 dl / div 的 class 里和 quotation 相关的
print("\n=== quotation 相关 class ===")
qclasses = Counter()
for m in re.finditer(r'<(dl|div|ul)[^>]*class="([^"]*)"', html):
    cls = m.group(2)
    if "quote" in cls.lower() or "citation" in cls.lower() or "sense" in cls.lower():
        qclasses[cls] += 1
for cls, n in qclasses.most_common(20):
    print(f"{n:4d}  {cls}")

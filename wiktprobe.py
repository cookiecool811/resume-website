"""探查 Wiktionary parse API 的 HTML 结构，输出标签骨架，用于设计解析器"""
import json
import urllib.request
from html.parser import HTMLParser

URL = ("https://en.wiktionary.org/w/api.php?action=parse&page=hello"
       "&prop=text&format=json&redirects=1")

req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
data = json.loads(urllib.request.urlopen(req, timeout=20).read().decode())
html = data["parse"]["text"]["*"]
print("HTML 总长度:", len(html))
print("=" * 60)


class Skeleton(HTMLParser):
    def __init__(self):
        super().__init__()
        self.depth = 0
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        cls = attrs.get("class", "")
        if tag in ("h2", "h3", "h4", "p", "ul", "ol", "li", "span", "div"):
            indent = "  " * min(self.depth, 8)
            label = tag + (f" class='{cls}'" if cls else "")
            print(indent + "<" + label + ">")
        self.depth += 1

    def handle_endtag(self, tag):
        self.depth = max(0, self.depth - 1)

    def handle_data(self, data):
        t = data.strip()
        if t and self.depth <= 6 and len(t) < 90:
            print("  " * min(self.depth, 8) + "TEXT: " + t)


Skeleton().feed(html)

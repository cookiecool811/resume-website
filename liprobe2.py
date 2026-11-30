"""查看 run 第一个词性 ol 中前几个 li 的原始 HTML 结构"""
import json
import re
import urllib.request

URL = ("https://en.wiktionary.org/w/api.php?action=parse&page=run"
       "&prop=text&format=json&redirects=1")
req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
data = json.loads(urllib.request.urlopen(req, timeout=20).read().decode())
html = data["parse"]["text"]["*"]

# citation-whole 是什么标签
for m in re.finditer(r'<(\w+)[^>]*class="[^"]*citation-whole[^"]*"', html):
    print("citation-whole 标签:", m.group(1))
    break

# 找到第一个词性章节后的 ol，提取其直接子 li
# 用简单的深度匹配切分
def split_direct_li(ol_html):
    lis = []
    depth = 0
    start = None
    i = 0
    tag_re = re.compile(r"<(/?)(\w+)([^>]*)>")
    for m in tag_re.finditer(ol_html):
        closing, tag, attrs = m.groups()
        if tag == "li":
            if not closing:
                if depth == 0:
                    start = m.end()
                depth += 1
            else:
                depth -= 1
                if depth == 0:
                    lis.append(ol_html[start:m.start()])
    return lis

# 找第一个 <ol>（定义列表）
ol_match = re.search(r"<ol>", html)
ol_end = html.index("</ol>", ol_match.end())
# 只取这一层（粗略）
ol_html = html[ol_match.end():ol_end]
lis = split_direct_li(ol_html)
print("直接子 li 数量:", len(lis))
for i, li in enumerate(lis[:3]):
    print(f"\n===== 第 {i+1} 个 li (长度 {len(li)}) =====")
    print(li[:900])

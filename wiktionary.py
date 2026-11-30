"""
Wiktionary（维基词典）HTML 解析模块
通过 MediaWiki parse API 拿到渲染 HTML，提取音标、词性释义、例句
"""
import json
import urllib.parse
import urllib.request
from html.parser import HTMLParser

PARSE_API = ("https://en.wiktionary.org/w/api.php?action=parse"
             "&prop=text&format=json&redirects=1&page=")

# 词性章节标题
POS_TITLES = {
    "Noun", "Verb", "Adjective", "Adverb", "Pronoun", "Preposition",
    "Conjunction", "Interjection", "Determiner", "Article", "Numeral",
    "Phrase", "Proverb", "Particle", "Exclamation", "Postposition",
}


class WiktionaryParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.language = None
        self.section = None

        # 标题文本收集
        self._heading_tag = None
        self._heading_buf = []

        # IPA
        self._ipa_depth = 0
        self._ipa_buf = []
        self.phonetics = []

        # 释义列表
        self._ol_stack = []        # 每项: 是否词性章节的释义 ol
        self._li_stack = []        # 每项: 嵌套列表深度
        self._li_buf = []
        self._nyms_depth = 0
        self.meanings = []

        # 例句
        self._example_depth = 0
        self._example_buf = []
        self.examples = []

    # ---------- 开始标签 ----------
    def handle_starttag(self, tag, attrs):
        cls = dict(attrs).get("class", "")

        if tag == "h2":
            self._heading_tag = "h2"
            self._heading_buf = []
        elif tag == "h3":
            self._heading_tag = "h3"
            self._heading_buf = []

        elif tag == "span" and "IPA" in cls:
            if self.language == "English":
                self._ipa_depth = 1
                self._ipa_buf = []

        elif tag == "span" and "nyms" in cls:
            self._nyms_depth += 1

        elif tag == "div" and "h-usage-example" in cls:
            if self.language == "English":
                self._example_depth += 1
                self._example_buf = []

        elif tag == "ol":
            is_def = self.language == "English" and self.section in POS_TITLES
            self._ol_stack.append(is_def)

        elif tag == "ul":
            if self._li_stack:
                self._li_stack[-1] += 1

        elif tag == "li":
            if self._ol_stack and self._ol_stack[-1]:
                self._li_stack.append(0)
                self._li_buf = []

    # ---------- 结束标签 ----------
    def handle_endtag(self, tag):
        if tag == self._heading_tag:
            text = "".join(self._heading_buf).strip()
            if self._heading_tag == "h2":
                self.language = text
                self.section = None
            elif self._heading_tag == "h3" and self.language == "English":
                self.section = text
                if text in POS_TITLES:
                    self.meanings.append({
                        "pos": text.lower(),
                        "definitions": []
                    })
            self._heading_tag = None

        elif tag == "span" and self._ipa_depth:
            self._ipa_depth = 0
            ipa = "".join(self._ipa_buf).strip()
            if ipa and ipa not in self.phonetics:
                self.phonetics.append(ipa)

        elif tag == "span" and self._nyms_depth:
            self._nyms_depth = max(0, self._nyms_depth - 1)

        elif tag == "div" and self._example_depth:
            self._example_depth -= 1
            if self._example_depth == 0:
                ex = " ".join("".join(self._example_buf).split())
                if ex and ex not in self.examples:
                    self.examples.append(ex)

        elif tag == "ol" and self._ol_stack:
            self._ol_stack.pop()

        elif tag == "ul" and self._li_stack:
            self._li_stack[-1] = max(0, self._li_stack[-1] - 1)

        elif tag == "li" and self._li_stack:
            self._li_stack.pop()
            text = " ".join("".join(self._li_buf).split())
            if text and self.meanings:
                self.meanings[-1]["definitions"].append(text)

    # ---------- 文本 ----------
    def handle_data(self, data):
        if self._heading_tag:
            self._heading_buf.append(data)
        if self._ipa_depth:
            self._ipa_buf.append(data)
        if self._example_depth:
            self._example_buf.append(data)
        # 只在释义 li 的顶层（无嵌套列表、不在同义词区）收集
        if (self._li_stack and self._li_stack[-1] == 0
                and not self._nyms_depth):
            self._li_buf.append(data)


def _http_get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def lookup_wiktionary(word):
    """查询一个词，返回 {phonetics, meanings, examples}；查不到返回 None"""
    url = PARSE_API + urllib.parse.quote(word)
    data = _http_get(url)
    if "error" in data:
        return None
    html = data["parse"]["text"]["*"]
    parser = WiktionaryParser()
    parser.feed(html)

    # 清理空释义组
    meanings = [m for m in parser.meanings if m["definitions"]]
    if not meanings and not parser.phonetics:
        return None
    return {
        "phonetics": parser.phonetics[:4],
        "meanings": meanings,
        "examples": parser.examples[:6],
    }

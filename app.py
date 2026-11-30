"""
云词 — 英语单词/短语查询网站
仿有道词典风格，Flask 后端代理免费词典 API
"""
import json
import urllib.parse
import urllib.request

from flask import Flask, render_template, request

app = Flask(__name__)

DICT_API = "https://api.dictionaryapi.dev/api/v2/entries/en/"
TRANSLATE_API = "https://api.mymemory.translated.net/get"


def http_get(url, timeout=10):
    """简单 GET 请求，返回解析后的 JSON"""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


@app.route("/")
def index():
    """词典首页"""
    return render_template("index.html")


@app.route("/api/lookup")
def lookup():
    """查询单词：英文释义 + 中文翻译，后端代理"""
    word = request.args.get("q", "").strip()
    if not word:
        return {"ok": False, "error": "请输入要查询的单词或短语"}, 400

    result = {"ok": True, "word": word, "dict": None, "translation": ""}

    # 1. 英文词典（音标、释义、例句）
    try:
        dict_url = DICT_API + urllib.parse.quote(word)
        dict_data = http_get(dict_url)
        if isinstance(dict_data, list) and dict_data:
            entry = dict_data[0]
            phonetics = []
            for p in entry.get("phonetics", []):
                if p.get("text"):
                    phonetics.append({
                        "text": p.get("text", ""),
                        "audio": p.get("audio", "")
                    })
            meanings = []
            for m in entry.get("meanings", []):
                definitions = []
                for d in m.get("definitions", [])[:4]:
                    definitions.append({
                        "definition": d.get("definition", ""),
                        "example": d.get("example", "")
                    })
                meanings.append({
                    "partOfSpeech": m.get("partOfSpeech", ""),
                    "definitions": definitions
                })
            result["dict"] = {
                "phonetic": entry.get("phonetic", ""),
                "phonetics": phonetics,
                "meanings": meanings
            }
    except Exception as exc:  # 单词查不到时接口返回 404
        result["dict_error"] = str(exc)

    # 2. 中文翻译（MyMemory 免费接口）
    try:
        params = urllib.parse.urlencode({
            "q": word,
            "langpair": "en|zh-CN"
        })
        trans_data = http_get(TRANSLATE_API + "?" + params)
        result["translation"] = trans_data.get("responseData", {}).get("translatedText", "")
    except Exception as exc:
        result["trans_error"] = str(exc)

    return result


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)

"""
云词 — 移动端优先的 iOS 风格英语单词查询网站
基础查词走本地 SQLite（word_db），智谱 GLM 只做拓展（extra_service）
"""
import os

from flask import Flask, jsonify, render_template, request

import extra_service
import photo_service
import word_db

app = Flask(__name__)

# 部署时通过环境变量注入智谱 Key；本地使用模块内默认值
API_KEY = os.environ.get("ZHIPUAI_API_KEY")


@app.context_processor
def inject_asset_version():
    """静态资源版本号：取文件修改时间，文件更新则 URL 变化，自动破除浏览器缓存。"""
    def asset_version(filename):
        path = os.path.join(app.static_folder, filename)
        try:
            return str(int(os.path.getmtime(path)))
        except OSError:
            return "0"
    return {"asset_version": asset_version}


@app.route("/")
def index():
    """单页应用入口"""
    return render_template("index.html")


@app.route("/api/word/<path:word>")
def get_word(word):
    """
    基础查词接口：只从本地数据库读取。
    查不到返回 404，由前端提示检查拼写。
    """
    data = word_db.lookup_word(word)
    if data is None:
        return jsonify(ok=False, error="本地词典没有这个词，检查一下拼写"), 404
    return jsonify(ok=True, data=data)


@app.route("/api/word/<path:word>/extra")
def get_word_extra(word):
    """
    拓展查询接口：调用智谱 GLM 生成补充内容。
    拓展失败不影响基础查词：这里始终返回 200，用 available 标记是否成功，
    前端据此展示拓展内容或“暂无拓展信息”，不会抛出严重错误。
    """
    try:
        data = extra_service.lookup_extra(word, api_key=API_KEY)
        return jsonify(ok=True, available=True, data=data)
    except Exception as exc:
        # 降级：返回空壳，前端只显示基础词典 + 暂无拓展信息
        return jsonify(
            ok=True,
            available=False,
            error=str(exc),
            data={
                "word": word,
                "source": "ai_extra",
                "rare_chinese_notes": [],
                "contextual_meanings": [],
                "synonyms": [],
                "confusable_words": [],
                "collocations": [],
                "memory_tips": [],
            },
        )


@app.route("/api/suggest")
def suggest():
    """
    搜索自动补全接口：按前缀从本地词库取候选词，全部本地、不依赖外网。
    """
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify(ok=True, data=[])
    return jsonify(ok=True, data=word_db.suggest_words(q))


@app.route("/api/photo-translate", methods=["POST"])
def photo_translate():
    """
    拍照翻译接口：接收前端 base64 图片，调用智谱视觉模型识别并翻译。
    失败返回错误信息，由前端弹层提示重试，不影响其他功能。
    """
    payload = request.get_json(silent=True)
    if not payload or not payload.get("image"):
        return jsonify(ok=False, error="没有收到图片"), 400
    try:
        data = photo_service.translate_photo(payload["image"], api_key=API_KEY)
        return jsonify(ok=True, data=data)
    except Exception as exc:
        return jsonify(ok=False, error=str(exc)), 502


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)

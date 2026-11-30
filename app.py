"""
云词 — 移动端优先的 iOS 风格英语单词查询网站
Flask 后端：代理智谱 GLM 词典查询，Key 不暴露给前端
"""
import os

from flask import Flask, jsonify, render_template, request

import glm_dict

app = Flask(__name__)

# 部署时通过环境变量注入智谱 Key；本地使用模块内默认值
API_KEY = os.environ.get("ZHIPUAI_API_KEY")


@app.route("/")
def index():
    """单页应用入口"""
    return render_template("index.html")


@app.route("/api/lookup")
def lookup():
    """
    单词查询接口
    前端调用：/api/lookup?q=apple
    """
    word = request.args.get("q", "").strip()
    if not word:
        return jsonify(ok=False, error="请输入要查询的单词或短语"), 400

    try:
        data = glm_dict.lookup(word, api_key=API_KEY)
        return jsonify(ok=True, data=data)
    except Exception as exc:
        # 统一错误结构，前端展示友好提示并提供重试
        return jsonify(ok=False, error=str(exc)), 502


if __name__ == "__main__":
    # 本地开发运行
    app.run(host="127.0.0.1", port=5000, debug=False)

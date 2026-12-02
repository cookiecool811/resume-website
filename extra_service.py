"""
智谱 GLM 拓展查询服务
只生成本地词典之外的补充内容，不参与基础查词；失败由调用方降级，不影响主流程
"""
import json
import time
import urllib.error
import urllib.request

DEFAULT_KEY = "269a053f69794167a242fea6acd781a8.x388G5kWChMyPjxh"
API_URL = "https://open.bigmodel.cn/api/paas/v4/chat/completions"
# 模型按优先级排列：主模型被限流（429）时自动切换到下一个，避免单一模型高峰期不可用。
# 均为非推理 flash 模型，直接输出 JSON；不使用 air 推理模型（其 token 会耗在内部思考、正文为空）
MODELS = ["glm-5.3-flashx", "glm-4-flashx", "glm-4.5-flash"]
# 输出 token 上限，保证完整 JSON 不被截断
MAX_TOKENS = 2200

# 拓展结果缓存 30 分钟
CACHE_TTL = 1800
_cache = {}

# 拓展请求超时（秒）。拓展为异步加载、不阻塞基础结果，给予较宽超时；
# flashx 完整生成约 30 秒，留余量设为 45；若仍超时则降级显示“暂无拓展信息”，不影响基础查词
REQUEST_TIMEOUT = 45
# 弱网下遇到连接抖动、响应截断时的最大尝试次数（首次 + 1 次重试）
MAX_ATTEMPTS = 2


def _build_prompt(word):
    """精简版拓展 prompt：只保留高价值字段、严控条数与例句，缩短生成耗时"""
    return f"""你是面向中国英语学习者的词典助手。针对单词或短语 "{word}" 生成精简拓展，
不要重复基础释义，只写普通词典讲不清楚的内容。

硬性要求：
1. 只返回一个 JSON 对象，首字符是 {{、末字符是 }}，不要 markdown、不要解释。
2. 宁少勿编，不确定的字段一律返回空数组；严禁编造词源、词根、考试标签。
3. 每条中文不超过 25 字；例句要短，最多 5 个单词，且必须带英文 en 和中文 zh。
4. 近义词必须语义真正接近；形近词必须真实且确实易混，不要硬凑。

JSON 字段（严格按以下结构，不要输出其他字段）：
- rare_chinese_notes: 字符串数组，最多2条，写易误解点或记忆技巧
- synonyms: 数组最多2条，元素 {{"word": "近义词", "difference": "语气、搭配上的区别", "formality": "正式程度", "example": {{"en": "短句", "zh": "译文"}}}}
- confusable_words: 数组最多1条，元素 {{"word": "形近词", "difference": "拼写、词性、意义差异", "memory_tip": "记忆技巧", "examples": [{{"en": "短句", "zh": "译文"}}]}}
- collocations: 数组最多2条，元素 {{"phrase": "常见搭配", "zh": "中文", "example": {{"en": "短句", "zh": "译文"}}}}"""


def _extract_json(content):
    """容错解析模型输出"""
    text = content.strip()
    if text.startswith("```"):
        text = text.strip("`").strip()
        if text[:4].lower() == "json":
            text = text[4:].strip()
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end != -1:
        text = text[start:end + 1]
    return json.loads(text)


def _normalize(data, word):
    """保证所有字段齐全，类型统一"""
    fields = {
        "rare_chinese_notes": [],
        "contextual_meanings": [],
        "synonyms": [],
        "confusable_words": [],
        "collocations": [],
        "memory_tips": [],
    }
    for key, default in fields.items():
        value = data.get(key, default)
        data[key] = value if isinstance(value, type(default)) else default
    data["word"] = word
    data["source"] = "ai_extra"
    return data


def _request_once(word, api_key, model):
    """发起一次 GLM 请求并解析结果，任何异常向上抛出"""
    payload = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": _build_prompt(word)}],
        "temperature": 0.2,
        "max_tokens": MAX_TOKENS,
    }).encode("utf-8")

    req = urllib.request.Request(
        API_URL, data=payload,
        headers={
            "Authorization": "Bearer " + api_key,
            "Content-Type": "application/json",
        }
    )
    with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
        result = json.loads(resp.read().decode("utf-8"))

    content = result["choices"][0]["message"]["content"]
    return _normalize(_extract_json(content), word)


def lookup_extra(word, api_key=None):
    """
    查询拓展内容，返回规范化 dict。
    - 命中缓存直接返回；
    - 按 MODELS 顺序尝试：主模型限流（429）时立即切换到下一个模型，不在限流模型上重试；
    - 同一模型遇到网络抖动、超时、响应截断、JSON 不完整时自动重试一次，提高弱网成功率；
    - 所有模型均失败则抛出异常，由路由层捕获并降级，不影响基础查词。
    """
    word = word.strip()
    key = word.lower()

    cached = _cache.get(key)
    if cached and cached[0] > time.time():
        return cached[1]

    api_key = api_key or DEFAULT_KEY
    last_exc = None

    for model in MODELS:
        for attempt in range(MAX_ATTEMPTS):
            try:
                data = _request_once(word, api_key, model)
                # 记录实际命中的模型，便于排查限流与回退
                data["model"] = model
                _cache[key] = (time.time() + CACHE_TTL, data)
                return data
            except urllib.error.HTTPError as exc:
                # HTTPError 是 URLError 子类，需先处理
                if exc.code == 429:
                    # 限流：当前模型不可用，跳出内层循环切换到下一个模型
                    last_exc = RuntimeError(f"模型 {model} 限流 {exc.code}")
                    break
                # 其余 4xx 多为鉴权/参数错误，换模型也无意义，直接抛出
                if 400 <= exc.code < 500:
                    raise RuntimeError(f"拓展接口错误 {exc.code}") from exc
                last_exc = RuntimeError(f"拓展接口错误 {exc.code}")
            except (urllib.error.URLError, TimeoutError, ConnectionError,
                    json.JSONDecodeError, KeyError, ValueError):
                # 连接失败、超时、连接重置、响应截断、JSON 不完整等：同模型可重试
                last_exc = RuntimeError("拓展接口连接失败或超时")

            # 同模型还有剩余尝试次数时，短暂退避后重试
            if attempt < MAX_ATTEMPTS - 1:
                time.sleep(1.0)

    raise last_exc if last_exc else RuntimeError("拓展查询失败")

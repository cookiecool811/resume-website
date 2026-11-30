"""
智谱 GLM 拍照翻译服务
接收前端上传的图片（base64 data URI），调用视觉模型识别图片文字并翻译。
- 主模型 glm-4.6v-flash（免费、非思考、输出干净）；
- 遇到限流（429）或服务繁忙时，自动回退到 glm-4.1v-thinking-flash（免费思考模型），并清洗 think 标签；
- 两个模型都失败才抛出异常，由路由层返回错误，前端提示重试。
"""
import json
import re
import urllib.error
import urllib.request

DEFAULT_KEY = "269a053f69794167a242fea6acd781a8.x388G5kWChMyPjxh"
API_URL = "https://open.bigmodel.cn/api/paas/v4/chat/completions"

PRIMARY_MODEL = "glm-4.6v-flash"
FALLBACK_MODEL = "glm-4.1v-thinking-flash"

# 视觉识别 + 翻译可能较慢，给予较宽超时；前端异步等待，不阻塞界面
REQUEST_TIMEOUT = 60
MAX_TOKENS = 1500

PROMPT = """你是专业的图片文字识别与翻译助手。请识别图片中的全部文字，并把英文翻译成自然流畅的中文。

硬性要求：
1. 只返回一个 JSON 对象，第一个字符是 {，最后一个字符是 }，不要 markdown、不要任何解释。
2. 字段：
   - source_text: 图片中识别到的原文，保持原文，多段文字之间用换行分隔。
   - target_text: 对应的中文翻译；如果图片本身是中文，则翻译成英文。
   - is_word: 布尔值，识别内容是否为单个单词或短语（不含完整句子）。
   - language: 原文语言，英文填 "en"，中文填 "zh"，无法判断填 "unknown"。
3. 如果图片中没有任何文字，返回
   {"source_text": "", "target_text": "", "is_word": false, "language": "unknown"}
4. 严禁编造图片中不存在的文字。"""


def _clean_thinking(text):
    """剥离思考模型输出的 <think>...</think> 与 <answer>...</answer> 外壳。"""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    match = re.search(r"<answer>(.*?)</answer>", text, flags=re.DOTALL)
    if match:
        text = match.group(1).strip()
    return text


def _extract_json(content):
    """容错解析模型输出，兼容 markdown 代码块与思考标签。"""
    text = _clean_thinking(content)
    if text.startswith("```"):
        text = text.strip("`").strip()
        if text[:4].lower() == "json":
            text = text[4:].strip()
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end != -1:
        text = text[start:end + 1]
    return json.loads(text)


def _normalize(data):
    """保证字段齐全、类型统一。"""
    data["source_text"] = str(data.get("source_text", "")).strip()
    data["target_text"] = str(data.get("target_text", "")).strip()
    data["is_word"] = bool(data.get("is_word", False))
    language = data.get("language", "unknown")
    data["language"] = language if isinstance(language, str) else "unknown"
    data["source"] = "ai_photo"
    return data


def _request_once(image_data_uri, model, api_key):
    """发起一次视觉请求并解析结果，任何异常向上抛出。"""
    payload = json.dumps({
        "model": model,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "text", "text": PROMPT},
                {"type": "image_url", "image_url": {"url": image_data_uri}},
            ],
        }],
        "temperature": 0.1,
        "max_tokens": MAX_TOKENS,
    }).encode("utf-8")

    req = urllib.request.Request(
        API_URL, data=payload,
        headers={
            "Authorization": "Bearer " + api_key,
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
        result = json.loads(resp.read().decode("utf-8"))

    content = result["choices"][0]["message"]["content"]
    return _normalize(_extract_json(content))


def translate_photo(image_data_uri, api_key=None):
    """
    拍照翻译主入口：
    - 先调用主模型；遇到限流（429）、繁忙或连接问题时回退到备用模型；
    - 备用模型仍失败则抛出最后一次异常，由路由层处理。
    """
    api_key = api_key or DEFAULT_KEY
    last_exc = None

    for model in (PRIMARY_MODEL, FALLBACK_MODEL):
        try:
            return _request_once(image_data_uri, model, api_key)
        except urllib.error.HTTPError as exc:
            # 4xx 中的鉴权/参数错误（非限流）重试无意义，直接抛出
            if 400 <= exc.code < 500 and exc.code != 429:
                raise RuntimeError(f"拍照接口错误 {exc.code}") from exc
            last_exc = RuntimeError(f"拍照接口繁忙（{exc.code}）")
        except (urllib.error.URLError, TimeoutError, ConnectionError,
                json.JSONDecodeError, KeyError, ValueError) as exc:
            last_exc = RuntimeError("拍照接口连接失败或返回格式异常")

    raise last_exc if last_exc else RuntimeError("拍照翻译失败")

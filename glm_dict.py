"""
智谱 GLM 词典服务
调用 GLM-4-Flash，让大模型返回结构化英汉词典 JSON，带内存缓存与容错解析
"""
import json
import time
import urllib.error
import urllib.request

# 从环境变量读取 Key；本地默认值仅用于开发，部署时应在 WSGI 注入环境变量
DEFAULT_KEY = "269a053f69794167a242fea6acd781a8.x388G5kWChMyPjxh"
API_URL = "https://open.bigmodel.cn/api/paas/v4/chat/completions"
MODEL = "glm-4-flash"

# 缓存：{小写单词: (过期时间戳, 数据)}，10 分钟有效
CACHE_TTL = 600
_cache = {}


def _build_prompt(word):
    """构造词典查询 prompt，约束输出为纯 JSON"""
    return f"""你是一本权威英汉词典。请查询英语单词或短语 "{word}"，只返回一个 JSON 对象。

硬性要求：
1. 字段值必须是 "{word}" 的真实词典内容，严禁照抄本说明里的字段名、示例或占位文字。
2. 第一个字符必须是 {{，最后一个字符是 }}，不要 markdown 代码块，不要任何解释。
3. 音标使用国际音标并用斜杠包裹，例如 /həˈləʊ/，不要漏掉重音符号。
4. 英文释义用英文，中文用简体中文，例句要自然真实并附中文翻译。
5. 词形变化只填该词真实存在的形式：普通名词通常只有复数 plural，动词才有过去式、分词等，
   形容词/副词才有比较级最高级；不存在的形式一律留空字符串，绝不允许硬凑或编造。
6. 没有的内容用空字符串或空数组。

JSON 字段：
- word: 字符串
- phonetics: 数组，元素 {{"region": "英", "text": "/音标/"}}，region 取值 英 或 美
- level: 数组，考试等级，取值 四级、六级、考研、雅思、托福，可多个，没有则空数组
- translation: 字符串，主要中文释义，多个用分号隔开
- meanings: 数组，元素 {{"pos": "英文词性", "posCn": "中文词性", "definitions": ["英文释义"]}}
- examples: 数组，2到3条，元素 {{"en": "英文例句", "zh": "中文翻译"}}
- synonyms: 数组，近义词
- antonyms: 数组，反义词
- forms: 对象，键为 plural、past、pastParticiple、presentParticiple、thirdPerson、comparative、superlative"""


def _extract_json(content):
    """从容错的模型输出中提取 JSON（处理代码块、前后多余文字）"""
    text = content.strip()
    if text.startswith("```"):
        # 去掉 ```json ... ``` 包裹
        text = text.strip("`").strip()
        if text[:4].lower() == "json":
            text = text[4:].strip()
    # 截取第一个 { 到最后一个 }，进一步容错
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        text = text[start:end + 1]
    return json.loads(text)


def _normalize(data, word):
    """规范化数据结构，保证前端字段齐全"""
    data.setdefault("word", word)
    data.setdefault("phonetics", [])
    data.setdefault("level", [])
    data.setdefault("translation", "")
    data.setdefault("meanings", [])
    data.setdefault("examples", [])
    data.setdefault("synonyms", [])
    data.setdefault("antonyms", [])
    data.setdefault("forms", {})

    forms = data["forms"]
    for key in ("plural", "past", "pastParticiple", "presentParticiple",
                "thirdPerson", "comparative", "superlative"):
        forms.setdefault(key, "")

    # 清理空的词形变化项，方便前端判断是否展示
    data["forms"] = {k: v for k, v in forms.items() if v}
    return data


def lookup(word, api_key=None):
    """
    查询单词，返回规范化后的 dict。
    命中缓存直接返回；失败抛出异常由调用方处理。
    """
    word = word.strip()
    key = word.lower()

    # 1. 检查缓存
    cached = _cache.get(key)
    if cached and cached[0] > time.time():
        return cached[1]

    # 2. 调用 GLM
    api_key = api_key or DEFAULT_KEY
    payload = json.dumps({
        "model": MODEL,
        "messages": [{"role": "user", "content": _build_prompt(word)}],
        "temperature": 0.1,
    }).encode("utf-8")

    req = urllib.request.Request(
        API_URL, data=payload,
        headers={
            "Authorization": "Bearer " + api_key,
            "Content-Type": "application/json",
        }
    )
    try:
        with urllib.request.urlopen(req, timeout=40) as resp:
            result = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"智谱接口返回错误 {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError("无法连接智谱接口，请稍后重试") from exc

    content = result["choices"][0]["message"]["content"]
    data = _normalize(_extract_json(content), word)

    # 3. 写入缓存
    _cache[key] = (time.time() + CACHE_TTL, data)
    return data

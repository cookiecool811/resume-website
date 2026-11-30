"""
本地词库访问层（数据源：ECDICT 导入的 dictionary.db）
只从本地 SQLite 读取，是基础查词的唯一数据源，不依赖任何外部 API。
负责把 ECDICT 的原始字段解析成前端易用的结构。
"""
import os
import re
import sqlite3

DB_PATH = os.path.join(os.path.dirname(__file__), "dictionary.db")

# ECDICT 考试标签 -> 中文展示名
TAG_MAP = {
    "zk": "中考",
    "gk": "高考",
    "cet4": "四级",
    "cet6": "六级",
    "ky": "考研",
    "toefl": "托福",
    "ielts": "雅思",
    "gre": "GRE",
    "gmat": "GMAT",
    "sat": "SAT",
}

# exchange 词形变化类型 -> 中文标签
EXCHANGE_MAP = {
    "p": "过去式",
    "d": "过去分词",
    "i": "现在分词",
    "3": "第三人称单数",
    "s": "复数",
    "r": "比较级",
    "t": "最高级",
    "0": "原型",
    "1": "原型变换",
}

# 匹配一行开头的词性前缀，如 "vt. "、"n. "、"a. "、"s. "
POS_PATTERN = re.compile(r"^([a-z]{1,4})\.\s+(.*)$")


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _split_lines(raw):
    """ECDICT 用字面量 \\n 分隔多条释义，拆成非空行"""
    if not raw:
        return []
    return [line.strip() for line in raw.split(r"\n") if line.strip()]


def _parse_entries(raw):
    """
    解析释义行，提取词性前缀与正文。
    返回 [{"pos": "vt.", "text": "..."}, ...]，无词性前缀时 pos 为空字符串。
    """
    entries = []
    for line in _split_lines(raw):
        match = POS_PATTERN.match(line)
        if match:
            entries.append({"pos": match.group(1) + ".", "text": match.group(2)})
        else:
            entries.append({"pos": "", "text": line})
    return entries


def _parse_tags(raw):
    """空格分隔的考试标签转中文，按已知映射过滤，保持原顺序"""
    if not raw:
        return []
    result = []
    for code in raw.split():
        name = TAG_MAP.get(code.lower())
        if name and name not in result:
            result.append(name)
    return result


def _parse_exchange(raw):
    """
    解析词形变化编码，如 "d:affected/i:affecting/3:affects"。
    返回 [{"label": "过去分词", "value": "affected"}, ...]，跳过原型类标记。
    """
    if not raw:
        return []
    result = []
    for item in raw.split("/"):
        if ":" not in item:
            continue
        code, value = item.split(":", 1)
        label = EXCHANGE_MAP.get(code.strip())
        # 只展示对学习者有意义的变化，忽略 lemma(0/1)
        if label and code not in ("0", "1") and value.strip():
            result.append({"label": label, "value": value.strip()})
    return result


def lookup_word(word):
    """
    查询单词基础信息，返回结构化 dict；查不到返回 None。
    大小写不敏感（与 ECDICT 一致）。
    """
    word = word.strip()
    conn = _connect()
    cur = conn.cursor()

    # 忽略大小写精确匹配
    cur.execute("SELECT * FROM stardict WHERE LOWER(word) = ?", (word.lower(),))
    row = cur.fetchone()
    if row is None:
        conn.close()
        return None

    data = {
        "word": row["word"],
        "phonetic": row["phonetic"],
        # 考试标签（中文）
        "tags": _parse_tags(row["tag"]),
        # 柯林斯星级与牛津3000标记
        "collins": row["collins"],
        "oxford": bool(row["oxford"]),
        # 中文释义、英文释义
        "translation": _parse_entries(row["translation"]),
        "definition": _parse_entries(row["definition"]),
        # 词形变化
        "exchange": _parse_exchange(row["exchange"]),
        "source": "local_database",
    }
    conn.close()
    return data


def suggest_words(prefix, limit=8):
    """
    搜索自动补全：按前缀匹配本地词库，返回候选词列表。
    优先返回词频高的常用词（frq 数值越小越常见，无词频数据的排后）。
    每项含单词 word、词性 pos、简短中文释义 brief。
    """
    prefix = prefix.strip().lower()
    if not prefix:
        return []

    # 转义 LIKE 通配符，避免用户输入 %、_ 时匹配异常
    escaped = prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    pattern = escaped + "%"

    conn = _connect()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT word, translation, frq FROM stardict
        WHERE LOWER(word) LIKE ? ESCAPE '\\'
        ORDER BY (frq IS NULL OR frq = 0), frq, word
        LIMIT ?
        """,
        (pattern, limit),
    )
    rows = cur.fetchall()
    conn.close()

    result = []
    for row in rows:
        entries = _parse_entries(row["translation"])
        first = entries[0] if entries else {"pos": "", "text": ""}
        brief = first["text"]
        if len(brief) > 26:
            brief = brief[:26] + "…"
        result.append({
            "word": row["word"],
            "pos": first["pos"],
            "brief": brief,
        })
    return result

"""
本地词库访问层
只从 SQLite 读取基础词典数据，是基础查词的唯一数据源
"""
import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(__file__), "dictionary.db")


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def lookup_word(word):
    """
    从本地数据库查询单词基础信息。
    返回结构化 dict；查不到返回 None。
    """
    word = word.strip().lower()
    conn = _connect()
    cur = conn.cursor()

    # 单词主信息（忽略大小写匹配）
    cur.execute("SELECT * FROM words WHERE LOWER(word) = ?", (word,))
    row = cur.fetchone()
    if row is None:
        conn.close()
        return None

    word_id = row["id"]

    # 词性与中文释义
    cur.execute(
        "SELECT pos, pos_cn, definition_cn FROM meanings "
        "WHERE word_id = ? ORDER BY id",
        (word_id,),
    )
    meanings = [
        {
            "pos": m["pos"],
            "posCn": m["pos_cn"],
            "definitionCn": m["definition_cn"],
        }
        for m in cur.fetchall()
    ]

    # 基础例句
    cur.execute(
        "SELECT en, zh FROM examples WHERE word_id = ? ORDER BY id",
        (word_id,),
    )
    examples = [
        {"en": e["en"], "zh": e["zh"]}
        for e in cur.fetchall()
    ]
    conn.close()

    return {
        "word": row["word"],
        "phonetics": [
            {"region": "英", "text": row["phonetic_uk"]},
            {"region": "美", "text": row["phonetic_us"]},
        ],
        "meanings": meanings,
        "examples": examples,
        "source": "local_database",
    }

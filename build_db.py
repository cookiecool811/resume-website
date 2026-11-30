"""
建库脚本：把 ECDICT 开源词典 ecdict.csv 导入本地 SQLite（dictionary.db）
数据 100% 来自 ECDICT（https://github.com/skywind3000/ECDICT），不手工改动释义。
运行：python build_db.py
"""
import csv
import os
import sqlite3

# 源 CSV 与目标数据库路径
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(BASE_DIR, "ECDICT-master", "ECDICT-master", "ecdict.csv")
DB_PATH = os.path.join(BASE_DIR, "dictionary.db")

# CSV 内个别字段很长，放开 csv 字段长度限制
csv.field_size_limit(10 ** 9)


def stripword(word):
    """ECDICT 模糊匹配键：去除非字母数字并转小写"""
    return "".join(ch for ch in word if ch.isalnum()).lower()


def to_int(value):
    """空字符串转 None，整数文本转 int"""
    if value is None or value == "":
        return None
    try:
        return int(value)
    except ValueError:
        return None


def is_core(row):
    """
    是否为需要保留的核心实用词。
    满足任一条件即保留：考试标签、柯林斯星级、牛津3000、BNC/当代词频有排名。
    被排除的是无任何词频与标注的极生僻词（专有名词、罕见派生词等）。
    保留词条的所有字段仍原样来自 ECDICT，不做手工改动。
    """
    if row["tag"].strip():
        return True
    if to_int(row["collins"]):
        return True
    if to_int(row["oxford"]) == 1:
        return True
    bnc, frq = to_int(row["bnc"]), to_int(row["frq"])
    return (bnc is not None and bnc > 0) or (frq is not None and frq > 0)


def main():
    # 重建数据库，保证可重复运行
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # 表结构与 ECDICT 字段一致，额外增加 sw 模糊键
    cur.execute(
        """
        CREATE TABLE stardict (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            word TEXT,
            sw TEXT,
            phonetic TEXT,
            definition TEXT,
            translation TEXT,
            pos TEXT,
            collins INTEGER,
            oxford INTEGER,
            tag TEXT,
            bnc INTEGER,
            frq INTEGER,
            exchange TEXT,
            detail TEXT,
            audio TEXT
        )
        """
    )

    count = 0
    with open(CSV_PATH, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = []
        for row in reader:
            # 只保留核心实用词，跳过无词频无标注的生僻词
            if not is_core(row):
                continue
            word = row["word"]
            rows.append((
                word,
                stripword(word),
                row["phonetic"],
                row["definition"],
                row["translation"],
                row["pos"],
                to_int(row["collins"]),
                to_int(row["oxford"]),
                row["tag"],
                to_int(row["bnc"]),
                to_int(row["frq"]),
                row["exchange"],
                row["detail"],
                row["audio"],
            ))
            count += 1
            # 分批提交，避免一次性占用过多内存
            if len(rows) >= 5000:
                cur.executemany(
                    "INSERT INTO stardict (word, sw, phonetic, definition, translation, "
                    "pos, collins, oxford, tag, bnc, frq, exchange, detail, audio) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    rows,
                )
                rows.clear()
        if rows:
            cur.executemany(
                "INSERT INTO stardict (word, sw, phonetic, definition, translation, "
                "pos, collins, oxford, tag, bnc, frq, exchange, detail, audio) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                rows,
            )

    # 精确匹配与模糊匹配索引
    cur.execute("CREATE INDEX idx_word ON stardict(word)")
    cur.execute("CREATE INDEX idx_sw ON stardict(sw)")
    conn.commit()
    conn.close()

    size_kb = os.path.getsize(DB_PATH) / 1024
    print(f"导入完成：{count} 条，dictionary.db 约 {size_kb / 1024:.1f} MB")


if __name__ == "__main__":
    main()

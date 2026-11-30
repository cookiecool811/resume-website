"""
构建本地 SQLite 词库 dictionary.db
基础查词的唯一数据源，不依赖任何外部 API
运行：python build_db.py
"""
import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(__file__), "dictionary.db")

# ============================================================
# 精选词库：音标、词性释义、例句（真实内容）
# ============================================================
WORDS = [
    {
        "word": "affect",
        "phonetic_uk": "/əˈfekt/",
        "phonetic_us": "/əˈfekt/",
        "meanings": [
            ("v.", "动词", "影响；对……产生作用；感动"),
            ("n.", "名词", "情感，感情（心理学专业用语）"),
        ],
        "examples": [
            ("The weather affects my mood.", "天气会影响我的情绪。"),
            ("Sleep can affect test performance.", "睡眠会影响考试表现。"),
        ],
    },
    {
        "word": "effect",
        "phonetic_uk": "/ɪˈfekt/",
        "phonetic_us": "/ɪˈfekt/",
        "meanings": [
            ("n.", "名词", "效果；影响；结果"),
            ("v.", "动词", "使发生；实现，达到"),
        ],
        "examples": [
            ("The medicine had an immediate effect.", "这药立刻见效了。"),
            ("The weather has a big effect on my mood.", "天气对我的情绪影响很大。"),
        ],
    },
    {
        "word": "adapt",
        "phonetic_uk": "/əˈdæpt/",
        "phonetic_us": "/əˈdæpt/",
        "meanings": [
            ("v.", "动词", "适应；改编，改写"),
        ],
        "examples": [
            ("It takes time to adapt to a new city.", "适应一座新城市需要时间。"),
            ("The novel was adapted into a movie.", "这部小说被改编成了电影。"),
        ],
    },
    {
        "word": "adopt",
        "phonetic_uk": "/əˈdɒpt/",
        "phonetic_us": "/əˈdɑːpt/",
        "meanings": [
            ("v.", "动词", "收养；采用，采纳"),
        ],
        "examples": [
            ("They adopted a child last year.", "他们去年收养了一个孩子。"),
            ("The company adopted a new policy.", "公司采用了一项新政策。"),
        ],
    },
    {
        "word": "adept",
        "phonetic_uk": "/əˈdept/",
        "phonetic_us": "/əˈdept/",
        "meanings": [
            ("adj.", "形容词", "熟练的，擅长的"),
            ("n.", "名词", "能手，内行"),
        ],
        "examples": [
            ("She is adept at solving problems.", "她擅长解决问题。"),
        ],
    },
    {
        "word": "quite",
        "phonetic_uk": "/kwaɪt/",
        "phonetic_us": "/kwaɪt/",
        "meanings": [
            ("adv.", "副词", "相当；完全，十分"),
        ],
        "examples": [
            ("The movie was quite good.", "这部电影相当不错。"),
            ("I quite agree with you.", "我完全同意你的看法。"),
        ],
    },
    {
        "word": "quiet",
        "phonetic_uk": "/ˈkwaɪət/",
        "phonetic_us": "/ˈkwaɪət/",
        "meanings": [
            ("adj.", "形容词", "安静的，宁静的"),
            ("n.", "名词", "安静，宁静"),
            ("v.", "动词", "使安静，平静"),
        ],
        "examples": [
            ("Please keep quiet in the library.", "在图书馆请保持安静。"),
            ("The room was quiet and peaceful.", "房间里安静又祥和。"),
        ],
    },
    {
        "word": "big",
        "phonetic_uk": "/bɪɡ/",
        "phonetic_us": "/bɪɡ/",
        "meanings": [
            ("adj.", "形容词", "大的，巨大的；重要的"),
        ],
        "examples": [
            ("They live in a big house.", "他们住在一栋大房子里。"),
            ("This is a big decision for us.", "这对我们来说是个重要的决定。"),
        ],
    },
    {
        "word": "large",
        "phonetic_uk": "/lɑːdʒ/",
        "phonetic_us": "/lɑːrdʒ/",
        "meanings": [
            ("adj.", "形容词", "大的，大型的；大量的"),
        ],
        "examples": [
            ("She ordered a large coffee.", "她点了一大杯咖啡。"),
            ("A large number of people came.", "来了很多人。"),
        ],
    },
    {
        "word": "huge",
        "phonetic_uk": "/hjuːdʒ/",
        "phonetic_us": "/hjuːdʒ/",
        "meanings": [
            ("adj.", "形容词", "巨大的，庞大的"),
        ],
        "examples": [
            ("The project was a huge success.", "这个项目取得了巨大成功。"),
            ("They have a huge dog.", "他们有一只大狗。"),
        ],
    },
    {
        "word": "enormous",
        "phonetic_uk": "/ɪˈnɔːməs/",
        "phonetic_us": "/ɪˈnɔːrməs/",
        "meanings": [
            ("adj.", "形容词", "巨大的，极大的"),
        ],
        "examples": [
            ("The building is enormous.", "这栋建筑非常庞大。"),
            ("She has an enormous amount of work.", "她有大量的工作。"),
        ],
    },
    {
        "word": "apple",
        "phonetic_uk": "/ˈæp.əl/",
        "phonetic_us": "/ˈæp.əl/",
        "meanings": [
            ("n.", "名词", "苹果；苹果树"),
        ],
        "examples": [
            ("I have an apple in my pocket.", "我口袋里有一个苹果。"),
            ("The apple tree is in full bloom.", "苹果树开满了花。"),
        ],
    },
    {
        "word": "book",
        "phonetic_uk": "/bʊk/",
        "phonetic_us": "/bʊk/",
        "meanings": [
            ("n.", "名词", "书，书籍；本子"),
            ("v.", "动词", "预订，预约"),
        ],
        "examples": [
            ("She is reading a book.", "她正在看书。"),
            ("I booked a table for two.", "我预订了一张两人桌。"),
        ],
    },
    {
        "word": "run",
        "phonetic_uk": "/rʌn/",
        "phonetic_us": "/rʌn/",
        "meanings": [
            ("v.", "动词", "跑，奔跑；运行；经营；运转"),
            ("n.", "名词", "奔跑；一段时间；连续"),
        ],
        "examples": [
            ("I run every morning.", "我每天早上跑步。"),
            ("He runs a small business.", "他经营一家小公司。"),
        ],
    },
    {
        "word": "hello",
        "phonetic_uk": "/həˈləʊ/",
        "phonetic_us": "/həˈloʊ/",
        "meanings": [
            ("int.", "感叹词", "你好，喂（问候语）"),
            ("n.", "名词", "问候，招呼"),
        ],
        "examples": [
            ("Hello, everyone.", "大家好。"),
            ("Hello? How may I help you?", "喂？我能帮您什么吗？"),
        ],
    },
    {
        "word": "serendipity",
        "phonetic_uk": "/ˌserənˈdɪpəti/",
        "phonetic_us": "/ˌserənˈdɪpəti/",
        "meanings": [
            ("n.", "名词", "意外发现美好事物的运气；机缘巧合"),
        ],
        "examples": [
            ("Meeting her was pure serendipity.", "遇见她纯属机缘巧合。"),
        ],
    },
    {
        "word": "resilient",
        "phonetic_uk": "/rɪˈzɪliənt/",
        "phonetic_us": "/rɪˈzɪliənt/",
        "meanings": [
            ("adj.", "形容词", "有弹性的；能迅速恢复的，适应力强的"),
        ],
        "examples": [
            ("Children are often very resilient.", "孩子们往往适应力很强。"),
        ],
    },
    {
        "word": "ubiquitous",
        "phonetic_uk": "/juːˈbɪkwɪtəs/",
        "phonetic_us": "/juːˈbɪkwətəs/",
        "meanings": [
            ("adj.", "形容词", "无处不在的，普遍存在的"),
        ],
        "examples": [
            ("Smartphones are ubiquitous now.", "如今智能手机无处不在。"),
        ],
    },
    {
        "word": "look forward to",
        "phonetic_uk": "/lʊk ˈfɔːwəd tuː/",
        "phonetic_us": "/lʊk ˈfɔːrwərd tuː/",
        "meanings": [
            ("phr.", "短语", "期待，盼望"),
        ],
        "examples": [
            ("I'm looking forward to our trip.", "我期待着我们的旅行。"),
        ],
    },
    {
        "word": "time",
        "phonetic_uk": "/taɪm/",
        "phonetic_us": "/taɪm/",
        "meanings": [
            ("n.", "名词", "时间；时刻；次数；时代"),
            ("v.", "动词", "为……安排时间；计时"),
        ],
        "examples": [
            ("What time is it?", "现在几点了？"),
            ("I had a great time.", "我玩得很开心。"),
        ],
    },
    {
        "word": "work",
        "phonetic_uk": "/wɜːk/",
        "phonetic_us": "/wɜːrk/",
        "meanings": [
            ("v.", "动词", "工作；运转；起作用"),
            ("n.", "名词", "工作；作品；工厂"),
        ],
        "examples": [
            ("She works in a hospital.", "她在医院工作。"),
            ("The plan worked perfectly.", "这个计划非常奏效。"),
        ],
    },
    {
        "word": "good",
        "phonetic_uk": "/ɡʊd/",
        "phonetic_us": "/ɡʊd/",
        "meanings": [
            ("adj.", "形容词", "好的；令人愉快的；擅长的"),
            ("n.", "名词", "好处，利益；善行"),
        ],
        "examples": [
            ("This is a good book.", "这是一本好书。"),
            ("She is good at math.", "她擅长数学。"),
        ],
    },
    {
        "word": "person",
        "phonetic_uk": "/ˈpɜːsn/",
        "phonetic_us": "/ˈpɜːrsn/",
        "meanings": [
            ("n.", "名词", "人；个人"),
        ],
        "examples": [
            ("He is a very kind person.", "他是一个非常善良的人。"),
        ],
    },
    {
        "word": "problem",
        "phonetic_uk": "/ˈprɒbləm/",
        "phonetic_us": "/ˈprɑːbləm/",
        "meanings": [
            ("n.", "名词", "问题，难题；困难"),
        ],
        "examples": [
            ("We need to solve this problem.", "我们需要解决这个问题。"),
            ("No problem at all.", "完全没问题。"),
        ],
    },
]


def build():
    """删除旧库并重新构建"""
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # 单词表
    cur.execute("""
        CREATE TABLE words (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            word TEXT UNIQUE NOT NULL,
            phonetic_uk TEXT,
            phonetic_us TEXT
        )
    """)
    # 释义表
    cur.execute("""
        CREATE TABLE meanings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            word_id INTEGER NOT NULL,
            pos TEXT,
            pos_cn TEXT,
            definition_cn TEXT,
            FOREIGN KEY (word_id) REFERENCES words(id)
        )
    """)
    # 例句表
    cur.execute("""
        CREATE TABLE examples (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            word_id INTEGER NOT NULL,
            en TEXT,
            zh TEXT,
            FOREIGN KEY (word_id) REFERENCES words(id)
        )
    """)

    for item in WORDS:
        cur.execute(
            "INSERT INTO words (word, phonetic_uk, phonetic_us) VALUES (?, ?, ?)",
            (item["word"], item["phonetic_uk"], item["phonetic_us"]),
        )
        word_id = cur.lastrowid

        for pos, pos_cn, definition in item["meanings"]:
            cur.execute(
                "INSERT INTO meanings (word_id, pos, pos_cn, definition_cn) "
                "VALUES (?, ?, ?, ?)",
                (word_id, pos, pos_cn, definition),
            )

        for en, zh in item["examples"]:
            cur.execute(
                "INSERT INTO examples (word_id, en, zh) VALUES (?, ?, ?)",
                (word_id, en, zh),
            )

    conn.commit()

    # 统计输出
    cur.execute("SELECT COUNT(*) FROM words")
    word_count = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM meanings")
    meaning_count = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM examples")
    example_count = cur.fetchone()[0]
    conn.close()

    print(f"词库构建完成：{word_count} 个单词，{meaning_count} 条释义，{example_count} 条例句")
    print("数据库位置：", DB_PATH)


if __name__ == "__main__":
    build()

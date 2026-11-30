/* ============================================================
   云词 · 前端逻辑
   基础查词（本地数据库）立即渲染，AI 拓展异步加载、失败降级
   ============================================================ */

// ---------- 本地存储 ----------
const HISTORY_KEY = "yunci_history_v1";
const FAVORITE_KEY = "yunci_favorite_v1";
const MAX_HISTORY = 20;

function loadList(key) {
    try {
        return JSON.parse(localStorage.getItem(key)) || [];
    } catch (e) {
        return [];
    }
}

function saveList(key, list) {
    localStorage.setItem(key, JSON.stringify(list));
}

let historyWords = loadList(HISTORY_KEY);
let favoriteWords = loadList(FAVORITE_KEY);
let currentWord = "";

// ---------- 视图 DOM ----------
const homeView = document.getElementById("homeView");
const loadingView = document.getElementById("loadingView");
const resultView = document.getElementById("resultView");
const errorView = document.getElementById("errorView");
const errorText = document.getElementById("errorText");

const searchForm = document.getElementById("searchForm");
const searchInput = document.getElementById("searchInput");
const clearInput = document.getElementById("clearInput");

// ---------- 视图切换 ----------
function show(view) {
    homeView.hidden = view !== "home";
    loadingView.hidden = view !== "loading";
    resultView.hidden = view !== "result";
    errorView.hidden = view !== "error";
    window.scrollTo({ top: 0 });
}

// ---------- TTS 发音 ----------
function speak(text, btn) {
    if (!("speechSynthesis" in window)) {
        return;
    }
    speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = "en-US";
    utter.rate = 0.92;
    if (btn) {
        btn.classList.add("speaking");
        utter.onend = () => btn.classList.remove("speaking");
        utter.onerror = () => btn.classList.remove("speaking");
    }
    speechSynthesis.speak(utter);
}

// ============================================================
// 主查询流程
// ============================================================
async function lookup(word) {
    word = (word || "").trim();
    if (!word) {
        searchInput.focus();
        return;
    }

    currentWord = word;
    searchInput.value = word;
    clearInput.classList.add("show");
    show("loading");

    // 1. 基础查词（本地数据库，主流程）
    let base;
    try {
        const resp = await fetch("/api/word/" + encodeURIComponent(word));
        const json = await resp.json();
        if (!resp.ok || !json.ok) {
            showError(json.error || "没有查到这个词");
            return;
        }
        base = json.data;
    } catch (e) {
        showError("网络出了点问题，请检查后重试");
        return;
    }

    // 2. 立即渲染基础结果（不等待拓展）
    renderBase(base);
    addHistory(base.word);
    show("result");

    // 3. 异步加载 AI 拓展（不阻塞，失败不影响基础结果）
    loadExtra(base.word);
}

function showError(msg) {
    errorText.textContent = msg;
    show("error");
}

// ============================================================
// 基础内容渲染（本地数据）
// ============================================================
function renderBase(d) {
    document.getElementById("wordName").textContent = d.word;

    // 收藏状态
    const favBtn = document.getElementById("favBtn");
    favBtn.classList.toggle("active", favoriteWords.includes(d.word.toLowerCase()));

    // 音标 + 发音
    const phoneticList = document.getElementById("phoneticList");
    phoneticList.innerHTML = "";
    (d.phonetics || []).forEach(p => {
        const item = document.createElement("div");
        item.className = "phonetic";
        item.innerHTML =
            '<span class="region">' + p.region + '</span>' +
            '<span>' + (p.text || "") + '</span>' +
            '<button class="speak-btn" aria-label="朗读">🔊</button>';
        item.querySelector(".speak-btn").addEventListener("click", function () {
            speak(d.word, this);
        });
        phoneticList.appendChild(item);
    });

    // 中文释义（按词性分组）
    const meaningList = document.getElementById("baseMeaningList");
    meaningList.innerHTML = "";
    (d.meanings || []).forEach(m => {
        const badge = document.createElement("div");
        badge.className = "pos-badge";
        badge.textContent = m.pos + " " + m.posCn;
        meaningList.appendChild(badge);

        const line = document.createElement("div");
        line.className = "def-line";
        line.textContent = m.definitionCn;
        meaningList.appendChild(line);
    });

    // 基础例句
    const exampleList = document.getElementById("baseExampleList");
    exampleList.innerHTML = "";
    (d.examples || []).forEach(ex => {
        const item = document.createElement("div");
        item.className = "example";
        item.innerHTML =
            '<div class="example-en">' + ex.en +
            '<button class="ex-speak" aria-label="朗读例句">🔊</button></div>' +
            '<div class="example-zh">' + (ex.zh || "") + '</div>';
        item.querySelector(".ex-speak").addEventListener("click", () => speak(ex.en));
        exampleList.appendChild(item);
    });
}

// ============================================================
// AI 拓展异步加载
// ============================================================
async function loadExtra(word) {
    const skeleton = document.getElementById("extraSkeleton");
    const content = document.getElementById("extraContent");
    const unavailable = document.getElementById("extraUnavailable");

    // 重置为骨架屏状态
    content.hidden = true;
    unavailable.hidden = true;
    skeleton.hidden = false;

    let json;
    try {
        const resp = await fetch("/api/word/" + encodeURIComponent(word) + "/extra");
        json = await resp.json();
    } catch (e) {
        showUnavailable();
        return;
    }

    // 拓展失败/不可用 → 降级提示，基础结果不受影响
    if (!json.ok || !json.available) {
        showUnavailable();
        return;
    }

    renderExtra(json.data);
    skeleton.hidden = true;
    content.hidden = false;
}

function showUnavailable() {
    document.getElementById("extraSkeleton").hidden = true;
    document.getElementById("extraUnavailable").hidden = false;
}

// ---------- 拓展内容渲染 ----------
function renderExtra(d) {
    // 1. 学习要点（补充中文 + 记忆技巧）
    const notes = [...(d.rare_chinese_notes || []), ...(d.memory_tips || [])];
    toggleExtraCard("extraNotes", notes.length);
    if (notes.length) {
        document.getElementById("notesBody").innerHTML =
            '<div class="collapse-inner">' +
            notes.map(n => '<div class="note-line">' + n + "</div>").join("") +
            "</div>";
    }

    // 2. 语境理解
    const contexts = d.contextual_meanings || [];
    toggleExtraCard("extraContext", contexts.length);
    if (contexts.length) {
        document.getElementById("contextBody").innerHTML =
            '<div class="collapse-inner">' +
            contexts.map(c =>
                '<div class="context-item">' +
                '<div class="context-scene">' + c.scene + "</div>" +
                '<div class="context-meaning">' + c.meaning + "</div>" +
                miniExample(c.example) +
                "</div>"
            ).join("") +
            "</div>";
    }

    // 3. 近义词辨析
    const synonyms = d.synonyms || [];
    toggleExtraCard("extraSynonym", synonyms.length);
    if (synonyms.length) {
        document.getElementById("synonymBody").innerHTML =
            '<div class="collapse-inner">' +
            synonyms.map(s =>
                '<div class="syn-item">' +
                '<div class="syn-word">' + s.word + "</div>" +
                (s.formality ? '<span class="syn-formality">' + s.formality + "</span>" : "") +
                '<div class="syn-diff">' + s.difference + "</div>" +
                miniExample(s.example) +
                "</div>"
            ).join("") +
            "</div>";
    }

    // 4. 形近词比较
    const confusables = d.confusable_words || [];
    toggleExtraCard("extraConfusable", confusables.length);
    if (confusables.length) {
        document.getElementById("confusableBody").innerHTML =
            '<div class="collapse-inner">' +
            confusables.map(c =>
                '<div class="confusable-item">' +
                '<div class="confusable-word">' + c.word + "</div>" +
                '<div class="confusable-diff">' + c.difference + "</div>" +
                (c.memory_tip ? '<div class="memory-tip">💡 ' + c.memory_tip + "</div>" : "") +
                (c.examples || []).map(ex => miniExample(ex)).join("") +
                "</div>"
            ).join("") +
            "</div>";
    }

    // 5. 常见搭配
    const collocations = d.collocations || [];
    toggleExtraCard("extraCollocation", collocations.length);
    if (collocations.length) {
        document.getElementById("collocationBody").innerHTML =
            '<div class="collapse-inner">' +
            collocations.map(c =>
                '<div class="collocation-item">' +
                '<span class="collocation-phrase">' + c.phrase + "</span>" +
                '<span class="collocation-zh">' + (c.zh || "") + "</span>" +
                "</div>" +
                miniExample(c.example)
            ).join("") +
            "</div>";
    }

    bindSpeakButtons();
}

// 有内容才显示对应拓展卡片，否则隐藏
function toggleExtraCard(cardId, hasContent) {
    document.getElementById(cardId).hidden = !hasContent;
    document.getElementById(cardId).classList.remove("open");
}

// 构造内嵌小例句（英文 + 中文）
function miniExample(ex) {
    if (!ex || !ex.en) {
        return "";
    }
    return (
        '<div class="mini-example">' +
        '<div class="me-en">' + ex.en + ' <span class="ex-speak">🔊</span></div>' +
        (ex.zh ? "<div>" + ex.zh + "</div>" : "") +
        "</div>"
    );
}

// 为动态生成的拓展内容绑定发音
function bindSpeakButtons() {
    document.querySelectorAll(".mini-example .ex-speak").forEach(btn => {
        btn.addEventListener("click", () => {
            const en = btn.closest(".mini-example").querySelector(".me-en");
            speak(en.textContent.replace("🔊", "").trim());
        });
    });
}

// ============================================================
// 折叠交互（事件委托）
// ============================================================
document.addEventListener("click", e => {
    const btn = e.target.closest(".collapse-btn");
    if (btn) {
        btn.closest(".extra-card").classList.toggle("open");
    }
});

// ============================================================
// 历史与收藏
// ============================================================
function addHistory(word) {
    const w = word.toLowerCase();
    historyWords = historyWords.filter(h => h !== w);
    historyWords.unshift(w);
    if (historyWords.length > MAX_HISTORY) {
        historyWords = historyWords.slice(0, MAX_HISTORY);
    }
    saveList(HISTORY_KEY, historyWords);
    renderHomeChips();
}

function toggleFavorite(word) {
    const w = word.toLowerCase();
    const favBtn = document.getElementById("favBtn");
    if (favoriteWords.includes(w)) {
        favoriteWords = favoriteWords.filter(f => f !== w);
        favBtn.classList.remove("active");
    } else {
        favoriteWords.unshift(w);
        favBtn.classList.add("active");
        favBtn.classList.add("pop");
        setTimeout(() => favBtn.classList.remove("pop"), 450);
    }
    saveList(FAVORITE_KEY, favoriteWords);
    renderHomeChips();
}

// ---------- 首页 chip 渲染 ----------
function renderHomeChips() {
    fillChips("historyChips", historyWords, "还没有查询记录");
    fillChips("favoriteChips", favoriteWords, "还没有收藏单词");
}

function fillChips(containerId, words, emptyText) {
    const container = document.getElementById(containerId);
    container.innerHTML = "";
    if (!words.length) {
        const tip = document.createElement("span");
        tip.className = "chip empty-tip";
        tip.textContent = emptyText;
        container.appendChild(tip);
        return;
    }
    words.forEach(w => {
        const chip = document.createElement("button");
        chip.className = "chip";
        chip.textContent = w;
        chip.addEventListener("click", () => lookup(w));
        container.appendChild(chip);
    });
}

// ============================================================
// 事件绑定
// ============================================================
searchForm.addEventListener("submit", e => {
    e.preventDefault();
    lookup(searchInput.value);
});

searchInput.addEventListener("input", () => {
    clearInput.classList.toggle("show", searchInput.value.length > 0);
});

clearInput.addEventListener("click", () => {
    searchInput.value = "";
    clearInput.classList.remove("show");
    searchInput.focus();
});

document.getElementById("favBtn").addEventListener("click", () => {
    if (currentWord) {
        toggleFavorite(currentWord);
    }
});

document.getElementById("backBtn").addEventListener("click", () => show("home"));

document.getElementById("retryBtn").addEventListener("click", () => lookup(currentWord));

document.getElementById("clearHistory").addEventListener("click", () => {
    if (!historyWords.length) return;
    historyWords = [];
    saveList(HISTORY_KEY, historyWords);
    renderHomeChips();
});

// 热门词
document.querySelectorAll(".chip.hot").forEach(chip => {
    chip.addEventListener("click", () => lookup(chip.textContent.trim()));
});

// 初始化
renderHomeChips();

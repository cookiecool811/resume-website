/* ============================================================
   云词 · 前端逻辑
   查询、渲染、TTS 发音、历史记录、收藏（localStorage）
   ============================================================ */

// ---------- 本地存储键 ----------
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

// ---------- DOM 引用 ----------
const searchForm = document.getElementById("searchForm");
const searchInput = document.getElementById("searchInput");
const clearInput = document.getElementById("clearInput");

const homeView = document.getElementById("homeView");
const loadingView = document.getElementById("loadingView");
const resultView = document.getElementById("resultView");
const errorView = document.getElementById("errorView");
const errorText = document.getElementById("errorText");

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

// ---------- 查询 ----------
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

    try {
        const resp = await fetch("/api/lookup?q=" + encodeURIComponent(word));
        const json = await resp.json();

        if (!json.ok) {
            showError(json.error || "查询失败，请稍后重试");
            return;
        }

        renderResult(json.data);
        addHistory(word);
        show("result");
    } catch (e) {
        showError("网络出了点问题，请检查网络后重试");
    }
}

function showError(msg) {
    errorText.textContent = msg;
    show("error");
}

// ---------- 渲染结果 ----------
function renderResult(d) {
    // 单词
    document.getElementById("wordName").textContent = d.word;

    // 收藏状态
    const favBtn = document.getElementById("favBtn");
    const isFav = favoriteWords.includes(d.word.toLowerCase());
    favBtn.classList.toggle("active", isFav);

    // 等级标签
    const levelTags = document.getElementById("levelTags");
    levelTags.innerHTML = "";
    (d.level || []).forEach(lv => {
        const tag = document.createElement("span");
        tag.className = "level-tag";
        tag.textContent = lv;
        levelTags.appendChild(tag);
    });

    // 音标 + 发音
    const phoneticList = document.getElementById("phoneticList");
    phoneticList.innerHTML = "";
    const phonetics = d.phonetics && d.phonetics.length ? d.phonetics : [{ region: "", text: "" }];
    phonetics.slice(0, 2).forEach(p => {
        const item = document.createElement("div");
        item.className = "phonetic";
        item.innerHTML =
            (p.region ? '<span class="region">' + p.region + '</span>' : "") +
            '<span>' + (p.text || "") + '</span>' +
            '<button class="speak-btn" aria-label="朗读">🔊</button>';
        item.querySelector(".speak-btn").addEventListener("click", function () {
            speak(d.word, this);
        });
        phoneticList.appendChild(item);
    });

    // 中文释义
    document.getElementById("translation").textContent = d.translation || "暂无中文释义";

    // 英文释义
    const meaningList = document.getElementById("meaningList");
    meaningList.innerHTML = "";
    (d.meanings || []).forEach(m => {
        const group = document.createElement("div");
        group.className = "meaning-group";
        let html = '<span class="pos-badge">' + (m.posCn || m.pos) + " " + m.pos + '</span>';
        (m.definitions || []).forEach(def => {
            html += '<div class="def-line">' + def + '</div>';
        });
        group.innerHTML = html;
        meaningList.appendChild(group);
    });

    // 例句
    const exampleList = document.getElementById("exampleList");
    exampleList.innerHTML = "";
    (d.examples || []).forEach(ex => {
        const item = document.createElement("div");
        item.className = "example";
        item.innerHTML =
            '<div class="example-en">' + ex.en +
            '<button class="ex-speak" aria-label="朗读例句">🔊</button></div>' +
            '<div class="example-zh">' + (ex.zh || "") + '</div>';
        item.querySelector(".ex-speak").addEventListener("click", function () {
            speak(ex.en);
        });
        exampleList.appendChild(item);
    });

    // 近反义词（点击可跳转查询）
    const nymRows = document.getElementById("nymRows");
    nymRows.innerHTML = "";
    const hasNym = (d.synonyms && d.synonyms.length) || (d.antonyms && d.antonyms.length);
    if (hasNym) {
        if (d.synonyms && d.synonyms.length) {
            nymRows.appendChild(buildNymRow("近义词", d.synonyms, "syn"));
        }
        if (d.antonyms && d.antonyms.length) {
            nymRows.appendChild(buildNymRow("反义词", d.antonyms, "ant"));
        }
    } else {
        nymRows.innerHTML = '<p style="color:var(--ink-3);font-size:14px">暂无近反义词</p>';
    }

    // 词形变化
    const formGrid = document.getElementById("formGrid");
    formGrid.innerHTML = "";
    const formLabels = {
        plural: "复数", past: "过去式", pastParticiple: "过去分词",
        presentParticiple: "现在分词", thirdPerson: "第三人称单数",
        comparative: "比较级", superlative: "最高级"
    };
    const formEntries = Object.entries(d.forms || {}).filter(([, v]) => v);
    if (formEntries.length) {
        formEntries.forEach(([k, v]) => {
            const item = document.createElement("div");
            item.className = "form-item";
            item.innerHTML =
                '<div class="form-label">' + (formLabels[k] || k) + '</div>' +
                '<div class="form-value">' + v + '</div>';
            formGrid.appendChild(item);
        });
    } else {
        formGrid.innerHTML = '<p style="color:var(--ink-3);font-size:14px">暂无词形变化</p>';
    }
}

function buildNymRow(label, words, cls) {
    const row = document.createElement("div");
    row.className = "nym-row";
    let html = '<div class="nym-label">' + label + '</div><div class="nym-chips">';
    words.forEach(w => {
        html += '<button class="nym-chip ' + cls + '">' + w + '</button>';
    });
    html += "</div>";
    row.innerHTML = html;
    row.querySelectorAll(".nym-chip").forEach(chip => {
        chip.addEventListener("click", () => lookup(chip.textContent));
    });
    return row;
}

// ---------- 历史记录 ----------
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

// ---------- 收藏 ----------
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
    fillChipContainer("historyChips", historyWords, "还没有查询记录");
    fillChipContainer("favoriteChips", favoriteWords, "还没有收藏单词");
}

function fillChipContainer(containerId, words, emptyText) {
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

// ---------- 事件绑定 ----------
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

document.getElementById("backBtn").addEventListener("click", () => {
    show("home");
});

document.getElementById("retryBtn").addEventListener("click", () => {
    lookup(currentWord);
});

document.getElementById("clearHistory").addEventListener("click", () => {
    if (!historyWords.length) return;
    historyWords = [];
    saveList(HISTORY_KEY, historyWords);
    renderHomeChips();
});

// 热门词
document.querySelectorAll(".chip.hot").forEach(chip => {
    chip.addEventListener("click", () => lookup(chip.dataset.word));
});

// ---------- 初始化 ----------
renderHomeChips();

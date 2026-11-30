/* ===== 云词词典 — 前端逻辑 ===== */

// ---------- 本地存储 ----------
const HISTORY_KEY = "yunci_history";
const FAVORITE_KEY = "yunci_favorites";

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

let history = loadList(HISTORY_KEY);
let favorites = loadList(FAVORITE_KEY);
let currentWord = "";

// ---------- DOM ----------
const searchForm = document.getElementById("searchForm");
const searchInput = document.getElementById("searchInput");
const clearInputBtn = document.getElementById("clearInput");
const welcome = document.getElementById("welcome");
const loading = document.getElementById("loading");
const result = document.getElementById("result");
const errorBox = document.getElementById("errorBox");
const errorText = document.getElementById("errorText");
const wordText = document.getElementById("wordText");
const favBtn = document.getElementById("favBtn");
const phoneticRow = document.getElementById("phoneticRow");
const translationText = document.getElementById("translationText");
const meaningList = document.getElementById("meaningList");
const exampleList = document.getElementById("exampleList");
const exampleBlock = document.getElementById("exampleBlock");
const meaningBlock = document.getElementById("meaningBlock");
const translationBlock = document.getElementById("translationBlock");
const historyList = document.getElementById("historyList");
const favoriteList = document.getElementById("favoriteList");
const sidebar = document.getElementById("sidebar");
const mobileMenuBtn = document.getElementById("mobileMenuBtn");

// ---------- 发音 ----------
function speak(text, btn) {
    if (!("speechSynthesis" in window)) {
        alert("当前浏览器不支持语音朗读");
        return;
    }
    speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = "en-US";
    utter.rate = 0.92;
    if (btn) {
        btn.classList.add("playing");
        utter.onend = () => btn.classList.remove("playing");
        utter.onerror = () => btn.classList.remove("playing");
    }
    speechSynthesis.speak(utter);
}

// ---------- 视图切换 ----------
function showView(name) {
    welcome.hidden = name !== "welcome";
    loading.hidden = name !== "loading";
    result.hidden = name !== "result";
    errorBox.hidden = name !== "error";
}

// ---------- 查询 ----------
async function lookup(word) {
    word = word.trim();
    if (!word) {
        searchInput.focus();
        return;
    }

    currentWord = word;
    searchInput.value = word;
    showView("loading");

    try {
        const resp = await fetch("/api/lookup?q=" + encodeURIComponent(word));
        const data = await resp.json();

        if (!data.ok) {
            showError(data.error || "查询失败");
            return;
        }

        const hasDict = data.dict && data.dict.meanings && data.dict.meanings.length;
        const hasTrans = data.translation && data.translation.length;

        if (!hasDict && !hasTrans) {
            showError("没有查到这个词，检查一下拼写试试");
            return;
        }

        renderResult(data);
        addHistory(word);
        showView("result");
    } catch (e) {
        showError("网络出了点问题，稍后再试");
    }
}

function showError(msg) {
    errorText.textContent = msg;
    showView("error");
}

// ---------- 渲染结果 ----------
function renderResult(data) {
    wordText.textContent = data.word;

    // 收藏状态
    const isFav = favorites.includes(data.word.toLowerCase());
    favBtn.classList.toggle("active", isFav);
    favBtn.querySelector(".fav-star").textContent = isFav ? "★" : "☆";

    // 音标
    phoneticRow.innerHTML = "";
    const phonetics = data.dict ? data.dict.phonetics : [];
    if (data.dict && data.dict.phonetic) {
        phonetics.unshift({ text: data.dict.phonetic, audio: "" });
    }
    // 去重
    const seen = new Set();
    const uniquePhon = phonetics.filter(p => {
        if (seen.has(p.text)) return false;
        seen.add(p.text);
        return true;
    });

    if (uniquePhon.length) {
        uniquePhon.slice(0, 2).forEach((p, i) => {
            const item = document.createElement("div");
            item.className = "phonetic-item";
            const region = i === 0 ? "英" : "美";
            item.innerHTML =
                '<span class="region">' + region + '</span>' +
                '<span>' + p.text + '</span>' +
                '<button class="speak-btn" title="朗读">🔊</button>';
            item.querySelector(".speak-btn").addEventListener("click", function () {
                speak(data.word, this);
            });
            phoneticRow.appendChild(item);
        });
    } else {
        const item = document.createElement("div");
        item.className = "phonetic-item";
        item.innerHTML = '<button class="speak-btn" title="朗读">🔊 朗读</button>';
        item.querySelector(".speak-btn").addEventListener("click", function () {
            speak(data.word, this);
        });
        phoneticRow.appendChild(item);
    }

    // 中文翻译
    if (data.translation) {
        translationBlock.style.display = "";
        translationText.textContent = data.translation;
    } else {
        translationBlock.style.display = "none";
    }

    // 英文释义
    meaningList.innerHTML = "";
    const examples = [];
    if (data.dict && data.dict.meanings.length) {
        meaningBlock.style.display = "";
        data.dict.meanings.forEach(m => {
            const group = document.createElement("div");
            group.className = "meaning-group";
            let html = '<span class="pos-tag">' + m.partOfSpeech + '</span>';
            m.definitions.forEach(d => {
                html += '<div class="def-item">' + d.definition + '</div>';
                if (d.example) examples.push(d.example);
            });
            group.innerHTML = html;
            meaningList.appendChild(group);
        });
    } else {
        meaningBlock.style.display = "none";
    }

    // 例句
    exampleList.innerHTML = "";
    if (examples.length) {
        exampleBlock.style.display = "";
        examples.slice(0, 5).forEach(ex => {
            const item = document.createElement("div");
            item.className = "example-item";
            item.innerHTML =
                '<div class="example-en">' + ex +
                '<button class="speak-mini" title="朗读例句">🔊</button></div>';
            item.querySelector(".speak-mini").addEventListener("click", function () {
                speak(ex, this);
            });
            exampleList.appendChild(item);
        });
    } else {
        exampleBlock.style.display = "none";
    }
}

// ---------- 历史记录 ----------
function addHistory(word) {
    const w = word.toLowerCase();
    history = history.filter(h => h !== w);
    history.unshift(w);
    if (history.length > 50) history = history.slice(0, 50);
    saveList(HISTORY_KEY, history);
    renderSideLists();
}

function removeHistory(word) {
    history = history.filter(h => h !== word);
    saveList(HISTORY_KEY, history);
    renderSideLists();
}

// ---------- 收藏 ----------
function toggleFavorite(word) {
    const w = word.toLowerCase();
    if (favorites.includes(w)) {
        favorites = favorites.filter(f => f !== w);
    } else {
        favorites.unshift(w);
    }
    saveList(FAVORITE_KEY, favorites);
    const isFav = favorites.includes(w);
    favBtn.classList.toggle("active", isFav);
    favBtn.querySelector(".fav-star").textContent = isFav ? "★" : "☆";
    renderSideLists();
}

function removeFavorite(word) {
    favorites = favorites.filter(f => f !== word);
    saveList(FAVORITE_KEY, favorites);
    if (currentWord.toLowerCase() === word) {
        favBtn.classList.remove("active");
        favBtn.querySelector(".fav-star").textContent = "☆";
    }
    renderSideLists();
}

// ---------- 渲染侧边栏 ----------
function renderSideLists() {
    renderList(historyList, history, "还没有查询记录", removeHistory);
    renderList(favoriteList, favorites, "生词本还是空的", removeFavorite);
}

function renderList(container, list, emptyText, delFn) {
    container.innerHTML = "";
    if (!list.length) {
        const empty = document.createElement("div");
        empty.className = "side-empty";
        empty.textContent = emptyText;
        container.appendChild(empty);
        return;
    }
    list.forEach(word => {
        const item = document.createElement("div");
        item.className = "side-item";
        item.innerHTML =
            '<span class="item-word">' + word + '</span>' +
            '<span class="item-del">✕</span>';
        item.querySelector(".item-word").addEventListener("click", () => {
            lookup(word);
            if (window.innerWidth <= 820) sidebar.classList.remove("open");
        });
        item.querySelector(".item-del").addEventListener("click", e => {
            e.stopPropagation();
            delFn(word);
        });
        container.appendChild(item);
    });
}

// ---------- 事件绑定 ----------
searchForm.addEventListener("submit", e => {
    e.preventDefault();
    lookup(searchInput.value);
});

clearInputBtn.addEventListener("click", () => {
    searchInput.value = "";
    clearInputBtn.classList.remove("show");
    searchInput.focus();
});

searchInput.addEventListener("input", () => {
    clearInputBtn.classList.toggle("show", searchInput.value.length > 0);
});

favBtn.addEventListener("click", () => {
    if (currentWord) toggleFavorite(currentWord);
});

// 侧边栏 tab
document.querySelectorAll(".side-tab").forEach(tab => {
    tab.addEventListener("click", () => {
        document.querySelectorAll(".side-tab").forEach(t => t.classList.remove("active"));
        document.querySelectorAll(".side-panel").forEach(p => p.classList.remove("active"));
        tab.classList.add("active");
        document.getElementById("panel" +
            tab.dataset.tab.charAt(0).toUpperCase() + tab.dataset.tab.slice(1)
        ).classList.add("active");
    });
});

// 清空历史
document.getElementById("clearHistory").addEventListener("click", () => {
    if (!history.length) return;
    history = [];
    saveList(HISTORY_KEY, history);
    renderSideLists();
});

// 移动端菜单
mobileMenuBtn.addEventListener("click", () => {
    sidebar.classList.toggle("open");
});

// 热门词
document.querySelectorAll(".hot-word").forEach(btn => {
    btn.addEventListener("click", () => lookup(btn.dataset.word));
});

// 初始化
renderSideLists();
searchInput.focus();

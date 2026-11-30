/* ============================================================
   云词 · 前端逻辑
   基础查词（本地 ECDICT）立即渲染，智谱 GLM 拓展异步加载、失败降级
   ============================================================ */

// ---------- 本地存储 ----------
const HISTORY_KEY = "yunci_history_v1";
const FAVORITE_KEY = "yunci_favorite_v1";
const MODE_KEY = "yunci_mode_v1";
const MAX_HISTORY = 20;
const HOT_WORDS = ["affect", "effect", "adapt", "look forward to"];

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
let aiMode = localStorage.getItem(MODE_KEY) === "ai";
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
const cardInput = document.getElementById("cardInput");
const bigWord = document.getElementById("bigWord");
const tabBar = document.getElementById("tabBar");
const toastEl = document.getElementById("toast");

// ---------- 视图切换 ----------
function show(view) {
    homeView.hidden = view !== "home";
    loadingView.hidden = view !== "loading";
    resultView.hidden = view !== "result";
    errorView.hidden = view !== "error";
    tabBar.hidden = view !== "home";
    window.scrollTo({ top: 0 });
}

// ---------- Toast ----------
let toastTimer = null;
function showToast(msg) {
    toastEl.textContent = msg;
    toastEl.hidden = false;
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { toastEl.hidden = true; }, 2400);
}

// ---------- 输入同步与联想 ----------
function suggestionPool() {
    return [...new Set([...historyWords, ...favoriteWords, ...HOT_WORDS])];
}

function updateBigWord(value) {
    const q = value.trim().toLowerCase();
    if (!q) {
        bigWord.hidden = true;
        return;
    }
    const match = suggestionPool().find(w => w.startsWith(q) && w !== q);
    bigWord.textContent = match || q;
    bigWord.hidden = false;
}

function onType(value) {
    if (document.activeElement === cardInput) {
        searchInput.value = value;
    } else {
        cardInput.value = value;
    }
    clearInput.classList.toggle("show", !!value);
    updateBigWord(value);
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
        showToast("请输入要查询的单词");
        searchInput.focus();
        return;
    }

    currentWord = word;
    searchInput.value = word;
    cardInput.value = word;
    clearInput.classList.add("show");
    show("loading");

    // 1. 基础查词（本地 ECDICT，主流程）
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

    // 3. 智能补充按模式分流：
    //    经典模式只用本地词典，不调用智谱（隐藏整个智能补充区）；
    //    AI 模式才异步加载 GLM 拓展，失败不影响基础结果。
    const extraWrap = document.getElementById("extraWrap");
    if (aiMode) {
        extraWrap.hidden = false;
        loadExtra(base.word);
    } else {
        extraWrap.hidden = true;
    }
}

function showError(msg) {
    errorText.textContent = msg;
    show("error");
}

// ============================================================
// 基础内容渲染（本地 ECDICT）
// ============================================================
function renderBase(d) {
    document.getElementById("wordName").textContent = d.word;

    const favBtn = document.getElementById("favBtn");
    favBtn.classList.toggle("active", favoriteWords.includes(d.word.toLowerCase()));

    document.getElementById("phoneticText").textContent = d.phonetic
        ? "/" + d.phonetic.replace(/^\/|\/$/g, "") + "/"
        : "";

    const speakBtn = document.getElementById("speakBtn");
    speakBtn.onclick = () => speak(d.word, speakBtn);

    const examTags = document.getElementById("examTags");
    examTags.innerHTML = "";
    (d.tags || []).forEach(name => {
        const tag = document.createElement("span");
        tag.className = "exam-tag";
        tag.textContent = name;
        examTags.appendChild(tag);
    });

    const marks = document.getElementById("authorityMarks");
    marks.innerHTML = "";
    if (d.collins) {
        const pill = document.createElement("span");
        pill.className = "authority-pill";
        pill.textContent = "柯林斯 " + "★".repeat(d.collins);
        marks.appendChild(pill);
    }
    if (d.oxford) {
        const pill = document.createElement("span");
        pill.className = "authority-pill";
        pill.textContent = "牛津3000";
        marks.appendChild(pill);
    }

    fillEntries("translationList", d.translation);

    const definitionCard = document.getElementById("definitionCard");
    if (d.definition && d.definition.length) {
        definitionCard.hidden = false;
        fillEntries("definitionList", d.definition);
    } else {
        definitionCard.hidden = true;
    }

    const exchangeCard = document.getElementById("exchangeCard");
    const grid = document.getElementById("exchangeGrid");
    grid.innerHTML = "";
    if (d.exchange && d.exchange.length) {
        exchangeCard.hidden = false;
        d.exchange.forEach(item => {
            const cell = document.createElement("div");
            cell.className = "form-item";
            cell.innerHTML =
                '<div class="form-label">' + item.label + "</div>" +
                '<div class="form-value">' + item.value + "</div>";
            grid.appendChild(cell);
        });
    } else {
        exchangeCard.hidden = true;
    }
}

function fillEntries(containerId, entries) {
    const container = document.getElementById(containerId);
    container.innerHTML = "";
    entries.forEach(entry => {
        const item = document.createElement("div");
        item.className = "meaning-entry";
        item.innerHTML =
            (entry.pos ? '<span class="entry-pos">' + entry.pos + "</span>" : "") +
            '<span class="entry-text">' + entry.text + "</span>";
        container.appendChild(item);
    });
}

// ============================================================
// GLM 拓展异步加载
// ============================================================
async function loadExtra(word) {
    const skeleton = document.getElementById("extraSkeleton");
    const content = document.getElementById("extraContent");
    const unavailable = document.getElementById("extraUnavailable");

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

    if (!json.ok || !json.available) {
        showUnavailable();
        return;
    }

    renderExtra(json.data);
    skeleton.hidden = true;
    content.hidden = false;

    // AI 模式：自动展开第一张可用卡片
    if (aiMode) {
        const first = content.querySelector(".extra-card:not([hidden])");
        if (first) first.classList.add("open");
    }
}

function showUnavailable() {
    document.getElementById("extraSkeleton").hidden = true;
    document.getElementById("extraUnavailable").hidden = false;
}

// ---------- 拓展内容渲染 ----------
function renderExtra(d) {
    const notes = [...(d.rare_chinese_notes || []), ...(d.memory_tips || [])];
    toggleExtraCard("extraNotes", notes.length);
    if (notes.length) {
        document.getElementById("notesBody").innerHTML =
            '<div class="collapse-inner">' +
            notes.map(n => '<div class="note-line">' + n + "</div>").join("") +
            "</div>";
    }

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

function toggleExtraCard(cardId, hasContent) {
    document.getElementById(cardId).hidden = !hasContent;
    document.getElementById(cardId).classList.remove("open");
}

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
        chip.type = "button";
        chip.className = "chip";
        chip.textContent = w;
        chip.addEventListener("click", () => lookup(w));
        container.appendChild(chip);
    });
}

// ============================================================
// 语音输入（Web Speech API，带降级）
// ============================================================
const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
let recognition = null;

function toggleVoice() {
    const micBtn = document.getElementById("micBtn");
    if (!SpeechRecognition) {
        showToast("当前浏览器不支持语音输入");
        return;
    }
    if (recognition && recognition._running) {
        recognition.stop();
        return;
    }
    recognition = new SpeechRecognition();
    recognition.lang = "en-US";
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    recognition._running = true;
    micBtn.classList.add("listening");

    recognition.onresult = e => {
        const text = e.results[0][0].transcript.trim();
        cardInput.value = text;
        onType(text);
    };
    recognition.onerror = () => showToast("没有听清，请再试一次");
    recognition.onend = () => {
        recognition._running = false;
        micBtn.classList.remove("listening");
    };
    recognition.start();
}

// ============================================================
// 事件绑定
// ============================================================
searchForm.addEventListener("submit", e => {
    e.preventDefault();
    lookup(searchInput.value);
});

searchInput.addEventListener("input", () => onType(searchInput.value));
cardInput.addEventListener("input", () => onType(cardInput.value));
cardInput.addEventListener("keydown", e => {
    if (e.key === "Enter") {
        e.preventDefault();
        lookup(cardInput.value);
    }
});

clearInput.addEventListener("click", () => {
    searchInput.value = "";
    cardInput.value = "";
    clearInput.classList.remove("show");
    bigWord.hidden = true;
    searchInput.focus();
});

// 大卡片按钮
document.getElementById("aiBtn").addEventListener("click", () => lookup(searchInput.value));
document.getElementById("micBtn").addEventListener("click", toggleVoice);
document.getElementById("cameraBtn").addEventListener("click", openPhotoPicker);
document.getElementById("langPick").addEventListener("click", () => showToast("当前仅支持 英 → 中 查词"));

// 大号联想词点击
bigWord.addEventListener("click", () => lookup(bigWord.textContent));

// 经典 / AI 分段
document.getElementById("modeSegment").addEventListener("click", e => {
    const item = e.target.closest(".seg-item");
    if (!item) return;
    document.querySelectorAll(".seg-item").forEach(s => s.classList.remove("active"));
    item.classList.add("active");
    aiMode = item.dataset.mode === "ai";
    localStorage.setItem(MODE_KEY, aiMode ? "ai" : "classic");
});

// 功能图标网格
document.getElementById("featureGrid").addEventListener("click", e => {
    const item = e.target.closest(".feature-item");
    if (!item) return;
    const name = item.dataset.feature;
    if (name === "拍照翻译") {
        openPhotoPicker();
    } else if (name === "单词本") {
        if (favoriteWords.length) {
            lookup(favoriteWords[0]);
        } else {
            showToast("还没有收藏单词");
        }
    } else if (name === "背单词") {
        const pick = HOT_WORDS[Math.floor(Math.random() * HOT_WORDS.length)];
        lookup(pick);
    } else {
        showToast(name + "功能即将上线");
    }
});

// 底部 Tab
tabBar.addEventListener("click", e => {
    const item = e.target.closest(".tab-item");
    if (!item) return;
    const name = item.dataset.tab;
    if (name === "首页") {
        show("home");
    } else if (name === "翻译") {
        searchInput.focus();
    } else {
        showToast(name + "功能即将上线");
    }
});

document.getElementById("favBtn").addEventListener("click", () => {
    if (currentWord) toggleFavorite(currentWord);
});

document.getElementById("backBtn").addEventListener("click", () => show("home"));
document.getElementById("retryBtn").addEventListener("click", () => lookup(currentWord));

document.getElementById("clearHistory").addEventListener("click", () => {
    if (!historyWords.length) return;
    historyWords = [];
    saveList(HISTORY_KEY, historyWords);
    renderHomeChips();
});

// 初始化：分段控件还原为当前模式
document.querySelectorAll(".seg-item").forEach(s => {
    s.classList.toggle("active", (s.dataset.mode === "ai") === aiMode);
});
renderHomeChips();

// ============================================================
// 搜索自动补全（输入时实时从本地词库取相关单词，带词性与释义）
// ============================================================
const suggestBox = document.getElementById("suggestBox");
let suggestTimer = null;
let suggestSeq = 0;

async function fetchSuggest(q) {
    const seq = ++suggestSeq;
    try {
        const resp = await fetch("/api/suggest?q=" + encodeURIComponent(q));
        const json = await resp.json();
        // 序号校验：快速输入时丢弃过期响应，避免旧结果覆盖新结果
        if (seq !== suggestSeq) return;
        renderSuggest(json.ok ? json.data : []);
    } catch (e) {
        if (seq === suggestSeq) hideSuggest();
    }
}

function renderSuggest(items) {
    if (!items.length) {
        hideSuggest();
        return;
    }
    suggestBox.innerHTML = items.map(it =>
        '<button type="button" class="suggest-item" data-word="' + it.word + '">' +
        '<span class="sug-word">' + it.word + '</span>' +
        (it.pos ? '<span class="sug-pos">' + it.pos + '</span>' : '') +
        '<span class="sug-brief">' + it.brief + '</span>' +
        '</button>'
    ).join("");
    suggestBox.hidden = false;
}

function hideSuggest() {
    suggestBox.hidden = true;
    suggestBox.innerHTML = "";
}

// 输入防抖：停顿 200ms 再请求，减少打字过程中的请求次数
searchInput.addEventListener("input", () => {
    clearTimeout(suggestTimer);
    const q = searchInput.value.trim();
    if (!q) { hideSuggest(); return; }
    suggestTimer = setTimeout(() => fetchSuggest(q), 200);
});

// 点击候选词直接查询
suggestBox.addEventListener("click", e => {
    const item = e.target.closest(".suggest-item");
    if (!item) return;
    const word = item.dataset.word;
    hideSuggest();
    lookup(word);
});

// 失焦延迟隐藏（留出点击候选项的时间）；聚焦且有输入时重新拉取
searchInput.addEventListener("blur", () => setTimeout(hideSuggest, 160));
searchInput.addEventListener("focus", () => {
    const q = searchInput.value.trim();
    if (q) fetchSuggest(q);
});

// ============================================================
// 拍照翻译（相机/相册选图 → 智谱视觉模型识别并翻译）
// ============================================================
const photoInput = document.getElementById("photoInput");
const photoModal = document.getElementById("photoModal");
const photoPreview = document.getElementById("photoPreview");
const photoLoading = document.getElementById("photoLoading");
const photoResult = document.getElementById("photoResult");
const photoError = document.getElementById("photoError");
const photoSource = document.getElementById("photoSource");
const photoTarget = document.getElementById("photoTarget");
const photoLookup = document.getElementById("photoLookup");
const photoErrorText = document.getElementById("photoErrorText");
let lastPhotoWord = "";

function openPhotoPicker() {
    photoInput.value = "";
    photoInput.click();
}

photoInput.addEventListener("change", () => {
    const file = photoInput.files && photoInput.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => submitPhoto(reader.result);
    reader.readAsDataURL(file);
});

function resetPhotoViews() {
    photoLoading.hidden = true;
    photoResult.hidden = true;
    photoError.hidden = true;
}

function submitPhoto(dataUri) {
    photoPreview.src = dataUri;
    resetPhotoViews();
    photoLoading.hidden = false;
    photoModal.hidden = false;

    fetch("/api/photo-translate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ image: dataUri }),
    })
        .then(resp => resp.json().then(json => ({ ok: resp.ok, json })))
        .then(({ ok, json }) => {
            if (!ok || !json.ok) {
                showPhotoError(json.error || "识别失败，请重试");
                return;
            }
            renderPhoto(json.data);
        })
        .catch(() => showPhotoError("网络出了点问题，请重试"));
}

function renderPhoto(d) {
    resetPhotoViews();
    if (!d.source_text) {
        showPhotoError("没有在图片里识别到文字");
        return;
    }
    photoSource.textContent = d.source_text;
    photoTarget.textContent = d.target_text || "（暂无翻译）";
    lastPhotoWord = d.is_word ? d.source_text.trim() : "";
    // 识别出英文单词/短语时，提供跳转到本地完整词典的入口
    photoLookup.hidden = !(lastPhotoWord && d.language === "en");
    photoResult.hidden = false;
}

function showPhotoError(msg) {
    resetPhotoViews();
    photoErrorText.textContent = msg;
    photoError.hidden = false;
}

document.getElementById("photoClose").addEventListener("click", () => {
    photoModal.hidden = true;
});
document.getElementById("photoRetry").addEventListener("click", () => {
    if (photoPreview.src) submitPhoto(photoPreview.src);
});
photoLookup.addEventListener("click", () => {
    if (!lastPhotoWord) return;
    photoModal.hidden = true;
    lookup(lastPhotoWord);
});
// 点击遮罩空白处关闭，点击弹层内部不关闭
photoModal.addEventListener("click", e => {
    if (e.target === photoModal) photoModal.hidden = true;
});

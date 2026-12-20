// =========================================================================
// EchoMind AI — Workspace Controller, Auth Session Guard & Real AI Client
// =========================================================================

const STORAGE_SETTINGS_KEY = "echomind_chat_settings";
const THREADS_KEY_PREFIX = "echomind_chat_threads_";
const ACTIVE_CONV_KEY_PREFIX = "echomind_active_conv_";

document.addEventListener("DOMContentLoaded", () => {
    initArrivalParticleReveal();
    initEchoMindChat();
});

// -------------------------------------------------------------------------
// 1. Particle Burst Arrival Reveal (when arriving from login transition)
// -------------------------------------------------------------------------
function initArrivalParticleReveal() {
    const veil = document.getElementById("arrivalVeil");
    const canvas = document.getElementById("arrivalParticles");
    let fromBurst = false;

    try {
        const raw = sessionStorage.getItem("echomind_bf_transition");
        if (raw) {
            const state = JSON.parse(raw);
            if (state && state.phase === "to-chat" && Date.now() - state.ts < 15000) {
                fromBurst = true;
            }
            if (state && state.phase === "to-chat") {
                sessionStorage.removeItem("echomind_bf_transition");
            }
        }
    } catch (e) {}

    if (veil && veil.classList.contains("active")) {
        requestAnimationFrame(() => {
            requestAnimationFrame(() => veil.classList.remove("active"));
        });
    }

    if (!fromBurst || !canvas || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
        if (canvas) canvas.remove();
        return;
    }

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const dpr = Math.min(window.devicePixelRatio || 1, 1.8);
    canvas.width = Math.floor(vw * dpr);
    canvas.height = Math.floor(vh * dpr);

    const count = vw < 768 ? 50 : 100;
    const particles = [];
    for (let i = 0; i < count; i++) {
        const ang = (i / count) * Math.PI * 2 + Math.random() * 0.25;
        const speed = 180 + Math.random() * 480;
        particles.push({
            ang,
            speed,
            size: 1.6 + Math.random() * 2.5,
            isCyan: Math.random() > 0.42
        });
    }

    const start = performance.now();
    const duration = 850;
    const draw = (now) => {
        const p = Math.min(1, (now - start) / duration);
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.clearRect(0, 0, vw, vh);

        const cx = vw * 0.5;
        const cy = vh * 0.48;
        const fade = Math.max(0, 1 - Math.pow(p, 1.35));

        for (const pt of particles) {
            const dist = p * pt.speed;
            ctx.fillStyle = pt.isCyan
                ? `rgba(34, 211, 238, ${fade * 0.85})`
                : `rgba(192, 132, 252, ${fade * 0.85})`;
            ctx.beginPath();
            ctx.arc(cx + Math.cos(pt.ang) * dist, cy + Math.sin(pt.ang) * dist, pt.size, 0, Math.PI * 2);
            ctx.fill();
        }

        if (p < 1) {
            requestAnimationFrame(draw);
        } else {
            canvas.remove();
            document.body.classList.remove("from-butterfly-burst");
        }
    };
    requestAnimationFrame(draw);
}

// -------------------------------------------------------------------------
// 2. Chat Workspace Controller
// -------------------------------------------------------------------------
function initEchoMindChat() {
    const sidebar = document.getElementById("sidebar");
    const backdrop = document.getElementById("sidebarBackdrop");
    const openSidebarBtn = document.getElementById("openSidebarBtn");
    const closeSidebarBtn = document.getElementById("closeSidebarBtn");
    const newChatBtn = document.getElementById("newChatBtn");
    const topbarNewChatBtn = document.getElementById("topbarNewChatBtn");
    const searchToggleBtn = document.getElementById("searchToggleBtn");
    const searchInput = document.getElementById("chatSearchInput");
    const searchClearBtn = document.getElementById("sidebarSearchClearBtn");
    const convList = document.getElementById("conversationList");

    const userAvatar = document.getElementById("userAvatar");
    const userName = document.getElementById("userName");
    const userStatus = document.getElementById("userStatus");
    const logoutBtn = document.getElementById("logoutBtn");
    const clearAllChatsBtn = document.getElementById("clearAllChatsBtn");
    const topbarLogoutBtn = document.getElementById("topbarLogoutBtn");

    const modelBadge = document.getElementById("modelBadge");
    const topbarModelSelect = document.getElementById("topbarModelSelect");
    const networkStatusPill = document.getElementById("networkStatusPill");
    const networkDot = document.getElementById("networkDot");
    const networkLabel = document.getElementById("networkLabel");
    const connectionPill = document.getElementById("connectionPill");
    const connectionDot = document.getElementById("connectionDot");
    const connectionLabel = document.getElementById("connectionLabel");
    const backendBanner = document.getElementById("backendBanner");
    const backendBannerText = document.getElementById("backendBannerText");
    const bannerLoginLink = document.getElementById("bannerLoginLink");
    const bannerSettingsBtn = document.getElementById("bannerSettingsBtn");
    const bannerCloseBtn = document.getElementById("bannerCloseBtn");
    const composerDock = document.getElementById("composerDock");
    const documentTray = document.getElementById("documentTray");
    const docCardsList = document.getElementById("docCardsList");
    const docQuickPrompts = document.getElementById("docQuickPrompts");

    const welcomeHeading = document.getElementById("welcomeHeading");
    const welcomeSubtitle = document.getElementById("welcomeSubtitle");
    const messagesContainer = document.getElementById("messagesContainer");
    const chatScroll = document.getElementById("chatScroll");
    const scrollBottomBtn = document.getElementById("scrollBottomBtn");
    const chatForm = document.getElementById("chatForm");
    const chatInput = document.getElementById("chatInput");
    const sendBtn = document.getElementById("sendBtn");
    const voiceBtn = document.getElementById("voiceBtn");
    const attachBtn = document.getElementById("attachBtn");
    const fileAttachInput = document.getElementById("fileAttachInput");
    const attachmentPreview = document.getElementById("attachmentPreview");
    const attachmentName = document.getElementById("attachmentName");
    const attachmentRemoveBtn = document.getElementById("attachmentRemoveBtn");

    const settingsBtn = document.getElementById("settingsBtn");
    const topbarSettingsBtn = document.getElementById("topbarSettingsBtn");
    const chatLangSelect = document.getElementById("chatLangSelect");
    const settingsModal = document.getElementById("settingsModal");
    const closeSettingsBtn = document.getElementById("closeSettingsBtn");
    const settingsForm = document.getElementById("settingsForm");
    const engineModeInput = document.getElementById("engineMode");
    const apiBaseInput = document.getElementById("apiBaseInput");
    const modelNameInput = document.getElementById("modelNameInput");
    const installedModelsHint = document.getElementById("installedModelsHint");
    const preferredLangSelect = document.getElementById("preferredLangSelect");
    const languageSupportNote = document.getElementById("languageSupportNote");
    const systemPromptInput = document.getElementById("systemPromptInput");
    const testConnectionBtn = document.getElementById("testConnectionBtn");
    const settingsFeedback = document.getElementById("settingsFeedback");

    const helpBtn = document.getElementById("helpBtn");
    const helpModal = document.getElementById("helpModal");
    const closeHelpBtn = document.getElementById("closeHelpBtn");
    const openSettingsFromHelpBtn = document.getElementById("openSettingsFromHelpBtn");

    const systemStatusBtn = document.getElementById("systemStatusBtn");
    const systemStatusModal = document.getElementById("systemStatusModal");
    const closeSystemStatusBtn = document.getElementById("closeSystemStatusBtn");
    const refreshSystemStatusBtn = document.getElementById("refreshSystemStatusBtn");
    const openSosFromStatusBtn = document.getElementById("openSosFromStatusBtn");
    const systemStatusUpdatedAt = document.getElementById("systemStatusUpdatedAt");
    const sysStatLocalAi = document.getElementById("sysStatLocalAi");
    const sysStatLocalAiSub = document.getElementById("sysStatLocalAiSub");
    const sysStatOllama = document.getElementById("sysStatOllama");
    const sysStatOllamaSub = document.getElementById("sysStatOllamaSub");
    const sysStatModel = document.getElementById("sysStatModel");
    const sysStatModelSub = document.getElementById("sysStatModelSub");
    const sysStatBackend = document.getElementById("sysStatBackend");
    const sysStatBackendSub = document.getElementById("sysStatBackendSub");
    const sysStatFrontend = document.getElementById("sysStatFrontend");
    const sysStatFrontendSub = document.getElementById("sysStatFrontendSub");
    const sysStatInternet = document.getElementById("sysStatInternet");
    const sysStatInternetSub = document.getElementById("sysStatInternetSub");
    const sysStatSos = document.getElementById("sysStatSos");
    const sysStatSosSub = document.getElementById("sysStatSosSub");
    const sysStatContacts = document.getElementById("sysStatContacts");
    const sysStatContactsSub = document.getElementById("sysStatContactsSub");
    const sysStatLocation = document.getElementById("sysStatLocation");
    const sysStatLocationSub = document.getElementById("sysStatLocationSub");
    const sysStatComms = document.getElementById("sysStatComms");
    const sysStatCommsSub = document.getElementById("sysStatCommsSub");
    const sysStatSmsDevice = document.getElementById("sysStatSmsDevice");
    const sysStatSmsDeviceSub = document.getElementById("sysStatSmsDeviceSub");
    const sysStatLastSmsAttempt = document.getElementById("sysStatLastSmsAttempt");
    const sysStatLastSmsAttemptSub = document.getElementById("sysStatLastSmsAttemptSub");
    const sysStatLastSmsResult = document.getElementById("sysStatLastSmsResult");
    const sysStatLastSmsResultSub = document.getElementById("sysStatLastSmsResultSub");
    const sysStatLocDelivery = document.getElementById("sysStatLocDelivery");
    const sysStatLocDeliverySub = document.getElementById("sysStatLocDeliverySub");
    const sysStatDb = document.getElementById("sysStatDb");
    const sysStatDbSub = document.getElementById("sysStatDbSub");

    const confirmModal = document.getElementById("confirmModal");
    const confirmTitle = document.getElementById("confirmTitle");
    const closeConfirmBtn = document.getElementById("closeConfirmBtn");
    const cancelDeleteBtn = document.getElementById("cancelDeleteBtn");
    const confirmDeleteBtn = document.getElementById("confirmDeleteBtn");
    const confirmText = document.getElementById("confirmText");

    const engineTabBtn = document.getElementById("engineTabBtn");
    const memoryTabBtn = document.getElementById("memoryTabBtn");
    const engineSettingsPanel = document.getElementById("engineSettingsPanel");
    const memorySettingsPanel = document.getElementById("memorySettingsPanel");
    const offlineModeToggle = document.getElementById("offlineModeToggle");
    const hardwareSpecCard = document.getElementById("hardwareSpecCard");
    const hardwareSpecsSummary = document.getElementById("hardwareSpecsSummary");
    const hardwareRecommendText = document.getElementById("hardwareRecommendText");
    const runningModelsStatus = document.getElementById("runningModelsStatus");
    const unloadModelsBtn = document.getElementById("unloadModelsBtn");
    const chatModeStrip = document.getElementById("chatModeStrip");
    const setupGuideBox = document.getElementById("setupGuideBox");
    const installedModelSelect = document.getElementById("installedModelSelect");
    const memoryEnabledToggle = document.getElementById("memoryEnabledToggle");
    const addMemoryForm = document.getElementById("addMemoryForm");
    const addMemoryCategory = document.getElementById("addMemoryCategory");
    const addMemoryInput = document.getElementById("addMemoryInput");
    const addMemoryBtn = document.getElementById("addMemoryBtn");
    const memorySearchInput = document.getElementById("memorySearchInput");
    const clearMemorySearchBtn = document.getElementById("clearMemorySearchBtn");
    const memoryFilterRow = document.getElementById("memoryFilterRow");
    const memoriesCountText = document.getElementById("memoriesCountText");
    const clearAllMemoriesBtn = document.getElementById("clearAllMemoriesBtn");
    const memoriesList = document.getElementById("memoriesList");
    const memoryFeedback = document.getElementById("memoryFeedback");

    const convActionMenu = document.getElementById("convActionMenu");
    const convSummaryAction = document.getElementById("convSummaryAction");
    const convRenameAction = document.getElementById("convRenameAction");
    const convDeleteAction = document.getElementById("convDeleteAction");

    let voiceController = null;
    let studyController = null;
    let knowledgeController = null;
    let labController = null;
    let workspaceController = null;
    let sosController = null;

    const state = {
        settings: loadSettings(),
        userScopeKey: null, // strictly null until authenticated session verifies user
        authenticated: false,
        reportedModel: "",
        threads: [],
        threadsLoading: false,
        threadsError: "",
        activeThreadId: null,
        pendingNewThreadId: null,
        searchResultIds: null,
        menuThreadId: null,
        pendingDeleteId: null,
        pendingConfirmAction: null,
        memories: [],
        memoryEnabled: true,
        memorySearchQuery: "",
        memoryFilterCategory: "all",
        offlineMode: false,
        hardware: null,
        modelDetails: [],
        aiConnected: false,
        searchQuery: "",
        documents: [],
        selectedDocIds: new Set(),
        uploadTasks: [],
        attachedFile: null,
        isGenerating: false,
        abortController: null,
        installedModels: [],
        supportedLanguages: [
            { code: "auto", label: "Auto Detect", supported: true },
            { code: "en", label: "English", supported: true }
        ]
    };

    function getApiBase() {
        const raw = String(state.settings.apiBase || window.ECHOMIND_API_BASE || "").trim().replace(/\/$/, "");
        if (!raw) return "";
        try {
            const parsed = new URL(raw, window.location.origin);
            if (parsed.port === "11434" && window.location.protocol !== "file:") {
                return "";
            }
        } catch (e) {}
        return raw;
    }

    function getDirectOllamaBase() {
        const raw = String(state.settings.apiBase || "").trim().replace(/\/$/, "");
        if (!raw) return "http://127.0.0.1:11434";
        try {
            const parsed = new URL(raw, window.location.origin);
            if (parsed.origin === window.location.origin && parsed.port !== "11434") {
                return "http://127.0.0.1:11434";
            }
        } catch (e) {}
        return raw;
    }

    function loadSettings() {
        const defaults = {
            mode: "backend",
            chatMode: "smart_chat",
            apiBase: window.ECHOMIND_API_BASE || "",
            model: "", // stays empty unless explicitly configured by user or reported by backend
            preferredLang: "auto",
            offlineMode: false,
            systemPrompt: ""
        };
        try {
            const saved = JSON.parse(localStorage.getItem(STORAGE_SETTINGS_KEY) || "null");
            return saved ? { ...defaults, ...saved } : defaults;
        } catch (e) {
            return defaults;
        }
    }

    function saveSettings() {
        try {
            localStorage.setItem(STORAGE_SETTINGS_KEY, JSON.stringify(state.settings));
        } catch (e) {}
    }

    // Per-user isolated conversation storage (never exposes one user's history to another)
    function computeUserScopeKey(userData) {
        const raw = (userData && (userData.id || userData.userId || userData.email || userData.username)) || "";
        return raw ? encodeURIComponent(String(raw).trim().toLowerCase()) : null;
    }

    function loadUserThreads(scopeKey) {
        if (!scopeKey) return [];
        try {
            const saved = JSON.parse(localStorage.getItem(`${THREADS_KEY_PREFIX}${scopeKey}`) || "[]");
            return Array.isArray(saved) ? saved : [];
        } catch (e) {
            return [];
        }
    }

    function saveUserThreads() {
        if (!state.userScopeKey) return;
        try {
            localStorage.setItem(`${THREADS_KEY_PREFIX}${state.userScopeKey}`, JSON.stringify(state.threads));
        } catch (e) {}
    }

    function saveActiveThreadId(threadId) {
        if (!state.userScopeKey) return;
        try {
            if (threadId) {
                sessionStorage.setItem(`${ACTIVE_CONV_KEY_PREFIX}${state.userScopeKey}`, threadId);
            } else {
                sessionStorage.removeItem(`${ACTIVE_CONV_KEY_PREFIX}${state.userScopeKey}`);
            }
        } catch (e) {}
    }

    function restoreActiveThreadId() {
        if (!state.userScopeKey) return;
        try {
            const savedId = sessionStorage.getItem(`${ACTIVE_CONV_KEY_PREFIX}${state.userScopeKey}`);
            if (savedId && state.threads.some((t) => t.id === savedId)) {
                state.activeThreadId = savedId;
            }
        } catch (e) {}
    }

    function sortThreadsNewestFirst() {
        state.threads.sort((a, b) => (b.updatedAt || 0) - (a.updatedAt || 0));
    }

    function getActiveThread() {
        return state.threads.find((th) => th.id === state.activeThreadId) || null;
    }

    function syncTopbarModelSelect() {
        const activeModel = (state.settings.model || state.reportedModel || "").trim();
        const models = Array.isArray(state.installedModels) ? state.installedModels : [];
        if (!topbarModelSelect) return;
        if (!models.length) {
            topbarModelSelect.hidden = true;
            if (modelBadge) modelBadge.hidden = !activeModel;
            return;
        }
        topbarModelSelect.innerHTML = "";
        for (const mName of models) {
            const opt = document.createElement("option");
            opt.value = mName;
            opt.textContent = mName;
            topbarModelSelect.appendChild(opt);
        }
        const selected = models.includes(activeModel) ? activeModel : models[0];
        topbarModelSelect.value = selected;
        topbarModelSelect.hidden = false;
        if (modelBadge) modelBadge.hidden = true;
    }

    function updateModelBadge() {
        const activeModel = (state.settings.model || state.reportedModel || "").trim();
        if (activeModel) {
            modelBadge.textContent = activeModel;
            modelBadge.hidden = false;
        } else {
            modelBadge.textContent = "";
            modelBadge.hidden = true;
        }
        syncTopbarModelSelect();
    }

    function applySupportedLanguages(langList, activeModelName, installedModels) {
        if (Array.isArray(installedModels)) {
            state.installedModels = installedModels;
            if (installedModelsHint) {
                installedModelsHint.textContent = installedModels.length
                    ? `Installed local models: ${installedModels.join(", ")}`
                    : "Top bar displays the model name only when configured or reported by your backend.";
            }
        }

        const list = Array.isArray(langList) && langList.length
            ? langList
            : [
                { code: "auto", label: "Auto Detect", supported: true },
                { code: "en", label: "English", supported: true }
            ];
        state.supportedLanguages = list;

        // Only expose languages the configured model can reasonably support
        const usable = list.filter((item) => item.supported);
        const usableCodes = new Set(usable.map((item) => item.code));
        if (!usableCodes.has(state.settings.preferredLang)) {
            state.settings.preferredLang = "auto";
            saveSettings();
        }

        [chatLangSelect, preferredLangSelect].forEach((sel) => {
            if (!sel) return;
            sel.innerHTML = "";
            for (const item of usable) {
                const opt = document.createElement("option");
                opt.value = item.code;
                opt.textContent = item.label;
                sel.appendChild(opt);
            }
            sel.value = usableCodes.has(state.settings.preferredLang) ? state.settings.preferredLang : "auto";
        });

        const translateTargetSel = document.getElementById("translateTargetLang");
        if (translateTargetSel) {
            const prevT = translateTargetSel.value;
            translateTargetSel.innerHTML = "";
            for (const item of usable.filter((u) => u.code !== "auto")) {
                const opt = document.createElement("option");
                opt.value = item.code;
                opt.textContent = item.label;
                translateTargetSel.appendChild(opt);
            }
            translateTargetSel.value = usableCodes.has(prevT) && prevT !== "auto" ? prevT : "en";
        }

        if (languageSupportNote) {
            const unsupported = list.filter((item) => !item.supported);
            if (!unsupported.length) {
                languageSupportNote.textContent = `Active model (${activeModelName || "local"}) enables all listed languages.`;
            } else {
                const hiddenLabels = unsupported.map((u) => u.label).join(", ");
                const firstReason = unsupported.find((u) => u.reason)?.reason || "";
                languageSupportNote.textContent = `Hidden for '${activeModelName || "current model"}': ${hiddenLabels}. ${firstReason}`.trim();
            }
        }
        syncTopbarModelSelect();
    }

    function inferClientOllamaLanguages(modelName) {
        const low = String(modelName || "").trim().toLowerCase();
        const isSmallHindi = low.startsWith("gemma3:1b") || low.startsWith("gemma2:2b") || low.includes("qwen2.5:1.5b") || low.includes("qwen2.5:3b") || low.includes("qwen2.5:7b");
        const isIndicCapable = low.includes("qwen3:1.7b") || low.includes("qwen3:4b") || low.includes("qwen3:8b") || low.includes("qwen3:14b") || low.includes("sarvam") || low.includes("aya") || low.includes("gemma3:4b") || low.includes("gemma3:12b") || low.includes("gemma2:9b");
        const noteHindi = `Model '${modelName || "default"}' supports English only reliably.`;
        const noteKn = isSmallHindi
            ? `Model '${modelName || "default"}' supports English and Hindi, but mixes scripts on Kannada.`
            : noteHindi;
        return [
            { code: "auto", label: "Auto Detect", supported: true },
            { code: "en", label: "English", supported: true },
            { code: "kn", label: "ಕನ್ನಡ (Kannada)", supported: isIndicCapable, reason: isIndicCapable ? null : noteKn },
            { code: "hi", label: "हिन्दी (Hindi)", supported: isIndicCapable || isSmallHindi, reason: (isIndicCapable || isSmallHindi) ? null : noteHindi }
        ];
    }

    async function refreshLanguageCapabilities(modelOverride) {
        const apiBase = getApiBase();
        const candidateModel = (typeof modelOverride === "string" ? modelOverride : state.settings.model || state.reportedModel || "").trim();

        if (window.location.protocol !== "file:" && state.settings.mode !== "ollama" && state.authenticated) {
            try {
                const qs = candidateModel ? `?model=${encodeURIComponent(candidateModel)}` : "";
                const res = await fetch(`${apiBase}/api/languages${qs}`, { credentials: "include" });
                if (res.ok) {
                    const data = await res.json();
                    applySupportedLanguages(data.languages, data.activeModel || candidateModel, data.installedModels);
                    return;
                }
            } catch (err) {}
        }

        applySupportedLanguages(
            inferClientOllamaLanguages(candidateModel),
            candidateModel,
            state.installedModels
        );
    }

    function updateWelcomeCopy() {
        const isFirstSession = state.threads.length === 0;
        if (isFirstSession) {
            welcomeHeading.textContent = "How can I help you today?";
            welcomeSubtitle.textContent = "100% offline local intelligence powered by Ollama.";
        } else {
            welcomeHeading.textContent = "How can I help you today?";
            welcomeSubtitle.textContent = "Ask a question, write code, study notes, or analyze local documents.";
        }
    }

    // Sidebar Toggle Controls (Docked Collapsible on Desktop >960px, Slide-Over Drawer on <=960px)
    const SIDEBAR_COLLAPSE_KEY = "echomind_sidebar_collapsed";
    function isDesktopLayout() {
        return window.innerWidth > 960;
    }

    function setSidebarOpen(open) {
        if (!sidebar || !backdrop) return;
        if (isDesktopLayout()) {
            document.body.classList.toggle("sidebar-collapsed", !open);
            sidebar.classList.remove("open");
            sidebar.setAttribute("aria-hidden", String(!open));
            backdrop.classList.remove("open");
            try {
                localStorage.setItem(SIDEBAR_COLLAPSE_KEY, open ? "0" : "1");
            } catch (e) {}
        } else {
            sidebar.classList.toggle("open", open);
            sidebar.setAttribute("aria-hidden", String(!open));
            backdrop.classList.toggle("open", open);
        }
        if (!open) closeConvMenu();
    }

    function closeMobileSidebarOnly() {
        if (!isDesktopLayout()) {
            setSidebarOpen(false);
        }
    }

    try {
        if (isDesktopLayout() && localStorage.getItem(SIDEBAR_COLLAPSE_KEY) === "1") {
            document.body.classList.add("sidebar-collapsed");
        }
    } catch (e) {}

    if (openSidebarBtn) {
        openSidebarBtn.addEventListener("click", () => {
            if (isDesktopLayout()) {
                setSidebarOpen(document.body.classList.contains("sidebar-collapsed"));
            } else {
                setSidebarOpen(!sidebar.classList.contains("open"));
            }
        });
    }
    if (closeSidebarBtn) {
        closeSidebarBtn.addEventListener("click", () => {
            if (isDesktopLayout()) {
                setSidebarOpen(document.body.classList.contains("sidebar-collapsed"));
            } else {
                setSidebarOpen(false);
            }
        });
    }
    if (backdrop) backdrop.addEventListener("click", () => setSidebarOpen(false));
    window.addEventListener("resize", () => {
        if (isDesktopLayout()) {
            if (backdrop) backdrop.classList.remove("open");
            if (sidebar) sidebar.classList.remove("open");
        }
    });

    if (searchToggleBtn && searchInput) {
        searchToggleBtn.addEventListener("click", () => {
            if (isDesktopLayout() && document.body.classList.contains("sidebar-collapsed")) {
                setSidebarOpen(true);
            }
            searchToggleBtn.classList.add("active");
            searchToggleBtn.setAttribute("aria-expanded", "true");
            setTimeout(() => searchInput.focus(), 60);
        });
        searchInput.addEventListener("blur", () => {
            if (!searchInput.value) {
                searchToggleBtn.classList.remove("active");
                searchToggleBtn.setAttribute("aria-expanded", "false");
            }
        });
    }

    // Auth Session Guard & Backend/Ollama Status Verification
    async function verifySessionAndConnection() {
        updateModelBadge();
        const apiBase = getApiBase();

        if (window.location.protocol === "file:") {
            if (voiceController && typeof voiceController.shutdown === "function") {
            voiceController.shutdown();
        }
        if (studyController && typeof studyController.close === "function") {
            studyController.close();
        }
        if (knowledgeController && typeof knowledgeController.close === "function") {
            knowledgeController.close();
        }
        if (labController && typeof labController.close === "function") {
            labController.close();
        }
        if (workspaceController && typeof workspaceController.close === "function") {
            workspaceController.close();
        }
        if (sosController && typeof sosController.shutdown === "function") {
            sosController.shutdown();
        }
        state.authenticated = false;
            state.userScopeKey = null;
            state.threads = [];
            userName.textContent = "Authentication Required";
            userStatus.textContent = "file:// not served via backend";
            setConnectionStatus(false, "Opened via file://. Serve with your Python FastAPI backend so /api/auth/me and /api/chat are active.", true);
            renderSidebarThreads();
            renderMessages();
            return;
        }

        try {
            const authRes = await fetch(`${apiBase}/api/auth/me`, {
                method: "GET",
                headers: { Accept: "application/json" },
                credentials: "include"
            });

            if (authRes.status === 401 || authRes.status === 403) {
                window.location.href = "login.html";
                return;
            }

            const ct = authRes.headers.get("content-type") || "";
            if (authRes.ok && ct.includes("application/json")) {
                const data = await authRes.json();
                if (data.authenticated === false) {
                    window.location.href = "login.html";
                    return;
                }

                state.authenticated = true;
                state.userScopeKey = computeUserScopeKey(data);
                if (!state.userScopeKey) {
                    window.location.href = "login.html";
                    return;
                }

                if (data.model) state.reportedModel = String(data.model).trim();
                state.memoryEnabled = data.memoryEnabled !== false;
                if (typeof data.idleTimeoutSec === "number" && data.idleTimeoutSec > 0) {
                    idleTimeoutMs = data.idleTimeoutSec * 1000;
                }
                if (typeof data.offlineMode === "boolean") {
                    state.offlineMode = data.offlineMode;
                    state.settings.offlineMode = data.offlineMode;
                    if (offlineModeToggle) offlineModeToggle.checked = data.offlineMode;
                    saveSettings();
                } else {
                    state.offlineMode = Boolean(state.settings.offlineMode);
                }
                if (data.hardware) state.hardware = data.hardware;
                if (Array.isArray(data.modelDetails)) state.modelDetails = data.modelDetails;
                state.aiConnected = Boolean(data.aiConnected);
                updateNetworkStatusPill();
                updateModelBadge();
                applySupportedLanguages(
                    data.supportedLanguages,
                    state.settings.model || data.model || "",
                    data.models
                );

                const displayName = data.name || data.fullName || data.email || "EchoMind User";
                userName.textContent = displayName;
                userStatus.textContent = data.email || "Authenticated";
                userAvatar.textContent = computeInitials(displayName);

                state.threads = loadUserThreads(state.userScopeKey);
                await Promise.all([
                    syncServerConversationsIfAvailable(apiBase),
                    loadServerDocuments(apiBase),
                    loadServerMemories(apiBase)
                ]);
                sortThreadsNewestFirst();
                restoreActiveThreadId();
                if (sosController && typeof sosController.syncActiveTimer === "function") {
                    sosController.syncActiveTimer();
                }

                if (state.settings.mode === "ollama") {
                    await probeOllamaHealth(apiBase);
                } else if (data.aiConnected === false) {
                    const noModels = Array.isArray(data.models) && data.models.length === 0;
                    setConnectionStatus(
                        false,
                        data.aiError || "Local AI runtime is warming up...",
                        false,
                        noModels ? "Model Not Installed" : "Warming Up..."
                    );
                    setTimeout(() => {
                        if (state.authenticated && !state.aiConnected) {
                            probeOllamaHealth(apiBase);
                        }
                    }, 3000);
                } else {
                    setConnectionStatus(true, "Local AI Ready", false, "Local AI Ready");
                }

                renderSidebarThreads();
                renderMessages();
                return;
            }

            // Endpoint returned non-JSON or 404 (auth backend not attached to current server)
            if (voiceController && typeof voiceController.shutdown === "function") {
            voiceController.shutdown();
        }
        if (studyController && typeof studyController.close === "function") {
            studyController.close();
        }
        if (knowledgeController && typeof knowledgeController.close === "function") {
            knowledgeController.close();
        }
        if (labController && typeof labController.close === "function") {
            labController.close();
        }
        if (workspaceController && typeof workspaceController.close === "function") {
            workspaceController.close();
        }
        if (sosController && typeof sosController.shutdown === "function") {
            sosController.shutdown();
        }
        state.authenticated = false;
            state.userScopeKey = null;
            state.threads = [];
            userName.textContent = "Backend Not Connected";
            userStatus.textContent = `HTTP ${authRes.status} on /api/auth/me`;
            if (state.settings.mode === "ollama") {
                await probeOllamaHealth(apiBase);
            } else {
                setConnectionStatus(
                    false,
                    `Authentication & Chat backend (/api/auth/me) returned HTTP ${authRes.status}. Connect your FastAPI server in Settings or sign in once running.`,
                    true
                );
            }
            renderSidebarThreads();
            renderMessages();
        } catch (err) {
            if (voiceController && typeof voiceController.shutdown === "function") {
            voiceController.shutdown();
        }
        if (studyController && typeof studyController.close === "function") {
            studyController.close();
        }
        if (knowledgeController && typeof knowledgeController.close === "function") {
            knowledgeController.close();
        }
        if (labController && typeof labController.close === "function") {
            labController.close();
        }
        if (workspaceController && typeof workspaceController.close === "function") {
            workspaceController.close();
        }
        if (sosController && typeof sosController.shutdown === "function") {
            sosController.shutdown();
        }
        state.authenticated = false;
            state.userScopeKey = null;
            state.threads = [];
            userName.textContent = "Backend Unreachable";
            userStatus.textContent = "Session unverified";
            if (state.settings.mode === "ollama") {
                await probeOllamaHealth(apiBase);
            } else {
                setConnectionStatus(
                    false,
                    "Unable to reach FastAPI authentication endpoint (/api/auth/me). Start your backend server and sign in.",
                    true
                );
            }
            renderSidebarThreads();
            renderMessages();
        }
    }

    async function loadServerDocuments(apiBase) {
        try {
            const res = await fetch(`${apiBase}/api/documents`, {
                method: "GET",
                headers: { Accept: "application/json" },
                credentials: "include"
            });
            const ct = res.headers.get("content-type") || "";
            if (res.ok && ct.includes("application/json")) {
                const payload = await res.json();
                if (Array.isArray(payload.documents)) {
                    state.documents = payload.documents;
                    state.selectedDocIds = new Set(state.documents.map((d) => d.id));
                    renderDocumentTray();
                }
            }
        } catch (err) {}
    }

    function formatFileSize(bytes) {
        if (!bytes) return "0 KB";
        if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
        return `${Math.max(0.1, bytes / 1024).toFixed(1)} KB`;
    }

    function renderDocumentTray() {
        if (!documentTray || !docCardsList) return;
        const hasDocs = state.documents.length > 0 || state.uploadTasks.length > 0;
        documentTray.hidden = !hasDocs;
        docCardsList.innerHTML = "";

        for (const task of state.uploadTasks) {
            const card = document.createElement("div");
            card.className = `doc-card${task.error ? " error" : ""}`;

            const body = document.createElement("div");
            body.className = "doc-card-toggle";
            body.innerHTML = `<span class="doc-icon"><i class="fa-solid ${task.error ? "fa-circle-exclamation" : "fa-spinner fa-spin"}"></i></span>`;

            const meta = document.createElement("div");
            meta.className = "doc-meta";
            const nameEl = document.createElement("span");
            nameEl.className = "doc-name";
            nameEl.textContent = task.filename;
            const statusEl = document.createElement("span");
            statusEl.className = "doc-status";
            statusEl.textContent = task.error || task.statusText;
            statusEl.title = task.error || task.statusText;
            meta.append(nameEl, statusEl);
            body.appendChild(meta);

            const rmBtn = document.createElement("button");
            rmBtn.type = "button";
            rmBtn.className = "doc-remove-btn";
            rmBtn.setAttribute("aria-label", `Dismiss ${task.filename}`);
            rmBtn.innerHTML = '<i class="fa-solid fa-xmark"></i>';
            rmBtn.addEventListener("click", () => {
                state.uploadTasks = state.uploadTasks.filter((t) => t.tempId !== task.tempId);
                renderDocumentTray();
            });

            card.append(body, rmBtn);
            if (!task.error) {
                const bar = document.createElement("div");
                bar.className = "doc-card-progress";
                bar.style.width = `${task.progress}%`;
                card.appendChild(bar);
            }
            docCardsList.appendChild(card);
        }

        for (const doc of state.documents) {
            const active = state.selectedDocIds.has(doc.id);
            const lowName = doc.filename.toLowerCase();
            const isPdf = lowName.endsWith(".pdf");
            const isDocx = lowName.endsWith(".docx");
            const isSheet = lowName.endsWith(".xlsx") || lowName.endsWith(".csv");
            const isImg = /\.(png|jpe?g|webp|bmp)$/.test(lowName);
            const card = document.createElement("div");
            card.className = `doc-card${active ? "" : " inactive"}${doc.warning ? " warning" : ""}`;

            const toggleBtn = document.createElement("button");
            toggleBtn.type = "button";
            toggleBtn.className = "doc-card-toggle";
            toggleBtn.title = doc.warning
                ? `${doc.warning} Click to toggle document context.`
                : `Click to ${active ? "exclude" : "include"} ${doc.filename} in answers`;

            const iconSpan = document.createElement("span");
            iconSpan.className = "doc-icon";
            const iconCls = isPdf
                ? "fa-file-pdf"
                : isDocx
                    ? "fa-file-word"
                    : isSheet
                        ? "fa-file-excel"
                        : isImg
                            ? "fa-file-image"
                            : "fa-file-lines";
            iconSpan.innerHTML = `<i class="fa-regular ${iconCls}"></i>`;

            const meta = document.createElement("div");
            meta.className = "doc-meta";
            const nameEl = document.createElement("span");
            nameEl.className = "doc-name";
            nameEl.textContent = doc.filename;

            const statusEl = document.createElement("span");
            statusEl.className = "doc-status";
            const unitLabel = isImg
                ? "Image"
                : lowName.endsWith(".xlsx")
                    ? (doc.pageCount === 1 ? "1 sheet" : `${doc.pageCount} sheets`)
                    : (doc.pageCount === 1 ? "1 page" : `${doc.pageCount} pages`);
            statusEl.textContent = `${unitLabel} • ${formatFileSize(doc.fileSize)} • ${active ? "Active" : "Paused"}`;
            if (doc.warning) statusEl.title = doc.warning;

            meta.append(nameEl, statusEl);
            toggleBtn.append(iconSpan, meta);
            toggleBtn.addEventListener("click", () => {
                if (state.selectedDocIds.has(doc.id)) {
                    state.selectedDocIds.delete(doc.id);
                } else {
                    state.selectedDocIds.add(doc.id);
                }
                renderDocumentTray();
            });

            const rmBtn = document.createElement("button");
            rmBtn.type = "button";
            rmBtn.className = "doc-remove-btn";
            rmBtn.setAttribute("aria-label", `Remove ${doc.filename}`);
            rmBtn.innerHTML = '<i class="fa-solid fa-xmark"></i>';
            rmBtn.addEventListener("click", (e) => {
                e.stopPropagation();
                removeServerDocument(doc.id);
            });

            card.append(toggleBtn, rmBtn);
            docCardsList.appendChild(card);
        }

        if (docQuickPrompts) {
            docQuickPrompts.hidden = state.selectedDocIds.size === 0;
        }
        const compareChip = document.getElementById("compareDocsChip");
        if (compareChip) {
            compareChip.hidden = state.selectedDocIds.size < 2;
        }
        syncComposerSpacing();
    }

    async function removeServerDocument(docId) {
        const prevDocs = [...state.documents];
        const prevSelected = new Set(state.selectedDocIds);
        state.documents = state.documents.filter((d) => d.id !== docId);
        state.selectedDocIds.delete(docId);
        renderDocumentTray();

        if (window.location.protocol !== "file:" && state.authenticated) {
            const apiBase = getApiBase();
            try {
                const res = await fetch(`${apiBase}/api/documents/${encodeURIComponent(docId)}`, {
                    method: "DELETE",
                    credentials: "include"
                });
                if (!res.ok && res.status !== 404) {
                    state.documents = prevDocs;
                    state.selectedDocIds = prevSelected;
                    renderDocumentTray();
                }
            } catch (err) {}
        }
    }

    function uploadSingleFileToBackend(file) {
        const maxBytes = 20 * 1024 * 1024;
        const ext = file.name.includes(".") ? `.${file.name.split(".").pop().toLowerCase()}` : "";
        const allowedExts = new Set([".pdf", ".docx", ".xlsx", ".txt", ".md", ".json", ".csv", ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".py", ".js", ".ts", ".tsx", ".jsx", ".html", ".css", ".xml", ".yaml", ".yml", ".log"]);
        const tempId = `up_${Date.now()}_${Math.random().toString(16).slice(2, 6)}`;

        if (!allowedExts.has(ext)) {
            state.uploadTasks.push({ tempId, filename: file.name, progress: 0, statusText: "", error: `Unsupported format (${ext || "unknown"}).` });
            renderDocumentTray();
            return;
        }
        if (file.size > maxBytes) {
            state.uploadTasks.push({ tempId, filename: file.name, progress: 0, statusText: "", error: "File exceeds 20 MB limit." });
            renderDocumentTray();
            return;
        }

        const task = { tempId, filename: file.name, progress: 8, statusText: "Uploading 8%...", error: null };
        state.uploadTasks.push(task);
        renderDocumentTray();

        const apiBase = getApiBase();
        const formData = new FormData();
        formData.append("files", file);

        const xhr = new XMLHttpRequest();
        xhr.open("POST", `${apiBase}/api/documents/upload`, true);
        xhr.withCredentials = true;

        xhr.upload.onprogress = (ev) => {
            if (ev.lengthComputable) {
                const pct = Math.min(95, Math.max(8, Math.round((ev.loaded / ev.total) * 90)));
                task.progress = pct;
                task.statusText = pct >= 90 ? "Extracting & indexing vectors..." : `Uploading ${pct}%...`;
                renderDocumentTray();
            }
        };

        xhr.onload = () => {
            let parsed = null;
            try {
                parsed = JSON.parse(xhr.responseText || "{}");
            } catch (e) {}

            if (xhr.status === 401 || xhr.status === 403) {
                window.location.href = "login.html";
                return;
            }

            if (xhr.status >= 200 && xhr.status < 300 && parsed && Array.isArray(parsed.documents)) {
                state.uploadTasks = state.uploadTasks.filter((t) => t.tempId !== tempId);
                for (const d of parsed.documents) {
                    state.documents = [d, ...state.documents.filter((ex) => ex.id !== d.id)];
                    state.selectedDocIds.add(d.id);
                }
                renderDocumentTray();
                chatInput.focus();
            } else {
                task.error = (parsed && (parsed.error || parsed.message)) || `Upload failed (HTTP ${xhr.status}).`;
                renderDocumentTray();
            }
        };

        xhr.onerror = () => {
            task.error = "Unable to reach backend upload service.";
            renderDocumentTray();
        };

        xhr.send(formData);
    }

    async function syncServerConversationsIfAvailable(apiBase, opts = {}) {
        const silent = Boolean(opts && opts.silent);
        const base = (typeof apiBase === "string" ? apiBase : getApiBase()).replace(/\/$/, "");
        if (!silent) {
            state.threadsLoading = true;
            state.threadsError = "";
            renderSidebarThreads();
        }
        try {
            const res = await fetch(`${base}/api/conversations`, {
                method: "GET",
                headers: { Accept: "application/json" },
                credentials: "include",
                cache: "no-store"
            });
            if (res.status === 401) {
                if (!silent) window.location.href = "login.html";
                return;
            }
            const ct = res.headers.get("content-type") || "";
            if (res.ok && ct.includes("application/json")) {
                const payload = await res.json();
                const list = Array.isArray(payload) ? payload : payload.conversations;
                if (Array.isArray(list)) {
                    const prevSig = state.threads.map((t) => `${t.id}:${t.updatedAt || ""}:${t.title || ""}:${t.messageCount || 0}`).join("|");
                    const nextSig = list.map((t) => `${t.id}:${t.updatedAt || ""}:${t.title || ""}:${t.messageCount || 0}`).join("|");
                    if (!silent || prevSig !== nextSig) {
                        state.threads = list;
                        saveUserThreads();
                        if (silent) renderSidebarThreads();
                    }
                }
            } else if (!silent) {
                state.threadsError = `Failed to load chat history (HTTP ${res.status}).`;
            }
        } catch (err) {
            if (!silent) state.threadsError = "Unable to sync saved conversations from server.";
        } finally {
            if (!silent) {
                state.threadsLoading = false;
                renderSidebarThreads();
            }
        }
    }

    async function loadServerConversationDetail(convId) {
        if (!convId || window.location.protocol === "file:" || !state.authenticated) return;
        const base = getApiBase();
        try {
            const res = await fetch(`${base}/api/conversations/${encodeURIComponent(convId)}`, {
                method: "GET",
                headers: { Accept: "application/json" },
                credentials: "include"
            });
            if (res.status === 401) {
                window.location.href = "login.html";
                return;
            }
            const ct = res.headers.get("content-type") || "";
            if (!res.ok || !ct.includes("application/json")) return;
            const data = await res.json();
            const conv = data && data.conversation;
            if (!conv || !conv.id) return;
            const idx = state.threads.findIndex((t) => t.id === conv.id);
            if (idx >= 0) {
                state.threads[idx] = { ...state.threads[idx], ...conv };
            } else {
                state.threads.unshift(conv);
            }
            saveUserThreads();
            if (state.activeThreadId === conv.id) {
                renderSidebarThreads();
                renderMessages();
                if (workspaceController && typeof workspaceController.syncContextForThread === "function") {
                    workspaceController.syncContextForThread(conv);
                }
            }
        } catch (err) {}
    }

    function isLoopbackUrl(rawUrl) {
        const val = String(rawUrl || "").trim();
        if (!val) return true;
        try {
            const parsed = new URL(val, window.location.origin);
            return parsed.hostname === "127.0.0.1" || parsed.hostname === "localhost" || parsed.hostname === "::1";
        } catch (err) {
            return false;
        }
    }

    function updateNetworkStatusPill() {
        if (!networkStatusPill || !networkDot || !networkLabel) return;
        const browserOffline = !navigator.onLine;
        const lockedOffline = Boolean(state.offlineMode || state.settings.offlineMode);
        if (lockedOffline) {
            networkDot.className = "status-dot offline-lock";
            networkLabel.textContent = browserOffline ? "Offline (Local)" : "Offline Mode";
        } else if (browserOffline) {
            networkDot.className = "status-dot offline-lock";
            networkLabel.textContent = "Offline";
        } else {
            networkDot.className = "status-dot online";
            networkLabel.textContent = "Online";
        }
    }

    function pickPreferredOllamaModel(models) {
        const names = (Array.isArray(models) ? models : []).map((m) => (typeof m === "string" ? m : m && m.name)).filter(Boolean);
        const embedHints = ["embed", "minilm", "bge-", "e5-", "arctic-embed", "mxbai"];
        const chatModels = names.filter((n) => !embedHints.some((h) => n.toLowerCase().includes(h)));
        const preferred = ["qwen2.5:1.5b", "gemma3:1b", "qwen3:1.7b", "gemma2:2b", "qwen2.5:3b", "gemma3:4b", "qwen3:4b", "qwen2.5:0.5b"];
        for (const pref of preferred) {
            const match = chatModels.find((n) => n.toLowerCase().startsWith(pref));
            if (match) return { chatModels, selected: match };
        }
        return { chatModels, selected: chatModels[0] || "" };
    }

    async function probeOllamaHealth() {
        const ollamaUrl = `${getDirectOllamaBase()}/api/tags`;
        try {
            const res = await fetch(ollamaUrl);
            if (res.ok) {
                const data = await res.json();
                const { chatModels, selected } = pickPreferredOllamaModel(data.models);
                state.installedModels = chatModels;
                if (!chatModels.length) {
                    state.aiConnected = false;
                    setConnectionStatus(false, "Ollama is running with no chat models installed. Run `ollama pull qwen2.5:0.5b` while online.", false, "Model Not Installed");
                    return;
                }
                if (!state.settings.model && selected) {
                    state.reportedModel = selected;
                    updateModelBadge();
                }
                state.aiConnected = true;
                setConnectionStatus(true, "Local AI Ready", false, "Local AI Ready");
                return;
            }
        } catch (err) {}

        if (window.location.protocol !== "file:" && state.authenticated) {
            try {
                const hRes = await fetch(`${getApiBase()}/api/health`, { credentials: "include" });
                if (hRes.ok) {
                    const hData = await hRes.json();
                    const ol = hData && hData.ollama;
                    if (ol && ol.connected) {
                        state.installedModels = ol.models || [];
                        if (!state.settings.model && ol.activeModel) {
                            state.reportedModel = ol.activeModel;
                            updateModelBadge();
                        }
                        state.aiConnected = true;
                        setConnectionStatus(true, "Local AI Ready", false, "Local AI Ready");
                        return;
                    }
                    state.aiConnected = false;
                    setConnectionStatus(false, (ol && ol.error) || "Local AI model is not running. Start Ollama locally.", false, "Local AI Stopped");
                    return;
                }
            } catch (hErr) {}
        }
        state.aiConnected = false;
        setConnectionStatus(false, "Local AI model is not running. Start `ollama serve` or configure Settings.", false, "Local AI Stopped");
    }

    function setConnectionStatus(ok, bannerMessage, showLoginBtn, customLabel) {
        const pillText = customLabel || (ok ? "Local AI Ready" : "Model Not Installed");
        connectionDot.className = `status-dot ${ok ? "connected" : "setup-needed"}`;
        connectionLabel.textContent = pillText;
        if (ok) {
            backendBanner.hidden = true;
        } else {
            backendBannerText.textContent = bannerMessage;
            bannerLoginLink.hidden = !showLoginBtn;
            backendBanner.hidden = false;
        }
    }

    function computeInitials(name) {
        const parts = String(name || "EM").trim().split(/\s+/);
        if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
        return String(name || "EM").slice(0, 2).toUpperCase();
    }

    function generateThreadTitle(firstPrompt) {
        const clean = String(firstPrompt || "").replace(/\s+/g, " ").trim();
        if (!clean) return "New Chat";
        if (clean.length <= 44) return clean;
        const cut = clean.slice(0, 44);
        const lastSpace = cut.lastIndexOf(" ");
        return `${(lastSpace > 18 ? cut.slice(0, lastSpace) : cut)}...`;
    }

    function formatThreadTime(ms) {
        if (!ms) return "";
        const d = new Date(ms);
        const now = new Date();
        const startToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
        const startDay = new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
        const diffDays = Math.round((startToday - startDay) / 86400000);
        if (diffDays === 0) {
            return d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
        }
        if (diffDays === 1) return "Yesterday";
        return d.toLocaleDateString([], { month: "short", day: "numeric" });
    }

    function getDateGroupLabel(ms) {
        if (!ms) return "Recent";
        const d = new Date(ms);
        const now = new Date();
        const startToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
        const startDay = new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
        const diffDays = Math.round((startToday - startDay) / 86400000);
        if (diffDays === 0) return "Today";
        if (diffDays === 1) return "Yesterday";
        if (diffDays <= 7) return "Previous 7 Days";
        return d.toLocaleDateString([], { month: "long", year: "numeric" });
    }

    function closeConvMenu() {
        if (!convActionMenu) return;
        convActionMenu.hidden = true;
        state.menuThreadId = null;
        convList.querySelectorAll('.conv-menu-btn[aria-expanded="true"]').forEach((b) => {
            b.setAttribute("aria-expanded", "false");
        });
    }

    function openConvMenu(threadId, anchorBtn) {
        if (!convActionMenu) return;
        const alreadySame = !convActionMenu.hidden && state.menuThreadId === threadId;
        closeConvMenu();
        if (alreadySame) return;

        state.menuThreadId = threadId;
        anchorBtn.setAttribute("aria-expanded", "true");
        convActionMenu.hidden = false;

        const rect = anchorBtn.getBoundingClientRect();
        const menuW = 156;
        const menuH = 88;
        const left = Math.min(window.innerWidth - menuW - 8, Math.max(8, rect.right - menuW));
        const top = rect.bottom + menuH + 10 > window.innerHeight
            ? Math.max(8, rect.top - menuH - 4)
            : rect.bottom + 4;
        convActionMenu.style.left = `${left}px`;
        convActionMenu.style.top = `${top}px`;
    }

    async function commitRename(thread, rawTitle) {
        const cleanTitle = String(rawTitle || "").replace(/\s+/g, " ").trim().slice(0, 120);
        if (!cleanTitle || cleanTitle === thread.title) {
            renderSidebarThreads();
            return;
        }
        const prevTitle = thread.title;
        thread.title = cleanTitle;
        saveUserThreads();
        renderSidebarThreads();

        if (window.location.protocol !== "file:" && state.authenticated) {
            const apiBase = getApiBase();
            try {
                const res = await fetch(`${apiBase}/api/conversations/${encodeURIComponent(thread.id)}`, {
                    method: "PATCH",
                    headers: {
                        "Content-Type": "application/json",
                        "Accept": "application/json"
                    },
                    credentials: "include",
                    body: JSON.stringify({ title: cleanTitle })
                });
                if (!res.ok) {
                    thread.title = prevTitle;
                    saveUserThreads();
                    renderSidebarThreads();
                }
            } catch (err) {}
        }
    }

    function startInlineRename(thread) {
        const item = convList.querySelector(`.conv-item[data-id="${CSS.escape(thread.id)}"]`);
        if (!item) return;
        const titleEl = item.querySelector(".conv-title");
        if (!titleEl) return;

        const input = document.createElement("input");
        input.type = "text";
        input.className = "conv-rename-input";
        input.value = thread.title || "New Chat";
        input.maxLength = 120;
        input.setAttribute("aria-label", "Rename conversation");
        titleEl.replaceWith(input);
        input.focus();
        input.select();

        let done = false;
        const finish = (save) => {
            if (done) return;
            done = true;
            if (save) {
                commitRename(thread, input.value);
            } else {
                renderSidebarThreads();
            }
        };

        input.addEventListener("click", (e) => e.stopPropagation());
        input.addEventListener("keydown", (e) => {
            e.stopPropagation();
            if (e.key === "Enter") {
                e.preventDefault();
                finish(true);
            } else if (e.key === "Escape") {
                e.preventDefault();
                finish(false);
            }
        });
        input.addEventListener("blur", () => finish(true));
    }

    async function summarizeConversation(thread, forceOpen = true) {
        if (!thread || window.location.protocol === "file:" || !state.authenticated) return;
        thread.showSummary = true;
        thread.summaryLoading = true;
        if (thread.id === state.activeThreadId) renderMessages();
        try {
            const res = await fetch(`${getApiBase()}/api/conversations/${encodeURIComponent(thread.id)}/summary`, {
                method: "POST",
                credentials: "include",
                headers: { "Accept": "application/json" }
            });
            const data = await res.json().catch(() => ({}));
            if (res.ok && data.ok && data.summary) {
                thread.summary = data.summary;
                thread.summaryUpdatedAt = data.summaryUpdatedAt || Date.now();
                thread.showSummary = forceOpen;
                saveUserThreads();
            } else {
                thread.summaryError = data.error || "Could not summarize this conversation yet.";
            }
        } catch (err) {
            thread.summaryError = "Network error while generating local summary.";
        } finally {
            thread.summaryLoading = false;
            if (thread.id === state.activeThreadId) renderMessages();
        }
    }

    if (convSummaryAction) {
        convSummaryAction.addEventListener("click", (e) => {
            e.stopPropagation();
            const target = state.threads.find((t) => t.id === state.menuThreadId);
            if (knowledgeController && typeof knowledgeController.isOpen === "function" && knowledgeController.isOpen()) {
                knowledgeController.close();
            }
            if (labController && typeof labController.isOpen === "function" && labController.isOpen()) {
                labController.close();
            }
            if (workspaceController && typeof workspaceController.isOpen === "function" && workspaceController.isOpen()) {
                workspaceController.close();
            }
            if (sosController && typeof sosController.isOpen === "function" && sosController.isOpen()) {
                sosController.close();
            }
            if (studyController && typeof studyController.isOpen === "function" && studyController.isOpen()) {
                studyController.close();
            }
            closeConvMenu();
            if (target) {
                if (state.activeThreadId !== target.id) {
                    selectThread(target.id);
                }
                summarizeConversation(target, true);
            }
        });
    }

    if (convRenameAction) {
        convRenameAction.addEventListener("click", (e) => {
            e.stopPropagation();
            const target = state.threads.find((t) => t.id === state.menuThreadId);
            if (knowledgeController && typeof knowledgeController.isOpen === "function" && knowledgeController.isOpen()) {
                knowledgeController.close();
            }
            if (labController && typeof labController.isOpen === "function" && labController.isOpen()) {
                labController.close();
            }
            if (workspaceController && typeof workspaceController.isOpen === "function" && workspaceController.isOpen()) {
                workspaceController.close();
            }
            if (sosController && typeof sosController.isOpen === "function" && sosController.isOpen()) {
                sosController.close();
            }
            if (studyController && typeof studyController.isOpen === "function" && studyController.isOpen()) {
                studyController.close();
            }
            closeConvMenu();
            if (target) startInlineRename(target);
        });
    }

    if (convDeleteAction) {
        convDeleteAction.addEventListener("click", (e) => {
            e.stopPropagation();
            const target = state.threads.find((t) => t.id === state.menuThreadId);
            if (knowledgeController && typeof knowledgeController.isOpen === "function" && knowledgeController.isOpen()) {
                knowledgeController.close();
            }
            if (labController && typeof labController.isOpen === "function" && labController.isOpen()) {
                labController.close();
            }
            if (workspaceController && typeof workspaceController.isOpen === "function" && workspaceController.isOpen()) {
                workspaceController.close();
            }
            if (sosController && typeof sosController.isOpen === "function" && sosController.isOpen()) {
                sosController.close();
            }
            if (studyController && typeof studyController.isOpen === "function" && studyController.isOpen()) {
                studyController.close();
            }
            closeConvMenu();
            if (target) openDeleteConfirm(target);
        });
    }

    document.addEventListener("click", (e) => {
        if (convActionMenu && !convActionMenu.hidden && !convActionMenu.contains(e.target)) {
            closeConvMenu();
        }
    });
    convList.addEventListener("scroll", closeConvMenu, { passive: true });

    function findMessageSnippet(thread, lowerQ) {
        if (!lowerQ || !thread || !Array.isArray(thread.messages)) return "";
        for (const m of thread.messages) {
            const raw = String(m.content || "");
            const idx = raw.toLowerCase().indexOf(lowerQ);
            if (idx !== -1) {
                const start = Math.max(0, idx - 22);
                const end = Math.min(raw.length, idx + lowerQ.length + 34);
                return (start > 0 ? "..." : "") + raw.slice(start, end).replace(/\s+/g, " ").trim() + (end < raw.length ? "..." : "");
            }
        }
        return "";
    }

    // Sidebar Threads, Chronological Groups & Three-Dot Menu
    function renderSidebarThreads() {
        closeConvMenu();
        sortThreadsNewestFirst();
        const q = state.searchQuery.trim().toLowerCase();
        const serverIds = state.searchResultIds;
        const filtered = state.threads.filter((th) => {
            if (!q) return true;
            if ((th.title || "").toLowerCase().includes(q)) return true;
            if (Array.isArray(th.messages) && th.messages.some((m) => String(m.content || "").toLowerCase().includes(q))) {
                return true;
            }
            if (serverIds instanceof Set && serverIds.has(th.id)) return true;
            return false;
        });

        convList.innerHTML = "";
        if (!state.authenticated && !state.userScopeKey) {
            const empty = document.createElement("div");
            empty.className = "conv-empty";
            empty.textContent = "Sign in with an active backend to access saved conversations.";
            convList.appendChild(empty);
            return;
        }

        if (state.threadsLoading && state.threads.length === 0) {
            const loading = document.createElement("div");
            loading.className = "conv-empty loading";
            loading.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i><span>Loading conversations...</span>';
            convList.appendChild(loading);
            return;
        }

        if (state.threadsError && state.threads.length === 0) {
            const errBox = document.createElement("div");
            errBox.className = "conv-empty error";
            const msgEl = document.createElement("span");
            msgEl.textContent = state.threadsError;
            const retryBtn = document.createElement("button");
            retryBtn.type = "button";
            retryBtn.className = "conv-retry-btn";
            retryBtn.textContent = "Retry";
            retryBtn.addEventListener("click", () => syncServerConversationsIfAvailable(getApiBase()));
            errBox.append(msgEl, retryBtn);
            convList.appendChild(errBox);
            return;
        }

        if (filtered.length === 0) {
            const empty = document.createElement("div");
            empty.className = "conv-empty";
            empty.textContent = q ? "No matching conversations." : "No recent chats yet. Start a New Chat!";
            convList.appendChild(empty);
            return;
        }

        let lastGroup = "";
        for (const th of filtered) {
            if (!q) {
                const groupLabel = getDateGroupLabel(th.updatedAt);
                if (groupLabel !== lastGroup) {
                    lastGroup = groupLabel;
                    const groupHeading = document.createElement("div");
                    groupHeading.className = "conv-group-label";
                    groupHeading.textContent = groupLabel;
                    convList.appendChild(groupHeading);
                }
            }

            const item = document.createElement("div");
            item.className = `conv-item${th.id === state.activeThreadId ? " active" : ""}`;
            item.setAttribute("role", "listitem");
            item.dataset.id = th.id;

            const icon = document.createElement("i");
            icon.className = "fa-regular fa-message";

            const textWrap = document.createElement("div");
            textWrap.className = "conv-text";

            const title = document.createElement("span");
            title.className = "conv-title";
            title.textContent = th.title || "New Chat";
            title.title = th.title || "New Chat";

            const timeLabel = document.createElement("span");
            timeLabel.className = "conv-time";
            timeLabel.textContent = formatThreadTime(th.updatedAt);

            textWrap.append(title, timeLabel);
            if (q && !(th.title || "").toLowerCase().includes(q)) {
                const snip = findMessageSnippet(th, q);
                if (snip) {
                    const snipEl = document.createElement("span");
                    snipEl.className = "conv-snippet";
                    snipEl.textContent = snip;
                    textWrap.appendChild(snipEl);
                }
            }

            const menuBtn = document.createElement("button");
            menuBtn.type = "button";
            menuBtn.className = "conv-menu-btn";
            menuBtn.setAttribute("aria-label", `Options for ${th.title || "conversation"}`);
            menuBtn.setAttribute("aria-expanded", "false");
            menuBtn.innerHTML = '<i class="fa-solid fa-ellipsis"></i>';
            menuBtn.addEventListener("click", (e) => {
                e.stopPropagation();
                openConvMenu(th.id, menuBtn);
            });

            item.append(icon, textWrap, menuBtn);
            item.addEventListener("click", () => {
                if (studyController && typeof studyController.close === "function") {
                    studyController.close();
                }
                if (knowledgeController && typeof knowledgeController.close === "function") {
                    knowledgeController.close();
                }
                if (labController && typeof labController.close === "function") {
                    labController.close();
                }
                if (workspaceController && typeof workspaceController.close === "function") {
                    workspaceController.close();
                }
                if (sosController && typeof sosController.close === "function") {
                    sosController.close();
                }
                state.activeThreadId = th.id;
                saveActiveThreadId(th.id);
                renderSidebarThreads();
                renderMessages();
                if (workspaceController && typeof workspaceController.syncContextForThread === "function") {
                    workspaceController.syncContextForThread(th);
                }
                loadServerConversationDetail(th.id);
                closeMobileSidebarOnly();
                chatInput.focus();
            });
            convList.appendChild(item);
        }
    }

    function openConfirmAction({ title, text, confirmLabel = "Delete", onConfirm }) {
        state.pendingConfirmAction = onConfirm || null;
        if (confirmTitle) confirmTitle.textContent = title || "Confirm Action";
        if (confirmText) confirmText.textContent = text || "";
        if (confirmDeleteBtn) confirmDeleteBtn.textContent = confirmLabel;
        if (confirmModal) confirmModal.classList.add("open");
    }

    function openDeleteConfirm(thread) {
        state.pendingDeleteId = thread.id;
        openConfirmAction({
            title: "Delete Conversation?",
            text: `Delete "${thread.title || "this conversation"}"? This removes it from your saved conversation history.`,
            confirmLabel: "Delete",
            onConfirm: async () => {
                const targetId = thread.id;
                state.threads = state.threads.filter((t) => t.id !== targetId);
                if (state.activeThreadId === targetId) {
                    state.activeThreadId = null;
                    saveActiveThreadId(null);
                }
                saveUserThreads();
                renderSidebarThreads();
                renderMessages();

                if (window.location.protocol !== "file:" && state.authenticated) {
                    const apiBase = getApiBase();
                    try {
                        await fetch(`${apiBase}/api/conversations/${encodeURIComponent(targetId)}`, {
                            method: "DELETE",
                            credentials: "include"
                        });
                    } catch (e) {}
                }
            }
        });
    }

    function closeDeleteConfirm() {
        state.pendingDeleteId = null;
        state.pendingConfirmAction = null;
        if (confirmModal) confirmModal.classList.remove("open");
    }

    if (closeConfirmBtn) closeConfirmBtn.addEventListener("click", closeDeleteConfirm);
    if (cancelDeleteBtn) cancelDeleteBtn.addEventListener("click", closeDeleteConfirm);
    if (confirmModal) {
        confirmModal.addEventListener("click", (e) => {
            if (e.target === confirmModal) closeDeleteConfirm();
        });
    }
    if (confirmDeleteBtn) {
        confirmDeleteBtn.addEventListener("click", async () => {
            const action = state.pendingConfirmAction;
            closeDeleteConfirm();
            if (typeof action === "function") {
                await action();
            }
        });
    }

    let searchDebounceTimer = null;
    async function runConversationSearch(rawQuery) {
        const clean = String(rawQuery || "").trim();
        state.searchQuery = rawQuery;
        if (searchClearBtn) searchClearBtn.hidden = !clean;
        if (!clean) {
            state.searchResultIds = null;
            renderSidebarThreads();
            return;
        }
        renderSidebarThreads();
        if (searchDebounceTimer) clearTimeout(searchDebounceTimer);
        if (window.location.protocol !== "file:" && state.authenticated) {
            searchDebounceTimer = setTimeout(async () => {
                try {
                    const res = await fetch(`${getApiBase()}/api/conversations?q=${encodeURIComponent(clean)}`, {
                        credentials: "include",
                        headers: { Accept: "application/json" }
                    });
                    if (!res.ok) return;
                    const data = await res.json();
                    if (state.searchQuery.trim() !== clean) return;
                    const matches = Array.isArray(data && data.conversations) ? data.conversations : [];
                    state.searchResultIds = new Set(matches.map((c) => c.id));
                    for (const mc of matches) {
                        const existing = state.threads.find((t) => t.id === mc.id);
                        if (existing && (!Array.isArray(existing.messages) || existing.messages.length === 0) && Array.isArray(mc.messages)) {
                            existing.messages = mc.messages;
                        }
                    }
                    renderSidebarThreads();
                } catch (_e) {}
            }, 250);
        }
    }

    if (searchInput) {
        searchInput.addEventListener("input", () => {
            runConversationSearch(searchInput.value);
        });
    }
    if (searchClearBtn && searchInput) {
        searchClearBtn.addEventListener("click", () => {
            searchInput.value = "";
            runConversationSearch("");
            searchInput.focus();
        });
    }

    function createUniqueConversationId() {
        if (window.crypto && typeof window.crypto.randomUUID === "function") {
            return `th_${window.crypto.randomUUID().replace(/-/g, "").slice(0, 14)}`;
        }
        return `th_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
    }

    const startNewChat = () => {
        if (studyController && typeof studyController.close === "function") {
            studyController.close();
        }
        if (knowledgeController && typeof knowledgeController.close === "function") {
            knowledgeController.close();
        }
        if (labController && typeof labController.close === "function") {
            labController.close();
        }
        if (workspaceController && typeof workspaceController.close === "function") {
            workspaceController.close();
        }
        if (sosController && typeof sosController.close === "function") {
            sosController.close();
        }
        if (state.isGenerating && state.abortController) {
            state.abortController.abort();
        }
        state.activeThreadId = null;
        state.pendingNewThreadId = createUniqueConversationId();
        saveActiveThreadId(null);
        clearAttachment();
        renderSidebarThreads();
        renderMessages();
        closeMobileSidebarOnly();
        chatInput.focus();
    };
    if (newChatBtn) newChatBtn.addEventListener("click", startNewChat);
    if (topbarNewChatBtn) topbarNewChatBtn.addEventListener("click", startNewChat);

    let idleTimeoutMs = 30 * 60 * 1000;
    let lastInteractionAt = Date.now();
    ["mousemove", "keydown", "click", "scroll", "touchstart"].forEach((evt) => {
        window.addEventListener(evt, () => { lastInteractionAt = Date.now(); }, { passive: true });
    });

    const handleLogout = async (reason = "") => {
        const apiBase = getApiBase();
        if (window.location.protocol !== "file:") {
            try {
                await fetch(`${apiBase}/api/auth/logout`, {
                    method: "POST",
                    credentials: "include"
                });
            } catch (err) {}
        }
        if (voiceController && typeof voiceController.shutdown === "function") {
            voiceController.shutdown();
        }
        if (studyController && typeof studyController.close === "function") {
            studyController.close();
        }
        if (knowledgeController && typeof knowledgeController.close === "function") {
            knowledgeController.close();
        }
        if (labController && typeof labController.close === "function") {
            labController.close();
        }
        if (workspaceController && typeof workspaceController.close === "function") {
            workspaceController.close();
        }
        if (sosController && typeof sosController.shutdown === "function") {
            sosController.shutdown();
        }
        state.authenticated = false;
        saveActiveThreadId(null);
        state.userScopeKey = null;
        state.threads = [];
        state.activeThreadId = null;
        state.documents = [];
        state.selectedDocIds.clear();
        state.uploadTasks = [];
        state.memories = [];
        state.memoryEnabled = true;
        renderMemoriesList();
        renderDocumentTray();
        window.location.href = reason ? `login.html?reason=${encodeURIComponent(reason)}` : "login.html";
    };

    setInterval(() => {
        if (state.authenticated && Date.now() - lastInteractionAt > idleTimeoutMs) {
            handleLogout("timeout");
        }
    }, 15000);

    if (logoutBtn) logoutBtn.addEventListener("click", () => handleLogout(""));
    if (topbarLogoutBtn) topbarLogoutBtn.addEventListener("click", () => handleLogout(""));

    if (clearAllChatsBtn) {
        clearAllChatsBtn.addEventListener("click", () => {
            openConfirmAction({
                title: "Clear All Conversations?",
                text: "Permanently delete ALL saved chats and messages from your account? This cannot be undone.",
                confirmLabel: "Clear All",
                onConfirm: async () => {
                    state.threads = [];
                    state.activeThreadId = null;
                    saveActiveThreadId(null);
                    saveUserThreads();
                    renderSidebarThreads();
                    renderMessages();
                    if (window.location.protocol !== "file:" && state.authenticated) {
                        const apiBase = getApiBase();
                        try {
                            await fetch(`${apiBase}/api/conversations`, {
                                method: "DELETE",
                                credentials: "include"
                            });
                        } catch (err) {}
                    }
                    setSidebarOpen(false);
                }
            });
        });
    }

    // Safe HTML-Escaped Markdown Renderer (Code Blocks, Tables, Ordered/Unordered Lists, Headings, Quotes)
    function escapeHtml(text) {
        return String(text || "")
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }

    const LATEX_SYMBOLS = {
        alpha: "α", beta: "β", gamma: "γ", delta: "δ", epsilon: "ε", theta: "θ",
        lambda: "λ", mu: "μ", nu: "ν", pi: "π", rho: "ρ", sigma: "σ", tau: "τ",
        phi: "φ", psi: "ψ", omega: "ω", Gamma: "Γ", Delta: "Δ", Theta: "Θ",
        Lambda: "Λ", Pi: "Π", Sigma: "Σ", Phi: "Φ", Psi: "Ψ", Omega: "Ω",
        times: "×", cdot: "·", div: "÷", pm: "±", mp: "∓",
        leq: "≤", le: "≤", geq: "≥", ge: "≥", neq: "≠", ne: "≠",
        approx: "≈", equiv: "≡", propto: "∝", infty: "∞",
        partial: "∂", nabla: "∇", sum: "∑", prod: "∏", int: "∫", oint: "∮",
        rightarrow: "→", to: "→", leftarrow: "←", Rightarrow: "⇒", Leftarrow: "⇐",
        leftrightarrow: "↔", in: "∈", notin: "∉", subset: "⊂", subseteq: "⊆",
        cup: "∪", cap: "∩", forall: "∀", exists: "∃", because: "∵", therefore: "∴",
        ldots: "…", cdots: "⋯"
    };

    function readBracedArg(str, startIdx) {
        if (startIdx >= str.length) return { arg: "", nextIdx: startIdx };
        if (str[startIdx] !== "{") {
            return { arg: str[startIdx], nextIdx: startIdx + 1 };
        }
        let depth = 0;
        let i = startIdx;
        for (; i < str.length; i++) {
            if (str[i] === "{") depth++;
            else if (str[i] === "}") {
                depth--;
                if (depth === 0) {
                    return { arg: str.slice(startIdx + 1, i), nextIdx: i + 1 };
                }
            }
        }
        return { arg: str.slice(startIdx + 1), nextIdx: str.length };
    }

    function latexToSafeHtml(rawLatex) {
        const src = String(rawLatex || "").trim();
        let out = "";
        let i = 0;
        while (i < src.length) {
            const ch = src[i];
            if (ch === "\\") {
                const cmdMatch = src.slice(i + 1).match(/^[A-Za-z]+/);
                if (!cmdMatch) {
                    out += escapeHtml(src[i + 1] || "");
                    i += 2;
                    continue;
                }
                const cmd = cmdMatch[0];
                i += 1 + cmd.length;
                while (src[i] === " ") i++;

                if (cmd === "frac" || cmd === "dfrac" || cmd === "tfrac") {
                    const num = readBracedArg(src, i);
                    let nextPos = num.nextIdx;
                    while (src[nextPos] === " ") nextPos++;
                    const den = readBracedArg(src, nextPos);
                    i = den.nextIdx;
                    out += `<span class="em-frac"><span class="em-num">${latexToSafeHtml(num.arg)}</span><span class="em-den">${latexToSafeHtml(den.arg)}</span></span>`;
                } else if (cmd === "sqrt") {
                    if (src[i] === "[") {
                        const closeIdx = src.indexOf("]", i);
                        if (closeIdx !== -1) i = closeIdx + 1;
                    }
                    const rad = readBracedArg(src, i);
                    i = rad.nextIdx;
                    out += `<span class="em-sqrt">&radic;<span class="em-radicand">${latexToSafeHtml(rad.arg)}</span></span>`;
                } else if (cmd === "text" || cmd === "mathrm" || cmd === "mathbf" || cmd === "operatorname") {
                    const blk = readBracedArg(src, i);
                    i = blk.nextIdx;
                    const tag = cmd === "mathbf" ? "strong" : 'span class="em-math-op"';
                    const closeTag = cmd === "mathbf" ? "strong" : "span";
                    out += `<${tag}>${escapeHtml(blk.arg)}</${closeTag}>`;
                } else if (cmd === "sin" || cmd === "cos" || cmd === "tan" || cmd === "log" || cmd === "ln" || cmd === "lim" || cmd === "max" || cmd === "min" || cmd === "exp") {
                    out += `<span class="em-math-op">${cmd}</span>`;
                } else if (LATEX_SYMBOLS[cmd]) {
                    out += LATEX_SYMBOLS[cmd];
                } else if (cmd === "left" || cmd === "right") {
                    // skip sizing delimiter prefixes cleanly
                } else {
                    out += escapeHtml(cmd);
                }
            } else if (ch === "^" || ch === "_") {
                const tag = ch === "^" ? "sup" : "sub";
                i++;
                while (src[i] === " ") i++;
                const part = readBracedArg(src, i);
                i = part.nextIdx;
                out += `<${tag}>${latexToSafeHtml(part.arg)}</${tag}>`;
            } else if (ch === "{" || ch === "}") {
                i++;
            } else {
                out += escapeHtml(ch);
                i++;
            }
        }
        return out;
    }

    function formatInlineMarkdown(rawLine) {
        const placeholders = [];
        const stash = (htmlStr) => {
            const token = `\u0000EMTOK${placeholders.length}\u0000`;
            placeholders.push(htmlStr);
            return token;
        };

        let working = String(rawLine || "");
        working = working.replace(/`([^`]+)`/g, (_, codeTxt) => stash(`<code>${escapeHtml(codeTxt)}</code>`));
        working = working.replace(/\\\(([\s\S]*?)\\\)/g, (_, mathTxt) => stash(`<span class="em-math-inline">${latexToSafeHtml(mathTxt)}</span>`));
        working = working.replace(/(^|[^\\$])\$(?!\s)([^\n$]+?)(?<!\s)\$(?!\d)/g, (full, prefix, mathInner) => {
            if (/^\d+(?:[.,]\d+)?$/.test(mathInner.trim())) return full;
            return `${prefix}${stash(`<span class="em-math-inline">${latexToSafeHtml(mathInner)}</span>`)}`;
        });

        let escaped = escapeHtml(working)
            .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a class="md-link" href="$2" target="_blank" rel="noopener noreferrer">$1</a>')
            .replace(/\*\*\*([^*]+)\*\*\*/g, "<strong><em>$1</em></strong>")
            .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
            .replace(/\*([^*]+)\*/g, "<em>$1</em>")
            .replace(/~~([^~]+)~~/g, "<del>$1</del>");

        return escaped.replace(/\u0000EMTOK(\d+)\u0000/g, (_, idx) => placeholders[Number(idx)] || "");
    }

    const CODE_KEYWORDS = new Set([
        "def", "class", "return", "import", "from", "as", "if", "elif", "else", "for", "while", "break", "continue",
        "try", "except", "finally", "raise", "with", "yield", "lambda", "pass", "async", "await", "in", "is", "not",
        "and", "or", "function", "const", "let", "var", "export", "default", "new", "switch", "case", "throw", "catch",
        "typeof", "instanceof", "struct", "enum", "fn", "pub", "impl", "match", "mut", "SELECT", "FROM", "WHERE",
        "INSERT", "INTO", "VALUES", "UPDATE", "SET", "DELETE", "JOIN", "LEFT", "RIGHT", "ON", "GROUP", "BY", "ORDER",
        "LIMIT", "CREATE", "TABLE", "ALTER", "DROP", "select", "from", "where", "insert", "update", "delete", "join"
    ]);
    const CODE_LITERALS = new Set([
        "True", "False", "None", "true", "false", "null", "undefined", "NaN", "Infinity", "self", "this", "super",
        "print", "len", "range", "console", "window", "document", "Math", "Promise", "Array", "Object", "String", "Number"
    ]);
    const CODE_TOKEN_RE = /(\/\*[\s\S]*?\*\/|\/\/[^\n]*|#[^\n]*|--[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`|\b\d+(?:\.\d+)?\b|\b[A-Za-z_][A-Za-z0-9_]*\b(?=\s*\()|\b[A-Za-z_][A-Za-z0-9_]*\b)/g;

    function highlightCodeTokens(codeBody) {
        const src = String(codeBody || "");
        let out = "";
        let lastIdx = 0;
        CODE_TOKEN_RE.lastIndex = 0;
        let match;
        while ((match = CODE_TOKEN_RE.exec(src)) !== null) {
            if (match.index > lastIdx) {
                out += escapeHtml(src.slice(lastIdx, match.index));
            }
            const tok = match[0];
            const first = tok[0];
            let cls = "";
            if (first === "#" || tok.startsWith("//") || tok.startsWith("/*") || tok.startsWith("--")) {
                cls = "tok-com";
            } else if (first === '"' || first === "'" || first === "`") {
                cls = "tok-str";
            } else if (/^\d/.test(first)) {
                cls = "tok-num";
            } else if (CODE_KEYWORDS.has(tok)) {
                cls = "tok-kw";
            } else if (CODE_LITERALS.has(tok)) {
                cls = "tok-bool";
            } else {
                const after = src.slice(match.index + tok.length);
                if (/^\s*\(/.test(after)) {
                    cls = "tok-fn";
                }
            }
            out += cls ? `<span class="${cls}">${escapeHtml(tok)}</span>` : escapeHtml(tok);
            lastIdx = match.index + tok.length;
        }
        if (lastIdx < src.length) {
            out += escapeHtml(src.slice(lastIdx));
        }
        return out;
    }

    function splitMarkdownCodeSegments(text) {
        const segments = [];
        const fenceRe = /```([\s\S]*?)```/g;
        let lastIdx = 0;
        let match;
        while ((match = fenceRe.exec(text)) !== null) {
            if (match.index > lastIdx) {
                segments.push({ type: "text", value: text.slice(lastIdx, match.index) });
            }
            segments.push({ type: "code", value: match[1] });
            lastIdx = fenceRe.lastIndex;
        }
        const rem = text.slice(lastIdx);
        if (rem) {
            const openFence = rem.indexOf("```");
            if (openFence !== -1) {
                if (openFence > 0) {
                    segments.push({ type: "text", value: rem.slice(0, openFence) });
                }
                segments.push({ type: "code", value: rem.slice(openFence + 3), unclosed: true });
            } else {
                segments.push({ type: "text", value: rem });
            }
        }
        return segments;
    }

    function isTableDivider(line) {
        const clean = line.trim().replace(/^\|/, "").replace(/\|$/, "");
        const cells = clean.split("|").map((c) => c.trim());
        return cells.length > 0 && cells.every((c) => /^:?-{3,}:?$/.test(c));
    }

    function parseTableRow(line) {
        const clean = line.trim().replace(/^\|/, "").replace(/\|$/, "");
        return clean.split("|").map((c) => c.trim());
    }

    function renderAssistantMarkdown(container, rawText, isStreaming = false) {
        container.innerHTML = "";
        const text = String(rawText || "");
        const segments = splitMarkdownCodeSegments(text);

        for (const seg of segments) {
            if (!seg || !seg.value) continue;

            if (seg.type === "code") {
                const inner = seg.value;
                const nlIdx = inner.indexOf("\n");
                const lang = nlIdx !== -1 ? inner.slice(0, nlIdx).trim() : "code";
                const codeBody = nlIdx !== -1 ? inner.slice(nlIdx + 1) : inner;

                const wrap = document.createElement("div");
                wrap.className = "code-block-wrap";

                const head = document.createElement("div");
                head.className = "code-block-head";
                const langLabel = document.createElement("span");
                langLabel.textContent = lang || "code";

                const copyBtn = document.createElement("button");
                copyBtn.type = "button";
                copyBtn.className = "copy-code-btn";
                copyBtn.innerHTML = '<i class="fa-regular fa-copy"></i> Copy';
                copyBtn.addEventListener("click", async () => {
                    try {
                        await navigator.clipboard.writeText(codeBody);
                        copyBtn.innerHTML = '<i class="fa-solid fa-check"></i> Copied';
                        setTimeout(() => {
                            copyBtn.innerHTML = '<i class="fa-regular fa-copy"></i> Copy';
                        }, 1600);
                    } catch (e) {}
                });

                head.append(langLabel, copyBtn);
                const pre = document.createElement("pre");
                const code = document.createElement("code");
                code.innerHTML = highlightCodeTokens(codeBody);
                pre.appendChild(code);
                wrap.append(head, pre);
                container.appendChild(wrap);
                continue;
            }

            const lines = seg.value.split("\n");
            let listEl = null;
            let listTag = null;
            let paraLines = [];

            const flushParagraph = () => {
                if (!paraLines.length) return;
                const p = document.createElement("p");
                p.innerHTML = formatInlineMarkdown(paraLines.join("\n")).replace(/\n/g, "<br>");
                container.appendChild(p);
                paraLines = [];
            };

            const flushList = () => {
                if (listEl) {
                    container.appendChild(listEl);
                    listEl = null;
                    listTag = null;
                }
            };

            for (let i = 0; i < lines.length; i++) {
                const line = lines[i];
                const trimmed = line.trim();

                // Display Math block detection ($$...$$ or \[...\])
                if (trimmed.startsWith("$$") || trimmed.startsWith("\\[")) {
                    flushParagraph();
                    flushList();
                    const isBracket = trimmed.startsWith("\\[");
                    const closeDelim = isBracket ? "\\]" : "$$";
                    const openLen = 2;
                    let mathBody = "";
                    const sameLineClose = trimmed.indexOf(closeDelim, openLen);
                    if (sameLineClose !== -1) {
                        mathBody = trimmed.slice(openLen, sameLineClose);
                    } else {
                        const buf = [trimmed.slice(openLen)];
                        while (i + 1 < lines.length) {
                            i++;
                            const nxt = lines[i].trim();
                            const cIdx = nxt.indexOf(closeDelim);
                            if (cIdx !== -1) {
                                buf.push(nxt.slice(0, cIdx));
                                break;
                            }
                            buf.push(nxt);
                        }
                        mathBody = buf.join(" ");
                    }
                    const mb = document.createElement("div");
                    mb.className = "em-math-block";
                    mb.innerHTML = latexToSafeHtml(mathBody);
                    container.appendChild(mb);
                    continue;
                }

                // Markdown table detection
                if (trimmed.includes("|") && i + 1 < lines.length && isTableDivider(lines[i + 1])) {
                    flushParagraph();
                    flushList();

                    const headerCells = parseTableRow(trimmed);
                    const tableWrap = document.createElement("div");
                    tableWrap.className = "md-table-wrap";
                    const table = document.createElement("table");
                    const thead = document.createElement("thead");
                    const hrRow = document.createElement("tr");
                    for (const hc of headerCells) {
                        const th = document.createElement("th");
                        th.innerHTML = formatInlineMarkdown(hc);
                        hrRow.appendChild(th);
                    }
                    thead.appendChild(hrRow);
                    table.appendChild(thead);

                    const tbody = document.createElement("tbody");
                    i += 2;
                    while (i < lines.length && lines[i].trim().includes("|")) {
                        const rowCells = parseTableRow(lines[i]);
                        const tr = document.createElement("tr");
                        for (let c = 0; c < headerCells.length; c++) {
                            const td = document.createElement("td");
                            td.innerHTML = formatInlineMarkdown(rowCells[c] || "");
                            tr.appendChild(td);
                        }
                        tbody.appendChild(tr);
                        i++;
                    }
                    i--;
                    table.appendChild(tbody);
                    tableWrap.appendChild(table);
                    container.appendChild(tableWrap);
                    continue;
                }

                const headingMatch = trimmed.match(/^(#{1,4})\s+(.+)$/);
                const ulMatch = trimmed.match(/^[-*]\s+(.+)$/);
                const olMatch = trimmed.match(/^\d+\.\s+(.+)$/);
                const quoteMatch = trimmed.match(/^>\s?(.*)$/);

                if (!trimmed) {
                    flushParagraph();
                    flushList();
                } else if (/^([-*_])\1{2,}$/.test(trimmed)) {
                    flushParagraph();
                    flushList();
                    container.appendChild(document.createElement("hr"));
                } else if (headingMatch) {
                    flushParagraph();
                    flushList();
                    const hTag = headingMatch[1].length === 1 ? "h2" : headingMatch[1].length === 2 ? "h3" : "h4";
                    const h = document.createElement(hTag);
                    h.innerHTML = formatInlineMarkdown(headingMatch[2]);
                    container.appendChild(h);
                } else if (quoteMatch) {
                    flushParagraph();
                    flushList();
                    const quoteLines = [quoteMatch[1]];
                    while (i + 1 < lines.length) {
                        const nxt = lines[i + 1].trim().match(/^>\s?(.*)$/);
                        if (!nxt) break;
                        quoteLines.push(nxt[1]);
                        i++;
                    }
                    const bq = document.createElement("blockquote");
                    bq.innerHTML = formatInlineMarkdown(quoteLines.join("\n")).replace(/\n/g, "<br>");
                    container.appendChild(bq);
                } else if (ulMatch || olMatch) {
                    flushParagraph();
                    const wantedTag = ulMatch ? "ul" : "ol";
                    if (!listEl || listTag !== wantedTag) {
                        flushList();
                        listEl = document.createElement(wantedTag);
                        listTag = wantedTag;
                    }
                    const li = document.createElement("li");
                    li.innerHTML = formatInlineMarkdown((ulMatch || olMatch)[1]);
                    listEl.appendChild(li);
                } else {
                    flushList();
                    paraLines.push(line);
                }
            }
            flushParagraph();
            flushList();
        }

        if (isStreaming) {
            const caret = document.createElement("span");
            caret.className = "streaming-caret";
            caret.setAttribute("aria-hidden", "true");
            const lastBlock = container.lastElementChild;
            if (lastBlock && (lastBlock.tagName === "P" || lastBlock.tagName === "LI" || lastBlock.tagName === "BLOCKQUOTE")) {
                lastBlock.appendChild(caret);
            } else {
                container.appendChild(caret);
            }
        }
    }

    function buildAssistantActions(msg, msgIndex) {
        const bar = document.createElement("div");
        bar.className = "msg-actions";

        if (!msg.isError && msg.content) {
            const speakBtn = document.createElement("button");
            speakBtn.type = "button";
            speakBtn.className = "msg-action-btn speak-btn";
            speakBtn.innerHTML = '<i class="fa-solid fa-volume-high"></i><span>Listen</span>';
            speakBtn.addEventListener("click", () => {
                if (voiceController) {
                    voiceController.speakText(msg.content, { isError: false, triggerBtn: speakBtn, langHint: msg.lang });
                }
            });
            bar.appendChild(speakBtn);
        }

        const copyBtn = document.createElement("button");
        copyBtn.type = "button";
        copyBtn.className = "msg-action-btn";
        copyBtn.innerHTML = '<i class="fa-regular fa-copy"></i><span>Copy</span>';
        copyBtn.addEventListener("click", async () => {
            try {
                await navigator.clipboard.writeText(msg.content || "");
                copyBtn.innerHTML = '<i class="fa-solid fa-check"></i><span>Copied</span>';
                setTimeout(() => {
                    copyBtn.innerHTML = '<i class="fa-regular fa-copy"></i><span>Copy</span>';
                }, 1600);
            } catch (e) {}
        });
        bar.appendChild(copyBtn);

        if (msgIndex >= 1) {
            const regenBtn = document.createElement("button");
            regenBtn.type = "button";
            regenBtn.className = "msg-action-btn regen-btn";
            regenBtn.innerHTML = msg.isError
                ? '<i class="fa-solid fa-rotate-right"></i><span>Retry</span>'
                : '<i class="fa-solid fa-rotate-right"></i><span>Regenerate</span>';
            regenBtn.disabled = state.isGenerating;
            regenBtn.addEventListener("click", () => regenerateFromIndex(msgIndex));
            bar.appendChild(regenBtn);
        }

        if (!msg.isError && msg.content && window.location.protocol !== "file:" && state.authenticated) {
            const upBtn = document.createElement("button");
            upBtn.type = "button";
            upBtn.className = `msg-action-btn msg-feedback-btn${msg.feedback === "up" ? " active-up" : ""}`;
            upBtn.title = "Helpful response";
            upBtn.innerHTML = '<i class="fa-regular fa-thumbs-up"></i>';

            const downBtn = document.createElement("button");
            downBtn.type = "button";
            downBtn.className = `msg-action-btn msg-feedback-btn${msg.feedback === "down" ? " active-down" : ""}`;
            downBtn.title = "Needs improvement";
            downBtn.innerHTML = '<i class="fa-regular fa-thumbs-down"></i>';

            const submitFeedback = async (desired) => {
                const thread = getActiveThread();
                if (!thread) return;
                const nextFb = msg.feedback === desired ? "" : desired;
                msg.feedback = nextFb;
                upBtn.classList.toggle("active-up", nextFb === "up");
                downBtn.classList.toggle("active-down", nextFb === "down");
                saveUserThreads();
                try {
                    await fetch(`${getApiBase()}/api/conversations/${encodeURIComponent(thread.id)}/messages/feedback`, {
                        method: "POST",
                        headers: { "Content-Type": "application/json", "Accept": "application/json" },
                        credentials: "include",
                        body: JSON.stringify({
                            messageId: msg.id || null,
                            messageIndex: msgIndex >= 0 ? msgIndex : null,
                            feedback: nextFb
                        })
                    });
                } catch (e) {}
            };

            upBtn.addEventListener("click", () => submitFeedback("up"));
            downBtn.addEventListener("click", () => submitFeedback("down"));
            bar.append(upBtn, downBtn);
        }

        return bar;
    }

    function buildUsedMemoriesBar(usedMemories) {
        const wrap = document.createElement("div");
        wrap.className = "msg-memory-used";
        const pill = document.createElement("button");
        pill.type = "button";
        pill.className = "memory-used-pill";
        const labels = usedMemories.map((m) => m.categoryLabel || "Memory").join(", ");
        pill.innerHTML = `<i class="fa-solid fa-brain"></i><span>Personalized using: ${escapeHtml(labels)}</span>`;
        pill.title = usedMemories.map((m) => m.content).join(" | ");
        pill.addEventListener("click", () => openSettingsModal("memory"));
        wrap.appendChild(pill);
        return wrap;
    }

    function buildMemorySuggestBar(suggested) {
        const card = document.createElement("div");
        card.className = "memory-suggest-card";

        const left = document.createElement("div");
        left.className = "memory-suggest-left";
        left.innerHTML = `<i class="fa-regular fa-bookmark"></i><span>Save <strong>${escapeHtml(suggested.categoryLabel || "Memory")}</strong>? &ldquo;${escapeHtml(suggested.content)}&rdquo;</span>`;

        const actions = document.createElement("div");
        actions.className = "memory-suggest-actions";

        const saveBtn = document.createElement("button");
        saveBtn.type = "button";
        saveBtn.className = "memory-suggest-btn save";
        saveBtn.textContent = "Save Memory";

        const dismissBtn = document.createElement("button");
        dismissBtn.type = "button";
        dismissBtn.className = "memory-suggest-btn";
        dismissBtn.textContent = "Dismiss";

        saveBtn.addEventListener("click", async () => {
            saveBtn.disabled = true;
            saveBtn.textContent = "Saving...";
            const saved = await saveApprovedMemory(suggested.content, suggested.category);
            if (saved) {
                left.innerHTML = `<i class="fa-solid fa-check"></i><span>Saved to EchoMind Memory: &ldquo;${escapeHtml(saved.content)}&rdquo;</span>`;
                actions.innerHTML = "";
            } else {
                saveBtn.disabled = false;
                saveBtn.textContent = "Retry Save";
            }
        });

        dismissBtn.addEventListener("click", () => card.remove());

        actions.append(saveBtn, dismissBtn);
        card.append(left, actions);
        return card;
    }

    function buildSourcesBar(sources) {
        const sourcesBar = document.createElement("div");
        sourcesBar.className = "msg-sources";
        for (const src of sources) {
            const pill = document.createElement("span");
            pill.className = "source-pill";
            pill.title = src.snippet || "";
            const sec = src.heading && src.heading !== "Document Content" ? ` • ${src.heading}` : "";
            const icon = document.createElement("i");
            icon.className = "fa-regular fa-file-lines";
            const txt = document.createElement("span");
            txt.textContent = `${src.filename} (Page ${src.pageNumber}${sec})`;
            pill.append(icon, txt);
            sourcesBar.appendChild(pill);
        }
        return sourcesBar;
    }

    function startInlineUserEdit(wrap, bubble, msg, msgIndex) {
        if (state.isGenerating || msgIndex < 0) return;
        const editBox = document.createElement("div");
        editBox.className = "user-edit-box";

        const ta = document.createElement("textarea");
        ta.className = "user-edit-textarea";
        ta.value = msg.content || "";
        ta.setAttribute("aria-label", "Edit your message");

        const actRow = document.createElement("div");
        actRow.className = "user-edit-actions";

        const cancelBtn = document.createElement("button");
        cancelBtn.type = "button";
        cancelBtn.className = "secondary-btn";
        cancelBtn.textContent = "Cancel";

        const saveBtn = document.createElement("button");
        saveBtn.type = "button";
        saveBtn.className = "primary-btn";
        saveBtn.textContent = "Save & Send";

        actRow.append(cancelBtn, saveBtn);
        editBox.append(ta, actRow);

        const actionsBar = wrap.querySelector(".user-msg-actions");
        if (actionsBar) actionsBar.hidden = true;
        bubble.replaceWith(editBox);
        ta.focus();
        ta.setSelectionRange(ta.value.length, ta.value.length);

        const cancelEdit = () => {
            editBox.replaceWith(bubble);
            if (actionsBar) actionsBar.hidden = false;
        };

        const submitEdit = () => {
            const nextText = ta.value.trim();
            if (!nextText) return;
            editAndResendFromIndex(msgIndex, nextText);
        };

        cancelBtn.addEventListener("click", cancelEdit);
        saveBtn.addEventListener("click", submitEdit);
        ta.addEventListener("keydown", (e) => {
            if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                submitEdit();
            } else if (e.key === "Escape") {
                e.preventDefault();
                cancelEdit();
            }
        });
    }

    function buildGeneratedFileCard(fileMeta) {
        if (!fileMeta || !fileMeta.downloadUrl) return null;
        const fmt = String(fileMeta.fileType || fileMeta.format || "file").toLowerCase();
        const isPpt = fmt === "pptx";
        const isPdf = fmt === "pdf";
        const isXlsx = fmt === "xlsx";

        const card = document.createElement("div");
        card.className = `generated-file-card file-${fmt}`;

        const head = document.createElement("div");
        head.className = "gen-file-head";

        const iconBox = document.createElement("div");
        iconBox.className = "gen-file-icon";
        iconBox.innerHTML = isPpt
            ? '<i class="fa-solid fa-file-powerpoint"></i>'
            : (isPdf
                ? '<i class="fa-solid fa-file-pdf"></i>'
                : (isXlsx ? '<i class="fa-solid fa-file-excel"></i>' : '<i class="fa-solid fa-file-word"></i>'));

        const titleWrap = document.createElement("div");
        titleWrap.className = "gen-file-title-wrap";
        const heading = document.createElement("div");
        heading.className = "gen-file-heading";
        heading.textContent = isPpt
            ? "PowerPoint Created Successfully"
            : (isPdf
                ? "PDF Created Successfully"
                : (isXlsx ? "Excel Workbook Created Successfully" : "Word Document Created Successfully"));

        const fileLine = document.createElement("div");
        fileLine.className = "gen-file-name";
        fileLine.textContent = (isPdf || isXlsx)
            ? `Filename: ${fileMeta.filename || `EchoMind_Output.${fmt}`}`
            : `File: ${fileMeta.filename || "EchoMind_Output"}`;
        titleWrap.append(heading, fileLine);
        if ((isPdf || isXlsx) && (fileMeta.subject || fileMeta.title)) {
            const subjLine = document.createElement("div");
            subjLine.className = "gen-file-name";
            subjLine.textContent = `Subject: ${fileMeta.subject || fileMeta.title}`;
            titleWrap.appendChild(subjLine);
        }
        head.append(iconBox, titleWrap);

        const metaRow = document.createElement("div");
        metaRow.className = "gen-file-meta";
        const specs = [];
        if (isPpt && fileMeta.slideCount) specs.push(`Slides: ${fileMeta.slideCount}`);
        if (isPdf && fileMeta.pageCount) specs.push(`Pages: ${fileMeta.pageCount}`);
        if (isXlsx && (fileMeta.sheetCount || fileMeta.pageCount)) specs.push(`Sheets: ${fileMeta.sheetCount || fileMeta.pageCount}`);
        if (isPdf && fileMeta.academicLevel) specs.push(`Level: ${fileMeta.academicLevel}`);
        specs.push(`Format: ${String(fileMeta.format || fmt.toUpperCase())}`);
        if (fileMeta.fileSize) specs.push(`Size: ${formatFileSize(fileMeta.fileSize)}`);
        for (const spText of specs) {
            const chip = document.createElement("span");
            chip.className = "gen-file-chip";
            chip.textContent = spText;
            metaRow.appendChild(chip);
        }

        const actions = document.createElement("div");
        actions.className = "gen-file-actions";
        const base = getApiBase();
        const rawUrl = String(fileMeta.downloadUrl);
        const fullUrl = rawUrl.startsWith("http") ? rawUrl : `${base}${rawUrl}`;

        const dlLink = document.createElement("a");
        dlLink.className = "gen-file-download-btn";
        dlLink.href = fullUrl;
        dlLink.setAttribute("download", fileMeta.filename || `echomind.${fmt}`);
        const btnLabel = isPpt ? "Download PowerPoint" : (isPdf ? "Download PDF" : (isXlsx ? "Download Excel" : "Download DOCX"));
        dlLink.innerHTML = `<i class="fa-solid fa-download"></i><span>${btnLabel}</span>`;

        actions.appendChild(dlLink);
        card.append(head, metaRow, actions);
        return card;
    }

    function buildGeneratedImagesBar(images) {
        if (!Array.isArray(images) || !images.length) return null;
        const wrap = document.createElement("div");
        wrap.className = "lab-actions-grid";
        wrap.style.marginTop = "10px";
        const base = getApiBase();
        for (const im of images) {
            if (!im || !im.url) continue;
            const card = document.createElement("div");
            card.className = "generated-file-card";
            card.style.padding = "10px";
            const imgWrap = document.createElement("div");
            imgWrap.className = "lab-chart-wrap";
            const imgEl = document.createElement("img");
            imgEl.src = im.url.startsWith("http") ? im.url : `${base}${im.url}`;
            imgEl.alt = im.prompt || "Generated local image";
            imgWrap.appendChild(imgEl);

            const dl = document.createElement("a");
            dl.className = "gen-file-download-btn";
            dl.href = imgEl.src;
            dl.setAttribute("download", im.filename || "echomind_image.png");
            dl.innerHTML = '<i class="fa-solid fa-download"></i><span>Save PNG</span>';
            card.append(imgWrap, dl);
            wrap.appendChild(card);
        }
        return wrap.childElementCount ? wrap : null;
    }

    function createMessageRow(msg, msgIndex = -1) {
        const row = document.createElement("div");
        row.className = `msg-row ${msg.role === "user" ? "user" : "assistant"}`;

        if (msg.role === "user") {
            const wrap = document.createElement("div");
            wrap.className = "user-msg-wrap";

            const bubble = document.createElement("div");
            bubble.className = "msg-bubble user";
            bubble.textContent = msg.content;

            const actions = document.createElement("div");
            actions.className = "user-msg-actions";

            const copyBtn = document.createElement("button");
            copyBtn.type = "button";
            copyBtn.className = "msg-action-btn";
            copyBtn.title = "Copy message";
            copyBtn.innerHTML = '<i class="fa-regular fa-copy"></i><span>Copy</span>';
            copyBtn.addEventListener("click", async () => {
                try {
                    await navigator.clipboard.writeText(msg.content || "");
                    copyBtn.innerHTML = '<i class="fa-solid fa-check"></i><span>Copied</span>';
                    setTimeout(() => {
                        copyBtn.innerHTML = '<i class="fa-regular fa-copy"></i><span>Copy</span>';
                    }, 1500);
                } catch (e) {}
            });
            actions.appendChild(copyBtn);

            if (msgIndex >= 0) {
                const editBtn = document.createElement("button");
                editBtn.type = "button";
                editBtn.className = "msg-action-btn user-edit-btn";
                editBtn.title = "Edit and resend message";
                editBtn.innerHTML = '<i class="fa-regular fa-pen-to-square"></i><span>Edit</span>';
                editBtn.disabled = state.isGenerating;
                editBtn.addEventListener("click", () => startInlineUserEdit(wrap, bubble, msg, msgIndex));
                actions.appendChild(editBtn);
            }

            wrap.append(bubble, actions);
            row.appendChild(wrap);
            return { row, bodyEl: bubble, wrapEl: wrap };
        }

        const avatar = document.createElement("div");
        avatar.className = "assistant-avatar";
        avatar.setAttribute("aria-hidden", "true");
        avatar.innerHTML = '<i class="fa-solid fa-brain"></i>';

        const wrap = document.createElement("div");
        wrap.className = "assistant-wrap";

        const content = document.createElement("div");
        content.className = `msg-content assistant${msg.isError ? " error-msg" : ""}`;
        if (msg.typing) {
            const activeModeLbl = ({
                smart_chat: "Thinking locally...",
                deep_think: "Reasoning in Deep Think...",
                study: "Preparing study explanation...",
                coding: "Writing code locally...",
                emotional: "Listening & thinking with care...",
                document: "Searching local documents..."
            })[state.settings.chatMode || "smart_chat"] || "Thinking locally...";
            content.innerHTML = `<div class="typing-dots" aria-label="EchoMind is thinking"><span></span><span></span><span></span><small class="typing-label">${escapeHtml(activeModeLbl)}</small></div>`;
        } else {
            renderAssistantMarkdown(content, msg.content);
        }

        wrap.appendChild(content);
        if (!msg.typing) {
            if (!msg.isError && msg.generatedFile) {
                const fileCard = buildGeneratedFileCard(msg.generatedFile);
                if (fileCard) wrap.appendChild(fileCard);
            }
            if (!msg.isError && Array.isArray(msg.generatedImages) && msg.generatedImages.length > 0) {
                const imgBar = buildGeneratedImagesBar(msg.generatedImages);
                if (imgBar) wrap.appendChild(imgBar);
            }
            if (!msg.isError && Array.isArray(msg.usedMemories) && msg.usedMemories.length > 0) {
                wrap.appendChild(buildUsedMemoriesBar(msg.usedMemories));
            }
            if (!msg.isError && Array.isArray(msg.sources) && msg.sources.length > 0) {
                wrap.appendChild(buildSourcesBar(msg.sources));
            }
            wrap.appendChild(buildAssistantActions(msg, msgIndex));
        }

        row.append(avatar, wrap);
        return { row, bodyEl: content, wrapEl: wrap };
    }

    function isNearChatBottom() {
        return chatScroll.scrollHeight - chatScroll.scrollTop - chatScroll.clientHeight < 120;
    }

    function updateScrollBottomBtn() {
        if (!scrollBottomBtn) return;
        const hasConv = document.body.classList.contains("has-conversation");
        const shouldShow = hasConv && chatScroll.scrollHeight > chatScroll.clientHeight + 80 && !isNearChatBottom();
        scrollBottomBtn.hidden = !shouldShow;
    }

    function scrollToBottom(smooth = false) {
        if (smooth && typeof chatScroll.scrollTo === "function") {
            chatScroll.scrollTo({ top: chatScroll.scrollHeight, behavior: "smooth" });
        } else {
            chatScroll.scrollTop = chatScroll.scrollHeight;
        }
        updateScrollBottomBtn();
    }

    function scrollToBottomIfNearBottom() {
        if (isNearChatBottom()) {
            chatScroll.scrollTop = chatScroll.scrollHeight;
        }
        updateScrollBottomBtn();
    }

    if (chatScroll) {
        chatScroll.addEventListener("scroll", updateScrollBottomBtn, { passive: true });
    }
    if (scrollBottomBtn) {
        scrollBottomBtn.addEventListener("click", () => scrollToBottom(true));
    }

    function syncConversationModeClass(hasMsgs) {
        document.body.classList.toggle("has-conversation", hasMsgs);
        if (window.EchoMindChatScene && typeof window.EchoMindChatScene.setHasConversation === "function") {
            window.EchoMindChatScene.setHasConversation(hasMsgs);
        }
        updateScrollBottomBtn();
    }

    function renderMessages() {
        updateWelcomeCopy();
        const thread = getActiveThread();
        messagesContainer.innerHTML = "";

        if (!thread || thread.messages.length === 0) {
            syncConversationModeClass(false);
            return;
        }

        if (thread.showSummary || thread.summaryLoading || thread.summaryError) {
            const sumCard = document.createElement("div");
            sumCard.className = "thread-summary-card";

            const sHead = document.createElement("div");
            sHead.className = "thread-summary-head";
            sHead.innerHTML = '<span><i class="fa-solid fa-align-left"></i> Conversation Summary</span>';

            const sBtns = document.createElement("div");
            sBtns.className = "thread-summary-actions";
            const refreshBtn = document.createElement("button");
            refreshBtn.type = "button";
            refreshBtn.className = "thread-summary-btn";
            refreshBtn.textContent = thread.summaryLoading ? "Summarizing..." : "Refresh";
            refreshBtn.disabled = Boolean(thread.summaryLoading);
            refreshBtn.addEventListener("click", () => summarizeConversation(thread, true));

            const closeSumBtn = document.createElement("button");
            closeSumBtn.type = "button";
            closeSumBtn.className = "thread-summary-btn";
            closeSumBtn.textContent = "Hide";
            closeSumBtn.addEventListener("click", () => {
                thread.showSummary = false;
                thread.summaryError = "";
                renderMessages();
            });
            sBtns.append(refreshBtn, closeSumBtn);
            sHead.appendChild(sBtns);
            sumCard.appendChild(sHead);

            const sBody = document.createElement("div");
            if (thread.summaryLoading) {
                sBody.textContent = "Generating concise summary via local Ollama...";
            } else if (thread.summaryError) {
                sBody.textContent = thread.summaryError;
            } else {
                renderAssistantMarkdown(sBody, thread.summary || "");
            }
            sumCard.appendChild(sBody);
            messagesContainer.appendChild(sumCard);
        }

        syncConversationModeClass(true);
        thread.messages.forEach((msg, idx) => {
            const { row } = createMessageRow(msg, idx);
            messagesContainer.appendChild(row);
        });
        scrollToBottom();
    }

    async function editAndResendFromIndex(userIdx, updatedText) {
        if (state.isGenerating) return;
        const thread = getActiveThread();
        if (!thread || userIdx < 0 || userIdx >= thread.messages.length) return;
        const cleanText = String(updatedText || "").trim();
        if (!cleanText) return;

        const truncateCount = thread.messages.slice(0, userIdx).filter((m) => !m.isError && !m.unsaved).length;
        thread.messages = thread.messages.slice(0, userIdx);
        saveUserThreads();
        renderMessages();
        await sendPrompt(cleanText, truncateCount);
    }

    async function regenerateFromIndex(assistantIndex) {
        if (state.isGenerating) return;
        const thread = getActiveThread();
        if (!thread || assistantIndex < 1) return;

        // Trim back to the user turn immediately before this response and re-query backend
        let userIdx = assistantIndex - 1;
        while (userIdx >= 0 && thread.messages[userIdx].role !== "user") {
            userIdx--;
        }
        if (userIdx < 0) return;

        const promptText = thread.messages[userIdx].content;
        const truncateCount = thread.messages.slice(0, userIdx).filter((m) => !m.isError && !m.unsaved).length;
        thread.messages = thread.messages.slice(0, userIdx);
        saveUserThreads();
        renderMessages();
        await sendPrompt(promptText, truncateCount);
    }

    function clearAttachment() {
        state.attachedFile = null;
        if (fileAttachInput) fileAttachInput.value = "";
        if (attachmentPreview) attachmentPreview.hidden = true;
        if (attachmentName) attachmentName.textContent = "";
        updateSendButtonDisabled();
        syncComposerSpacing();
    }

    if (attachBtn && fileAttachInput) {
        attachBtn.addEventListener("click", () => fileAttachInput.click());
        fileAttachInput.addEventListener("change", () => {
            const picked = Array.from(fileAttachInput.files || []);
            fileAttachInput.value = "";
            if (!picked.length) return;
            handlePickedFiles(picked);
        });
    }

    function handlePickedFiles(pickedFiles) {
        if (window.location.protocol !== "file:" && state.authenticated && state.settings.mode !== "ollama") {
            for (const f of pickedFiles) {
                uploadSingleFileToBackend(f);
            }
            return;
        }

        const first = pickedFiles[0];
        if (!first) return;
        if (/\.(pdf|docx|xlsx|png|jpe?g|webp|bmp)$/i.test(first.name)) {
            const tempId = `err_${Date.now()}`;
            state.uploadTasks.push({
                tempId,
                filename: first.name,
                progress: 0,
                statusText: "",
                error: "Document/image indexing requires signing in with the Python FastAPI backend active."
            });
            renderDocumentTray();
            return;
        }

        const reader = new FileReader();
        reader.onload = () => {
            const raw = typeof reader.result === "string" ? reader.result : "";
            const clipped = raw.slice(0, 24000);
            state.attachedFile = { name: first.name, content: clipped };
            if (attachmentName) {
                const kb = Math.max(0.1, first.size / 1024).toFixed(1);
                attachmentName.textContent = `${first.name} (${kb} KB)`;
            }
            if (attachmentPreview) attachmentPreview.hidden = false;
            updateSendButtonDisabled();
            syncComposerSpacing();
            chatInput.focus();
        };
        reader.readAsText(first);
    }

    if (composerDock) {
        ["dragenter", "dragover"].forEach((evt) => {
            composerDock.addEventListener(evt, (e) => {
                e.preventDefault();
                document.body.classList.add("drag-over-file");
            });
        });
        ["dragleave", "drop"].forEach((evt) => {
            composerDock.addEventListener(evt, (e) => {
                e.preventDefault();
                document.body.classList.remove("drag-over-file");
            });
        });
        composerDock.addEventListener("drop", (e) => {
            const dropped = e.dataTransfer && Array.from(e.dataTransfer.files || []);
            if (dropped && dropped.length) handlePickedFiles(dropped);
        });
    }

    document.querySelectorAll(".doc-chip-btn").forEach((chip) => {
        chip.addEventListener("click", () => {
            const prompt = chip.getAttribute("data-doc-prompt");
            if (!prompt) return;
            chatInput.value = prompt;
            autoResizeInput();
            chatInput.focus();
            chatForm.requestSubmit();
        });
    });
    if (attachmentRemoveBtn) attachmentRemoveBtn.addEventListener("click", clearAttachment);

    async function readNdjsonStream(res, onEvent) {
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";
        while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split("\n");
            buffer = lines.pop() || "";
            for (const line of lines) {
                const clean = line.trim();
                if (!clean) continue;
                try {
                    await onEvent(JSON.parse(clean));
                } catch (parseErr) {
                    if (parseErr && parseErr.isStreamError) throw parseErr;
                }
            }
        }
        const rem = buffer.trim();
        if (rem) {
            try {
                await onEvent(JSON.parse(rem));
            } catch (parseErr) {
                if (parseErr && parseErr.isStreamError) throw parseErr;
            }
        }
    }

    // Real AI Backend Execution (Python FastAPI /api/chat or Local Ollama /api/chat)
    async function sendPrompt(promptText, truncateCount = null) {
        let text = promptText.trim();
        if (state.attachedFile) {
            const fileHeader = `[Attached File: ${state.attachedFile.name}]\n\`\`\`\n${state.attachedFile.content}\n\`\`\``;
            text = text ? `${text}\n\n${fileHeader}` : fileHeader;
            clearAttachment();
        }
        if (!text || state.isGenerating) return;

        let thread = getActiveThread();
        if (!thread) {
            const newId = state.pendingNewThreadId || createUniqueConversationId();
            state.pendingNewThreadId = null;
            thread = {
                id: newId,
                title: generateThreadTitle(text),
                updatedAt: Date.now(),
                messages: []
            };
            state.threads.unshift(thread);
            state.activeThreadId = thread.id;
            saveActiveThreadId(thread.id);
        }

        const userMsgEntry = { role: "user", content: text, timestamp: Date.now() };
        const userMsgIndex = thread.messages.length;
        thread.messages.push(userMsgEntry);
        thread.updatedAt = Date.now();
        saveUserThreads();
        renderSidebarThreads();

        syncConversationModeClass(true);
        messagesContainer.appendChild(createMessageRow(userMsgEntry, userMsgIndex).row);
        const typingEntry = createMessageRow({ role: "assistant", typing: true });
        messagesContainer.appendChild(typingEntry.row);
        scrollToBottom();

        chatInput.value = "";
        autoResizeInput();
        setGenerating(true);

        const apiBase = getApiBase();
        state.abortController = new AbortController();
        let assistantText = "";

        try {
            const historyMessages = [];
            if (state.settings.systemPrompt && state.settings.systemPrompt.trim()) {
                historyMessages.push({ role: "system", content: state.settings.systemPrompt.trim() });
            }
            for (const m of thread.messages) {
                if (!m.isError && !m.unsaved && m.content && String(m.content).trim()) {
                    historyMessages.push({ role: m.role, content: String(m.content) });
                }
            }

            let responseSources = [];
            let responseLang = state.settings.preferredLang || "auto";
            let usedMemories = [];
            let suggestedMemory = null;
            let generatedFile = null;
            let generatedImages = null;
            let assistantMessageId = null;
            let responseChatModeLabel = "";
            let responseToolUsed = "";
            let responseModelWarning = "";
            let responseTruncated = false;

            const looksLikeFileGenPrompt = (txt) => {
                const hasFmt = /\b(?:power\s*point|pptx|ppt|slide\s*deck|presentation|slides?|pdf|excel|xlsx|xls|spread\s*sheet|workbook|word\s*(?:doc(?:ument)?|file|report)?|docx|notes|study\s+notes|engineering\s+notes|lecture\s+notes|revision\s+notes|exam\s+notes|unit\s+notes|study\s+guide|study\s+material|image|picture|photo|illustration|artwork|wallpaper|logo)\b/i.test(txt);
                const hasAct = /\b(?:create|make|generate|build|prepare|export|convert|turn|draft|write|produce|give\s+me|download|draw|render|paint)\b/i.test(txt);
                return hasFmt && hasAct;
            };

            const sendViaFastApiBackend = async (backendBase) => {
                if (window.location.protocol === "file:") {
                    throw new Error("Chat backend requires your Python FastAPI server (cannot run via file://). Serve the project with your backend active.");
                }

                const res = await fetch(`${backendBase}/api/chat`, {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        "Accept": "application/x-ndjson, application/json"
                    },
                    credentials: "include",
                    body: JSON.stringify({
                        conversationId: thread.id,
                        message: text,
                        messages: historyMessages,
                        model: state.settings.model || null,
                        chatMode: state.settings.chatMode || "smart_chat",
                        language: state.settings.preferredLang || "auto",
                        documentIds: state.selectedDocIds.size > 0 ? Array.from(state.selectedDocIds) : [],
                        projectId: workspaceController ? workspaceController.getActiveProjectId() : (thread.projectId || ""),
                        assistantId: workspaceController ? workspaceController.getActiveAssistantId() : (thread.assistantId || ""),
                        truncateCount: typeof truncateCount === "number" ? truncateCount : null,
                        stream: true
                    }),
                    signal: state.abortController.signal
                });

                if (res.status === 401) {
                    window.location.href = "login.html";
                    return false;
                }

                const ct = res.headers.get("content-type") || "";
                if (ct.includes("application/x-ndjson") && res.body && typeof res.body.getReader === "function") {
                    let gotDone = false;
                    await readNdjsonStream(res, (ev) => {
                        if (!ev || typeof ev !== "object") return;
                        if (ev.type === "error") {
                            const errObj = new Error(ev.error || "Local AI generation error.");
                            errObj.isStreamError = true;
                            throw errObj;
                        }
                        if (ev.type === "meta") {
                            // Server confirmed processing started (do NOT animate before this point)
                            if (window.EchoMindChatScene && typeof window.EchoMindChatScene.setState === "function") {
                                window.EchoMindChatScene.setState("thinking");
                            }
                            if (voiceController) {
                                voiceController.setThinking(true);
                            }
                            if (ev.model && !state.settings.model) {
                                state.reportedModel = String(ev.model);
                                updateModelBadge();
                            }
                            if (ev.conversationId && thread.id !== ev.conversationId) {
                                thread.id = ev.conversationId;
                                state.activeThreadId = ev.conversationId;
                                saveActiveThreadId(ev.conversationId);
                            }
                            if (ev.language) responseLang = ev.language;
                            if (ev.chatModeLabel) {
                                responseChatModeLabel = String(ev.chatModeLabel);
                                const lblEl = typingEntry.bodyEl.querySelector(".typing-label");
                                if (lblEl) lblEl.textContent = `${responseChatModeLabel} • Generating locally...`;
                            }
                            if (ev.toolUsed) responseToolUsed = String(ev.toolUsed);
                            if (ev.modelWarning) responseModelWarning = String(ev.modelWarning);
                            if (Array.isArray(ev.sources)) responseSources = ev.sources;
                            if (Array.isArray(ev.usedMemories)) usedMemories = ev.usedMemories;
                        } else if (ev.type === "delta" && ev.delta) {
                            assistantText += ev.delta;
                            if (window.EchoMindChatScene && typeof window.EchoMindChatScene.pulseToken === "function") {
                                window.EchoMindChatScene.pulseToken();
                            }
                            renderAssistantMarkdown(typingEntry.bodyEl, assistantText, true);
                            scrollToBottomIfNearBottom();
                        } else if (ev.type === "done") {
                            gotDone = true;
                            if (ev.model && !state.settings.model) {
                                state.reportedModel = String(ev.model);
                                updateModelBadge();
                            }
                            if (ev.conversationId && thread.id !== ev.conversationId) {
                                thread.id = ev.conversationId;
                                state.activeThreadId = ev.conversationId;
                                saveActiveThreadId(ev.conversationId);
                            }
                            if (ev.title) thread.title = ev.title;
                            if (typeof ev.projectId === "string") thread.projectId = ev.projectId;
                            if (typeof ev.assistantId === "string") thread.assistantId = ev.assistantId;
                            if (ev.reply) assistantText = ev.reply;
                            if (ev.updatedAt) thread.updatedAt = ev.updatedAt;
                            if (ev.language) responseLang = ev.language;
                            if (ev.chatModeLabel) {
                                responseChatModeLabel = String(ev.chatModeLabel);
                                const lblEl = typingEntry.bodyEl.querySelector(".typing-label");
                                if (lblEl) lblEl.textContent = `${responseChatModeLabel} • Generating locally...`;
                            }
                            if (ev.toolUsed) responseToolUsed = String(ev.toolUsed);
                            if (ev.modelWarning) responseModelWarning = String(ev.modelWarning);
                            if (Array.isArray(ev.sources)) responseSources = ev.sources;
                            if (Array.isArray(ev.usedMemories)) usedMemories = ev.usedMemories;
                            if (ev.suggestedMemory && ev.suggestedMemory.content) suggestedMemory = ev.suggestedMemory;
                            if (ev.generatedFile && ev.generatedFile.downloadUrl) generatedFile = ev.generatedFile;
                            if (Array.isArray(ev.generatedImages)) generatedImages = ev.generatedImages;
                            if (ev.assistantMessageId) assistantMessageId = ev.assistantMessageId;
                            if (ev.chatModeLabel) responseChatModeLabel = String(ev.chatModeLabel);
                            if (ev.toolUsed) responseToolUsed = String(ev.toolUsed);
                            if (ev.modelWarning) responseModelWarning = String(ev.modelWarning);
                            if (ev.truncated) responseTruncated = true;
                        }
                    });
                    if (!gotDone) {
                        throw new Error("Stream ended before the AI model finished generating the response.");
                    }
                    return true;
                }

                if (!ct.includes("application/json")) {
                    throw new Error(`FastAPI chat endpoint (/api/chat) is not connected or returned HTTP ${res.status}. Configure your backend in Settings.`);
                }

                const data = await res.json();
                if (!res.ok || data.ok === false || data.success === false) {
                    throw new Error(data.error || data.message || `Chat request failed (HTTP ${res.status}).`);
                }

                // Non-streaming reply received: briefly trigger full electricity pulse while rendering
                if (window.EchoMindChatScene && typeof window.EchoMindChatScene.pulseToken === "function") {
                    window.EchoMindChatScene.pulseToken();
                }

                if (data.model && !state.settings.model) {
                    state.reportedModel = String(data.model);
                    updateModelBadge();
                }

                if (data.conversationId && thread.id !== data.conversationId) {
                    thread.id = data.conversationId;
                    state.activeThreadId = data.conversationId;
                    saveActiveThreadId(data.conversationId);
                }
                if (data.title) {
                    thread.title = data.title;
                }
                if (typeof data.projectId === "string") thread.projectId = data.projectId;
                if (typeof data.assistantId === "string") thread.assistantId = data.assistantId;
                assistantText = data.reply || data.response || data.content || (data.message && data.message.content) || data.message || "";
                if (data.updatedAt) thread.updatedAt = data.updatedAt;
                if (data.language) responseLang = data.language;
                if (Array.isArray(data.sources)) responseSources = data.sources;
                if (Array.isArray(data.usedMemories)) usedMemories = data.usedMemories;
                if (data.suggestedMemory && data.suggestedMemory.content) suggestedMemory = data.suggestedMemory;
                if (data.generatedFile && data.generatedFile.downloadUrl) generatedFile = data.generatedFile;
                if (Array.isArray(data.generatedImages)) generatedImages = data.generatedImages;
                if (data.assistantMessageId) assistantMessageId = data.assistantMessageId;
                if (data.chatModeLabel) responseChatModeLabel = String(data.chatModeLabel);
                if (data.toolUsed) responseToolUsed = String(data.toolUsed);
                if (data.modelWarning) responseModelWarning = String(data.modelWarning);
                if (data.truncated) responseTruncated = true;
                return true;
            };

            const forceBackendForFiles = looksLikeFileGenPrompt(text) && window.location.protocol !== "file:" && state.authenticated;

            if (state.settings.mode === "ollama" && !forceBackendForFiles) {
                const ollamaBase = getDirectOllamaBase();
                if ((state.offlineMode || !navigator.onLine) && !isLoopbackUrl(ollamaBase)) {
                    throw new Error("Offline Mode blocks non-local endpoints. Set Backend/Ollama URL to http://127.0.0.1:11434 or blank.");
                }
                const prefLang = state.settings.preferredLang || "auto";
                const nowStr = new Date().toLocaleString([], {
                    weekday: "long",
                    year: "numeric",
                    month: "long",
                    day: "numeric",
                    hour: "numeric",
                    minute: "2-digit",
                    timeZoneName: "short"
                });
                const sysParts = [
                    "You are EchoMind AI, a helpful local offline assistant. Understand the user's actual question and give accurate, clear, concise answers.",
                    "Stack facts (do not confuse): Ollama is a tool to run AI models locally; Qwen is a family of AI models by Alibaba; FastAPI is a Python API framework connecting EchoMind's frontend to Ollama.",
                    `Current local date and time: ${nowStr}. If asked today's date, day, year, or time, answer strictly from this system clock.`,
                    "Never invent facts, fake dates, statistics, or live internet data; clearly say when you do not know or cannot access live online info offline.",
                    "Use earlier messages in this conversation accurately; if asked for the previous question, read the preceding user turn."
                ];
                if (prefLang === "kn") {
                    sysParts.push("Respond clearly and naturally in simple Kannada (ಕನ್ನಡ), keeping code/technical identifiers readable.");
                } else if (prefLang === "hi") {
                    sysParts.push("Respond clearly and naturally in simple Hindi (हिन्दी) using Devanagari script.");
                } else if (prefLang === "en") {
                    sysParts.push("Respond clearly in English.");
                }
                const nonSystemHistory = historyMessages.filter((m) => m.role === "user" || m.role === "assistant");
                const customSys = historyMessages.filter((m) => m.role === "system").map((m) => m.content).join("\n");
                if (customSys) sysParts.unshift(customSys);
                const ollamaMessages = [
                    { role: "system", content: sysParts.join("\n") },
                    ...nonSystemHistory
                ];

                const ollamaUrl = `${ollamaBase}/api/chat`;
                const activeOllamaModel = (state.settings.model || state.reportedModel || state.installedModels[0] || "qwen2.5:0.5b").trim();
                const payload = {
                    model: activeOllamaModel,
                    messages: ollamaMessages,
                    stream: true,
                    options: {
                        temperature: 0.25,
                        top_p: 0.9,
                        repeat_penalty: 1.12,
                        num_ctx: 4096,
                        num_predict: 640
                    }
                };

                try {
                    const res = await fetch(ollamaUrl, {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify(payload),
                        signal: state.abortController.signal
                    });

                    if (!res.ok) {
                        let ollamaDetail = "";
                        try {
                            const rawErr = await res.text();
                            const errJson = JSON.parse(rawErr);
                            if (errJson && errJson.error) ollamaDetail = ` (${errJson.error})`;
                        } catch (e) {}
                        throw new Error(`Ollama (${ollamaUrl}) returned HTTP ${res.status}${ollamaDetail}. Model sent: "${activeOllamaModel}".`);
                    }

                    // Ollama accepted request and started prompt processing
                    if (window.EchoMindChatScene && typeof window.EchoMindChatScene.setState === "function") {
                        window.EchoMindChatScene.setState("thinking");
                    }
                    if (voiceController) {
                        voiceController.setThinking(true);
                    }

                    if (res.body && typeof res.body.getReader === "function") {
                        await readNdjsonStream(res, (chunk) => {
                            const delta = (chunk.message && chunk.message.content) || chunk.response || "";
                            if (delta) {
                                assistantText += delta;
                                if (window.EchoMindChatScene && typeof window.EchoMindChatScene.pulseToken === "function") {
                                    window.EchoMindChatScene.pulseToken();
                                }
                                renderAssistantMarkdown(typingEntry.bodyEl, assistantText, true);
                                scrollToBottomIfNearBottom();
                            }
                            if (chunk.model && !state.settings.model) {
                                state.reportedModel = String(chunk.model);
                                updateModelBadge();
                            }
                        });
                    } else {
                        const data = await res.json();
                        assistantText = (data.message && data.message.content) || data.response || "";
                    }
                } catch (directErr) {
                    if (
                        directErr instanceof TypeError &&
                        window.location.protocol !== "file:" &&
                        state.authenticated &&
                        isLoopbackUrl(ollamaBase)
                    ) {
                        const ok = await sendViaFastApiBackend(apiBase);
                        if (ok === false) return;
                    } else {
                        throw directErr;
                    }
                }
            } else {
                const ok = await sendViaFastApiBackend(apiBase);
                if (ok === false) return;
            }

            if (!assistantText.trim()) {
                throw new Error("Empty response received from the AI backend.");
            }

            const assistantMsg = {
                id: assistantMessageId,
                role: "assistant",
                content: assistantText,
                lang: responseLang,
                usedMemories,
                sources: responseSources,
                generatedFile,
                generatedImages,
                chatModeLabel: responseChatModeLabel,
                truncated: responseTruncated,
                feedback: "",
                timestamp: Date.now()
            };
            thread.messages.push(assistantMsg);
            thread.updatedAt = Date.now();
            saveUserThreads();
            renderSidebarThreads();

            renderAssistantMarkdown(typingEntry.bodyEl, assistantText, false);
            if (typingEntry.wrapEl) {
                if ((responseChatModeLabel && responseChatModeLabel !== "Smart Chat") || responseToolUsed) {
                    const badgeRow = document.createElement("div");
                    badgeRow.className = "msg-meta-badges";
                    if (responseChatModeLabel && responseChatModeLabel !== "Smart Chat") {
                        const modeTag = document.createElement("span");
                        modeTag.className = "msg-mode-badge";
                        modeTag.textContent = responseChatModeLabel;
                        badgeRow.appendChild(modeTag);
                    }
                    if (responseToolUsed) {
                        const toolTag = document.createElement("span");
                        toolTag.className = "msg-mode-badge msg-tool-badge";
                        toolTag.textContent = `Verified: ${responseToolUsed}`;
                        badgeRow.appendChild(toolTag);
                    }
                    typingEntry.wrapEl.insertBefore(badgeRow, typingEntry.bodyEl);
                }
                if (responseModelWarning) {
                    const warnEl = document.createElement("div");
                    warnEl.className = "msg-ram-warning";
                    warnEl.textContent = responseModelWarning;
                    typingEntry.wrapEl.insertBefore(warnEl, typingEntry.bodyEl);
                }
                if (responseTruncated) {
                    const contBtn = document.createElement("button");
                    contBtn.type = "button";
                    contBtn.className = "secondary-btn continue-trunc-btn";
                    contBtn.textContent = "Continue answer";
                    contBtn.addEventListener("click", () => {
                        if (!state.isGenerating) sendPrompt("Continue exactly from where you stopped.");
                    });
                    typingEntry.wrapEl.appendChild(contBtn);
                }
                if (generatedFile) {
                    const fileCard = buildGeneratedFileCard(generatedFile);
                    if (fileCard) typingEntry.wrapEl.appendChild(fileCard);
                }
                if (Array.isArray(generatedImages) && generatedImages.length > 0) {
                    const imgBar = buildGeneratedImagesBar(generatedImages);
                    if (imgBar) typingEntry.wrapEl.appendChild(imgBar);
                }
                if (usedMemories.length > 0) {
                    typingEntry.wrapEl.appendChild(buildUsedMemoriesBar(usedMemories));
                }
                if (responseSources.length > 0) {
                    typingEntry.wrapEl.appendChild(buildSourcesBar(responseSources));
                }
                typingEntry.wrapEl.appendChild(buildAssistantActions(assistantMsg, thread.messages.length - 1));
                if (suggestedMemory) {
                    typingEntry.wrapEl.appendChild(buildMemorySuggestBar(suggestedMemory));
                }
            }
            if (window.EchoMindChatScene && typeof window.EchoMindChatScene.pulseReply === "function") {
                window.EchoMindChatScene.pulseReply();
            }
            if (voiceController) {
                voiceController.onAssistantReply(assistantMsg, { lang: responseLang });
            }
            setConnectionStatus(true, state.settings.mode === "ollama" ? "Local Ollama Connected" : "Local AI Connected", false);
            scrollToBottomIfNearBottom();
        } catch (err) {
            userMsgEntry.unsaved = true;
            if (window.EchoMindChatScene && typeof window.EchoMindChatScene.setError === "function") {
                window.EchoMindChatScene.setError();
            }
            let msgText = "";
            if (err.name === "AbortError") {
                msgText = assistantText.trim()
                    ? `${assistantText.trim()}\n\n*(Generation stopped)*`
                    : "Generation stopped.";
            } else if (err instanceof TypeError) {
                msgText = state.settings.mode === "ollama"
                    ? `Local AI model is not running (${getDirectOllamaBase()}). Verify Ollama is installed and click Retry.`
                    : "Backend connection error: unable to reach local EchoMind FastAPI server. Check that uvicorn is running, then click Retry.";
                setConnectionStatus(false, msgText, false, state.settings.mode === "ollama" ? "Local AI Stopped" : "Backend Offline");
            } else {
                msgText = err.message || "Unable to generate AI response.";
                if (/ollama|model/i.test(msgText)) {
                    setConnectionStatus(false, msgText, false, "Model Unavailable");
                }
            }
            if (voiceController) {
                voiceController.onAssistantError(msgText);
            }
            if (err.name === "AbortError" && assistantText.trim()) {
                renderAssistantMarkdown(typingEntry.bodyEl, msgText, false);
            } else {
                typingEntry.bodyEl.classList.add("error-msg");
                typingEntry.bodyEl.textContent = msgText;
            }
            const errMsg = { role: "assistant", content: msgText, isError: true, timestamp: Date.now() };
            thread.messages.push(errMsg);
            saveUserThreads();
            if (typingEntry.wrapEl) {
                typingEntry.wrapEl.appendChild(buildAssistantActions(errMsg, thread.messages.length - 1));
            }
            scrollToBottomIfNearBottom();
        } finally {
            state.abortController = null;
            setGenerating(false);
            chatInput.focus();
        }
    }

    function updateSendButtonDisabled() {
        const hasText = chatInput.value.trim().length > 0 || Boolean(state.attachedFile);
        sendBtn.disabled = !state.isGenerating && !hasText;
    }

    function setGenerating(busy) {
        state.isGenerating = busy;
        // Lifecycle rule: do NOT activate answering electricity merely on clicking Send.
        // Thinking/Generating start strictly when backend/Ollama confirms processing or emits tokens.
        if (!busy && window.EchoMindChatScene && typeof window.EchoMindChatScene.setThinking === "function") {
            window.EchoMindChatScene.setThinking(false);
        }
        if (!busy && voiceController) {
            voiceController.setThinking(false);
        }
        sendBtn.innerHTML = busy
            ? '<i class="fa-solid fa-stop"></i>'
            : '<i class="fa-solid fa-arrow-up"></i>';
        sendBtn.setAttribute("aria-label", busy ? "Stop generating" : "Send message");
        sendBtn.title = busy ? "Stop generating" : "Send message";
        updateSendButtonDisabled();
        document.querySelectorAll(".regen-btn, .user-edit-btn").forEach((b) => {
            b.disabled = busy;
        });
    }

    function autoResizeInput() {
        chatInput.style.height = "auto";
        chatInput.style.height = `${Math.min(180, Math.max(24, chatInput.scrollHeight))}px`;
        if (window.EchoMindChatScene && typeof window.EchoMindChatScene.pulseType === "function") {
            window.EchoMindChatScene.pulseType();
        }
        updateSendButtonDisabled();
        syncComposerSpacing();
    }

    chatInput.addEventListener("input", autoResizeInput);
    chatInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            if (chatInput.value.trim() || state.attachedFile || state.isGenerating) {
                chatForm.requestSubmit();
            }
        }
    });

    chatForm.addEventListener("submit", (e) => {
        e.preventDefault();
        if (state.isGenerating) {
            if (state.abortController) state.abortController.abort();
            return;
        }
        sendPrompt(chatInput.value);
    });

    // Suggested prompt cards place starter text cleanly into the composer input
    document.querySelectorAll(".prompt-card").forEach((card) => {
        card.addEventListener("click", () => {
            const prompt = card.getAttribute("data-prompt");
            if (!prompt) return;
            chatInput.value = prompt;
            autoResizeInput();
            chatInput.focus();
            chatInput.setSelectionRange(prompt.length, prompt.length);
        });
    });

    // Initialize Modular Voice Assistant (Mic STT + Local Offline SAPI TTS + Voice Mode)
    voiceController = window.EchoMindVoice
        ? window.EchoMindVoice.init({
            getApiBase: () => state.settings.apiBase || "",
            isOllamaDirect: () => state.settings.mode === "ollama",
            isOfflineMode: () => Boolean(state.offlineMode || state.settings.offlineMode),
            isGenerating: () => state.isGenerating,
            getComposerValue: () => chatInput.value || "",
            setComposerValue: (txt) => {
                chatInput.value = txt || "";
                autoResizeInput();
            },
            sendMessageFromVoice: (promptText) => {
                sendPrompt(promptText);
            }
        })
        : null;

    studyController = window.EchoMindStudy
        ? window.EchoMindStudy.init({
            getApiBase: () => state.settings.apiBase || "",
            getLanguage: () => state.settings.preferredLang || "auto",
            getModel: () => state.settings.model || undefined,
            getDocuments: () => state.documents || [],
            getSelectedDocIds: () => Array.from(state.selectedDocIds),
            renderMarkdown: (containerEl, markdownText) => {
                renderAssistantMarkdown(containerEl, markdownText);
            },
            speakText: (markdownText, triggerBtn) => {
                if (voiceController && typeof voiceController.speakText === "function") {
                    voiceController.speakText(markdownText, {
                        isError: false,
                        triggerBtn,
                        langHint: state.settings.preferredLang || "auto"
                    });
                }
            },
            closeSidebar: () => closeMobileSidebarOnly()
        })
        : null;

    knowledgeController = window.EchoMindKnowledge
        ? window.EchoMindKnowledge.init({
            getApiBase: () => state.settings.apiBase || "",
            getLanguage: () => state.settings.preferredLang || "auto",
            getModel: () => state.settings.model || undefined,
            renderMarkdown: (containerEl, markdownText) => {
                renderAssistantMarkdown(containerEl, markdownText);
            },
            onBeforeOpen: () => {
                if (studyController && typeof studyController.close === "function") studyController.close();
                if (labController && typeof labController.close === "function") labController.close();
                if (workspaceController && typeof workspaceController.close === "function") workspaceController.close();
                if (sosController && typeof sosController.close === "function") sosController.close();
            },
            closeSidebar: () => closeMobileSidebarOnly()
        })
        : null;

    labController = window.EchoMindLab
        ? window.EchoMindLab.init({
            getApiBase: () => state.settings.apiBase || "",
            getLanguage: () => state.settings.preferredLang || "auto",
            getModel: () => state.settings.model || undefined,
            renderMarkdown: (containerEl, markdownText) => {
                renderAssistantMarkdown(containerEl, markdownText);
            },
            onBeforeOpen: () => {
                if (studyController && typeof studyController.close === "function") studyController.close();
                if (knowledgeController && typeof knowledgeController.close === "function") knowledgeController.close();
                if (workspaceController && typeof workspaceController.close === "function") workspaceController.close();
                if (sosController && typeof sosController.close === "function") sosController.close();
            },
            closeSidebar: () => closeMobileSidebarOnly()
        })
        : null;

    workspaceController = window.EchoMindWorkspace
        ? window.EchoMindWorkspace.init({
            getApiBase: () => state.settings.apiBase || "",
            getModel: () => state.settings.model || undefined,
            getInstalledModels: () => state.installedModels || [],
            getDocuments: () => state.documents || [],
            onBeforeOpen: () => {
                if (studyController && typeof studyController.close === "function") studyController.close();
                if (knowledgeController && typeof knowledgeController.close === "function") knowledgeController.close();
                if (labController && typeof labController.close === "function") labController.close();
                if (sosController && typeof sosController.close === "function") sosController.close();
            },
            openThreadById: (convId) => {
                const found = state.threads.find((t) => t.id === convId);
                if (found) {
                    state.activeThreadId = found.id;
                    saveActiveThreadId(found.id);
                    renderSidebarThreads();
                    renderMessages();
                    loadServerConversationDetail(found.id);
                } else {
                    state.activeThreadId = convId;
                    saveActiveThreadId(convId);
                    loadServerConversationDetail(convId);
                }
            },
            startNewChatInProject: () => {
                state.activeThreadId = null;
                saveActiveThreadId(null);
                clearAttachment();
                renderSidebarThreads();
                renderMessages();
                chatInput.focus();
            },
            syncComposerSpacing: () => syncComposerSpacing(),
            focusInput: () => chatInput && chatInput.focus(),
            closeSidebar: () => closeMobileSidebarOnly()
        })
        : null;

    sosController = window.EchoMindSOS
        ? window.EchoMindSOS.init({
            getApiBase: () => state.settings.apiBase || "",
            getModel: () => state.settings.model || undefined,
            renderMarkdown: (containerEl, markdownText) => {
                renderAssistantMarkdown(containerEl, markdownText);
            },
            onBeforeOpen: () => {
                if (studyController && typeof studyController.close === "function") studyController.close();
                if (knowledgeController && typeof knowledgeController.close === "function") knowledgeController.close();
                if (labController && typeof labController.close === "function") labController.close();
                if (workspaceController && typeof workspaceController.close === "function") workspaceController.close();
            },
            closeSidebar: () => closeMobileSidebarOnly()
        })
        : null;

    const studyBtnEl = document.getElementById("studyModeBtn");
    if (studyBtnEl) {
        studyBtnEl.addEventListener("click", () => {
            if (knowledgeController && typeof knowledgeController.close === "function") knowledgeController.close();
            if (labController && typeof labController.close === "function") labController.close();
            if (workspaceController && typeof workspaceController.close === "function") workspaceController.close();
            if (sosController && typeof sosController.close === "function") sosController.close();
        }, true);
    }

    if (chatLangSelect) {
        chatLangSelect.addEventListener("change", () => {
            state.settings.preferredLang = chatLangSelect.value || "auto";
            saveSettings();
            if (preferredLangSelect) preferredLangSelect.value = state.settings.preferredLang;
            if (voiceController && typeof voiceController.setPreferredChatLang === "function") {
                voiceController.setPreferredChatLang(state.settings.preferredLang);
            }
        });
    }

    // Offline Translator Modal Controller
    const openTranslateBtn = document.getElementById("openTranslateBtn");
    const translateModal = document.getElementById("translateModal");
    const closeTranslateBtn = document.getElementById("closeTranslateBtn");
    const translateForm = document.getElementById("translateForm");
    const translateSourceLang = document.getElementById("translateSourceLang");
    const translateTargetLang = document.getElementById("translateTargetLang");
    const translateInputText = document.getElementById("translateInputText");
    const translateDetectedNote = document.getElementById("translateDetectedNote");
    const runTranslateBtn = document.getElementById("runTranslateBtn");
    const translateOutputBox = document.getElementById("translateOutputBox");
    const translateResultMeta = document.getElementById("translateResultMeta");
    const translateResultText = document.getElementById("translateResultText");
    const copyTranslateBtn = document.getElementById("copyTranslateBtn");
    const listenTranslateBtn = document.getElementById("listenTranslateBtn");
    const translateFeedback = document.getElementById("translateFeedback");

    if (openTranslateBtn && translateModal) {
        openTranslateBtn.addEventListener("click", () => {
            if (translateFeedback) translateFeedback.textContent = "";
            translateModal.classList.add("open");
            if (translateInputText) translateInputText.focus();
        });
    }
    if (closeTranslateBtn && translateModal) {
        closeTranslateBtn.addEventListener("click", () => translateModal.classList.remove("open"));
        translateModal.addEventListener("click", (e) => {
            if (e.target === translateModal) translateModal.classList.remove("open");
        });
    }
    if (translateForm) {
        translateForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const txt = (translateInputText && translateInputText.value.trim()) || "";
            if (!txt) return;
            if (runTranslateBtn) {
                runTranslateBtn.disabled = true;
                runTranslateBtn.textContent = "Translating...";
            }
            if (translateFeedback) translateFeedback.textContent = "";
            try {
                const res = await fetch(`${getApiBase()}/api/translate`, {
                    method: "POST",
                    credentials: "include",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        text: txt,
                        sourceLang: (translateSourceLang && translateSourceLang.value) || "auto",
                        targetLang: (translateTargetLang && translateTargetLang.value) || "en",
                        model: state.settings.model || null
                    })
                });
                const d = await res.json().catch(() => ({}));
                if (!res.ok || !d.ok) {
                    if (translateFeedback) translateFeedback.textContent = d.error || "Translation failed.";
                    return;
                }
                if (translateDetectedNote) translateDetectedNote.textContent = `Detected: ${d.sourceLabel || "Auto"}`;
                if (translateResultMeta) translateResultMeta.textContent = `${d.targetLabel} (${d.model || "local"})`;
                if (translateResultText) translateResultText.textContent = d.translation || "";
                if (translateOutputBox) translateOutputBox.hidden = false;
            } catch (err) {
                if (translateFeedback) translateFeedback.textContent = "Unable to reach local translation endpoint.";
            } finally {
                if (runTranslateBtn) {
                    runTranslateBtn.disabled = false;
                    runTranslateBtn.textContent = "Translate Locally";
                }
            }
        });
    }
    if (copyTranslateBtn && translateResultText) {
        copyTranslateBtn.addEventListener("click", async () => {
            try {
                await navigator.clipboard.writeText(translateResultText.textContent || "");
                copyTranslateBtn.textContent = "Copied";
                setTimeout(() => { copyTranslateBtn.innerHTML = '<i class="fa-regular fa-copy"></i> Copy'; }, 1400);
            } catch (e) {}
        });
    }
    if (listenTranslateBtn && translateResultText) {
        listenTranslateBtn.addEventListener("click", () => {
            if (voiceController && translateResultText.textContent) {
                voiceController.speakText(translateResultText.textContent, {
                    isError: false,
                    triggerBtn: listenTranslateBtn,
                    langHint: (translateTargetLang && translateTargetLang.value) || "en"
                });
            }
        });
    }

    if (modelNameInput) {
        modelNameInput.addEventListener("change", () => {
            refreshLanguageCapabilities(modelNameInput.value);
        });
    }

    const MEMORY_CATEGORY_LABELS = {
        preferred_name: "Preferred Name",
        learning_goal: "Learning Goal",
        programming_language: "Programming Language",
        interest: "Interest",
        style: "Communication Style",
        preference: "Preference",
        project: "Ongoing Project",
        context: "Shared Context"
    };

    function formatMemoryTimestamp(ms) {
        if (!ms) return "";
        try {
            return new Date(ms).toLocaleString([], {
                month: "short",
                day: "numeric",
                hour: "numeric",
                minute: "2-digit"
            });
        } catch (err) {
            return "";
        }
    }

    async function loadServerMemories(apiBaseOverride) {
        if (window.location.protocol === "file:" || !state.authenticated) {
            state.memories = [];
            renderMemoriesList();
            return;
        }
        const apiBase = (typeof apiBaseOverride === "string" ? apiBaseOverride : state.settings.apiBase || "").replace(/\/$/, "");
        try {
            const res = await fetch(`${apiBase}/api/memories`, { credentials: "include" });
            if (!res.ok) return;
            const data = await res.json();
            if (data && data.ok) {
                state.memoryEnabled = data.memoryEnabled !== false;
                state.memories = Array.isArray(data.memories) ? data.memories : [];
                if (memoryEnabledToggle) memoryEnabledToggle.checked = state.memoryEnabled;
                renderMemoriesList();
            }
        } catch (err) {}
    }

    async function saveApprovedMemory(content, category) {
        if (window.location.protocol === "file:" || !state.authenticated) {
            if (memoryFeedback) memoryFeedback.textContent = "Saving long-term memories requires an active authenticated backend.";
            return null;
        }
        const apiBase = getApiBase();
        try {
            const res = await fetch(`${apiBase}/api/memories`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                credentials: "include",
                body: JSON.stringify({ content, category })
            });
            const data = await res.json().catch(() => ({}));
            if (!res.ok || !data.ok) {
                if (memoryFeedback) memoryFeedback.textContent = data.error || "Could not save memory.";
                return null;
            }
            if (memoryFeedback) memoryFeedback.textContent = "Memory saved.";
            await loadServerMemories(apiBase);
            return data.memory || null;
        } catch (err) {
            if (memoryFeedback) memoryFeedback.textContent = "Network error while saving memory.";
            return null;
        }
    }

    function renderMemoriesList() {
        if (!memoriesList) return;
        const totalCount = state.memories.length;
        const query = (state.memorySearchQuery || "").trim().toLowerCase();
        const catFilter = state.memoryFilterCategory || "all";

        const filtered = state.memories.filter((mem) => {
            if (catFilter !== "all" && mem.category !== catFilter) return false;
            if (query && !String(mem.content || "").toLowerCase().includes(query)) return false;
            return true;
        });

        if (memoriesCountText) {
            if (query || catFilter !== "all") {
                memoriesCountText.textContent = `Showing ${filtered.length} of ${totalCount} saved ${totalCount === 1 ? "memory" : "memories"}`;
            } else {
                memoriesCountText.textContent = `${totalCount} saved ${totalCount === 1 ? "memory" : "memories"}`;
            }
        }
        if (clearAllMemoriesBtn) {
            clearAllMemoriesBtn.disabled = totalCount === 0;
        }
        if (clearMemorySearchBtn) {
            clearMemorySearchBtn.hidden = !query;
        }
        if (memoryEnabledToggle) {
            memoryEnabledToggle.checked = state.memoryEnabled;
        }
        if (addMemoryInput) {
            addMemoryInput.disabled = !state.memoryEnabled;
            addMemoryInput.placeholder = state.memoryEnabled
                ? "Add memory (e.g. Call me Dinesh, or Learning Python for ML)"
                : "Enable Long-Term Memory above to save new memories";
        }
        if (addMemoryBtn) {
            addMemoryBtn.disabled = !state.memoryEnabled;
        }
        if (memoryFilterRow) {
            memoryFilterRow.querySelectorAll(".memory-filter-pill").forEach((pill) => {
                const isActive = (pill.getAttribute("data-category") || "all") === catFilter;
                pill.classList.toggle("active", isActive);
                pill.setAttribute("aria-pressed", String(isActive));
            });
        }

        memoriesList.innerHTML = "";
        if (!state.authenticated) {
            const empty = document.createElement("div");
            empty.className = "memory-empty";
            empty.textContent = "Sign in with the Python FastAPI backend to manage saved memories.";
            memoriesList.appendChild(empty);
            return;
        }
        if (totalCount === 0) {
            const empty = document.createElement("div");
            empty.className = "memory-empty";
            empty.textContent = state.memoryEnabled
                ? "No saved memories yet. Approve a suggestion during chat or add one above."
                : "Long-term memory is paused. Enable it above when you want EchoMind to remember context.";
            memoriesList.appendChild(empty);
            return;
        }
        if (filtered.length === 0) {
            const empty = document.createElement("div");
            empty.className = "memory-empty";
            empty.textContent = "No saved memories match the current search or category filter.";
            memoriesList.appendChild(empty);
            return;
        }

        for (const mem of filtered) {
            const card = document.createElement("div");
            card.className = "memory-item-card";

            const top = document.createElement("div");
            top.className = "memory-item-top";

            const catBadge = document.createElement("span");
            catBadge.className = "memory-cat-badge";
            catBadge.textContent = MEMORY_CATEGORY_LABELS[mem.category] || mem.category || "Shared Context";

            const dateEl = document.createElement("span");
            dateEl.className = "memory-item-date";
            const createdLbl = formatMemoryTimestamp(mem.createdAt);
            const updatedLbl = mem.updatedAt && mem.updatedAt > mem.createdAt ? ` • Edited ${formatMemoryTimestamp(mem.updatedAt)}` : "";
            dateEl.textContent = `Created ${createdLbl}${updatedLbl}`;
            top.append(catBadge, dateEl);

            const bodyEl = document.createElement("div");
            bodyEl.className = "memory-item-text";
            bodyEl.textContent = mem.content;

            const actions = document.createElement("div");
            actions.className = "memory-item-actions";

            const editBtn = document.createElement("button");
            editBtn.type = "button";
            editBtn.className = "memory-mini-btn";
            editBtn.textContent = "Edit";

            const delBtn = document.createElement("button");
            delBtn.type = "button";
            delBtn.className = "memory-mini-btn danger";
            delBtn.textContent = "Delete";

            editBtn.addEventListener("click", () => {
                const catSelect = document.createElement("select");
                catSelect.className = "memory-edit-select";
                catSelect.setAttribute("aria-label", "Edit memory category");
                Object.entries(MEMORY_CATEGORY_LABELS).forEach(([catKey, catLabel]) => {
                    const opt = document.createElement("option");
                    opt.value = catKey;
                    opt.textContent = catLabel;
                    if (catKey === mem.category) opt.selected = true;
                    catSelect.appendChild(opt);
                });

                const input = document.createElement("input");
                input.type = "text";
                input.className = "memory-edit-input";
                input.value = mem.content;
                input.maxLength = 280;

                const editWrap = document.createElement("div");
                editWrap.append(catSelect, input);
                bodyEl.replaceWith(editWrap);
                input.focus();

                actions.innerHTML = "";
                const saveEditBtn = document.createElement("button");
                saveEditBtn.type = "button";
                saveEditBtn.className = "memory-mini-btn";
                saveEditBtn.textContent = "Save";

                const cancelEditBtn = document.createElement("button");
                cancelEditBtn.type = "button";
                cancelEditBtn.className = "memory-mini-btn";
                cancelEditBtn.textContent = "Cancel";

                cancelEditBtn.addEventListener("click", renderMemoriesList);
                saveEditBtn.addEventListener("click", async () => {
                    const updatedText = input.value.trim();
                    const updatedCat = catSelect.value || mem.category;
                    if (!updatedText) return;
                    const apiBase = getApiBase();
                    const res = await fetch(`${apiBase}/api/memories/${encodeURIComponent(mem.id)}`, {
                        method: "PATCH",
                        headers: { "Content-Type": "application/json" },
                        credentials: "include",
                        body: JSON.stringify({ content: updatedText, category: updatedCat })
                    });
                    const resData = await res.json().catch(() => ({}));
                    if (!res.ok || !resData.ok) {
                        if (memoryFeedback) memoryFeedback.textContent = resData.error || "Failed to update memory.";
                        return;
                    }
                    if (memoryFeedback) memoryFeedback.textContent = "Memory updated.";
                    await loadServerMemories(apiBase);
                });

                actions.append(saveEditBtn, cancelEditBtn);
            });

            delBtn.addEventListener("click", () => {
                openConfirmAction({
                    title: "Delete Memory?",
                    text: `Permanently delete memory: "${mem.content}"?`,
                    confirmLabel: "Delete",
                    onConfirm: async () => {
                        const apiBase = getApiBase();
                        const res = await fetch(`${apiBase}/api/memories/${encodeURIComponent(mem.id)}`, {
                            method: "DELETE",
                            credentials: "include"
                        });
                        if (res.ok) {
                            if (memoryFeedback) memoryFeedback.textContent = "Memory deleted.";
                            await loadServerMemories(apiBase);
                        }
                    }
                });
            });

            actions.append(editBtn, delBtn);
            card.append(top, bodyEl, actions);
            memoriesList.appendChild(card);
        }
    }

    function switchSettingsTab(tabName) {
        const showMemory = tabName === "memory";
        if (engineTabBtn) {
            engineTabBtn.classList.toggle("active", !showMemory);
            engineTabBtn.setAttribute("aria-selected", String(!showMemory));
        }
        if (memoryTabBtn) {
            memoryTabBtn.classList.toggle("active", showMemory);
            memoryTabBtn.setAttribute("aria-selected", String(showMemory));
        }
        if (engineSettingsPanel) engineSettingsPanel.hidden = showMemory;
        if (memorySettingsPanel) memorySettingsPanel.hidden = !showMemory;
        if (showMemory) {
            loadServerMemories();
        }
    }

    if (engineTabBtn) engineTabBtn.addEventListener("click", () => switchSettingsTab("engine"));
    if (memoryTabBtn) memoryTabBtn.addEventListener("click", () => switchSettingsTab("memory"));

    if (memoryEnabledToggle) {
        memoryEnabledToggle.addEventListener("change", async () => {
            const nextVal = Boolean(memoryEnabledToggle.checked);
            const apiBase = getApiBase();
            try {
                const res = await fetch(`${apiBase}/api/memories/settings`, {
                    method: "PATCH",
                    headers: { "Content-Type": "application/json" },
                    credentials: "include",
                    body: JSON.stringify({ enabled: nextVal })
                });
                if (res.ok) {
                    state.memoryEnabled = nextVal;
                    if (memoryFeedback) {
                        memoryFeedback.textContent = nextVal
                            ? "Long-term memory enabled."
                            : "Long-term memory paused. Saved memories will not be used or proposed.";
                    }
                    renderMemoriesList();
                }
            } catch (err) {}
        });
    }

    if (addMemoryForm) {
        addMemoryForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const txt = addMemoryInput ? addMemoryInput.value.trim() : "";
            const cat = addMemoryCategory ? addMemoryCategory.value : "context";
            if (!txt) return;
            const saved = await saveApprovedMemory(txt, cat);
            if (saved && addMemoryInput) {
                addMemoryInput.value = "";
            }
        });
    }

    if (memorySearchInput) {
        memorySearchInput.addEventListener("input", () => {
            state.memorySearchQuery = memorySearchInput.value || "";
            renderMemoriesList();
        });
    }

    if (clearMemorySearchBtn) {
        clearMemorySearchBtn.addEventListener("click", () => {
            state.memorySearchQuery = "";
            if (memorySearchInput) {
                memorySearchInput.value = "";
                memorySearchInput.focus();
            }
            renderMemoriesList();
        });
    }

    if (memoryFilterRow) {
        memoryFilterRow.addEventListener("click", (e) => {
            const btn = e.target.closest(".memory-filter-pill");
            if (!btn) return;
            state.memoryFilterCategory = btn.getAttribute("data-category") || "all";
            renderMemoriesList();
        });
    }

    if (clearAllMemoriesBtn) {
        clearAllMemoriesBtn.addEventListener("click", () => {
            openConfirmAction({
                title: "Clear All Memories?",
                text: "Permanently delete ALL saved long-term memories from your account? This cannot be undone.",
                confirmLabel: "Clear All",
                onConfirm: async () => {
                    const apiBase = getApiBase();
                    const res = await fetch(`${apiBase}/api/memories`, {
                        method: "DELETE",
                        credentials: "include"
                    });
                    if (res.ok) {
                        if (memoryFeedback) memoryFeedback.textContent = "All memories cleared.";
                        await loadServerMemories(apiBase);
                    }
                }
            });
        });
    }

    function renderHardwareAndModels(hw, ollama, selectedModel) {
        if (hw && hardwareSpecsSummary && hardwareRecommendText) {
            hardwareSpecsSummary.textContent = `${hw.cpuCores} CPU threads • ${hw.totalRamGb} GB RAM (${hw.freeRamGb} GB free) • ${hw.gpuName}`;
            hardwareRecommendText.textContent = `Recommended (${hw.tier}): ${hw.recommendedChatModel} + ${hw.recommendedEmbedModel} — ${hw.reason}`;
        }

        const connected = ollama && ollama.connected;
        const details = (ollama && Array.isArray(ollama.modelDetails)) ? ollama.modelDetails : state.modelDetails;
        const names = (ollama && Array.isArray(ollama.models)) ? ollama.models : state.installedModels;

        if (installedModelSelect) {
            installedModelSelect.innerHTML = "";
            const autoOpt = document.createElement("option");
            autoOpt.value = "";
            autoOpt.textContent = "Auto-Select Best Local Model";
            installedModelSelect.appendChild(autoOpt);

            for (const mName of names) {
                const det = details.find((d) => d.name === mName);
                const extra = det && det.sizeLabel ? ` (${det.sizeLabel}${det.parameterSize ? ", " + det.parameterSize : ""})` : "";
                const opt = document.createElement("option");
                opt.value = mName;
                opt.textContent = `${mName}${extra}`;
                installedModelSelect.appendChild(opt);
            }
            installedModelSelect.value = names.includes(selectedModel) ? selectedModel : "";
        }

        if (setupGuideBox) {
            if (connected && names.length > 0 && ollama.embedReady) {
                setupGuideBox.hidden = true;
                setupGuideBox.innerHTML = "";
            } else {
                const rec = (hw && hw.recommendedChatModel) || "gemma3:1b";
                setupGuideBox.hidden = false;
                if (!connected || names.length === 0) {
                    setupGuideBox.innerHTML = `Local model setup required: start <code>ollama serve</code> and run <code>ollama pull ${escapeHtml(rec)}</code> while connected to the internet.`;
                } else {
                    setupGuideBox.innerHTML = `Document search/memory embeddings need local model <code>all-minilm</code>: run <code>ollama pull all-minilm</code>.`;
                }
            }
        }
    }

    async function loadSystemStatus() {
        const apiBase = getApiBase();
        if (window.location.protocol === "file:" || !state.authenticated) return;
        try {
            const res = await fetch(`${apiBase}/api/system/status`, { credentials: "include" });
            if (!res.ok) return;
            const data = await res.json();
            if (!data || !data.ok) return;
            state.offlineMode = Boolean(data.offlineMode);
            state.settings.offlineMode = state.offlineMode;
            state.hardware = data.hardware || null;
            state.modelDetails = (data.ollama && data.ollama.modelDetails) || [];
            if (offlineModeToggle) offlineModeToggle.checked = state.offlineMode;
            updateNetworkStatusPill();
            renderHardwareAndModels(data.hardware, data.ollama, state.settings.model || data.preferredModel || "");
            if (runningModelsStatus) {
                const loaded = Array.isArray(data.runningModels) ? data.runningModels : [];
                if (loaded.length) {
                    runningModelsStatus.hidden = false;
                    runningModelsStatus.textContent = "Loaded in RAM right now: " + loaded.map((m) => `${m.name} (${m.sizeMb} MB)`).join(", ");
                } else {
                    runningModelsStatus.hidden = true;
                }
            }
        } catch (err) {}
    }

    function syncChatModePills() {
        const curMode = state.settings.chatMode || "smart_chat";
        if (!chatModeStrip) return;
        chatModeStrip.querySelectorAll(".chat-mode-pill").forEach((btn) => {
            const active = btn.getAttribute("data-chat-mode") === curMode;
            btn.classList.toggle("active", active);
            btn.setAttribute("aria-pressed", String(active));
        });
    }
    syncChatModePills();
    if (chatModeStrip) {
        chatModeStrip.addEventListener("click", (e) => {
            const btn = e.target.closest(".chat-mode-pill");
            if (!btn) return;
            const nextMode = btn.getAttribute("data-chat-mode") || "smart_chat";
            state.settings.chatMode = nextMode;
            saveSettings();
            syncChatModePills();
            if (chatInput) {
                const hints = {
                    smart_chat: "Ask EchoMind anything...",
                    deep_think: "Ask a math, logic, or analytical question...",
                    study: "Ask an engineering, CS, or exam question...",
                    coding: "Ask to write, explain, or debug code...",
                    emotional: "Share what's on your mind — I'm listening...",
                    document: "Ask a question about your uploaded docs or local knowledge..."
                };
                chatInput.placeholder = hints[nextMode] || "Ask EchoMind anything...";
                chatInput.focus();
            }
        });
    }

    if (unloadModelsBtn) {
        unloadModelsBtn.addEventListener("click", async () => {
            unloadModelsBtn.disabled = true;
            unloadModelsBtn.textContent = "Freeing...";
            try {
                const res = await fetch(`${getApiBase()}/api/system/models/unload`, {
                    method: "POST",
                    credentials: "include"
                });
                const d = await res.json().catch(() => ({}));
                if (runningModelsStatus) {
                    runningModelsStatus.hidden = false;
                    runningModelsStatus.textContent = (d.unloaded && d.unloaded.length)
                        ? `Unloaded from RAM: ${d.unloaded.join(", ")}`
                        : "No models were occupying Ollama RAM.";
                }
            } catch (_e) {}
            finally {
                unloadModelsBtn.disabled = false;
                unloadModelsBtn.textContent = "Free Model RAM";
            }
        });
    }

    if (installedModelSelect) {
        installedModelSelect.addEventListener("change", () => {
            if (modelNameInput) {
                modelNameInput.value = installedModelSelect.value;
                refreshLanguageCapabilities(modelNameInput.value);
            }
        });
    }

    if (offlineModeToggle) {
        offlineModeToggle.addEventListener("change", async () => {
            const nextOffline = Boolean(offlineModeToggle.checked);
            state.offlineMode = nextOffline;
            state.settings.offlineMode = nextOffline;
            saveSettings();
            updateNetworkStatusPill();

            if (window.location.protocol !== "file:" && state.authenticated) {
                const apiBase = getApiBase();
                try {
                    await fetch(`${apiBase}/api/system/settings`, {
                        method: "PATCH",
                        headers: { "Content-Type": "application/json" },
                        credentials: "include",
                        body: JSON.stringify({ offlineMode: nextOffline })
                    });
                } catch (err) {}
            }
            if (settingsFeedback) {
                settingsFeedback.textContent = nextOffline
                    ? "Offline Mode enabled: strictly local LLM, voice, memory, and cached assets only."
                    : "Offline Mode disabled (Online capabilities allowed when connected).";
            }
        });
    }

    // Settings Modal
    function openSettingsModal(initialTab = "engine") {
        engineModeInput.value = state.settings.mode;
        apiBaseInput.value = state.settings.apiBase;
        modelNameInput.value = state.settings.model;
        if (offlineModeToggle) offlineModeToggle.checked = Boolean(state.offlineMode || state.settings.offlineMode);
        if (preferredLangSelect) {
            preferredLangSelect.value = state.settings.preferredLang || "auto";
        }
        systemPromptInput.value = state.settings.systemPrompt;
        settingsFeedback.textContent = "";
        if (memoryFeedback) memoryFeedback.textContent = "";
        settingsModal.classList.add("open");
        switchSettingsTab(initialTab === "memory" ? "memory" : "engine");
        renderHardwareAndModels(state.hardware, { connected: state.aiConnected, models: state.installedModels, modelDetails: state.modelDetails, embedReady: true }, modelNameInput.value);
        loadSystemStatus();
        refreshLanguageCapabilities(modelNameInput.value);
    }

    if (networkStatusPill) {
        networkStatusPill.addEventListener("click", () => openSettingsModal("engine"));
    }

    [settingsBtn, topbarSettingsBtn, connectionPill, bannerSettingsBtn].forEach((el) => {
        if (el) el.addEventListener("click", () => openSettingsModal("engine"));
    });
    if (closeSettingsBtn) closeSettingsBtn.addEventListener("click", () => settingsModal.classList.remove("open"));
    if (settingsModal) {
        settingsModal.addEventListener("click", (e) => {
            if (e.target === settingsModal) settingsModal.classList.remove("open");
        });
    }

    if (settingsForm) {
        settingsForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const cleanBase = apiBaseInput.value.trim();
            const isOff = Boolean(offlineModeToggle ? offlineModeToggle.checked : state.offlineMode);
            if (isOff && !isLoopbackUrl(cleanBase)) {
                if (settingsFeedback) {
                    settingsFeedback.textContent = "Offline Mode requires a local address (leave blank or use 127.0.0.1 / localhost).";
                }
                return;
            }
            const chosenModel = modelNameInput.value.trim();
            state.offlineMode = isOff;
            state.settings = {
                mode: engineModeInput.value,
                apiBase: cleanBase,
                model: chosenModel,
                preferredLang: preferredLangSelect ? preferredLangSelect.value : state.settings.preferredLang || "auto",
                offlineMode: isOff,
                systemPrompt: systemPromptInput.value.trim()
            };
            saveSettings();
            updateNetworkStatusPill();
            if (chatLangSelect) chatLangSelect.value = state.settings.preferredLang;
            if (voiceController && typeof voiceController.setPreferredChatLang === "function") {
                voiceController.setPreferredChatLang(state.settings.preferredLang);
            }
            if (window.location.protocol !== "file:" && state.authenticated) {
                const apiBase = cleanBase.replace(/\/$/, "");
                try {
                    const sysRes = await fetch(`${apiBase}/api/system/settings`, {
                        method: "PATCH",
                        headers: { "Content-Type": "application/json" },
                        credentials: "include",
                        body: JSON.stringify({ offlineMode: isOff, preferredModel: chosenModel })
                    });
                    if (!sysRes.ok) {
                        const errD = await sysRes.json().catch(() => ({}));
                        if (settingsFeedback) settingsFeedback.textContent = errD.error || "Failed to save system settings.";
                        return;
                    }
                } catch (err) {}
            }
            settingsModal.classList.remove("open");
            await verifySessionAndConnection();
        });
    }

    if (testConnectionBtn) {
        testConnectionBtn.addEventListener("click", async () => {
            const mode = engineModeInput.value;
            const base = apiBaseInput.value.trim().replace(/\/$/, "");
            settingsFeedback.textContent = "Testing connection...";

            try {
                const probeUrl = mode === "ollama"
                    ? `${base || "http://127.0.0.1:11434"}/api/tags`
                    : `${base}/api/auth/me`;
                const res = await fetch(probeUrl, { credentials: mode === "backend" ? "include" : "omit" });
                settingsFeedback.textContent = res.ok
                    ? `Connection succeeded (HTTP ${res.status}).`
                    : `Server responded with HTTP ${res.status}.`;
            } catch (err) {
                settingsFeedback.textContent = "Unable to connect to the configured endpoint.";
            }
        });
    }

    // Help & About Modal
    if (helpBtn && helpModal) {
        helpBtn.addEventListener("click", () => helpModal.classList.add("open"));
    }
    if (closeHelpBtn && helpModal) {
        closeHelpBtn.addEventListener("click", () => helpModal.classList.remove("open"));
    }
    if (helpModal) {
        helpModal.addEventListener("click", (e) => {
            if (e.target === helpModal) helpModal.classList.remove("open");
        });
    }
    if (openSettingsFromHelpBtn && helpModal) {
        openSettingsFromHelpBtn.addEventListener("click", () => {
            helpModal.classList.remove("open");
            openSettingsModal();
        });
    }

    function setSysStatusCard(valEl, subEl, text, tone, detailText) {
        if (valEl) {
            valEl.textContent = text;
            valEl.className = `sys-status-val ${tone || ""}`.trim();
        }
        if (subEl && detailText !== undefined) {
            subEl.textContent = detailText;
        }
    }

    async function refreshSystemStatusDashboard(options = {}) {
        const probeSms = Boolean(options.probeSms);
        const onlineNow = Boolean(navigator.onLine);
        setSysStatusCard(
            sysStatFrontend,
            sysStatFrontendSub,
            "Ready",
            "ok",
            document.readyState === "complete" ? "UI & local assets active" : "Loading interface"
        );
        setSysStatusCard(
            sysStatInternet,
            sysStatInternetSub,
            onlineNow ? "Connected" : "Offline",
            onlineNow ? "ok" : "warn",
            state.offlineMode ? "Offline Lock active (100% local)" : (onlineNow ? "Network adapter active" : "No internet connection")
        );

        const apiBase = getApiBase();
        if (window.location.protocol === "file:") {
            setSysStatusCard(sysStatBackend, sysStatBackendSub, "Stopped", "err", "Open via http://127.0.0.1:8000/chat.html");
            setSysStatusCard(sysStatLocalAi, sysStatLocalAiSub, "Error", "err", "Backend required");
            setSysStatusCard(sysStatOllama, sysStatOllamaSub, "Disconnected", "err", "Start Ollama & FastAPI");
            setSysStatusCard(sysStatModel, sysStatModelSub, "Missing", "err", "Backend required");
            setSysStatusCard(sysStatDb, sysStatDbSub, "Error", "err", "Local FastAPI offline");
            setSysStatusCard(sysStatSos, sysStatSosSub, "Error", "err", "Server storage offline");
            setSysStatusCard(sysStatContacts, sysStatContactsSub, "Not Configured", "warn", "Backend offline");
            setSysStatusCard(sysStatLocation, sysStatLocationSub, navigator.geolocation ? "Browser API Ready" : "Unavailable", navigator.geolocation ? "warn" : "err", "Click Safety -> Location");
            setSysStatusCard(sysStatComms, sysStatCommsSub, "Not Configured", "warn", "Start FastAPI to check channels");
            setSysStatusCard(sysStatSmsDevice, sysStatSmsDeviceSub, "Disconnected", "err", "Backend offline");
            setSysStatusCard(sysStatLastSmsAttempt, sysStatLastSmsAttemptSub, "None yet", "warn", "Backend offline");
            setSysStatusCard(sysStatLastSmsResult, sysStatLastSmsResultSub, "Unavailable", "warn", "Backend offline");
            setSysStatusCard(sysStatLocDelivery, sysStatLocDeliverySub, "Not Yet Sent", "warn", "Backend offline");
            return;
        }

        if (refreshSystemStatusBtn) {
            refreshSystemStatusBtn.disabled = true;
            refreshSystemStatusBtn.innerHTML = `<i class="fa-solid fa-rotate fa-spin"></i> Checking...`;
        }

        try {
            const url = state.authenticated
                ? `${apiBase}/api/system/status${probeSms ? "?probe_sms=true" : ""}`
                : `${apiBase}/api/health`;
            const res = await fetch(url, { credentials: "include", cache: "no-store" });
            if (!res.ok) {
                throw new Error(`HTTP ${res.status}`);
            }
            const data = await res.json();
            const ol = (data && data.ollama) || {};
            const olConnected = Boolean(ol.connected);
            const installedList = Array.isArray(ol.models) ? ol.models : [];
            const activeModel = state.settings.model || data.activeModel || ol.activeModel || "";
            const hasModels = installedList.length > 0;
            const modelAvailable = Boolean(
                olConnected && activeModel && (installedList.includes(activeModel) || Boolean(data.selectedModelAvailable && !state.settings.model))
            );
            const dbOk = Boolean(data.databaseReady);

            setSysStatusCard(
                sysStatBackend,
                sysStatBackendSub,
                "Running",
                "ok",
                `${window.location.host || "127.0.0.1:8000"} (FastAPI)`
            );
            setSysStatusCard(
                sysStatOllama,
                sysStatOllamaSub,
                olConnected ? "Connected" : "Disconnected",
                olConnected ? "ok" : "err",
                olConnected ? `${installedList.length} local model(s) loaded` : (ol.error || "Run `ollama serve` locally")
            );
            setSysStatusCard(
                sysStatModel,
                sysStatModelSub,
                modelAvailable ? "Available" : "Missing",
                modelAvailable ? "ok" : "err",
                activeModel
                    ? (modelAvailable ? activeModel : `${activeModel} not found locally`)
                    : "No chat model installed"
            );
            setSysStatusCard(
                sysStatLocalAi,
                sysStatLocalAiSub,
                olConnected && modelAvailable ? "Ready" : "Error",
                olConnected && modelAvailable ? "ok" : "err",
                olConnected && modelAvailable
                    ? `Offline inference ready (${activeModel})`
                    : (olConnected ? `Model '${activeModel || "default"}' missing` : (ol.error || "Ollama disconnected"))
            );
            setSysStatusCard(
                sysStatDb,
                sysStatDbSub,
                dbOk ? "Ready" : "Error",
                dbOk ? "ok" : "err",
                dbOk ? "SQLite chats, memory & SOS active" : "Database check failed"
            );

            // Propagate recovered Ollama state smoothly back to header indicator
            if (olConnected && modelAvailable) {
                state.aiConnected = true;
                state.installedModels = installedList;
                if (!state.settings.model && ol.activeModel) {
                    state.reportedModel = ol.activeModel;
                    updateModelBadge();
                }
                setConnectionStatus(true, "Local AI Ready", false, "Local AI Ready");
            } else {
                state.aiConnected = false;
                setConnectionStatus(
                    false,
                    olConnected ? `Selected model '${activeModel}' not found locally.` : (ol.error || "Local AI model is not running."),
                    false,
                    olConnected ? "Model Missing" : "Local AI Stopped"
                );
            }

            if (state.authenticated) {
                const comms = data.emergencyComms || {};
                const sosStateStr = data.sosState || (dbOk ? "Ready" : "Error");
                const sosFullyReady = Boolean(data.sosSystemReady);
                setSysStatusCard(
                    sysStatSos,
                    sysStatSosSub,
                    sosStateStr,
                    sosStateStr === "Error" ? "err" : (sosStateStr === "Active" ? "warn" : (sosFullyReady ? "ok" : "warn")),
                    sosStateStr === "Active"
                        ? "Dispatching SOS alerts..."
                        : (sosFullyReady ? "Local capture + Android SMS gateway ready" : "Local SOS ready (check Android gateway for remote SMS)")
                );

                const totalContacts = Number(comms.contactsCount || 0);
                const selContacts = Number(data.selectedContactsCount ?? comms.selectedContactsCount ?? totalContacts);
                setSysStatusCard(
                    sysStatContacts,
                    sysStatContactsSub,
                    totalContacts > 0 ? "Configured" : "Not Configured",
                    totalContacts > 0 ? (selContacts > 0 ? "ok" : "warn") : "warn",
                    totalContacts > 0 ? `${selContacts} of ${totalContacts} selected for SOS` : "Add contacts in Safety & Covert SOS"
                );

                let commsTone = "warn";
                if (comms.status === "Connected") commsTone = "ok";
                else if (comms.status === "Disconnected" || String(comms.status || "").includes("Unreachable")) commsTone = "err";
                setSysStatusCard(
                    sysStatComms,
                    sysStatCommsSub,
                    comms.status || "Not Configured",
                    commsTone,
                    comms.detail || "Configure Android SMS Gateway or GSM port"
                );

                const smsDevConnected = Boolean(data.smsDeviceConnected);
                const smsCardVal = data.smsDeviceStatus || (smsDevConnected ? "Connected" : "Disconnected");
                setSysStatusCard(
                    sysStatSmsDevice,
                    sysStatSmsDeviceSub,
                    smsCardVal,
                    smsDevConnected ? "ok" : "err",
                    comms.hasSmsBridge ? (comms.detail || "Gateway checked") : "No Android SMS Gateway URL configured"
                );

                const attemptStr = data.lastSmsAttempt || "None yet";
                setSysStatusCard(
                    sysStatLastSmsAttempt,
                    sysStatLastSmsAttemptSub,
                    attemptStr,
                    attemptStr === "None yet" ? "warn" : "ok",
                    `Saved contacts: ${Number(comms.contactsCount || 0)}`
                );

                const resStr = data.lastSmsResult || "No attempt recorded";
                let resTone = "warn";
                if (resStr.includes("Confirmed") || resStr.includes("Delivery Report Received")) resTone = "ok";
                else if (resStr.includes("Failed")) resTone = "err";
                setSysStatusCard(
                    sysStatLastSmsResult,
                    sysStatLastSmsResultSub,
                    resStr,
                    resTone,
                    resStr.includes("Unknown") || resStr.includes("Submitted")
                        ? "Submitted to Android; confirm receipt on recipient phone"
                        : "Actual last gateway outcome"
                );

                const loc = data.location || {};
                const locAvail = loc.status === "current" || loc.status === "last_known";
                const locCap = data.locationCaptureStatus || (locAvail ? "Available" : "Unavailable");
                const locDetail = locAvail && typeof loc.latitude === "number"
                    ? `${loc.status === "current" ? "Current" : "Last known"}: ${loc.latitude.toFixed(4)}, ${loc.longitude.toFixed(4)}`
                    : (navigator.geolocation ? "Open Safety or trigger SOS to capture" : "No device location fix");
                setSysStatusCard(sysStatLocation, sysStatLocationSub, locCap, locAvail ? "ok" : "warn", locDetail);

                const locDeliv = data.locationDeliveryStatus || "Not Yet Sent";
                let locDelivTone = "warn";
                if (locDeliv.includes("Included")) locDelivTone = "ok";
                else if (locDeliv.includes("Failed")) locDelivTone = "err";
                setSysStatusCard(
                    sysStatLocDelivery,
                    sysStatLocDeliverySub,
                    locDeliv,
                    locDelivTone,
                    locAvail ? "Coordinates ready for alert SMS" : "Capture location first"
                );
            } else {
                setSysStatusCard(sysStatSos, sysStatSosSub, dbOk ? "Ready" : "Error", dbOk ? "ok" : "err", "Authenticate to check SMS channels & history");
                setSysStatusCard(sysStatContacts, sysStatContactsSub, "Not Configured", "warn", "Sign in to view contacts");
                setSysStatusCard(sysStatLocation, sysStatLocationSub, navigator.geolocation ? "Browser API Ready" : "Unavailable", "warn", "Sign in to load saved location");
                setSysStatusCard(sysStatComms, sysStatCommsSub, "Sign In Required", "warn", "Configured per user profile");
                setSysStatusCard(sysStatSmsDevice, sysStatSmsDeviceSub, "Disconnected", "warn", "Sign in required");
                setSysStatusCard(sysStatLastSmsAttempt, sysStatLastSmsAttemptSub, "Sign In Required", "warn", "");
                setSysStatusCard(sysStatLastSmsResult, sysStatLastSmsResultSub, "Sign In Required", "warn", "");
                setSysStatusCard(sysStatLocDelivery, sysStatLocDeliverySub, "Sign In Required", "warn", "");
            }
        } catch (err) {
            setSysStatusCard(sysStatBackend, sysStatBackendSub, "Stopped", "err", "FastAPI server unreachable");
            setSysStatusCard(sysStatOllama, sysStatOllamaSub, "Disconnected", "err", "Cannot reach via backend");
            setSysStatusCard(sysStatModel, sysStatModelSub, "Missing", "err", "Backend offline");
            setSysStatusCard(sysStatLocalAi, sysStatLocalAiSub, "Error", "err", "Backend offline");
            setSysStatusCard(sysStatDb, sysStatDbSub, "Error", "err", "Backend offline");
            setSysStatusCard(sysStatSos, sysStatSosSub, "Error", "err", "Start FastAPI via START_ECHOMIND_OFFLINE.bat");
            setSysStatusCard(sysStatContacts, sysStatContactsSub, "Not Configured", "warn", "Backend offline");
            setSysStatusCard(sysStatLocation, sysStatLocationSub, "Unavailable", "warn", "Backend offline");
            setSysStatusCard(sysStatComms, sysStatCommsSub, "Not Configured", "warn", "Backend offline");
            setSysStatusCard(sysStatSmsDevice, sysStatSmsDeviceSub, "Disconnected", "err", "Backend offline");
            setSysStatusCard(sysStatLastSmsAttempt, sysStatLastSmsAttemptSub, "Unavailable", "warn", "Backend offline");
            setSysStatusCard(sysStatLastSmsResult, sysStatLastSmsResultSub, "Unavailable", "warn", "Backend offline");
            setSysStatusCard(sysStatLocDelivery, sysStatLocDeliverySub, "Unavailable", "warn", "Backend offline");
        } finally {
            if (systemStatusUpdatedAt) {
                systemStatusUpdatedAt.textContent = `Checked ${new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}`;
            }
            if (refreshSystemStatusBtn) {
                refreshSystemStatusBtn.disabled = false;
                refreshSystemStatusBtn.innerHTML = `<i class="fa-solid fa-rotate"></i> Refresh Status`;
            }
        }
    }

    if (systemStatusBtn && systemStatusModal) {
        systemStatusBtn.addEventListener("click", () => {
            systemStatusModal.classList.add("open");
            refreshSystemStatusDashboard({ probeSms: true });
        });
    }
    if (closeSystemStatusBtn && systemStatusModal) {
        closeSystemStatusBtn.addEventListener("click", () => systemStatusModal.classList.remove("open"));
    }
    if (systemStatusModal) {
        systemStatusModal.addEventListener("click", (e) => {
            if (e.target === systemStatusModal) systemStatusModal.classList.remove("open");
        });
    }
    if (refreshSystemStatusBtn) {
        refreshSystemStatusBtn.addEventListener("click", () => refreshSystemStatusDashboard({ probeSms: true }));
    }
    if (openSosFromStatusBtn) {
        openSosFromStatusBtn.addEventListener("click", () => {
            if (systemStatusModal) systemStatusModal.classList.remove("open");
            if (sosController && typeof sosController.open === "function") {
                sosController.open("contacts");
            }
        });
    }

    if (topbarModelSelect) {
        syncTopbarModelSelect();
        topbarModelSelect.addEventListener("change", async () => {
            const chosen = topbarModelSelect.value.trim();
            state.settings.model = chosen;
            saveSettings();
            updateModelBadge();
            refreshLanguageCapabilities(chosen);
            if (window.location.protocol !== "file:" && state.authenticated) {
                try {
                    await fetch(`${getApiBase()}/api/system/settings`, {
                        method: "PATCH",
                        headers: { "Content-Type": "application/json" },
                        credentials: "include",
                        body: JSON.stringify({ preferredModel: chosen })
                    });
                } catch (err) {}
            }
        });
    }

    document.addEventListener("keydown", (e) => {
        if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "b") {
            e.preventDefault();
            if (isDesktopLayout()) {
                setSidebarOpen(document.body.classList.contains("sidebar-collapsed"));
            } else {
                setSidebarOpen(!sidebar.classList.contains("open"));
            }
            return;
        }
        if (e.key === "Escape") {
            if (voiceController) {
                voiceController.stopListening();
                voiceController.stopSpeaking();
                if (voiceController.isVoiceModeOpen()) {
                    voiceController.closeVoiceMode();
                }
            }
            if (knowledgeController && typeof knowledgeController.isOpen === "function" && knowledgeController.isOpen()) {
                knowledgeController.close();
            }
            if (labController && typeof labController.isOpen === "function" && labController.isOpen()) {
                labController.close();
            }
            if (workspaceController && typeof workspaceController.isOpen === "function" && workspaceController.isOpen()) {
                workspaceController.close();
            }
            if (sosController && typeof sosController.isCountdownOpen === "function" && sosController.isCountdownOpen()) {
                sosController.cancelCountdown();
            }
            if (sosController && typeof sosController.isOpen === "function" && sosController.isOpen()) {
                sosController.close();
            }
            if (studyController && typeof studyController.isOpen === "function" && studyController.isOpen()) {
                studyController.close();
            }
            closeConvMenu();
            if (settingsModal) settingsModal.classList.remove("open");
            if (helpModal) helpModal.classList.remove("open");
            if (systemStatusModal) systemStatusModal.classList.remove("open");
            const ipm = document.getElementById("installPwaModal");
            if (ipm) ipm.classList.remove("open");
            closeDeleteConfirm();
            closeMobileSidebarOnly();
        }
    });

    if (searchInput) {
        searchInput.addEventListener("keydown", (e) => {
            if (e.key === "Escape" && searchInput.value) {
                searchInput.value = "";
                state.searchQuery = "";
                renderSidebarThreads();
            }
        });
    }

    function syncComposerSpacing() {
        if (!composerDock) return;
        const rect = composerDock.getBoundingClientRect();
        if (rect.height > 0) {
            document.documentElement.style.setProperty("--composer-half-h", `${Math.ceil(rect.height / 2)}px`);
        }
    }

    if (bannerCloseBtn && backendBanner) {
        bannerCloseBtn.addEventListener("click", () => {
            backendBanner.hidden = true;
        });
    }

    if (typeof ResizeObserver !== "undefined" && composerDock) {
        const ro = new ResizeObserver(syncComposerSpacing);
        ro.observe(composerDock);
    }
    window.addEventListener("online", () => {
        updateNetworkStatusPill();
        if (systemStatusModal && systemStatusModal.classList.contains("open")) {
            refreshSystemStatusDashboard({ probeSms: false });
        }
    });
    window.addEventListener("offline", () => {
        updateNetworkStatusPill();
        if (systemStatusModal && systemStatusModal.classList.contains("open")) {
            refreshSystemStatusDashboard({ probeSms: false });
        }
    });

    // Graceful background recovery if Ollama or FastAPI stops and restarts
    setInterval(async () => {
        if (document.hidden || window.location.protocol === "file:") return;
        if (state.authenticated && state.aiConnected) return;
        try {
            const res = await fetch(`${getApiBase()}/api/health`, { credentials: "include", cache: "no-store" });
            if (res.ok) {
                if (!state.authenticated) {
                    await verifySessionAndConnection();
                } else {
                    const hData = await res.json();
                    const ol = hData && hData.ollama;
                    if (ol && ol.connected && Array.isArray(ol.models) && ol.models.length > 0) {
                        state.aiConnected = true;
                        state.installedModels = ol.models;
                        if (!state.settings.model && ol.activeModel) {
                            state.reportedModel = ol.activeModel;
                            updateModelBadge();
                        }
                        setConnectionStatus(true, "Local AI Ready", false, "Local AI Ready");
                    }
                }
                if (systemStatusModal && systemStatusModal.classList.contains("open")) {
                    refreshSystemStatusDashboard({ probeSms: false });
                }
            }
        } catch (err) {}
    }, 10000);
    window.addEventListener("resize", syncComposerSpacing);
    syncComposerSpacing();

    if ("serviceWorker" in navigator && window.location.protocol !== "file:") {
        navigator.serviceWorker.register("sw.js").catch(() => {});
    }

    // Keep chat viewport matched to visualViewport when mobile soft keyboard opens/closes
    function syncMobileViewportHeight() {
        const vh = window.visualViewport ? window.visualViewport.height : window.innerHeight;
        if (vh > 200) {
            document.documentElement.style.setProperty("--app-vh", `${Math.round(vh)}px`);
        }
    }
    if (window.visualViewport) {
        window.visualViewport.addEventListener("resize", syncMobileViewportHeight);
        window.visualViewport.addEventListener("scroll", syncMobileViewportHeight);
    }
    window.addEventListener("resize", syncMobileViewportHeight);
    window.addEventListener("orientationchange", () => setTimeout(syncMobileViewportHeight, 120));
    syncMobileViewportHeight();

    // Cross-device Laptop <-> Phone real-time conversation sync (same SQLite backend)
    let crossDeviceSyncBusy = false;
    async function refreshCrossDeviceSync() {
        if (crossDeviceSyncBusy || document.hidden || window.location.protocol === "file:") return;
        if (!state.authenticated || state.isGenerating) return;
        crossDeviceSyncBusy = true;
        try {
            const activeBefore = state.activeThreadId;
            await syncServerConversationsIfAvailable(getApiBase(), { silent: true });
            if (activeBefore && activeBefore === state.activeThreadId && !state.isGenerating) {
                const res = await fetch(`${getApiBase()}/api/conversations/${encodeURIComponent(activeBefore)}`, {
                    method: "GET",
                    headers: { Accept: "application/json" },
                    credentials: "include",
                    cache: "no-store"
                });
                if (res.ok && (res.headers.get("content-type") || "").includes("application/json")) {
                    const data = await res.json();
                    const conv = data && data.conversation;
                    if (conv && conv.id === state.activeThreadId && !state.isGenerating) {
                        const local = state.threads.find((t) => t.id === conv.id);
                        const localLen = local && Array.isArray(local.messages) ? local.messages.length : 0;
                        const remoteLen = Array.isArray(conv.messages) ? conv.messages.length : 0;
                        const localLast = localLen ? String(local.messages[localLen - 1].content || "") : "";
                        const remoteLast = remoteLen ? String(conv.messages[remoteLen - 1].content || "") : "";
                        if (!local || localLen !== remoteLen || localLast !== remoteLast || local.title !== conv.title) {
                            const idx = state.threads.findIndex((t) => t.id === conv.id);
                            if (idx >= 0) state.threads[idx] = { ...state.threads[idx], ...conv };
                            else state.threads.unshift(conv);
                            saveUserThreads();
                            renderSidebarThreads();
                            renderMessages();
                        }
                    }
                }
            }
        } catch (_e) {
        } finally {
            crossDeviceSyncBusy = false;
        }
    }
    document.addEventListener("visibilitychange", () => {
        if (!document.hidden) refreshCrossDeviceSync();
    });
    window.addEventListener("focus", refreshCrossDeviceSync);
    setInterval(refreshCrossDeviceSync, 18000);

    // PWA Install Prompt + Smart Android/iOS/Desktop Guide Modal & ?open=safety shortcut
    const installPwaBtn = document.getElementById("installPwaBtn");
    const installPwaModal = document.getElementById("installPwaModal");
    const closeInstallPwaBtn = document.getElementById("closeInstallPwaBtn");
    const installPwaNativeBox = document.getElementById("installPwaNativeBox");
    const installPwaConfirmBtn = document.getElementById("installPwaConfirmBtn");
    const installPwaGuideSteps = document.getElementById("installPwaGuideSteps");
    const installPwaSecureNote = document.getElementById("installPwaSecureNote");
    let deferredInstallPrompt = null;

    const isStandaloneApp = () =>
        window.matchMedia("(display-mode: standalone)").matches ||
        window.navigator.standalone === true;

    const syncInstallButtonVisibility = () => {
        if (!installPwaBtn) return;
        installPwaBtn.hidden = isStandaloneApp();
    };
    syncInstallButtonVisibility();

    const populateInstallGuide = () => {
        if (!installPwaGuideSteps) return;
        if (installPwaNativeBox) installPwaNativeBox.hidden = !deferredInstallPrompt;

        const ua = navigator.userAgent || "";
        const isIOS = /iPad|iPhone|iPod/.test(ua) && !window.MSStream;
        const isAndroid = /Android/i.test(ua);

        if (isIOS) {
            installPwaGuideSteps.innerHTML =
                "<strong>iPhone / iPad (Safari):</strong>" +
                "<ol><li>Tap the <strong>Share</strong> icon in Safari's toolbar.</li>" +
                "<li>Scroll down and tap <strong>Add to Home Screen</strong>.</li>" +
                "<li>Tap <strong>Add</strong> to launch EchoMind AI full-screen.</li></ol>";
        } else if (isAndroid) {
            installPwaGuideSteps.innerHTML =
                "<strong>Android (Chrome / Edge):</strong>" +
                "<ol><li>Tap the browser menu <strong>(&vellip;)</strong> in the top-right corner.</li>" +
                "<li>Tap <strong>Install app</strong> or <strong>Add to Home screen</strong>.</li>" +
                "<li>Confirm <strong>Install</strong> to place EchoMind AI in your app drawer.</li></ol>";
        } else {
            installPwaGuideSteps.innerHTML =
                "<strong>Windows / Desktop (Chrome / Edge):</strong>" +
                "<ol><li>Click the <strong>Install</strong> icon inside the browser address bar (or menu &rarr; Apps &rarr; Install EchoMind AI).</li>" +
                "<li>To install on your phone, open the <code>https://YOUR_LAPTOP_IP:8000/chat.html</code> address printed by <code>START_ECHOMIND_HTTPS.bat</code>.</li></ol>";
        }

        if (installPwaSecureNote) {
            if (!window.isSecureContext) {
                installPwaSecureNote.hidden = false;
                installPwaSecureNote.textContent =
                    "Heads up: This page is on plain HTTP. Microphone capture, GPS & full PWA install on phones require HTTPS via START_ECHOMIND_HTTPS.bat.";
            } else {
                installPwaSecureNote.hidden = true;
            }
        }
    };

    const runNativeInstall = async () => {
        if (!deferredInstallPrompt) return false;
        try {
            deferredInstallPrompt.prompt();
            const choice = await deferredInstallPrompt.userChoice;
            deferredInstallPrompt = null;
            if (installPwaNativeBox) installPwaNativeBox.hidden = true;
            if (choice && choice.outcome === "accepted") {
                if (installPwaModal) installPwaModal.classList.remove("open");
                if (installPwaBtn) installPwaBtn.hidden = true;
            }
            return true;
        } catch (_e) {
            deferredInstallPrompt = null;
            return false;
        }
    };

    window.addEventListener("beforeinstallprompt", (evt) => {
        evt.preventDefault();
        deferredInstallPrompt = evt;
        syncInstallButtonVisibility();
        if (installPwaNativeBox) installPwaNativeBox.hidden = false;
    });
    window.addEventListener("appinstalled", () => {
        deferredInstallPrompt = null;
        if (installPwaBtn) installPwaBtn.hidden = true;
        if (installPwaModal) installPwaModal.classList.remove("open");
    });
    if (installPwaBtn) {
        installPwaBtn.addEventListener("click", async () => {
            closeMobileSidebarOnly();
            populateInstallGuide();
            if (installPwaModal) installPwaModal.classList.add("open");
        });
    }
    if (installPwaConfirmBtn) {
        installPwaConfirmBtn.addEventListener("click", runNativeInstall);
    }
    if (closeInstallPwaBtn && installPwaModal) {
        closeInstallPwaBtn.addEventListener("click", () => installPwaModal.classList.remove("open"));
        installPwaModal.addEventListener("click", (evt) => {
            if (evt.target === installPwaModal) installPwaModal.classList.remove("open");
        });
    }
    try {
        const qp = new URLSearchParams(window.location.search);
        if (qp.get("open") === "safety") {
            setTimeout(() => {
                const safetyBtn = document.getElementById("safetyCenterBtn");
                if (safetyBtn) safetyBtn.click();
            }, 350);
        }
    } catch (_e) {}

    updateNetworkStatusPill();
    updateSendButtonDisabled();
    renderSidebarThreads();
    renderMessages();
    verifySessionAndConnection();
    chatInput.focus();
}

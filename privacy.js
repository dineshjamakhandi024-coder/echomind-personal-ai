/**
 * EchoMind AI — Privacy & Security Center Controller
 */
(() => {
    "use strict";

    const starsCanvas = document.getElementById("privacyStars");
    if (starsCanvas) {
        const ctx = starsCanvas.getContext("2d");
        const resize = () => {
            starsCanvas.width = window.innerWidth;
            starsCanvas.height = window.innerHeight;
            if (!ctx) return;
            ctx.clearRect(0, 0, starsCanvas.width, starsCanvas.height);
            for (let i = 0; i < 110; i++) {
                ctx.fillStyle = `rgba(186, 230, 253, ${0.18 + Math.random() * 0.45})`;
                ctx.beginPath();
                ctx.arc(Math.random() * starsCanvas.width, Math.random() * starsCanvas.height, 0.7 + Math.random() * 1.1, 0, Math.PI * 2);
                ctx.fill();
            }
        };
        resize();
        window.addEventListener("resize", resize);
    }

    const userBadge = document.getElementById("privacyUserBadge");
    const logoutBtn = document.getElementById("logoutBtn");
    const revokeAllSessionsBtn = document.getElementById("revokeAllSessionsBtn");
    const accEmail = document.getElementById("accEmail");
    const accHash = document.getElementById("accHash");
    const accSessionAuth = document.getElementById("accSessionAuth");
    const accIdleTimeout = document.getElementById("accIdleTimeout");
    const accSessionCount = document.getElementById("accSessionCount");
    const accLastActive = document.getElementById("accLastActive");

    const aiOfflineMode = document.getElementById("aiOfflineMode");
    const aiLoopback = document.getElementById("aiLoopback");
    const aiConnected = document.getElementById("aiConnected");
    const aiActiveModel = document.getElementById("aiActiveModel");
    const aiEmbedModel = document.getElementById("aiEmbedModel");
    const aiAssetsReady = document.getElementById("aiAssetsReady");

    const convCountBadge = document.getElementById("convCountBadge");
    const docCountBadge = document.getElementById("docCountBadge");
    const memCountBadge = document.getElementById("memCountBadge");
    const conversationsList = document.getElementById("conversationsList");
    const documentsList = document.getElementById("documentsList");
    const memoriesList = document.getElementById("memoriesList");

    const clearAllConvsBtn = document.getElementById("clearAllConvsBtn");
    const clearAllDocsBtn = document.getElementById("clearAllDocsBtn");
    const clearAllMemsBtn = document.getElementById("clearAllMemsBtn");
    const privMemoryToggle = document.getElementById("privMemoryToggle");
    const eraseAllDataBtn = document.getElementById("eraseAllDataBtn");
    const privacyStatusMsg = document.getElementById("privacyStatusMsg");

    const confirmModal = document.getElementById("privConfirmModal");
    const confirmTitle = document.getElementById("privConfirmTitle");
    const confirmText = document.getElementById("privConfirmText");
    const closeConfirmBtn = document.getElementById("privCloseConfirmBtn");
    const cancelConfirmBtn = document.getElementById("privCancelConfirmBtn");
    const execConfirmBtn = document.getElementById("privExecConfirmBtn");

    let pendingAction = null;
    let idleTimeoutMs = 30 * 60 * 1000;
    let lastActivityAt = Date.now();

    function formatDate(ms) {
        if (!ms) return "—";
        try {
            return new Date(ms).toLocaleString();
        } catch (err) {
            return "—";
        }
    }

    function openConfirm(title, text, onConfirm) {
        pendingAction = onConfirm;
        if (confirmTitle) confirmTitle.textContent = title;
        if (confirmText) confirmText.textContent = text;
        if (confirmModal) confirmModal.classList.add("open");
    }

    function closeConfirm() {
        pendingAction = null;
        if (confirmModal) confirmModal.classList.remove("open");
    }

    if (closeConfirmBtn) closeConfirmBtn.addEventListener("click", closeConfirm);
    if (cancelConfirmBtn) cancelConfirmBtn.addEventListener("click", closeConfirm);
    if (execConfirmBtn) {
        execConfirmBtn.addEventListener("click", async () => {
            const fn = pendingAction;
            closeConfirm();
            if (typeof fn === "function") await fn();
        });
    }

    async function performLogout(reasonParam) {
        try {
            await fetch("/api/auth/logout", { method: "POST", credentials: "include" });
        } catch (err) {}
        window.location.href = reasonParam ? `login.html?reason=${encodeURIComponent(reasonParam)}` : "login.html";
    }

    if (logoutBtn) logoutBtn.addEventListener("click", () => performLogout(""));

    // Activity monitoring for automatic inactivity logout
    ["mousemove", "keydown", "click", "scroll", "touchstart"].forEach((evt) => {
        window.addEventListener(evt, () => { lastActivityAt = Date.now(); }, { passive: true });
    });
    setInterval(() => {
        if (Date.now() - lastActivityAt > idleTimeoutMs) {
            performLogout("timeout");
        }
    }, 15000);

    async function loadOverview() {
        try {
            const res = await fetch("/api/privacy/overview", { credentials: "include" });
            if (res.status === 401 || res.status === 403) {
                window.location.href = "login.html?next=privacy.html";
                return;
            }
            const data = await res.json();
            if (!data || !data.ok) return;

            const acc = data.account || {};
            if (acc.idleTimeoutSec) idleTimeoutMs = acc.idleTimeoutSec * 1000;
            if (userBadge) userBadge.textContent = `${acc.name || "User"} (${acc.email || ""})`;
            if (accEmail) accEmail.textContent = acc.email || "—";
            if (accHash) accHash.textContent = acc.passwordHashing || "Argon2id";
            if (accSessionAuth) accSessionAuth.textContent = acc.sessionAuth || "HttpOnly Session Cookie";
            if (accIdleTimeout) accIdleTimeout.textContent = `${Math.round((acc.idleTimeoutSec || 1800) / 60)} minutes`;
            if (accSessionCount) accSessionCount.textContent = String(acc.activeSessionsCount || 1);
            if (accLastActive) accLastActive.textContent = formatDate(acc.lastActiveAt);

            const ai = data.localAi || {};
            if (aiOfflineMode) aiOfflineMode.textContent = ai.offlineMode ? "Enabled (Strict Local Only)" : "Disabled";
            if (aiLoopback) aiLoopback.textContent = ai.loopbackOnly ? "Local Loopback Only (127.0.0.1)" : "Custom URL";
            if (aiConnected) aiConnected.textContent = ai.aiConnected ? "Connected & Ready" : "Not Connected";
            if (aiActiveModel) aiActiveModel.textContent = ai.activeModel || "None selected";
            if (aiEmbedModel) aiEmbedModel.textContent = ai.embedModel || "Not installed";
            if (aiAssetsReady) aiAssetsReady.textContent = ai.localAssetsReady ? "Cached Locally" : "Incomplete";

            renderConversations(data.conversations || []);
            renderDocuments(data.documents || []);
            if (privMemoryToggle) privMemoryToggle.checked = data.memoryEnabled !== false;
            renderMemories(data.memories || []);
        } catch (err) {
            if (privacyStatusMsg) privacyStatusMsg.textContent = "Failed to load privacy overview from backend.";
        }
    }

    function renderConversations(items) {
        if (convCountBadge) convCountBadge.textContent = String(items.length);
        if (clearAllConvsBtn) clearAllConvsBtn.disabled = items.length === 0;
        if (!conversationsList) return;
        conversationsList.innerHTML = "";

        if (!items.length) {
            conversationsList.innerHTML = '<div class="empty-note">No stored conversations.</div>';
            return;
        }
        for (const conv of items) {
            const row = document.createElement("div");
            row.className = "item-row";
            row.innerHTML = `<div class="item-meta"><span class="item-title"></span><span class="item-sub"></span></div>`;
            row.querySelector(".item-title").textContent = conv.title || "Untitled Chat";
            row.querySelector(".item-sub").textContent = `${conv.messageCount || 0} messages • Updated ${formatDate(conv.updatedAt)}`;

            const del = document.createElement("button");
            del.type = "button";
            del.className = "mini-btn danger";
            del.textContent = "Delete";
            del.addEventListener("click", () => {
                openConfirm("Delete Conversation?", `Permanently delete "${conv.title || "this conversation"}"?`, async () => {
                    const r = await fetch(`/api/conversations/${encodeURIComponent(conv.id)}`, { method: "DELETE", credentials: "include" });
                    if (r.ok) {
                        if (privacyStatusMsg) privacyStatusMsg.textContent = "Conversation deleted.";
                        await loadOverview();
                    }
                });
            });
            row.appendChild(del);
            conversationsList.appendChild(row);
        }
    }

    function renderDocuments(items) {
        if (docCountBadge) docCountBadge.textContent = String(items.length);
        if (clearAllDocsBtn) clearAllDocsBtn.disabled = items.length === 0;
        if (!documentsList) return;
        documentsList.innerHTML = "";

        if (!items.length) {
            documentsList.innerHTML = '<div class="empty-note">No uploaded documents or vector embeddings stored.</div>';
            return;
        }
        for (const doc of items) {
            const row = document.createElement("div");
            row.className = "item-row";
            row.innerHTML = `<div class="item-meta"><span class="item-title"></span><span class="item-sub"></span></div>`;
            row.querySelector(".item-title").textContent = doc.filename;
            row.querySelector(".item-sub").textContent = `${doc.pageCount} pages • ${doc.chunkCount} chunks • Uploaded ${formatDate(doc.createdAt)}`;

            const del = document.createElement("button");
            del.type = "button";
            del.className = "mini-btn danger";
            del.textContent = "Delete";
            del.addEventListener("click", () => {
                openConfirm("Delete Document?", `Permanently delete "${doc.filename}" and all extracted vector chunks?`, async () => {
                    const r = await fetch(`/api/documents/${encodeURIComponent(doc.id)}`, { method: "DELETE", credentials: "include" });
                    if (r.ok) {
                        if (privacyStatusMsg) privacyStatusMsg.textContent = "Document and vectors deleted.";
                        await loadOverview();
                    }
                });
            });
            row.appendChild(del);
            documentsList.appendChild(row);
        }
    }

    function renderMemories(items) {
        if (memCountBadge) memCountBadge.textContent = String(items.length);
        if (clearAllMemsBtn) clearAllMemsBtn.disabled = items.length === 0;
        if (!memoriesList) return;
        memoriesList.innerHTML = "";

        if (!items.length) {
            memoriesList.innerHTML = '<div class="empty-note">No saved long-term memories.</div>';
            return;
        }
        for (const mem of items) {
            const row = document.createElement("div");
            row.className = "item-row";
            row.innerHTML = `<div class="item-meta"><span class="item-title"></span><span class="item-sub"></span></div>`;
            row.querySelector(".item-title").textContent = mem.content;
            row.querySelector(".item-sub").textContent = `${mem.category} • Created ${formatDate(mem.createdAt)}`;

            const del = document.createElement("button");
            del.type = "button";
            del.className = "mini-btn danger";
            del.textContent = "Delete";
            del.addEventListener("click", () => {
                openConfirm("Delete Memory?", `Permanently delete memory "${mem.content}"?`, async () => {
                    const r = await fetch(`/api/memories/${encodeURIComponent(mem.id)}`, { method: "DELETE", credentials: "include" });
                    if (r.ok) {
                        if (privacyStatusMsg) privacyStatusMsg.textContent = "Memory deleted.";
                        await loadOverview();
                    }
                });
            });
            row.appendChild(del);
            memoriesList.appendChild(row);
        }
    }

    if (privMemoryToggle) {
        privMemoryToggle.addEventListener("change", async () => {
            const r = await fetch("/api/memories/settings", {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                credentials: "include",
                body: JSON.stringify({ enabled: Boolean(privMemoryToggle.checked) })
            });
            if (r.ok && privacyStatusMsg) {
                privacyStatusMsg.textContent = privMemoryToggle.checked ? "Long-term memory enabled." : "Long-term memory paused.";
            }
        });
    }

    if (clearAllConvsBtn) {
        clearAllConvsBtn.addEventListener("click", () => {
            openConfirm("Clear All Conversations?", "Permanently delete ALL saved chats and messages from your account?", async () => {
                const r = await fetch("/api/conversations", { method: "DELETE", credentials: "include" });
                if (r.ok) {
                    if (privacyStatusMsg) privacyStatusMsg.textContent = "All conversations cleared.";
                    await loadOverview();
                }
            });
        });
    }

    if (clearAllDocsBtn) {
        clearAllDocsBtn.addEventListener("click", () => {
            openConfirm("Delete All Documents?", "Permanently delete ALL uploaded documents and extracted vector embeddings?", async () => {
                const r = await fetch("/api/documents", { method: "DELETE", credentials: "include" });
                if (r.ok) {
                    if (privacyStatusMsg) privacyStatusMsg.textContent = "All documents deleted.";
                    await loadOverview();
                }
            });
        });
    }

    if (clearAllMemsBtn) {
        clearAllMemsBtn.addEventListener("click", () => {
            openConfirm("Clear All Memories?", "Permanently delete ALL saved memories from your account?", async () => {
                const r = await fetch("/api/memories", { method: "DELETE", credentials: "include" });
                if (r.ok) {
                    if (privacyStatusMsg) privacyStatusMsg.textContent = "All memories cleared.";
                    await loadOverview();
                }
            });
        });
    }

    if (revokeAllSessionsBtn) {
        revokeAllSessionsBtn.addEventListener("click", () => {
            openConfirm("Revoke All Sessions?", "Sign out this device and all other active sessions immediately?", async () => {
                await fetch("/api/auth/logout-all", { method: "POST", credentials: "include" });
                window.location.href = "login.html";
            });
        });
    }

    if (eraseAllDataBtn) {
        eraseAllDataBtn.addEventListener("click", () => {
            openConfirm(
                "Erase All Stored Data?",
                "Permanently delete ALL conversations, uploaded documents, vectors, and memories? This cannot be undone.",
                async () => {
                    const r = await fetch("/api/privacy/all-data", { method: "DELETE", credentials: "include" });
                    if (r.ok) {
                        if (privacyStatusMsg) privacyStatusMsg.textContent = "All conversations, documents, and memories have been erased.";
                        await loadOverview();
                    }
                }
            );
        });
    }

    loadOverview();
})();

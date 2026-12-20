/**
 * EchoMind AI — Workspace Studio Controller (Phase 8: 100% Offline)
 * Manages Custom AI Assistants, Project Workspaces, and Canvas Writing/Code Studio.
 */
(() => {
    "use strict";

    function init(host) {
        const launchBtn = document.getElementById("workspaceStudioBtn");
        const panel = document.getElementById("workspaceStudioPanel");
        const closeBtn = document.getElementById("closeWorkspaceStudioBtn");
        const tabsGrid = document.getElementById("wsTabsGrid");
        const errBanner = document.getElementById("wsErrorBanner");
        const statusBanner = document.getElementById("wsStatusBanner");

        // Composer active context indicator elements
        const ctxBar = document.getElementById("activeWorkspaceBar");
        const ctxAssistantChip = document.getElementById("activeAssistantChip");
        const ctxAssistantName = document.getElementById("activeAssistantChipName");
        const ctxAssistantClear = document.getElementById("clearActiveAssistantBtn");
        const ctxProjectChip = document.getElementById("activeProjectChip");
        const ctxProjectName = document.getElementById("activeProjectChipName");
        const ctxProjectClear = document.getElementById("clearActiveProjectBtn");

        // Assistants DOM
        const asstListEl = document.getElementById("wsAssistantsList");
        const asstForm = document.getElementById("wsAssistantForm");
        const asstIdInput = document.getElementById("wsAssistantEditId");
        const asstNameInput = document.getElementById("wsAssistantName");
        const asstDescInput = document.getElementById("wsAssistantDesc");
        const asstInstInput = document.getElementById("wsAssistantInstructions");
        const asstModelSelect = document.getElementById("wsAssistantModel");
        const asstDocsWrap = document.getElementById("wsAssistantDocsChecklist");
        const asstSaveBtn = document.getElementById("wsAssistantSaveBtn");
        const asstCancelEditBtn = document.getElementById("wsAssistantCancelEditBtn");

        // Projects DOM
        const projListEl = document.getElementById("wsProjectsList");
        const projForm = document.getElementById("wsProjectForm");
        const projIdInput = document.getElementById("wsProjectEditId");
        const projNameInput = document.getElementById("wsProjectName");
        const projDescInput = document.getElementById("wsProjectDesc");
        const projInstInput = document.getElementById("wsProjectInstructions");
        const projModelSelect = document.getElementById("wsProjectModel");
        const projDocsWrap = document.getElementById("wsProjectDocsChecklist");
        const projSaveBtn = document.getElementById("wsProjectSaveBtn");
        const projCancelEditBtn = document.getElementById("wsProjectCancelEditBtn");
        const projDetailBox = document.getElementById("wsProjectChatsBox");
        const projDetailTitle = document.getElementById("wsProjectChatsTitle");
        const projSearchInput = document.getElementById("wsProjectChatSearch");
        const projChatsList = document.getElementById("wsProjectChatsList");
        const projNewChatBtn = document.getElementById("wsProjectNewChatBtn");

        // Canvas DOM
        const canvasSavedList = document.getElementById("wsCanvasSavedList");
        const canvasNewBtn = document.getElementById("wsCanvasNewBtn");
        const canvasDocIdInput = document.getElementById("wsCanvasDocId");
        const canvasTitleInput = document.getElementById("wsCanvasTitle");
        const canvasTypeSelect = document.getElementById("wsCanvasType");
        const canvasLangSelect = document.getElementById("wsCanvasLang");
        const canvasProjSelect = document.getElementById("wsCanvasProjectSelect");
        const canvasPromptInput = document.getElementById("wsCanvasAiPrompt");
        const canvasTextarea = document.getElementById("wsCanvasEditor");
        const canvasUndoBtn = document.getElementById("wsCanvasUndoBtn");
        const canvasSaveBtn = document.getElementById("wsCanvasSaveBtn");
        const canvasAiButtons = document.querySelectorAll("[data-canvas-action]");
        const canvasExportButtons = document.querySelectorAll("[data-canvas-export]");

        let isOpenFlag = false;
        let currentTab = "assistants";
        let assistants = [];
        let projects = [];
        let canvasDocs = [];
        let activeAssistant = null;
        let activeProject = null;
        let inspectedProjectId = "";
        let lastCanvasSnapshot = "";

        function apiBase() {
            return (host.getApiBase ? host.getApiBase() : "").replace(/\/$/, "");
        }

        function showError(msg) {
            if (!errBanner) return;
            errBanner.textContent = msg || "";
            errBanner.hidden = !msg;
            if (msg && statusBanner) statusBanner.hidden = true;
        }

        function showStatus(msg) {
            if (!statusBanner) return;
            statusBanner.textContent = msg || "";
            statusBanner.hidden = !msg;
            if (msg && errBanner) errBanner.hidden = true;
        }

        async function apiJson(path, options = {}) {
            if (window.location.protocol === "file:") {
                throw new Error("Workspace Studio requires the Python FastAPI backend.");
            }
            const res = await fetch(`${apiBase()}${path}`, {
                credentials: "include",
                ...options,
                headers: {
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    ...(options.headers || {})
                }
            });
            if (res.status === 401) {
                window.location.href = "login.html";
                return null;
            }
            const data = await res.json().catch(() => ({}));
            if (!res.ok || data.ok === false) {
                throw new Error(data.error || `Request failed (HTTP ${res.status}).`);
            }
            return data;
        }

        function updateActiveContextBar() {
            if (!ctxBar) return;
            const hasAsst = Boolean(activeAssistant && activeAssistant.id);
            const hasProj = Boolean(activeProject && activeProject.id);
            ctxBar.hidden = !hasAsst && !hasProj;
            if (ctxAssistantChip && ctxAssistantName) {
                ctxAssistantChip.hidden = !hasAsst;
                ctxAssistantName.textContent = hasAsst ? activeAssistant.name : "";
            }
            if (ctxProjectChip && ctxProjectName) {
                ctxProjectChip.hidden = !hasProj;
                ctxProjectName.textContent = hasProj ? activeProject.name : "";
            }
            if (host.syncComposerSpacing) host.syncComposerSpacing();
        }

        function setActiveAssistant(item) {
            activeAssistant = item || null;
            updateActiveContextBar();
        }

        function setActiveProject(item) {
            activeProject = item || null;
            updateActiveContextBar();
        }

        if (ctxAssistantClear) {
            ctxAssistantClear.addEventListener("click", () => setActiveAssistant(null));
        }
        if (ctxProjectClear) {
            ctxProjectClear.addEventListener("click", () => setActiveProject(null));
        }

        function populateModelSelect(sel, currentVal = "") {
            if (!sel) return;
            const models = host.getInstalledModels ? host.getInstalledModels() : [];
            sel.innerHTML = "";
            const defOpt = document.createElement("option");
            defOpt.value = "";
            defOpt.textContent = "Default Active Model";
            sel.appendChild(defOpt);
            for (const m of models) {
                const opt = document.createElement("option");
                opt.value = m;
                opt.textContent = m;
                sel.appendChild(opt);
            }
            sel.value = currentVal || "";
        }

        function renderDocsChecklist(container, selectedIds = []) {
            if (!container) return;
            const docs = host.getDocuments ? host.getDocuments() : [];
            const selected = new Set(selectedIds || []);
            container.innerHTML = "";
            if (!docs.length) {
                container.innerHTML = '<span class="study-helper-note">No uploaded documents yet (attach files via the paperclip in Chat).</span>';
                return;
            }
            for (const doc of docs) {
                const lbl = document.createElement("label");
                lbl.className = "ws-doc-check";
                const cb = document.createElement("input");
                cb.type = "checkbox";
                cb.value = doc.id;
                cb.checked = selected.has(doc.id);
                const sp = document.createElement("span");
                sp.textContent = doc.filename;
                lbl.append(cb, sp);
                container.appendChild(lbl);
            }
        }

        function readCheckedDocIds(container) {
            if (!container) return [];
            return Array.from(container.querySelectorAll('input[type="checkbox"]:checked')).map((el) => el.value);
        }

        function renderAssistants() {
            if (!asstListEl) return;
            asstListEl.innerHTML = "";
            if (!assistants.length) {
                asstListEl.innerHTML = '<p class="study-helper-note">No assistants found.</p>';
                return;
            }
            for (const item of assistants) {
                const card = document.createElement("div");
                card.className = `ws-item-card${activeAssistant && activeAssistant.id === item.id ? " active" : ""}`;

                const top = document.createElement("div");
                top.className = "ws-item-head";
                const title = document.createElement("strong");
                title.innerHTML = `<i class="fa-solid ${item.icon || "fa-robot"}"></i> `;
                title.appendChild(document.createTextNode(item.name));
                const badge = document.createElement("span");
                badge.className = "study-pill-tag";
                badge.textContent = item.isPreset ? "Preset" : "Custom";
                top.append(title, badge);

                const desc = document.createElement("p");
                desc.className = "ws-item-desc";
                desc.textContent = item.description || item.instructions.slice(0, 120);

                const meta = document.createElement("div");
                meta.className = "ws-item-meta";
                meta.textContent = `Model: ${item.preferredModel || "Default"} • Docs: ${(item.documentIds || []).length}`;

                const acts = document.createElement("div");
                acts.className = "study-output-actions";

                const useBtn = document.createElement("button");
                useBtn.type = "button";
                useBtn.className = "voice-pill-btn";
                useBtn.textContent = activeAssistant && activeAssistant.id === item.id ? "Active in Chat" : "Use in Chat";
                useBtn.addEventListener("click", () => {
                    setActiveAssistant(item);
                    close();
                    if (host.focusInput) host.focusInput();
                });

                const editBtn = document.createElement("button");
                editBtn.type = "button";
                editBtn.className = "voice-pill-btn";
                editBtn.textContent = "Configure";
                editBtn.addEventListener("click", () => {
                    if (asstIdInput) asstIdInput.value = item.id;
                    if (asstNameInput) asstNameInput.value = item.name;
                    if (asstDescInput) asstDescInput.value = item.description || "";
                    if (asstInstInput) asstInstInput.value = item.instructions || "";
                    populateModelSelect(asstModelSelect, item.preferredModel || "");
                    renderDocsChecklist(asstDocsWrap, item.documentIds || []);
                    if (asstSaveBtn) asstSaveBtn.textContent = "Update Assistant";
                    if (asstCancelEditBtn) asstCancelEditBtn.hidden = false;
                    asstNameInput?.focus();
                });
                acts.append(useBtn, editBtn);

                if (!item.isPreset) {
                    const delBtn = document.createElement("button");
                    delBtn.type = "button";
                    delBtn.className = "voice-pill-btn danger";
                    delBtn.textContent = "Delete";
                    delBtn.addEventListener("click", async () => {
                        try {
                            await apiJson(`/api/assistants/${encodeURIComponent(item.id)}`, { method: "DELETE" });
                            if (activeAssistant && activeAssistant.id === item.id) setActiveAssistant(null);
                            await loadAssistants();
                            showStatus("Assistant deleted.");
                        } catch (err) {
                            showError(err.message);
                        }
                    });
                    acts.appendChild(delBtn);
                }

                card.append(top, desc, meta, acts);
                asstListEl.appendChild(card);
            }
        }

        function resetAssistantForm() {
            if (asstIdInput) asstIdInput.value = "";
            if (asstNameInput) asstNameInput.value = "";
            if (asstDescInput) asstDescInput.value = "";
            if (asstInstInput) asstInstInput.value = "";
            populateModelSelect(asstModelSelect, "");
            renderDocsChecklist(asstDocsWrap, []);
            if (asstSaveBtn) asstSaveBtn.textContent = "Save Assistant";
            if (asstCancelEditBtn) asstCancelEditBtn.hidden = true;
        }

        async function loadAssistants() {
            const data = await apiJson("/api/assistants");
            if (data && Array.isArray(data.assistants)) {
                assistants = data.assistants;
                renderAssistants();
            }
        }

        async function loadProjectChats(projectId, query = "") {
            if (!projDetailBox || !projChatsList || !projectId) return;
            const proj = projects.find((p) => p.id === projectId);
            if (!proj) return;
            inspectedProjectId = projectId;
            projDetailBox.hidden = false;
            if (projDetailTitle) projDetailTitle.textContent = `${proj.name} — Project Chats`;
            const data = await apiJson(`/api/projects/${encodeURIComponent(projectId)}/conversations?q=${encodeURIComponent(query)}`);
            const convs = (data && data.conversations) || [];
            projChatsList.innerHTML = "";
            if (!convs.length) {
                projChatsList.innerHTML = '<p class="study-helper-note">No conversations saved in this project yet.</p>';
                return;
            }
            for (const c of convs) {
                const row = document.createElement("div");
                row.className = "study-saved-item";
                const meta = document.createElement("div");
                meta.className = "study-item-meta";
                meta.innerHTML = "<strong></strong><span></span>";
                meta.querySelector("strong").textContent = c.title || "Untitled Project Chat";
                meta.querySelector("span").textContent = `${(c.messages || []).length} messages • ${new Date(c.updatedAt).toLocaleString()}`;
                const openBtn = document.createElement("button");
                openBtn.type = "button";
                openBtn.className = "voice-pill-btn";
                openBtn.textContent = "Open Chat";
                openBtn.addEventListener("click", () => {
                    setActiveProject(proj);
                    close();
                    if (host.openThreadById) host.openThreadById(c.id);
                });
                row.append(meta, openBtn);
                projChatsList.appendChild(row);
            }
        }

        function renderProjects() {
            if (canvasProjSelect) {
                const prev = canvasProjSelect.value;
                canvasProjSelect.innerHTML = '<option value="">No Linked Project</option>';
                for (const p of projects) {
                    const opt = document.createElement("option");
                    opt.value = p.id;
                    opt.textContent = p.name;
                    canvasProjSelect.appendChild(opt);
                }
                canvasProjSelect.value = prev;
            }
            if (!projListEl) return;
            projListEl.innerHTML = "";
            if (!projects.length) {
                projListEl.innerHTML = '<p class="study-helper-note">Create a Project Workspace to group chats, instructions, and reference files.</p>';
                return;
            }
            for (const p of projects) {
                const card = document.createElement("div");
                card.className = `ws-item-card${activeProject && activeProject.id === p.id ? " active" : ""}`;
                const top = document.createElement("div");
                top.className = "ws-item-head";
                const title = document.createElement("strong");
                title.innerHTML = '<i class="fa-solid fa-folder-open"></i> ';
                title.appendChild(document.createTextNode(p.name));
                const badge = document.createElement("span");
                badge.className = "study-pill-tag";
                badge.textContent = `${p.conversationCount || 0} chats`;
                top.append(title, badge);

                const desc = document.createElement("p");
                desc.className = "ws-item-desc";
                desc.textContent = p.description || (p.instructions ? p.instructions.slice(0, 110) : "Dedicated local project workspace.");

                const meta = document.createElement("div");
                meta.className = "ws-item-meta";
                meta.textContent = `Docs: ${(p.documentIds || []).length} • Model: ${p.preferredModel || "Default"}`;

                const acts = document.createElement("div");
                acts.className = "study-output-actions";

                const startBtn = document.createElement("button");
                startBtn.type = "button";
                startBtn.className = "voice-pill-btn";
                startBtn.textContent = activeProject && activeProject.id === p.id ? "Active Project" : "Chat in Project";
                startBtn.addEventListener("click", () => {
                    setActiveProject(p);
                    if (host.startNewChatInProject) host.startNewChatInProject(p);
                    close();
                });

                const chatsBtn = document.createElement("button");
                chatsBtn.type = "button";
                chatsBtn.className = "voice-pill-btn";
                chatsBtn.textContent = "Browse Chats";
                chatsBtn.addEventListener("click", () => loadProjectChats(p.id, projSearchInput?.value || ""));

                const editBtn = document.createElement("button");
                editBtn.type = "button";
                editBtn.className = "voice-pill-btn";
                editBtn.textContent = "Edit";
                editBtn.addEventListener("click", () => {
                    if (projIdInput) projIdInput.value = p.id;
                    if (projNameInput) projNameInput.value = p.name;
                    if (projDescInput) projDescInput.value = p.description || "";
                    if (projInstInput) projInstInput.value = p.instructions || "";
                    populateModelSelect(projModelSelect, p.preferredModel || "");
                    renderDocsChecklist(projDocsWrap, p.documentIds || []);
                    if (projSaveBtn) projSaveBtn.textContent = "Update Project";
                    if (projCancelEditBtn) projCancelEditBtn.hidden = false;
                });

                const delBtn = document.createElement("button");
                delBtn.type = "button";
                delBtn.className = "voice-pill-btn danger";
                delBtn.textContent = "Delete";
                delBtn.addEventListener("click", async () => {
                    try {
                        await apiJson(`/api/projects/${encodeURIComponent(p.id)}`, { method: "DELETE" });
                        if (activeProject && activeProject.id === p.id) setActiveProject(null);
                        if (inspectedProjectId === p.id && projDetailBox) projDetailBox.hidden = true;
                        await loadProjects();
                        showStatus("Project removed.");
                    } catch (err) {
                        showError(err.message);
                    }
                });

                acts.append(startBtn, chatsBtn, editBtn, delBtn);
                card.append(top, desc, meta, acts);
                projListEl.appendChild(card);
            }
        }

        function resetProjectForm() {
            if (projIdInput) projIdInput.value = "";
            if (projNameInput) projNameInput.value = "";
            if (projDescInput) projDescInput.value = "";
            if (projInstInput) projInstInput.value = "";
            populateModelSelect(projModelSelect, "");
            renderDocsChecklist(projDocsWrap, []);
            if (projSaveBtn) projSaveBtn.textContent = "Create Project";
            if (projCancelEditBtn) projCancelEditBtn.hidden = true;
        }

        async function loadProjects() {
            const data = await apiJson("/api/projects");
            if (data && Array.isArray(data.projects)) {
                projects = data.projects;
                renderProjects();
            }
        }

        function renderCanvasList() {
            if (!canvasSavedList) return;
            canvasSavedList.innerHTML = "";
            if (!canvasDocs.length) {
                canvasSavedList.innerHTML = '<p class="study-helper-note">No saved Canvas drafts yet.</p>';
                return;
            }
            for (const doc of canvasDocs) {
                const row = document.createElement("div");
                row.className = "study-saved-item";
                const meta = document.createElement("div");
                meta.className = "study-item-meta";
                meta.innerHTML = "<strong></strong><span></span>";
                meta.querySelector("strong").textContent = doc.title;
                meta.querySelector("span").textContent = `${doc.docType} (${doc.language}) • ${new Date(doc.updatedAt).toLocaleString()}`;

                const acts = document.createElement("div");
                acts.className = "study-output-actions";

                const loadBtn = document.createElement("button");
                loadBtn.type = "button";
                loadBtn.className = "voice-pill-btn";
                loadBtn.textContent = "Load";
                loadBtn.addEventListener("click", () => {
                    if (canvasDocIdInput) canvasDocIdInput.value = doc.id;
                    if (canvasTitleInput) canvasTitleInput.value = doc.title;
                    if (canvasTypeSelect) canvasTypeSelect.value = doc.docType || "document";
                    if (canvasLangSelect) canvasLangSelect.value = doc.language || "markdown";
                    if (canvasProjSelect) canvasProjSelect.value = doc.projectId || "";
                    if (canvasTextarea) canvasTextarea.value = doc.content || "";
                    lastCanvasSnapshot = "";
                    if (canvasUndoBtn) canvasUndoBtn.hidden = true;
                });

                const delBtn = document.createElement("button");
                delBtn.type = "button";
                delBtn.className = "voice-pill-btn danger";
                delBtn.textContent = "Delete";
                delBtn.addEventListener("click", async () => {
                    try {
                        await apiJson(`/api/canvas/${encodeURIComponent(doc.id)}`, { method: "DELETE" });
                        if (canvasDocIdInput && canvasDocIdInput.value === doc.id) canvasDocIdInput.value = "";
                        await loadCanvasDocs();
                    } catch (err) {
                        showError(err.message);
                    }
                });
                acts.append(loadBtn, delBtn);
                row.append(meta, acts);
                canvasSavedList.appendChild(row);
            }
        }

        async function loadCanvasDocs() {
            const data = await apiJson("/api/canvas");
            if (data && Array.isArray(data.documents)) {
                canvasDocs = data.documents;
                renderCanvasList();
            }
        }

        function switchTab(tabName) {
            currentTab = tabName;
            showError("");
            showStatus("");
            if (tabsGrid) {
                tabsGrid.querySelectorAll(".study-tool-card").forEach((btn) => {
                    const active = btn.getAttribute("data-ws-tab") === tabName;
                    btn.classList.toggle("active", active);
                    btn.setAttribute("aria-selected", String(active));
                });
            }
            if (panel) {
                panel.querySelectorAll(".study-view").forEach((v) => {
                    v.hidden = v.getAttribute("data-view") !== tabName;
                });
            }
            if (tabName === "assistants") {
                populateModelSelect(asstModelSelect, asstModelSelect?.value || "");
                renderDocsChecklist(asstDocsWrap, readCheckedDocIds(asstDocsWrap));
            } else if (tabName === "projects") {
                populateModelSelect(projModelSelect, projModelSelect?.value || "");
                renderDocsChecklist(projDocsWrap, readCheckedDocIds(projDocsWrap));
            } else if (tabName === "canvas") {
                loadCanvasDocs().catch(() => {});
            }
        }

        if (tabsGrid) {
            tabsGrid.querySelectorAll(".study-tool-card").forEach((btn) => {
                btn.addEventListener("click", () => switchTab(btn.getAttribute("data-ws-tab") || "assistants"));
            });
        }

        if (asstForm) {
            asstForm.addEventListener("submit", async (e) => {
                e.preventDefault();
                showError("");
                const editId = (asstIdInput && asstIdInput.value.trim()) || "";
                try {
                    asstSaveBtn.disabled = true;
                    await apiJson(editId ? `/api/assistants/${encodeURIComponent(editId)}` : "/api/assistants", {
                        method: editId ? "PATCH" : "POST",
                        body: JSON.stringify({
                            name: asstNameInput.value.trim(),
                            description: asstDescInput ? asstDescInput.value.trim() : "",
                            instructions: asstInstInput.value.trim(),
                            preferredModel: asstModelSelect ? asstModelSelect.value : "",
                            documentIds: readCheckedDocIds(asstDocsWrap),
                            icon: "fa-robot"
                        })
                    });
                    resetAssistantForm();
                    await loadAssistants();
                    showStatus(editId ? "Assistant updated." : "Custom Assistant saved.");
                } catch (err) {
                    showError(err.message);
                } finally {
                    asstSaveBtn.disabled = false;
                }
            });
        }
        if (asstCancelEditBtn) asstCancelEditBtn.addEventListener("click", resetAssistantForm);

        if (projForm) {
            projForm.addEventListener("submit", async (e) => {
                e.preventDefault();
                showError("");
                const editId = (projIdInput && projIdInput.value.trim()) || "";
                try {
                    projSaveBtn.disabled = true;
                    await apiJson(editId ? `/api/projects/${encodeURIComponent(editId)}` : "/api/projects", {
                        method: editId ? "PATCH" : "POST",
                        body: JSON.stringify({
                            name: projNameInput.value.trim(),
                            description: projDescInput ? projDescInput.value.trim() : "",
                            instructions: projInstInput ? projInstInput.value.trim() : "",
                            preferredModel: projModelSelect ? projModelSelect.value : "",
                            documentIds: readCheckedDocIds(projDocsWrap)
                        })
                    });
                    resetProjectForm();
                    await loadProjects();
                    showStatus(editId ? "Project workspace updated." : "Project workspace created.");
                } catch (err) {
                    showError(err.message);
                } finally {
                    projSaveBtn.disabled = false;
                }
            });
        }
        if (projCancelEditBtn) projCancelEditBtn.addEventListener("click", resetProjectForm);
        if (projSearchInput) {
            projSearchInput.addEventListener("input", () => {
                if (inspectedProjectId) loadProjectChats(inspectedProjectId, projSearchInput.value).catch(() => {});
            });
        }
        if (projNewChatBtn) {
            projNewChatBtn.addEventListener("click", () => {
                const proj = projects.find((p) => p.id === inspectedProjectId);
                if (proj) {
                    setActiveProject(proj);
                    if (host.startNewChatInProject) host.startNewChatInProject(proj);
                    close();
                }
            });
        }

        if (canvasNewBtn) {
            canvasNewBtn.addEventListener("click", () => {
                if (canvasDocIdInput) canvasDocIdInput.value = "";
                if (canvasTitleInput) canvasTitleInput.value = "";
                if (canvasTextarea) canvasTextarea.value = "";
                if (canvasPromptInput) canvasPromptInput.value = "";
                lastCanvasSnapshot = "";
                if (canvasUndoBtn) canvasUndoBtn.hidden = true;
            });
        }

        if (canvasUndoBtn && canvasTextarea) {
            canvasUndoBtn.addEventListener("click", () => {
                if (lastCanvasSnapshot) {
                    canvasTextarea.value = lastCanvasSnapshot;
                    lastCanvasSnapshot = "";
                    canvasUndoBtn.hidden = true;
                    showStatus("Restored previous Canvas text.");
                }
            });
        }

        if (canvasSaveBtn) {
            canvasSaveBtn.addEventListener("click", async () => {
                showError("");
                const docId = (canvasDocIdInput && canvasDocIdInput.value.trim()) || "";
                try {
                    canvasSaveBtn.disabled = true;
                    const data = await apiJson(docId ? `/api/canvas/${encodeURIComponent(docId)}` : "/api/canvas", {
                        method: docId ? "PATCH" : "POST",
                        body: JSON.stringify({
                            title: (canvasTitleInput && canvasTitleInput.value.trim()) || "Untitled Draft",
                            content: canvasTextarea ? canvasTextarea.value : "",
                            docType: canvasTypeSelect ? canvasTypeSelect.value : "document",
                            language: canvasLangSelect ? canvasLangSelect.value : "markdown",
                            projectId: canvasProjSelect ? canvasProjSelect.value : ""
                        })
                    });
                    if (data && data.document && canvasDocIdInput) {
                        canvasDocIdInput.value = data.document.id;
                    }
                    await loadCanvasDocs();
                    showStatus("Canvas draft saved locally.");
                } catch (err) {
                    showError(err.message);
                } finally {
                    canvasSaveBtn.disabled = false;
                }
            });
        }

        canvasAiButtons.forEach((btn) => {
            btn.addEventListener("click", async () => {
                const action = btn.getAttribute("data-canvas-action");
                if (!action || !canvasTextarea) return;
                showError("");
                const start = canvasTextarea.selectionStart || 0;
                const end = canvasTextarea.selectionEnd || 0;
                const selection = end > start ? canvasTextarea.value.slice(start, end) : "";
                lastCanvasSnapshot = canvasTextarea.value;
                btn.disabled = true;
                try {
                    const data = await apiJson("/api/canvas/ai-action", {
                        method: "POST",
                        body: JSON.stringify({
                            action,
                            content: canvasTextarea.value,
                            selection,
                            prompt: canvasPromptInput ? canvasPromptInput.value.trim() : "",
                            title: (canvasTitleInput && canvasTitleInput.value.trim()) || "Untitled Draft",
                            docType: canvasTypeSelect ? canvasTypeSelect.value : "document",
                            language: canvasLangSelect ? canvasLangSelect.value : "markdown",
                            model: host.getModel ? host.getModel() : null
                        })
                    });
                    if (data && typeof data.resultText === "string") {
                        if (selection && data.replacedSelection) {
                            canvasTextarea.value =
                                canvasTextarea.value.slice(0, start) + data.resultText + canvasTextarea.value.slice(end);
                        } else {
                            canvasTextarea.value = data.resultText;
                        }
                        if (canvasUndoBtn) canvasUndoBtn.hidden = false;
                        showStatus(`Applied '${action}' using local model (${data.model}). Click Save Draft to persist.`);
                    }
                } catch (err) {
                    showError(err.message);
                } finally {
                    btn.disabled = false;
                }
            });
        });

        canvasExportButtons.forEach((btn) => {
            btn.addEventListener("click", async () => {
                const fmt = btn.getAttribute("data-canvas-export") || "pdf";
                showError("");
                btn.disabled = true;
                try {
                    const data = await apiJson("/api/canvas/export", {
                        method: "POST",
                        body: JSON.stringify({
                            title: (canvasTitleInput && canvasTitleInput.value.trim()) || "Canvas Draft",
                            content: canvasTextarea ? canvasTextarea.value : "",
                            format: fmt
                        })
                    });
                    if (!data) return;
                    if (fmt === "md" && data.content) {
                        const blob = new Blob([data.content], { type: "text/markdown;charset=utf-8" });
                        const url = URL.createObjectURL(blob);
                        const a = document.createElement("a");
                        a.href = url;
                        a.download = data.filename || "Canvas_Draft.md";
                        document.body.appendChild(a);
                        a.click();
                        a.remove();
                        URL.revokeObjectURL(url);
                        showStatus(`Exported ${data.filename}.`);
                    } else if (data.downloadUrl) {
                        window.location.href = `${apiBase()}${data.downloadUrl}`;
                        showStatus(`Exported ${data.filename || fmt.toUpperCase()} (${data.pageCount || 1} page(s)).`);
                    }
                } catch (err) {
                    showError(err.message);
                } finally {
                    btn.disabled = false;
                }
            });
        });

        async function open(initialTab = "") {
            if (!panel) return;
            if (host.onBeforeOpen) host.onBeforeOpen();
            isOpenFlag = true;
            document.body.classList.add("workspace-mode-open");
            panel.hidden = false;
            if (launchBtn) launchBtn.classList.add("active");
            if (host.closeSidebar) host.closeSidebar();
            if (initialTab) switchTab(initialTab);
            else switchTab(currentTab);
            try {
                await Promise.all([loadAssistants(), loadProjects(), loadCanvasDocs()]);
            } catch (err) {
                showError(err.message);
            }
        }

        function close() {
            if (!panel) return;
            isOpenFlag = false;
            document.body.classList.remove("workspace-mode-open");
            panel.hidden = true;
            if (launchBtn) launchBtn.classList.remove("active");
        }

        if (launchBtn) {
            launchBtn.addEventListener("click", () => {
                if (isOpenFlag) close();
                else open();
            });
        }
        if (closeBtn) closeBtn.addEventListener("click", close);

        async function syncContextForThread(thread) {
            if (!thread) return;
            if ((!assistants.length && thread.assistantId) || (!projects.length && thread.projectId)) {
                try {
                    await Promise.all([loadAssistants(), loadProjects()]);
                } catch (e) {}
            }
            const foundAsst = thread.assistantId ? assistants.find((a) => a.id === thread.assistantId) || null : null;
            const foundProj = thread.projectId ? projects.find((p) => p.id === thread.projectId) || null : null;
            setActiveAssistant(foundAsst);
            setActiveProject(foundProj);
        }

        return {
            open,
            close,
            isOpen: () => isOpenFlag,
            getActiveAssistantId: () => (activeAssistant ? activeAssistant.id : ""),
            getActiveProjectId: () => (activeProject ? activeProject.id : ""),
            setActiveAssistant,
            setActiveProject,
            syncContextForThread
        };
    }

    window.EchoMindWorkspace = { init };
})();

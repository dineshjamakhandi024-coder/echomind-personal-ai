/**
 * EchoMind AI — Offline Knowledge Center Controller
 * Manages Local Knowledge Search, File/Wikipedia Import, Pause/Resume Indexing,
 * Index Rebuild, Storage & 8 GB RAM Telemetry (100% Local Offline Storage).
 */
(() => {
    "use strict";

    function init(host) {
        const launchBtn = document.getElementById("knowledgeCenterBtn");
        const panel = document.getElementById("knowledgeCenterPanel");
        const closeBtn = document.getElementById("closeKnowledgeBtn");
        const errorBanner = document.getElementById("kbErrorBanner");

        const statDocs = document.getElementById("kbStatDocs");
        const statChunks = document.getElementById("kbStatChunks");
        const statStorage = document.getElementById("kbStatStorage");
        const statRam = document.getElementById("kbStatRam");
        const statModels = document.getElementById("kbStatModels");

        const searchForm = document.getElementById("kbSearchForm");
        const searchQuery = document.getElementById("kbSearchQuery");
        const searchCategory = document.getElementById("kbSearchCategory");
        const searchSummarize = document.getElementById("kbSearchSummarize");
        const searchBtn = document.getElementById("kbSearchBtn");
        const searchOutput = document.getElementById("kbSearchOutput");

        const uploadForm = document.getElementById("kbUploadForm");
        const uploadFilesInput = document.getElementById("kbUploadFiles");
        const uploadCategory = document.getElementById("kbUploadCategory");
        const uploadBatchSize = document.getElementById("kbUploadBatchSize");
        const uploadBtn = document.getElementById("kbUploadBtn");
        const uploadStatus = document.getElementById("kbUploadStatus");

        const wikiDumpForm = document.getElementById("kbWikiDumpForm");
        const wikiDumpFile = document.getElementById("kbWikiDumpFile");
        const wikiDumpBtn = document.getElementById("kbWikiDumpBtn");
        const wikiPacksGrid = document.getElementById("kbWikiPacksGrid");

        const rebuildBtn = document.getElementById("kbRebuildBtn");
        const refreshStatsBtn = document.getElementById("kbRefreshStatsBtn");
        const jobsList = document.getElementById("kbJobsList");
        const docFilterCategory = document.getElementById("kbDocFilterCategory");
        const docFilterSearch = document.getElementById("kbDocFilterSearch");
        const docsList = document.getElementById("kbDocsList");

        let isOpenState = false;
        let currentTab = "search";
        let pollTimer = null;

        function apiBase() {
            return (host.getApiBase ? host.getApiBase() : "").replace(/\/$/, "");
        }

        function showError(msg) {
            if (!errorBanner) return;
            if (!msg) {
                errorBanner.hidden = true;
                errorBanner.textContent = "";
                return;
            }
            errorBanner.textContent = msg;
            errorBanner.hidden = false;
        }

        function escapeHtml(text) {
            return String(text || "")
                .replace(/&/g, "&amp;")
                .replace(/</g, "&lt;")
                .replace(/>/g, "&gt;")
                .replace(/"/g, "&quot;");
        }

        function switchTab(tabName) {
            currentTab = tabName || "search";
            if (!panel) return;
            panel.querySelectorAll("[data-kb-tab]").forEach((btn) => {
                const active = btn.getAttribute("data-kb-tab") === currentTab;
                btn.classList.toggle("active", active);
                btn.setAttribute("aria-selected", String(active));
            });
            panel.querySelectorAll("[data-kb-view]").forEach((view) => {
                view.hidden = view.getAttribute("data-kb-view") !== currentTab;
            });
        }

        async function loadStats() {
            if (window.location.protocol === "file:") {
                showError("Knowledge Center requires the Python FastAPI backend.");
                return;
            }
            try {
                const cat = (docFilterCategory && docFilterCategory.value) || "all";
                const q = (docFilterSearch && docFilterSearch.value.trim()) || "";
                const res = await fetch(
                    `${apiBase()}/api/knowledge/stats?category=${encodeURIComponent(cat)}&q=${encodeURIComponent(q)}`,
                    { credentials: "include" }
                );
                const data = await res.json().catch(() => ({}));
                if (!res.ok || !data.ok) {
                    showError(data.error || "Failed to load Knowledge Center stats.");
                    return;
                }
                showError("");
                renderStats(data);
            } catch (err) {
                showError("Unable to reach Knowledge Engine backend.");
            }
        }

        function renderStats(data) {
            const counts = data.counts || {};
            const st = data.storage || {};
            const rt = data.runtime || {};

            if (statDocs) statDocs.textContent = String(counts.totalDocuments || 0);
            if (statChunks) statChunks.textContent = String(counts.totalChunks || 0);
            if (statStorage) {
                statStorage.textContent = `${st.databaseMb || 0} MB DB • ${st.diskFreeGb || 0} GB Free`;
            }
            if (statRam) {
                statRam.textContent = rt.totalRamGb ? `${rt.freeRamGb} / ${rt.totalRamGb} GB Free` : "Local CPU";
            }
            if (statModels) {
                const embedLbl = rt.embedReady ? (rt.embedModel || "all-minilm") : "Embed Missing";
                const chatLbl = rt.activeModel || (rt.aiConnected ? "Ollama Ready" : "Stopped");
                statModels.textContent = `${chatLbl} • ${embedLbl}`;
            }

            if (Array.isArray(data.categories)) {
                [searchCategory, docFilterCategory].forEach((sel) => {
                    if (!sel) return;
                    const prev = sel.value || "all";
                    sel.innerHTML = '<option value="all">All Categories</option>';
                    for (const c of data.categories) {
                        const opt = document.createElement("option");
                        opt.value = c.id;
                        const catCnt = counts.byCategory && counts.byCategory[c.id] ? counts.byCategory[c.id].documents : 0;
                        opt.textContent = `${c.label} (${catCnt})`;
                        sel.appendChild(opt);
                    }
                    sel.value = Array.from(sel.options).some((o) => o.value === prev) ? prev : "all";
                });
                if (uploadCategory) {
                    const prevU = uploadCategory.value || "uploaded";
                    uploadCategory.innerHTML = "";
                    for (const c of data.categories) {
                        const opt = document.createElement("option");
                        opt.value = c.id;
                        opt.textContent = c.label;
                        uploadCategory.appendChild(opt);
                    }
                    uploadCategory.value = Array.from(uploadCategory.options).some((o) => o.value === prevU) ? prevU : "uploaded";
                }
            }

            renderWikiPacks(data.starterPacks || []);
            renderJobs(data.jobs || []);
            renderDocs(data.documents || []);
        }

        function renderWikiPacks(packs) {
            if (!wikiPacksGrid) return;
            wikiPacksGrid.innerHTML = "";
            for (const pack of packs) {
                const card = document.createElement("div");
                card.className = "study-subcard kb-pack-card";
                card.innerHTML = `
                    <div class="kb-pack-head">
                        <strong>${escapeHtml(pack.title)}</strong>
                        <span class="gen-file-chip">~${pack.estimatedSizeMb} MB &bull; ${(pack.topics || []).length} articles</span>
                    </div>
                    <p class="study-helper-note">${escapeHtml(pack.description)}</p>
                `;
                const btn = document.createElement("button");
                btn.type = "button";
                btn.className = "secondary-btn kb-pack-btn";
                btn.textContent = "Download & Index (Manual Online)";
                btn.addEventListener("click", async () => {
                    btn.disabled = true;
                    btn.textContent = "Downloading...";
                    showError("");
                    try {
                        const batchSz = Number((uploadBatchSize && uploadBatchSize.value) || 8);
                        const res = await fetch(`${apiBase()}/api/knowledge/wikipedia/download-pack`, {
                            method: "POST",
                            credentials: "include",
                            headers: { "Content-Type": "application/json" },
                            body: JSON.stringify({ packId: pack.id, batchSize: batchSz }),
                        });
                        const d = await res.json().catch(() => ({}));
                        if (!res.ok || !d.ok) {
                            showError(d.error || "Download failed. Verify internet access & Offline Mode Lock.");
                        } else {
                            switchTab("database");
                            await loadStats();
                            startJobPolling();
                        }
                    } catch (e) {
                        showError("Failed to start Wikipedia starter pack download.");
                    } finally {
                        btn.disabled = false;
                        btn.textContent = "Download & Index (Manual Online)";
                    }
                });
                card.appendChild(btn);
                wikiPacksGrid.appendChild(card);
            }
        }

        function renderJobs(jobs) {
            if (!jobsList) return;
            jobsList.innerHTML = "";
            let hasRunning = false;
            if (!jobs.length) {
                jobsList.innerHTML = '<div class="memory-empty">No recent import or indexing jobs.</div>';
                stopJobPolling();
                return;
            }
            for (const job of jobs) {
                if (job.status === "running") hasRunning = true;
                const pct = job.totalItems > 0 ? Math.min(100, Math.round((job.processedItems / job.totalItems) * 100)) : (job.status === "completed" ? 100 : 0);
                const row = document.createElement("div");
                row.className = "study-subcard kb-job-row";
                row.innerHTML = `
                    <div class="kb-job-top">
                        <strong>${escapeHtml(job.label)}</strong>
                        <span class="gen-file-chip">${escapeHtml(job.status.toUpperCase())} &bull; ${job.processedItems}/${job.totalItems} (${pct}%)</span>
                    </div>
                    <div class="kb-progress-track"><div class="kb-progress-fill" style="width:${pct}%"></div></div>
                    ${job.errorText ? `<div class="kb-job-err">${escapeHtml(job.errorText)}</div>` : ""}
                `;
                const act = document.createElement("div");
                act.className = "kb-job-actions";
                if (job.status === "running") {
                    const pBtn = document.createElement("button");
                    pBtn.type = "button";
                    pBtn.className = "secondary-btn";
                    pBtn.textContent = "Pause";
                    pBtn.addEventListener("click", async () => {
                        await fetch(`${apiBase()}/api/knowledge/jobs/${encodeURIComponent(job.id)}/pause`, { method: "POST", credentials: "include" });
                        loadStats();
                    });
                    act.appendChild(pBtn);
                } else if (job.status === "paused" || job.status === "error") {
                    const rBtn = document.createElement("button");
                    rBtn.type = "button";
                    rBtn.className = "primary-btn";
                    rBtn.textContent = "Resume";
                    rBtn.addEventListener("click", async () => {
                        await fetch(`${apiBase()}/api/knowledge/jobs/${encodeURIComponent(job.id)}/resume`, { method: "POST", credentials: "include" });
                        loadStats();
                        startJobPolling();
                    });
                    act.appendChild(rBtn);
                }
                row.appendChild(act);
                jobsList.appendChild(row);
            }
            if (hasRunning) startJobPolling();
            else stopJobPolling();
        }

        function renderDocs(docs) {
            if (!docsList) return;
            docsList.innerHTML = "";
            if (!docs.length) {
                docsList.innerHTML = '<div class="memory-empty">No knowledge documents indexed yet. Upload PDFs, notes, docs, or Wikipedia packs above.</div>';
                return;
            }
            for (const doc of docs) {
                const item = document.createElement("div");
                item.className = "kb-doc-row";
                item.innerHTML = `
                    <div class="kb-doc-meta">
                        <strong>${escapeHtml(doc.title)}</strong>
                        <span>${escapeHtml(doc.category)} &bull; ${doc.chunkCount} chunks &bull; ${Math.max(1, Math.round((doc.byteSize || 0) / 1024))} KB</span>
                    </div>
                `;
                const delBtn = document.createElement("button");
                delBtn.type = "button";
                delBtn.className = "secondary-btn danger";
                delBtn.textContent = "Remove";
                delBtn.addEventListener("click", async () => {
                    delBtn.disabled = true;
                    await fetch(`${apiBase()}/api/knowledge/documents/${encodeURIComponent(doc.id)}`, { method: "DELETE", credentials: "include" });
                    loadStats();
                });
                item.appendChild(delBtn);
                docsList.appendChild(item);
            }
        }

        function startJobPolling() {
            if (pollTimer) return;
            pollTimer = setInterval(() => {
                if (isOpenState) loadStats();
            }, 2200);
        }

        function stopJobPolling() {
            if (pollTimer) {
                clearInterval(pollTimer);
                pollTimer = null;
            }
        }

        if (searchForm) {
            searchForm.addEventListener("submit", async (e) => {
                e.preventDefault();
                const q = (searchQuery && searchQuery.value.trim()) || "";
                if (!q) return;
                if (searchBtn) {
                    searchBtn.disabled = true;
                    searchBtn.textContent = "Searching locally...";
                }
                showError("");
                try {
                    const res = await fetch(`${apiBase()}/api/knowledge/search`, {
                        method: "POST",
                        credentials: "include",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({
                            query: q,
                            category: (searchCategory && searchCategory.value) || "all",
                            summarize: Boolean(searchSummarize && searchSummarize.checked),
                            language: host.getLanguage ? host.getLanguage() : "auto",
                            model: host.getModel ? host.getModel() : undefined,
                        }),
                    });
                    const d = await res.json().catch(() => ({}));
                    if (!res.ok || !d.ok) {
                        showError(d.error || "Local knowledge search failed.");
                        return;
                    }
                    if (searchOutput) {
                        searchOutput.hidden = false;
                        searchOutput.innerHTML = "";
                        if (!d.found) {
                            searchOutput.innerHTML = `<div class="kb-empty-hit"><i class="fa-solid fa-circle-info"></i> ${escapeHtml(d.summary)}</div>`;
                        } else {
                            if (d.summary) {
                                const sumDiv = document.createElement("div");
                                sumDiv.className = "kb-summary-box";
                                if (host.renderMarkdown) host.renderMarkdown(sumDiv, d.summary);
                                else sumDiv.textContent = d.summary;
                                searchOutput.appendChild(sumDiv);
                            }
                            for (const hit of d.hits || []) {
                                const hCard = document.createElement("div");
                                hCard.className = "kb-hit-card";
                                hCard.innerHTML = `
                                    <div class="kb-hit-head">
                                        <strong>${escapeHtml(hit.title)}</strong>
                                        <span class="gen-file-chip">${escapeHtml(hit.categoryLabel)} &bull; ${escapeHtml(hit.section)} &bull; Score ${hit.score}</span>
                                    </div>
                                    <p>${escapeHtml(hit.content)}</p>
                                `;
                                searchOutput.appendChild(hCard);
                            }
                        }
                    }
                } catch (err) {
                    showError("Network error while querying local knowledge base.");
                } finally {
                    if (searchBtn) {
                        searchBtn.disabled = false;
                        searchBtn.textContent = "Search Local Knowledge";
                    }
                }
            });
        }

        if (uploadForm) {
            uploadForm.addEventListener("submit", async (e) => {
                e.preventDefault();
                const files = uploadFilesInput && Array.from(uploadFilesInput.files || []);
                if (!files || !files.length) return;
                if (uploadBtn) {
                    uploadBtn.disabled = true;
                    uploadBtn.textContent = "Indexing batches...";
                }
                if (uploadStatus) uploadStatus.textContent = "Extracting text and computing local embeddings...";
                showError("");
                try {
                    const fd = new FormData();
                    for (const f of files) fd.append("files", f);
                    fd.append("category", (uploadCategory && uploadCategory.value) || "uploaded");
                    fd.append("batchSize", String((uploadBatchSize && uploadBatchSize.value) || 8));

                    const res = await fetch(`${apiBase()}/api/knowledge/upload`, {
                        method: "POST",
                        credentials: "include",
                        body: fd,
                    });
                    const d = await res.json().catch(() => ({}));
                    if (!res.ok || !d.ok) {
                        showError(d.error || "Failed to index uploaded knowledge files.");
                    } else {
                        const idxCount = (d.indexed || []).length;
                        const dupCount = (d.duplicates || []).length;
                        const errCount = (d.errors || []).length;
                        if (uploadStatus) {
                            uploadStatus.textContent = `Indexed ${idxCount} document(s)` +
                                (dupCount ? `, skipped ${dupCount} duplicate(s)` : "") +
                                (errCount ? `, ${errCount} error(s): ${d.errors.join("; ")}` : ".");
                        }
                        if (uploadFilesInput) uploadFilesInput.value = "";
                        await loadStats();
                    }
                } catch (err) {
                    showError("Error uploading files to Knowledge Engine.");
                } finally {
                    if (uploadBtn) {
                        uploadBtn.disabled = false;
                        uploadBtn.textContent = "Index into Knowledge Base";
                    }
                }
            });
        }

        if (wikiDumpForm) {
            wikiDumpForm.addEventListener("submit", async (e) => {
                e.preventDefault();
                const f = wikiDumpFile && wikiDumpFile.files && wikiDumpFile.files[0];
                if (!f) return;
                if (wikiDumpBtn) {
                    wikiDumpBtn.disabled = true;
                    wikiDumpBtn.textContent = "Importing...";
                }
                showError("");
                try {
                    const fd = new FormData();
                    fd.append("file", f);
                    fd.append("category", "wikipedia");
                    fd.append("batchSize", String((uploadBatchSize && uploadBatchSize.value) || 8));
                    const res = await fetch(`${apiBase()}/api/knowledge/wikipedia/import-file`, {
                        method: "POST",
                        credentials: "include",
                        body: fd,
                    });
                    const d = await res.json().catch(() => ({}));
                    if (!res.ok || !d.ok) {
                        showError(d.error || "Wikipedia dump import failed.");
                    } else {
                        if (wikiDumpFile) wikiDumpFile.value = "";
                        switchTab("database");
                        await loadStats();
                        startJobPolling();
                    }
                } catch (err) {
                    showError("Failed to import local Wikipedia file.");
                } finally {
                    if (wikiDumpBtn) {
                        wikiDumpBtn.disabled = false;
                        wikiDumpBtn.textContent = "Import Local Dump";
                    }
                }
            });
        }

        if (rebuildBtn) {
            rebuildBtn.addEventListener("click", async () => {
                rebuildBtn.disabled = true;
                try {
                    const res = await fetch(`${apiBase()}/api/knowledge/rebuild`, {
                        method: "POST",
                        credentials: "include",
                    });
                    const d = await res.json().catch(() => ({}));
                    if (!res.ok || !d.ok) showError(d.error || "Rebuild failed.");
                    else {
                        await loadStats();
                        startJobPolling();
                    }
                } finally {
                    rebuildBtn.disabled = false;
                }
            });
        }

        if (refreshStatsBtn) refreshStatsBtn.addEventListener("click", loadStats);
        if (docFilterCategory) docFilterCategory.addEventListener("change", loadStats);
        if (docFilterSearch) docFilterSearch.addEventListener("input", loadStats);

        if (panel) {
            panel.querySelectorAll("[data-kb-tab]").forEach((btn) => {
                btn.addEventListener("click", () => switchTab(btn.getAttribute("data-kb-tab")));
            });
        }

        function open() {
            if (!panel) return;
            if (host.onBeforeOpen) host.onBeforeOpen();
            isOpenState = true;
            panel.hidden = false;
            document.body.classList.add("knowledge-mode-open");
            if (host.closeSidebar) host.closeSidebar();
            loadStats();
        }

        function close() {
            if (!panel) return;
            isOpenState = false;
            stopJobPolling();
            panel.hidden = true;
            document.body.classList.remove("knowledge-mode-open");
        }

        if (launchBtn) launchBtn.addEventListener("click", open);
        if (closeBtn) closeBtn.addEventListener("click", close);

        return { open, close, isOpen: () => isOpenState, loadStats };
    }

    window.EchoMindKnowledge = { init };
})();

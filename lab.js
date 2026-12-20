/**
 * EchoMind AI — Phase 6 Data Analysis (CSV/Excel) & Restricted Coding Assistant Controller
 */
(() => {
    "use strict";

    function init(host) {
        const launchBtn = document.getElementById("codeDataLabBtn");
        const panel = document.getElementById("codeDataLabPanel");
        const closeBtn = document.getElementById("closeLabBtn");
        const errBanner = document.getElementById("labErrorBanner");

        // Data Analysis DOM
        const dsUploadForm = document.getElementById("labDatasetUploadForm");
        const dsFileInput = document.getElementById("labDatasetFile");
        const dsUploadBtn = document.getElementById("labDatasetUploadBtn");
        const dsSelect = document.getElementById("labDatasetSelect");
        const dsDeleteBtn = document.getElementById("labDatasetDeleteBtn");
        const dsExportPdfBtn = document.getElementById("labExportPdfBtn");
        const dsSummaryStrip = document.getElementById("labDatasetSummaryStrip");
        const dsStatsTableWrap = document.getElementById("labStatsTableWrap");
        const dsCleanBtn = document.getElementById("labCleanBtn");
        const dsFillStrategy = document.getElementById("labFillStrategy");
        const dsFilterForm = document.getElementById("labFilterForm");
        const dsFilterCol = document.getElementById("labFilterCol");
        const dsFilterOp = document.getElementById("labFilterOp");
        const dsFilterVal = document.getElementById("labFilterVal");
        const dsGroupForm = document.getElementById("labGroupForm");
        const dsGroupCol = document.getElementById("labGroupCol");
        const dsAggCol = document.getElementById("labAggCol");
        const dsAggFn = document.getElementById("labAggFn");
        const dsChartForm = document.getElementById("labChartForm");
        const dsChartType = document.getElementById("labChartType");
        const dsChartX = document.getElementById("labChartX");
        const dsChartY = document.getElementById("labChartY");
        const dsAskForm = document.getElementById("labDataAskForm");
        const dsAskInput = document.getElementById("labDataAskInput");
        const dsAskBtn = document.getElementById("labDataAskBtn");
        const dsResultOutput = document.getElementById("labDataResultOutput");

        // Coding Assistant DOM
        const codeLangSel = document.getElementById("labCodeLang");
        const codeTaskSel = document.getElementById("labCodeTask");
        const codePromptInput = document.getElementById("labCodePrompt");
        const codeEditor = document.getElementById("labCodeEditor");
        const codeErrorInput = document.getElementById("labCodeErrorInput");
        const codeAssistBtn = document.getElementById("labCodeAssistBtn");
        const codeRunPyBtn = document.getElementById("labRunPythonBtn");
        const codeSandboxOut = document.getElementById("labSandboxOutput");
        const codeAiOut = document.getElementById("labCodeAiOutput");

        // Image Studio DOM (Phase 7)
        const imgHwNote = document.getElementById("labImgHwNote");
        const imgBadges = document.getElementById("labImgBadges");
        const imgForm = document.getElementById("labImgForm");
        const imgPrompt = document.getElementById("labImgPrompt");
        const imgDimensions = document.getElementById("labImgDimensions");
        const imgVariations = document.getElementById("labImgVariations");
        const imgGenerateBtn = document.getElementById("labImgGenerateBtn");
        const imgGallery = document.getElementById("labImgGallery");

        let isOpenState = false;
        let currentTab = "data";
        let currentInspection = null;
        let lastAiNotes = "";

        function apiBase() {
            return (host.getApiBase ? host.getApiBase() : "").replace(/\/$/, "");
        }

        function showError(msg) {
            if (!errBanner) return;
            if (!msg) {
                errBanner.hidden = true;
                errBanner.textContent = "";
                return;
            }
            errBanner.textContent = msg;
            errBanner.hidden = false;
        }

        function esc(txt) {
            return String(txt || "")
                .replace(/&/g, "&amp;")
                .replace(/</g, "&lt;")
                .replace(/>/g, "&gt;")
                .replace(/"/g, "&quot;");
        }

        function switchTab(tab) {
            currentTab = tab || "data";
            if (!panel) return;
            panel.querySelectorAll("[data-lab-tab]").forEach((b) => {
                const act = b.getAttribute("data-lab-tab") === currentTab;
                b.classList.toggle("active", act);
                b.setAttribute("aria-selected", String(act));
            });
            panel.querySelectorAll("[data-lab-view]").forEach((v) => {
                v.hidden = v.getAttribute("data-lab-view") !== currentTab;
            });
        }

        function populateColumnSelects(headers, numericCols) {
            const allHeaders = headers || [];
            const nums = numericCols && numericCols.length ? numericCols : allHeaders;
            [dsFilterCol, dsGroupCol, dsChartX].forEach((sel) => {
                if (!sel) return;
                sel.innerHTML = "";
                for (const h of allHeaders) {
                    const o = document.createElement("option");
                    o.value = h;
                    o.textContent = h;
                    sel.appendChild(o);
                }
            });
            [dsAggCol, dsChartY].forEach((sel) => {
                if (!sel) return;
                sel.innerHTML = "";
                for (const h of nums) {
                    const o = document.createElement("option");
                    o.value = h;
                    o.textContent = h;
                    sel.appendChild(o);
                }
            });
        }

        function renderInspection(ins) {
            currentInspection = ins;
            if (!ins) {
                if (dsSummaryStrip) dsSummaryStrip.innerHTML = "";
                if (dsStatsTableWrap) dsStatsTableWrap.innerHTML = '<div class="memory-empty">Upload a CSV or Excel (.xlsx) file to inspect statistics, missing values, trends, and charts.</div>';
                return;
            }
            populateColumnSelects(ins.headers, ins.numericColumns);
            if (dsSummaryStrip) {
                dsSummaryStrip.innerHTML = `
                    <div class="prog-stat-card"><span class="prog-label">Rows</span><strong class="prog-val">${ins.rows}</strong></div>
                    <div class="prog-stat-card"><span class="prog-label">Columns</span><strong class="prog-val">${ins.columns}</strong></div>
                    <div class="prog-stat-card"><span class="prog-label">Missing Cells</span><strong class="prog-val">${ins.missingTotal}</strong></div>
                    <div class="prog-stat-card"><span class="prog-label">Duplicates</span><strong class="prog-val">${ins.duplicateRows}</strong></div>
                `;
            }
            if (dsStatsTableWrap) {
                let html = '<div class="md-table-wrap"><table><thead><tr><th>Column</th><th>Type</th><th>Missing</th><th>Unique</th><th>Mean</th><th>Min</th><th>Max</th></tr></thead><tbody>';
                for (const c of ins.columnProfiles || []) {
                    html += `<tr><td>${esc(c.name)}</td><td>${esc(c.dtype)}</td><td>${c.missing} (${c.missingPct}%)</td><td>${c.unique}</td><td>${c.mean ?? "-"}</td><td>${c.min ?? "-"}</td><td>${c.max ?? "-"}</td></tr>`;
                }
                html += "</tbody></table></div>";
                if (Array.isArray(ins.trends) && ins.trends.length) {
                    html += '<div class="gen-file-meta" style="margin-top:8px;">' +
                        ins.trends.map((t) => `<span class="gen-file-chip">${esc(t.column)}: ${esc(t.direction)} trend (slope ${t.slope})</span>`).join("") +
                        "</div>";
                }
                dsStatsTableWrap.innerHTML = html;
            }
        }

        async function loadDatasets(selectId) {
            if (window.location.protocol === "file:") return;
            try {
                const res = await fetch(`${apiBase()}/api/data/datasets`, { credentials: "include" });
                const d = await res.json().catch(() => ({}));
                if (!res.ok || !d.ok) return;
                const list = d.datasets || [];
                if (dsSelect) {
                    const prev = selectId || dsSelect.value;
                    dsSelect.innerHTML = "";
                    for (const ds of list) {
                        const o = document.createElement("option");
                        o.value = ds.id;
                        o.textContent = `${ds.filename} (${ds.rows}x${ds.columns})`;
                        dsSelect.appendChild(o);
                    }
                    if (list.length) {
                        dsSelect.value = list.some((x) => x.id === prev) ? prev : list[0].id;
                        await inspectSelectedDataset();
                    } else {
                        renderInspection(null);
                    }
                }
            } catch (e) {}
        }

        async function inspectSelectedDataset() {
            const id = dsSelect && dsSelect.value;
            if (!id) { renderInspection(null); return; }
            showError("");
            const res = await fetch(`${apiBase()}/api/data/inspect`, {
                method: "POST",
                credentials: "include",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ datasetId: id }),
            });
            const d = await res.json().catch(() => ({}));
            if (!res.ok || !d.ok) {
                showError(d.error || "Failed to inspect dataset.");
                return;
            }
            renderInspection(d.inspection);
        }

        function renderPreviewTableResult(title, headers, rows, downloadUrl, downloadName) {
            if (!dsResultOutput) return;
            dsResultOutput.hidden = false;
            let tblHtml = '<div class="md-table-wrap"><table><thead><tr>' + headers.map((h) => `<th>${esc(h)}</th>`).join("") + "</tr></thead><tbody>";
            for (const r of rows || []) {
                tblHtml += "<tr>" + r.map((c) => `<td>${esc(c)}</td>`).join("") + "</tr>";
            }
            tblHtml += "</tbody></table></div>";
            const dl = downloadUrl
                ? `<a class="gen-file-download-btn" href="${apiBase()}${downloadUrl}" download="${esc(downloadName || "result.csv")}" style="margin-top:8px;"><i class="fa-solid fa-download"></i> Download CSV</a>`
                : "";
            dsResultOutput.innerHTML = `<strong>${esc(title)}</strong>${tblHtml}${dl}`;
        }

        if (dsUploadForm) {
            dsUploadForm.addEventListener("submit", async (e) => {
                e.preventDefault();
                const f = dsFileInput && dsFileInput.files && dsFileInput.files[0];
                if (!f) return;
                dsUploadBtn.disabled = true;
                dsUploadBtn.textContent = "Analyzing...";
                showError("");
                try {
                    const fd = new FormData();
                    fd.append("file", f);
                    const res = await fetch(`${apiBase()}/api/data/upload`, { method: "POST", credentials: "include", body: fd });
                    const d = await res.json().catch(() => ({}));
                    if (!res.ok || !d.ok) {
                        showError(d.error || "Dataset upload failed.");
                    } else {
                        dsFileInput.value = "";
                        await loadDatasets(d.dataset && d.dataset.id);
                    }
                } finally {
                    dsUploadBtn.disabled = false;
                    dsUploadBtn.textContent = "Upload CSV / XLSX";
                }
            });
        }

        if (dsSelect) dsSelect.addEventListener("change", inspectSelectedDataset);
        if (dsDeleteBtn) {
            dsDeleteBtn.addEventListener("click", async () => {
                const id = dsSelect && dsSelect.value;
                if (!id) return;
                await fetch(`${apiBase()}/api/data/datasets/${encodeURIComponent(id)}`, { method: "DELETE", credentials: "include" });
                loadDatasets();
            });
        }

        async function runTransform(payload) {
            const id = dsSelect && dsSelect.value;
            if (!id) return showError("Upload or select a dataset first.");
            showError("");
            const res = await fetch(`${apiBase()}/api/data/transform`, {
                method: "POST",
                credentials: "include",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ datasetId: id, ...payload }),
            });
            const d = await res.json().catch(() => ({}));
            if (!res.ok || !d.ok) return showError(d.error || "Dataset operation failed.");
            renderPreviewTableResult(d.summary, d.headers, d.previewRows, d.artifactUrl, d.artifactFilename);
        }

        if (dsCleanBtn) dsCleanBtn.addEventListener("click", () => runTransform({ action: "clean", fillStrategy: (dsFillStrategy && dsFillStrategy.value) || "median" }));
        if (dsFilterForm) dsFilterForm.addEventListener("submit", (e) => {
            e.preventDefault();
            runTransform({ action: "filter", filterCol: dsFilterCol.value, filterOp: dsFilterOp.value, filterVal: dsFilterVal.value });
        });
        if (dsGroupForm) dsGroupForm.addEventListener("submit", (e) => {
            e.preventDefault();
            runTransform({ action: "group", groupCol: dsGroupCol.value, aggCol: dsAggCol.value, aggFunc: dsAggFn.value });
        });

        if (dsChartForm) {
            dsChartForm.addEventListener("submit", async (e) => {
                e.preventDefault();
                const id = dsSelect && dsSelect.value;
                if (!id) return showError("Select a dataset first.");
                showError("");
                const res = await fetch(`${apiBase()}/api/data/chart`, {
                    method: "POST",
                    credentials: "include",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        datasetId: id,
                        chartType: dsChartType.value,
                        xCol: dsChartX.value,
                        yCol: dsChartY.value,
                    }),
                });
                const d = await res.json().catch(() => ({}));
                if (!res.ok || !d.ok) return showError(d.error || "Chart generation failed.");
                if (dsResultOutput) {
                    dsResultOutput.hidden = false;
                    dsResultOutput.innerHTML = `
                        <strong>${esc(d.title)}</strong>
                        <div class="lab-chart-wrap"><img src="${apiBase()}${d.chartUrl}" alt="${esc(d.title)}"></div>
                        <a class="gen-file-download-btn" href="${apiBase()}${d.chartUrl}" download="${esc(d.chartFilename)}"><i class="fa-solid fa-download"></i> Download Chart PNG</a>
                    `;
                }
            });
        }

        if (dsExportPdfBtn) {
            dsExportPdfBtn.addEventListener("click", async () => {
                const id = dsSelect && dsSelect.value;
                if (!id) return showError("Select a dataset first.");
                showError("");
                const res = await fetch(`${apiBase()}/api/data/report`, {
                    method: "POST",
                    credentials: "include",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ datasetId: id, aiNotes: lastAiNotes }),
                });
                const d = await res.json().catch(() => ({}));
                if (!res.ok || !d.ok) return showError(d.error || "Report export failed.");
                if (dsResultOutput) {
                    dsResultOutput.hidden = false;
                    dsResultOutput.innerHTML = `
                        <strong>Analysis PDF Report Ready</strong>
                        <div style="margin-top:8px;"><a class="gen-file-download-btn" href="${apiBase()}${d.reportUrl}" download="${esc(d.reportFilename)}"><i class="fa-solid fa-file-pdf"></i> Download Analysis Report PDF</a></div>
                    `;
                }
            });
        }

        if (dsAskForm) {
            dsAskForm.addEventListener("submit", async (e) => {
                e.preventDefault();
                const id = dsSelect && dsSelect.value;
                const q = dsAskInput && dsAskInput.value.trim();
                if (!id || !q) return showError("Select a dataset and enter an analysis question.");
                dsAskBtn.disabled = true;
                dsAskBtn.textContent = "Computing...";
                showError("");
                try {
                    const res = await fetch(`${apiBase()}/api/data/ask`, {
                        method: "POST",
                        credentials: "include",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({
                            datasetId: id,
                            question: q,
                            model: host.getModel ? host.getModel() : null,
                        }),
                    });
                    const d = await res.json().catch(() => ({}));
                    if (!res.ok || !d.ok) return showError(d.error || "AI data analysis failed.");
                    lastAiNotes = d.answer || "";
                    if (dsResultOutput) {
                        dsResultOutput.hidden = false;
                        const mdBox = document.createElement("div");
                        mdBox.className = "msg-content assistant";
                        const combined = `${d.answer}\n\n\`\`\`python\n${d.generatedCode || ""}\n\`\`\`\n**Sandbox Output:**\n\`\`\`text\n${(d.execution && (d.execution.stdout || d.execution.stderr)) || "(empty)"}\n\`\`\``;
                        if (host.renderMarkdown) host.renderMarkdown(mdBox, combined);
                        else mdBox.textContent = combined;
                        dsResultOutput.innerHTML = "";
                        dsResultOutput.appendChild(mdBox);
                    }
                } finally {
                    dsAskBtn.disabled = false;
                    dsAskBtn.textContent = "Analyze with Python";
                }
            });
        }

        // ---------------- CODING ASSISTANT ----------------
        if (codeLangSel && codeRunPyBtn) {
            const syncRunBtn = () => {
                codeRunPyBtn.disabled = codeLangSel.value !== "Python";
            };
            codeLangSel.addEventListener("change", syncRunBtn);
            syncRunBtn();
        }

        if (codeAssistBtn) {
            codeAssistBtn.addEventListener("click", async () => {
                codeAssistBtn.disabled = true;
                codeAssistBtn.textContent = "Analyzing...";
                showError("");
                try {
                    const res = await fetch(`${apiBase()}/api/code/assist`, {
                        method: "POST",
                        credentials: "include",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({
                            language: (codeLangSel && codeLangSel.value) || "Python",
                            task: (codeTaskSel && codeTaskSel.value) || "generate",
                            prompt: (codePromptInput && codePromptInput.value) || "",
                            code: (codeEditor && codeEditor.value) || "",
                            errorText: (codeErrorInput && codeErrorInput.value) || "",
                            responseLang: host.getLanguage ? host.getLanguage() : "auto",
                            model: host.getModel ? host.getModel() : null,
                        }),
                    });
                    const d = await res.json().catch(() => ({}));
                    if (!res.ok || !d.ok) return showError(d.error || "Code assistant failed.");
                    if (codeAiOut) {
                        codeAiOut.hidden = false;
                        codeAiOut.innerHTML = "";
                        const md = document.createElement("div");
                        md.className = "msg-content assistant";
                        if (host.renderMarkdown) host.renderMarkdown(md, d.reply || "");
                        else md.textContent = d.reply || "";
                        codeAiOut.appendChild(md);
                    }
                } finally {
                    codeAssistBtn.disabled = false;
                    codeAssistBtn.textContent = "Ask Local Coding AI";
                }
            });
        }

        if (codeRunPyBtn) {
            codeRunPyBtn.addEventListener("click", async () => {
                const code = (codeEditor && codeEditor.value) || "";
                if (!code.trim()) return showError("Paste Python code into the editor first.");
                codeRunPyBtn.disabled = true;
                codeRunPyBtn.textContent = "Running...";
                showError("");
                try {
                    const res = await fetch(`${apiBase()}/api/code/run-python`, {
                        method: "POST",
                        credentials: "include",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ code, stdin: "" }),
                    });
                    const d = await res.json().catch(() => ({}));
                    if (codeSandboxOut) {
                        codeSandboxOut.hidden = false;
                        const statusTxt = d.blocked ? "BLOCKED BY SANDBOX" : (d.ok ? `PASSED (${d.durationMs} ms)` : `ERROR (exit ${d.exitCode})`);
                        codeSandboxOut.innerHTML = `
                            <strong>Restricted Python Sandbox — ${esc(statusTxt)}</strong>
                            <pre class="lab-sandbox-pre">${esc(d.stdout || "")}${d.stderr ? `\n[stderr] ${esc(d.stderr)}` : ""}</pre>
                        `;
                        if (!d.ok && d.stderr && codeErrorInput) {
                            codeErrorInput.value = d.stderr;
                        }
                    }
                } finally {
                    codeRunPyBtn.disabled = (codeLangSel && codeLangSel.value !== "Python");
                    codeRunPyBtn.textContent = "Run in Restricted Python Sandbox";
                }
            });
        }

        // ---------------- IMAGE STUDIO (PHASE 7) ----------------
        function renderImageGallery(items) {
            if (!imgGallery) return;
            imgGallery.innerHTML = "";
            if (!items || !items.length) {
                imgGallery.innerHTML = '<div class="memory-empty">No generated local images saved yet.</div>';
                return;
            }
            for (const im of items) {
                const card = document.createElement("div");
                card.className = "study-subcard";
                card.innerHTML = `
                    <div class="lab-chart-wrap"><img src="${apiBase()}${esc(im.url)}" alt="${esc(im.prompt)}"></div>
                    <div style="font-size:12px;color:#cbd5e1;margin-bottom:6px;">${esc(im.prompt)} (${im.width}x${im.height})</div>
                `;
                const row = document.createElement("div");
                row.className = "study-form-row";
                const dl = document.createElement("a");
                dl.className = "gen-file-download-btn";
                dl.href = `${apiBase()}${im.url}`;
                dl.setAttribute("download", im.filename || "image.png");
                dl.innerHTML = '<i class="fa-solid fa-download"></i><span>Save PNG</span>';
                const del = document.createElement("button");
                del.type = "button";
                del.className = "secondary-btn danger";
                del.textContent = "Delete";
                del.addEventListener("click", async () => {
                    await fetch(`${apiBase()}/api/images/files/${encodeURIComponent(im.filename)}`, { method: "DELETE", credentials: "include" });
                    loadImageCapabilities();
                });
                row.append(dl, del);
                card.appendChild(row);
                imgGallery.appendChild(card);
            }
        }

        async function loadImageCapabilities() {
            if (window.location.protocol === "file:") return;
            try {
                const res = await fetch(`${apiBase()}/api/images/capabilities`, { credentials: "include" });
                const d = await res.json().catch(() => ({}));
                if (!res.ok || !d.ok) return;
                if (imgHwNote) imgHwNote.textContent = d.hardwareNote || "";
                if (imgBadges) {
                    const eng = d.engines && d.engines.activeEngine ? d.engines.activeEngine.label : "No Local Diffusion Engine Active";
                    imgBadges.innerHTML = `
                        <span class="gen-file-chip">${esc(d.hardwareStatus || "Hardware Checked")}</span>
                        <span class="gen-file-chip">${esc(eng)}</span>
                        <span class="gen-file-chip">Max Variations: ${d.maxVariations || 2}</span>
                    `;
                }
                if (imgGenerateBtn) {
                    imgGenerateBtn.textContent = d.ready ? "Generate Locally" : "Local Image Engine Required";
                }
                renderImageGallery(d.gallery || []);
            } catch (e) {}
        }

        if (imgForm) {
            imgForm.addEventListener("submit", async (e) => {
                e.preventDefault();
                const pr = (imgPrompt && imgPrompt.value.trim()) || "";
                if (!pr) return;
                const [wStr, hStr] = String((imgDimensions && imgDimensions.value) || "512x512").split("x");
                if (imgGenerateBtn) {
                    imgGenerateBtn.disabled = true;
                    imgGenerateBtn.textContent = "Generating locally...";
                }
                showError("");
                try {
                    const res = await fetch(`${apiBase()}/api/images/generate`, {
                        method: "POST",
                        credentials: "include",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({
                            prompt: pr,
                            width: Number(wStr || 512),
                            height: Number(hStr || 512),
                            variations: Number((imgVariations && imgVariations.value) || 1),
                        }),
                    });
                    const d = await res.json().catch(() => ({}));
                    if (!res.ok || !d.ok) {
                        showError(d.error || "Local image generation is unavailable on this hardware/setup.");
                    } else {
                        await loadImageCapabilities();
                    }
                } finally {
                    if (imgGenerateBtn) {
                        imgGenerateBtn.disabled = false;
                        imgGenerateBtn.textContent = "Generate Locally";
                    }
                }
            });
        }

        if (panel) {
            panel.querySelectorAll("[data-lab-tab]").forEach((btn) => {
                btn.addEventListener("click", () => {
                    const t = btn.getAttribute("data-lab-tab");
                    switchTab(t);
                    if (t === "image") loadImageCapabilities();
                });
            });
        }

        function open() {
            if (!panel) return;
            if (host.onBeforeOpen) host.onBeforeOpen();
            isOpenState = true;
            panel.hidden = false;
            document.body.classList.add("lab-mode-open");
            if (host.closeSidebar) host.closeSidebar();
            loadDatasets();
            if (currentTab === "image") loadImageCapabilities();
        }

        function close() {
            if (!panel) return;
            isOpenState = false;
            panel.hidden = true;
            document.body.classList.remove("lab-mode-open");
        }

        if (launchBtn) launchBtn.addEventListener("click", open);
        if (closeBtn) closeBtn.addEventListener("click", close);

        return { open, close, isOpen: () => isOpenState };
    }

    window.EchoMindLab = { init };
})();

/**
 * EchoMind AI — Smart Learning Mode (Study Mode) Frontend Controller
 * Connects Explain Topic, Study Notes, Interactive Quizzes, Practice Questions,
 * Exam Prep Timetables, Document Summaries & Per-User Learning Progress to FastAPI + Ollama.
 */
(() => {
    "use strict";

    function init(host) {
        const studyModeBtn = document.getElementById("studyModeBtn");
        const studyModePanel = document.getElementById("studyModePanel");
        const closeStudyModeBtn = document.getElementById("closeStudyModeBtn");
        const studyCardsGrid = document.getElementById("studyCardsGrid");
        const studyErrorBanner = document.getElementById("studyErrorBanner");

        const explainForm = document.getElementById("studyExplainForm");
        const explainTopic = document.getElementById("studyExplainTopic");
        const explainLevel = document.getElementById("studyExplainLevel");
        const explainUseDocs = document.getElementById("studyExplainUseDocs");
        const explainBtn = document.getElementById("studyExplainBtn");
        const explainOutput = document.getElementById("studyExplainOutput");

        const notesForm = document.getElementById("studyNotesForm");
        const notesTopic = document.getElementById("studyNotesTopic");
        const notesLevel = document.getElementById("studyNotesLevel");
        const notesBtn = document.getElementById("studyNotesBtn");
        const notesOutput = document.getElementById("studyNotesOutput");
        const savedNotesCount = document.getElementById("savedNotesCount");
        const savedNotesList = document.getElementById("savedNotesList");

        const quizForm = document.getElementById("studyQuizForm");
        const quizTopic = document.getElementById("studyQuizTopic");
        const quizType = document.getElementById("studyQuizType");
        const quizDiff = document.getElementById("studyQuizDiff");
        const quizCount = document.getElementById("studyQuizCount");
        const quizBtn = document.getElementById("studyQuizBtn");
        const quizRunnerContainer = document.getElementById("quizRunnerContainer");

        const practiceForm = document.getElementById("studyPracticeForm");
        const practiceTopic = document.getElementById("studyPracticeTopic");
        const practiceDiff = document.getElementById("studyPracticeDiff");
        const practiceBtn = document.getElementById("studyPracticeBtn");
        const practiceOutput = document.getElementById("studyPracticeOutput");

        const examForm = document.getElementById("studyExamForm");
        const examSubject = document.getElementById("studyExamSubject");
        const examTopic = document.getElementById("studyExamTopic");
        const examDate = document.getElementById("studyExamDate");
        const examBtn = document.getElementById("studyExamBtn");
        const examPlansList = document.getElementById("examPlansList");

        const docsForm = document.getElementById("studyDocsForm");
        const docsFocus = document.getElementById("studyDocsFocus");
        const docsLevel = document.getElementById("studyDocsLevel");
        const docsBtn = document.getElementById("studyDocsBtn");
        const docsSelectedNote = document.getElementById("studyDocsSelectedNote");
        const docsOutput = document.getElementById("studyDocsOutput");

        const flashForm = document.getElementById("studyFlashcardsForm");
        const flashTopic = document.getElementById("studyFlashTopic");
        const flashLevel = document.getElementById("studyFlashLevel");
        const flashCount = document.getElementById("studyFlashCount");
        const flashBtn = document.getElementById("studyFlashBtn");
        const flashDeckWrap = document.getElementById("flashcardDeckWrap");

        const progTopicsCount = document.getElementById("progTopicsCount");
        const progQuizzesCount = document.getElementById("progQuizzesCount");
        const progAvgScore = document.getElementById("progAvgScore");
        const progTasksDone = document.getElementById("progTasksDone");
        const progNeedsPracticeList = document.getElementById("progNeedsPracticeList");
        const progScoresList = document.getElementById("progScoresList");
        const progTopicsList = document.getElementById("progTopicsList");

        let studyOpen = false;
        let currentTab = "explain";
        let currentQuiz = null;

        // Default exam date picker cleanly to +7 days
        if (examDate && !examDate.value) {
            const d = new Date(Date.now() + 7 * 86400000);
            examDate.value = d.toISOString().slice(0, 10);
        }

        function apiBase() {
            return (host.getApiBase ? host.getApiBase() : "").replace(/\/$/, "");
        }

        function showError(msg) {
            if (!studyErrorBanner) return;
            if (!msg) {
                studyErrorBanner.hidden = true;
                studyErrorBanner.textContent = "";
                return;
            }
            studyErrorBanner.textContent = msg;
            studyErrorBanner.hidden = false;
        }

        async function apiJson(path, options = {}) {
            if (window.location.protocol === "file:") {
                throw new Error("Study Mode requires the Python FastAPI server (cannot run via file://).");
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
            if (res.status === 401 || res.status === 403) {
                window.location.href = "login.html";
                return null;
            }
            const data = await res.json().catch(() => ({}));
            if (!res.ok || data.ok === false) {
                throw new Error(data.error || `Request failed (HTTP ${res.status}).`);
            }
            return data;
        }

        function renderMarkdownIntoCard(container, headingTitle, markdownText, extraActions = []) {
            if (!container) return;
            container.hidden = false;
            container.innerHTML = "";

            const head = document.createElement("div");
            head.className = "study-output-head";
            const titleEl = document.createElement("strong");
            titleEl.textContent = headingTitle;

            const actWrap = document.createElement("div");
            actWrap.className = "study-output-actions";

            const speakBtn = document.createElement("button");
            speakBtn.type = "button";
            speakBtn.className = "voice-pill-btn";
            speakBtn.innerHTML = '<i class="fa-solid fa-volume-high"></i><span>Listen</span>';
            speakBtn.addEventListener("click", () => {
                if (host.speakText) host.speakText(markdownText, speakBtn);
            });
            actWrap.appendChild(speakBtn);

            for (const act of extraActions) {
                const btn = document.createElement("button");
                btn.type = "button";
                btn.className = "voice-pill-btn";
                btn.textContent = act.label;
                btn.addEventListener("click", act.onClick);
                actWrap.appendChild(btn);
            }

            head.append(titleEl, actWrap);

            const body = document.createElement("div");
            body.className = "msg-content assistant";
            if (host.renderMarkdown) {
                host.renderMarkdown(body, markdownText);
            } else {
                body.textContent = markdownText;
            }

            container.append(head, body);
        }

        function switchTab(tabName) {
            currentTab = tabName;
            showError("");
            if (studyCardsGrid) {
                studyCardsGrid.querySelectorAll(".study-tool-card").forEach((btn) => {
                    const active = btn.getAttribute("data-study-tab") === tabName;
                    btn.classList.toggle("active", active);
                    btn.setAttribute("aria-selected", String(active));
                });
            }
            if (studyModePanel) {
                studyModePanel.querySelectorAll(".study-view").forEach((v) => {
                    v.hidden = v.getAttribute("data-view") !== tabName;
                });
            }
            if (tabName === "docs") {
                updateDocsStatusNote();
            } else if (tabName === "notes" || tabName === "exam" || tabName === "progress") {
                loadProgressAndSavedData();
            }
        }

        function updateDocsStatusNote() {
            if (!docsSelectedNote) return;
            const docs = host.getDocuments ? host.getDocuments() : [];
            const selectedIds = host.getSelectedDocIds ? host.getSelectedDocIds() : [];
            if (!docs.length) {
                docsSelectedNote.textContent = "No documents uploaded yet. Return to Chat and click the paperclip to upload PDF/text notes.";
            } else {
                docsSelectedNote.textContent = `${selectedIds.length || docs.length} document(s) ready for grounded study summary (${docs.map((d) => d.filename).join(", ")}).`;
            }
        }

        function renderProgress(progress) {
            if (!progress) return;
            if (progTopicsCount) progTopicsCount.textContent = String(progress.topicsStudiedCount || 0);
            if (progQuizzesCount) progQuizzesCount.textContent = String(progress.quizzesAttempted || 0);
            if (progAvgScore) {
                progAvgScore.textContent = progress.averageScorePct !== null && progress.averageScorePct !== undefined
                    ? `${progress.averageScorePct}%`
                    : "—";
            }
            if (progTasksDone) {
                progTasksDone.textContent = `${progress.completedTasks || 0} / ${progress.totalTasks || 0}`;
            }

            if (progNeedsPracticeList) {
                progNeedsPracticeList.innerHTML = "";
                const items = progress.needsPractice || [];
                if (!items.length) {
                    progNeedsPracticeList.innerHTML = '<p class="study-helper-note">No low-scoring topics right now.</p>';
                } else {
                    for (const np of items) {
                        const row = document.createElement("div");
                        row.className = "study-saved-item";
                        row.innerHTML = `<div class="study-item-meta"><strong></strong><span></span></div>`;
                        row.querySelector("strong").textContent = np.topic;
                        row.querySelector("span").textContent = `Avg ${np.averageScorePct}% across ${np.attempts} quiz(zes)`;
                        const retryBtn = document.createElement("button");
                        retryBtn.type = "button";
                        retryBtn.className = "voice-pill-btn";
                        retryBtn.textContent = "Quiz Again";
                        retryBtn.addEventListener("click", () => {
                            if (quizTopic) quizTopic.value = np.topic;
                            switchTab("quiz");
                        });
                        row.appendChild(retryBtn);
                        progNeedsPracticeList.appendChild(row);
                    }
                }
            }

            if (progScoresList) {
                progScoresList.innerHTML = "";
                const scores = progress.recentQuizScores || [];
                if (!scores.length) {
                    progScoresList.innerHTML = '<p class="study-helper-note">Complete a quiz to record your scores.</p>';
                } else {
                    for (const sc of scores) {
                        const row = document.createElement("div");
                        row.className = "study-saved-item";
                        row.innerHTML = `<div class="study-item-meta"><strong></strong><span></span></div>`;
                        row.querySelector("strong").textContent = `${sc.topic} (${sc.difficulty})`;
                        row.querySelector("span").textContent = `Score: ${sc.score} / ${sc.total} (${sc.percentage}%)`;
                        progScoresList.appendChild(row);
                    }
                }
            }

            if (progTopicsList) {
                progTopicsList.innerHTML = "";
                const topics = progress.topicsStudied || [];
                if (!topics.length) {
                    progTopicsList.innerHTML = '<p class="study-helper-note">No topics studied yet.</p>';
                } else {
                    for (const t of topics) {
                        const row = document.createElement("div");
                        row.className = "study-saved-item";
                        row.innerHTML = `<div class="study-item-meta"><strong></strong><span></span></div>`;
                        row.querySelector("strong").textContent = t.topic;
                        row.querySelector("span").textContent = `${t.level} • ${t.sessionsCount} session(s)`;
                        progTopicsList.appendChild(row);
                    }
                }
            }
        }

        function renderSavedNotes(notes) {
            if (savedNotesCount) savedNotesCount.textContent = String((notes || []).length);
            if (!savedNotesList) return;
            savedNotesList.innerHTML = "";
            if (!notes || !notes.length) {
                savedNotesList.innerHTML = '<p class="study-helper-note">No saved notes yet. Generate study notes above to save them.</p>';
                return;
            }
            for (const note of notes) {
                const row = document.createElement("div");
                row.className = "study-saved-item";
                const meta = document.createElement("div");
                meta.className = "study-item-meta";
                meta.innerHTML = "<strong></strong><span></span>";
                meta.querySelector("strong").textContent = note.title;
                meta.querySelector("span").textContent = new Date(note.createdAt).toLocaleString();

                const acts = document.createElement("div");
                acts.className = "study-output-actions";

                const viewBtn = document.createElement("button");
                viewBtn.type = "button";
                viewBtn.className = "voice-pill-btn";
                viewBtn.textContent = "View";
                viewBtn.addEventListener("click", () => {
                    renderMarkdownIntoCard(notesOutput, note.title, note.contentMarkdown, [
                        {
                            label: "Download .md",
                            onClick: () => {
                                window.location.href = `${apiBase()}/api/study/notes/${encodeURIComponent(note.id)}/download`;
                            }
                        }
                    ]);
                });

                const dlBtn = document.createElement("button");
                dlBtn.type = "button";
                dlBtn.className = "voice-pill-btn";
                dlBtn.textContent = "Download";
                dlBtn.addEventListener("click", () => {
                    window.location.href = `${apiBase()}/api/study/notes/${encodeURIComponent(note.id)}/download`;
                });

                const delBtn = document.createElement("button");
                delBtn.type = "button";
                delBtn.className = "voice-pill-btn danger";
                delBtn.textContent = "Delete";
                delBtn.addEventListener("click", async () => {
                    try {
                        await apiJson(`/api/study/notes/${encodeURIComponent(note.id)}`, { method: "DELETE" });
                        await loadProgressAndSavedData();
                    } catch (err) {
                        showError(err.message);
                    }
                });

                acts.append(viewBtn, dlBtn, delBtn);
                row.append(meta, acts);
                savedNotesList.appendChild(row);
            }
        }

        function renderExamPlans(plans) {
            if (!examPlansList) return;
            examPlansList.innerHTML = "";
            if (!plans || !plans.length) {
                examPlansList.innerHTML = '<p class="study-helper-note">Enter a subject, topic, and exam date above to create a revision timetable.</p>';
                return;
            }
            for (const plan of plans) {
                const card = document.createElement("div");
                card.className = "exam-plan-card";

                const head = document.createElement("div");
                head.className = "study-output-head";
                const title = document.createElement("strong");
                title.textContent = `${plan.subject}: ${plan.topic} (Exam: ${plan.examDate})`;
                const delBtn = document.createElement("button");
                delBtn.type = "button";
                delBtn.className = "voice-pill-btn danger";
                delBtn.textContent = "Delete Plan";
                delBtn.addEventListener("click", async () => {
                    try {
                        await apiJson(`/api/study/plans/${encodeURIComponent(plan.id)}`, { method: "DELETE" });
                        await loadProgressAndSavedData();
                    } catch (err) {
                        showError(err.message);
                    }
                });
                head.append(title, delBtn);

                const sum = document.createElement("p");
                sum.className = "study-helper-note";
                sum.textContent = plan.planSummary;

                const taskList = document.createElement("div");
                taskList.className = "study-saved-list";
                for (const t of (plan.tasks || [])) {
                    const label = document.createElement("label");
                    label.className = `exam-task-row${t.completed ? " done" : ""}`;
                    const cb = document.createElement("input");
                    cb.type = "checkbox";
                    cb.checked = Boolean(t.completed);
                    cb.addEventListener("change", async () => {
                        try {
                            const res = await apiJson(`/api/study/tasks/${encodeURIComponent(t.id)}`, {
                                method: "PATCH",
                                body: JSON.stringify({ completed: Boolean(cb.checked) })
                            });
                            label.classList.toggle("done", Boolean(cb.checked));
                            if (res && res.progress) renderProgress(res.progress);
                        } catch (err) {
                            cb.checked = !cb.checked;
                            showError(err.message);
                        }
                    });
                    const txt = document.createElement("span");
                    txt.textContent = `${t.dayLabel} (${t.targetDate}): ${t.taskText}`;
                    label.append(cb, txt);
                    taskList.appendChild(label);
                }

                card.append(head, sum, taskList);
                if (Array.isArray(plan.practiceQuestions) && plan.practiceQuestions.length) {
                    const pqTitle = document.createElement("strong");
                    pqTitle.style.fontSize = "12.5px";
                    pqTitle.textContent = "Practice Questions:";
                    const ul = document.createElement("ul");
                    ul.style.marginLeft = "18px";
                    ul.style.fontSize = "12.5px";
                    ul.style.color = "#cbd5e1";
                    for (const q of plan.practiceQuestions) {
                        const li = document.createElement("li");
                        li.textContent = q;
                        ul.appendChild(li);
                    }
                    card.append(pqTitle, ul);
                }
                examPlansList.appendChild(card);
            }
        }

        function renderQuizRunner(quiz) {
            currentQuiz = quiz;
            if (!quizRunnerContainer) return;
            quizRunnerContainer.hidden = false;
            quizRunnerContainer.innerHTML = "";

            const head = document.createElement("div");
            head.className = "study-output-head";
            head.innerHTML = `<strong>${quiz.topic} — ${quiz.difficulty} Quiz</strong>`;
            quizRunnerContainer.appendChild(head);

            const form = document.createElement("form");
            form.style.display = "flex";
            form.style.flexDirection = "column";
            form.style.gap = "12px";

            for (const q of quiz.questions) {
                const qCard = document.createElement("div");
                qCard.className = "quiz-q-card";
                qCard.setAttribute("data-qid", q.id);

                const title = document.createElement("div");
                title.className = "quiz-q-title";
                title.textContent = `${q.id.toUpperCase()}: ${q.question}`;
                qCard.appendChild(title);

                if (q.type === "mcq" || q.type === "true_false") {
                    const optsDiv = document.createElement("div");
                    optsDiv.className = "quiz-options";
                    for (const optText of q.options || []) {
                        const lbl = document.createElement("label");
                        lbl.className = "quiz-opt-label";
                        const radio = document.createElement("input");
                        radio.type = "radio";
                        radio.name = `quiz_${q.id}`;
                        radio.value = optText;
                        const span = document.createElement("span");
                        span.textContent = optText;
                        lbl.append(radio, span);
                        optsDiv.appendChild(lbl);
                    }
                    qCard.appendChild(optsDiv);
                } else {
                    const inp = document.createElement("input");
                    inp.type = "text";
                    inp.className = "quiz-short-input";
                    inp.name = `quiz_${q.id}`;
                    inp.placeholder = "Type your short answer...";
                    qCard.appendChild(inp);
                }

                form.appendChild(qCard);
            }

            const submitBtn = document.createElement("button");
            submitBtn.type = "submit";
            submitBtn.className = "primary-btn";
            submitBtn.id = "submitQuizBtn";
            submitBtn.textContent = "Submit Quiz";
            form.appendChild(submitBtn);

            form.addEventListener("submit", async (e) => {
                e.preventDefault();
                if (!currentQuiz) return;
                submitBtn.disabled = true;
                submitBtn.textContent = "Grading...";
                showError("");

                const answers = {};
                for (const q of currentQuiz.questions) {
                    if (q.type === "mcq" || q.type === "true_false") {
                        const picked = form.querySelector(`input[name="quiz_${q.id}"]:checked`);
                        answers[q.id] = picked ? picked.value : "";
                    } else {
                        const inp = form.querySelector(`input[name="quiz_${q.id}"]`);
                        answers[q.id] = inp ? inp.value.trim() : "";
                    }
                }

                try {
                    const graded = await apiJson(`/api/study/quiz/${encodeURIComponent(currentQuiz.quizId)}/submit`, {
                        method: "POST",
                        body: JSON.stringify({ answers })
                    });
                    if (!graded) return;

                    const banner = document.createElement("div");
                    banner.className = "quiz-score-banner";
                    banner.textContent = `Quiz Score: ${graded.score} / ${graded.total} (${graded.percentage}%)`;
                    quizRunnerContainer.insertBefore(banner, form);

                    for (const resItem of graded.results || []) {
                        const card = form.querySelector(`.quiz-q-card[data-qid="${resItem.id}"]`);
                        if (!card) continue;
                        card.classList.add(resItem.isCorrect ? "correct" : "incorrect");
                        const fb = document.createElement("div");
                        fb.className = "quiz-feedback";
                        fb.innerHTML = `<strong>${resItem.isCorrect ? "Correct" : "Incorrect"}</strong> — Correct Answer: <em></em><br><span></span>`;
                        fb.querySelector("em").textContent = resItem.correctAnswer;
                        fb.querySelector("span").textContent = resItem.explanation;
                        card.appendChild(fb);
                    }
                    submitBtn.remove();
                    if (graded.progress) renderProgress(graded.progress);
                } catch (err) {
                    showError(err.message);
                    submitBtn.disabled = false;
                    submitBtn.textContent = "Submit Quiz";
                }
            });

            quizRunnerContainer.appendChild(form);
        }

        async function loadProgressAndSavedData() {
            try {
                const data = await apiJson("/api/study/progress");
                if (!data) return;
                renderProgress(data.progress);
                renderSavedNotes(data.notes);
                renderExamPlans(data.plans);
            } catch (err) {}
        }

        // Form Submissions
        if (explainForm) {
            explainForm.addEventListener("submit", async (e) => {
                e.preventDefault();
                showError("");
                const topic = explainTopic.value.trim();
                if (!topic) return;
                explainBtn.disabled = true;
                explainBtn.textContent = "Explaining...";
                try {
                    const data = await apiJson("/api/study/explain", {
                        method: "POST",
                        body: JSON.stringify({
                            topic,
                            level: explainLevel.value,
                            language: host.getLanguage ? host.getLanguage() : "auto",
                            documentIds: explainUseDocs && explainUseDocs.checked && host.getSelectedDocIds ? host.getSelectedDocIds() : [],
                            model: host.getModel ? host.getModel() : undefined
                        })
                    });
                    if (data) {
                        renderMarkdownIntoCard(explainOutput, `${data.topic} (${data.level})`, data.explanation, [
                            {
                                label: "Generate Notes",
                                onClick: () => {
                                    if (notesTopic) notesTopic.value = data.topic;
                                    if (notesLevel) notesLevel.value = data.level;
                                    switchTab("notes");
                                }
                            }
                        ]);
                    }
                } catch (err) {
                    showError(err.message);
                } finally {
                    explainBtn.disabled = false;
                    explainBtn.textContent = "Explain";
                }
            });
        }

        if (notesForm) {
            notesForm.addEventListener("submit", async (e) => {
                e.preventDefault();
                showError("");
                const topic = notesTopic.value.trim();
                if (!topic) return;
                notesBtn.disabled = true;
                notesBtn.textContent = "Generating...";
                try {
                    const data = await apiJson("/api/study/notes", {
                        method: "POST",
                        body: JSON.stringify({
                            topic,
                            level: notesLevel.value,
                            language: host.getLanguage ? host.getLanguage() : "auto",
                            documentIds: host.getSelectedDocIds ? host.getSelectedDocIds() : [],
                            saveNote: true,
                            model: host.getModel ? host.getModel() : undefined
                        })
                    });
                    if (data) {
                        const actions = [];
                        if (data.savedNote) {
                            actions.push({
                                label: "Download .md",
                                onClick: () => {
                                    window.location.href = `${apiBase()}/api/study/notes/${encodeURIComponent(data.savedNote.id)}/download`;
                                }
                            });
                        }
                        renderMarkdownIntoCard(notesOutput, `Study Notes: ${data.topic}`, data.notesMarkdown, actions);
                        await loadProgressAndSavedData();
                    }
                } catch (err) {
                    showError(err.message);
                } finally {
                    notesBtn.disabled = false;
                    notesBtn.textContent = "Generate & Save";
                }
            });
        }

        if (quizForm) {
            quizForm.addEventListener("submit", async (e) => {
                e.preventDefault();
                showError("");
                const topic = quizTopic.value.trim();
                if (!topic) return;
                quizBtn.disabled = true;
                quizBtn.textContent = "Building Quiz...";
                try {
                    const data = await apiJson("/api/study/quiz", {
                        method: "POST",
                        body: JSON.stringify({
                            topic,
                            questionType: quizType.value,
                            difficulty: quizDiff.value,
                            count: Number(quizCount.value || 3),
                            language: host.getLanguage ? host.getLanguage() : "auto",
                            documentIds: host.getSelectedDocIds ? host.getSelectedDocIds() : [],
                            model: host.getModel ? host.getModel() : undefined
                        })
                    });
                    if (data) renderQuizRunner(data);
                } catch (err) {
                    showError(err.message);
                } finally {
                    quizBtn.disabled = false;
                    quizBtn.textContent = "Generate Quiz";
                }
            });
        }

        if (practiceForm) {
            practiceForm.addEventListener("submit", async (e) => {
                e.preventDefault();
                showError("");
                const topic = practiceTopic.value.trim();
                if (!topic) return;
                practiceBtn.disabled = true;
                practiceBtn.textContent = "Creating...";
                try {
                    const data = await apiJson("/api/study/practice", {
                        method: "POST",
                        body: JSON.stringify({
                            topic,
                            difficulty: practiceDiff.value,
                            count: 4,
                            language: host.getLanguage ? host.getLanguage() : "auto",
                            documentIds: host.getSelectedDocIds ? host.getSelectedDocIds() : [],
                            model: host.getModel ? host.getModel() : undefined
                        })
                    });
                    if (data) renderMarkdownIntoCard(practiceOutput, `Practice: ${data.topic} (${data.difficulty})`, data.contentMarkdown);
                } catch (err) {
                    showError(err.message);
                } finally {
                    practiceBtn.disabled = false;
                    practiceBtn.textContent = "Create Practice Set";
                }
            });
        }

        if (examForm) {
            examForm.addEventListener("submit", async (e) => {
                e.preventDefault();
                showError("");
                const subject = examSubject.value.trim();
                const topic = examTopic.value.trim();
                const dt = examDate.value;
                if (!subject || !topic || !dt) return;
                examBtn.disabled = true;
                examBtn.textContent = "Planning...";
                try {
                    const data = await apiJson("/api/study/exam-plan", {
                        method: "POST",
                        body: JSON.stringify({
                            subject,
                            topic,
                            examDate: dt,
                            language: host.getLanguage ? host.getLanguage() : "auto",
                            documentIds: host.getSelectedDocIds ? host.getSelectedDocIds() : [],
                            model: host.getModel ? host.getModel() : undefined
                        })
                    });
                    if (data) await loadProgressAndSavedData();
                } catch (err) {
                    showError(err.message);
                } finally {
                    examBtn.disabled = false;
                    examBtn.textContent = "Build Plan";
                }
            });
        }

        if (docsForm) {
            docsForm.addEventListener("submit", async (e) => {
                e.preventDefault();
                showError("");
                docsBtn.disabled = true;
                docsBtn.textContent = "Summarizing...";
                try {
                    const data = await apiJson("/api/study/summarize-docs", {
                        method: "POST",
                        body: JSON.stringify({
                            documentIds: host.getSelectedDocIds ? host.getSelectedDocIds() : [],
                            focusTopic: docsFocus ? docsFocus.value.trim() : "",
                            level: docsLevel.value,
                            language: host.getLanguage ? host.getLanguage() : "auto",
                            model: host.getModel ? host.getModel() : undefined
                        })
                    });
                    if (data) renderMarkdownIntoCard(docsOutput, "Document Study Summary", data.summaryMarkdown);
                } catch (err) {
                    showError(err.message);
                } finally {
                    docsBtn.disabled = false;
                    docsBtn.textContent = "Summarize Uploaded Docs";
                }
            });
        }

        function renderFlashcardsDeck(topicLabel, levelLabel, cards) {
            if (!flashDeckWrap) return;
            flashDeckWrap.hidden = false;
            flashDeckWrap.innerHTML = "";
            let idx = 0;
            let flipped = false;

            const topBar = document.createElement("div");
            topBar.className = "study-output-head";
            const headLbl = document.createElement("strong");
            headLbl.textContent = `Flashcards: ${topicLabel} (${levelLabel})`;
            const countSpan = document.createElement("span");
            countSpan.className = "study-helper-note";
            topBar.append(headLbl, countSpan);

            const stage = document.createElement("button");
            stage.type = "button";
            stage.className = "flashcard-stage";

            const sideBadge = document.createElement("span");
            sideBadge.className = "study-pill-tag";
            const mainTxt = document.createElement("div");
            mainTxt.className = "flashcard-main-text";
            const hintTxt = document.createElement("div");
            hintTxt.className = "flashcard-hint-text";
            stage.append(sideBadge, mainTxt, hintTxt);

            const navRow = document.createElement("div");
            navRow.className = "study-output-actions";
            const prevBtn = document.createElement("button");
            prevBtn.type = "button";
            prevBtn.className = "voice-pill-btn";
            prevBtn.textContent = "Previous";
            const flipBtn = document.createElement("button");
            flipBtn.type = "button";
            flipBtn.className = "voice-pill-btn";
            flipBtn.textContent = "Flip Card";
            const nextBtn = document.createElement("button");
            nextBtn.type = "button";
            nextBtn.className = "voice-pill-btn";
            nextBtn.textContent = "Next";
            navRow.append(prevBtn, flipBtn, nextBtn);

            function syncCard() {
                const c = cards[idx];
                countSpan.textContent = `Card ${idx + 1} of ${cards.length}`;
                sideBadge.textContent = flipped ? "Answer" : "Question / Term (Click to flip)";
                mainTxt.textContent = flipped ? c.back : c.front;
                hintTxt.textContent = !flipped && c.hint ? `Hint: ${c.hint}` : "";
                stage.classList.toggle("flipped", flipped);
                prevBtn.disabled = idx === 0;
                nextBtn.disabled = idx >= cards.length - 1;
            }

            stage.addEventListener("click", () => {
                flipped = !flipped;
                syncCard();
            });
            flipBtn.addEventListener("click", () => {
                flipped = !flipped;
                syncCard();
            });
            prevBtn.addEventListener("click", () => {
                if (idx > 0) {
                    idx--;
                    flipped = false;
                    syncCard();
                }
            });
            nextBtn.addEventListener("click", () => {
                if (idx < cards.length - 1) {
                    idx++;
                    flipped = false;
                    syncCard();
                }
            });

            flashDeckWrap.append(topBar, stage, navRow);
            syncCard();
        }

        if (flashForm) {
            flashForm.addEventListener("submit", async (e) => {
                e.preventDefault();
                const topic = (flashTopic && flashTopic.value.trim()) || "";
                if (!topic) return;
                showError("");
                flashBtn.disabled = true;
                flashBtn.textContent = "Generating...";
                try {
                    const data = await apiJson("/api/study/flashcards", {
                        method: "POST",
                        body: JSON.stringify({
                            topic,
                            level: flashLevel ? flashLevel.value : "Beginner",
                            count: Number(flashCount ? flashCount.value : 8),
                            documentIds: host.getSelectedDocIds ? host.getSelectedDocIds() : [],
                            language: host.getLanguage ? host.getLanguage() : "auto",
                            model: host.getModel ? host.getModel() : undefined
                        })
                    });
                    if (data && Array.isArray(data.cards) && data.cards.length) {
                        renderFlashcardsDeck(data.topic || topic, data.level || "Beginner", data.cards);
                    }
                } catch (err) {
                    showError(err.message);
                } finally {
                    flashBtn.disabled = false;
                    flashBtn.textContent = "Create Flashcards";
                }
            });
        }

        if (studyCardsGrid) {
            studyCardsGrid.querySelectorAll(".study-tool-card").forEach((btn) => {
                btn.addEventListener("click", () => {
                    switchTab(btn.getAttribute("data-study-tab") || "explain");
                });
            });
        }

        function open() {
            if (!studyModePanel) return;
            studyOpen = true;
            document.body.classList.add("study-mode-open");
            studyModePanel.hidden = false;
            if (studyModeBtn) studyModeBtn.classList.add("active");
            if (host.closeSidebar) host.closeSidebar();
            updateDocsStatusNote();
            loadProgressAndSavedData();
        }

        function close() {
            if (!studyModePanel) return;
            studyOpen = false;
            document.body.classList.remove("study-mode-open");
            studyModePanel.hidden = true;
            if (studyModeBtn) studyModeBtn.classList.remove("active");
        }

        if (studyModeBtn) {
            studyModeBtn.addEventListener("click", () => {
                if (studyOpen) close();
                else open();
            });
        }
        if (closeStudyModeBtn) closeStudyModeBtn.addEventListener("click", close);

        return {
            open,
            close,
            isOpen: () => studyOpen,
            refresh: loadProgressAndSavedData
        };
    }

    window.EchoMindStudy = { init };
})();

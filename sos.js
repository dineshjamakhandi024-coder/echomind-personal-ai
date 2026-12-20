/**
 * EchoMind AI — Women's Safety Covert SOS System (100% Offline-First)
 * Handles Floating SOS Trigger, 5-Second Discreet Countdown, Geolocation Capture,
 * Offline WebAudio Local Alarm, Safety Timer, Emergency Contacts, Local History,
 * Offline Safety Assistant (Ollama + Static Fallback), and Future Wearable Architecture.
 */
(() => {
    "use strict";

    function init(host) {
        const launchBtn = document.getElementById("safetyCenterBtn");
        const panel = document.getElementById("safetyCenterPanel");
        const closeBtn = document.getElementById("closeSafetyBtn");
        const tabsGrid = document.getElementById("sosTabsGrid");
        const errBanner = document.getElementById("sosErrorBanner");
        const infoBanner = document.getElementById("sosInfoBanner");

        // Floating SOS & Discreet Status Elements
        const floatingSosBtn = document.getElementById("floatingSosBtn");
        const floatingTimerPill = document.getElementById("floatingTimerPill");
        const floatingTimerText = document.getElementById("floatingTimerText");
        const covertStatusStrip = document.getElementById("covertSosStatusStrip");
        const covertStatusText = document.getElementById("covertSosStatusText");
        const covertDismissBtn = document.getElementById("covertSosDismissBtn");

        // 5-Second Discreet Countdown Overlay
        const countdownOverlay = document.getElementById("sosCountdownOverlay");
        const countdownSecEl = document.getElementById("sosCountdownSeconds");
        const countdownLocBadge = document.getElementById("sosCountdownLocStatus");
        const cancelCountdownBtn = document.getElementById("sosCancelCountdownBtn");
        const testCountdownBtn = document.getElementById("sosTriggerTestNowBtn");

        // Overview, Location & Alarm DOM
        const locStatusBadge = document.getElementById("sosLocStatusBadge");
        const locCoordsText = document.getElementById("sosLocCoordsText");
        const captureLocBtn = document.getElementById("sosCaptureLocBtn");
        const safeTestBtn = document.getElementById("sosRunSafeTestBtn");
        const alarmStatusLabel = document.getElementById("sosAlarmStatusLabel");
        const alarmSoundSel = document.getElementById("sosAlarmSound");
        const alarmVolRange = document.getElementById("sosAlarmVolume");
        const alarmStartBtn = document.getElementById("sosAlarmStartBtn");
        const alarmStopBtn = document.getElementById("sosAlarmStopBtn");
        const alarmSilentBtn = document.getElementById("sosAlarmSilentBtn");
        const deliveryStageBadge = document.getElementById("sosDeliveryStageBadge");
        const pipelineStepsEl = document.getElementById("sosPipelineSteps");
        const deliverySummaryText = document.getElementById("sosDeliverySummaryText");
        const deliveryContactsMeta = document.getElementById("sosDeliveryContactsMeta");
        const perContactStatusList = document.getElementById("sosPerContactStatusList");

        // Alert Preferences & Contacts DOM
        const settingsForm = document.getElementById("sosSettingsForm");
        const identInput = document.getElementById("sosEmergencyIdent");
        const msgInput = document.getElementById("sosEmergencyMessage");
        const silentDefaultChk = document.getElementById("sosSilentDefaultChk");
        const relayInput = document.getElementById("sosRelayEndpoint");
        const smsGatewayModeSel = document.getElementById("sosGatewayMode");
        const smsBridgeInput = document.getElementById("sosSmsBridgeEndpoint");
        const smsBridgeTokenInput = document.getElementById("sosSmsBridgeToken");
        const probeGatewayBtn = document.getElementById("sosProbeGatewayBtn");
        const scanDevicesBtn = document.getElementById("sosScanDevicesBtn");
        const probeStatusEl = document.getElementById("sosGatewayProbeStatus");
        const refreshCommsBtn = document.getElementById("sosRefreshCommsBtn");
        const commsUnconfiguredNotice = document.getElementById("sosCommsUnconfiguredNotice");
        const cardSmsGw = document.getElementById("sosCardSmsGw");
        const cardGsmDev = document.getElementById("sosCardGsmDev");
        const cardLocalRelay = document.getElementById("sosCardLocalRelay");
        const cardLastAttempt = document.getElementById("sosCardLastAttempt");
        const cardLastResult = document.getElementById("sosCardLastResult");
        const testSmsContactSel = document.getElementById("sosTestSmsContactSelect");
        const testSmsPhoneInput = document.getElementById("sosTestSmsPhone");
        const sendTestSmsBtn = document.getElementById("sosSendTestSmsBtn");
        const testSmsResultBox = document.getElementById("sosTestSmsResultBox");
        const viewSmsLogsBtn = document.getElementById("sosViewLogsBtn");
        const debugLogsBox = document.getElementById("sosDebugLogsBox");

        const contactForm = document.getElementById("sosContactForm");
        const contactEditId = document.getElementById("sosContactEditId");
        const contactName = document.getElementById("sosContactName");
        const contactPhone = document.getElementById("sosContactPhone");
        const contactRel = document.getElementById("sosContactRel");
        const contactChan = document.getElementById("sosContactChannel");
        const contactPrio = document.getElementById("sosContactPriority");
        const contactNotes = document.getElementById("sosContactNotes");
        const contactSelectedChk = document.getElementById("sosContactSelectedChk");
        const contactSaveBtn = document.getElementById("sosContactSaveBtn");
        const contactCancelEditBtn = document.getElementById("sosContactCancelEditBtn");
        const contactsList = document.getElementById("sosContactsList");

        // Safety Timer DOM
        const timerForm = document.getElementById("sosTimerForm");
        const timerLabelInput = document.getElementById("sosTimerLabel");
        const timerMinutesInput = document.getElementById("sosTimerMinutes");
        const timerStartBtn = document.getElementById("sosTimerStartBtn");
        const activeTimerCard = document.getElementById("sosActiveTimerCard");
        const activeTimerLabelEl = document.getElementById("sosActiveTimerLabel");
        const activeTimerRemainEl = document.getElementById("sosActiveTimerRemain");
        const timerExtendBtn = document.getElementById("sosTimerExtendBtn");
        const timerSafeBtn = document.getElementById("sosTimerSafeBtn");
        const timerCancelBtn = document.getElementById("sosTimerCancelBtn");

        // Safety Assistant DOM
        const assistantForm = document.getElementById("sosAssistantForm");
        const assistantInput = document.getElementById("sosAssistantInput");
        const assistantAskBtn = document.getElementById("sosAssistantAskBtn");
        const assistantOutput = document.getElementById("sosAssistantOutput");
        const protocolsGrid = document.getElementById("sosProtocolsGrid");

        // History & Wearable DOM
        const historyList = document.getElementById("sosHistoryList");
        const clearHistoryBtn = document.getElementById("sosClearHistoryBtn");
        const wearableBox = document.getElementById("sosWearableStatusBox");

        let isOpenFlag = false;
        let currentTab = "overview";
        let safetyState = null;
        let latestCapturedLocation = null;

        // Countdown & duplicate-prevention locks
        let countdownActive = false;
        let activationInFlight = false;
        let countdownDeadlineMs = 0;
        let countdownTimerId = null;
        let activeSosEventId = null;

        // Safety Timer Interval
        let safetyTimerInterval = null;
        let expiringTimerId = null;

        // Offline WebAudio Synthesizer State
        let audioCtx = null;
        let alarmIntervalId = null;
        let alarmActive = false;

        function apiBase() {
            return (host.getApiBase ? host.getApiBase() : "").replace(/\/$/, "");
        }

        function showError(msg) {
            if (!errBanner) return;
            errBanner.textContent = msg || "";
            errBanner.hidden = !msg;
            if (msg && infoBanner) infoBanner.hidden = true;
        }

        function showInfo(msg) {
            if (!infoBanner) return;
            infoBanner.textContent = msg || "";
            infoBanner.hidden = !msg;
            if (msg && errBanner) errBanner.hidden = true;
        }

        async function apiJson(path, options = {}) {
            if (window.location.protocol === "file:") {
                throw new Error("Safety Center requires the local FastAPI backend.");
            }
            const { allowStatusFail = false, ...fetchOptions } = options;
            const res = await fetch(`${apiBase()}${path}`, {
                credentials: "include",
                ...fetchOptions,
                headers: {
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    ...(fetchOptions.headers || {})
                }
            });
            if (res.status === 401) {
                window.location.href = "login.html";
                return null;
            }
            const rawText = await res.text();
            let data = {};
            if (rawText) {
                try {
                    data = JSON.parse(rawText);
                } catch (e) {
                    if (!res.ok) {
                        throw new Error(`Request failed (HTTP ${res.status}).`);
                    }
                    throw new Error("Server returned a non-JSON response.");
                }
            }
            if (!res.ok) {
                throw new Error(data.error || data.detail || data.message || `Request failed (HTTP ${res.status}).`);
            }
            if (data && data.ok === false && !allowStatusFail) {
                throw new Error(
                    data.error || data.detail || data.deviceDetail || data.honestStatusMessage || data.statusLabel || "Operation could not be completed."
                );
            }
            return data;
        }

        // -----------------------------------------------------------------
        // Offline Browser Geolocation Capture (Honest Fallback)
        // -----------------------------------------------------------------
        function probeBrowserLocation(timeoutMs = 3800) {
            return new Promise((resolve) => {
                if (!("geolocation" in navigator)) {
                    resolve({
                        status: "unavailable",
                        latitude: null,
                        longitude: null,
                        accuracyM: null,
                        reason: "Browser does not support Geolocation API."
                    });
                    return;
                }
                let settled = false;
                const done = (obj) => {
                    if (settled) return;
                    settled = true;
                    resolve(obj);
                };
                const timer = setTimeout(() => {
                    done({
                        status: "unavailable",
                        latitude: null,
                        longitude: null,
                        accuracyM: null,
                        reason: "Location request timed out (laptop may lack GPS)."
                    });
                }, timeoutMs);

                navigator.geolocation.getCurrentPosition(
                    (pos) => {
                        clearTimeout(timer);
                        const snap = {
                            status: "current",
                            latitude: pos.coords.latitude,
                            longitude: pos.coords.longitude,
                            accuracyM: typeof pos.coords.accuracy === "number" ? pos.coords.accuracy : null,
                            reason: "Live device coordinates captured."
                        };
                        latestCapturedLocation = snap;
                        done(snap);
                    },
                    (err) => {
                        clearTimeout(timer);
                        const reasonMap = {
                            1: "Location permission denied by user/browser.",
                            2: "Device location hardware unavailable offline.",
                            3: "Location lookup timed out."
                        };
                        done({
                            status: "unavailable",
                            latitude: null,
                            longitude: null,
                            accuracyM: null,
                            reason: reasonMap[err && err.code] || "Location unavailable."
                        });
                    },
                    { enableHighAccuracy: false, timeout: timeoutMs, maximumAge: 60000 }
                );
            });
        }

        function formatLocationBanner(loc) {
            if (!loc || loc.status === "unavailable" || typeof loc.latitude !== "number") {
                return {
                    badge: "Location Unavailable",
                    detail: (loc && loc.reason) || "No GPS/location fix available on this device. No coordinates fabricated."
                };
            }
            const prefix = loc.status === "current" ? "Current Device Location" : "Last Known Saved Location";
            const accTxt = typeof loc.accuracyM === "number" ? ` (±${Math.round(loc.accuracyM)}m)` : "";
            const timeTxt = loc.timestamp ? ` • ${new Date(loc.timestamp).toLocaleString()}` : "";
            return {
                badge: prefix,
                detail: `${loc.latitude.toFixed(5)}, ${loc.longitude.toFixed(5)}${accTxt}${timeTxt}`
            };
        }

        function renderLocationUI(overrideLoc = null) {
            const loc = overrideLoc || latestCapturedLocation || (safetyState && safetyState.settings && safetyState.settings.lastKnownLocation);
            const fmt = formatLocationBanner(loc);
            if (locStatusBadge) locStatusBadge.textContent = fmt.badge;
            if (locCoordsText) locCoordsText.textContent = fmt.detail;
            if (countdownLocBadge) countdownLocBadge.textContent = `${fmt.badge}: ${fmt.detail}`;
        }

        // -----------------------------------------------------------------
        // Offline WebAudio Local Alarm Synthesizer (Silent by Default)
        // -----------------------------------------------------------------
        function updateAlarmUI() {
            if (alarmStatusLabel) {
                alarmStatusLabel.textContent = alarmActive ? "ACTIVE (Playing Locally)" : "Silent / Disarmed";
                alarmStatusLabel.classList.toggle("active", alarmActive);
            }
            if (alarmStartBtn) alarmStartBtn.disabled = alarmActive;
            if (alarmStopBtn) alarmStopBtn.disabled = !alarmActive;
        }

        function stopLocalAlarm(syncServer = false) {
            if (alarmIntervalId) {
                clearInterval(alarmIntervalId);
                alarmIntervalId = null;
            }
            if (audioCtx) {
                try { audioCtx.close(); } catch (e) {}
                audioCtx = null;
            }
            alarmActive = false;
            updateAlarmUI();
            if (syncServer && activeSosEventId) {
                apiJson(`/api/sos/history/${encodeURIComponent(activeSosEventId)}/alarm`, {
                    method: "PATCH",
                    body: JSON.stringify({ alarmStatus: "stopped" })
                }).catch(() => {});
            }
        }

        function startLocalAlarm(syncServer = true) {
            stopLocalAlarm(false);
            const Ctx = window.AudioContext || window.webkitAudioContext;
            if (!Ctx) {
                showError("WebAudio API is not available in this browser.");
                return;
            }
            try {
                audioCtx = new Ctx();
                const soundType = (alarmSoundSel && alarmSoundSel.value) || "pulse";
                const volume = alarmVolRange ? Math.max(0.05, Math.min(1.0, Number(alarmVolRange.value) / 100)) : 0.75;

                const playBurst = () => {
                    if (!audioCtx || !alarmActive) return;
                    const now = audioCtx.currentTime;
                    const osc = audioCtx.createOscillator();
                    const gain = audioCtx.createGain();
                    osc.connect(gain);
                    gain.connect(audioCtx.destination);

                    if (soundType === "siren") {
                        osc.type = "sawtooth";
                        osc.frequency.setValueAtTime(620, now);
                        osc.frequency.linearRampToValueAtTime(1180, now + 0.38);
                        osc.frequency.linearRampToValueAtTime(620, now + 0.76);
                        gain.gain.setValueAtTime(volume * 0.45, now);
                        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.8);
                        osc.start(now);
                        osc.stop(now + 0.82);
                    } else if (soundType === "chime") {
                        osc.type = "triangle";
                        osc.frequency.setValueAtTime(880, now);
                        osc.frequency.setValueAtTime(1174, now + 0.16);
                        gain.gain.setValueAtTime(volume * 0.5, now);
                        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.55);
                        osc.start(now);
                        osc.stop(now + 0.58);
                    } else {
                        osc.type = "square";
                        osc.frequency.setValueAtTime(920, now);
                        gain.gain.setValueAtTime(volume * 0.38, now);
                        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.28);
                        osc.start(now);
                        osc.stop(now + 0.3);
                    }
                };

                alarmActive = true;
                updateAlarmUI();
                playBurst();
                alarmIntervalId = setInterval(playBurst, soundType === "siren" ? 900 : 520);
                if (syncServer && activeSosEventId) {
                    apiJson(`/api/sos/history/${encodeURIComponent(activeSosEventId)}/alarm`, {
                        method: "PATCH",
                        body: JSON.stringify({ alarmStatus: "active" })
                    }).catch(() => {});
                }
            } catch (err) {
                showError(`Unable to start local alarm audio: ${err.message}`);
            }
        }

        // -----------------------------------------------------------------
        // 5-Second Discreet Countdown & Covert Activation
        // -----------------------------------------------------------------
        function hideCovertStatusStrip() {
            if (covertStatusStrip) covertStatusStrip.hidden = true;
        }

        function showDiscreetStatusStrip(message) {
            if (!covertStatusStrip || !covertStatusText) return;
            covertStatusText.textContent = message;
            covertStatusStrip.hidden = false;
        }

        function renderPerContactStatuses(contactRows) {
            if (!perContactStatusList) return;
            const rows = Array.isArray(contactRows) ? contactRows : [];
            if (!rows.length) {
                perContactStatusList.hidden = true;
                perContactStatusList.innerHTML = "";
                return;
            }
            perContactStatusList.hidden = false;
            perContactStatusList.innerHTML = "";
            for (const row of rows) {
                const item = document.createElement("div");
                item.className = "study-saved-item";

                const meta = document.createElement("div");
                meta.className = "study-item-meta";
                const title = document.createElement("strong");
                const prioTxt = row.priority ? `P${row.priority} • ` : "";
                title.textContent = `${prioTxt}${row.name || "Contact"} (${row.phone || ""})`;

                const desc = document.createElement("span");
                const attemptCnt = row.attemptCount ?? row.attempt ?? 0;
                const maxAtt = row.maxAttempts || 3;
                const attTxt = attemptCnt > 0 ? `Attempts: ${attemptCnt}/${maxAtt} • ` : "";
                desc.textContent = `${attTxt}${row.detail || ""}`;
                meta.append(title, desc);

                const badges = document.createElement("div");
                badges.className = "study-output-actions";

                const st = row.statusLabel || row.status || "Waiting";
                const subSt = row.submissionState || "";
                if (subSt === "Submitted to Android" && st !== "Delivery Confirmed") {
                    const subTag = document.createElement("span");
                    subTag.className = "study-pill-tag";
                    subTag.textContent = "Submitted to Android";
                    badges.appendChild(subTag);
                }

                const mainTag = document.createElement("span");
                let badgeCls = "study-pill-tag";
                if (st === "Delivery Confirmed") badgeCls += " sos-badge-ok";
                else if (st === "Failed") badgeCls += " sos-badge-alert";
                mainTag.className = badgeCls;
                mainTag.textContent = st;
                badges.appendChild(mainTag);

                item.append(meta, badges);
                perContactStatusList.appendChild(item);
            }
        }

        function renderDeliveryPipeline(data) {
            if (!pipelineStepsEl) return;
            const steps = (data && Array.isArray(data.deliveryPipeline) && data.deliveryPipeline.length)
                ? data.deliveryPipeline
                : ["SOS Activated", "Location Captured", "Sending Alert", (data && data.deliveryStageLabel) || "Standby"];
            const stageLabel = (data && data.deliveryStageLabel) || "Standby";
            if (deliveryStageBadge) {
                deliveryStageBadge.textContent = stageLabel;
                const isFail = /failed|disconnected/i.test(stageLabel);
                const isOk = /confirmed|delivery report received|gateway connected/i.test(stageLabel);
                deliveryStageBadge.className = `study-pill-tag${isFail ? " sos-badge-alert" : (isOk ? " sos-badge-ok" : "")}`;
            }
            pipelineStepsEl.innerHTML = "";
            for (const stepName of steps) {
                const sp = document.createElement("span");
                const isFailStep = /failed|disconnected|unavailable/i.test(stepName);
                const isDoneStep = !isFailStep;
                sp.className = `sos-step-chip${isFailStep ? " fail" : (isDoneStep ? " active" : "")}`;
                sp.textContent = stepName;
                pipelineStepsEl.appendChild(sp);
            }
            if (deliverySummaryText && data && data.honestStatusMessage) {
                deliverySummaryText.textContent = data.honestStatusMessage;
            }
            if (data && Array.isArray(data.contactStatuses)) {
                renderPerContactStatuses(data.contactStatuses);
            } else if (data && data.event && Array.isArray(data.event.channels)) {
                const extracted = [];
                for (const ch of data.event.channels) {
                    if (Array.isArray(ch.contacts)) extracted.push(...ch.contacts);
                }
                renderPerContactStatuses(extracted);
            }
            if (deliveryContactsMeta && data && data.event) {
                const parts = [];
                const chs = Array.isArray(data.event.channels) ? data.event.channels : [];
                for (const ch of chs) {
                    if (Array.isArray(ch.contacts)) {
                        for (const rc of ch.contacts) {
                            const sub = rc.submissionState === "Submitted to Android" ? "Submitted to Android / " : "";
                            parts.push(`${rc.name} (${rc.phone}): ${sub}${rc.statusLabel}`);
                        }
                    }
                }
                if (typeof data.event.latitude === "number" && typeof data.event.longitude === "number") {
                    const mapHref = `https://maps.google.com/?q=${data.event.latitude.toFixed(6)},${data.event.longitude.toFixed(6)}`;
                    deliveryContactsMeta.innerHTML = "";
                    if (parts.length) {
                        deliveryContactsMeta.appendChild(document.createTextNode(parts.join(" • ") + " • "));
                    }
                    const a = document.createElement("a");
                    a.href = mapHref;
                    a.target = "_blank";
                    a.rel = "noopener noreferrer";
                    a.style.color = "#7dd3fc";
                    a.textContent = "Open Captured Map Link";
                    deliveryContactsMeta.appendChild(a);
                } else {
                    deliveryContactsMeta.textContent = parts.join(" • ");
                }
            }
        }

        async function executeSosActivation({ triggerSource = "sos_button", isTest = false } = {}) {
            if (activationInFlight) return;
            activationInFlight = true;
            const selectedInitial = ((safetyState && safetyState.contacts) || [])
                .filter((c) => c.selected !== false && c.channelPreference !== "none")
                .sort((a, b) => Number(a.priority || 1) - Number(b.priority || 1))
                .map((c, idx) => ({
                    contactId: c.id,
                    name: c.name,
                    phone: c.phoneOrHandle,
                    priority: c.priority,
                    status: idx === 0 && !isTest ? "Sending" : "Waiting",
                    attempt: idx === 0 && !isTest ? 1 : 0,
                    maxAttempts: 3,
                    detail: idx === 0 && !isTest ? "Preparing SMS transmission..." : `Waiting in Priority ${c.priority} queue`
                }));
            renderPerContactStatuses(isTest ? [] : selectedInitial);
            renderDeliveryPipeline({
                deliveryStageLabel: isTest ? "Safety Test" : "Sending",
                deliveryPipeline: ["SOS Activated", latestCapturedLocation && latestCapturedLocation.latitude ? "Location Captured" : "Checking Location", "Sending Alert"],
                honestStatusMessage: isTest
                    ? "Logging Safety Test locally (no remote messages sent)..."
                    : `Dispatching individual emergency SMS to ${selectedInitial.length} selected contact(s)...`
            });
            let pollId = null;
            if (!isTest) {
                pollId = setInterval(async () => {
                    try {
                        const prog = await apiJson("/api/sos/dispatch-progress");
                        if (prog && Array.isArray(prog.contacts) && prog.contacts.length) {
                            renderPerContactStatuses(prog.contacts);
                        }
                    } catch (_e) {}
                }, 450);
            }
            try {
                const loc = latestCapturedLocation || await probeBrowserLocation(2200);
                const data = await apiJson("/api/sos/activate", {
                    method: "POST",
                    body: JSON.stringify({
                        triggerSource,
                        isTest,
                        location: loc,
                        deviceStatus: {
                            platform: navigator.platform || "browser",
                            online: Boolean(navigator.onLine),
                            covertMode: true
                        },
                        alarmStatus: "silent"
                    })
                });
                if (!data) return;
                activeSosEventId = data.event ? data.event.id : null;
                renderDeliveryPipeline(data);
                const stageLbl = data.deliveryStageLabel || (data.event ? data.event.deliveryStatus : "Saved Locally");
                if (isTest) {
                    showDiscreetStatusStrip("Safety Test logged locally (no real alerts sent).");
                    showInfo(data.honestStatusMessage || "Safety Test Mode completed.");
                } else {
                    const pipeTxt = Array.isArray(data.deliveryPipeline) ? data.deliveryPipeline.join(" → ") : stageLbl;
                    showDiscreetStatusStrip(`Covert Mode Active • ${stageLbl}`);
                    if (isOpenFlag) showInfo(`${pipeTxt} — ${data.honestStatusMessage || ""}`);
                }
                await loadSafetyState();
            } catch (err) {
                renderDeliveryPipeline({
                    deliveryStageLabel: "Failed",
                    deliveryPipeline: ["SOS Activated", "Failed"],
                    honestStatusMessage: err.message
                });
                showDiscreetStatusStrip(`SOS activation error: ${err.message}`);
                showError(err.message);
            } finally {
                if (pollId) clearInterval(pollId);
                activationInFlight = false;
            }
        }

        async function cancelFiveSecondCountdown() {
            if (!countdownActive) return;
            countdownActive = false;
            if (countdownTimerId) {
                clearInterval(countdownTimerId);
                countdownTimerId = null;
            }
            if (countdownOverlay) countdownOverlay.hidden = true;
            try {
                await apiJson("/api/sos/countdown/cancel", {
                    method: "POST",
                    body: JSON.stringify({
                        triggerSource: "sos_button",
                        location: latestCapturedLocation
                    })
                });
                if (isOpenFlag) await loadSafetyState();
            } catch (e) {}
        }

        function startFiveSecondCountdown() {
            if (countdownActive || activationInFlight) return;
            if (window.location.protocol === "file:") {
                showError("SOS requires the local EchoMind backend.");
                return;
            }
            countdownActive = true;
            countdownDeadlineMs = performance.now() + 5000;
            if (countdownSecEl) countdownSecEl.textContent = "5";
            if (countdownOverlay) countdownOverlay.hidden = false;

            // Quietly capture device location during countdown without blocking the timer
            probeBrowserLocation(3500).then((loc) => {
                renderLocationUI(loc);
            });

            countdownTimerId = setInterval(() => {
                if (!countdownActive) return;
                const remMs = Math.max(0, countdownDeadlineMs - performance.now());
                const sec = Math.ceil(remMs / 1000);
                if (countdownSecEl) countdownSecEl.textContent = String(sec);
                if (remMs <= 0) {
                    countdownActive = false;
                    clearInterval(countdownTimerId);
                    countdownTimerId = null;
                    if (countdownOverlay) countdownOverlay.hidden = true;
                    executeSosActivation({ triggerSource: "sos_button", isTest: false });
                }
            }, 100);
        }

        if (floatingSosBtn) {
            floatingSosBtn.addEventListener("click", startFiveSecondCountdown);
        }
        if (cancelCountdownBtn) {
            cancelCountdownBtn.addEventListener("click", cancelFiveSecondCountdown);
        }
        if (testCountdownBtn) {
            testCountdownBtn.addEventListener("click", async () => {
                await cancelFiveSecondCountdown();
                await executeSosActivation({ triggerSource: "safe_test", isTest: true });
            });
        }
        if (covertDismissBtn) {
            covertDismissBtn.addEventListener("click", hideCovertStatusStrip);
        }

        // -----------------------------------------------------------------
        // Safety Timer UI & Auto-Expiry Handler
        // -----------------------------------------------------------------
        function formatRemainMMSS(ms) {
            const totalSec = Math.max(0, Math.floor(ms / 1000));
            const h = Math.floor(totalSec / 3600);
            const m = Math.floor((totalSec % 3600) / 60);
            const s = totalSec % 60;
            if (h > 0) return `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
            return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
        }

        function syncSafetyTimerLoop() {
            if (safetyTimerInterval) {
                clearInterval(safetyTimerInterval);
                safetyTimerInterval = null;
            }
            const t = safetyState && safetyState.activeTimer;
            const isActive = t && (t.status === "active" || t.status === "extended");
            if (!isActive) {
                if (activeTimerCard) activeTimerCard.hidden = true;
                if (floatingTimerPill) floatingTimerPill.hidden = true;
                return;
            }

            if (activeTimerCard) activeTimerCard.hidden = false;
            if (activeTimerLabelEl) activeTimerLabelEl.textContent = t.label || "Safe Journey Timer";
            if (floatingTimerPill) floatingTimerPill.hidden = false;

            const tick = async () => {
                const cur = safetyState && safetyState.activeTimer;
                if (!cur || (cur.status !== "active" && cur.status !== "extended")) {
                    syncSafetyTimerLoop();
                    return;
                }
                const remMs = cur.expiresAt - Date.now();
                const lbl = formatRemainMMSS(remMs);
                if (activeTimerRemainEl) activeTimerRemainEl.textContent = lbl;
                if (floatingTimerText) floatingTimerText.textContent = `Timer ${lbl}`;

                if (remMs <= 0 && expiringTimerId !== cur.id) {
                    expiringTimerId = cur.id;
                    clearInterval(safetyTimerInterval);
                    safetyTimerInterval = null;
                    try {
                        const loc = latestCapturedLocation || await probeBrowserLocation(2000);
                        const data = await apiJson(`/api/sos/timer/${encodeURIComponent(cur.id)}/expire`, {
                            method: "POST",
                            body: JSON.stringify({ location: loc })
                        });
                        if (data) {
                            activeSosEventId = data.event ? data.event.id : null;
                            showDiscreetStatusStrip(
                                data.remoteDelivered
                                    ? "Safety Timer Expired • Covert SOS delivered to configured channel."
                                    : "Safety Timer Expired • Covert SOS recorded locally (remote delivery unavailable)."
                            );
                        }
                        await loadSafetyState();
                    } catch (err) {
                        showError(err.message);
                    } finally {
                        expiringTimerId = null;
                    }
                }
            };
            tick();
            safetyTimerInterval = setInterval(tick, 1000);
        }

        // -----------------------------------------------------------------
        // Render Contacts, Protocols, History & Wearable Architecture
        // -----------------------------------------------------------------
        function renderContacts() {
            const contacts = (safetyState && safetyState.contacts) || [];
            if (testSmsContactSel) {
                const prevVal = testSmsContactSel.value;
                testSmsContactSel.innerHTML = '<option value="">Enter Phone Below / Priority 1 Contact</option>';
                for (const c of contacts) {
                    const opt = document.createElement("option");
                    opt.value = c.id;
                    opt.textContent = `P${c.priority} ${c.name} (${c.phoneOrHandle})`;
                    testSmsContactSel.appendChild(opt);
                }
                if (prevVal) testSmsContactSel.value = prevVal;
            }
            if (!contactsList) return;
            contactsList.innerHTML = "";
            if (!contacts.length) {
                contactsList.innerHTML = '<p class="study-helper-note">No trusted emergency contacts added yet.</p>';
                return;
            }
            const CHANNEL_LABELS = {
                sms_device: "Connected Android / GSM SMS",
                local_relay: "Local LAN Device Relay",
                none: "Local Record Only"
            };
            for (const c of contacts) {
                const row = document.createElement("div");
                row.className = "study-saved-item";
                const meta = document.createElement("div");
                meta.className = "study-item-meta";
                meta.innerHTML = "<strong></strong><span></span>";
                const chanLabel = CHANNEL_LABELS[c.channelPreference] || c.channelPreference || "Connected Android / GSM SMS";
                const notePart = c.notes ? ` • Note: ${c.notes}` : "";
                const selState = c.selected !== false ? "Selected for SOS" : "Not selected";
                meta.querySelector("strong").textContent = `P${c.priority} • ${c.name}${c.relationship ? ` (${c.relationship})` : ""}`;
                meta.querySelector("span").textContent = `${c.phoneOrHandle} • ${selState} • Channel: ${chanLabel}${notePart}`;

                const acts = document.createElement("div");
                acts.className = "study-output-actions";

                const selLbl = document.createElement("label");
                selLbl.className = "study-doc-toggle";
                const selChk = document.createElement("input");
                selChk.type = "checkbox";
                selChk.checked = c.selected !== false;
                selChk.addEventListener("change", async () => {
                    try {
                        await apiJson(`/api/sos/contacts/${encodeURIComponent(c.id)}`, {
                            method: "PATCH",
                            body: JSON.stringify({
                                name: c.name,
                                phoneOrHandle: c.phoneOrHandle,
                                relationship: c.relationship || "",
                                channelPreference: c.channelPreference || "sms_device",
                                priority: Number(c.priority || 1),
                                notes: c.notes || "",
                                selected: selChk.checked
                            })
                        });
                        await loadSafetyState();
                    } catch (err) {
                        selChk.checked = !selChk.checked;
                        showError(err.message);
                    }
                });
                const selSpan = document.createElement("span");
                selSpan.textContent = "Alert on SOS";
                selLbl.append(selChk, selSpan);

                const editBtn = document.createElement("button");
                editBtn.type = "button";
                editBtn.className = "voice-pill-btn";
                editBtn.textContent = "Edit";
                editBtn.addEventListener("click", () => {
                    if (contactEditId) contactEditId.value = c.id;
                    if (contactName) contactName.value = c.name;
                    if (contactPhone) contactPhone.value = c.phoneOrHandle;
                    if (contactRel) contactRel.value = c.relationship || "";
                    if (contactChan) contactChan.value = c.channelPreference || "sms_device";
                    if (contactPrio) contactPrio.value = String(c.priority || 1);
                    if (contactNotes) contactNotes.value = c.notes || "";
                    if (contactSelectedChk) contactSelectedChk.checked = c.selected !== false;
                    if (contactSaveBtn) contactSaveBtn.textContent = "Update Contact";
                    if (contactCancelEditBtn) contactCancelEditBtn.hidden = false;
                });

                const delBtn = document.createElement("button");
                delBtn.type = "button";
                delBtn.className = "voice-pill-btn danger";
                delBtn.textContent = "Delete";
                delBtn.addEventListener("click", async () => {
                    try {
                        await apiJson(`/api/sos/contacts/${encodeURIComponent(c.id)}`, { method: "DELETE" });
                        await loadSafetyState();
                        showInfo("Contact deleted.");
                    } catch (err) {
                        showError(err.message);
                    }
                });

                acts.append(selLbl, editBtn, delBtn);
                row.append(meta, acts);
                contactsList.appendChild(row);
            }
        }

        function renderProtocols() {
            if (!protocolsGrid) return;
            const list = (safetyState && safetyState.protocols) || [];
            protocolsGrid.innerHTML = "";
            for (const p of list) {
                const card = document.createElement("div");
                card.className = "ws-item-card";
                const h = document.createElement("div");
                h.className = "ws-item-head";
                const t = document.createElement("strong");
                t.innerHTML = `<i class="fa-solid ${p.icon || "fa-shield-halved"}"></i> `;
                t.appendChild(document.createTextNode(p.title));
                h.appendChild(t);
                const ul = document.createElement("ul");
                ul.className = "sos-protocol-list";
                for (const st of p.steps || []) {
                    const li = document.createElement("li");
                    li.textContent = st;
                    ul.appendChild(li);
                }
                card.append(h, ul);
                protocolsGrid.appendChild(card);
            }
        }

        function renderHistory() {
            if (!historyList) return;
            const events = (safetyState && safetyState.events) || [];
            historyList.innerHTML = "";
            if (!events.length) {
                historyList.innerHTML = '<p class="study-helper-note">No local SOS or countdown events recorded.</p>';
                return;
            }
            for (const ev of events) {
                const card = document.createElement("div");
                card.className = "ws-item-card";

                const head = document.createElement("div");
                head.className = "ws-item-head";
                const strong = document.createElement("strong");
                strong.textContent = `${ev.isTest ? "[TEST] " : ""}${ev.triggerSource.replace("_", " ").toUpperCase()} • ${new Date(ev.createdAt).toLocaleString()}`;
                const badge = document.createElement("span");
                badge.className = `study-pill-tag${ev.sosActivated ? " sos-badge-alert" : ""}`;
                badge.textContent = `${ev.deliveryStatus}`;
                head.append(strong, badge);

                const details = document.createElement("div");
                details.className = "ws-item-meta";
                const locTxt = typeof ev.latitude === "number"
                    ? `${ev.locationStatus} (${ev.latitude.toFixed(4)}, ${ev.longitude.toFixed(4)})`
                    : `${ev.locationStatus}`;
                details.textContent = `Countdown: ${ev.countdownStatus} | Cancel: ${ev.cancellationStatus} | SOS Active: ${ev.sosActivated ? "Yes" : "No"} | Alarm: ${ev.alarmStatus} | Loc: ${locTxt}`;

                const note = document.createElement("p");
                note.className = "ws-item-desc";
                note.textContent = ev.notes || "";

                const chWrap = document.createElement("div");
                chWrap.className = "ws-item-meta";
                const chSummaries = [];
                const attemptLogLines = [];
                for (const ch of ev.channels || []) {
                    if (Array.isArray(ch.contacts) && ch.contacts.length) {
                        for (const rc of ch.contacts) {
                            const attNum = rc.attemptCount ? ` [${rc.attemptCount} attempt${rc.attemptCount > 1 ? "s" : ""}]` : "";
                            const sub = rc.submissionState === "Submitted to Android" && rc.statusLabel !== "Delivery Confirmed"
                                ? "Submitted to Android • "
                                : "";
                            chSummaries.push(`P${rc.priority || 1} ${rc.name} (${rc.phone}): ${sub}${rc.statusLabel}${attNum}`);
                            if (Array.isArray(rc.attempts) && rc.attempts.length) {
                                for (const att of rc.attempts) {
                                    const gwSim = att.gatewayResponse && att.gatewayResponse.operator ? ` | SIM=${att.gatewayResponse.operator}` : "";
                                    const gwExit = att.exitCode !== undefined && att.exitCode !== null ? ` | exit=${att.exitCode}` : "";
                                    attemptLogLines.push(`#${att.attempt} [${att.timestamp || ""}] ${rc.name} -> ${att.statusLabel} (HTTP ${att.httpStatus ?? "?"}${gwExit}${gwSim}): ${att.detail || ""}`);
                                }
                            } else if (rc.detail) {
                                attemptLogLines.push(`${rc.name}: ${rc.detail}`);
                            }
                        }
                    } else if (ch.channel && ch.status) {
                        chSummaries.push(`${ch.channel}: ${ch.status} (${ch.detail || ""})`);
                    }
                }
                if (chSummaries.length) {
                    chWrap.textContent = chSummaries.join(" | ");
                }

                const acts = document.createElement("div");
                acts.className = "study-output-actions";
                if (typeof ev.latitude === "number" && typeof ev.longitude === "number") {
                    const mapLink = document.createElement("a");
                    mapLink.href = `https://maps.google.com/?q=${ev.latitude.toFixed(6)},${ev.longitude.toFixed(6)}`;
                    mapLink.target = "_blank";
                    mapLink.rel = "noopener noreferrer";
                    mapLink.className = "voice-pill-btn";
                    mapLink.textContent = "Open Map";
                    acts.appendChild(mapLink);
                }
                const delBtn = document.createElement("button");
                delBtn.type = "button";
                delBtn.className = "voice-pill-btn danger";
                delBtn.textContent = "Delete";
                delBtn.addEventListener("click", async () => {
                    try {
                        await apiJson(`/api/sos/history/${encodeURIComponent(ev.id)}`, { method: "DELETE" });
                        await loadSafetyState();
                    } catch (err) {
                        showError(err.message);
                    }
                });
                acts.appendChild(delBtn);
                card.append(head, details, note);
                if (chSummaries.length) card.appendChild(chWrap);
                if (attemptLogLines.length) {
                    const attPre = document.createElement("pre");
                    attPre.className = "lab-sandbox-pre";
                    attPre.style.marginTop = "6px";
                    attPre.textContent = attemptLogLines.join("\n");
                    card.appendChild(attPre);
                }
                card.appendChild(acts);
                historyList.appendChild(card);
            }
        }

        function renderWearable() {
            if (!wearableBox) return;
            const w = safetyState && safetyState.wearable;
            if (!w) return;
            wearableBox.innerHTML = "";

            const statusRow = document.createElement("div");
            statusRow.className = "ws-item-meta";
            statusRow.textContent = `Hardware Connected: ${w.hardwareConnected ? "Yes" : "No"} | Connection: ${w.connectionState} | GPS Fix: ${w.gpsFixState} | Cellular Uplink: ${w.cellularUplinkState}`;

            const notice = document.createElement("p");
            notice.className = "ws-item-desc";
            notice.textContent = w.honestLimitationNotice;

            const specsWrap = document.createElement("div");
            specsWrap.className = "ws-cards-grid";
            specsWrap.style.marginTop = "8px";
            for (const item of w.supportedCapabilitiesSpec || []) {
                const c = document.createElement("div");
                c.className = "ws-item-card";
                c.innerHTML = `<strong></strong><span class="ws-item-meta"></span>`;
                c.querySelector("strong").textContent = item.component;
                c.querySelector("span").textContent = `${item.status} (${item.transport})`;
                specsWrap.appendChild(c);
            }
            wearableBox.append(statusRow, notice, specsWrap);
        }

        function populateSettingsUI() {
            const s = safetyState && safetyState.settings;
            if (!s) return;
            if (identInput) identInput.value = s.emergencyIdentifier || "";
            if (msgInput) msgInput.value = s.emergencyMessage || "";
            if (silentDefaultChk) silentDefaultChk.checked = s.silentDefault !== false;
            if (relayInput) relayInput.value = s.relayEndpoint || "";
            if (smsGatewayModeSel) smsGatewayModeSel.value = s.smsGatewayMode || "android_http";
            if (smsBridgeInput) smsBridgeInput.value = s.smsBridgeEndpoint || "";
            if (smsBridgeTokenInput) {
                smsBridgeTokenInput.value = "";
                smsBridgeTokenInput.placeholder = s.hasSmsBridgeToken
                    ? "Token saved locally (leave blank to keep)"
                    : "Gateway Auth Token (optional)";
            }
            if (alarmSoundSel) alarmSoundSel.value = s.alarmSound || "pulse";
            if (alarmVolRange) alarmVolRange.value = String(Math.round((s.alarmVolume ?? 0.75) * 100));
            renderLocationUI();
        }

        function setStatusPillText(el, val) {
            if (!el) return;
            el.textContent = val;
            const low = String(val || "").toLowerCase();
            let cls = "warn";
            if ((low.includes("connected") && !low.includes("disconnected")) || low.includes("ready") || low.includes("confirmed") || low.includes("delivery report received")) {
                cls = "ok";
            } else if (low.includes("disconnected") || low.includes("failed")) {
                cls = "err";
            }
            el.className = `sys-status-val ${cls}`;
        }

        function renderCommsStatus() {
            const cs = (safetyState && safetyState.commsStatus) || {};
            setStatusPillText(cardSmsGw, cs.smsGatewayStatus || "Not Configured");
            setStatusPillText(cardGsmDev, cs.gsmDeviceStatus || "Not Configured");
            setStatusPillText(cardLocalRelay, cs.localRelayStatus || "Not Configured");
            if (cardLastAttempt) {
                cardLastAttempt.textContent = cs.lastSmsAttempt || "None yet";
                cardLastAttempt.className = `sys-status-val ${(cs.lastSmsAttempt && cs.lastSmsAttempt !== "None yet") ? "ok" : "warn"}`;
            }
            setStatusPillText(cardLastResult, cs.lastSmsResult || "No attempt recorded");
            if (commsUnconfiguredNotice) {
                if (cs.unconfiguredNotice) {
                    commsUnconfiguredNotice.hidden = false;
                    commsUnconfiguredNotice.textContent = cs.unconfiguredNotice;
                } else {
                    commsUnconfiguredNotice.hidden = true;
                    commsUnconfiguredNotice.textContent = "";
                }
            }
        }

        async function loadSafetyState() {
            try {
                const data = await apiJson("/api/sos/state?probe=true");
                if (!data) return;
                safetyState = data;
                populateSettingsUI();
                renderContacts();
                renderCommsStatus();
                renderProtocols();
                renderHistory();
                renderWearable();
                syncSafetyTimerLoop();
            } catch (err) {
                showError(err.message);
            }
        }

        function switchTab(tabName) {
            currentTab = tabName || "overview";
            showError("");
            showInfo("");
            if (tabsGrid) {
                tabsGrid.querySelectorAll(".study-tool-card").forEach((btn) => {
                    const act = btn.getAttribute("data-sos-tab") === currentTab;
                    btn.classList.toggle("active", act);
                    btn.setAttribute("aria-selected", String(act));
                });
            }
            if (panel) {
                panel.querySelectorAll("[data-sos-view]").forEach((v) => {
                    v.hidden = v.getAttribute("data-sos-view") !== currentTab;
                });
            }
        }

        if (tabsGrid) {
            tabsGrid.querySelectorAll(".study-tool-card").forEach((btn) => {
                btn.addEventListener("click", () => switchTab(btn.getAttribute("data-sos-tab") || "overview"));
            });
        }

        // Bind Dashboard Actions
        if (captureLocBtn) {
            captureLocBtn.addEventListener("click", async () => {
                showError("");
                captureLocBtn.disabled = true;
                captureLocBtn.textContent = "Capturing...";
                try {
                    const snap = await probeBrowserLocation(4500);
                    const saved = await apiJson("/api/sos/location", {
                        method: "POST",
                        body: JSON.stringify(snap)
                    });
                    if (saved && saved.location) {
                        latestCapturedLocation = saved.location.status === "current" ? saved.location : snap;
                        renderLocationUI(saved.location);
                    }
                    await loadSafetyState();
                } catch (err) {
                    showError(err.message);
                } finally {
                    captureLocBtn.disabled = false;
                    captureLocBtn.textContent = "Refresh Location";
                }
            });
        }

        if (safeTestBtn) {
            safeTestBtn.addEventListener("click", () => executeSosActivation({ triggerSource: "safe_test", isTest: true }));
        }
        if (alarmStartBtn) alarmStartBtn.addEventListener("click", () => startLocalAlarm(true));
        if (alarmStopBtn) alarmStopBtn.addEventListener("click", () => stopLocalAlarm(true));
        if (alarmSilentBtn) {
            alarmSilentBtn.addEventListener("click", () => {
                stopLocalAlarm(true);
                showInfo("Covert Silent Mode enforced (no audio output).");
            });
        }

        if (settingsForm) {
            settingsForm.addEventListener("submit", async (e) => {
                e.preventDefault();
                showError("");
                try {
                    const bodyPayload = {
                        emergencyIdentifier: identInput ? identInput.value.trim() : "",
                        emergencyMessage: msgInput ? msgInput.value.trim() : "",
                        silentDefault: silentDefaultChk ? silentDefaultChk.checked : true,
                        alarmSound: alarmSoundSel ? alarmSoundSel.value : "pulse",
                        alarmVolume: alarmVolRange ? Number(alarmVolRange.value) / 100 : 0.75,
                        relayEndpoint: relayInput ? relayInput.value.trim() : "",
                        smsGatewayMode: smsGatewayModeSel ? smsGatewayModeSel.value : "android_http",
                        smsBridgeEndpoint: smsBridgeInput ? smsBridgeInput.value.trim() : ""
                    };
                    if (smsBridgeTokenInput && smsBridgeTokenInput.value.trim()) {
                        bodyPayload.smsBridgeToken = smsBridgeTokenInput.value.trim();
                    }
                    await apiJson("/api/sos/settings", {
                        method: "PATCH",
                        body: JSON.stringify(bodyPayload)
                    });
                    await loadSafetyState();
                    showInfo("Emergency alert & SMS gateway settings saved locally.");
                } catch (err) {
                    showError(err.message);
                }
            });
        }

        if (refreshCommsBtn) {
            refreshCommsBtn.addEventListener("click", async () => {
                refreshCommsBtn.disabled = true;
                refreshCommsBtn.textContent = "Checking...";
                try {
                    await loadSafetyState();
                } finally {
                    refreshCommsBtn.disabled = false;
                    refreshCommsBtn.textContent = "Refresh Status";
                }
            });
        }

        if (probeGatewayBtn) {
            probeGatewayBtn.addEventListener("click", async () => {
                showError("");
                probeGatewayBtn.disabled = true;
                probeGatewayBtn.textContent = "Probing...";
                try {
                    const data = await apiJson("/api/sos/sms/probe", { method: "POST", allowStatusFail: true });
                    if (probeStatusEl && data) {
                        probeStatusEl.hidden = false;
                        probeStatusEl.textContent = `${data.statusLabel}: ${data.detail}`;
                    }
                    await loadSafetyState();
                } catch (err) {
                    showError(err.message);
                } finally {
                    probeGatewayBtn.disabled = false;
                    probeGatewayBtn.textContent = "Check Gateway Connection";
                }
            });
        }

        if (scanDevicesBtn) {
            scanDevicesBtn.addEventListener("click", async () => {
                showError("");
                scanDevicesBtn.disabled = true;
                scanDevicesBtn.textContent = "Scanning...";
                try {
                    const data = await apiJson("/api/sos/sms/discover", { method: "GET" });
                    if (data && probeStatusEl) {
                        probeStatusEl.hidden = false;
                        const parts = [];
                        if (Array.isArray(data.activeGateways) && data.activeGateways.length) {
                            const gw = data.activeGateways[0];
                            parts.push(`Active Gateway found: ${gw.url} (${gw.detail})`);
                            if (smsBridgeInput) {
                                smsBridgeInput.value = gw.url;
                                if (smsGatewayModeSel) smsGatewayModeSel.value = "android_http";
                                parts.push("Auto-filled endpoint — click Save Alert Configuration.");
                            }
                        }
                        if (Array.isArray(data.adbDevices) && data.adbDevices.length) {
                            parts.push(`USB Android ADB device(s): ${data.adbDevices.join(", ")} (run 'adb forward tcp:8082 tcp:8082' then use http://127.0.0.1:8082)`);
                        }
                        if (Array.isArray(data.comPorts) && data.comPorts.length) {
                            parts.push(`COM Ports: ${data.comPorts.map((p) => `${p.port} (${p.description})`).join(", ")}`);
                        }
                        if (!parts.length && Array.isArray(data.gatewayIps) && data.gatewayIps.length) {
                            parts.push(`Detected Wi-Fi Gateway IP(s): ${data.gatewayIps.map((ip) => `http://${ip}:8082`).join(", ")} (make sure Termux gateway is running and Hotspot is connected)`);
                        }
                        probeStatusEl.textContent = parts.length
                            ? parts.join(" | ")
                            : "No active local SMS gateway, ADB USB phone, or USB COM modem found. Connect laptop to phone Hotspot, start termux_sms_gateway.py in Termux, and scan again.";
                    }
                } catch (err) {
                    showError(err.message);
                } finally {
                    scanDevicesBtn.disabled = false;
                    scanDevicesBtn.textContent = "Scan USB / Android Devices";
                }
            });
        }

        if (sendTestSmsBtn) {
            sendTestSmsBtn.addEventListener("click", async () => {
                showError("");
                sendTestSmsBtn.disabled = true;
                sendTestSmsBtn.textContent = "Sending Test SMS...";
                try {
                    const loc = latestCapturedLocation || await probeBrowserLocation(2500);
                    const data = await apiJson("/api/sos/sms/test", {
                        method: "POST",
                        allowStatusFail: true,
                        body: JSON.stringify({
                            contactId: testSmsContactSel ? testSmsContactSel.value : "",
                            phoneNumber: testSmsPhoneInput ? testSmsPhoneInput.value.trim() : "",
                            location: loc
                        })
                    });
                    if (data && testSmsResultBox) {
                        testSmsResultBox.hidden = false;
                        testSmsResultBox.innerHTML = "";
                        const head = document.createElement("div");
                        head.className = "study-output-head";
                        const stStrong = document.createElement("strong");
                        stStrong.textContent = `${data.statusLabel} → ${data.recipientName} (${data.recipientPhone})`;
                        if (!data.ok) {
                            stStrong.style.color = "#fda4af";
                        } else if (data.statusLabel === "Delivery Unknown") {
                            stStrong.style.color = "#fbbf24";
                        }
                        head.appendChild(stStrong);

                        const devP = document.createElement("p");
                        devP.className = "ws-item-desc";
                        devP.textContent = `Device response: ${data.deviceDetail || data.detail || "No response"}`;

                        testSmsResultBox.append(head, devP);

                        if (data.gatewayMeta && typeof data.gatewayMeta === "object") {
                            const gm = data.gatewayMeta;
                            const metaBits = [];
                            if (gm.exitCode !== undefined && gm.exitCode !== null) metaBits.push(`exitCode=${gm.exitCode}`);
                            if (gm.simState) metaBits.push(`SIM=${gm.simState}`);
                            if (gm.operator) metaBits.push(`operator=${gm.operator}`);
                            if (gm.permissionStatus) metaBits.push(`permission=${gm.permissionStatus}`);
                            if (metaBits.length) {
                                const metaP = document.createElement("p");
                                metaP.className = "ws-item-desc";
                                metaP.textContent = `Gateway diagnostics: ${metaBits.join(" | ")}`;
                                testSmsResultBox.appendChild(metaP);
                            }
                        }

                        const smsPre = document.createElement("pre");
                        smsPre.className = "lab-sandbox-pre";
                        smsPre.textContent = `Exact SMS Content:\n${data.smsText || ""}`;

                        testSmsResultBox.appendChild(smsPre);
                    }
                    await loadSafetyState();
                } catch (err) {
                    showError(err.message);
                } finally {
                    sendTestSmsBtn.disabled = false;
                    sendTestSmsBtn.textContent = "Send Test SMS";
                }
            });
        }

        if (viewSmsLogsBtn && debugLogsBox) {
            viewSmsLogsBtn.addEventListener("click", async () => {
                if (!debugLogsBox.hidden) {
                    debugLogsBox.hidden = true;
                    viewSmsLogsBtn.textContent = "View Local SMS Debug Logs";
                    return;
                }
                showError("");
                viewSmsLogsBtn.disabled = true;
                viewSmsLogsBtn.textContent = "Loading logs...";
                try {
                    const data = await apiJson("/api/sos/sms/logs");
                    const logs = Array.isArray(data && data.logs) ? data.logs : [];
                    debugLogsBox.hidden = false;
                    if (!logs.length) {
                        debugLogsBox.textContent = "No SMS gateway debug logs recorded yet on this machine.";
                    } else {
                        debugLogsBox.textContent = logs.map((entry) => {
                            const parts = [
                                `[${entry.timestamp || ""}]`,
                                `to=${entry.to || "****"}`,
                                `status=${entry.status || ""}`,
                            ];
                            if (entry.httpStatus !== undefined && entry.httpStatus !== null) parts.push(`http=${entry.httpStatus}`);
                            if (entry.exitCode !== undefined && entry.exitCode !== null) parts.push(`exit=${entry.exitCode}`);
                            if (entry.simState) parts.push(`sim=${entry.simState}`);
                            if (entry.operator) parts.push(`op=${entry.operator}`);
                            if (entry.permissionStatus) parts.push(`perm=${entry.permissionStatus}`);
                            if (entry.error || entry.detail) parts.push(`detail=${entry.error || entry.detail}`);
                            if (entry.stderr) parts.push(`stderr=${entry.stderr}`);
                            return parts.join(" | ");
                        }).join("\n");
                    }
                    viewSmsLogsBtn.textContent = "Hide Local SMS Debug Logs";
                } catch (err) {
                    showError(err.message);
                    viewSmsLogsBtn.textContent = "View Local SMS Debug Logs";
                } finally {
                    viewSmsLogsBtn.disabled = false;
                }
            });
        }

        if (contactForm) {
            contactForm.addEventListener("submit", async (e) => {
                e.preventDefault();
                showError("");
                const cid = (contactEditId && contactEditId.value.trim()) || "";
                try {
                    await apiJson(cid ? `/api/sos/contacts/${encodeURIComponent(cid)}` : "/api/sos/contacts", {
                        method: cid ? "PATCH" : "POST",
                        body: JSON.stringify({
                            name: contactName.value.trim(),
                            phoneOrHandle: contactPhone.value.trim(),
                            relationship: contactRel ? contactRel.value.trim() : "",
                            channelPreference: contactChan ? contactChan.value : "sms_device",
                            priority: Number(contactPrio ? contactPrio.value : 1),
                            notes: contactNotes ? contactNotes.value.trim() : "",
                            selected: contactSelectedChk ? contactSelectedChk.checked : true
                        })
                    });
                    if (contactEditId) contactEditId.value = "";
                    contactForm.reset();
                    if (contactSelectedChk) contactSelectedChk.checked = true;
                    if (contactSaveBtn) contactSaveBtn.textContent = "Add Contact";
                    if (contactCancelEditBtn) contactCancelEditBtn.hidden = true;
                    await loadSafetyState();
                    showInfo("Emergency contact saved locally (no message sent).");
                } catch (err) {
                    showError(err.message);
                }
            });
        }
        if (contactCancelEditBtn) {
            contactCancelEditBtn.addEventListener("click", () => {
                if (contactEditId) contactEditId.value = "";
                contactForm?.reset();
                if (contactSelectedChk) contactSelectedChk.checked = true;
                if (contactSaveBtn) contactSaveBtn.textContent = "Add Contact";
                contactCancelEditBtn.hidden = true;
            });
        }

        if (timerForm) {
            timerForm.addEventListener("submit", async (e) => {
                e.preventDefault();
                showError("");
                try {
                    await apiJson("/api/sos/timer/start", {
                        method: "POST",
                        body: JSON.stringify({
                            label: timerLabelInput ? timerLabelInput.value.trim() || "Safe Journey Timer" : "Safe Journey Timer",
                            durationMinutes: Number(timerMinutesInput ? timerMinutesInput.value : 15)
                        })
                    });
                    await loadSafetyState();
                    showInfo("Safety Timer active. Remember to confirm safe before it expires.");
                } catch (err) {
                    showError(err.message);
                }
            });
        }

        document.querySelectorAll("[data-timer-preset]").forEach((btn) => {
            btn.addEventListener("click", () => {
                if (timerMinutesInput) timerMinutesInput.value = btn.getAttribute("data-timer-preset") || "15";
            });
        });

        if (timerExtendBtn) {
            timerExtendBtn.addEventListener("click", async () => {
                const t = safetyState && safetyState.activeTimer;
                if (!t) return;
                try {
                    await apiJson(`/api/sos/timer/${encodeURIComponent(t.id)}/extend`, {
                        method: "POST",
                        body: JSON.stringify({ addMinutes: 5 })
                    });
                    await loadSafetyState();
                    showInfo("Safety Timer extended by 5 minutes.");
                } catch (err) {
                    showError(err.message);
                }
            });
        }
        if (timerSafeBtn) {
            timerSafeBtn.addEventListener("click", async () => {
                const t = safetyState && safetyState.activeTimer;
                if (!t) return;
                try {
                    await apiJson(`/api/sos/timer/${encodeURIComponent(t.id)}/confirm-safe`, { method: "POST" });
                    await loadSafetyState();
                    showInfo("Confirmed safe — Safety Timer closed.");
                } catch (err) {
                    showError(err.message);
                }
            });
        }
        if (timerCancelBtn) {
            timerCancelBtn.addEventListener("click", async () => {
                const t = safetyState && safetyState.activeTimer;
                if (!t) return;
                try {
                    await apiJson(`/api/sos/timer/${encodeURIComponent(t.id)}/cancel`, { method: "POST" });
                    await loadSafetyState();
                    showInfo("Safety Timer cancelled.");
                } catch (err) {
                    showError(err.message);
                }
            });
        }

        if (assistantForm) {
            assistantForm.addEventListener("submit", async (e) => {
                e.preventDefault();
                showError("");
                const prompt = (assistantInput && assistantInput.value.trim()) || "";
                assistantAskBtn.disabled = true;
                assistantAskBtn.textContent = "Checking...";
                try {
                    const data = await apiJson("/api/sos/assistant", {
                        method: "POST",
                        body: JSON.stringify({
                            prompt,
                            model: host.getModel ? host.getModel() : null
                        })
                    });
                    if (data && assistantOutput) {
                        assistantOutput.hidden = false;
                        assistantOutput.innerHTML = "";
                        const body = document.createElement("div");
                        body.className = "msg-content assistant";
                        if (host.renderMarkdown) {
                            host.renderMarkdown(body, data.guidanceMarkdown || "");
                        } else {
                            body.textContent = data.guidanceMarkdown || "";
                        }
                        assistantOutput.appendChild(body);
                    }
                } catch (err) {
                    showError(err.message);
                } finally {
                    assistantAskBtn.disabled = false;
                    assistantAskBtn.textContent = "Get Calm Guidance";
                }
            });
        }

        if (clearHistoryBtn) {
            clearHistoryBtn.addEventListener("click", async () => {
                try {
                    await apiJson("/api/sos/history", { method: "DELETE" });
                    await loadSafetyState();
                    showInfo("Local emergency history cleared.");
                } catch (err) {
                    showError(err.message);
                }
            });
        }

        function open(initialTab = "overview") {
            if (!panel) return;
            if (host.onBeforeOpen) host.onBeforeOpen();
            isOpenFlag = true;
            document.body.classList.add("safety-mode-open");
            panel.hidden = false;
            if (launchBtn) launchBtn.classList.add("active");
            if (host.closeSidebar) host.closeSidebar();
            switchTab(initialTab);
            loadSafetyState();
            updateAlarmUI();
        }

        function close() {
            if (!panel) return;
            isOpenFlag = false;
            document.body.classList.remove("safety-mode-open");
            panel.hidden = true;
            if (launchBtn) launchBtn.classList.remove("active");
        }

        if (launchBtn) {
            launchBtn.addEventListener("click", () => {
                if (isOpenFlag) close();
                else open("overview");
            });
        }
        if (closeBtn) closeBtn.addEventListener("click", close);
        if (floatingTimerPill) {
            floatingTimerPill.addEventListener("click", () => open("timer"));
        }

        return {
            open,
            close,
            isOpen: () => isOpenFlag,
            isCountdownOpen: () => countdownActive,
            cancelCountdown: cancelFiveSecondCountdown,
            syncActiveTimer: () => {
                if (window.location.protocol !== "file:") {
                    loadSafetyState().catch(() => {});
                }
            },
            shutdown: () => {
                stopLocalAlarm(false);
                if (countdownActive) cancelFiveSecondCountdown();
                if (safetyTimerInterval) clearInterval(safetyTimerInterval);
                close();
            }
        };
    }

    window.EchoMindSOS = { init };
})();

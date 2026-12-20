/**
 * EchoMind AI — Advanced Voice Assistant Controller
 * - Supports Live Browser SpeechRecognition (streaming interim text) AND
 *   100% Offline Windows SAPI WAV Speech-to-Text (/api/voice/stt)
 * - Supports 100% Offline Windows SAPI WAV Text-to-Speech (/api/voice/tts)
 *   with Browser speechSynthesis fallback, Pause/Resume/Stop/Replay
 * - Drives Web Audio API AnalyserNode for real-time audio-reactive UI & 3D scene
 */
(() => {
    "use strict";

    const VOICE_PREFS_KEY = "echomind_voice_prefs_v2";

    const DEFAULT_PREFS = {
        lang: "en-US",
        voiceName: "",
        rate: 0,
        sttMode: "auto",      // "auto" | "browser" | "offline"
        autoSpeak: false,     // Automatic AI voice replies OFF by default (click speaker/Listen to hear)
        autoSend: false       // Keep OFF by default so user can review/edit text first
    };

    function loadPrefs() {
        try {
            const raw = localStorage.getItem(VOICE_PREFS_KEY);
            if (raw) return { ...DEFAULT_PREFS, ...JSON.parse(raw) };
            // Migrate non-autoSpeak preferences from v1 cleanly while enforcing autoSpeak: false default
            const legacyRaw = localStorage.getItem("echomind_voice_prefs_v1");
            if (legacyRaw) {
                const legacy = JSON.parse(legacyRaw);
                return {
                    ...DEFAULT_PREFS,
                    lang: legacy.lang || DEFAULT_PREFS.lang,
                    sttMode: legacy.sttMode || DEFAULT_PREFS.sttMode,
                    autoSend: Boolean(legacy.autoSend),
                    autoSpeak: false
                };
            }
            return { ...DEFAULT_PREFS };
        } catch (err) {
            return { ...DEFAULT_PREFS };
        }
    }

    function savePrefs(prefs) {
        try {
            localStorage.setItem(VOICE_PREFS_KEY, JSON.stringify(prefs));
        } catch (err) {}
    }

    function normalizeSpeechLang(langHint, fallbackLang = "en-US") {
        const lang = String(langHint || fallbackLang || "en-US");
        if (lang.startsWith("kn")) return "kn-IN";
        if (lang.startsWith("hi")) return "hi-IN";
        if (lang.startsWith("en-GB")) return "en-GB";
        return "en-US";
    }

    function detectTextScriptLang(rawText) {
        if (!rawText) return "en";
        if (/[\u0C80-\u0CFF]/.test(rawText)) return "kn";
        if (/[\u0900-\u097F]/.test(rawText)) return "hi";
        return "en";
    }

    function cleanMarkdownForSpeech(text) {
        return String(text || "")
            .replace(/```[\w-]*\n[\s\S]*?```/g, " See the code block displayed on screen. ")
            .replace(/`([^`]+)`/g, "$1")
            .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
            .replace(/https?:\/\/\S+/g, "link on screen")
            .replace(/^#{1,6}\s+/gm, "")
            .replace(/^\s*>\s?/gm, "")
            .replace(/^\s*[-*•]\s+/gm, "")
            .replace(/(\*\*|__|\*|_|~~)/g, "")
            .replace(/\|+/g, ", ")
            .replace(/\s+/g, " ")
            .trim()
            .slice(0, 2400);
    }

    /** Encode Float32 PCM mono samples (16kHz) cleanly into a standard PCM RIFF WAV Blob. */
    function encodeMonoWav(samples, sampleRate) {
        const buffer = new ArrayBuffer(44 + samples.length * 2);
        const view = new DataView(buffer);

        const writeStr = (offset, str) => {
            for (let i = 0; i < str.length; i++) {
                view.setUint8(offset + i, str.charCodeAt(i));
            }
        };

        writeStr(0, "RIFF");
        view.setUint32(4, 36 + samples.length * 2, true);
        writeStr(8, "WAVE");
        writeStr(12, "fmt ");
        view.setUint32(16, 16, true);           // PCM chunk size
        view.setUint16(20, 1, true);            // PCM format
        view.setUint16(22, 1, true);            // 1 channel (mono)
        view.setUint32(24, sampleRate, true);
        view.setUint32(28, sampleRate * 2, true);
        view.setUint16(32, 2, true);            // block align
        view.setUint16(34, 16, true);           // 16-bit
        writeStr(36, "data");
        view.setUint32(40, samples.length * 2, true);

        let offset = 44;
        for (let i = 0; i < samples.length; i++) {
            const s = Math.max(-1, Math.min(1, samples[i]));
            view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
            offset += 2;
        }
        return new Blob([buffer], { type: "audio/wav" });
    }

    function downsampleFloat32(chunks, inSampleRate, outSampleRate) {
        let totalLen = 0;
        for (const c of chunks) totalLen += c.length;
        const merged = new Float32Array(totalLen);
        let pos = 0;
        for (const c of chunks) {
            merged.set(c, pos);
            pos += c.length;
        }
        if (inSampleRate === outSampleRate) return merged;
        const ratio = inSampleRate / outSampleRate;
        const newLen = Math.max(1, Math.floor(merged.length / ratio));
        const resampled = new Float32Array(newLen);
        for (let i = 0; i < newLen; i++) {
            const start = Math.floor(i * ratio);
            const end = Math.min(merged.length, Math.floor((i + 1) * ratio));
            let sum = 0;
            let count = 0;
            for (let j = start; j < end; j++) {
                sum += merged[j];
                count++;
            }
            resampled[i] = count > 0 ? sum / count : merged[start] || 0;
        }
        return resampled;
    }

    function init(host) {
        const prefs = loadPrefs();
        const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;

        // DOM references
        const voiceBtn = document.getElementById("voiceBtn");
        const voiceModeBtn = document.getElementById("voiceModeBtn");
        const voiceMuteBtn = document.getElementById("voiceMuteBtn");
        const voiceMuteIcon = document.getElementById("voiceMuteIcon");

        const listeningBar = document.getElementById("listeningBar");
        const listeningStatusText = document.getElementById("listeningStatusText");
        const listeningInterimText = document.getElementById("listeningInterimText");
        const stopInlineMicBtn = document.getElementById("stopInlineMicBtn");
        const inlineWaveCanvas = document.getElementById("inlineWaveCanvas");

        const voicePlaybackBar = document.getElementById("voicePlaybackBar");
        const playbackMiniCanvas = document.getElementById("playbackMiniCanvas");
        const ttsStatusText = document.getElementById("ttsStatusText");
        const ttsPauseBtn = document.getElementById("ttsPauseBtn");
        const ttsStopBtn = document.getElementById("ttsStopBtn");

        const overlay = document.getElementById("voiceModeOverlay");
        const voiceStateBadge = document.getElementById("voiceStateBadge");
        const voiceLangSelect = document.getElementById("voiceLangSelect");
        const voiceNameSelect = document.getElementById("voiceNameSelect");
        const voiceRateSelect = document.getElementById("voiceRateSelect");
        const voiceSttModeSelect = document.getElementById("voiceSttModeSelect");
        const voiceAutoSpeakBtn = document.getElementById("voiceAutoSpeakBtn");
        const voiceAutoSendBtn = document.getElementById("voiceAutoSendBtn");
        const closeVoiceModeBtn = document.getElementById("closeVoiceModeBtn");

        const voiceOrbCanvas = document.getElementById("voiceOrbCanvas");
        const voiceOrbIcon = document.getElementById("voiceOrbIcon");
        const voiceOrbHint = document.getElementById("voiceOrbHint");
        const voiceReplyBox = document.getElementById("voiceReplyBox");
        const voiceReplyText = document.getElementById("voiceReplyText");
        const voiceModeReplayBtn = document.getElementById("voiceModeReplayBtn");
        const voiceTranscriptForm = document.getElementById("voiceTranscriptForm");
        const voiceTranscriptInput = document.getElementById("voiceTranscriptInput");
        const voiceSendBtn = document.getElementById("voiceSendBtn");
        const voiceModeMicBtn = document.getElementById("voiceModeMicBtn");
        const voiceModePauseBtn = document.getElementById("voiceModePauseBtn");
        const voiceModeStopBtn = document.getElementById("voiceModeStopBtn");

        // Runtime State
        let voiceState = "idle"; // "idle" | "listening" | "thinking" | "speaking"
        let voiceModeOpen = false;
        let lastSpokenReply = "";
        let lastSpokenMessageId = null;

        // STT state
        let activeSttKind = null; // "browser" | "offline"
        let recognition = null;
        let baseDraftText = "";
        let finalTranscript = "";
        let silenceAutoSendTimer = null;

        // Offline WAV recorder + Web Audio Analyser state
        let audioCtx = null;
        let analyser = null;
        let freqBins = null;
        let micStream = null;
        let micSourceNode = null;
        let recorderNode = null;
        let recorderMuteGain = null;
        let recordedChunks = [];
        let micSampleRate = 48000;

        // TTS playback state
        let currentAudioEl = null;
        let currentAudioUrl = null;
        let mediaElemSource = null;
        let isSpeaking = false;
        let isPaused = false;
        let activeSpeakBtn = null;
        let speakAbortCtrl = null;
        let ttsSynthActive = false;

        // Visualizer RAF handle
        let vizRaf = null;
        let lastAudioLevel = 0;

        function ensureAudioContext() {
            const Ctx = window.AudioContext || window.webkitAudioContext;
            if (!Ctx) return null;
            if (!audioCtx) {
                audioCtx = new Ctx();
                analyser = audioCtx.createAnalyser();
                analyser.fftSize = 64;
                analyser.smoothingTimeConstant = 0.78;
                freqBins = new Uint8Array(analyser.frequencyBinCount);
            }
            if (audioCtx.state === "suspended") {
                audioCtx.resume().catch(() => {});
            }
            return audioCtx;
        }

        function setVisualState(newState, hintOverride) {
            voiceState = newState;
            if (document.body) {
                document.body.setAttribute("data-voice-state", newState);
            }
            if (overlay) {
                overlay.setAttribute("data-voice-state", newState);
            }
            if (voiceStateBadge) {
                const labels = {
                    idle: isPaused ? "Paused" : "Idle",
                    listening: "Listening",
                    thinking: "Thinking",
                    speaking: "Speaking"
                };
                voiceStateBadge.textContent = labels[newState] || "Idle";
            }
            if (voiceOrbIcon) {
                const iconMap = {
                    idle: "fa-solid fa-microphone-lines",
                    listening: "fa-solid fa-wave-square",
                    thinking: "fa-solid fa-brain",
                    speaking: "fa-solid fa-volume-high"
                };
                voiceOrbIcon.className = iconMap[newState] || iconMap.idle;
            }
            if (voiceOrbHint && hintOverride) {
                voiceOrbHint.textContent = hintOverride;
            } else if (voiceOrbHint && newState === "idle" && !isPaused) {
                voiceOrbHint.textContent = prefs.autoSend
                    ? "Click the microphone to speak. EchoMind will send automatically after you pause."
                    : "Click the microphone to speak. Review your words below before sending.";
            }

            if (window.EchoMindChatScene && typeof window.EchoMindChatScene.setVoiceState === "function") {
                window.EchoMindChatScene.setVoiceState(newState, newState === "idle" ? 0 : lastAudioLevel);
            }

            updateVisualizerLoop();
        }

        function drawWaveformBars(canvas, level, isSpeakingColor) {
            if (!canvas || canvas.offsetParent === null) return;
            const ctx = canvas.getContext("2d");
            if (!ctx) return;
            const w = canvas.width;
            const h = canvas.height;
            ctx.clearRect(0, 0, w, h);

            const bars = w >= 140 ? 26 : 14;
            const gap = w >= 140 ? 3.5 : 3;
            const barW = Math.max(2, (w - gap * (bars - 1)) / bars);
            const now = performance.now() * 0.008;

            const grad = ctx.createLinearGradient(0, h, 0, 0);
            if (isSpeakingColor) {
                grad.addColorStop(0, "rgba(59, 130, 246, 0.85)");
                grad.addColorStop(0.55, "rgba(34, 211, 238, 0.96)");
                grad.addColorStop(1, "rgba(186, 230, 253, 1)");
            } else {
                grad.addColorStop(0, "rgba(37, 99, 235, 0.82)");
                grad.addColorStop(1, "rgba(103, 232, 249, 0.95)");
            }
            ctx.fillStyle = grad;

            for (let i = 0; i < bars; i++) {
                const centerBias = 1 - Math.abs((i - (bars - 1) * 0.5) / (bars * 0.5)) * 0.35;
                const binIdx = freqBins && analyser ? Math.min(freqBins.length - 1, Math.floor((i / bars) * freqBins.length * 0.85)) : 0;
                const binVal = freqBins && analyser ? freqBins[binIdx] / 255 : 0;
                const synthWave = (Math.sin(now * (isSpeakingColor ? 1.25 : 0.9) + i * 0.55) * 0.5 + 0.5) * (0.28 + level * 0.55);
                const rawAmp = binVal > 0.03 ? binVal * 1.15 : level * 0.72 + synthWave;
                const amp = Math.max(0.14, Math.min(1, rawAmp * centerBias));
                const barH = Math.max(4, amp * (h - 4));
                const x = i * (barW + gap);
                const y = (h - barH) * 0.5;
                ctx.beginPath();
                if (typeof ctx.roundRect === "function") {
                    ctx.roundRect(x, y, barW, barH, Math.min(3, barW * 0.5));
                    ctx.fill();
                } else {
                    ctx.fillRect(x, y, barW, barH);
                }
            }
        }

        function drawOrbSpectrum(level) {
            if (!voiceOrbCanvas || !voiceModeOpen) return;
            const ctx = voiceOrbCanvas.getContext("2d");
            if (!ctx) return;
            const w = voiceOrbCanvas.width;
            const h = voiceOrbCanvas.height;
            const cx = w * 0.5;
            const cy = h * 0.5;
            ctx.clearRect(0, 0, w, h);

            const baseR = 66 + level * 14;
            const bars = 40;
            const now = performance.now() * 0.004;

            for (let i = 0; i < bars; i++) {
                const angle = (i / bars) * Math.PI * 2 - Math.PI * 0.5;
                let mag = 0.08;
                if (voiceState === "listening" || voiceState === "speaking") {
                    const binIdx = i % (freqBins ? freqBins.length : 16);
                    const rawBin = freqBins && analyser ? freqBins[binIdx] / 255 : 0;
                    const harmonic = (Math.sin(now * 1.4 + i * 0.5) * 0.5 + 0.5) * (0.28 + level * 0.55);
                    mag = rawBin > 0.04 ? rawBin : harmonic;
                } else if (voiceState === "thinking") {
                    mag = (Math.sin(now * 1.8 - i * 0.35) * 0.5 + 0.5) * 0.55;
                }

                const outerR = baseR + 6 + mag * 34;
                const x1 = cx + Math.cos(angle) * baseR;
                const y1 = cy + Math.sin(angle) * baseR;
                const x2 = cx + Math.cos(angle) * outerR;
                const y2 = cy + Math.sin(angle) * outerR;

                if (voiceState === "thinking") {
                    ctx.strokeStyle = `rgba(167, 139, 250, ${0.35 + mag * 0.6})`;
                } else if (voiceState === "speaking") {
                    ctx.strokeStyle = `rgba(34, 211, 238, ${0.35 + mag * 0.65})`;
                } else if (voiceState === "listening") {
                    ctx.strokeStyle = `rgba(56, 189, 248, ${0.38 + mag * 0.62})`;
                } else {
                    ctx.strokeStyle = "rgba(125, 211, 252, 0.18)";
                }

                ctx.lineWidth = 2.6;
                ctx.lineCap = "round";
                ctx.beginPath();
                ctx.moveTo(x1, y1);
                ctx.lineTo(x2, y2);
                ctx.stroke();
            }
        }

        function sampleAnalyserLevel() {
            if (!analyser || !freqBins) return 0;
            analyser.getByteFrequencyData(freqBins);
            let sum = 0;
            const n = Math.min(20, freqBins.length);
            for (let i = 0; i < n; i++) sum += freqBins[i];
            return Math.min(1, (sum / (Math.max(1, n) * 255)) * 1.65);
        }

        function updateVisualizerLoop() {
            if (vizRaf) {
                cancelAnimationFrame(vizRaf);
                vizRaf = null;
            }
            const shouldAnimate = voiceState !== "idle" || voiceModeOpen;
            if (!shouldAnimate) return;

            const tick = () => {
                let targetLvl = 0;
                if (voiceState === "listening" || voiceState === "speaking") {
                    const realLvl = sampleAnalyserLevel();
                    if (realLvl > 0.02) {
                        targetLvl = realLvl;
                    } else if (ttsSynthActive && !isPaused) {
                        // Gentle syllable pulse when browser SpeechSynthesis fallback cannot expose WebAudio graph
                        targetLvl = 0.25 + 0.32 * Math.abs(Math.sin(performance.now() * 0.011));
                    } else if (voiceState === "listening") {
                        targetLvl = 0.14 + 0.12 * Math.abs(Math.sin(performance.now() * 0.008));
                    }
                } else if (voiceState === "thinking") {
                    targetLvl = 0.32 + 0.16 * Math.sin(performance.now() * 0.006);
                }

                lastAudioLevel += (targetLvl - lastAudioLevel) * 0.24;

                if (voiceState === "listening") {
                    drawWaveformBars(inlineWaveCanvas, lastAudioLevel, false);
                } else if (voiceState === "speaking" && !isPaused) {
                    drawWaveformBars(playbackMiniCanvas, lastAudioLevel, true);
                }

                if (voiceModeOpen) {
                    drawOrbSpectrum(lastAudioLevel);
                }

                if (window.EchoMindChatScene && typeof window.EchoMindChatScene.setVoiceState === "function") {
                    window.EchoMindChatScene.setVoiceState(voiceState, lastAudioLevel);
                }

                if (voiceState !== "idle" || voiceModeOpen) {
                    vizRaf = requestAnimationFrame(tick);
                } else {
                    vizRaf = null;
                }
            };

            vizRaf = requestAnimationFrame(tick);
        }

        function showListeningBanner(statusMsg, interimMsg, isError) {
            if (!listeningBar) return;
            listeningBar.hidden = false;
            listeningBar.classList.toggle("is-error", Boolean(isError));
            if (listeningStatusText) listeningStatusText.textContent = statusMsg || "";
            if (listeningInterimText) {
                if (interimMsg) {
                    listeningInterimText.textContent = interimMsg;
                    listeningInterimText.hidden = false;
                } else {
                    listeningInterimText.textContent = "";
                    listeningInterimText.hidden = true;
                }
            }
            if (stopInlineMicBtn) {
                stopInlineMicBtn.innerHTML = isError
                    ? '<i class="fa-solid fa-xmark"></i><span>Dismiss</span>'
                    : '<i class="fa-solid fa-stop"></i><span>Stop</span>';
            }
        }

        function hideListeningBanner() {
            if (!listeningBar) return;
            listeningBar.hidden = true;
            listeningBar.classList.remove("is-error");
            if (listeningInterimText) {
                listeningInterimText.textContent = "";
                listeningInterimText.hidden = true;
            }
        }

        function syncPlaybackButtons() {
            const active = isSpeaking || isPaused;
            if (voicePlaybackBar) {
                voicePlaybackBar.hidden = !active;
            }
            if (ttsStatusText) {
                ttsStatusText.textContent = isPaused ? "Voice Paused" : "EchoMind Speaking...";
            }
            if (ttsPauseBtn) {
                ttsPauseBtn.innerHTML = isPaused
                    ? '<i class="fa-solid fa-play"></i><span>Resume</span>'
                    : '<i class="fa-solid fa-pause"></i><span>Pause</span>';
            }
            if (voiceModePauseBtn) {
                voiceModePauseBtn.disabled = !active;
                voiceModePauseBtn.innerHTML = isPaused
                    ? '<i class="fa-solid fa-play"></i><span>Resume</span>'
                    : '<i class="fa-solid fa-pause"></i><span>Pause</span>';
            }
            if (voiceModeStopBtn) {
                voiceModeStopBtn.disabled = !active;
            }
        }

        function stopSpeaking() {
            if (speakAbortCtrl) {
                speakAbortCtrl.abort();
                speakAbortCtrl = null;
            }
            if (currentAudioEl) {
                try {
                    currentAudioEl.pause();
                    currentAudioEl.currentTime = 0;
                    currentAudioEl.src = "";
                } catch (err) {}
                currentAudioEl = null;
            }
            if (mediaElemSource) {
                try { mediaElemSource.disconnect(); } catch (err) {}
                mediaElemSource = null;
            }
            if (currentAudioUrl) {
                URL.revokeObjectURL(currentAudioUrl);
                currentAudioUrl = null;
            }
            if ("speechSynthesis" in window) {
                try { window.speechSynthesis.cancel(); } catch (err) {}
            }
            ttsSynthActive = false;
            isSpeaking = false;
            isPaused = false;

            if (activeSpeakBtn) {
                activeSpeakBtn.classList.remove("speaking-active");
                activeSpeakBtn.innerHTML = '<i class="fa-solid fa-volume-high"></i><span>Listen</span>';
                activeSpeakBtn = null;
            }

            syncPlaybackButtons();
            if (voiceState === "speaking") {
                setVisualState("idle");
            }
        }

        function pauseOrResumeSpeech() {
            if (!isSpeaking && !isPaused) return;
            if (currentAudioEl) {
                if (currentAudioEl.paused) {
                    currentAudioEl.play().catch(() => {});
                    isPaused = false;
                    isSpeaking = true;
                    setVisualState("speaking", "EchoMind is speaking...");
                } else {
                    currentAudioEl.pause();
                    isPaused = true;
                    isSpeaking = false;
                    setVisualState("idle", "Voice playback paused.");
                }
                syncPlaybackButtons();
                return;
            }
            if (ttsSynthActive && "speechSynthesis" in window) {
                if (isPaused) {
                    window.speechSynthesis.resume();
                    isPaused = false;
                    isSpeaking = true;
                    setVisualState("speaking", "EchoMind is speaking...");
                } else {
                    window.speechSynthesis.pause();
                    isPaused = true;
                    isSpeaking = false;
                    setVisualState("idle", "Voice playback paused.");
                }
                syncPlaybackButtons();
            }
        }

        function showNonBlockingVoiceNotice(noticeText) {
            if (voiceOrbHint) voiceOrbHint.textContent = noticeText;
            if (voicePlaybackBar && ttsStatusText) {
                voicePlaybackBar.hidden = false;
                ttsStatusText.textContent = noticeText;
                setTimeout(() => {
                    if (!isSpeaking && !isPaused && voicePlaybackBar) {
                        voicePlaybackBar.hidden = true;
                    }
                }, 4200);
            }
        }

        function speakViaBrowserSynth(cleanText, targetBcp47, requireExactLangVoice = false) {
            if (!("speechSynthesis" in window)) {
                showNonBlockingVoiceNotice("No text-to-speech engine available in this browser.");
                stopSpeaking();
                return;
            }
            const bcp = normalizeSpeechLang(targetBcp47, prefs.lang);
            const prefix = bcp.slice(0, 2).toLowerCase();
            const voices = window.speechSynthesis.getVoices();
            const matchedVoice = voices.find((v) => v.lang && v.lang.toLowerCase().startsWith(prefix));

            if (requireExactLangVoice && !matchedVoice) {
                stopSpeaking();
                showNonBlockingVoiceNotice(
                    `No ${bcp === "kn-IN" ? "Kannada" : "Hindi"} speech synthesis voice is installed on this browser/OS. Reply is displayed as text.`
                );
                return;
            }

            window.speechSynthesis.cancel();
            const utter = new SpeechSynthesisUtterance(cleanText);
            utter.lang = bcp;
            utter.rate = 1.0;
            if (matchedVoice) utter.voice = matchedVoice;

            ttsSynthActive = true;
            isSpeaking = true;
            isPaused = false;
            syncPlaybackButtons();
            setVisualState("speaking", `EchoMind is speaking (${bcp})...`);

            utter.onend = () => {
                if (ttsSynthActive) stopSpeaking();
            };
            utter.onerror = () => {
                if (ttsSynthActive) stopSpeaking();
            };

            window.speechSynthesis.speak(utter);
        }

        async function speakText(rawText, options = {}) {
            if (!rawText || options.isError) return;
            const cleanText = cleanMarkdownForSpeech(rawText);
            if (!cleanText) return;

            lastSpokenReply = rawText;

            // Clicking active Listen button toggles Stop
            if (options.triggerBtn && activeSpeakBtn === options.triggerBtn && (isSpeaking || isPaused)) {
                stopSpeaking();
                return;
            }

            stopSpeaking();
            if (options.triggerBtn) {
                activeSpeakBtn = options.triggerBtn;
                activeSpeakBtn.classList.add("speaking-active");
                activeSpeakBtn.innerHTML = '<i class="fa-solid fa-stop"></i><span>Stop</span>';
            }

            const detectedScript = detectTextScriptLang(rawText);
            const hintCode = options.langHint && options.langHint !== "auto" ? options.langHint : null;
            const effectiveShort = detectedScript !== "en" ? detectedScript : (hintCode || "en");

            // Non-English scripts (Kannada / Hindi) are not installed in Windows desktop SAPI;
            // attempt genuine browser speechSynthesis ONLY if a matching kn/hi voice exists.
            if (effectiveShort === "kn" || effectiveShort === "hi") {
                const targetBcp = effectiveShort === "kn" ? "kn-IN" : "hi-IN";
                speakViaBrowserSynth(cleanText, targetBcp, true);
                return;
            }

            const targetEnVoice = prefs.lang && prefs.lang.startsWith("en-") ? prefs.lang : "en-US";
            const canUseLocalTtsApi = window.location.protocol !== "file:" && (!host.isOllamaDirect || !host.isOllamaDirect());

            if (canUseLocalTtsApi) {
                try {
                    speakAbortCtrl = new AbortController();
                    const apiBase = (host.getApiBase ? host.getApiBase() : "").replace(/\/$/, "");
                    const res = await fetch(`${apiBase}/api/voice/tts`, {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        credentials: "include",
                        body: JSON.stringify({
                            text: rawText,
                            lang: targetEnVoice,
                            rate: Number(prefs.rate || 0),
                            voiceName: prefs.voiceName || null
                        }),
                        signal: speakAbortCtrl.signal
                    });

                    if (res.ok && (res.headers.get("content-type") || "").includes("audio/")) {
                        const blob = await res.blob();
                        currentAudioUrl = URL.createObjectURL(blob);
                        const audio = new Audio(currentAudioUrl);
                        currentAudioEl = audio;

                        const ctx = ensureAudioContext();
                        if (ctx && analyser) {
                            try {
                                if (ctx.state === "suspended") await ctx.resume();
                                mediaElemSource = ctx.createMediaElementSource(audio);
                                mediaElemSource.connect(analyser);
                                analyser.connect(ctx.destination);
                            } catch (graphErr) {}
                        }

                        audio.onplay = () => {
                            isSpeaking = true;
                            isPaused = false;
                            syncPlaybackButtons();
                            setVisualState("speaking", "EchoMind is speaking...");
                        };
                        audio.onended = () => {
                            stopSpeaking();
                        };
                        audio.onerror = () => {
                            stopSpeaking();
                        };

                        await audio.play();
                        return;
                    }
                } catch (err) {
                    if (err && err.name === "AbortError") {
                        return;
                    }
                    // Fall through cleanly to browser speechSynthesis
                }
            }

            speakViaBrowserSynth(cleanText, targetEnVoice, false);
        }

        function syncTranscriptTargets(fullText) {
            if (voiceTranscriptInput) {
                voiceTranscriptInput.value = fullText;
                if (voiceSendBtn) voiceSendBtn.disabled = !fullText.trim();
            }
            if (host.setComposerValue) {
                host.setComposerValue(fullText);
            }
        }

        function releaseMicStream() {
            if (recorderNode) {
                try { recorderNode.disconnect(); } catch (err) {}
                recorderNode.onaudioprocess = null;
                recorderNode = null;
            }
            if (recorderMuteGain) {
                try { recorderMuteGain.disconnect(); } catch (err) {}
                recorderMuteGain = null;
            }
            if (micSourceNode) {
                try { micSourceNode.disconnect(); } catch (err) {}
                micSourceNode = null;
            }
            if (micStream) {
                try {
                    micStream.getTracks().forEach((t) => t.stop());
                } catch (err) {}
                micStream = null;
            }
        }

        function resetListeningUi() {
            activeSttKind = null;
            if (silenceAutoSendTimer) {
                clearTimeout(silenceAutoSendTimer);
                silenceAutoSendTimer = null;
            }
            if (voiceBtn) voiceBtn.classList.remove("listening");
            releaseMicStream();
            if (!isSpeaking && !isPaused) {
                setVisualState(host.isGenerating && host.isGenerating() ? "thinking" : "idle");
            }
        }

        function submitVoicePromptText(text) {
            const cleaned = String(text || "").trim();
            if (!cleaned) return;
            hideListeningBanner();
            syncTranscriptTargets("");
            if (voiceSendBtn) voiceSendBtn.disabled = true;
            setVisualState("thinking", "EchoMind is thinking...");
            if (host.sendMessageFromVoice) {
                host.sendMessageFromVoice(cleaned);
            }
        }

        function mapMicError(errCodeOrObj) {
            const code = typeof errCodeOrObj === "string"
                ? errCodeOrObj
                : (errCodeOrObj && errCodeOrObj.name) || "";
            if (code === "not-allowed" || code === "service-not-allowed" || code === "NotAllowedError" || code === "PermissionDeniedError") {
                return "Microphone permission was denied. Allow mic access in your browser settings and try again.";
            }
            if (code === "audio-capture" || code === "NotFoundError" || code === "DevicesNotFoundError") {
                return "No microphone was found. Connect a microphone and try again.";
            }
            if (code === "NotReadableError" || code === "TrackStartError") {
                return "Your microphone appears busy in another application.";
            }
            if (code === "network") {
                return "Browser live speech needs internet connectivity. Switch Speech engine in Voice Mode to '100% Offline (Local SAPI)'.";
            }
            if (code === "no-speech") {
                return "No speech detected. Try speaking clearly closer to your microphone.";
            }
            return (errCodeOrObj && errCodeOrObj.message) || "Unable to access microphone for speech input.";
        }

        async function attachOptionalMicAnalyser() {
            if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return;
            try {
                micStream = await navigator.mediaDevices.getUserMedia({
                    audio: { echoCancellation: true, noiseSuppression: true }
                });
                const ctx = ensureAudioContext();
                if (ctx && analyser) {
                    micSourceNode = ctx.createMediaStreamSource(micStream);
                    micSourceNode.connect(analyser);
                }
            } catch (err) {
                // SpeechRecognition may still run even if parallel analyser isn't granted
            }
        }

        async function startBrowserRecognition() {
            activeSttKind = "browser";
            baseDraftText = (host.getComposerValue ? host.getComposerValue() : "").trim();
            if (voiceModeOpen && voiceTranscriptInput && voiceTranscriptInput.value.trim()) {
                baseDraftText = voiceTranscriptInput.value.trim();
            }
            finalTranscript = "";

            const rec = new SpeechRec();
            recognition = rec;
            rec.lang = prefs.lang || "en-US";
            rec.continuous = true;
            rec.interimResults = true;

            if (voiceBtn) voiceBtn.classList.add("listening");
            setVisualState("listening", `Listening (${prefs.lang})... Speak clearly; review text before sending.`);
            showListeningBanner(`Listening (${prefs.lang}) — Click Stop when finished`, "", false);

            await attachOptionalMicAnalyser();

            rec.onresult = (event) => {
                if (silenceAutoSendTimer) {
                    clearTimeout(silenceAutoSendTimer);
                    silenceAutoSendTimer = null;
                }
                let interim = "";
                let confirmed = "";
                for (let i = 0; i < event.results.length; i++) {
                    const seg = event.results[i][0].transcript;
                    if (event.results[i].isFinal) {
                        confirmed += `${seg} `;
                    } else {
                        interim += seg;
                    }
                }
                finalTranscript = confirmed.trim();
                const merged = [baseDraftText, finalTranscript, interim.trim()].filter(Boolean).join(" ").trim();
                syncTranscriptTargets(merged);
                showListeningBanner(
                    `Listening (${prefs.lang}) — Pause or click Stop`,
                    interim.trim() ? `Hearing: "${interim.trim()}"` : "",
                    false
                );

                // Only auto-send after pause when user explicitly enabled Auto-Send
                if (prefs.autoSend && finalTranscript && !interim.trim()) {
                    silenceAutoSendTimer = setTimeout(() => {
                        const ready = [baseDraftText, finalTranscript].filter(Boolean).join(" ").trim();
                        stopListening();
                        if (ready) submitVoicePromptText(ready);
                    }, 1800);
                }
            };

            rec.onerror = (event) => {
                const errCode = event && event.error;
                if (errCode === "aborted") {
                    hideListeningBanner();
                    resetListeningUi();
                    return;
                }
                const isEnglish = !(prefs.lang.startsWith("kn") || prefs.lang.startsWith("hi"));
                if (errCode === "network" && isEnglish && window.location.protocol !== "file:") {
                    resetListeningUi();
                    recognition = null;
                    if (prefs.sttMode === "auto") {
                        prefs.sttMode = "offline";
                        savePrefs(prefs);
                        if (voiceSttModeSelect) voiceSttModeSelect.value = "offline";
                    }
                    startOfflineWavRecorder();
                    return;
                }
                const humanMsg = mapMicError(errCode);
                if (voiceOrbHint) voiceOrbHint.textContent = humanMsg;
                showListeningBanner(humanMsg, "", true);
                resetListeningUi();
                recognition = null;
            };

            rec.onend = () => {
                if (activeSttKind === "browser") {
                    hideListeningBanner();
                    resetListeningUi();
                }
                recognition = null;
            };

            try {
                rec.start();
            } catch (err) {
                const humanMsg = mapMicError(err);
                showListeningBanner(humanMsg, "", true);
                if (voiceOrbHint) voiceOrbHint.textContent = humanMsg;
                resetListeningUi();
                recognition = null;
            }
        }

        async function startOfflineWavRecorder() {
            if (!window.isSecureContext && window.location.protocol !== "file:") {
                const msg = "Phone browsers block microphone access on plain HTTP. Open EchoMind AI using HTTPS (START_ECHOMIND_HTTPS.bat -> https://YOUR_LAPTOP_IP:8000/chat.html).";
                showListeningBanner(msg, "", true);
                if (voiceOrbHint) voiceOrbHint.textContent = msg;
                return;
            }
            if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
                const msg = "Microphone capture API is unavailable in this browser context.";
                showListeningBanner(msg, "", true);
                if (voiceOrbHint) voiceOrbHint.textContent = msg;
                return;
            }
            if (window.location.protocol === "file:") {
                const msg = "Offline local STT requires the Python FastAPI server (cannot run over file://).";
                showListeningBanner(msg, "", true);
                if (voiceOrbHint) voiceOrbHint.textContent = msg;
                return;
            }

            try {
                micStream = await navigator.mediaDevices.getUserMedia({
                    audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true }
                });
            } catch (err) {
                const msg = mapMicError(err);
                showListeningBanner(msg, "", true);
                if (voiceOrbHint) voiceOrbHint.textContent = msg;
                return;
            }

            const ctx = ensureAudioContext();
            if (!ctx) {
                releaseMicStream();
                showListeningBanner("Web Audio API unavailable.", "", true);
                return;
            }

            activeSttKind = "offline";
            recordedChunks = [];
            micSampleRate = ctx.sampleRate || 48000;
            baseDraftText = (host.getComposerValue ? host.getComposerValue() : "").trim();
            if (voiceModeOpen && voiceTranscriptInput && voiceTranscriptInput.value.trim()) {
                baseDraftText = voiceTranscriptInput.value.trim();
            }

            micSourceNode = ctx.createMediaStreamSource(micStream);
            micSourceNode.connect(analyser);

            // Capture PCM frames directly so we can encode standard WAV without proprietary codecs
            recorderNode = ctx.createScriptProcessor(4096, 1, 1);
            recorderMuteGain = ctx.createGain();
            recorderMuteGain.gain.value = 0;

            recorderNode.onaudioprocess = (evt) => {
                if (activeSttKind !== "offline") return;
                const ch = evt.inputBuffer.getChannelData(0);
                recordedChunks.push(new Float32Array(ch));
            };

            micSourceNode.connect(recorderNode);
            recorderNode.connect(recorderMuteGain);
            recorderMuteGain.connect(ctx.destination);

            if (voiceBtn) voiceBtn.classList.add("listening");
            setVisualState("listening", "Recording offline speech... Click Stop when finished to transcribe locally.");
            showListeningBanner("Offline Speech Capture (Local SAPI) — Click Stop to transcribe", "", false);
        }

        async function finishOfflineWavRecording() {
            const chunks = recordedChunks.slice();
            recordedChunks = [];
            resetListeningUi();

            if (!chunks.length) {
                hideListeningBanner();
                return;
            }

            setVisualState("thinking", "Transcribing speech locally (offline Windows SAPI)...");
            showListeningBanner("Transcribing speech locally...", "", false);

            try {
                const downsampled = downsampleFloat32(chunks, micSampleRate, 16000);
                const wavBlob = encodeMonoWav(downsampled, 16000);
                const form = new FormData();
                form.append("audio", wavBlob, "voice.wav");
                form.append("lang", "en-GB");

                const apiBase = (host.getApiBase ? host.getApiBase() : "").replace(/\/$/, "");
                const res = await fetch(`${apiBase}/api/voice/stt`, {
                    method: "POST",
                    credentials: "include",
                    body: form
                });

                const data = await res.json().catch(() => ({}));
                if (!res.ok || data.ok === false) {
                    throw new Error(data.error || `Offline transcription failed (HTTP ${res.status}).`);
                }

                const recognized = (data.text || "").trim();
                if (!recognized) {
                    showListeningBanner("No words were recognized locally. Try speaking closer to the mic.", "", true);
                    setVisualState("idle", "No speech recognized. Try again or type your message.");
                    return;
                }

                const merged = [baseDraftText, recognized].filter(Boolean).join(" ").trim();
                syncTranscriptTargets(merged);
                hideListeningBanner();
                setVisualState("idle", "Recognized offline. Edit below if needed, or click Send.");

                if (prefs.autoSend && voiceModeOpen) {
                    submitVoicePromptText(merged);
                }
            } catch (err) {
                const msg = err.message || "Offline transcription failed.";
                showListeningBanner(msg, "", true);
                setVisualState("idle", msg);
            }
        }

        async function startListening() {
            // Stop speaking first so mic does not capture EchoMind's own voice
            if (isSpeaking || isPaused) {
                stopSpeaking();
            }

            if (!window.isSecureContext && window.location.protocol !== "file:") {
                const msg = "Microphone requires HTTPS on mobile phones. Start START_ECHOMIND_HTTPS.bat on your laptop and open https://YOUR_LAPTOP_IP:8000/chat.html.";
                showListeningBanner(msg, "", true);
                if (voiceOrbHint) voiceOrbHint.textContent = msg;
                return;
            }

            const offlineEnforced = Boolean(host.isOfflineMode && host.isOfflineMode()) || !navigator.onLine;
            const isNonEnglishVoice = prefs.lang.startsWith("kn") || prefs.lang.startsWith("hi");

            if (isNonEnglishVoice && (prefs.sttMode === "offline" || offlineEnforced)) {
                const msg = "Offline Windows SAPI STT only has English installed. Disable Offline Mode and switch Speech mode to 'Browser Live' (online) for Kannada/Hindi dictation.";
                showListeningBanner(msg, "", true);
                if (voiceOrbHint) voiceOrbHint.textContent = msg;
                return;
            }

            const wantOffline = !isNonEnglishVoice && (offlineEnforced || prefs.sttMode === "offline" || !SpeechRec);
            if (isNonEnglishVoice && (!SpeechRec || !navigator.onLine)) {
                const msg = `Live browser speech recognition for ${prefs.lang} requires a Web Speech API browser with internet access (no offline recognizer is installed).`;
                showListeningBanner(msg, "", true);
                if (voiceOrbHint) voiceOrbHint.textContent = msg;
                return;
            }
            if (wantOffline) {
                await startOfflineWavRecorder();
            } else {
                await startBrowserRecognition();
            }
        }

        function stopListening() {
            if (activeSttKind === "browser" && recognition) {
                activeSttKind = null;
                try { recognition.stop(); } catch (err) {}
                recognition = null;
                hideListeningBanner();
                resetListeningUi();
                return;
            }
            if (activeSttKind === "offline") {
                finishOfflineWavRecording();
                return;
            }
            hideListeningBanner();
            resetListeningUi();
        }

        function toggleListening() {
            if (activeSttKind) {
                stopListening();
            } else {
                startListening();
            }
        }

        function syncMuteButton() {
            if (!voiceMuteBtn || !voiceMuteIcon) return;
            voiceMuteBtn.classList.toggle("muted", !prefs.autoSpeak);
            voiceMuteBtn.setAttribute("aria-pressed", String(prefs.autoSpeak));
            voiceMuteIcon.className = prefs.autoSpeak ? "fa-solid fa-volume-high" : "fa-solid fa-volume-xmark";
            voiceMuteBtn.title = prefs.autoSpeak
                ? "Voice responses enabled (click to mute)"
                : "Voice responses muted (click to unmute)";
            if (voiceAutoSpeakBtn) {
                voiceAutoSpeakBtn.classList.toggle("active", prefs.autoSpeak);
                voiceAutoSpeakBtn.setAttribute("aria-pressed", String(prefs.autoSpeak));
            }
        }

        function syncAutoSendButton() {
            if (!voiceAutoSendBtn) return;
            voiceAutoSendBtn.classList.toggle("active", prefs.autoSend);
            voiceAutoSendBtn.setAttribute("aria-pressed", String(prefs.autoSend));
            voiceAutoSendBtn.innerHTML = prefs.autoSend
                ? '<i class="fa-solid fa-bolt"></i><span>Auto-Send On</span>'
                : '<i class="fa-solid fa-paper-plane"></i><span>Review Before Send</span>';
        }

        function openVoiceMode() {
            if (!overlay) return;
            voiceModeOpen = true;
            overlay.hidden = false;
            if (voiceTranscriptInput && host.getComposerValue) {
                const draft = host.getComposerValue();
                if (draft && !voiceTranscriptInput.value) {
                    voiceTranscriptInput.value = draft;
                    if (voiceSendBtn) voiceSendBtn.disabled = !draft.trim();
                }
            }
            updateVisualizerLoop();
        }

        function closeVoiceMode() {
            if (!overlay) return;
            voiceModeOpen = false;
            overlay.hidden = true;
            if (activeSttKind) {
                stopListening();
            }
            updateVisualizerLoop();
        }

        async function loadBackendCapabilities() {
            if (window.location.protocol === "file:") return;
            try {
                const apiBase = (host.getApiBase ? host.getApiBase() : "").replace(/\/$/, "");
                const res = await fetch(`${apiBase}/api/voice/capabilities`, { credentials: "include" });
                if (!res.ok) return;
                const caps = await res.json();
                if (!caps || !Array.isArray(caps.languages) || !voiceLangSelect) return;

                voiceLangSelect.innerHTML = "";
                for (const lang of caps.languages) {
                    const opt = document.createElement("option");
                    opt.value = lang.code;
                    if (lang.supported) {
                        opt.textContent = `${lang.label} — Offline Voice Ready`;
                    } else {
                        opt.textContent = `${lang.label} — Offline pack not installed on Windows`;
                        opt.title = lang.reason || "Offline language pack not installed";
                    }
                    voiceLangSelect.appendChild(opt);
                }
                const hasSaved = caps.languages.some((l) => l.code === prefs.lang);
                voiceLangSelect.value = hasSaved ? prefs.lang : "en-US";

                if (voiceNameSelect && Array.isArray(caps.installedVoices)) {
                    voiceNameSelect.innerHTML = '<option value="">Default Local Voice</option>';
                    for (const v of caps.installedVoices) {
                        const opt = document.createElement("option");
                        opt.value = v.name;
                        const shortName = String(v.name || "").replace(/^Microsoft\s+/i, "").replace(/\s+Desktop$/i, "");
                        opt.textContent = `${shortName} (${v.culture})`;
                        voiceNameSelect.appendChild(opt);
                    }
                    const hasVoice = caps.installedVoices.some((v) => v.name === prefs.voiceName);
                    voiceNameSelect.value = hasVoice ? prefs.voiceName : "";
                }
            } catch (err) {}
        }

        // Bind DOM Events
        if (voiceBtn) {
            voiceBtn.addEventListener("click", () => {
                if (listeningBar && !listeningBar.hidden && listeningBar.classList.contains("is-error")) {
                    hideListeningBanner();
                }
                toggleListening();
            });
        }
        if (stopInlineMicBtn) {
            stopInlineMicBtn.addEventListener("click", () => {
                if (listeningBar && listeningBar.classList.contains("is-error")) {
                    hideListeningBanner();
                } else {
                    stopListening();
                }
            });
        }
        if (voiceMuteBtn) {
            voiceMuteBtn.addEventListener("click", () => {
                prefs.autoSpeak = !prefs.autoSpeak;
                savePrefs(prefs);
                syncMuteButton();
                if (!prefs.autoSpeak) stopSpeaking();
            });
        }
        if (voiceAutoSpeakBtn) {
            voiceAutoSpeakBtn.addEventListener("click", () => {
                prefs.autoSpeak = !prefs.autoSpeak;
                savePrefs(prefs);
                syncMuteButton();
                if (!prefs.autoSpeak) stopSpeaking();
            });
        }
        if (voiceAutoSendBtn) {
            voiceAutoSendBtn.addEventListener("click", () => {
                prefs.autoSend = !prefs.autoSend;
                savePrefs(prefs);
                syncAutoSendButton();
                setVisualState(voiceState);
            });
        }
        if (voiceLangSelect) {
            voiceLangSelect.value = prefs.lang;
            voiceLangSelect.addEventListener("change", () => {
                prefs.lang = voiceLangSelect.value || "en-US";
                savePrefs(prefs);
            });
        }
        if (voiceNameSelect) {
            voiceNameSelect.value = prefs.voiceName || "";
            voiceNameSelect.addEventListener("change", () => {
                prefs.voiceName = voiceNameSelect.value || "";
                savePrefs(prefs);
            });
        }
        if (voiceRateSelect) {
            voiceRateSelect.value = String(prefs.rate || 0);
            voiceRateSelect.addEventListener("change", () => {
                prefs.rate = Number(voiceRateSelect.value || 0);
                savePrefs(prefs);
            });
        }
        if (voiceSttModeSelect) {
            voiceSttModeSelect.value = prefs.sttMode;
            voiceSttModeSelect.addEventListener("change", () => {
                prefs.sttMode = voiceSttModeSelect.value || "auto";
                savePrefs(prefs);
            });
        }

        if (ttsPauseBtn) ttsPauseBtn.addEventListener("click", pauseOrResumeSpeech);
        if (ttsStopBtn) ttsStopBtn.addEventListener("click", stopSpeaking);
        if (voiceModePauseBtn) voiceModePauseBtn.addEventListener("click", pauseOrResumeSpeech);
        if (voiceModeStopBtn) voiceModeStopBtn.addEventListener("click", stopSpeaking);
        if (voiceModeReplayBtn) {
            voiceModeReplayBtn.addEventListener("click", () => {
                if (lastSpokenReply) speakText(lastSpokenReply, { isError: false });
            });
        }

        if (voiceModeBtn) voiceModeBtn.addEventListener("click", openVoiceMode);
        if (closeVoiceModeBtn) closeVoiceModeBtn.addEventListener("click", closeVoiceMode);
        if (voiceModeMicBtn) voiceModeMicBtn.addEventListener("click", toggleListening);

        if (voiceTranscriptInput) {
            voiceTranscriptInput.addEventListener("input", () => {
                const val = voiceTranscriptInput.value;
                if (voiceSendBtn) voiceSendBtn.disabled = !val.trim();
                if (host.setComposerValue) host.setComposerValue(val);
            });
            voiceTranscriptInput.addEventListener("keydown", (e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    if (voiceTranscriptInput.value.trim()) {
                        submitVoicePromptText(voiceTranscriptInput.value);
                    }
                }
            });
        }
        if (voiceTranscriptForm) {
            voiceTranscriptForm.addEventListener("submit", (e) => {
                e.preventDefault();
                if (voiceTranscriptInput && voiceTranscriptInput.value.trim()) {
                    submitVoicePromptText(voiceTranscriptInput.value);
                }
            });
        }

        window.addEventListener("keydown", (e) => {
            if (e.key === "Escape" && (isSpeaking || isPaused)) {
                stopSpeaking();
            }
        });

        window.addEventListener("beforeunload", () => {
            stopListening();
            stopSpeaking();
        });

        syncMuteButton();
        syncAutoSendButton();
        syncPlaybackButtons();
        loadBackendCapabilities();

        return {
            speakText,
            stopSpeaking,
            pauseOrResumeSpeech,
            stopListening,
            closeVoiceMode,
            isVoiceModeOpen: () => voiceModeOpen,
            setPreferredChatLang: (chatLang) => {
                const bcp = normalizeSpeechLang(chatLang, "en-US");
                if (chatLang === "auto") return;
                prefs.lang = bcp;
                savePrefs(prefs);
                if (voiceLangSelect && Array.from(voiceLangSelect.options).some((o) => o.value === bcp)) {
                    voiceLangSelect.value = bcp;
                }
            },
            setThinking: (busy) => {
                if (activeSttKind) return;
                if (busy) {
                    setVisualState("thinking", "EchoMind is thinking...");
                } else if (!isSpeaking && !isPaused) {
                    setVisualState("idle");
                }
            },
            onAssistantReply: (msg, meta = {}) => {
                if (!msg || msg.isError || !msg.content) return;
                const msgKey = `${msg.timestamp || ""}:${msg.content.slice(0, 40)}`;
                if (msgKey === lastSpokenMessageId) return;
                lastSpokenMessageId = msgKey;
                lastSpokenReply = msg.content;

                if (voiceReplyBox && voiceReplyText) {
                    voiceReplyText.textContent = cleanMarkdownForSpeech(msg.content) || msg.content;
                    voiceReplyBox.hidden = false;
                }

                if (prefs.autoSpeak) {
                    speakText(msg.content, { isError: false, langHint: meta.lang });
                } else if (!isSpeaking && !isPaused) {
                    setVisualState("idle");
                }
            },
            onAssistantError: (errMsg) => {
                // Strictly never speak errors aloud
                stopSpeaking();
                if (voiceModeOpen && voiceOrbHint && errMsg) {
                    voiceOrbHint.textContent = errMsg;
                }
                setVisualState("idle");
            },
            shutdown: () => {
                closeVoiceMode();
                stopListening();
                stopSpeaking();
            }
        };
    }

    window.EchoMindVoice = { init };
})();

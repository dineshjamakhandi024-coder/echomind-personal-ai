// =========================================================================
// EchoMind AI — Auth Star Universe, Shared Auth Utilities & Login Handler
// =========================================================================

document.addEventListener("DOMContentLoaded", () => {
    initStarUniverse();
    initLoginButterfly();
    window.EchoMindAuth.bindPasswordToggles();
    window.EchoMindAuth.bindPageTransitions();
    initLoginForm();
});

// -------------------------------------------------------------------------
// 1. Animated Deep-Space Star Universe (Multi-Depth Stars, Nebula & Motes)
// -------------------------------------------------------------------------
function initStarUniverse() {
    const canvas = document.getElementById("starUniverse");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let vw = 0;
    let vh = 0;
    let dpr = 1;
    let isMobile = window.innerWidth < 768;

    // Offscreen pre-rendered nebula backdrop to minimize per-frame GPU/CPU cost
    const nebCanvas = document.createElement("canvas");
    const nebCtx = nebCanvas.getContext("2d");

    function bakeNebula() {
        nebCanvas.width = Math.max(1, Math.floor(vw * 0.5));
        nebCanvas.height = Math.max(1, Math.floor(vh * 0.5));
        const nw = nebCanvas.width;
        const nh = nebCanvas.height;
        nebCtx.clearRect(0, 0, nw, nh);

        const clouds = [
            { x: nw * 0.22, y: nh * 0.28, r: nw * 0.42, c1: "rgba(79, 70, 229, 0.20)", c2: "rgba(34, 211, 238, 0.06)" },
            { x: nw * 0.78, y: nh * 0.72, r: nw * 0.46, c1: "rgba(147, 51, 234, 0.18)", c2: "rgba(59, 130, 246, 0.05)" },
            { x: nw * 0.55, y: nh * 0.20, r: nw * 0.34, c1: "rgba(14, 165, 233, 0.12)", c2: "rgba(124, 58, 237, 0.04)" }
        ];

        for (const cl of clouds) {
            const grad = nebCtx.createRadialGradient(cl.x, cl.y, 0, cl.x, cl.y, cl.r);
            grad.addColorStop(0, cl.c1);
            grad.addColorStop(0.48, cl.c2);
            grad.addColorStop(1, "rgba(0, 0, 0, 0)");
            nebCtx.fillStyle = grad;
            nebCtx.fillRect(0, 0, nw, nh);
        }
    }

    let stars = [];
    let motes = [];

    let seed = 202612;
    const rand = () => {
        seed = (seed * 16807) % 2147483647;
        return (seed - 1) / 2147483646;
    };

    function populateUniverse() {
        const starCount = isMobile ? 650 : 1600;
        const moteCount = isMobile ? 24 : 58;

        stars = new Array(starCount);
        for (let i = 0; i < starCount; i++) {
            const depth = 0.12 + rand() * 0.88; // 0.12 far -> 1.0 near
            const tintPick = rand();
            stars[i] = {
                x: rand(),
                y: rand(),
                depth,
                size: (0.45 + rand() * 1.15) * (0.45 + depth * 0.75),
                vx: (rand() - 0.5) * 0.0022 * depth,
                vy: -(0.0012 + rand() * 0.0028) * depth,
                phase: rand() * Math.PI * 2,
                twinkleSpeed: 0.9 + rand() * 2.1,
                alpha: 0.28 + depth * 0.65,
                rgb: tintPick < 0.62 ? "226, 236, 255" : tintPick < 0.84 ? "103, 232, 249" : "196, 181, 253"
            };
        }

        motes = new Array(moteCount);
        for (let i = 0; i < moteCount; i++) {
            const depth = 0.4 + rand() * 0.6;
            motes[i] = {
                x: rand(),
                y: rand(),
                depth,
                radius: 1.6 + rand() * 2.8,
                vx: (rand() - 0.5) * 0.008,
                vy: -(0.006 + rand() * 0.012),
                phase: rand() * Math.PI * 2,
                rgb: rand() > 0.45 ? "34, 211, 238" : "168, 85, 247"
            };
        }
    }

    function resize() {
        vw = window.innerWidth;
        vh = window.innerHeight;
        isMobile = vw < 768;
        dpr = Math.min(window.devicePixelRatio || 1, isMobile ? 1.5 : 2);
        canvas.width = Math.floor(vw * dpr);
        canvas.height = Math.floor(vh * dpr);
        bakeNebula();
        if (stars.length === 0 || (isMobile && stars.length > 800) || (!isMobile && stars.length < 1000)) {
            populateUniverse();
        }
    }

    resize();
    window.addEventListener("resize", resize);

    let mouseTargetX = 0;
    let mouseTargetY = 0;
    let mouseX = 0;
    let mouseY = 0;

    if (!prefersReducedMotion) {
        window.addEventListener(
            "mousemove",
            (e) => {
                mouseTargetX = (e.clientX / Math.max(1, vw) - 0.5) * 2;
                mouseTargetY = (e.clientY / Math.max(1, vh) - 0.5) * 2;
            },
            { passive: true }
        );
    }

    const startTime = performance.now();
    function render(now) {
        const t = prefersReducedMotion ? 0 : (now - startTime) * 0.001;
        mouseX += (mouseTargetX - mouseX) * 0.045;
        mouseY += (mouseTargetY - mouseY) * 0.045;

        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.clearRect(0, 0, vw, vh);

        // Draw baked cosmic nebula with gentle parallax
        ctx.drawImage(nebCanvas, -mouseX * 12 - 12, -mouseY * 10 - 10, vw + 24, vh + 20);

        // Draw multi-depth twinkling stars
        for (let i = 0; i < stars.length; i++) {
            const s = stars[i];
            const px = ((s.x + s.vx * t + 10) % 1) * vw - mouseX * 28 * s.depth;
            const py = ((s.y + s.vy * t + 10) % 1) * vh - mouseY * 20 * s.depth;

            const wrapX = (px + vw) % vw;
            const wrapY = (py + vh) % vh;
            const twinkle = 0.65 + 0.35 * Math.sin(t * s.twinkleSpeed + s.phase);
            const alpha = s.alpha * twinkle;

            ctx.fillStyle = `rgba(${s.rgb}, ${alpha})`;
            ctx.beginPath();
            ctx.arc(wrapX, wrapY, s.size, 0, Math.PI * 2);
            ctx.fill();
        }

        // Draw floating luminous particles
        ctx.save();
        ctx.globalCompositeOperation = "lighter";
        for (let i = 0; i < motes.length; i++) {
            const m = motes[i];
            const mx = (((m.x + m.vx * t + Math.sin(t * 0.5 + m.phase) * 0.015 + 10) % 1) * vw - mouseX * 36 * m.depth + vw) % vw;
            const my = (((m.y + m.vy * t + 10) % 1) * vh - mouseY * 26 * m.depth + vh) % vh;
            const pulse = 0.35 + 0.35 * Math.sin(t * 1.4 + m.phase);

            const grad = ctx.createRadialGradient(mx, my, 0, mx, my, m.radius * 3.2);
            grad.addColorStop(0, `rgba(${m.rgb}, ${pulse})`);
            grad.addColorStop(0.45, `rgba(${m.rgb}, ${pulse * 0.35})`);
            grad.addColorStop(1, "rgba(0, 0, 0, 0)");
            ctx.fillStyle = grad;
            ctx.beginPath();
            ctx.arc(mx, my, m.radius * 3.2, 0, Math.PI * 2);
            ctx.fill();
        }
        ctx.restore();

        if (!prefersReducedMotion) {
            requestAnimationFrame(render);
        }
    }

    requestAnimationFrame(render);
}

// -------------------------------------------------------------------------
// 2. Shared Auth Utilities (Validation, Toggles, Alerts & Real API Client)
// -------------------------------------------------------------------------
window.EchoMindAuth = {
    isValidEmail(email) {
        return /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(String(email || "").trim());
    },

    bindPasswordToggles() {
        document.querySelectorAll(".toggle-password").forEach((btn) => {
            btn.addEventListener("click", () => {
                const targetId = btn.getAttribute("data-target");
                const input = document.getElementById(targetId);
                if (!input) return;

                const isHidden = input.type === "password";
                input.type = isHidden ? "text" : "password";
                btn.setAttribute("aria-label", isHidden ? "Hide password" : "Show password");
                btn.setAttribute("aria-pressed", String(isHidden));

                const icon = btn.querySelector("i");
                if (icon) {
                    icon.classList.toggle("fa-eye", !isHidden);
                    icon.classList.toggle("fa-eye-slash", isHidden);
                }
            });
        });
    },

    bindPageTransitions() {
        if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
        document.querySelectorAll("a[data-transition]").forEach((link) => {
            link.addEventListener("click", (e) => {
                const href = link.getAttribute("href");
                if (!href || href.startsWith("#")) return;
                e.preventDefault();
                document.body.classList.add("leaving");
                setTimeout(() => {
                    window.location.href = href;
                }, 190);
            });
        });
    },

    showAlert(alertEl, message, type = "error") {
        if (!alertEl) return;
        const msgEl = alertEl.querySelector(".alert-text");
        const iconEl = alertEl.querySelector("i");
        if (msgEl) msgEl.textContent = message;
        if (iconEl) {
            iconEl.className = type === "info"
                ? "fa-solid fa-circle-info"
                : "fa-solid fa-circle-exclamation";
        }
        alertEl.className = `auth-alert ${type} show`;
    },

    clearAlert(alertEl) {
        if (!alertEl) return;
        alertEl.className = "auth-alert";
    },

    setFieldError(inputEl, message) {
        if (!inputEl) return;
        const group = inputEl.closest(".input-group");
        const wrap = inputEl.closest(".input-wrap");
        const err = group ? group.querySelector(".field-error") : null;
        if (wrap) wrap.classList.add("invalid");
        if (err) {
            err.textContent = message;
            err.classList.add("show");
        }
    },

    clearFieldError(inputEl) {
        if (!inputEl) return;
        const group = inputEl.closest(".input-group");
        const wrap = inputEl.closest(".input-wrap");
        const err = group ? group.querySelector(".field-error") : null;
        if (wrap) wrap.classList.remove("invalid");
        if (err) {
            err.textContent = "";
            err.classList.remove("show");
        }
    },

    setLoading(btn, isLoading, loadingText, idleText) {
        if (!btn) return;
        const label = btn.querySelector(".btn-label");
        btn.disabled = isLoading;
        btn.classList.toggle("loading", isLoading);
        if (label) label.textContent = isLoading ? loadingText : idleText;
    },

    async submitAuthRequest(endpoint, payload) {
        let configuredBase = window.ECHOMIND_API_BASE || "";
        if (!configuredBase) {
            try {
                const saved = JSON.parse(localStorage.getItem("echomind_chat_settings") || "null");
                if (saved && saved.mode !== "ollama" && typeof saved.apiBase === "string") {
                    configuredBase = saved.apiBase.trim();
                }
            } catch (e) {}
        }
        const apiBase = configuredBase.replace(/\/$/, "");
        const url = `${apiBase}${endpoint}`;

        if (window.location.protocol === "file:") {
            return {
                ok: false,
                message: `Authentication service is not connected yet. Serve the app with your backend API active at ${endpoint}.`
            };
        }

        try {
            const response = await fetch(url, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "Accept": "application/json"
                },
                credentials: "include",
                body: JSON.stringify(payload)
            });

            const contentType = response.headers.get("content-type") || "";
            if (!contentType.includes("application/json")) {
                return {
                    ok: false,
                    message: `Authentication backend endpoint (${endpoint}) is not connected or returned a non-JSON response (HTTP ${response.status}).`
                };
            }

            const data = await response.json();
            if (!response.ok || data.ok === false || data.success === false) {
                return {
                    ok: false,
                    message: data.error || data.message || `Request failed (HTTP ${response.status}).`
                };
            }

            return { ok: true, data };
        } catch (err) {
            return {
                ok: false,
                message: `Unable to reach authentication server at ${endpoint}. Please ensure the backend service is running.`
            };
        }
    }
};

// -------------------------------------------------------------------------
// 3. Login Form Logic
// -------------------------------------------------------------------------
function initLoginForm() {
    const form = document.getElementById("loginForm");
    if (!form) return;

    const auth = window.EchoMindAuth;
    const emailInput = document.getElementById("loginEmail");
    const passInput = document.getElementById("loginPassword");
    const rememberBox = document.getElementById("rememberMe");
    const submitBtn = document.getElementById("loginSubmitBtn");
    const alertBox = document.getElementById("authAlert");

    // Restore non-sensitive remembered email only (never store passwords)
    try {
        const savedEmail = localStorage.getItem("echomind_remember_email");
        if (savedEmail && emailInput) {
            emailInput.value = savedEmail;
            if (rememberBox) rememberBox.checked = true;
        }
    } catch (e) {
        // Ignore storage restrictions
    }

    // Check if redirected from registration or inactivity timeout
    const params = new URLSearchParams(window.location.search);
    if (params.get("registered") === "1") {
        auth.showAlert(alertBox, "Account created. Please sign in with your credentials.", "info");
    } else if (params.get("reason") === "timeout") {
        auth.showAlert(alertBox, "Signed out automatically due to prolonged inactivity to protect your privacy.", "info");
    }

    [emailInput, passInput].forEach((el) => {
        if (el) {
            el.addEventListener("input", () => {
                auth.clearFieldError(el);
                auth.clearAlert(alertBox);
            });
        }
    });

    form.addEventListener("submit", async (e) => {
        e.preventDefault();
        auth.clearAlert(alertBox);

        const email = (emailInput ? emailInput.value : "").trim();
        const password = passInput ? passInput.value : "";
        let valid = true;

        if (!auth.isValidEmail(email)) {
            auth.setFieldError(emailInput, "Please enter a valid email address.");
            valid = false;
        }
        if (!password) {
            auth.setFieldError(passInput, "Please enter your password.");
            valid = false;
        }
        if (!valid) return;

        auth.setLoading(submitBtn, true, "Signing in...", "Sign In");
        const result = await auth.submitAuthRequest("/api/auth/login", {
            email,
            password,
            rememberMe: Boolean(rememberBox && rememberBox.checked)
        });
        auth.setLoading(submitBtn, false, "Signing in...", "Sign In");

        if (!result.ok) {
            auth.showAlert(alertBox, result.message, "error");
            return;
        }

        try {
            if (rememberBox && rememberBox.checked) {
                localStorage.setItem("echomind_remember_email", email);
            } else {
                localStorage.removeItem("echomind_remember_email");
            }
        } catch (err) {
            // Ignore storage restrictions
        }

        const nextPage = params.get("next");
        const safeNext = (nextPage === "chat.html" || nextPage === "privacy.html") ? nextPage : null;
        const redirectTarget = safeNext || (result.data && result.data.redirectUrl) || "chat.html";
        if (typeof window.EchoMindLoginBurst === "function") {
            window.EchoMindLoginBurst(redirectTarget);
        } else {
            window.location.href = redirectTarget;
        }
    });
}

// -------------------------------------------------------------------------
// 4. Resting 3D Butterfly & Post-Auth Awakening Burst Sequence
// -------------------------------------------------------------------------
function initLoginButterfly() {
    const canvas = document.getElementById("butterflyOverlay");
    const veil = document.getElementById("transitionVeil");

    // Gently lift incoming veil when arriving from homepage butterfly flight
    let incomingFlight = false;
    try {
        const raw = sessionStorage.getItem("echomind_bf_transition");
        if (raw) {
            const state = JSON.parse(raw);
            if (state && state.phase === "to-login" && Date.now() - state.ts < 15000) {
                incomingFlight = true;
            }
            if (state && state.phase === "to-login") {
                sessionStorage.removeItem("echomind_bf_transition");
            }
        }
    } catch (e) {}

    if (veil && veil.classList.contains("active")) {
        requestAnimationFrame(() => {
            requestAnimationFrame(() => {
                veil.classList.remove("active");
            });
        });
    }

    if (!canvas) return;
    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const authCard = document.querySelector(".auth-card");

    const computePerchPixels = (vw, vh) => {
        if (authCard) {
            const r = authCard.getBoundingClientRect();
            const spaceRight = vw - r.right;
            if (spaceRight >= 115) {
                return {
                    x: Math.min(vw - 66, r.right + Math.min(76, spaceRight * 0.45)),
                    y: Math.max(96, r.top + 52)
                };
            }
            if (r.top >= 100) {
                return {
                    x: Math.min(vw - 62, r.right - 22),
                    y: Math.max(80, r.top - 10)
                };
            }
        }
        return { x: vw - 68, y: Math.max(82, vh * 0.14) };
    };

    const navigateToChat = (targetUrl) => {
        try {
            sessionStorage.setItem("echomind_bf_transition", JSON.stringify({ phase: "to-chat", ts: Date.now() }));
        } catch (e) {}
        window.location.href = targetUrl || "chat.html";
    };

    if (typeof THREE === "undefined" || !window.EchoMindButterfly) {
        initLoginButterfly2DFallback(canvas, veil, authCard, computePerchPixels, incomingFlight, prefersReducedMotion, navigateToChat);
        return;
    }

    let renderer;
    try {
        renderer = new THREE.WebGLRenderer({
            canvas,
            alpha: true,
            antialias: true,
            powerPreference: "high-performance"
        });
    } catch (err) {
        initLoginButterfly2DFallback(canvas, veil, authCard, computePerchPixels, incomingFlight, prefersReducedMotion, navigateToChat);
        return;
    }

    const BF = window.EchoMindButterfly;
    const CAM_Z = 10;
    const FOV_DEG = 42;
    let vw = window.innerWidth;
    let vh = Math.max(1, window.innerHeight);
    let isMobile = vw < 768;

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, isMobile ? 1.5 : 1.85));
    renderer.sortObjects = true;

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(FOV_DEG, vw / vh, 0.1, 100);
    camera.position.set(0, 0, CAM_Z);

    const bfRig = BF.createButterflyRig(scene);
    const {
        root: bfRoot,
        bodyPivot,
        antennaGroup,
        leftForePivot,
        rightForePivot,
        leftHindPivot,
        rightHindPivot,
        leftTipAnchor,
        rightTipAnchor,
        wingMats,
        auraSprite,
        cyanGlowTex,
        violetGlowTex,
        fadeBody
    } = bfRig;

    const shockwave = BF.createShockwaveRing(scene);

    // Lighting for resting glass & burst reflections
    const bfLight = new THREE.PointLight(0x8b5cf6, 3.2, 8, 1.4);
    scene.add(bfLight);
    const cyanRim = new THREE.DirectionalLight(0x38bdf8, 1.75);
    cyanRim.position.set(-3.0, 4.0, 4.0);
    scene.add(cyanRim);
    const violetRim = new THREE.DirectionalLight(0xc084fc, 1.35);
    violetRim.position.set(3.5, -2.0, 3.0);
    scene.add(violetRim);
    scene.add(new THREE.AmbientLight(0x1e293b, 1.25));

    const pixelToWorldAtZ = (px, py, zPlane) => {
        const dist = CAM_Z - zPlane;
        const visH = 2 * Math.tan((FOV_DEG * Math.PI) / 360) * dist;
        const visW = visH * (vw / vh);
        return new THREE.Vector3(
            (px / Math.max(1, vw) - 0.5) * visW,
            (0.5 - py / Math.max(1, vh)) * visH,
            zPlane
        );
    };

    const getRestScale = () => {
        const visH = 2 * Math.tan((FOV_DEG * Math.PI) / 360) * CAM_Z;
        const visW = visH * (vw / vh);
        return Math.min(visW, visH) * (isMobile ? 0.105 : 0.125);
    };

    let restScale = getRestScale();
    const perchPx = computePerchPixels(vw, vh);
    let perchWorld = pixelToWorldAtZ(perchPx.x, perchPx.y, 0.5);

    if (incomingFlight && !prefersReducedMotion) {
        bfRoot.position.set(0, 0.45, 5.4);
        bfRoot.scale.setScalar(restScale * 1.45);
    } else {
        bfRoot.position.copy(perchWorld);
        bfRoot.scale.setScalar(restScale);
    }

    // Subtle resting cyan-violet ambient motes
    const MOTE_COUNT = isMobile ? 22 : 44;
    const motePos = new Float32Array(MOTE_COUNT * 3);
    const moteCol = new Float32Array(MOTE_COUNT * 3);
    const moteMeta = [];
    for (let i = 0; i < MOTE_COUNT; i++) {
        moteMeta.push({
            life: i / MOTE_COUNT,
            speed: 0.24 + Math.random() * 0.25,
            vx: (Math.random() - 0.5) * 0.24,
            vy: 0.08 + Math.random() * 0.18,
            vz: (Math.random() - 0.5) * 0.14,
            ox: perchWorld.x,
            oy: perchWorld.y,
            oz: perchWorld.z,
            isCyan: Math.random() > 0.45
        });
    }
    const moteGeo = new THREE.BufferGeometry();
    moteGeo.setAttribute("position", new THREE.BufferAttribute(motePos, 3));
    moteGeo.setAttribute("color", new THREE.BufferAttribute(moteCol, 3));
    const motePoints = new THREE.Points(
        moteGeo,
        new THREE.PointsMaterial({
            map: violetGlowTex,
            size: 0.16,
            vertexColors: true,
            transparent: true,
            blending: THREE.AdditiveBlending,
            depthWrite: false,
            opacity: 0.85
        })
    );
    motePoints.renderOrder = 5;
    scene.add(motePoints);

    // Post-auth particle explosion system (dormant until HTTP 2xx auth success)
    const BURST_COUNT = isMobile ? 90 : 180;
    const burstPos = new Float32Array(BURST_COUNT * 3);
    const burstCol = new Float32Array(BURST_COUNT * 3);
    const burstMeta = [];
    for (let i = 0; i < BURST_COUNT; i++) {
        const theta = Math.random() * Math.PI * 2;
        const phi = Math.acos(2 * Math.random() - 1);
        const spd = 2.6 + Math.random() * 5.8;
        burstMeta.push({
            dx: Math.sin(phi) * Math.cos(theta) * spd,
            dy: Math.sin(phi) * Math.sin(theta) * spd,
            dz: Math.cos(phi) * spd * 0.45,
            isCyan: Math.random() > 0.42,
            swirl: (Math.random() - 0.5) * 2.2
        });
    }
    const burstGeo = new THREE.BufferGeometry();
    burstGeo.setAttribute("position", new THREE.BufferAttribute(burstPos, 3));
    burstGeo.setAttribute("color", new THREE.BufferAttribute(burstCol, 3));
    const burstPoints = new THREE.Points(
        burstGeo,
        new THREE.PointsMaterial({
            map: cyanGlowTex,
            size: 0.34,
            vertexColors: true,
            transparent: true,
            blending: THREE.AdditiveBlending,
            depthWrite: false,
            opacity: 0.95
        })
    );
    burstPoints.renderOrder = 11;
    burstPoints.visible = false;
    scene.add(burstPoints);

    const resize = () => {
        vw = window.innerWidth;
        vh = Math.max(1, window.innerHeight);
        isMobile = vw < 768;
        camera.aspect = vw / vh;
        camera.updateProjectionMatrix();
        renderer.setSize(vw, vh, false);
        restScale = getRestScale();
        const p = computePerchPixels(vw, vh);
        perchWorld = pixelToWorldAtZ(p.x, p.y, 0.5);
    };
    window.addEventListener("resize", resize);
    renderer.setSize(vw, vh, false);

    let mode = incomingFlight && !prefersReducedMotion ? "arriving" : "resting";
    let arriveStart = performance.now() * 0.001;
    let burstStart = 0;
    let burstOrigin = new THREE.Vector3();
    let burstRedirectTarget = "chat.html";
    let redirected = false;

    window.EchoMindLoginBurst = (redirectUrl) => {
        burstRedirectTarget = redirectUrl || "chat.html";
        if (prefersReducedMotion) {
            document.body.classList.add("butterfly-awakening");
            if (veil) veil.classList.add("active");
            setTimeout(() => navigateToChat(burstRedirectTarget), 240);
            return;
        }
        if (mode === "awakening") return;
        document.body.classList.add("butterfly-awakening");
        burstOrigin.copy(bfRoot.position);
        burstStart = performance.now() * 0.001;
        mode = "awakening";
    };

    const leftTipVec = new THREE.Vector3();
    const rightTipVec = new THREE.Vector3();
    let flapPhase = 0;
    let prevForeAngle = 0;
    let prevTime = 0;
    const startMs = performance.now();

    const animate = () => {
        const nowSec = performance.now() * 0.001;
        const t = prefersReducedMotion ? 0 : nowSec - startMs * 0.001;
        const dt = Math.min(0.05, Math.max(0.001, t - prevTime));
        prevTime = t;

        let energyCharge = 0;
        let bfOpacity = 1;
        let flapSpeed = 2.6 + Math.sin(t * 0.55) * 0.65;
        let foreAmp = 0.24;
        let foreBase = 0.42;
        let hindBase = 0.34;
        let targetScale = restScale;

        if (mode === "arriving") {
            const p = Math.min(1, (nowSec - arriveStart) / 0.55);
            const ease = 1 - Math.pow(1 - p, 3);
            bfRoot.position.x = perchWorld.x * ease + Math.sin(p * Math.PI) * 0.65;
            bfRoot.position.y = 0.45 * (1 - ease) + perchWorld.y * ease + Math.sin(p * Math.PI) * 0.35;
            bfRoot.position.z = 5.4 * (1 - ease) + perchWorld.z * ease;
            targetScale = restScale * (1.45 - 0.45 * ease);
            bfRoot.scale.setScalar(targetScale);
            flapSpeed = 10.5 - ease * 6.5;
            foreAmp = 0.58 - ease * 0.30;
            if (p >= 1) mode = "resting";
        } else if (mode === "awakening") {
            const elapsed = nowSec - burstStart;
            const total = 2.45;
            const p = Math.min(1, elapsed / total);

            if (p < 0.18) {
                // Phase 1: Awaken & brighten wings
                const k = p / 0.18;
                energyCharge = k * 0.55;
                flapSpeed = 4.0 + k * 9.0;
                foreBase = 0.42 - k * 0.24;
                foreAmp = 0.28 + k * 0.34;
                targetScale = restScale * (1.0 + k * 0.18);
            } else if (p < 0.52) {
                // Phase 2: Lift & glide to screen center growing larger
                const k = (p - 0.18) / 0.34;
                const ease = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
                bfRoot.position.x = burstOrigin.x * (1 - ease);
                bfRoot.position.y = burstOrigin.y * (1 - ease) + Math.sin(k * Math.PI) * 0.28;
                bfRoot.position.z = burstOrigin.z * (1 - ease) + 3.8 * ease;
                targetScale = restScale * (1.18 + 0.72 * ease);
                energyCharge = 0.55 + k * 0.30;
                flapSpeed = 12.5;
                foreBase = 0.22;
                foreAmp = 0.62;
            } else if (p < 0.70) {
                // Phase 3: Hover center, spread wings wide & build radiant energy
                const k = (p - 0.52) / 0.18;
                bfRoot.position.set(0, 0.04, 3.8 + k * 0.35);
                targetScale = restScale * (1.90 + k * 0.28);
                energyCharge = 0.85 + k * 0.15;
                flapSpeed = 16.0;
                foreBase = 0.14 * (1 - k * 0.65);
                hindBase = 0.12 * (1 - k * 0.65);
                foreAmp = 0.45 * (1 - k * 0.72);
                auraSprite.scale.set(1.65 + k * 1.4, 1.35 + k * 1.15, 1);
            } else {
                // Phase 4: Shockwave ring & radial particle explosion dissolve -> chat
                const k = (p - 0.70) / 0.30;
                bfRoot.position.set(0, 0.04, 4.15);
                targetScale = restScale * (2.18 + k * 0.35);
                energyCharge = 1.0;
                foreBase = 0.02;
                foreAmp = 0.06;
                bfOpacity = Math.max(0, 1 - k * 2.3);

                shockwave.mesh.visible = true;
                shockwave.mat.uniforms.uProgress.value = Math.min(1, k * 1.15);
                shockwave.mat.uniforms.uOpacity.value = Math.max(0, Math.sin(Math.min(1, k * 1.05) * Math.PI) * 0.95);

                burstPoints.visible = true;
                const bPos = burstGeo.attributes.position;
                const bCol = burstGeo.attributes.color;
                for (let i = 0; i < BURST_COUNT; i++) {
                    const bm = burstMeta[i];
                    const distT = k * 1.1;
                    const fade = Math.max(0, 1 - k * 0.85);
                    bPos.setXYZ(
                        i,
                        bfRoot.position.x + bm.dx * distT * 0.75 + Math.cos(bm.swirl + k * 4.0) * k * 0.25,
                        bfRoot.position.y + bm.dy * distT * 0.75 + Math.sin(bm.swirl + k * 4.0) * k * 0.25,
                        bfRoot.position.z + bm.dz * distT * 0.6
                    );
                    bCol.setXYZ(
                        i,
                        (bm.isCyan ? 0.22 : 0.88) * fade,
                        (bm.isCyan ? 0.90 : 0.36) * fade,
                        1.0 * fade
                    );
                }
                bPos.needsUpdate = true;
                bCol.needsUpdate = true;

                if (k >= 0.48 && veil) veil.classList.add("active");
                if (p >= 1 && !redirected) {
                    redirected = true;
                    navigateToChat(burstRedirectTarget);
                    return;
                }
            }
            bfRoot.scale.setScalar(targetScale);
        } else {
            // Resting gently beside the login card with subtle hover breathe
            const p = computePerchPixels(vw, vh);
            perchWorld = pixelToWorldAtZ(p.x, p.y, 0.5);
            bfRoot.position.x += (perchWorld.x - bfRoot.position.x) * 0.1;
            bfRoot.position.y += (perchWorld.y + Math.sin(t * 1.4) * 0.045 - bfRoot.position.y) * 0.1;
            bfRoot.position.z = 0.5;
            bfRoot.scale.setScalar(restScale);
        }

        flapPhase += dt * flapSpeed;
        const wave = Math.sin(flapPhase) + 0.14 * Math.sin(flapPhase * 2.0 - 0.5);
        const foreAngle = prefersReducedMotion ? 0.36 : foreBase + wave * foreAmp;
        const hindAngle = prefersReducedMotion ? 0.28 : hindBase + Math.sin(flapPhase - 0.25) * (foreAmp * 0.85);
        const angVel = (foreAngle - prevForeAngle) / dt;
        prevForeAngle = foreAngle;

        leftForePivot.rotation.y = foreAngle;
        rightForePivot.rotation.y = -foreAngle;
        leftHindPivot.rotation.y = hindAngle;
        rightHindPivot.rotation.y = -hindAngle;

        // Subtle posture + occasional delicate antennae twitch while resting
        const twitch = Math.pow(Math.max(0, Math.sin(t * 0.85)), 14) * Math.sin(t * 18.0) * 0.08;
        if (mode === "awakening") {
            bodyPivot.rotation.x += (-0.42 - bodyPivot.rotation.x) * 0.1;
            bodyPivot.rotation.z += (0 - bodyPivot.rotation.z) * 0.1;
            bodyPivot.rotation.y += (0 - bodyPivot.rotation.y) * 0.1;
        } else {
            bodyPivot.rotation.x = -0.62 - Math.sin(flapPhase) * 0.025;
            bodyPivot.rotation.z = -0.22 + Math.sin(t * 0.7) * 0.04;
            bodyPivot.rotation.y = -0.18 + Math.cos(t * 0.5) * 0.06;
        }
        antennaGroup.rotation.x = Math.sin(flapPhase - 0.3) * 0.045 + twitch;
        antennaGroup.rotation.z = twitch * 0.65;

        const flexVal = prefersReducedMotion ? 0 : Math.max(-0.14, Math.min(0.14, -angVel * 0.016));
        const velBlur = prefersReducedMotion ? 0 : Math.min(1.0, Math.abs(angVel) * 0.11);
        for (const wm of wingMats) {
            wm.uniforms.uTime.value = t;
            wm.uniforms.uFlex.value = flexVal;
            wm.uniforms.uVelBlur.value = velBlur;
            wm.uniforms.uEnergyCharge.value = energyCharge;
        }
        fadeBody(bfOpacity);

        bfLight.position.set(bfRoot.position.x, bfRoot.position.y - 0.08, bfRoot.position.z + 0.35);
        bfLight.intensity = (2.8 + energyCharge * 4.5 + Math.sin(t * 2.5) * 0.35) * bfOpacity;
        auraSprite.material.opacity = (0.52 + energyCharge * 0.45) * bfOpacity;

        // Ambient particles emitted near resting wings
        bfRoot.updateMatrixWorld(true);
        leftTipAnchor.getWorldPosition(leftTipVec);
        rightTipAnchor.getWorldPosition(rightTipVec);
        const mPos = moteGeo.attributes.position;
        const mCol = moteGeo.attributes.color;
        for (let i = 0; i < MOTE_COUNT; i++) {
            const m = moteMeta[i];
            m.life += dt * m.speed;
            if (m.life >= 1) {
                m.life = 0;
                const src = i % 2 === 0 ? leftTipVec : rightTipVec;
                m.ox = src.x + (Math.random() - 0.5) * 0.14;
                m.oy = src.y + (Math.random() - 0.5) * 0.12;
                m.oz = src.z + (Math.random() - 0.5) * 0.10;
            }
            const l = m.life;
            const fade = Math.sin(l * Math.PI) * bfOpacity;
            mPos.setXYZ(i, m.ox + m.vx * l, m.oy + m.vy * l, m.oz + m.vz * l);
            mCol.setXYZ(
                i,
                (m.isCyan ? 0.22 : 0.88) * fade,
                (m.isCyan ? 0.88 : 0.34) * fade,
                1.0 * fade
            );
        }
        mPos.needsUpdate = true;
        mCol.needsUpdate = true;

        renderer.render(scene, camera);
        if (!prefersReducedMotion || mode === "awakening") {
            requestAnimationFrame(animate);
        }
    };

    requestAnimationFrame(animate);
}

function initLoginButterfly2DFallback(canvas, veil, authCard, computePerchPixels, incomingFlight, prefersReducedMotion, navigateToChat) {
    const ctx = canvas.getContext("2d");
    if (!ctx) {
        window.EchoMindLoginBurst = (redirectUrl) => navigateToChat(redirectUrl);
        return;
    }

    const bfImg = new Image();
    let bfLoaded = false;
    bfImg.onload = () => { bfLoaded = true; };
    bfImg.src = "assets/butterfly-ref.png";

    let vw = 0, vh = 0, dpr = 1;
    const resize = () => {
        vw = window.innerWidth;
        vh = window.innerHeight;
        dpr = Math.min(window.devicePixelRatio || 1, 2);
        canvas.width = Math.floor(vw * dpr);
        canvas.height = Math.floor(vh * dpr);
    };
    resize();
    window.addEventListener("resize", resize);

    let burstActive = false;
    let burstStart = 0;
    let redirectTarget = "chat.html";
    let redirected = false;
    const particles = [];

    window.EchoMindLoginBurst = (target) => {
        redirectTarget = target || "chat.html";
        if (prefersReducedMotion) {
            document.body.classList.add("butterfly-awakening");
            if (veil) veil.classList.add("active");
            setTimeout(() => navigateToChat(redirectTarget), 240);
            return;
        }
        if (burstActive) return;
        document.body.classList.add("butterfly-awakening");
        burstActive = true;
        burstStart = performance.now();
        for (let i = 0; i < 90; i++) {
            const ang = (i / 90) * Math.PI * 2 + Math.random() * 0.2;
            const spd = 120 + Math.random() * 280;
            particles.push({ ang, spd, isCyan: i % 2 === 0 });
        }
    };

    const start = performance.now();
    const draw = (now) => {
        const t = prefersReducedMotion ? 0 : (now - start) * 0.001;
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.clearRect(0, 0, vw, vh);

        const perch = computePerchPixels(vw, vh);
        let bx = perch.x;
        let by = perch.y + Math.sin(t * 1.4) * 5;
        let bW = Math.min(vw, vh) * 0.16;
        let bH = bW * (682 / 1024);
        let alpha = 1;
        let flapSpeed = 2.6;

        if (burstActive) {
            const p = Math.min(1, (now - burstStart) / 2100);
            if (p < 0.6) {
                const k = p / 0.6;
                const ease = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
                bx = perch.x + (vw * 0.5 - perch.x) * ease;
                by = perch.y + (vh * 0.48 - perch.y) * ease;
                const grow = 1 + ease * 1.4;
                bW *= grow;
                bH *= grow;
                flapSpeed = 12.0;
            } else {
                const k = (p - 0.6) / 0.4;
                bx = vw * 0.5;
                by = vh * 0.48;
                bW *= 2.4;
                bH *= 2.4;
                alpha = Math.max(0, 1 - k * 2.1);

                ctx.strokeStyle = `rgba(103, 232, 249, ${Math.max(0, (1 - k) * 0.7)})`;
                ctx.lineWidth = 4;
                ctx.beginPath();
                ctx.arc(bx, by, k * Math.max(vw, vh) * 0.48, 0, Math.PI * 2);
                ctx.stroke();

                for (const pt of particles) {
                    const dist = k * pt.spd * 1.6;
                    const pFade = Math.max(0, 1 - k);
                    ctx.fillStyle = pt.isCyan ? `rgba(34,211,238,${pFade})` : `rgba(192,132,252,${pFade})`;
                    ctx.beginPath();
                    ctx.arc(bx + Math.cos(pt.ang) * dist, by + Math.sin(pt.ang) * dist, 3.2, 0, Math.PI * 2);
                    ctx.fill();
                }

                if (k >= 0.48 && veil) veil.classList.add("active");
                if (p >= 1 && !redirected) {
                    redirected = true;
                    navigateToChat(redirectTarget);
                    return;
                }
            }
        }

        if (bfLoaded && alpha > 0.01) {
            const squash = 0.78 + 0.22 * Math.cos(t * flapSpeed);
            ctx.save();
            ctx.globalAlpha = alpha;
            ctx.translate(bx, by);
            ctx.rotate(-0.14);
            ctx.scale(squash, 1);
            ctx.drawImage(bfImg, -bW / 2, -bH / 2, bW, bH);
            ctx.restore();
        }

        if (!prefersReducedMotion || burstActive) {
            requestAnimationFrame(draw);
        }
    };
    requestAnimationFrame(draw);
}

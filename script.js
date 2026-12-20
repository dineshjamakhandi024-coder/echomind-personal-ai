// =========================================================================
// EchoMind AI — WebGL2 3D Cosmic Engine, Ray-Marched 3D Effects & 3D Glass UI
// =========================================================================

document.addEventListener("DOMContentLoaded", () => {
    initNavigationAndModal();
    initExploreInteractions();
    init3DCardEffects();
    if (document.getElementById("cosmicCanvas")) {
        if (typeof THREE !== "undefined" && window.EchoMindButterfly) {
            initHomeThreeScene();
        } else {
            initHomeCanvas2DFallback();
        }
    }
    initExploreWebGLScene();
});

const HAND_UV = [
    [0.704, 0.560], [0.701, 0.515], [0.702, 0.468], [0.706, 0.453],
    [0.713, 0.454], [0.718, 0.474], [0.722, 0.515], [0.726, 0.555],
    [0.733, 0.530], [0.745, 0.502], [0.753, 0.491], [0.761, 0.493],
    [0.762, 0.512], [0.752, 0.538], [0.763, 0.515], [0.774, 0.479],
    [0.781, 0.474], [0.786, 0.483], [0.780, 0.515], [0.771, 0.542],
    [0.783, 0.525], [0.793, 0.514], [0.800, 0.520], [0.799, 0.543],
    [0.790, 0.575], [0.800, 0.565], [0.811, 0.567], [0.812, 0.585],
    [0.806, 0.618], [0.822, 0.640], [0.848, 0.675], [0.875, 0.718],
    [0.903, 0.758], [0.945, 0.838], [1.000, 0.945], [1.000, 1.000],
    [0.880, 1.000], [0.838, 0.895], [0.812, 0.830], [0.795, 0.780],
    [0.760, 0.735], [0.732, 0.680], [0.712, 0.625], [0.704, 0.580]
];

// -------------------------------------------------------------------------
// 1. Mobile Menu & Demo Modal
// -------------------------------------------------------------------------
function initNavigationAndModal() {
    const menuToggle = document.getElementById("menuToggle");
    const navLinks = document.querySelector(".nav-links");

    if (menuToggle && navLinks) {
        menuToggle.addEventListener("click", () => {
            const isOpen = navLinks.classList.toggle("open");
            menuToggle.setAttribute("aria-expanded", String(isOpen));
            const icon = menuToggle.querySelector("i");
            if (icon) {
                icon.classList.toggle("fa-bars", !isOpen);
                icon.classList.toggle("fa-xmark", isOpen);
            }
        });

        navLinks.querySelectorAll("a").forEach((link) => {
            link.addEventListener("click", () => {
                navLinks.classList.remove("open");
                menuToggle.setAttribute("aria-expanded", "false");
                const icon = menuToggle.querySelector("i");
                if (icon) {
                    icon.classList.remove("fa-xmark");
                    icon.classList.add("fa-bars");
                }
            });
        });
    }

    const demoButton = document.getElementById("demoButton");
    const demoModal = document.getElementById("demoModal");
    const closeModal = document.getElementById("closeModal");

    if (demoButton && demoModal) {
        const closeDemoModal = () => demoModal.classList.remove("show");

        demoButton.addEventListener("click", () => demoModal.classList.add("show"));
        if (closeModal) closeModal.addEventListener("click", closeDemoModal);

        demoModal.addEventListener("click", (event) => {
            if (event.target === demoModal) closeDemoModal();
        });

        document.addEventListener("keydown", (event) => {
            if (event.key === "Escape" && demoModal.classList.contains("show")) {
                closeDemoModal();
            }
        });
    }
}

// -------------------------------------------------------------------------
// 2. Explore Page Scroll Reveal & Active Navigation
// -------------------------------------------------------------------------
function initExploreInteractions() {
    const revealEls = document.querySelectorAll(".reveal");
    if (revealEls.length > 0) {
        if ("IntersectionObserver" in window) {
            const observer = new IntersectionObserver(
                (entries) => {
                    entries.forEach((entry) => {
                        if (entry.isIntersecting) {
                            entry.target.classList.add("visible");
                            observer.unobserve(entry.target);
                        }
                    });
                },
                { threshold: 0.1, rootMargin: "0px 0px -25px 0px" }
            );
            revealEls.forEach((el) => observer.observe(el));
        } else {
            revealEls.forEach((el) => el.classList.add("visible"));
        }
    }

    if (!document.body.classList.contains("explore-page")) return;

    const sections = document.querySelectorAll("section[id]");
    const sectionLinks = document.querySelectorAll('.nav-links a[href^="#"]');
    if (sections.length === 0 || sectionLinks.length === 0) return;

    const updateActiveSection = () => {
        const scrollPos = window.scrollY + 180;
        let currentId = sections[0].id;
        sections.forEach((sec) => {
            if (scrollPos >= sec.offsetTop) currentId = sec.id;
        });

        sectionLinks.forEach((link) => {
            link.classList.toggle("active", link.getAttribute("href") === `#${currentId}`);
        });
    };

    window.addEventListener("scroll", updateActiveSection, { passive: true });
    updateActiveSection();
}

// -------------------------------------------------------------------------
// 3. Interactive 3D Glass Card Tilt & Cursor Specular Sheen
// -------------------------------------------------------------------------
function init3DCardEffects() {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    if (window.matchMedia("(hover: none)").matches) return;

    const cards = document.querySelectorAll(".info-card, .pillar-card, .feature-card, .step-card, .cta-box");
    cards.forEach((card) => {
        const maxTilt = card.classList.contains("cta-box") ? 3.5 : 8.5;

        card.addEventListener("mousemove", (e) => {
            const rect = card.getBoundingClientRect();
            const px = (e.clientX - rect.left) / Math.max(1, rect.width);
            const py = (e.clientY - rect.top) / Math.max(1, rect.height);
            const rx = (0.5 - py) * maxTilt * 2;
            const ry = (px - 0.5) * maxTilt * 2;

            card.style.setProperty("--mx", `${(px * 100).toFixed(1)}%`);
            card.style.setProperty("--my", `${(py * 100).toFixed(1)}%`);
            card.style.setProperty("--glare", "1");
            card.style.transform = `perspective(1000px) rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg) translateY(-4px) scale3d(1.015, 1.015, 1.015)`;
        });

        card.addEventListener("mouseleave", () => {
            card.style.setProperty("--glare", "0");
            card.style.transform = "";
        });
    });
}

// -------------------------------------------------------------------------
// 4. Shared WebGL2 Helpers & 3D Volumetric Ring Builder
// -------------------------------------------------------------------------
function compileShader(gl, type, source) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
        console.warn("WebGL2 shader compile error:", gl.getShaderInfoLog(shader));
        gl.deleteShader(shader);
        return null;
    }
    return shader;
}

function createProgram(gl, vsSrc, fsSrc) {
    const vs = compileShader(gl, gl.VERTEX_SHADER, vsSrc);
    const fs = compileShader(gl, gl.FRAGMENT_SHADER, fsSrc);
    if (!vs || !fs) return null;
    const prog = gl.createProgram();
    gl.attachShader(prog, vs);
    gl.attachShader(prog, fs);
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
        console.warn("WebGL2 program link error:", gl.getProgramInfoLog(prog));
        gl.deleteProgram(prog);
        return null;
    }
    return prog;
}

function rotate3DPoint(x, y, z, rx, ry, rz) {
    const cx = Math.cos(rx), sx = Math.sin(rx);
    const y1 = y * cx - z * sx;
    const z1 = y * sx + z * cx;

    const cy = Math.cos(ry), sy = Math.sin(ry);
    const x2 = x * cy + z1 * sy;
    const z2 = -x * sy + z1 * cy;

    const cz = Math.cos(rz), sz = Math.sin(rz);
    const x3 = x2 * cz - y1 * sz;
    const y3 = x2 * sz + y1 * cz;

    return [x3, y3, z2];
}

// Extrudes a smooth 3D ellipse into a glowing volumetric quad-strip in clip space
function buildVolumetricRingMesh(opts) {
    const {
        centerPx, // [cx, cy] in screen pixels
        vw,
        vh,
        radiusPx,
        ellipseRatio = 0.64,
        halfWidthPx,
        rx,
        ry,
        rz,
        fovPx,
        segments = 140,
        bgTransform = null // [ox, oy, rw, rh] for Home.png hand mask UV
    } = opts;

    const stride = 7; // clipX, clipY, side(-1..1), angle(0..2PI), depth(-1..1), bgU, bgV
    const out = new Float32Array((segments + 1) * 2 * stride);

    const pts = new Array(segments + 1);
    for (let i = 0; i <= segments; i++) {
        const angle = (i / segments) * Math.PI * 2;
        const lx = Math.cos(angle) * radiusPx;
        const ly = Math.sin(angle) * radiusPx * ellipseRatio;
        const [x3, y3, z3] = rotate3DPoint(lx, ly, 0, rx, ry, rz);
        const pf = fovPx / Math.max(40, fovPx - z3);
        const sx = centerPx[0] + x3 * pf;
        const sy = centerPx[1] + y3 * pf;
        pts[i] = { sx, sy, z: z3 / Math.max(1, radiusPx), pf, angle };
    }

    let ptr = 0;
    for (let i = 0; i <= segments; i++) {
        const prev = pts[i === 0 ? segments - 1 : i - 1];
        const curr = pts[i];
        const next = pts[i === segments ? 1 : i + 1];

        let tx = next.sx - prev.sx;
        let ty = next.sy - prev.sy;
        const tLen = Math.hypot(tx, ty) || 1;
        tx /= tLen;
        ty /= tLen;

        // Normal perpendicular to ring tangent in pixels
        const nx = -ty;
        const ny = tx;
        const w = halfWidthPx * (0.72 + 0.35 * curr.pf);

        for (let s = -1; s <= 1; s += 2) {
            const px = curr.sx + nx * w * s;
            const py = curr.sy + ny * w * s;
            const clipX = (px / vw) * 2 - 1;
            const clipY = 1 - (py / vh) * 2;

            let bgU = 0.5;
            let bgV = 0.5;
            if (bgTransform) {
                bgU = (px - bgTransform[0]) / bgTransform[2];
                bgV = (py - bgTransform[1]) / bgTransform[3];
            }

            out[ptr++] = clipX;
            out[ptr++] = clipY;
            out[ptr++] = s;
            out[ptr++] = curr.angle;
            out[ptr++] = curr.z;
            out[ptr++] = bgU;
            out[ptr++] = bgV;
        }
    }

    return out;
}

// Rasterizes verified robotic hand contour into an anti-aliased mask canvas
function createHandMaskCanvas() {
    const w = 512;
    const h = 288;
    const c = document.createElement("canvas");
    c.width = w;
    c.height = h;
    const mctx = c.getContext("2d");

    mctx.fillStyle = "#000000";
    mctx.fillRect(0, 0, w, h);

    if ("filter" in mctx) {
        mctx.filter = "blur(1.2px)";
    }
    mctx.fillStyle = "#ffffff";
    mctx.beginPath();
    mctx.moveTo(HAND_UV[0][0] * w, HAND_UV[0][1] * h);
    for (let i = 1; i < HAND_UV.length; i++) {
        mctx.lineTo(HAND_UV[i][0] * w, HAND_UV[i][1] * h);
    }
    mctx.closePath();
    mctx.fill();
    return c;
}

// -------------------------------------------------------------------------
// 4B. Home Page — EchoMind AI Realistic 3D Butterfly Interaction
//     Chrome Robotic Hand + Procedural 3D Glass/Light Butterfly + Flight
// -------------------------------------------------------------------------
function initHomeThreeScene() {
    const canvas = document.getElementById("cosmicCanvas");
    if (!canvas) return;

    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const isMobile = window.innerWidth < 768;
    const IMG_ASPECT = 16 / 9;
    const FOV_DEG = 42;
    const CAM_Z = 10;

    let renderer;
    try {
        renderer = new THREE.WebGLRenderer({
            canvas,
            alpha: true,
            antialias: true,
            powerPreference: "high-performance"
        });
    } catch (e) {
        initHomeCanvas2DFallback();
        return;
    }

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, isMobile ? 1.5 : 1.85));
    renderer.sortObjects = true;

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(FOV_DEG, window.innerWidth / Math.max(1, window.innerHeight), 0.1, 100);
    camera.position.set(0, 0, CAM_Z);

    let vw = window.innerWidth;
    let vh = Math.max(1, window.innerHeight);
    let planeW = 16;
    let planeH = 9;

    const computePlaneSize = () => {
        vw = window.innerWidth;
        vh = Math.max(1, window.innerHeight);
        const visH = 2 * Math.tan((FOV_DEG * Math.PI) / 360) * CAM_Z;
        const visW = visH * (vw / vh);
        if (vw / vh >= IMG_ASPECT) {
            planeW = visW * 1.05;
            planeH = planeW / IMG_ASPECT;
        } else {
            planeH = visH * 1.05;
            planeW = planeH * IMG_ASPECT;
        }
    };
    computePlaneSize();
    const initPlaneW = planeW;
    const initPlaneH = planeH;

    const uvToWorld = (u, v) => [(u - 0.5) * planeW, (0.5 - v) * planeH];

    const BF = window.EchoMindButterfly;

    // Load preserved dark nebula background & unchanged chrome robotic hand textures
    const nebulaTex = BF.loadSafeTexture(
        "assets/nebula.jpg",
        { wrapS: THREE.MirroredRepeatWrapping, wrapT: THREE.MirroredRepeatWrapping },
        () => {
            nebBackMat.uniforms.uHasTex.value = 1.0;
            nebMidMat.uniforms.uHasTex.value = 1.0;
            const cssBg = document.querySelector(".background");
            if (cssBg) cssBg.classList.add("webgl-active");
        }
    );

    const handTex = BF.loadSafeTexture("assets/chrome-hand.png", {}, () => {
        handMat.uniforms.uHasTex.value = 1.0;
    });

    // ----- Layer 0: Subtle Dark Cosmic Nebula Depth Backdrop -----
    function makeNebulaLayer(opacity, speedX, speedY, flipX) {
        return new THREE.ShaderMaterial({
            uniforms: {
                uTex: { value: nebulaTex },
                uHasTex: { value: 0.0 },
                uTime: { value: 0.0 },
                uOpacity: { value: opacity },
                uSpeed: { value: new THREE.Vector2(speedX, speedY) },
                uFlipX: { value: flipX ? 1.0 : 0.0 }
            },
            transparent: true,
            depthWrite: false,
            depthTest: false,
            blending: flipX ? THREE.AdditiveBlending : THREE.NormalBlending,
            vertexShader: `
            varying vec2 vUv;
            void main() {
                vUv = uv;
                gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
            }`,
            fragmentShader: `
            precision highp float;
            varying vec2 vUv;
            uniform sampler2D uTex;
            uniform float uHasTex;
            uniform float uTime;
            uniform float uOpacity;
            uniform vec2 uSpeed;
            uniform float uFlipX;

            void main() {
                if (uHasTex < 0.5) discard;
                vec2 uv = vUv;
                if (uFlipX > 0.5) uv.x = 1.0 - uv.x;
                vec2 drift = uv + uSpeed * uTime + vec2(sin(uv.y * 4.5 + uTime * 0.16) * 0.01, cos(uv.x * 3.8 - uTime * 0.14) * 0.01);
                vec3 col = texture2D(uTex, drift).rgb;
                float leftReadability = mix(0.40, 0.92, smoothstep(0.10, 0.65, vUv.x));
                gl_FragColor = vec4(col * leftReadability, uOpacity);
            }`
        });
    }

    const nebBackMat = makeNebulaLayer(1.0, 0.005, -0.003, false);
    const nebBackPlane = new THREE.Mesh(new THREE.PlaneGeometry(planeW * 1.45, planeH * 1.45), nebBackMat);
    nebBackPlane.position.set(0, 0, -4.0);
    nebBackPlane.renderOrder = 0;
    scene.add(nebBackPlane);

    const nebMidMat = makeNebulaLayer(0.24, -0.009, 0.004, true);
    const nebMidPlane = new THREE.Mesh(new THREE.PlaneGeometry(planeW * 1.3, planeH * 1.3), nebMidMat);
    nebMidPlane.position.set(0.25, 0, -2.0);
    nebMidPlane.renderOrder = 0;
    scene.add(nebMidPlane);

    // ----- Layer 1: Original Chrome Robotic Hand (Unchanged, Reactive Light Reflection) -----
    const HAND_ASPECT = 1024 / 865;
    const HAND_U = 0.785;
    const HAND_V = 0.675;
    const handH = planeH * 0.72;
    const handW = handH * HAND_ASPECT;

    const handMat = new THREE.ShaderMaterial({
        uniforms: {
            uTex: { value: handTex },
            uHasTex: { value: 0.0 },
            uTime: { value: 0.0 },
            uBfUv: { value: new THREE.Vector2(0.35, 0.85) },
            uProximity: { value: 0.5 }
        },
        transparent: true,
        depthWrite: true,
        depthTest: true,
        vertexShader: `
        varying vec2 vUv;
        void main() {
            vUv = uv;
            gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }`,
        fragmentShader: `
        precision highp float;
        varying vec2 vUv;
        uniform sampler2D uTex;
        uniform float uHasTex;
        uniform float uTime;
        uniform vec2 uBfUv;
        uniform float uProximity;

        void main() {
            if (uHasTex < 0.5) discard;
            vec4 tex = texture2D(uTex, vUv);
            if (tex.a < 0.06) discard;

            // Preserve original chrome robotic hand pixel colors cleanly; add gentle fingertip proximity glow
            vec3 col = tex.rgb;
            float distToBf = length((vUv - uBfUv) * vec2(1.18, 1.0));
            float tipSpot = exp(-distToBf * 3.6);
            float fingerZone = smoothstep(0.48, 0.88, vUv.y) * smoothstep(0.76, 0.08, vUv.x);
            float luma = max(col.r, max(col.g, col.b));

            // Soft blue-purple reflection on chrome fingertips & palm reacting to butterfly proximity
            float glowBoost = (0.14 + 0.34 * uProximity) * tipSpot * (0.45 + 0.85 * fingerZone) * (0.35 + 0.65 * luma);
            vec3 bfLight = mix(vec3(0.14, 0.82, 1.0), vec3(0.76, 0.28, 0.98), 0.5 + 0.5 * sin(uTime * 1.8 + vUv.x * 4.0));
            col += bfLight * glowBoost;

            // Subtle ambient rim along upper edge of fingers
            col += vec3(0.18, 0.45, 0.98) * fingerZone * (0.04 + 0.08 * uProximity);

            gl_FragColor = vec4(col, tex.a);
        }`
    });

    const handMesh = new THREE.Mesh(new THREE.PlaneGeometry(handW, handH), handMat);
    const [initHandX, initHandY] = uvToWorld(HAND_U, HAND_V);
    handMesh.position.set(initHandX, initHandY, 0.0);
    handMesh.renderOrder = 1;
    scene.add(handMesh);

    // ----- Layer 2: Shared 3D Glass Butterfly Rig (Separate Animated Wings, Body & Antennae) -----
    const bfRig = BF.createButterflyRig(scene);
    const {
        root: butterflyRoot,
        bodyPivot: butterflyBodyPivot,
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
        violetGlowTex
    } = bfRig;

    let butterflyScale = Math.min(planeW, planeH) * 0.215;
    const [initBfX, initBfY] = uvToWorld(0.735, 0.365);
    butterflyRoot.position.set(initBfX, initBfY, 0.52);
    butterflyRoot.scale.setScalar(butterflyScale);

    // ----- Layer 3: Scene 3D Lighting (Blue & Violet Rim + Butterfly Proximity Light) -----
    const butterflyLight = new THREE.PointLight(0x8b5cf6, 4.5, 10, 1.4);
    butterflyLight.position.set(initBfX, initBfY, 0.85);
    scene.add(butterflyLight);

    const cyanRimLight = new THREE.DirectionalLight(0x38bdf8, 1.85);
    cyanRimLight.position.set(-3.5, 4.0, 3.5);
    scene.add(cyanRimLight);

    const violetRimLight = new THREE.DirectionalLight(0xc084fc, 1.45);
    violetRimLight.position.set(3.5, -2.0, 2.5);
    scene.add(violetRimLight);

    scene.add(new THREE.AmbientLight(0x1e293b, 1.25));

    // ----- Layer 4: Luminous Wing Dust + Hand-to-Butterfly Energy Stream + Cosmic Stars -----
    const WING_DUST_COUNT = isMobile ? 48 : 110;
    const dustPos = new Float32Array(WING_DUST_COUNT * 3);
    const dustColors = new Float32Array(WING_DUST_COUNT * 3);
    const dustMeta = [];
    for (let i = 0; i < WING_DUST_COUNT; i++) {
        dustMeta.push({
            life: i / WING_DUST_COUNT,
            speed: 0.35 + Math.random() * 0.35,
            vx: (Math.random() - 0.5) * 0.25,
            vy: -(0.12 + Math.random() * 0.22),
            vz: (Math.random() - 0.5) * 0.18,
            ox: 0,
            oy: 0,
            oz: 0,
            isCyan: Math.random() > 0.45
        });
        dustPos[i * 3 + 0] = initBfX;
        dustPos[i * 3 + 1] = initBfY;
        dustPos[i * 3 + 2] = 0.45;
    }
    const dustGeo = new THREE.BufferGeometry();
    dustGeo.setAttribute("position", new THREE.BufferAttribute(dustPos, 3));
    dustGeo.setAttribute("color", new THREE.BufferAttribute(dustColors, 3));
    const dustPoints = new THREE.Points(
        dustGeo,
        new THREE.PointsMaterial({
            map: violetGlowTex,
            size: planeW * 0.011,
            vertexColors: true,
            transparent: true,
            blending: THREE.AdditiveBlending,
            depthWrite: false,
            opacity: 0.9
        })
    );
    dustPoints.renderOrder = 5;
    scene.add(dustPoints);

    // Energy particles travelling from chrome fingertips/palm toward hovering butterfly
    const STREAM_COUNT = isMobile ? 24 : 56;
    const streamPos = new Float32Array(STREAM_COUNT * 3);
    const streamColors = new Float32Array(STREAM_COUNT * 3);
    const streamMeta = [];
    for (let i = 0; i < STREAM_COUNT; i++) {
        streamMeta.push({
            uStart: 0.64 + Math.random() * 0.16,
            vStart: 0.44 + Math.random() * 0.16,
            life: Math.random(),
            speed: 0.22 + Math.random() * 0.22,
            swirlPhase: Math.random() * Math.PI * 2,
            isCyan: Math.random() > 0.4
        });
    }
    const streamGeo = new THREE.BufferGeometry();
    streamGeo.setAttribute("position", new THREE.BufferAttribute(streamPos, 3));
    streamGeo.setAttribute("color", new THREE.BufferAttribute(streamColors, 3));
    const streamPoints = new THREE.Points(
        streamGeo,
        new THREE.PointsMaterial({
            map: cyanGlowTex,
            size: planeW * 0.010,
            vertexColors: true,
            transparent: true,
            blending: THREE.AdditiveBlending,
            depthWrite: false,
            opacity: 0.85
        })
    );
    streamPoints.renderOrder = 5;
    scene.add(streamPoints);

    // Subtle deep-space background stars
    const STAR_COUNT = isMobile ? 160 : 340;
    const starPos = new Float32Array(STAR_COUNT * 3);
    const starColors = new Float32Array(STAR_COUNT * 3);
    let sSeed = 9091;
    const sRand = () => {
        sSeed = (sSeed * 16807) % 2147483647;
        return (sSeed - 1) / 2147483646;
    };
    for (let i = 0; i < STAR_COUNT; i++) {
        const sx = (sRand() - 0.5) * planeW * 1.25;
        const sy = (sRand() - 0.5) * planeH * 1.25;
        const sz = (sRand() - 0.5) * 4.5 - 1.2;
        starPos[i * 3 + 0] = sx;
        starPos[i * 3 + 1] = sy;
        starPos[i * 3 + 2] = sz;
        const sideFade = sx < -planeW * 0.05 ? 0.28 : 0.78;
        const isCyan = sRand() > 0.45;
        starColors[i * 3 + 0] = (isCyan ? 0.45 : 0.80) * sideFade;
        starColors[i * 3 + 1] = (isCyan ? 0.88 : 0.58) * sideFade;
        starColors[i * 3 + 2] = 1.0 * sideFade;
    }
    const starGeo = new THREE.BufferGeometry();
    starGeo.setAttribute("position", new THREE.BufferAttribute(starPos, 3));
    starGeo.setAttribute("color", new THREE.BufferAttribute(starColors, 3));
    const starPoints = new THREE.Points(
        starGeo,
        new THREE.PointsMaterial({
            map: cyanGlowTex,
            size: planeW * 0.006,
            vertexColors: true,
            transparent: true,
            blending: THREE.AdditiveBlending,
            depthWrite: false,
            opacity: 0.7
        })
    );
    starPoints.renderOrder = 0;
    scene.add(starPoints);

    // Resize handling
    const handleResize = () => {
        computePlaneSize();
        camera.aspect = vw / vh;
        camera.updateProjectionMatrix();
        renderer.setSize(vw, vh, false);

        const wScale = planeW / initPlaneW;
        const hScale = planeH / initPlaneH;

        nebBackPlane.scale.set(wScale, hScale, 1);
        nebMidPlane.scale.set(wScale, hScale, 1);

        const [hx, hy] = uvToWorld(HAND_U, HAND_V);
        handMesh.position.set(hx, hy, 0.0);
        handMesh.scale.setScalar(hScale);

        butterflyScale = Math.min(planeW, planeH) * 0.215;
        if (!launchState.active) {
            butterflyRoot.scale.setScalar(butterflyScale);
        }
    };
    window.addEventListener("resize", handleResize);
    renderer.setSize(vw, vh, false);

    // Smooth Mouse Reaction (gentle nudge + auto-return when cursor rests/leaves)
    let mouseNormX = 0;
    let mouseNormY = 0;
    let camMouseX = 0;
    let camMouseY = 0;
    let lastMouseMoveTime = -10;
    const heroContent = document.querySelector(".home-page .hero-content");

    window.addEventListener(
        "mousemove",
        (e) => {
            mouseNormX = (e.clientX / Math.max(1, vw) - 0.5) * 2;
            mouseNormY = (e.clientY / Math.max(1, vh) - 0.5) * 2;
            lastMouseMoveTime = performance.now() * 0.001;
        },
        { passive: true }
    );
    window.addEventListener("mouseleave", () => {
        lastMouseMoveTime = -10;
    });

    // Smooth 6-Stage Continuous Butterfly Flight Path (seamless 26s periodic loop)
    // Returns normalized screen target (u, v, z) strictly above hand clearance
    function sampleFlightLoop(t) {
        const period = 26.0;
        const p = (t % period) / period;
        const tau = p * Math.PI * 2;

        // 1. Start near fingertips (0.73, 0.39) -> 2. Rise into air (0.28) ->
        // 3. Glide side to side -> 4. Hover above palm (0.36) ->
        // 5. Dip closer to fingertips (0.415) -> 6. Return smoothly to hover
        const u = 0.735 + Math.sin(tau) * 0.048 + Math.sin(tau * 2.0 + 0.6) * 0.018;
        const v = 0.340
            - Math.sin(tau - 0.4) * 0.062   // slow rise & descend
            + Math.cos(tau * 2.0) * 0.028;  // occasional gentle dip toward fingertips
        const z = 0.54 + Math.cos(tau) * 0.14 + Math.sin(tau * 2.0) * 0.05;
        return { u, v, z };
    }

    // Luminous ribbon & wake particles for the Get Started flight sequence
    const TRAIL_LEN = isMobile ? 28 : 54;
    const trailPos = new Float32Array(TRAIL_LEN * 3);
    const trailCols = new Float32Array(TRAIL_LEN * 3);
    const trailGeo = new THREE.BufferGeometry();
    trailGeo.setAttribute("position", new THREE.BufferAttribute(trailPos, 3));
    trailGeo.setAttribute("color", new THREE.BufferAttribute(trailCols, 3));

    const trailLine = new THREE.Line(
        trailGeo,
        new THREE.LineBasicMaterial({
            vertexColors: true,
            transparent: true,
            blending: THREE.AdditiveBlending,
            depthWrite: false,
            opacity: 0.95
        })
    );
    trailLine.renderOrder = 6;
    trailLine.visible = false;
    scene.add(trailLine);

    const trailWakePoints = new THREE.Points(
        trailGeo,
        new THREE.PointsMaterial({
            map: cyanGlowTex,
            size: planeW * 0.019,
            vertexColors: true,
            transparent: true,
            blending: THREE.AdditiveBlending,
            depthWrite: false,
            opacity: 0.88
        })
    );
    trailWakePoints.renderOrder = 6;
    trailWakePoints.visible = false;
    scene.add(trailWakePoints);

    const transitionVeil = document.getElementById("transitionVeil");
    const LAUNCH_DURATION = 1.05;
    const launchState = {
        active: false,
        navigated: false,
        startSec: 0,
        targetUrl: "login.html",
        curve: null,
        history: []
    };

    function beginGetStartedFlight(targetUrl) {
        if (launchState.active) return;
        launchState.targetUrl = targetUrl || "login.html";

        if (prefersReducedMotion) {
            try {
                sessionStorage.setItem("echomind_bf_transition", JSON.stringify({ phase: "to-login", ts: Date.now() }));
            } catch (e) {}
            if (transitionVeil) transitionVeil.classList.add("active");
            setTimeout(() => {
                window.location.href = launchState.targetUrl;
            }, 220);
            return;
        }

        const demoModal = document.getElementById("demoModal");
        if (demoModal) demoModal.classList.remove("show");
        document.body.classList.add("butterfly-launching");

        const p0 = butterflyRoot.position.clone();
        const p1 = new THREE.Vector3(p0.x - planeW * 0.06, Math.max(p0.y + planeH * 0.14, planeH * 0.12), 1.45);
        const p2 = new THREE.Vector3(-planeW * 0.24, planeH * 0.19, 2.85);
        const p3 = new THREE.Vector3(-planeW * 0.15, -planeH * 0.14, 4.55);
        const p4 = new THREE.Vector3(planeW * 0.09, -planeH * 0.04, 6.45);
        const p5 = new THREE.Vector3(0, 0.05, 8.7);
        launchState.curve = new THREE.CatmullRomCurve3([p0, p1, p2, p3, p4, p5]);

        launchState.history = [];
        for (let i = 0; i < TRAIL_LEN; i++) {
            launchState.history.push(p0.clone());
        }
        trailLine.visible = true;
        trailWakePoints.visible = true;
        launchState.startSec = performance.now() * 0.001;
        launchState.active = true;
    }

    document.querySelectorAll('a[href="login.html"]').forEach((link) => {
        link.addEventListener("click", (e) => {
            if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || e.button !== 0) return;
            e.preventDefault();
            beginGetStartedFlight(link.getAttribute("href"));
        });
    });

    const leftTipVec = new THREE.Vector3();
    const rightTipVec = new THREE.Vector3();
    const curveTangent = new THREE.Vector3();
    let prevPos = new THREE.Vector3(initBfX, initBfY, 0.52);
    let bfMouseOffsetX = 0;
    let bfMouseOffsetY = 0;
    let flapPhase = 0;
    let prevFlapAngle = 0;
    let prevTime = 0;
    const startMs = performance.now();

    const animate = () => {
        const nowSec = performance.now() * 0.001;
        const t = prefersReducedMotion ? 0 : nowSec - startMs * 0.001;
        const dt = Math.min(0.05, Math.max(0.001, t - prevTime));
        prevTime = t;

        // Subtle camera & hero UI 3D parallax (relaxes smoothly during Get Started flight)
        const mouseActive = !launchState.active && nowSec - lastMouseMoveTime < 2.2;
        camMouseX += ((mouseActive ? mouseNormX : 0) - camMouseX) * 0.045;
        camMouseY += ((mouseActive ? mouseNormY : 0) - camMouseY) * 0.045;

        camera.position.x = camMouseX * 0.28 + Math.sin(t * 0.26) * 0.06;
        camera.position.y = -camMouseY * 0.16 + Math.cos(t * 0.22) * 0.04;
        camera.lookAt(0, 0, 0);

        if (heroContent && !prefersReducedMotion && vw >= 1024 && !launchState.active) {
            const hRx = (camMouseY * 1.5).toFixed(2);
            const hRy = (-camMouseX * 1.8).toFixed(2);
            const hTx = (-camMouseX * 7).toFixed(1);
            const hTy = (-camMouseY * 5).toFixed(1);
            heroContent.style.transform = `translate3d(${hTx}px, ${hTy}px, 0) rotateX(${hRx}deg) rotateY(${hRy}deg)`;
        }

        nebBackMat.uniforms.uTime.value = t;
        nebMidMat.uniforms.uTime.value = t;
        handMat.uniforms.uTime.value = t;

        let energyCharge = 0;
        let launchProgress = 0;

        if (launchState.active && launchState.curve) {
            const rawP = (nowSec - launchState.startSec) / LAUNCH_DURATION;
            launchProgress = Math.min(1.0, Math.max(0.0, rawP));
            const easeP = launchProgress < 0.5
                ? 2.0 * launchProgress * launchProgress
                : 1.0 - Math.pow(-2.0 * launchProgress + 2.0, 2.0) / 2.0;

            const pt = launchState.curve.getPoint(easeP);
            launchState.curve.getTangent(easeP, curveTangent);
            butterflyRoot.position.copy(pt);

            const approachScale = 1.0 + Math.pow(easeP, 1.45) * 0.58;
            butterflyRoot.scale.setScalar(butterflyScale * approachScale);
            energyCharge = Math.min(1.0, launchProgress * 1.35);

            // Update luminous trail behind flying butterfly
            launchState.history.pop();
            launchState.history.unshift(pt.clone());
            const tPosAttr = trailGeo.attributes.position;
            const tColAttr = trailGeo.attributes.color;
            for (let i = 0; i < TRAIL_LEN; i++) {
                const hp = launchState.history[i];
                const fade = Math.pow(1.0 - i / TRAIL_LEN, 1.55);
                const blendCyan = 0.5 + 0.5 * Math.sin(i * 0.25 - t * 9.0);
                tPosAttr.setXYZ(i, hp.x, hp.y, hp.z - 0.04);
                tColAttr.setXYZ(
                    i,
                    (0.18 * blendCyan + 0.78 * (1.0 - blendCyan)) * fade,
                    (0.88 * blendCyan + 0.34 * (1.0 - blendCyan)) * fade,
                    1.0 * fade
                );
            }
            tPosAttr.needsUpdate = true;
            tColAttr.needsUpdate = true;

            if (launchProgress >= 0.62 && transitionVeil) {
                transitionVeil.classList.add("active");
            }
            if (launchProgress >= 1.0 && !launchState.navigated) {
                launchState.navigated = true;
                try {
                    sessionStorage.setItem("echomind_bf_transition", JSON.stringify({ phase: "to-login", ts: Date.now() }));
                } catch (e) {}
                window.location.href = launchState.targetUrl;
                return;
            }
        } else {
            // 1. Flight Path + Gentle Cursor Attraction (decays back to hover when idle)
            const baseFlight = sampleFlightLoop(t);
            let [targetX, targetY] = uvToWorld(baseFlight.u, baseFlight.v);
            const targetZ = baseFlight.z;

            const targetOffsetX = mouseActive ? mouseNormX * planeW * 0.032 : 0;
            const targetOffsetY = mouseActive ? -mouseNormY * planeH * 0.030 : 0;
            bfMouseOffsetX += (targetOffsetX - bfMouseOffsetX) * 0.03;
            bfMouseOffsetY += (targetOffsetY - bfMouseOffsetY) * 0.03;

            targetX += bfMouseOffsetX;
            targetY += bfMouseOffsetY;

            // Hard collision safety floor above robotic fingertips (prevents passing through hand)
            const [, fingerCeilingY] = uvToWorld(0.73, 0.435);
            if (targetY < fingerCeilingY) {
                targetY = fingerCeilingY + Math.max(0, (targetY - fingerCeilingY) * 0.15);
            }
            const safeZ = Math.max(0.36, targetZ);

            butterflyRoot.position.x += (targetX - butterflyRoot.position.x) * (prefersReducedMotion ? 1 : 0.08);
            butterflyRoot.position.y += (targetY - butterflyRoot.position.y) * (prefersReducedMotion ? 1 : 0.08);
            butterflyRoot.position.z += (safeZ - butterflyRoot.position.z) * (prefersReducedMotion ? 1 : 0.08);
        }

        // Compute smooth velocity for natural banking & orientation
        const vx = (butterflyRoot.position.x - prevPos.x) / dt;
        const vy = (butterflyRoot.position.y - prevPos.y) / dt;
        prevPos.copy(butterflyRoot.position);

        // 2. Natural Organic Wing Flapping (accelerates cleanly on awakening launch)
        const launchBoost = launchState.active ? 1.55 + 0.55 * Math.sin(launchProgress * Math.PI) : 0;
        const tempoMod = 1.0 + 0.22 * Math.sin(t * 0.65) + Math.max(0, vy * 0.28) + launchBoost;
        flapPhase += dt * 7.8 * tempoMod;

        const wave = Math.sin(flapPhase) + 0.16 * Math.sin(flapPhase * 2.0 - 0.55);
        const foreAngle = prefersReducedMotion ? 0.35 : 0.22 + wave * (launchState.active ? 0.74 : 0.68);
        const hindWave = Math.sin(flapPhase - 0.28) + 0.14 * Math.sin((flapPhase - 0.28) * 2.0 - 0.55);
        const hindAngle = prefersReducedMotion ? 0.28 : 0.18 + hindWave * (launchState.active ? 0.62 : 0.58);

        const angularVel = (foreAngle - prevFlapAngle) / dt;
        prevFlapAngle = foreAngle;

        leftForePivot.rotation.y = foreAngle;
        rightForePivot.rotation.y = -foreAngle;
        leftHindPivot.rotation.y = hindAngle;
        rightHindPivot.rotation.y = -hindAngle;

        const pitchTwist = Math.cos(flapPhase) * 0.09;
        leftForePivot.rotation.x = pitchTwist;
        rightForePivot.rotation.x = pitchTwist;

        if (launchState.active) {
            const pitchTarget = -0.52 + curveTangent.y * 0.45 - Math.sin(flapPhase) * 0.05;
            const bankTarget = -Math.max(-0.55, Math.min(0.55, curveTangent.x * 0.65));
            const yawTarget = Math.max(-0.55, Math.min(0.55, curveTangent.x * 0.5)) * (1.0 - launchProgress * 0.75);
            butterflyBodyPivot.rotation.x += (pitchTarget - butterflyBodyPivot.rotation.x) * 0.12;
            butterflyBodyPivot.rotation.z += (bankTarget - butterflyBodyPivot.rotation.z) * 0.12;
            butterflyBodyPivot.rotation.y += (yawTarget - butterflyBodyPivot.rotation.y) * 0.12;
        } else {
            butterflyBodyPivot.rotation.x = -0.68 + Math.max(-0.22, Math.min(0.22, vy * 0.14)) - Math.sin(flapPhase) * 0.04;
            butterflyBodyPivot.rotation.z = 0.22 - Math.max(-0.32, Math.min(0.32, vx * 0.26));
            butterflyBodyPivot.rotation.y = Math.max(-0.28, Math.min(0.28, vx * 0.22)) + Math.sin(t * 0.45) * 0.08;
        }
        butterflyBodyPivot.position.y = -Math.sin(flapPhase) * 0.028;
        antennaGroup.rotation.x = Math.sin(flapPhase - 0.4) * 0.06;

        // Wing shader uniforms (aerodynamic flex + motion blur + vein shimmer + energy charge)
        const flexVal = prefersReducedMotion ? 0 : Math.max(-0.14, Math.min(0.14, -angularVel * 0.018));
        const velBlur = prefersReducedMotion ? 0 : Math.min(1.0, Math.abs(angularVel) * 0.12);
        for (const wm of wingMats) {
            wm.uniforms.uTime.value = t;
            wm.uniforms.uFlex.value = flexVal;
            wm.uniforms.uVelBlur.value = velBlur;
            wm.uniforms.uEnergyCharge.value = energyCharge;
        }

        // 3. Hand Proximity Lighting & Glow Beneath Butterfly
        const bfScreenU = butterflyRoot.position.x / planeW + 0.5;
        const bfScreenV = 0.5 - butterflyRoot.position.y / planeH;
        const bfInHandU = (bfScreenU - HAND_U) / (handW / planeW) + 0.5;
        const bfInHandV = 1.0 - ((bfScreenV - HAND_V) / (handH / planeH) + 0.5);
        handMat.uniforms.uBfUv.value.set(bfInHandU, bfInHandV);

        const proxBoost = launchState.active
            ? Math.max(0, 1.0 - launchProgress * 2.2)
            : Math.max(0, Math.min(1, (bfScreenV - 0.24) / 0.21));
        handMat.uniforms.uProximity.value = proxBoost;

        butterflyLight.position.set(butterflyRoot.position.x, butterflyRoot.position.y - 0.12, butterflyRoot.position.z + 0.28);
        butterflyLight.intensity = 3.8 + proxBoost * 2.8 + energyCharge * 3.2 + Math.sin(t * 3.0) * 0.4;
        auraSprite.material.opacity = Math.min(1.0, 0.58 + proxBoost * 0.28 + energyCharge * 0.35);

        // 4. Update Wing Stardust Particles & Hand-to-Butterfly Energy Stream
        butterflyRoot.updateMatrixWorld(true);
        leftTipAnchor.getWorldPosition(leftTipVec);
        rightTipAnchor.getWorldPosition(rightTipVec);

        const dPosAttr = dustGeo.attributes.position;
        const dColAttr = dustGeo.attributes.color;
        const dustStepMult = launchState.active ? 2.1 : 1.0;
        for (let i = 0; i < WING_DUST_COUNT; i++) {
            const m = dustMeta[i];
            m.life += dt * m.speed * dustStepMult;
            if (m.life >= 1.0) {
                m.life = 0;
                const src = i % 2 === 0 ? leftTipVec : rightTipVec;
                m.ox = src.x + (Math.random() - 0.5) * (launchState.active ? 0.32 : 0.18);
                m.oy = src.y + (Math.random() - 0.5) * (launchState.active ? 0.24 : 0.14);
                m.oz = src.z + (Math.random() - 0.5) * 0.16;
            }
            const l = m.life;
            const fade = Math.sin(l * Math.PI);
            const lag = launchState.active ? 0.35 : 0;
            dPosAttr.setXYZ(i, m.ox + m.vx * l - vx * l * lag * 0.08, m.oy + m.vy * l - vy * l * lag * 0.08, m.oz + m.vz * l);
            dColAttr.setXYZ(
                i,
                (m.isCyan ? 0.22 : 0.88) * fade,
                (m.isCyan ? 0.88 : 0.35) * fade,
                1.0 * fade
            );
        }
        dPosAttr.needsUpdate = true;
        dColAttr.needsUpdate = true;

        const stPosAttr = streamGeo.attributes.position;
        const stColAttr = streamGeo.attributes.color;
        for (let i = 0; i < STREAM_COUNT; i++) {
            const sm = streamMeta[i];
            sm.life = (sm.life + dt * sm.speed) % 1;
            const l = sm.life;
            const fade = Math.sin(l * Math.PI) * (0.55 + 0.45 * proxBoost) * (launchState.active ? Math.max(0.15, 1.0 - launchProgress) : 1.0);
            const [sx, sy] = uvToWorld(sm.uStart, sm.vStart);
            const px = sx + (butterflyRoot.position.x - sx) * l + Math.sin(l * 6.0 + sm.swirlPhase) * 0.08 * (1.0 - l);
            const py = sy + (butterflyRoot.position.y - 0.15 - sy) * l;
            const pz = 0.08 + (butterflyRoot.position.z - 0.08) * l;
            stPosAttr.setXYZ(i, px, py, pz);
            stColAttr.setXYZ(
                i,
                (sm.isCyan ? 0.18 : 0.78) * fade,
                (sm.isCyan ? 0.86 : 0.32) * fade,
                1.0 * fade
            );
        }
        stPosAttr.needsUpdate = true;
        stColAttr.needsUpdate = true;

        // Gentle star drift
        const sAttr = starGeo.attributes.position;
        const starSpeed = launchState.active ? 0.016 : 0.0028;
        for (let i = 0; i < STAR_COUNT; i++) {
            let sz = sAttr.getZ(i) + starSpeed;
            if (sz > 1.2) sz = -3.4;
            sAttr.setZ(i, sz);
        }
        sAttr.needsUpdate = true;

        renderer.render(scene, camera);
        if (!prefersReducedMotion) {
            requestAnimationFrame(animate);
        }
    };

    requestAnimationFrame(animate);
}

// -------------------------------------------------------------------------
// 5. Fallback 2D Canvas Scene (Devices without WebGL or Offline Fallback)
// -------------------------------------------------------------------------
function initHomeCanvas2DFallback() {
    const canvas = document.getElementById("cosmicCanvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const handImg = new Image();
    const bfImg = new Image();
    let handLoaded = false;
    let bfLoaded = false;
    handImg.onload = () => { handLoaded = true; };
    bfImg.onload = () => { bfLoaded = true; };
    handImg.src = "assets/chrome-hand.png";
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

    const transitionVeil = document.getElementById("transitionVeil");
    let launchActive = false;
    let launchStart = 0;
    let launchTargetUrl = "login.html";
    let navigated = false;
    const trail = [];

    document.querySelectorAll('a[href="login.html"]').forEach((link) => {
        link.addEventListener("click", (e) => {
            if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || e.button !== 0 || launchActive) return;
            e.preventDefault();
            launchTargetUrl = link.getAttribute("href") || "login.html";
            if (prefersReducedMotion) {
                try {
                    sessionStorage.setItem("echomind_bf_transition", JSON.stringify({ phase: "to-login", ts: Date.now() }));
                } catch (err) {}
                if (transitionVeil) transitionVeil.classList.add("active");
                setTimeout(() => {
                    window.location.href = launchTargetUrl;
                }, 220);
                return;
            }
            const demoModal = document.getElementById("demoModal");
            if (demoModal) demoModal.classList.remove("show");
            document.body.classList.add("butterfly-launching");
            launchActive = true;
            launchStart = performance.now();
        });
    });

    const start = performance.now();
    const draw = (now) => {
        const t = prefersReducedMotion ? 0 : (now - start) * 0.001;
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.clearRect(0, 0, vw, vh);

        if (handLoaded) {
            const hH = vh * 0.72;
            const hW = hH * (1024 / 865);
            ctx.drawImage(handImg, vw * 0.785 - hW / 2, vh * 0.675 - hH / 2, hW, hH);
        }
        let launchDoneRatio = 0;
        if (launchActive) {
            launchDoneRatio = Math.min(1, (now - launchStart) / 950);
            if (launchDoneRatio >= 0.62 && transitionVeil) transitionVeil.classList.add("active");
            if (launchDoneRatio >= 1 && !navigated) {
                navigated = true;
                try {
                    sessionStorage.setItem("echomind_bf_transition", JSON.stringify({ phase: "to-login", ts: Date.now() }));
                } catch (err) {}
                window.location.href = launchTargetUrl;
                return;
            }
        }

        if (bfLoaded) {
            let bW = Math.min(vw, vh) * 0.34;
            let bH = bW * (682 / 1024);
            let bx = vw * 0.73 + Math.sin(t * 0.6) * vw * 0.03;
            let by = vh * 0.34 + Math.cos(t * 0.8) * vh * 0.04;
            let flapFreq = 6.5;

            if (launchActive) {
                const p = launchDoneRatio;
                const ease = p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;
                const u = 1 - ease;
                bx = u * u * u * (vw * 0.73) + 3 * u * u * ease * (vw * 0.25) + 3 * u * ease * ease * (vw * 0.62) + ease * ease * ease * (vw * 0.5);
                by = u * u * u * (vh * 0.34) + 3 * u * u * ease * (vh * 0.20) + 3 * u * ease * ease * (vh * 0.62) + ease * ease * ease * (vh * 0.5);
                const grow = 1 + ease * 1.15;
                bW *= grow;
                bH *= grow;
                flapFreq = 16.0;

                trail.unshift({ x: bx, y: by });
                if (trail.length > 26) trail.pop();
                for (let i = 0; i < trail.length; i++) {
                    const alpha = (1 - i / trail.length) * 0.6;
                    ctx.fillStyle = i % 2 === 0 ? `rgba(34,211,238,${alpha})` : `rgba(192,132,252,${alpha})`;
                    ctx.beginPath();
                    ctx.arc(trail[i].x, trail[i].y, Math.max(1.5, 6 * (1 - i / trail.length)), 0, Math.PI * 2);
                    ctx.fill();
                }
            }

            const flapSquash = 0.72 + 0.28 * Math.cos(t * flapFreq);
            ctx.save();
            ctx.translate(bx, by);
            ctx.scale(flapSquash, 1);
            ctx.drawImage(bfImg, -bW / 2, -bH / 2, bW, bH);
            ctx.restore();
        }

        if (!prefersReducedMotion) {
            requestAnimationFrame(draw);
        }
    };
    requestAnimationFrame(draw);
}

// Legacy WebGL2 scene retained under fallback helper name if needed
function initHomeWebGLScene() {
    const canvas = document.getElementById("cosmicCanvas");
    if (!canvas) return;

    const gl = canvas.getContext("webgl2", {
        alpha: true,
        antialias: true,
        powerPreference: "high-performance"
    });
    if (!gl) return;

    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const IMG_W = 1672;
    const IMG_H = 941;

    // --- Pass 1: Fullscreen Shader (Home.png 3D Depth + Galaxy + FBM Smoke + 3D Ray-Marched Asteroid) ---
    const fsQuadVS = `#version 300 es
    in vec2 aPos;
    out vec2 vUv;
    void main() {
        vUv = aPos * 0.5 + 0.5;
        gl_Position = vec4(aPos, 0.0, 1.0);
    }`;

    const homeBgFS = `#version 300 es
    precision highp float;

    in vec2 vUv;
    out vec4 outColor;

    uniform sampler2D uBgTex;
    uniform sampler2D uHandMaskTex;
    uniform float uHasBg;
    uniform float uTime;
    uniform vec2 uMouse;
    uniform vec2 uCoverOffset; // offsetX / vw, offsetY / vh
    uniform vec2 uCoverSize;   // rw / vw, rh / vh

    float hash21(vec2 p) {
        p = fract(p * vec2(123.34, 456.21));
        p += dot(p, p + 45.32);
        return fract(p.x * p.y);
    }

    float hash31(vec3 p) {
        p = fract(p * 0.1031);
        p += dot(p, p.yzx + 33.33);
        return fract((p.x + p.y) * p.z);
    }

    float noise2(vec2 p) {
        vec2 i = floor(p);
        vec2 f = fract(p);
        f = f * f * (3.0 - 2.0 * f);
        float a = hash21(i);
        float b = hash21(i + vec2(1.0, 0.0));
        float c = hash21(i + vec2(0.0, 1.0));
        float d = hash21(i + vec2(1.0, 1.0));
        return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
    }

    float noise3(vec3 p) {
        vec3 i = floor(p);
        vec3 f = fract(p);
        f = f * f * (3.0 - 2.0 * f);
        float n000 = hash31(i);
        float n100 = hash31(i + vec3(1.0, 0.0, 0.0));
        float n010 = hash31(i + vec3(0.0, 1.0, 0.0));
        float n110 = hash31(i + vec3(1.0, 1.0, 0.0));
        float n001 = hash31(i + vec3(0.0, 0.0, 1.0));
        float n101 = hash31(i + vec3(1.0, 0.0, 1.0));
        float n011 = hash31(i + vec3(0.0, 1.0, 1.0));
        float n111 = hash31(i + vec3(1.0, 1.0, 1.0));
        return mix(
            mix(mix(n000, n100, f.x), mix(n010, n110, f.x), f.y),
            mix(mix(n001, n101, f.x), mix(n011, n111, f.x), f.y),
            f.z
        );
    }

    float fbm2(vec2 p) {
        float v = 0.0;
        float a = 0.5;
        mat2 rot = mat2(0.80, 0.60, -0.60, 0.80);
        for (int i = 0; i < 5; i++) {
            v += a * noise2(p);
            p = rot * p * 2.04 + vec2(17.1, 31.7);
            a *= 0.5;
        }
        return v;
    }

    float fbm3(vec3 p) {
        float v = 0.0;
        float a = 0.5;
        for (int i = 0; i < 4; i++) {
            v += a * noise3(p);
            p = p * 2.08 + vec3(13.7, 29.3, 7.1);
            a *= 0.5;
        }
        return v;
    }

    mat3 rot3D(float rx, float ry, float rz) {
        float cx = cos(rx), sx = sin(rx);
        float cy = cos(ry), sy = sin(ry);
        float cz = cos(rz), sz = sin(rz);
        mat3 mx = mat3(1.0, 0.0, 0.0, 0.0, cx, -sx, 0.0, sx, cx);
        mat3 my = mat3(cy, 0.0, sy, 0.0, 1.0, 0.0, -sy, 0.0, cy);
        mat3 mz = mat3(cz, -sz, 0.0, sz, cz, 0.0, 0.0, 0.0, 1.0);
        return mz * my * mx;
    }

    // Signed distance for realistic craggy 3D asteroid
    float sdRock(vec3 p, mat3 invR, float seedOffset) {
        vec3 q = invR * p;
        float lenP = length(q);
        vec3 nq = q / max(lenP, 0.0001);
        // Slightly ellipsoid shape
        vec3 ell = vec3(nq.x * 0.85, nq.y * 1.15, nq.z * 0.96);
        float baseR = 1.0 / length(ell);
        float ridged = fbm3(nq * 2.4 + vec3(seedOffset));
        float craters = abs(noise3(nq * 5.6 + vec3(seedOffset * 1.7)) - 0.5);
        float disp = (ridged - 0.45) * 0.34 - smoothstep(0.18, 0.0, craters) * 0.09;
        return lenP - (baseR * 0.82 + disp);
    }

    vec3 calcRockNormal(vec3 p, mat3 invR, float seedOffset) {
        vec2 e = vec2(0.015, 0.0);
        return normalize(vec3(
            sdRock(p + e.xyy, invR, seedOffset) - sdRock(p - e.xyy, invR, seedOffset),
            sdRock(p + e.yxy, invR, seedOffset) - sdRock(p - e.yxy, invR, seedOffset),
            sdRock(p + e.yyx, invR, seedOffset) - sdRock(p - e.yyx, invR, seedOffset)
        ));
    }

    vec4 renderRaymarchedAsteroid(vec2 localUv, vec2 rockScale, float t, float seedOffset, mat3 invR) {
        // localUv in [-1, 1] scaled by rock aspect
        vec2 p = localUv / rockScale;
        if (dot(p, p) > 2.2) return vec4(0.0);

        vec3 ro = vec3(0.0, 0.0, 3.2);
        vec3 rd = normalize(vec3(p * 0.55, -1.0));

        float dist = 0.0;
        bool hit = false;
        for (int i = 0; i < 28; i++) {
            vec3 pos = ro + rd * dist;
            float d = sdRock(pos, invR, seedOffset);
            if (d < 0.006) {
                hit = true;
                break;
            }
            dist += d * 0.85;
            if (dist > 5.0) break;
        }

        if (!hit) return vec4(0.0);

        vec3 hitPos = ro + rd * dist;
        vec3 n = calcRockNormal(hitPos, invR, seedOffset);
        vec3 objPos = invR * hitPos;

        // Micro-rock surface normal detail
        float micro = fbm3(objPos * 9.5 + vec3(seedOffset));
        n = normalize(n + vec3(micro - 0.5) * 0.22);

        // Directional scene lighting matching Home.png:
        // Key light from glowing cyan-blue atom (top-left-front)
        vec3 keyDir = normalize(vec3(-0.78, 0.62, 0.52));
        // Rim bounce from purple nebula (bottom-front)
        vec3 rimDir = normalize(vec3(0.18, -0.92, 0.28));

        float keyDiff = max(0.0, dot(n, keyDir));
        float rimDiff = max(0.0, dot(n, rimDir));
        vec3 halfVec = normalize(keyDir - rd);
        float spec = pow(max(0.0, dot(n, halfVec)), 18.0);
        float fresnel = pow(clamp(1.0 - dot(n, -rd), 0.0, 1.0), 3.2);

        // Rock mineral shading
        float ao = smoothstep(0.65, 1.05, length(hitPos));
        vec3 rockBase = mix(vec3(0.025, 0.032, 0.085), vec3(0.10, 0.14, 0.28), micro) * ao;
        vec3 keyCol = vec3(0.56, 0.78, 1.0) * (keyDiff * 0.88 + spec * 0.55);
        vec3 rimCol = vec3(0.58, 0.22, 0.92) * (rimDiff * 0.55);
        vec3 fresCol = vec3(0.24, 0.64, 0.98) * (fresnel * 0.35 * (0.3 + keyDiff));

        vec3 col = rockBase + keyCol + rimCol + fresCol;
        return vec4(col, 1.0);
    }

    void main() {
        vec2 sUv = vec2(vUv.x, 1.0 - vUv.y);
        vec2 rawBgUv = (sUv - uCoverOffset) / uCoverSize;
        vec2 zoomedUv = (rawBgUv - 0.5) * 0.986 + 0.5;

        // 1. Procedural 3D Depth Map for full-scene camera parallax
        float handRaw = texture(uHandMaskTex, clamp(zoomedUv, 0.0, 1.0)).r;
        float horizonDepth = smoothstep(0.78, 0.96, zoomedUv.y) * 0.72;
        float planetDist = length((zoomedUv - vec2(0.07, 0.76)) * vec2(1.0, 0.56));
        float planetDepth = (1.0 - smoothstep(0.16, 0.30, planetDist)) * 0.42;
        float depth = mix(-0.45, 0.42, max(horizonDepth, planetDepth));
        depth = mix(depth, 1.0, handRaw);

        // Parallax shifted UV (locked to hand foreground for crisp edges)
        vec2 parallax = uMouse * vec2(0.0085, 0.0055);
        vec2 bgUv = clamp(zoomedUv - parallax * depth, 0.001, 0.999);
        vec2 fgUv = clamp(zoomedUv - parallax * 1.0, 0.001, 0.999);
        float handMask = texture(uHandMaskTex, fgUv).r;

        vec3 baseCol = vec3(0.0);
        float outAlpha = 1.0;

        if (uHasBg > 0.5) {
            baseCol = texture(uBgTex, bgUv).rgb;

            // --- ZONE 1: Top-Left Spiral Galaxy Dual-Phase Vortex Flow (0.155, 0.165) ---
            vec2 gCenter = vec2(0.155, 0.165);
            vec2 gRel = (bgUv - gCenter) * vec2(1.777, 1.0);
            float gAngle = 0.32;
            float gc = cos(gAngle), gs = sin(gAngle);
            vec2 gTilt = vec2(gRel.x * gc - gRel.y * gs, (gRel.x * gs + gRel.y * gc) * 1.55);
            float gDist = length(gTilt);
            float gMask = 1.0 - smoothstep(0.03, 0.18, gDist);

            if (gMask > 0.001) {
                vec2 tang = vec2(-gTilt.y, gTilt.x) / max(gDist, 0.008);
                vec2 swirlVel = vec2(tang.x * gc + tang.y * gs, -tang.x * gs + tang.y * gc) * vec2(0.562, 1.0);
                float flowRate = uTime * 0.14;
                float pA = fract(flowRate);
                float pB = fract(flowRate + 0.5);
                float blendW = abs(2.0 * pA - 1.0);
                float strength = 0.022 * gMask * exp(-gDist * 4.5);

                vec3 galA = texture(uBgTex, clamp(bgUv - swirlVel * strength * (pA - 0.5), 0.001, 0.999)).rgb;
                vec3 galB = texture(uBgTex, clamp(bgUv - swirlVel * strength * (pB - 0.5), 0.001, 0.999)).rgb;
                baseCol = mix(baseCol, mix(galA, galB, blendW), gMask * 0.85);

                // Gentle swirling nebula shimmer
                float galFbm = fbm2(gTilt * 14.0 + vec2(uTime * 0.18, -uTime * 0.12));
                baseCol += vec3(0.28, 0.14, 0.45) * gMask * galFbm * 0.14;
            }

            // --- ZONE 3: Bottom-Center Cosmic Smoke Vortex & Horizon Fluid Flow (0.612, 0.788) ---
            vec2 sCenter = vec2(0.612, 0.788);
            vec2 sRel = (bgUv - sCenter) * vec2(1.777, 1.0);
            float sDist = length(sRel);
            float vortexMask = (1.0 - smoothstep(0.06, 0.24, sDist)) * (1.0 - handMask);

            vec2 flowCoord = bgUv * vec2(8.5, 5.2) + vec2(0.0, uTime * 0.08);
            float fWarp1 = fbm2(flowCoord + vec2(uTime * 0.05, -uTime * 0.07));
            float fWarp2 = fbm2(flowCoord * 1.45 - vec2(fWarp1 * 1.6) + vec2(-uTime * 0.06, uTime * 0.09));
            float smokeField = smoothstep(0.32, 0.78, fWarp2);

            if (vortexMask > 0.001) {
                vec2 sTang = vec2(-sRel.y, sRel.x) / max(sDist, 0.01);
                vec2 advect = (sTang * 0.012 + vec2(fWarp1 - 0.5, fWarp2 - 0.5) * 0.018) * vortexMask;
                float sRate = uTime * 0.16;
                float spA = fract(sRate);
                float spB = fract(sRate + 0.5);
                float sW = abs(2.0 * spA - 1.0);
                vec3 smA = texture(uBgTex, clamp(bgUv - advect * (spA - 0.5), 0.001, 0.999)).rgb;
                vec3 smB = texture(uBgTex, clamp(bgUv - advect * (spB - 0.5), 0.001, 0.999)).rgb;
                baseCol = mix(baseCol, mix(smA, smB, sW), vortexMask * 0.85);
            }

            // Volumetric cyan-blue-violet smoke wisps curling over vortex & horizon
            float horizonBand = smoothstep(0.68, 0.88, bgUv.y) * smoothstep(0.99, 0.82, bgUv.y) * smoothstep(0.35, 0.55, bgUv.x) * (1.0 - handMask);
            float smokeDensity = (vortexMask * 0.85 + horizonBand * 0.55) * smokeField;
            vec3 smokeTint = mix(vec3(0.04, 0.42, 0.95), vec3(0.45, 0.18, 0.85), fWarp1);
            smokeTint = mix(smokeTint, vec3(0.18, 0.85, 0.98), smoothstep(0.55, 0.82, fWarp2) * 0.5);
            baseCol += smokeTint * smokeDensity * 0.36;

            // --- ZONE 2: Color-Aware Static Atom Ring Suppression (0.800, 0.453) ---
            vec2 aCenter = vec2(0.800, 0.453);
            vec2 aRel = (bgUv - aCenter) * vec2(1.0 / 0.180, 1.0 / 0.208);
            float aDist = length(aRel);
            float ringAnnulus = smoothstep(0.15, 0.28, aDist) * (1.0 - smoothstep(0.82, 1.0, aDist)) * (1.0 - handMask);
            if (ringAnnulus > 0.001) {
                float pxLuma = max(baseCol.r, max(baseCol.g, baseCol.b));
                float pxSat = pxLuma - min(baseCol.r, min(baseCol.g, baseCol.b));
                float isStaticRing = smoothstep(0.20, 0.44, pxLuma + pxSat * 0.40);
                float bgNeb = fbm2(bgUv * 12.0 + vec2(uTime * 0.03, 0.0));
                vec3 cleanSpace = vec3(0.012, 0.026, 0.098) + vec3(0.02, 0.055, 0.14) * bgNeb;
                baseCol = mix(baseCol, cleanSpace, ringAnnulus * isStaticRing * 0.92);
            }

            // Dynamic pulsing core corona + fingertip caustic shimmer
            vec2 cRel = (bgUv - aCenter) * vec2(1.777, 1.0);
            float cDist = length(cRel);
            float corePulse = 0.88 + 0.14 * sin(uTime * 2.8);
            float coreAura = exp(-cDist * 18.0) * corePulse;
            baseCol += vec3(0.28, 0.82, 1.0) * coreAura * 0.48;

            // Animated cyan/magenta caustic rim bounce onto robotic hand
            float fingerZone = (1.0 - smoothstep(0.04, 0.16, cDist)) * handMask;
            float caustic = 0.5 + 0.5 * sin(uTime * 2.4 + bgUv.y * 28.0);
            baseCol += mix(vec3(0.12, 0.78, 0.98), vec3(0.78, 0.22, 0.92), caustic) * fingerZone * 0.14;

            // --- ZONE 4: Far-Right 3D Ray-Marched Cratered Asteroid (0.971, 0.627) ---
            vec2 astCenter = vec2(0.971, 0.627);
            vec2 astRel = (bgUv - astCenter) * vec2(1.0 / 0.031, 1.0 / 0.045);
            float astMask = 1.0 - smoothstep(0.55, 1.05, length(astRel));
            vec2 pebCenter = vec2(0.953, 0.671);
            float pebMask = 1.0 - smoothstep(0.45, 1.0, length((bgUv - pebCenter) * vec2(1.0 / 0.016, 1.0 / 0.024)));

            float cleanRockMask = max(astMask, pebMask);
            if (cleanRockMask > 0.001) {
                // Sample clean adjacent cosmic sky just left of the static rock
                vec3 patchSky = texture(uBgTex, clamp(vec2(0.922, bgUv.y), 0.001, 0.999)).rgb;
                float skyNeb = fbm2(bgUv * 18.0);
                patchSky = mix(patchSky, vec3(0.018, 0.025, 0.115) + vec3(0.04, 0.02, 0.10) * skyNeb, 0.45);
                baseCol = mix(baseCol, patchSky, cleanRockMask);
            }

            float bob = sin(uTime * 1.15) * 0.0045;
            vec2 rayOriginUv = bgUv - vec2(0.971, 0.627 + bob);
            mat3 astRot = rot3D(
                0.35 + uTime * 0.32 + uMouse.y * 0.25,
                0.42 + uTime * 0.48 + uMouse.x * 0.25,
                -0.22 + uTime * 0.14
            );
            vec4 astHit = renderRaymarchedAsteroid(
                vec2(rayOriginUv.x * 1.777, -rayOriginUv.y),
                vec2(0.036, 0.036),
                uTime,
                2.4,
                transpose(astRot)
            );
            baseCol = mix(baseCol, astHit.rgb, astHit.a);

            // Orbiting 3D pebbles beneath asteroid
            vec2 p1Uv = bgUv - vec2(0.950, 0.668 + sin(uTime * 1.4) * 0.003);
            mat3 p1Rot = rot3D(uTime * 0.85, uTime * 1.15, uTime * 0.5);
            vec4 p1Hit = renderRaymarchedAsteroid(vec2(p1Uv.x * 1.777, -p1Uv.y), vec2(0.0085, 0.0085), uTime, 5.1, transpose(p1Rot));
            baseCol = mix(baseCol, p1Hit.rgb, p1Hit.a);

            vec2 p2Uv = bgUv - vec2(0.957, 0.676 + cos(uTime * 1.25) * 0.003);
            mat3 p2Rot = rot3D(-uTime * 1.0, uTime * 0.72, uTime * 0.9);
            vec4 p2Hit = renderRaymarchedAsteroid(vec2(p2Uv.x * 1.777, -p2Uv.y), vec2(0.0068, 0.0068), uTime, 8.7, transpose(p2Rot));
            baseCol = mix(baseCol, p2Hit.rgb, p2Hit.a);
        } else {
            // File:// fallback overlay (transparent except additive volumetric smoke + raymarched rock)
            vec2 flowCoord = bgUv * vec2(8.5, 5.2) + vec2(0.0, uTime * 0.08);
            float fWarp1 = fbm2(flowCoord + vec2(uTime * 0.05, -uTime * 0.07));
            float fWarp2 = fbm2(flowCoord * 1.45 - vec2(fWarp1 * 1.6) + vec2(-uTime * 0.06, uTime * 0.09));
            float smokeField = smoothstep(0.36, 0.82, fWarp2);
            vec2 sRel = (bgUv - vec2(0.612, 0.788)) * vec2(1.777, 1.0);
            float vortexMask = (1.0 - smoothstep(0.06, 0.24, length(sRel))) * (1.0 - handMask);
            vec3 smokeTint = mix(vec3(0.04, 0.42, 0.95), vec3(0.45, 0.18, 0.85), fWarp1);
            float sAlpha = vortexMask * smokeField * 0.48;
            baseCol = smokeTint * sAlpha;
            outAlpha = sAlpha;
        }

        outColor = vec4(baseCol, outAlpha);
    }`;

    // --- Pass 2: Additive 3D Volumetric Orbital Plasma Rings Shader ---
    const ringVS = `#version 300 es
    in vec2 aPos;
    in float aSide;
    in float aAngle;
    in float aDepth;
    in vec2 aBgUv;

    out float vSide;
    out float vAngle;
    out float vDepth;
    out vec2 vBgUv;

    void main() {
        vSide = aSide;
        vAngle = aAngle;
        vDepth = aDepth;
        vBgUv = aBgUv;
        gl_Position = vec4(aPos, 0.0, 1.0);
    }`;

    const ringFS = `#version 300 es
    precision highp float;

    in float vSide;
    in float vAngle;
    in float vDepth;
    in vec2 vBgUv;

    out vec4 outColor;

    uniform sampler2D uHandMaskTex;
    uniform float uHasHandMask;
    uniform float uTime;
    uniform vec2 uMouse;
    uniform vec3 uPrimaryCol;
    uniform vec3 uCoreCol;
    uniform float uPulseSpeed;
    uniform float uOpacity;

    void main() {
        float d = abs(vSide);
        // Volumetric Gaussian + sharp plasma core falloff
        float coreBeam = exp(-d * 13.5) * 1.1;
        float innerGlow = exp(-d * 4.4) * 0.7;
        float outerHalo = exp(-d * d * 3.8) * 0.34;

        // Twin orbiting quantum pulses with smooth comet trails
        float a1 = mod(vAngle - uTime * uPulseSpeed, 6.2831853);
        float a2 = mod(vAngle - uTime * uPulseSpeed + 3.1415926, 6.2831853);
        float dir = uPulseSpeed >= 0.0 ? 1.0 : -1.0;
        float p1 = pow(max(0.0, 0.5 + 0.5 * cos(a1)), 22.0) + exp(-mod(dir * (uTime * uPulseSpeed - vAngle), 6.2831853) * 2.8) * 0.45;
        float p2 = pow(max(0.0, 0.5 + 0.5 * cos(a2)), 22.0) + exp(-mod(dir * (uTime * uPulseSpeed - vAngle + 3.1415926), 6.2831853) * 2.8) * 0.45;
        float pulse = min(1.6, p1 + p2);

        float depthBoost = 0.55 + 0.48 * clamp(vDepth * 0.5 + 0.5, 0.0, 1.0);
        vec3 col = uCoreCol * coreBeam * (0.9 + pulse * 0.75) + uPrimaryCol * (innerGlow + outerHalo) * (0.85 + pulse * 0.55);
        col *= depthBoost * uOpacity;

        if (uHasHandMask > 0.5) {
            vec2 zoomedUv = (vBgUv - 0.5) * 0.986 + 0.5;
            vec2 fgUv = clamp(zoomedUv - uMouse * vec2(0.0085, 0.0055), 0.001, 0.999);
            float handOcc = texture(uHandMaskTex, fgUv).r;
            col *= (1.0 - handOcc * 0.96);
        }

        outColor = vec4(col, 1.0);
    }`;

    // --- Pass 3: Additive 3D Perspective Deep-Space Starfield Shader ---
    const starVS = `#version 300 es
    in vec3 aStar; // x, y, z
    in float aPhase;
    in float aHue;

    uniform float uTime;
    uniform vec2 uMouse;
    uniform float uScale;
    uniform float uLeftFade;

    out float vAlpha;
    out float vHue;

    void main() {
        float z = fract(aStar.z - uTime * 0.022);
        float depth = mix(0.25, 1.0, 1.0 - z);
        vec2 parallax = uMouse * (0.04 * (1.0 - z));
        vec2 pos = (aStar.xy / mix(0.55, 1.4, z)) - parallax;

        gl_Position = vec4(pos, 0.0, 1.0);
        gl_PointSize = clamp((1.0 - z) * 5.2 * uScale, 1.4, 7.5);

        float twinkle = 0.65 + 0.35 * sin(uTime * 2.1 + aPhase);
        float edgeFade = smoothstep(0.0, 0.12, z) * smoothstep(1.0, 0.85, z);
        float sideFade = mix(uLeftFade, 1.0, smoothstep(-0.35, 0.25, pos.x));
        vAlpha = edgeFade * twinkle * depth * sideFade * 0.65;
        vHue = aHue;
    }`;

    const starFS = `#version 300 es
    precision highp float;

    in float vAlpha;
    in float vHue;
    out vec4 outColor;

    void main() {
        vec2 c = gl_PointCoord - 0.5;
        float r2 = dot(c, c);
        if (r2 > 0.25) discard;
        float glow = exp(-r2 * 18.0);
        vec3 tint = mix(vec3(0.45, 0.88, 1.0), vec3(0.75, 0.55, 1.0), vHue);
        vec3 col = mix(tint, vec3(1.0), glow * 0.65) * glow * vAlpha;
        outColor = vec4(col, 1.0);
    }`;

    const bgProg = createProgram(gl, fsQuadVS, homeBgFS);
    const ringProg = createProgram(gl, ringVS, ringFS);
    const starProg = createProgram(gl, starVS, starFS);
    if (!bgProg || !ringProg || !starProg) return;

    // Quad geometry
    const quadVBO = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, quadVBO);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);

    // Dynamic ring VBO
    const ringVBO = gl.createBuffer();
    const RING_SEGMENTS = 140;

    // 3D Starfield VBO
    const STAR_COUNT = 380;
    const starData = new Float32Array(STAR_COUNT * 5);
    let sSeed = 777;
    const srand = () => {
        sSeed = (sSeed * 16807) % 2147483647;
        return (sSeed - 1) / 2147483646;
    };
    for (let i = 0; i < STAR_COUNT; i++) {
        starData[i * 5 + 0] = (srand() - 0.5) * 2.2;
        starData[i * 5 + 1] = (srand() - 0.5) * 2.2;
        starData[i * 5 + 2] = srand();
        starData[i * 5 + 3] = srand() * Math.PI * 2;
        starData[i * 5 + 4] = srand();
    }
    const starVBO = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, starVBO);
    gl.bufferData(gl.ARRAY_BUFFER, starData, gl.STATIC_DRAW);

    // Hand mask texture
    const handMaskTex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, handMaskTex);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, createHandMaskCanvas());

    // Background Home.png texture (uploaded safely; falls back cleanly on file:// CORS)
    const bgTex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, bgTex);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);

    let hasBg = false;
    const bgImg = new Image();
    bgImg.onload = () => {
        try {
            gl.bindTexture(gl.TEXTURE_2D, bgTex);
            gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
            gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, bgImg);
            hasBg = true;
            const cssBg = document.querySelector(".background");
            if (cssBg) cssBg.classList.add("webgl-active");
        } catch (err) {
            hasBg = false;
        }
    };
    bgImg.src = "Home.png";

    let vw = 0, vh = 0, dpr = 1, scale = 1, rw = IMG_W, rh = IMG_H, ox = 0, oy = 0;
    const updateSize = () => {
        vw = window.innerWidth;
        vh = window.innerHeight;
        dpr = Math.min(window.devicePixelRatio || 1, 2);
        canvas.width = Math.floor(vw * dpr);
        canvas.height = Math.floor(vh * dpr);
        canvas.style.width = `${vw}px`;
        canvas.style.height = `${vh}px`;

        scale = Math.max(vw / IMG_W, vh / IMG_H);
        rw = IMG_W * scale;
        rh = IMG_H * scale;
        ox = (vw - rw) / 2;
        oy = (vh - rh) / 2;
    };
    updateSize();
    window.addEventListener("resize", updateSize);

    let mouseTargetX = 0, mouseTargetY = 0, mouseX = 0, mouseY = 0;
    window.addEventListener(
        "mousemove",
        (e) => {
            mouseTargetX = (e.clientX / Math.max(1, vw) - 0.5) * 2;
            mouseTargetY = (e.clientY / Math.max(1, vh) - 0.5) * 2;
        },
        { passive: true }
    );

    const atomRings = [
        {
            tiltX: 1.08, tiltY: 0.24, tiltZ: 0.18,
            spinX: 0.18, spinY: 0.52, spinZ: 0.14,
            radius: 0.125, pulseSpeed: 1.8,
            primary: [0.06, 0.78, 0.98], core: [0.80, 0.98, 1.0]
        },
        {
            tiltX: -0.92, tiltY: 0.68, tiltZ: -0.58,
            spinX: -0.22, spinY: 0.44, spinZ: -0.18,
            radius: 0.120, pulseSpeed: -2.05,
            primary: [0.85, 0.24, 0.94], core: [1.0, 0.85, 1.0]
        },
        {
            tiltX: 0.42, tiltY: -0.82, tiltZ: 1.05,
            spinX: 0.26, spinY: -0.38, spinZ: 0.22,
            radius: 0.129, pulseSpeed: 1.55,
            primary: [0.36, 0.45, 0.98], core: [0.84, 0.92, 1.0]
        }
    ];

    const startTime = performance.now();
    const render = (now) => {
        const t = prefersReducedMotion ? 0 : (now - startTime) * 0.001;
        mouseX += (mouseTargetX - mouseX) * 0.06;
        mouseY += (mouseTargetY - mouseY) * 0.06;

        gl.viewport(0, 0, canvas.width, canvas.height);
        gl.clearColor(0, 0, 0, 0);
        gl.clear(gl.COLOR_BUFFER_BIT);

        // 1. Background + 3D Parallax + Galaxy + Smoke + Ray-Marched Asteroid
        gl.disable(gl.BLEND);
        if (!hasBg) {
            gl.enable(gl.BLEND);
            gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
        }

        gl.useProgram(bgProg);
        gl.bindBuffer(gl.ARRAY_BUFFER, quadVBO);
        const bgPosLoc = gl.getAttribLocation(bgProg, "aPos");
        gl.enableVertexAttribArray(bgPosLoc);
        gl.vertexAttribPointer(bgPosLoc, 2, gl.FLOAT, false, 0, 0);

        gl.activeTexture(gl.TEXTURE0);
        gl.bindTexture(gl.TEXTURE_2D, bgTex);
        gl.uniform1i(gl.getUniformLocation(bgProg, "uBgTex"), 0);

        gl.activeTexture(gl.TEXTURE1);
        gl.bindTexture(gl.TEXTURE_2D, handMaskTex);
        gl.uniform1i(gl.getUniformLocation(bgProg, "uHandMaskTex"), 1);

        gl.uniform1f(gl.getUniformLocation(bgProg, "uHasBg"), hasBg ? 1.0 : 0.0);
        gl.uniform1f(gl.getUniformLocation(bgProg, "uTime"), t);
        gl.uniform2f(gl.getUniformLocation(bgProg, "uMouse"), mouseX, mouseY);
        gl.uniform2f(gl.getUniformLocation(bgProg, "uCoverOffset"), ox / vw, oy / vh);
        gl.uniform2f(gl.getUniformLocation(bgProg, "uCoverSize"), rw / vw, rh / vh);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);

        // 2. Additive 3D Starfield
        gl.enable(gl.BLEND);
        gl.blendFunc(gl.ONE, gl.ONE);

        gl.useProgram(starProg);
        gl.bindBuffer(gl.ARRAY_BUFFER, starVBO);
        const sStride = 5 * 4;
        const sLoc = gl.getAttribLocation(starProg, "aStar");
        const pLoc = gl.getAttribLocation(starProg, "aPhase");
        const hLoc = gl.getAttribLocation(starProg, "aHue");
        gl.enableVertexAttribArray(sLoc);
        gl.vertexAttribPointer(sLoc, 3, gl.FLOAT, false, sStride, 0);
        gl.enableVertexAttribArray(pLoc);
        gl.vertexAttribPointer(pLoc, 1, gl.FLOAT, false, sStride, 3 * 4);
        gl.enableVertexAttribArray(hLoc);
        gl.vertexAttribPointer(hLoc, 1, gl.FLOAT, false, sStride, 4 * 4);

        gl.uniform1f(gl.getUniformLocation(starProg, "uTime"), t);
        gl.uniform2f(gl.getUniformLocation(starProg, "uMouse"), mouseX, mouseY);
        gl.uniform1f(gl.getUniformLocation(starProg, "uScale"), dpr);
        gl.uniform1f(gl.getUniformLocation(starProg, "uLeftFade"), 0.28);
        gl.drawArrays(gl.POINTS, 0, STAR_COUNT);

        // 3. Additive 3D Volumetric Atom Orbital Rings (hand-occluded)
        gl.useProgram(ringProg);
        gl.activeTexture(gl.TEXTURE0);
        gl.bindTexture(gl.TEXTURE_2D, handMaskTex);
        gl.uniform1i(gl.getUniformLocation(ringProg, "uHandMaskTex"), 0);
        gl.uniform1f(gl.getUniformLocation(ringProg, "uHasHandMask"), 1.0);
        gl.uniform1f(gl.getUniformLocation(ringProg, "uTime"), t);
        gl.uniform2f(gl.getUniformLocation(ringProg, "uMouse"), mouseX, mouseY);
        gl.uniform1f(gl.getUniformLocation(ringProg, "uOpacity"), 0.92);

        // Atom core tracks midground parallax (depth = 0.35)
        const atomCx = ox + 0.800 * rw + (mouseX * 0.0085 * 0.35) * rw;
        const atomCy = oy + 0.453 * rh + (mouseY * 0.0055 * 0.35) * rh;
        const fovPx = rw * 0.56;

        gl.bindBuffer(gl.ARRAY_BUFFER, ringVBO);
        const rStride = 7 * 4;
        const bindAttrib = (loc, size, offsetFloats) => {
            if (loc < 0) return;
            gl.enableVertexAttribArray(loc);
            gl.vertexAttribPointer(loc, size, gl.FLOAT, false, rStride, offsetFloats * 4);
        };
        bindAttrib(gl.getAttribLocation(ringProg, "aPos"), 2, 0);
        bindAttrib(gl.getAttribLocation(ringProg, "aSide"), 1, 2);
        bindAttrib(gl.getAttribLocation(ringProg, "aAngle"), 1, 3);
        bindAttrib(gl.getAttribLocation(ringProg, "aDepth"), 1, 4);
        bindAttrib(gl.getAttribLocation(ringProg, "aBgUv"), 2, 5);

        for (const ring of atomRings) {
            const verts = buildVolumetricRingMesh({
                centerPx: [atomCx, atomCy],
                vw,
                vh,
                radiusPx: rw * ring.radius,
                ellipseRatio: 0.56,
                halfWidthPx: Math.max(12, rw * 0.011),
                rx: ring.tiltX + t * ring.spinX + mouseY * 0.24,
                ry: ring.tiltY + t * ring.spinY + mouseX * 0.24,
                rz: ring.tiltZ + t * ring.spinZ,
                fovPx,
                segments: RING_SEGMENTS,
                bgTransform: [ox, oy, rw, rh]
            });

            gl.bufferData(gl.ARRAY_BUFFER, verts, gl.DYNAMIC_DRAW);
            gl.uniform3fv(gl.getUniformLocation(ringProg, "uPrimaryCol"), ring.primary);
            gl.uniform3fv(gl.getUniformLocation(ringProg, "uCoreCol"), ring.core);
            gl.uniform1f(gl.getUniformLocation(ringProg, "uPulseSpeed"), ring.pulseSpeed);
            gl.drawArrays(gl.TRIANGLE_STRIP, 0, (RING_SEGMENTS + 1) * 2);
        }

        if (!prefersReducedMotion) {
            requestAnimationFrame(render);
        }
    };

    requestAnimationFrame(render);
}

// -------------------------------------------------------------------------
// 6. Explore Page — Full-Page WebGL2 3D Cosmic Fly-Through, Volumetric FBM
//    Smoke & Floating 3D Holographic Neural Core
// -------------------------------------------------------------------------
function initExploreWebGLScene() {
    const canvas = document.getElementById("ambientCanvas");
    if (!canvas) return;

    const gl = canvas.getContext("webgl2", {
        alpha: false,
        antialias: true,
        powerPreference: "high-performance"
    });
    if (!gl) return;

    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    const quadVS = `#version 300 es
    in vec2 aPos;
    out vec2 vUv;
    void main() {
        vUv = aPos * 0.5 + 0.5;
        gl_Position = vec4(aPos, 0.0, 1.0);
    }`;

    const exploreBgFS = `#version 300 es
    precision highp float;

    in vec2 vUv;
    out vec4 outColor;

    uniform float uTime;
    uniform float uScroll;
    uniform vec2 uMouse;
    uniform vec2 uRes;

    float hash21(vec2 p) {
        p = fract(p * vec2(127.1, 311.7));
        p += dot(p, p + 34.45);
        return fract(p.x * p.y);
    }

    float noise2(vec2 p) {
        vec2 i = floor(p);
        vec2 f = fract(p);
        f = f * f * (3.0 - 2.0 * f);
        return mix(
            mix(hash21(i), hash21(i + vec2(1.0, 0.0)), f.x),
            mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), f.x),
            f.y
        );
    }

    float fbm(vec2 p) {
        float v = 0.0;
        float a = 0.5;
        mat2 rot = mat2(0.8, 0.6, -0.6, 0.8);
        for (int i = 0; i < 5; i++) {
            v += a * noise2(p);
            p = rot * p * 2.02 + vec2(12.3, 27.9);
            a *= 0.5;
        }
        return v;
    }

    void main() {
        vec2 asp = vec2(uRes.x / max(1.0, uRes.y), 1.0);
        vec2 p = (vUv - 0.5) * asp;
        p += uMouse * 0.04;

        // Scroll-driven depth travel through cosmic nebula
        vec2 nebUv = p * 1.9 + vec2(uTime * 0.018, -uScroll * 0.28 - uTime * 0.025);
        float f1 = fbm(nebUv);
        float f2 = fbm(nebUv * 1.55 + vec2(f1 * 1.45, -uTime * 0.04));
        float f3 = fbm(nebUv * 2.4 - vec2(f2 * 1.1) + vec2(uTime * 0.03));

        vec3 deepSpace = vec3(0.012, 0.018, 0.068);
        vec3 indigoNeb = vec3(0.11, 0.14, 0.42) * smoothstep(0.25, 0.85, f1);
        vec3 violetSmoke = vec3(0.36, 0.14, 0.58) * smoothstep(0.38, 0.88, f2) * 0.68;
        vec3 cyanWisp = vec3(0.06, 0.58, 0.78) * smoothstep(0.52, 0.92, f3) * 0.48;

        // Floating 3D holographic neural sphere + ambient glow behind the 3D rings
        vec2 corePos = vec2(sin(uScroll * 2.2) * 0.34, cos(uScroll * 1.4) * 0.08);
        vec2 dp = p - corePos;
        float coreD = length(dp);
        float coreHalo = exp(-coreD * 3.8) * 0.34;
        vec3 coreGlow = mix(vec3(0.12, 0.68, 0.96), vec3(0.56, 0.24, 0.95), 0.5 + 0.5 * sin(uTime * 0.7)) * coreHalo;

        // Subtle translucent 3D spinning holographic core sphere
        float orbRad = 0.115;
        if (coreD < orbRad) {
            float zOrb = sqrt(max(0.0, orbRad * orbRad - coreD * coreD));
            vec3 spN = normalize(vec3(dp, zOrb));
            float ry = uTime * 0.45 + uScroll * 1.6;
            float rx = uTime * 0.22;
            float cy = cos(ry), sy = sin(ry);
            vec3 rotN = vec3(spN.x * cy + spN.z * sy, spN.y, -spN.x * sy + spN.z * cy);
            float cx = cos(rx), sx = sin(rx);
            rotN = vec3(rotN.x, rotN.y * cx - rotN.z * sx, rotN.y * sx + rotN.z * cx);

            float lat = smoothstep(0.92, 0.99, abs(sin(rotN.y * 12.0)));
            float lon = smoothstep(0.92, 0.99, abs(sin(atan(rotN.z, rotN.x) * 6.0)));
            float grid = max(lat, lon);
            float fres = pow(clamp(1.0 - spN.z, 0.0, 1.0), 2.4);
            float innerEnergy = smoothstep(0.42, 0.85, fbm(rotN.xy * 4.5 + vec2(uTime * 0.25)));
            coreGlow += vec3(0.18, 0.82, 1.0) * (fres * 0.26 + grid * 0.14) + vec3(0.55, 0.28, 0.95) * innerEnergy * 0.12;
        }

        vec3 col = deepSpace + indigoNeb + violetSmoke + cyanWisp + coreGlow;
        // Subtle radial vignette for crisp card contrast
        col *= 1.0 - dot(vUv - 0.5, vUv - 0.5) * 0.45;
        outColor = vec4(col, 1.0);
    }`;

    const ringVS = `#version 300 es
    in vec2 aPos;
    in float aSide;
    in float aAngle;
    in float aDepth;
    in vec2 aBgUv;

    out float vSide;
    out float vAngle;
    out float vDepth;

    void main() {
        vSide = aSide;
        vAngle = aAngle;
        vDepth = aDepth;
        gl_Position = vec4(aPos, 0.0, 1.0);
    }`;

    const ringFS = `#version 300 es
    precision highp float;

    in float vSide;
    in float vAngle;
    in float vDepth;
    out vec4 outColor;

    uniform float uTime;
    uniform vec3 uPrimaryCol;
    uniform vec3 uCoreCol;
    uniform float uPulseSpeed;

    void main() {
        float d = abs(vSide);
        float coreBeam = exp(-d * 12.0) * 0.9;
        float innerGlow = exp(-d * 4.2) * 0.55;
        float outerHalo = exp(-d * d * 3.5) * 0.25;

        float p = pow(max(0.0, 0.5 + 0.5 * cos(vAngle - uTime * uPulseSpeed)), 18.0);
        float depthBoost = 0.45 + 0.55 * clamp(vDepth * 0.5 + 0.5, 0.0, 1.0);
        vec3 col = (uCoreCol * coreBeam * (0.85 + p * 0.7) + uPrimaryCol * (innerGlow + outerHalo)) * depthBoost * 0.48;
        outColor = vec4(col, 1.0);
    }`;

    const starVS = `#version 300 es
    in vec3 aStar;
    in float aPhase;
    in float aHue;

    uniform float uTime;
    uniform float uScroll;
    uniform vec2 uMouse;
    uniform float uScale;

    out float vAlpha;
    out float vHue;

    void main() {
        float z = fract(aStar.z - uTime * 0.025 - uScroll * 0.35);
        vec2 pos = (aStar.xy / mix(0.42, 1.45, z)) - uMouse * (0.065 * (1.0 - z));
        gl_Position = vec4(pos, 0.0, 1.0);
        gl_PointSize = clamp((1.0 - z) * 5.8 * uScale, 1.4, 8.0);

        float twinkle = 0.62 + 0.38 * sin(uTime * 2.0 + aPhase);
        float edgeFade = smoothstep(0.0, 0.14, z) * smoothstep(1.0, 0.84, z);
        vAlpha = edgeFade * twinkle * 0.72;
        vHue = aHue;
    }`;

    const starFS = `#version 300 es
    precision highp float;
    in float vAlpha;
    in float vHue;
    out vec4 outColor;

    void main() {
        vec2 c = gl_PointCoord - 0.5;
        float r2 = dot(c, c);
        if (r2 > 0.25) discard;
        float glow = exp(-r2 * 16.0);
        vec3 tint = mix(vec3(0.32, 0.86, 1.0), vec3(0.72, 0.48, 1.0), vHue);
        outColor = vec4(mix(tint, vec3(1.0), glow * 0.6) * glow * vAlpha, 1.0);
    }`;

    const bgProg = createProgram(gl, quadVS, exploreBgFS);
    const ringProg = createProgram(gl, ringVS, ringFS);
    const starProg = createProgram(gl, starVS, starFS);
    if (!bgProg || !ringProg || !starProg) return;

    const quadVBO = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, quadVBO);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);

    const ringVBO = gl.createBuffer();
    const RING_SEGMENTS = 128;

    const STAR_COUNT = 700;
    const starData = new Float32Array(STAR_COUNT * 5);
    let sSeed = 31415;
    const srand = () => {
        sSeed = (sSeed * 16807) % 2147483647;
        return (sSeed - 1) / 2147483646;
    };
    for (let i = 0; i < STAR_COUNT; i++) {
        starData[i * 5 + 0] = (srand() - 0.5) * 2.4;
        starData[i * 5 + 1] = (srand() - 0.5) * 2.4;
        starData[i * 5 + 2] = srand();
        starData[i * 5 + 3] = srand() * Math.PI * 2;
        starData[i * 5 + 4] = srand();
    }
    const starVBO = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, starVBO);
    gl.bufferData(gl.ARRAY_BUFFER, starData, gl.STATIC_DRAW);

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

    let mouseTargetX = 0, mouseTargetY = 0, mouseX = 0, mouseY = 0;
    window.addEventListener(
        "mousemove",
        (e) => {
            mouseTargetX = (e.clientX / Math.max(1, vw) - 0.5) * 2;
            mouseTargetY = (e.clientY / Math.max(1, vh) - 0.5) * 2;
        },
        { passive: true }
    );

    const coreRings = [
        { tiltX: 0.9, tiltY: 0.3, tiltZ: 0.2, spinX: 0.22, spinY: 0.45, spinZ: 0.14, rad: 0.26, speed: 1.6, primary: [0.08, 0.78, 0.98], core: [0.8, 0.98, 1.0] },
        { tiltX: -0.7, tiltY: 0.8, tiltZ: -0.5, spinX: -0.18, spinY: 0.38, spinZ: -0.20, rad: 0.24, speed: -1.8, primary: [0.78, 0.25, 0.95], core: [1.0, 0.85, 1.0] },
        { tiltX: 0.35, tiltY: -0.65, tiltZ: 1.1, spinX: 0.25, spinY: -0.35, spinZ: 0.18, rad: 0.28, speed: 1.35, primary: [0.35, 0.45, 0.98], core: [0.85, 0.92, 1.0] }
    ];

    const startTime = performance.now();
    const render = (now) => {
        const t = prefersReducedMotion ? 0 : (now - startTime) * 0.001;
        mouseX += (mouseTargetX - mouseX) * 0.05;
        mouseY += (mouseTargetY - mouseY) * 0.05;

        const maxScroll = Math.max(1, document.documentElement.scrollHeight - vh);
        const scrollNorm = window.scrollY / maxScroll;

        gl.viewport(0, 0, canvas.width, canvas.height);

        // 1. Volumetric Nebula & Fluid FBM Smoke Backdrop
        gl.disable(gl.BLEND);
        gl.useProgram(bgProg);
        gl.bindBuffer(gl.ARRAY_BUFFER, quadVBO);
        const bgPosLoc = gl.getAttribLocation(bgProg, "aPos");
        gl.enableVertexAttribArray(bgPosLoc);
        gl.vertexAttribPointer(bgPosLoc, 2, gl.FLOAT, false, 0, 0);
        gl.uniform1f(gl.getUniformLocation(bgProg, "uTime"), t);
        gl.uniform1f(gl.getUniformLocation(bgProg, "uScroll"), scrollNorm);
        gl.uniform2f(gl.getUniformLocation(bgProg, "uMouse"), mouseX, mouseY);
        gl.uniform2f(gl.getUniformLocation(bgProg, "uRes"), vw, vh);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);

        // 2. Additive 3D Starfield Fly-Through
        gl.enable(gl.BLEND);
        gl.blendFunc(gl.ONE, gl.ONE);

        gl.useProgram(starProg);
        gl.bindBuffer(gl.ARRAY_BUFFER, starVBO);
        const sStride = 5 * 4;
        const sLoc = gl.getAttribLocation(starProg, "aStar");
        const pLoc = gl.getAttribLocation(starProg, "aPhase");
        const hLoc = gl.getAttribLocation(starProg, "aHue");
        gl.enableVertexAttribArray(sLoc);
        gl.vertexAttribPointer(sLoc, 3, gl.FLOAT, false, sStride, 0);
        gl.enableVertexAttribArray(pLoc);
        gl.vertexAttribPointer(pLoc, 1, gl.FLOAT, false, sStride, 3 * 4);
        gl.enableVertexAttribArray(hLoc);
        gl.vertexAttribPointer(hLoc, 1, gl.FLOAT, false, sStride, 4 * 4);
        gl.uniform1f(gl.getUniformLocation(starProg, "uTime"), t);
        gl.uniform1f(gl.getUniformLocation(starProg, "uScroll"), scrollNorm);
        gl.uniform2f(gl.getUniformLocation(starProg, "uMouse"), mouseX, mouseY);
        gl.uniform1f(gl.getUniformLocation(starProg, "uScale"), dpr);
        gl.drawArrays(gl.POINTS, 0, STAR_COUNT);

        // 3. Floating 3D Volumetric Neural Hologram Core
        gl.useProgram(ringProg);
        gl.uniform1f(gl.getUniformLocation(ringProg, "uTime"), t);

        const minDim = Math.min(vw, vh);
        const cx = vw * 0.5 + Math.sin(scrollNorm * 2.2) * vh * 0.34 - mouseX * 0.04 * vh;
        const cy = vh * 0.5 - Math.cos(scrollNorm * 1.4) * vh * 0.08 + mouseY * 0.04 * vh;

        gl.bindBuffer(gl.ARRAY_BUFFER, ringVBO);
        const rStride = 7 * 4;
        const bindAttrib = (loc, size, offsetFloats) => {
            if (loc < 0) return;
            gl.enableVertexAttribArray(loc);
            gl.vertexAttribPointer(loc, size, gl.FLOAT, false, rStride, offsetFloats * 4);
        };
        bindAttrib(gl.getAttribLocation(ringProg, "aPos"), 2, 0);
        bindAttrib(gl.getAttribLocation(ringProg, "aSide"), 1, 2);
        bindAttrib(gl.getAttribLocation(ringProg, "aAngle"), 1, 3);
        bindAttrib(gl.getAttribLocation(ringProg, "aDepth"), 1, 4);
        bindAttrib(gl.getAttribLocation(ringProg, "aBgUv"), 2, 5);

        for (const ring of coreRings) {
            const verts = buildVolumetricRingMesh({
                centerPx: [cx, cy],
                vw,
                vh,
                radiusPx: minDim * ring.rad,
                ellipseRatio: 0.65,
                halfWidthPx: Math.max(14, minDim * 0.018),
                rx: ring.tiltX + t * ring.spinX + scrollNorm * 1.4 + mouseY * 0.28,
                ry: ring.tiltY + t * ring.spinY + scrollNorm * 1.1 + mouseX * 0.28,
                rz: ring.tiltZ + t * ring.spinZ,
                fovPx: minDim * 0.9,
                segments: RING_SEGMENTS
            });

            gl.bufferData(gl.ARRAY_BUFFER, verts, gl.DYNAMIC_DRAW);
            gl.uniform3fv(gl.getUniformLocation(ringProg, "uPrimaryCol"), ring.primary);
            gl.uniform3fv(gl.getUniformLocation(ringProg, "uCoreCol"), ring.core);
            gl.uniform1f(gl.getUniformLocation(ringProg, "uPulseSpeed"), ring.speed);
            gl.drawArrays(gl.TRIANGLE_STRIP, 0, (RING_SEGMENTS + 1) * 2);
        }

        if (!prefersReducedMotion) {
            requestAnimationFrame(render);
        }
    };

    requestAnimationFrame(render);
}

// =========================================================================
// EchoMind AI — Animated Electrical Circuit Motherboard Background
// Pure linear electrical current flowing along motherboard PCB traces
// (zero floating circles, zero round dot particles, zero circular rings):
//  0. Deep black & midnight-blue macro PCB texture with square SMD pads
//  1. Central silicon microprocessor die with crisp rectangular edge pins
//  2. 56+ branching orthogonal/45° PCB circuit traces
//  3. Linear electric-blue & cyan current streaks sliding along trace paths
//  4. 3D raised SMD components with subtle depth lighting
//  5. AI State Machine: idle | thinking | generating | completed | error
// =========================================================================

window.EchoMindChatScene = (function () {
    const api = {
        setState: () => { },
        setThinking: () => { },
        pulseToken: () => { },
        pulseReply: () => { },
        setError: () => { },
        pulseType: () => { },
        setVoiceState: () => { },
        setHasConversation: () => { }
    };

    const TRACE_COUNT = 56;

    function createRng(seed) {
        let s = seed >>> 0;
        return () => {
            s = (s * 1664525 + 1013904223) >>> 0;
            return s / 4294967296;
        };
    }

    /**
     * Build deterministic orthogonal + 45-degree PCB trace paths radiating
     * outward from all 4 sides of the central microprocessor chip.
     */
    function buildCircuitNetwork(boardSpan, chipHalf) {
        const rand = createRng(20261214);
        const traces = [];
        const perSide = Math.floor(TRACE_COUNT / 4);

        for (let side = 0; side < 4; side++) {
            for (let i = 0; i < perSide; i++) {
                const frac = (i + 0.5) / perSide;
                const spread = (frac - 0.5) * chipHalf * 1.76;
                const pinJitter = (rand() - 0.5) * 0.03;

                let sx = 0, sy = 0, dx = 0, dy = 0, px = 0, py = 0;
                if (side === 0) { sx = spread + pinJitter; sy = chipHalf; dx = 0; dy = 1; px = 1; py = 0; }
                else if (side === 1) { sx = chipHalf; sy = spread + pinJitter; dx = 1; dy = 0; px = 0; py = 1; }
                else if (side === 2) { sx = spread + pinJitter; sy = -chipHalf; dx = 0; dy = -1; px = 1; py = 0; }
                else { sx = -chipHalf; sy = spread + pinJitter; dx = -1; dy = 0; px = 0; py = 1; }

                const fanSign = spread >= 0 ? 1 : -1;
                const pts = [{ x: sx, y: sy }];

                // Seg 1: exit cleanly perpendicular from chip pin
                const l1 = 0.25 + rand() * 0.85 + Math.abs(frac - 0.5) * 0.55;
                let cx = sx + dx * l1;
                let cy = sy + dy * l1;
                pts.push({ x: cx, y: cy });

                // Seg 2: 45-degree PCB chamfer fan-out
                const diag = 0.45 + rand() * 1.15;
                const lateralBias = (0.42 + rand() * 0.95) * fanSign;
                cx += dx * diag + px * diag * lateralBias;
                cy += dy * diag + py * diag * lateralBias;
                pts.push({ x: cx, y: cy });

                // Seg 3: straight run across mid-board
                const l3 = 0.95 + rand() * 2.2;
                cx += dx * l3;
                cy += dy * l3;
                pts.push({ x: cx, y: cy });

                // Seg 4: optional secondary 45-degree jog + terminal run
                if (rand() > 0.30) {
                    const jog = 0.45 + rand() * 0.95;
                    const jDir = rand() > 0.4 ? fanSign : -fanSign;
                    cx += dx * jog + px * jog * 0.85 * jDir;
                    cy += dy * jog + py * jog * 0.85 * jDir;
                    pts.push({ x: cx, y: cy });
                }

                const lEnd = Math.min(boardSpan * 0.42, 0.85 + rand() * 1.9);
                cx += dx * lEnd;
                cy += dy * lEnd;
                pts.push({ x: cx, y: cy });

                const cumLen = [0];
                let totalLen = 0;
                for (let k = 1; k < pts.length; k++) {
                    totalLen += Math.hypot(pts[k].x - pts[k - 1].x, pts[k].y - pts[k - 1].y);
                    cumLen.push(totalLen);
                }

                traces.push({
                    pts,
                    cumLen,
                    totalLen: Math.max(0.01, totalLen),
                    phase: rand(),
                    speedScale: 0.78 + rand() * 0.52,
                    colorMix: rand()
                });
            }
        }
        return traces;
    }

    /**
     * Extract polyline sub-segment along exact trace path from normalized tStart to tEnd.
     * Ensures electric current streaks bend cleanly around 45°/90° corners with zero circles.
     */
    function sampleTracePoint(trace, normT) {
        const dist = Math.max(0, Math.min(1, normT)) * trace.totalLen;
        const { pts, cumLen } = trace;
        for (let i = 1; i < pts.length; i++) {
            if (dist <= cumLen[i] || i === pts.length - 1) {
                const segStart = cumLen[i - 1];
                const segSpan = Math.max(0.0001, cumLen[i] - segStart);
                const f = Math.max(0, Math.min(1, (dist - segStart) / segSpan));
                return {
                    x: pts[i - 1].x + (pts[i].x - pts[i - 1].x) * f,
                    y: pts[i - 1].y + (pts[i].y - pts[i - 1].y) * f
                };
            }
        }
        const last = pts[pts.length - 1];
        return { x: last.x, y: last.y };
    }

    /**
     * Bake a crisp, watermark-free high-res PCB substrate texture using strictly
     * orthogonal/45° copper traces and rectangular SMD solder pads (no circles).
     */
    function makePcbSubstrateTexture(traces, boardSpan, chipHalf, size) {
        const c = document.createElement("canvas");
        c.width = size;
        c.height = size;
        const g = c.getContext("2d");

        const toPx = (wx, wy) => [
            ((wx / boardSpan) + 0.5) * size,
            (0.5 - (wy / boardSpan)) * size
        ];

        // Deep black & midnight-blue motherboard base
        const bgGrad = g.createRadialGradient(size * 0.5, size * 0.5, size * 0.04, size * 0.5, size * 0.5, size * 0.65);
        bgGrad.addColorStop(0.0, "#07183c");
        bgGrad.addColorStop(0.28, "#040d26");
        bgGrad.addColorStop(0.62, "#020716");
        bgGrad.addColorStop(1.0, "#01030a");
        g.fillStyle = bgGrad;
        g.fillRect(0, 0, size, size);

        // Subtle PCB micro-grid
        g.strokeStyle = "rgba(37, 99, 235, 0.045)";
        g.lineWidth = 1;
        const step = size / 64;
        for (let i = 0; i <= 64; i++) {
            const p = i * step;
            g.beginPath(); g.moveTo(p, 0); g.lineTo(p, size); g.stroke();
            g.beginPath(); g.moveTo(0, p); g.lineTo(size, p); g.stroke();
        }

        // Dense fine micro-PCB routing traces radiating from the central processor
        const rand = createRng(99173);
        g.lineCap = "square";
        g.lineJoin = "miter";
        for (let i = 0; i < 160; i++) {
            const ang = (i / 160) * Math.PI * 2 + (rand() - 0.5) * 0.03;
            const r0 = (chipHalf * 1.05 + rand() * 0.5) * (size / boardSpan);
            const r1 = r0 + (0.9 + rand() * 4.5) * (size / boardSpan);
            const cx = size * 0.5 + Math.cos(ang) * r0;
            const cy = size * 0.5 + Math.sin(ang) * r0;
            const mx = size * 0.5 + Math.cos(ang) * ((r0 + r1) * 0.55);
            const my = size * 0.5 + Math.sin(ang) * ((r0 + r1) * 0.55);
            const ex = size * 0.5 + Math.cos(ang + (rand() - 0.5) * 0.12) * r1;
            const ey = size * 0.5 + Math.sin(ang + (rand() - 0.5) * 0.12) * r1;

            g.strokeStyle = rand() > 0.25 ? "rgba(56, 189, 248, 0.13)" : "rgba(139, 92, 246, 0.09)";
            g.lineWidth = Math.max(1, size / 1100);
            g.beginPath();
            g.moveTo(cx, cy);
            g.lineTo(mx, my);
            g.lineTo(ex, ey);
            g.stroke();

            // Tiny rectangular terminal solder pad
            const padSz = Math.max(2.2, size / 560);
            g.fillStyle = rand() > 0.8 ? "rgba(251, 191, 36, 0.28)" : "rgba(34, 211, 238, 0.28)";
            g.fillRect(ex - padSz * 0.5, ey - padSz * 0.5, padSz, padSz);
        }

        // Rectangular SMD pin-pad arrays in board quadrants
        const clusters = [
            { x: -3.2, y: -2.5, cols: 6, rows: 5 },
            { x: 2.9, y: 2.5, cols: 6, rows: 4 },
            { x: -3.3, y: 2.3, cols: 5, rows: 4 },
            { x: 3.1, y: -2.3, cols: 5, rows: 5 }
        ];
        const smdPad = Math.max(3.2, size / 360);
        for (const cl of clusters) {
            for (let r = 0; r < cl.rows; r++) {
                for (let col = 0; col < cl.cols; col++) {
                    const [px, py] = toPx(cl.x + col * 0.24, cl.y + r * 0.24);
                    g.fillStyle = (r + col) % 3 === 0 ? "rgba(253, 224, 71, 0.30)" : "rgba(56, 189, 248, 0.30)";
                    g.fillRect(px - smdPad * 0.5, py - smdPad * 0.5, smdPad, smdPad);
                }
            }
        }

        // Copper backing for hero circuit traces + square solder pads
        const endPad = Math.max(3.4, size / 340);
        for (const tr of traces) {
            g.strokeStyle = "rgba(14, 165, 233, 0.24)";
            g.lineWidth = Math.max(1.8, size / 560);
            g.beginPath();
            tr.pts.forEach((pt, idx) => {
                const [px, py] = toPx(pt.x, pt.y);
                if (idx === 0) g.moveTo(px, py);
                else g.lineTo(px, py);
            });
            g.stroke();

            const lastPt = tr.pts[tr.pts.length - 1];
            const [lx, ly] = toPx(lastPt.x, lastPt.y);
            g.fillStyle = "rgba(103, 232, 249, 0.42)";
            g.fillRect(lx - endPad * 0.5, ly - endPad * 0.5, endPad, endPad);
        }

        const tex = new THREE.CanvasTexture(c);
        tex.anisotropy = 4;
        tex.needsUpdate = true;
        return tex;
    }

    function initThreeFallback(canvas, prefersReducedMotion, initialState) {
        if (typeof THREE === "undefined") {
            return initChat2DFallback(canvas, prefersReducedMotion, initialState);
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
            return initChat2DFallback(canvas, prefersReducedMotion, initialState);
        }

        const isMobile = window.innerWidth < 768;
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, isMobile ? 1.35 : 1.75));

        const scene = new THREE.Scene();
        let vw = window.innerWidth;
        let vh = Math.max(1, window.innerHeight);

        const camera = new THREE.PerspectiveCamera(40, vw / vh, 0.1, 100);
        camera.position.set(0, -1.65, 9.4);
        camera.lookAt(0, 0.15, 0);

        const boardGroup = new THREE.Group();
        boardGroup.rotation.x = -0.78;
        boardGroup.rotation.z = 0.42;
        boardGroup.position.set(0.08, -0.05, 0);
        scene.add(boardGroup);

        const BOARD_SPAN = 32.0;
        const CHIP_HALF = 1.48;
        const traces = buildCircuitNetwork(BOARD_SPAN, CHIP_HALF);

        // -----------------------------------------------------------------
        // Layer 0: Baked Midnight-Blue PCB Substrate (Zero Circular Waves)
        // -----------------------------------------------------------------
        const pcbTex = makePcbSubstrateTexture(traces, BOARD_SPAN, CHIP_HALF, isMobile ? 1024 : 2048);
        const boardMat = new THREE.ShaderMaterial({
            uniforms: {
                uTex: { value: pcbTex },
                uEnergy: { value: 0.16 },
                uSurge: { value: 0.0 }
            },
            vertexShader: `
            varying vec2 vUv;
            varying vec2 vBoardPos;
            void main() {
                vUv = uv;
                vBoardPos = position.xy;
                gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
            }`,
            fragmentShader: `
            precision highp float;
            varying vec2 vUv;
            varying vec2 vBoardPos;
            uniform sampler2D uTex;
            uniform float uEnergy;
            uniform float uSurge;

            void main() {
                vec3 col = texture2D(uTex, vUv).rgb;
                // Square/Manhattan processor field illumination (matches chip geometry cleanly)
                float boxDist = max(abs(vBoardPos.x), abs(vBoardPos.y));
                float chipGlow = exp(-boxDist * boxDist * 0.14) * (0.24 + uEnergy * 0.48 + uSurge * 0.28);
                col += mix(vec3(0.06, 0.42, 0.94), vec3(0.14, 0.82, 1.0), uEnergy * 0.65) * chipGlow;

                // Subtle purple outer edge accent
                float edgeMask = smoothstep(4.2, 11.0, boxDist);
                col += vec3(0.24, 0.08, 0.48) * edgeMask * (0.05 + uEnergy * 0.06);

                // Balanced dark edge vignette for message legibility
                float edgeVig = 1.0 - smoothstep(5.5, 14.0, length(vBoardPos)) * 0.65;
                col *= edgeVig;

                gl_FragColor = vec4(col, 1.0);
            }`
        });

        const boardMesh = new THREE.Mesh(new THREE.PlaneGeometry(BOARD_SPAN, BOARD_SPAN), boardMat);
        boardMesh.position.z = 0;
        boardGroup.add(boardMesh);

        // -----------------------------------------------------------------
        // Layer 1: Central Microprocessor IC Chip + Rectangular Edge Pins
        // -----------------------------------------------------------------
        const cpuGroup = new THREE.Group();
        boardGroup.add(cpuGroup);

        const cpuBase = new THREE.Mesh(
            new THREE.BoxGeometry(CHIP_HALF * 2.02, CHIP_HALF * 2.02, 0.12),
            new THREE.MeshBasicMaterial({ color: 0x091636 })
        );
        cpuBase.position.z = 0.06;
        cpuGroup.add(cpuBase);

        const cpuTopMat = new THREE.ShaderMaterial({
            uniforms: {
                uTime: { value: 0.0 },
                uEnergy: { value: 0.16 },
                uSurge: { value: 0.0 }
            },
            vertexShader: `
            varying vec2 vUv;
            void main() {
                vUv = uv;
                gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
            }`,
            fragmentShader: `
            precision highp float;
            varying vec2 vUv;
            uniform float uTime;
            uniform float uEnergy;
            uniform float uSurge;

            void main() {
                float diag = smoothstep(0.0, 1.0, (vUv.x * 0.65 + (1.0 - vUv.y) * 0.35));
                vec3 col = mix(vec3(0.03, 0.06, 0.15), vec3(0.07, 0.14, 0.30), diag);

                // Crisp square perimeter bevel edge glowing cleanly with CPU load
                vec2 edge = min(vUv, 1.0 - vUv);
                float minE = min(edge.x, edge.y);
                float rim = 1.0 - smoothstep(0.0, 0.038, minE);
                float pulse = 0.72 + 0.28 * sin(uTime * (2.2 + uEnergy * 3.2));
                col += vec3(0.16, 0.80, 1.0) * rim * (0.35 + uEnergy * 0.72 + uSurge * 0.45) * pulse;

                // Subtle square inner die bus lines during active thinking/generation
                float innerGrid = step(0.96, max(fract(vUv.x * 8.0), fract(vUv.y * 8.0))) * step(0.14, minE);
                col += vec3(0.16, 0.72, 1.0) * innerGrid * (0.04 + uEnergy * 0.16 + uSurge * 0.14);

                gl_FragColor = vec4(col, 1.0);
            }`
        });
        const cpuDie = new THREE.Mesh(new THREE.BoxGeometry(CHIP_HALF * 1.84, CHIP_HALF * 1.84, 0.16), cpuTopMat);
        cpuDie.position.z = 0.16;
        cpuGroup.add(cpuDie);

        // Crisp rectangular IC contact pin bars along all 4 sides (zero circular sprites)
        const PINS_PER_SIDE = 24;
        const pinPositions = [];
        for (let side = 0; side < 4; side++) {
            for (let i = 0; i < PINS_PER_SIDE; i++) {
                const s = ((i + 0.5) / PINS_PER_SIDE - 0.5) * CHIP_HALF * 1.78;
                if (side === 0) pinPositions.push(s, CHIP_HALF * 0.96, 0.08, s, CHIP_HALF * 1.06, 0.04);
                else if (side === 1) pinPositions.push(CHIP_HALF * 0.96, s, 0.08, CHIP_HALF * 1.06, s, 0.04);
                else if (side === 2) pinPositions.push(s, -CHIP_HALF * 0.96, 0.08, s, -CHIP_HALF * 1.06, 0.04);
                else pinPositions.push(-CHIP_HALF * 0.96, s, 0.08, -CHIP_HALF * 1.06, s, 0.04);
            }
        }
        const pinLineGeo = new THREE.BufferGeometry();
        pinLineGeo.setAttribute("position", new THREE.Float32BufferAttribute(pinPositions, 3));
        const pinLineMat = new THREE.LineBasicMaterial({
            color: 0x38bdf8,
            transparent: true,
            blending: THREE.AdditiveBlending,
            opacity: 0.48
        });
        cpuGroup.add(new THREE.LineSegments(pinLineGeo, pinLineMat));

        // -----------------------------------------------------------------
        // Layer 2: 3D Raised SMD Capacitors, Inductors & Peripheral Modules
        // -----------------------------------------------------------------
        const smdRand = createRng(4117);
        const smdDarkMat = new THREE.MeshBasicMaterial({ color: 0x060c1f });
        const smdCapMat = new THREE.MeshBasicMaterial({ color: 0x0c1b42 });
        const smdTrimMat = new THREE.MeshBasicMaterial({ color: 0x1e40af, transparent: true, opacity: 0.55 });

        for (let i = 0; i < 28; i++) {
            const ang = (i / 28) * Math.PI * 2 + (smdRand() - 0.5) * 0.22;
            const dist = CHIP_HALF * 2.15 + smdRand() * 4.4;
            const bx = Math.cos(ang) * dist;
            const by = Math.sin(ang) * dist;
            const w = 0.24 + smdRand() * 0.65;
            const d = 0.24 + smdRand() * 0.65;
            const h = 0.16 + smdRand() * 0.55;

            const block = new THREE.Mesh(
                new THREE.BoxGeometry(w, d, h),
                i % 3 === 0 ? smdCapMat : smdDarkMat
            );
            block.position.set(bx, by, h * 0.5);
            boardGroup.add(block);

            if (i % 4 === 0) {
                const capTop = new THREE.Mesh(new THREE.BoxGeometry(w * 0.92, d * 0.92, 0.02), smdTrimMat);
                capTop.position.set(bx, by, h + 0.01);
                boardGroup.add(capTop);
            }
        }

        // -----------------------------------------------------------------
        // Layer 3: Pure Linear Electrical Current Flowing Through PCB Traces
        // -----------------------------------------------------------------
        const segPositions = [];
        const segProgress = [];
        const segPhase = [];

        for (const tr of traces) {
            for (let i = 1; i < tr.pts.length; i++) {
                const p0 = tr.pts[i - 1];
                const p1 = tr.pts[i];
                const prog0 = tr.cumLen[i - 1] / tr.totalLen;
                const prog1 = tr.cumLen[i] / tr.totalLen;
                segPositions.push(p0.x, p0.y, 0.032, p1.x, p1.y, 0.032);
                segProgress.push(prog0, prog1);
                segPhase.push(tr.phase, tr.phase);
            }
        }

        const traceGeo = new THREE.BufferGeometry();
        traceGeo.setAttribute("position", new THREE.Float32BufferAttribute(segPositions, 3));
        traceGeo.setAttribute("aProgress", new THREE.Float32BufferAttribute(segProgress, 1));
        traceGeo.setAttribute("aPhase", new THREE.Float32BufferAttribute(segPhase, 1));

        const traceMat = new THREE.ShaderMaterial({
            uniforms: {
                uEnergy: { value: 0.16 },
                uSurge: { value: 0.0 },
                uFlowOffset: { value: 0.0 }
            },
            transparent: true,
            blending: THREE.AdditiveBlending,
            depthWrite: false,
            vertexShader: `
            attribute float aProgress;
            attribute float aPhase;
            varying float vProg;
            varying float vPhase;
            void main() {
                vProg = aProgress;
                vPhase = aPhase;
                gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
            }`,
            fragmentShader: `
            precision highp float;
            varying float vProg;
            varying float vPhase;
            uniform float uEnergy;
            uniform float uSurge;
            uniform float uFlowOffset;

            void main() {
                // Continuous electric current streaks traveling cleanly along each PCB trace
                float w1 = pow(max(0.0, sin((vProg * 2.6 - uFlowOffset + vPhase) * 6.28318)), 11.0);
                float w2 = pow(max(0.0, sin((vProg * 1.4 - uFlowOffset * 0.72 + vPhase * 1.9) * 6.28318)), 14.0);
                float baseTrace = 0.09 + uEnergy * 0.24;
                float current = (w1 * (0.16 + uEnergy * 0.86) + w2 * (0.10 + uSurge * 0.80)) * (1.0 - vProg * 0.35);

                vec3 col = mix(vec3(0.14, 0.56, 0.98), vec3(0.32, 0.95, 1.0), clamp(w1 + w2 * uSurge, 0.0, 1.0));
                float alpha = clamp(baseTrace + current, 0.0, 0.96) * (1.0 - smoothstep(0.76, 1.0, vProg) * 0.42);
                gl_FragColor = vec4(col, alpha);
            }`
        });
        boardGroup.add(new THREE.LineSegments(traceGeo, traceMat));

        // Additional Bright Linear Current Streaks Bending Along Exact PCB Corners (No Circles!)
        const STREAK_COUNT = isMobile ? 42 : 84;
        const STREAK_SUBS = 4; // 4 mini line segments per streak so it bends cleanly at 45° corners
        const streakPos = new Float32Array(STREAK_COUNT * STREAK_SUBS * 2 * 3);
        const streakCol = new Float32Array(STREAK_COUNT * STREAK_SUBS * 2 * 3);
        const streakMeta = [];
        const sRand = createRng(7331);
        for (let i = 0; i < STREAK_COUNT; i++) {
            streakMeta.push({
                traceIdx: i % traces.length,
                t: sRand(),
                speed: 0.16 + sRand() * 0.22,
                len: 0.075 + sRand() * 0.065,
                isCyan: sRand() > 0.25
            });
        }
        const streakGeo = new THREE.BufferGeometry();
        streakGeo.setAttribute("position", new THREE.BufferAttribute(streakPos, 3));
        streakGeo.setAttribute("color", new THREE.BufferAttribute(streakCol, 3));
        const streakLines = new THREE.LineSegments(
            streakGeo,
            new THREE.LineBasicMaterial({
                vertexColors: true,
                transparent: true,
                blending: THREE.AdditiveBlending,
                depthWrite: false
            })
        );
        boardGroup.add(streakLines);

        const cssBg = document.querySelector(".chat-bg-fallback");
        if (cssBg) cssBg.classList.add("webgl-active");

        const handleResize = () => {
            vw = window.innerWidth;
            vh = Math.max(1, window.innerHeight);
            camera.aspect = vw / vh;
            camera.updateProjectionMatrix();
            renderer.setSize(vw, vh, false);
        };
        window.addEventListener("resize", handleResize);
        renderer.setSize(vw, vh, false);

        // -----------------------------------------------------------------
        // AI Response Animation State Machine
        // States: "idle" | "thinking" | "generating" | "completed" | "error"
        // -----------------------------------------------------------------
        let aiState = initialState || "idle";
        let energyLevel = 0.16;
        let flowSpeed = 0.30;
        let flowOffset = 0.0;
        let surgeBoost = 0.0;
        let nextSurgeIn = 1.5;
        let completedTimer = 0.0;

        let mouseNormX = 0;
        let mouseNormY = 0;
        let smoothMouseX = 0;
        let smoothMouseY = 0;
        let typeBoost = 0;
        let voiceState = "idle";
        let targetVoiceLevel = 0;
        let smoothVoiceLevel = 0;
        let disposed = false;
        let rafId = 0;

        const applyState = (nextState) => {
            const normalized = String(nextState || "idle").toLowerCase();
            if (!["idle", "thinking", "generating", "completed", "error"].includes(normalized)) return;
            aiState = normalized;

            if (normalized === "thinking") {
                completedTimer = 0;
                surgeBoost = Math.max(surgeBoost, 0.72);
                nextSurgeIn = 1.1;
            } else if (normalized === "generating") {
                completedTimer = 0;
                surgeBoost = Math.max(surgeBoost, 0.6);
            } else if (normalized === "completed") {
                completedTimer = 1.45;
                surgeBoost = Math.max(surgeBoost, 0.85);
            } else if (normalized === "error") {
                completedTimer = 0.35;
                surgeBoost = 0.0;
            }
        };
        applyState(aiState);

        const handlePointerXY = (clientX, clientY) => {
            mouseNormX = Math.max(-1, Math.min(1, (clientX / Math.max(1, vw) - 0.5) * 2));
            mouseNormY = Math.max(-1, Math.min(1, (clientY / Math.max(1, vh) - 0.5) * 2));
        };
        const onPointerMove = (e) => handlePointerXY(e.clientX, e.clientY);
        const onTouchMove = (e) => {
            if (e.touches && e.touches[0]) handlePointerXY(e.touches[0].clientX, e.touches[0].clientY);
        };
        const onMouseLeave = () => {
            mouseNormX *= 0.25;
            mouseNormY *= 0.25;
        };
        window.addEventListener("pointermove", onPointerMove, { passive: true });
        window.addEventListener("touchmove", onTouchMove, { passive: true });
        document.addEventListener("mouseleave", onMouseLeave, { passive: true });

        let prevSec = performance.now() * 0.001;
        const startSec = prevSec;

        const animate = () => {
            if (disposed) return;
            if (document.hidden) {
                prevSec = performance.now() * 0.001;
                if (!prefersReducedMotion) rafId = requestAnimationFrame(animate);
                return;
            }

            const nowSec = performance.now() * 0.001;
            const t = prefersReducedMotion ? 0 : nowSec - startSec;
            const dt = Math.min(0.05, Math.max(0.001, nowSec - prevSec));
            prevSec = nowSec;

            if (aiState === "completed" || aiState === "error") {
                completedTimer -= dt;
                if (completedTimer <= 0) {
                    applyState("idle");
                    if (document.body) document.body.setAttribute("data-ai-state", "idle");
                }
            }

            const voiceThinking = voiceState === "thinking" ? 1 : 0;
            const voiceActive = voiceState === "speaking" || voiceState === "listening" ? smoothVoiceLevel : 0;

            let targetEnergy = 0.16 + typeBoost * 0.18 + voiceActive * 0.35;
            let targetSpeed = 0.30 + typeBoost * 0.25 + voiceActive * 0.65;
            if (aiState === "thinking" || voiceThinking) {
                targetEnergy = 0.85;
                targetSpeed = 2.0;
            } else if (aiState === "generating") {
                targetEnergy = 1.0;
                targetSpeed = 2.4;
            } else if (aiState === "completed") {
                const frac = Math.max(0, completedTimer / 1.45);
                targetEnergy = 0.16 + frac * 0.55;
                targetSpeed = 0.30 + frac * 1.15;
            } else if (aiState === "error") {
                targetEnergy = 0.12;
                targetSpeed = 0.22;
            }

            const rampRate = aiState === "error" ? 0.18 : (aiState === "completed" ? 0.035 : 0.075);
            energyLevel += (targetEnergy - energyLevel) * rampRate;
            flowSpeed += (targetSpeed - flowSpeed) * rampRate;
            flowOffset = (flowOffset + dt * flowSpeed * 0.55) % 1000.0;

            typeBoost = Math.max(0, typeBoost - dt * 2.1);
            smoothVoiceLevel += (targetVoiceLevel - smoothVoiceLevel) * 0.2;
            smoothMouseX += (mouseNormX - smoothMouseX) * 0.10;
            smoothMouseY += (mouseNormY - smoothMouseY) * 0.10;

            if (aiState === "thinking" || aiState === "generating") {
                nextSurgeIn -= dt;
                if (nextSurgeIn <= 0) {
                    surgeBoost = 0.95;
                    nextSurgeIn = aiState === "generating" ? 1.15 : 1.55;
                }
            }
            surgeBoost = Math.max(0, surgeBoost - dt * 0.95);

            boardGroup.rotation.x = -0.78 - smoothMouseY * 0.035;
            boardGroup.rotation.z = 0.42 + smoothMouseX * 0.045;
            camera.position.x = smoothMouseX * 0.30 + Math.sin(t * 0.22) * 0.05;
            camera.position.y = -1.65 - smoothMouseY * 0.18 + Math.cos(t * 0.18) * 0.035;
            camera.lookAt(0, 0.15, 0);

            boardMat.uniforms.uEnergy.value = energyLevel;
            boardMat.uniforms.uSurge.value = surgeBoost;

            cpuTopMat.uniforms.uTime.value = t;
            cpuTopMat.uniforms.uEnergy.value = energyLevel;
            cpuTopMat.uniforms.uSurge.value = surgeBoost;

            pinLineMat.opacity = Math.min(0.95, 0.32 + energyLevel * 0.50 + surgeBoost * 0.22);

            traceMat.uniforms.uEnergy.value = energyLevel;
            traceMat.uniforms.uSurge.value = surgeBoost;
            traceMat.uniforms.uFlowOffset.value = flowOffset;

            // Update linear electric current streaks sliding along trace segments
            const sPos = streakGeo.attributes.position;
            const sCol = streakGeo.attributes.color;
            let vIdx = 0;
            for (let i = 0; i < STREAK_COUNT; i++) {
                const sm = streakMeta[i];
                const tr = traces[sm.traceIdx];
                sm.t = (sm.t + dt * sm.speed * tr.speedScale * flowSpeed) % 1.0;

                for (let sub = 0; sub < STREAK_SUBS; sub++) {
                    const f0 = sub / STREAK_SUBS;
                    const f1 = (sub + 1) / STREAK_SUBS;
                    const t0 = Math.max(0, Math.min(1, sm.t - sm.len * (1 - f0)));
                    const t1 = Math.max(0, Math.min(1, sm.t - sm.len * (1 - f1)));
                    const p0 = sampleTracePoint(tr, t0);
                    const p1 = sampleTracePoint(tr, t1);

                    // Brightest at the leading head of the current streak, tapering cleanly at the tail
                    const headFade = Math.sin(sm.t * Math.PI);
                    const lum0 = f0 * (0.28 + energyLevel * 0.85 + surgeBoost * 0.35) * headFade;
                    const lum1 = f1 * (0.28 + energyLevel * 0.85 + surgeBoost * 0.35) * headFade;

                    sPos.setXYZ(vIdx, p0.x, p0.y, 0.042);
                    sPos.setXYZ(vIdx + 1, p1.x, p1.y, 0.042);

                    if (sm.isCyan) {
                        sCol.setXYZ(vIdx, 0.22 * lum0, 0.92 * lum0, 1.0 * lum0);
                        sCol.setXYZ(vIdx + 1, 0.36 * lum1, 0.96 * lum1, 1.0 * lum1);
                    } else {
                        sCol.setXYZ(vIdx, 0.16 * lum0, 0.62 * lum0, 1.0 * lum0);
                        sCol.setXYZ(vIdx + 1, 0.24 * lum1, 0.78 * lum1, 1.0 * lum1);
                    }
                    vIdx += 2;
                }
            }
            sPos.needsUpdate = true;
            sCol.needsUpdate = true;

            renderer.render(scene, camera);

            if (!prefersReducedMotion && !disposed) {
                rafId = requestAnimationFrame(animate);
            }
        };

        rafId = requestAnimationFrame(animate);

        return {
            applyState,
            pulseToken: () => {
                if (aiState !== "generating") applyState("generating");
                surgeBoost = Math.min(1.0, surgeBoost + 0.14);
            },
            pulseType: () => {
                typeBoost = Math.min(1.0, typeBoost + 0.32);
            },
            setVoiceState: (stateName, level) => {
                voiceState = stateName || "idle";
                if (typeof level === "number" && Number.isFinite(level)) {
                    targetVoiceLevel = Math.max(0, Math.min(1, level));
                } else if (voiceState === "idle") {
                    targetVoiceLevel = 0;
                }
            },
            dispose: () => {
                if (disposed) return;
                disposed = true;
                if (rafId) cancelAnimationFrame(rafId);
                window.removeEventListener("resize", handleResize);
                window.removeEventListener("pointermove", onPointerMove);
                window.removeEventListener("touchmove", onTouchMove);
                document.removeEventListener("mouseleave", onMouseLeave);
                if (cssBg) cssBg.classList.remove("webgl-active");
                try {
                    renderer.dispose();
                } catch (_e) { }
            }
        };
    }

    // -----------------------------------------------------------------
    // Canvas 2D Motherboard Fallback (Linear Current Streaks, Zero Circles)
    // -----------------------------------------------------------------
    function initChat2DFallback(canvas, prefersReducedMotion, initialState) {
        const ctx = canvas.getContext("2d");
        if (!ctx) return { applyState: () => { }, pulseToken: () => { }, pulseType: () => { }, setVoiceState: () => { }, dispose: () => { } };

        let vw = 0, vh = 0, dpr = 1;
        let disposed = false;
        let rafId = 0;
        const resize = () => {
            vw = window.innerWidth;
            vh = Math.max(1, window.innerHeight);
            dpr = Math.min(window.devicePixelRatio || 1, 2);
            canvas.width = Math.floor(vw * dpr);
            canvas.height = Math.floor(vh * dpr);
        };
        resize();
        window.addEventListener("resize", resize);

        const traces = buildCircuitNetwork(16, 1.25);
        const streaks = Array.from({ length: 48 }, (_, i) => ({
            traceIdx: i % traces.length,
            t: Math.random(),
            speed: 0.18 + Math.random() * 0.2,
            len: 0.09
        }));

        let aiState = initialState || "idle";
        let energy = 0.16;
        let speed = 0.30;
        let completedTimer = 0;

        const applyState = (next) => {
            aiState = String(next || "idle").toLowerCase();
            if (aiState === "completed") completedTimer = 1.4;
            if (aiState === "error") completedTimer = 0.3;
        };
        applyState(aiState);

        let prev = performance.now() * 0.001;
        const draw = (nowMs) => {
            if (disposed) return;
            if (document.hidden) {
                prev = nowMs * 0.001;
                if (!prefersReducedMotion) rafId = requestAnimationFrame(draw);
                return;
            }
            const now = nowMs * 0.001;
            const dt = Math.min(0.05, Math.max(0.001, now - prev));
            prev = now;

            if (aiState === "completed" || aiState === "error") {
                completedTimer -= dt;
                if (completedTimer <= 0) {
                    applyState("idle");
                    if (document.body) document.body.setAttribute("data-ai-state", "idle");
                }
            }

            const tEnergy = aiState === "generating" ? 1.0 : aiState === "thinking" ? 0.85 : aiState === "completed" ? 0.45 : 0.16;
            const tSpeed = aiState === "generating" ? 2.2 : aiState === "thinking" ? 1.85 : 0.30;
            energy += (tEnergy - energy) * 0.06;
            speed += (tSpeed - speed) * 0.06;

            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
            ctx.clearRect(0, 0, vw, vh);

            const cx = vw * 0.5;
            const cy = vh * 0.48;
            const scale = Math.min(vw, vh) * 0.115;

            const toScreen = (wx, wy) => [
                cx + (wx * 0.9 - wy * 0.42) * scale,
                cy + (wx * 0.24 + wy * 0.54) * scale
            ];

            // Trace lines
            ctx.lineWidth = 1.4;
            ctx.strokeStyle = `rgba(56, 189, 248, ${0.14 + energy * 0.30})`;
            for (const tr of traces) {
                ctx.beginPath();
                tr.pts.forEach((p, idx) => {
                    const [sx, sy] = toScreen(p.x, p.y);
                    if (idx === 0) ctx.moveTo(sx, sy);
                    else ctx.lineTo(sx, sy);
                });
                ctx.stroke();
            }

            // Central microprocessor square die
            const corners = [
                toScreen(-1.25, 1.25),
                toScreen(1.25, 1.25),
                toScreen(1.25, -1.25),
                toScreen(-1.25, -1.25)
            ];
            ctx.fillStyle = "#060e26";
            ctx.strokeStyle = `rgba(34, 211, 238, ${0.42 + energy * 0.5})`;
            ctx.lineWidth = 2;
            ctx.beginPath();
            corners.forEach(([x, y], idx) => (idx === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y)));
            ctx.closePath();
            ctx.fill();
            ctx.stroke();

            // Linear electrical current streaks sliding along trace paths (zero circles)
            ctx.lineWidth = 2.2;
            ctx.lineCap = "butt";
            for (const st of streaks) {
                const tr = traces[st.traceIdx];
                st.t = (st.t + dt * st.speed * speed) % 1.0;
                const p0 = sampleTracePoint(tr, Math.max(0, st.t - st.len));
                const pMid = sampleTracePoint(tr, Math.max(0, st.t - st.len * 0.5));
                const p1 = sampleTracePoint(tr, st.t);
                const [x0, y0] = toScreen(p0.x, p0.y);
                const [xm, ym] = toScreen(pMid.x, pMid.y);
                const [x1, y1] = toScreen(p1.x, p1.y);
                const alpha = Math.sin(st.t * Math.PI) * (0.45 + energy * 0.55);
                ctx.strokeStyle = `rgba(103, 232, 249, ${alpha})`;
                ctx.beginPath();
                ctx.moveTo(x0, y0);
                ctx.lineTo(xm, ym);
                ctx.lineTo(x1, y1);
                ctx.stroke();
            }

            if (!prefersReducedMotion && !disposed) rafId = requestAnimationFrame(draw);
        };
        rafId = requestAnimationFrame(draw);

        return {
            applyState,
            pulseToken: () => {
                if (aiState !== "generating") applyState("generating");
            },
            pulseType: () => { },
            setVoiceState: () => { },
            dispose: () => {
                if (disposed) return;
                disposed = true;
                if (rafId) cancelAnimationFrame(rafId);
                window.removeEventListener("resize", resize);
                ctx.clearRect(0, 0, canvas.width, canvas.height);
            }
        };
    }

    // -----------------------------------------------------------------
    // Crisp Motherboard Photo + Aligned Linear Electrical Current Flow
    // Traces are mapped in normalized 16:9 image space matching CSS
    // `object-fit: cover; object-position: center;` to pixel perfection.
    // Zero Three.js overhead, zero floating circles, zero shadowBlur lag.
    // -----------------------------------------------------------------
    const PHOTO_CHIP_CORNERS = [
        [0.496, 0.256], // Top apex
        [0.692, 0.478], // Right apex
        [0.505, 0.728], // Bottom apex
        [0.300, 0.498]  // Left apex
    ];

    const PHOTO_RAW_TRACES = [
        // Top-Left pin bed (fanning upward & left)
        [[0.478, 0.278], [0.456, 0.236], [0.456, 0.140], [0.425, 0.080], [0.405, 0.000]],
        [[0.464, 0.296], [0.436, 0.250], [0.436, 0.155], [0.390, 0.080], [0.358, 0.000]],
        [[0.448, 0.314], [0.415, 0.268], [0.404, 0.180], [0.340, 0.085], [0.285, 0.000]],
        [[0.430, 0.335], [0.388, 0.292], [0.355, 0.242], [0.268, 0.195], [0.180, 0.120]],
        [[0.412, 0.356], [0.362, 0.320], [0.288, 0.295], [0.215, 0.250], [0.120, 0.205]],
        [[0.392, 0.380], [0.332, 0.352], [0.235, 0.355], [0.155, 0.315], [0.000, 0.280]],
        [[0.372, 0.404], [0.310, 0.386], [0.205, 0.408], [0.118, 0.376], [0.000, 0.365]],
        [[0.352, 0.428], [0.280, 0.420], [0.182, 0.465], [0.088, 0.448], [0.000, 0.438]],
        // Top-Right pin bed (fanning upward & right)
        [[0.514, 0.278], [0.542, 0.232], [0.544, 0.145], [0.588, 0.075], [0.618, 0.000]],
        [[0.530, 0.294], [0.562, 0.248], [0.576, 0.165], [0.628, 0.092], [0.680, 0.010]],
        [[0.546, 0.312], [0.582, 0.270], [0.606, 0.200], [0.678, 0.130], [0.760, 0.040]],
        [[0.564, 0.332], [0.612, 0.296], [0.652, 0.268], [0.742, 0.235], [0.855, 0.195]],
        [[0.582, 0.354], [0.638, 0.326], [0.715, 0.312], [0.805, 0.292], [0.950, 0.248]],
        [[0.600, 0.376], [0.664, 0.356], [0.748, 0.364], [0.855, 0.348], [1.000, 0.340]],
        [[0.620, 0.398], [0.692, 0.392], [0.785, 0.422], [0.895, 0.415], [1.000, 0.405]],
        [[0.640, 0.422], [0.718, 0.430], [0.822, 0.468], [0.925, 0.495], [1.000, 0.502]],
        // Bottom-Right pin bed (fanning right & downward)
        [[0.654, 0.514], [0.728, 0.518], [0.820, 0.556], [0.920, 0.565], [1.000, 0.592]],
        [[0.638, 0.538], [0.708, 0.552], [0.790, 0.608], [0.888, 0.628], [1.000, 0.668]],
        [[0.620, 0.562], [0.684, 0.588], [0.750, 0.652], [0.840, 0.688], [0.960, 0.748]],
        [[0.602, 0.586], [0.656, 0.625], [0.706, 0.705], [0.772, 0.772], [0.880, 0.875]],
        [[0.584, 0.610], [0.628, 0.660], [0.662, 0.748], [0.712, 0.840], [0.785, 0.990]],
        [[0.566, 0.636], [0.598, 0.696], [0.620, 0.798], [0.650, 0.900], [0.686, 1.000]],
        [[0.546, 0.662], [0.568, 0.730], [0.578, 0.840], [0.595, 0.945], [0.612, 1.000]],
        [[0.526, 0.688], [0.540, 0.762], [0.542, 0.870], [0.546, 0.965], [0.550, 1.000]],
        // Bottom-Left pin bed (fanning downward & left)
        [[0.486, 0.692], [0.468, 0.768], [0.460, 0.876], [0.448, 0.965], [0.440, 1.000]],
        [[0.466, 0.668], [0.440, 0.742], [0.422, 0.850], [0.395, 0.945], [0.376, 1.000]],
        [[0.446, 0.642], [0.410, 0.708], [0.378, 0.810], [0.332, 0.912], [0.285, 1.000]],
        [[0.426, 0.616], [0.382, 0.672], [0.332, 0.762], [0.258, 0.855], [0.168, 0.960]],
        [[0.406, 0.590], [0.352, 0.635], [0.285, 0.710], [0.195, 0.778], [0.065, 0.880]],
        [[0.386, 0.566], [0.320, 0.598], [0.238, 0.648], [0.132, 0.695], [0.000, 0.748]],
        [[0.366, 0.542], [0.292, 0.562], [0.200, 0.596], [0.095, 0.618], [0.000, 0.642]],
        [[0.346, 0.518], [0.268, 0.528], [0.172, 0.542], [0.075, 0.552], [0.000, 0.560]]
    ];

    function buildNormalizedTraces(rawList) {
        const rand = createRng(20261219);
        return rawList.map((rawPts) => {
            const pts = rawPts.map(([x, y]) => ({ x, y }));
            const cumLen = [0];
            let totalLen = 0;
            for (let i = 1; i < pts.length; i++) {
                totalLen += Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y);
                cumLen.push(totalLen);
            }
            return {
                pts,
                cumLen,
                totalLen: Math.max(0.001, totalLen),
                speedScale: 0.82 + rand() * 0.48
            };
        });
    }

    function initImageCurrentOverlay(canvas, imgEl, prefersReducedMotion, initialState) {
        const ctx = canvas.getContext("2d");
        if (!ctx) {
            return { applyState: () => { }, pulseToken: () => { }, pulseType: () => { }, setVoiceState: () => { }, dispose: () => { } };
        }

        const traces = buildNormalizedTraces(PHOTO_RAW_TRACES);
        const perimeterClosed = [...PHOTO_CHIP_CORNERS, PHOTO_CHIP_CORNERS[0]];
        const perimeterTrace = buildNormalizedTraces([perimeterClosed])[0];

        const rand = createRng(99402);
        const streaks = [];
        for (let i = 0; i < traces.length; i++) {
            // Primary outward current pulse per trace
            streaks.push({
                traceIdx: i,
                t: rand(),
                speed: 0.22 + rand() * 0.18,
                len: 0.16 + rand() * 0.10,
                isCyan: rand() > 0.28
            });
            // Secondary staggered pulse on alternating traces for rich continuous flow
            if (i % 2 === 0) {
                streaks.push({
                    traceIdx: i,
                    t: (rand() + 0.5) % 1.0,
                    speed: 0.19 + rand() * 0.16,
                    len: 0.11 + rand() * 0.08,
                    isCyan: rand() > 0.4
                });
            }
        }

        const edgePulses = [0.0, 0.25, 0.5, 0.75].map((start) => ({
            t: start,
            len: 0.12,
            speed: 0.16
        }));

        let vw = 0, vh = 0, dpr = 1;
        let drawW = 1, drawH = 1, offsetX = 0, offsetY = 0;
        let disposed = false;
        let rafId = 0;
        let aiState = initialState || "idle";
        let voiceState = "idle";
        let targetVoiceLevel = 0;
        let energy = 0.42;
        let speed = 1.0;
        let typeBoost = 0;
        let surgeBoost = 0;
        let prevSec = performance.now() * 0.001;

        const updateCoverMetrics = () => {
            vw = window.innerWidth;
            vh = Math.max(1, window.innerHeight);
            dpr = Math.min(window.devicePixelRatio || 1, 1.5);
            canvas.width = Math.floor(vw * dpr);
            canvas.height = Math.floor(vh * dpr);

            const natW = imgEl && imgEl.naturalWidth ? imgEl.naturalWidth : 16;
            const natH = imgEl && imgEl.naturalHeight ? imgEl.naturalHeight : 9;
            const imgRatio = natW / natH;
            const viewRatio = vw / vh;
            if (viewRatio > imgRatio) {
                drawW = vw;
                drawH = vw / imgRatio;
                offsetX = 0;
                offsetY = (vh - drawH) * 0.5;
            } else {
                drawH = vh;
                drawW = vh * imgRatio;
                offsetX = (vw - drawW) * 0.5;
                offsetY = 0;
            }
        };

        const toScreen = (nx, ny) => [offsetX + nx * drawW, offsetY + ny * drawH];

        const strokePolylineSub = (trace, tStart, tEnd, width, color) => {
            const a = Math.max(0, tStart);
            const b = Math.min(1, tEnd);
            if (b <= a) return;
            const steps = 6;
            ctx.beginPath();
            for (let s = 0; s <= steps; s++) {
                const pt = sampleTracePoint(trace, a + ((b - a) * s) / steps);
                const [sx, sy] = toScreen(pt.x, pt.y);
                if (s === 0) ctx.moveTo(sx, sy);
                else ctx.lineTo(sx, sy);
            }
            ctx.lineWidth = width;
            ctx.strokeStyle = color;
            ctx.stroke();
        };

        const renderFrame = (dt) => {
            const voiceThinking = voiceState === "thinking" ? 1 : 0;
            const voiceActive = voiceState === "speaking" || voiceState === "listening" ? targetVoiceLevel : 0;

            let tEnergy = 0.44 + typeBoost * 0.22 + voiceActive * 0.30;
            let tSpeed = 1.0 + typeBoost * 0.35 + voiceActive * 0.45;
            if (aiState === "thinking" || voiceThinking) {
                tEnergy = 0.92;
                tSpeed = 2.05;
            } else if (aiState === "generating") {
                tEnergy = 1.08;
                tSpeed = 2.35;
            } else if (aiState === "completed") {
                tEnergy = 0.58;
                tSpeed = 1.15;
            } else if (aiState === "error") {
                tEnergy = 0.30;
                tSpeed = 0.72;
            }

            const ramp = aiState === "error" ? 0.14 : (aiState === "completed" ? 0.04 : 0.07);
            energy += (tEnergy - energy) * ramp;
            speed += (tSpeed - speed) * ramp;
            typeBoost = Math.max(0, typeBoost - dt * 2.0);
            surgeBoost = Math.max(0, surgeBoost - dt * 1.1);

            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
            ctx.clearRect(0, 0, vw, vh);
            ctx.lineCap = "round";
            ctx.lineJoin = "round";

            const widthScale = Math.max(0.78, Math.min(1.35, drawW / 1400));

            // 1. Subtle radial chip-core illumination (no strobe, breathes gently when thinking)
            const [cx, cy] = toScreen(0.498, 0.490);
            const glowR = Math.max(drawW, drawH) * 0.24;
            const glowAlpha = Math.min(0.42, 0.12 + energy * 0.18 + surgeBoost * 0.10);
            const rad = ctx.createRadialGradient(cx, cy, glowR * 0.12, cx, cy, glowR);
            rad.addColorStop(0.0, `rgba(56, 189, 248, ${glowAlpha * 0.75})`);
            rad.addColorStop(0.52, `rgba(14, 165, 233, ${glowAlpha * 0.32})`);
            rad.addColorStop(1.0, "rgba(2, 6, 20, 0)");
            ctx.fillStyle = rad;
            ctx.fillRect(0, 0, vw, vh);

            // 2. Crisp traveling linear currents along the 4 edges of the central chip pin bed
            for (const ep of edgePulses) {
                ep.t = (ep.t + dt * ep.speed * speed) % 1.0;
                const tEnd = ep.t;
                const tStart = ep.t - ep.len;
                const pAlpha = Math.min(1, 0.36 + energy * 0.56);
                if (tStart >= 0) {
                    strokePolylineSub(perimeterTrace, tStart, tEnd, 5.2 * widthScale, `rgba(34, 211, 238, ${pAlpha * 0.34})`);
                    strokePolylineSub(perimeterTrace, tStart + 0.03, tEnd, 2.0 * widthScale, `rgba(210, 250, 255, ${pAlpha * 0.88})`);
                } else {
                    strokePolylineSub(perimeterTrace, 1 + tStart, 1, 5.2 * widthScale, `rgba(34, 211, 238, ${pAlpha * 0.34})`);
                    strokePolylineSub(perimeterTrace, 0, tEnd, 5.2 * widthScale, `rgba(34, 211, 238, ${pAlpha * 0.34})`);
                    strokePolylineSub(perimeterTrace, 0, tEnd, 2.0 * widthScale, `rgba(210, 250, 255, ${pAlpha * 0.88})`);
                }
            }

            // 3. Linear electric-blue & cyan current streaks flowing outward along PCB traces
            for (const st of streaks) {
                const tr = traces[st.traceIdx];
                st.t = (st.t + dt * st.speed * tr.speedScale * speed) % 1.0;
                const head = st.t;
                const tail = Math.max(0, head - st.len);
                const fade = Math.sin(head * Math.PI);
                const intensity = Math.min(1.0, (0.34 + energy * 0.58 + surgeBoost * 0.22) * fade);
                if (intensity <= 0.02) continue;

                // Soft electric-blue outer glow pass
                const glowCol = st.isCyan
                    ? `rgba(34, 211, 238, ${intensity * 0.42})`
                    : `rgba(59, 130, 246, ${intensity * 0.46})`;
                strokePolylineSub(tr, tail, head, 4.8 * widthScale, glowCol);

                // Sharp hot cyan-white leading filament pass (tail fades into head)
                const mid = tail + (head - tail) * 0.45;
                const coreCol = st.isCyan
                    ? `rgba(215, 252, 255, ${intensity * 0.92})`
                    : `rgba(147, 224, 255, ${intensity * 0.88})`;
                strokePolylineSub(tr, mid, head, 1.8 * widthScale, coreCol);
            }
        };

        const loop = (nowMs) => {
            if (disposed || document.hidden) {
                rafId = 0;
                return;
            }
            const nowSec = nowMs * 0.001;
            const dt = Math.min(0.05, Math.max(0.001, nowSec - prevSec));
            prevSec = nowSec;
            renderFrame(dt);
            rafId = requestAnimationFrame(loop);
        };

        const onVisibility = () => {
            if (disposed || prefersReducedMotion) return;
            if (document.hidden) {
                if (rafId) {
                    cancelAnimationFrame(rafId);
                    rafId = 0;
                }
            } else if (!rafId) {
                prevSec = performance.now() * 0.001;
                rafId = requestAnimationFrame(loop);
            }
        };

        updateCoverMetrics();
        window.addEventListener("resize", updateCoverMetrics);
        document.addEventListener("visibilitychange", onVisibility);

        if (prefersReducedMotion) {
            renderFrame(0.016);
        } else if (!document.hidden) {
            prevSec = performance.now() * 0.001;
            rafId = requestAnimationFrame(loop);
        }

        return {
            applyState: (next) => {
                aiState = String(next || "idle").toLowerCase();
                if (aiState === "thinking" || aiState === "generating") {
                    surgeBoost = Math.max(surgeBoost, 0.72);
                } else if (aiState === "error") {
                    surgeBoost = 0;
                }
                if (prefersReducedMotion && !disposed) renderFrame(0.016);
            },
            pulseToken: () => {
                aiState = "generating";
                surgeBoost = Math.min(1.0, surgeBoost + 0.16);
            },
            pulseType: () => {
                typeBoost = Math.min(1.0, typeBoost + 0.35);
            },
            setVoiceState: (stateName, level) => {
                voiceState = stateName || "idle";
                if (typeof level === "number" && Number.isFinite(level)) {
                    targetVoiceLevel = Math.max(0, Math.min(1, level));
                } else if (voiceState === "idle") {
                    targetVoiceLevel = 0;
                }
            },
            dispose: () => {
                if (disposed) return;
                disposed = true;
                if (rafId) {
                    cancelAnimationFrame(rafId);
                    rafId = 0;
                }
                window.removeEventListener("resize", updateCoverMetrics);
                document.removeEventListener("visibilitychange", onVisibility);
                ctx.clearRect(0, 0, canvas.width, canvas.height);
            }
        };
    }

    // -----------------------------------------------------------------
    // Primary HTML5 Video Background Controller (4-State AI Sync)
    // Hardware-friendly playback on Intel Iris Xe / 8 GB RAM laptops:
    // - Disposes/skips WebGL loop when local MP4 plays cleanly
    // - Idle: 0.85x calm dark electricity | Thinking: 1.22x inward pulses
    // - Generating: 1.65x full-screen blue electricity waves
    // - Completed: smooth 1.8s ease back to calm idle
    // - Pauses automatically on hidden tab or prefers-reduced-motion
    // - Falls back to procedural motherboard canvas if video fails
    // -----------------------------------------------------------------
    function initBackgroundController() {
        const video = document.getElementById("chatBgVideo");
        const canvas = document.getElementById("cosmicChatCanvas");
        const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        const isMobileDevice = window.matchMedia("(max-width: 900px), (pointer: coarse)").matches;
        const saveDataEnabled = Boolean(navigator.connection && navigator.connection.saveData);
        let lowBatteryMode = false;
        const shouldConserveBattery = () => prefersReducedMotion || saveDataEnabled || lowBatteryMode;

        let aiState = "idle";
        let voiceState = "idle";
        let voiceLevel = 0;
        let lastAppliedRate = 0;
        let videoActive = false;
        let videoFailed = false;
        let activeRenderer = null;
        let fallbackTimer = 0;
        let stateResetTimer = 0;
        let rateStepTimer = 0;
        let unlockBound = false;

        const setBodyState = (next) => {
            if (document.body) {
                document.body.setAttribute("data-ai-state", next);
            }
        };
        setBodyState("idle");

        const targetPlaybackRate = () => {
            if (isMobileDevice) {
                // Slightly gentler rates on mobile hardware decoders for smooth cool playback
                if (aiState === "generating") return 1.38;
                if (voiceState === "speaking") return 1.30 + Math.min(0.16, voiceLevel * 0.16);
                if (aiState === "thinking" || voiceState === "thinking") return 1.12;
                if (voiceState === "listening") return 1.00;
                if (aiState === "completed") return 0.96;
                return 0.82;
            }
            if (aiState === "generating") return 1.65;
            if (voiceState === "speaking") return 1.48 + Math.min(0.28, voiceLevel * 0.28);
            if (aiState === "thinking" || voiceState === "thinking") return 1.22;
            if (voiceState === "listening") return 1.04;
            if (aiState === "completed") return 1.02;
            return 0.85;
        };

        const applyVideoPlaybackRate = (smooth) => {
            if (!video || !videoActive) return;
            if (rateStepTimer) {
                clearTimeout(rateStepTimer);
                rateStepTimer = 0;
            }
            const goal = targetPlaybackRate();
            try {
                if (smooth) {
                    const cur = Number(video.playbackRate) || 1.0;
                    const mid = cur + (goal - cur) * 0.5;
                    video.playbackRate = Math.max(0.75, Math.min(2.0, mid));
                    rateStepTimer = setTimeout(() => {
                        rateStepTimer = 0;
                        try {
                            video.playbackRate = goal;
                        } catch (_e) { }
                    }, 550);
                } else {
                    video.playbackRate = goal;
                }
            } catch (_e) { }
        };

        const transitionToState = (nextState) => {
            const normalized = String(nextState || "idle").toLowerCase();
            if (!["idle", "thinking", "generating", "completed", "error"].includes(normalized)) return;
            if (stateResetTimer) {
                clearTimeout(stateResetTimer);
                stateResetTimer = 0;
            }
            const prev = aiState;
            aiState = normalized;
            setBodyState(normalized);
            applyVideoPlaybackRate(normalized === "completed" || prev === "generating");
            if (activeRenderer) activeRenderer.applyState(normalized);

            if (normalized === "completed") {
                stateResetTimer = setTimeout(() => {
                    if (aiState === "completed") transitionToState("idle");
                }, 1800);
            } else if (normalized === "error") {
                stateResetTimer = setTimeout(() => {
                    if (aiState === "error") transitionToState("idle");
                }, 450);
            }
        };

        api.setState = transitionToState;
        api.setThinking = (active) => {
            if (active) transitionToState("thinking");
            else if (aiState === "thinking" || aiState === "generating") transitionToState("completed");
        };
        api.pulseToken = () => {
            if (aiState !== "generating") transitionToState("generating");
            if (activeRenderer) activeRenderer.pulseToken();
        };
        api.pulseReply = () => transitionToState("completed");
        api.setError = () => transitionToState("error");
        api.pulseType = () => {
            if (activeRenderer) activeRenderer.pulseType();
        };
        api.setVoiceState = (stateName, level) => {
            const norm = ["idle", "listening", "thinking", "speaking"].includes(String(stateName || "").toLowerCase())
                ? String(stateName).toLowerCase()
                : "idle";
            const lvl = typeof level === "number" && Number.isFinite(level) ? Math.max(0, Math.min(1, level)) : 0;
            const stateChanged = norm !== voiceState;
            voiceState = norm;
            voiceLevel = norm === "idle" ? 0 : lvl;
            if (document.body) {
                document.body.setAttribute("data-voice-state", norm);
            }
            if (document.documentElement) {
                document.documentElement.style.setProperty("--voice-energy", voiceLevel.toFixed(3));
            }
            // Update playbackRate smoothly without thrashing decoder every single animation frame
            const wantRate = targetPlaybackRate();
            if (stateChanged || Math.abs(wantRate - lastAppliedRate) >= 0.08) {
                lastAppliedRate = wantRate;
                applyVideoPlaybackRate(false);
            }
            if (activeRenderer) activeRenderer.setVoiceState(voiceState, voiceLevel);
        };
        api.setHasConversation = () => { };

        const startFallback = () => {
            if (videoActive || activeRenderer || !canvas) return;
            activeRenderer = initThreeFallback(canvas, prefersReducedMotion, aiState);
        };

        const removeUnlockListeners = () => {
            if (!unlockBound) return;
            unlockBound = false;
            window.removeEventListener("pointerdown", tryResumePlayback);
            window.removeEventListener("keydown", tryResumePlayback);
        };

        const activateVideoMode = () => {
            if (!video || videoActive || videoFailed) return;
            if (video.readyState < 2 || video.videoWidth === 0) return;
            videoActive = true;
            if (fallbackTimer) {
                clearTimeout(fallbackTimer);
                fallbackTimer = 0;
            }
            if (activeRenderer) {
                activeRenderer.dispose();
                activeRenderer = null;
            }
            if (document.body) {
                document.body.classList.add("video-bg-active");
            }
            applyVideoPlaybackRate(false);
        };

        if (!video) {
            startFallback();
            return;
        }

        video.muted = true;
        video.defaultMuted = true;
        video.loop = true;
        video.playsInline = true;

        const tryResumePlayback = () => {
            if (!video || videoFailed || document.hidden || shouldConserveBattery()) return;
            const p = video.play();
            if (p && typeof p.then === "function") {
                p.then(() => {
                    removeUnlockListeners();
                    activateVideoMode();
                }).catch(() => {
                    if (videoFailed) return;
                    if (!unlockBound && !videoActive) {
                        unlockBound = true;
                        window.addEventListener("pointerdown", tryResumePlayback, { passive: true });
                        window.addEventListener("keydown", tryResumePlayback, { passive: true });
                    }
                    startFallback();
                });
            }
        };

        video.addEventListener("playing", () => {
            removeUnlockListeners();
            activateVideoMode();
        });

        video.addEventListener("loadeddata", () => {
            if (shouldConserveBattery()) {
                try { video.pause(); } catch (_e) { }
                activateVideoMode();
            } else if (video.paused && !document.hidden) {
                tryResumePlayback();
            }
        });

        const handleVideoError = () => {
            videoFailed = true;
            removeUnlockListeners();
            if (fallbackTimer) {
                clearTimeout(fallbackTimer);
                fallbackTimer = 0;
            }
            if (rateStepTimer) {
                clearTimeout(rateStepTimer);
                rateStepTimer = 0;
            }
            if (videoActive) {
                videoActive = false;
                if (document.body) document.body.classList.remove("video-bg-active");
            }
            startFallback();
        };

        video.addEventListener("error", handleVideoError);
        const sourceEl = video.querySelector("source");
        if (sourceEl) {
            sourceEl.addEventListener("error", handleVideoError);
        }

        document.addEventListener("visibilitychange", () => {
            if (!videoActive) return;
            if (document.hidden) {
                try { video.pause(); } catch (_e) { }
            } else if (!shouldConserveBattery()) {
                try {
                    const p = video.play();
                    if (p && typeof p.catch === "function") p.catch(() => { });
                    applyVideoPlaybackRate(false);
                } catch (_e) { }
            }
        });

        // Mobile battery saver: pause heavy video decode at <= 20% when unplugged (keeps CSS circuit glow active)
        if (navigator.getBattery && typeof navigator.getBattery === "function") {
            navigator.getBattery().then((battery) => {
                const syncBatteryState = () => {
                    const nextLow = Boolean(!battery.charging && battery.level <= 0.20);
                    if (nextLow === lowBatteryMode) return;
                    lowBatteryMode = nextLow;
                    if (!video) return;
                    if (lowBatteryMode) {
                        try { video.pause(); } catch (_e) { }
                    } else if (!document.hidden && !shouldConserveBattery()) {
                        tryResumePlayback();
                    }
                };
                syncBatteryState();
                battery.addEventListener("levelchange", syncBatteryState);
                battery.addEventListener("chargingchange", syncBatteryState);
            }).catch(() => { });
        }

        // Give local FastAPI ~450ms to deliver the first MP4 frame before spinning up fallback
        fallbackTimer = setTimeout(() => {
            if (!videoActive) startFallback();
        }, 450);

        if (!shouldConserveBattery() && !document.hidden) {
            tryResumePlayback();
        }
    }

    document.addEventListener("DOMContentLoaded", initBackgroundController);
    return api;
})();

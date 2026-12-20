// =========================================================================
// EchoMind AI — Shared 3D Glass Butterfly Model, Shaders & Burst Effects
// =========================================================================

window.EchoMindButterfly = (function () {
    function loadSafeTexture(src, opts = {}, onLoad = null) {
        const img = new Image();
        const fb = document.createElement("canvas");
        fb.width = 2;
        fb.height = 2;
        const fbCtx = fb.getContext("2d");
        fbCtx.clearRect(0, 0, 2, 2);

        const tex = new THREE.Texture(fb);
        tex.needsUpdate = true;
        tex.minFilter = THREE.LinearFilter;
        tex.magFilter = THREE.LinearFilter;
        if (opts.wrapS) tex.wrapS = opts.wrapS;
        if (opts.wrapT) tex.wrapT = opts.wrapT;

        img.onload = () => {
            try {
                const c = document.createElement("canvas");
                c.width = 1;
                c.height = 1;
                const g = c.getContext("2d");
                g.drawImage(img, 0, 0, 1, 1);
                g.getImageData(0, 0, 1, 1);

                tex.image = img;
                tex.needsUpdate = true;
                if (onLoad) onLoad(tex, img);
            } catch (err) {
                // file:// CORS guard: leave CSS fallback active
            }
        };
        img.src = src;
        return tex;
    }

    function makeGlowSpriteTexture(innerRgba, midRgba, outerRgba) {
        const size = 256;
        const c = document.createElement("canvas");
        c.width = size;
        c.height = size;
        const g = c.getContext("2d");
        const half = size / 2;
        const grad = g.createRadialGradient(half, half, 0, half, half, half);
        grad.addColorStop(0.0, innerRgba);
        grad.addColorStop(0.24, midRgba);
        grad.addColorStop(0.58, outerRgba);
        grad.addColorStop(1.0, "rgba(0,0,0,0)");
        g.fillStyle = grad;
        g.fillRect(0, 0, size, size);
        return new THREE.CanvasTexture(c);
    }

    function createCurvedWingGeometry(width, height, offsetY, isRight) {
        const geo = new THREE.PlaneGeometry(width, height, 28, 18);
        const pos = geo.attributes.position;
        const shiftX = isRight ? width * 0.5 : -width * 0.5;

        for (let i = 0; i < pos.count; i++) {
            const lx = pos.getX(i) + shiftX;
            const ly = pos.getY(i) + offsetY;
            const span = Math.abs(lx) / width;
            const camber = Math.sin(span * Math.PI) * 0.042 + (1.0 - span) * 0.012;
            const chordArch = Math.cos((pos.getY(i) / (height * 0.5)) * 1.2) * 0.018 * span;
            pos.setXYZ(i, lx, ly, camber + chordArch);
        }
        pos.needsUpdate = true;
        geo.computeVertexNormals();
        return geo;
    }

    function makeWingShader(tex, isRight, width) {
        return new THREE.ShaderMaterial({
            uniforms: {
                uTex: { value: tex },
                uHasTex: { value: 0.0 },
                uTime: { value: 0.0 },
                uMirror: { value: isRight ? 1.0 : 0.0 },
                uWingWidth: { value: width },
                uFlex: { value: 0.0 },
                uVelBlur: { value: 0.0 },
                uEnergyCharge: { value: 0.0 },
                uFade: { value: 1.0 }
            },
            transparent: true,
            side: THREE.DoubleSide,
            depthWrite: false,
            depthTest: true,
            vertexShader: `
            varying vec2 vUv;
            varying vec3 vNormalV;
            varying vec3 vViewDir;
            varying float vSpan;
            uniform float uWingWidth;
            uniform float uFlex;

            void main() {
                vUv = uv;
                float span = clamp(abs(position.x) / max(0.001, uWingWidth), 0.0, 1.0);
                vSpan = span;

                vec3 p = position;
                float chordCurve = 0.75 + 0.25 * sin(uv.y * 3.1415926);
                p.z += uFlex * pow(span, 1.6) * chordCurve;

                vec4 mv = modelViewMatrix * vec4(p, 1.0);
                vNormalV = normalize(normalMatrix * normal);
                vViewDir = normalize(-mv.xyz);
                gl_Position = projectionMatrix * mv;
            }`,
            fragmentShader: `
            precision highp float;
            varying vec2 vUv;
            varying vec3 vNormalV;
            varying vec3 vViewDir;
            varying float vSpan;
            uniform sampler2D uTex;
            uniform float uHasTex;
            uniform float uTime;
            uniform float uMirror;
            uniform float uVelBlur;
            uniform float uEnergyCharge;
            uniform float uFade;

            void main() {
                if (uHasTex < 0.5) discard;
                vec2 sUv = vec2(uMirror > 0.5 ? 1.0 - vUv.x : vUv.x, vUv.y);
                vec4 tex = texture2D(uTex, sUv);
                if (tex.a < 0.025) discard;

                float ndotv = clamp(abs(dot(normalize(vNormalV), normalize(vViewDir))), 0.0, 1.0);
                float fresnel = pow(clamp(1.0 - ndotv, 0.0, 1.0), 2.2);

                float luma = max(tex.r, max(tex.g, tex.b));
                float veinMask = smoothstep(0.28, 0.85, luma);

                float pulseWave = 0.88 + 0.22 * sin(uTime * 3.0 - vSpan * 6.5);
                vec3 veinGlow = tex.rgb * (1.05 + veinMask * (0.35 * pulseWave + uEnergyCharge * 0.95));

                vec3 irid = mix(vec3(0.14, 0.86, 1.0), vec3(0.86, 0.28, 1.0), 0.5 + 0.5 * sin(vSpan * 4.5 + uTime * 1.6));
                vec3 glassCol = veinGlow + irid * fresnel * (0.48 + 0.25 * uVelBlur + uEnergyCharge * 0.85);
                glassCol += vec3(0.55, 0.85, 1.0) * uEnergyCharge * (0.28 + 0.45 * veinMask);

                vec3 lightDir = normalize(vec3(-0.4, 0.6, 0.7));
                vec3 halfV = normalize(lightDir + normalize(vViewDir));
                float spec = pow(clamp(abs(dot(normalize(vNormalV), halfV)), 0.0, 1.0), 24.0);
                glassCol += vec3(0.75, 0.94, 1.0) * spec * 0.42;

                float glassAlpha = tex.a * mix(0.66, 1.0, clamp(veinMask * 0.85 + fresnel * 0.55, 0.0, 1.0));
                glassAlpha *= mix(1.0, 0.88, clamp(uVelBlur * vSpan * 0.5, 0.0, 0.22));
                glassAlpha *= clamp(uFade, 0.0, 1.0);

                gl_FragColor = vec4(glassCol, glassAlpha);
            }`
        });
    }

    function createButterflyRig(scene, options = {}) {
        const cyanGlowTex = makeGlowSpriteTexture("rgba(232,250,255,1)", "rgba(34,211,238,0.72)", "rgba(37,99,235,0.16)");
        const violetGlowTex = makeGlowSpriteTexture("rgba(255,232,255,1)", "rgba(217,70,239,0.75)", "rgba(124,58,237,0.18)");
        const auraGlowTex = makeGlowSpriteTexture("rgba(165,243,252,0.88)", "rgba(139,92,246,0.45)", "rgba(59,130,246,0)");

        const foreWingTex = loadSafeTexture("assets/wing-fore.png", {}, () => {
            leftForeMat.uniforms.uHasTex.value = 1.0;
            rightForeMat.uniforms.uHasTex.value = 1.0;
        });

        const hindWingTex = loadSafeTexture("assets/wing-hind.png", {}, () => {
            leftHindMat.uniforms.uHasTex.value = 1.0;
            rightHindMat.uniforms.uHasTex.value = 1.0;
        });

        const root = new THREE.Group();
        scene.add(root);

        const bodyPivot = new THREE.Group();
        root.add(bodyPivot);

        const bodyMat = new THREE.MeshStandardMaterial({
            color: 0x1e3a8a,
            emissive: 0x3b82f6,
            emissiveIntensity: 0.45,
            metalness: 0.78,
            roughness: 0.24,
            transparent: true,
            opacity: 1.0
        });

        const thorax = new THREE.Mesh(new THREE.SphereGeometry(0.052, 24, 24), bodyMat);
        thorax.scale.set(0.86, 1.45, 0.92);
        thorax.position.set(0, 0.015, 0);
        thorax.renderOrder = 4;
        bodyPivot.add(thorax);

        const head = new THREE.Mesh(new THREE.SphereGeometry(0.042, 20, 20), bodyMat);
        head.scale.set(1.05, 0.95, 0.95);
        head.position.set(0, 0.115, 0.01);
        head.renderOrder = 4;
        bodyPivot.add(head);

        const eyeMat = new THREE.MeshBasicMaterial({ color: 0x67e8f9, transparent: true, opacity: 1.0 });
        for (const side of [-1, 1]) {
            const eye = new THREE.Mesh(new THREE.SphereGeometry(0.016, 14, 14), eyeMat);
            eye.position.set(side * 0.028, 0.125, 0.025);
            eye.renderOrder = 4;
            bodyPivot.add(eye);
        }

        const segMats = [bodyMat, eyeMat];
        const segAltMat = new THREE.MeshStandardMaterial({
            color: 0x312e81,
            emissive: 0xa855f7,
            emissiveIntensity: 0.58,
            metalness: 0.7,
            roughness: 0.25,
            transparent: true,
            opacity: 1.0
        });
        segMats.push(segAltMat);

        for (let s = 0; s < 8; s++) {
            const frac = s / 7;
            const r = 0.036 * (1.0 - frac * 0.62) * (0.85 + 0.18 * Math.sin(frac * Math.PI));
            const seg = new THREE.Mesh(new THREE.SphereGeometry(r, 16, 16), s % 2 === 0 ? bodyMat : segAltMat);
            seg.scale.set(0.95, 1.15, 0.92);
            seg.position.set(0, -0.065 - frac * 0.23, -frac * 0.025);
            seg.renderOrder = 4;
            bodyPivot.add(seg);
        }

        const antennaMat = new THREE.MeshStandardMaterial({
            color: 0x38bdf8,
            emissive: 0x60a5fa,
            emissiveIntensity: 0.85,
            metalness: 0.65,
            roughness: 0.2,
            transparent: true,
            opacity: 1.0
        });
        segMats.push(antennaMat);

        const antennaGroup = new THREE.Group();
        bodyPivot.add(antennaGroup);
        const antennaTipMat = new THREE.MeshBasicMaterial({ color: 0xf0abfc, transparent: true, opacity: 1.0 });
        segMats.push(antennaTipMat);

        const tipSprites = [];
        for (const side of [-1, 1]) {
            const curve = new THREE.CatmullRomCurve3([
                new THREE.Vector3(side * 0.016, 0.135, 0.015),
                new THREE.Vector3(side * 0.055, 0.245, 0.055),
                new THREE.Vector3(side * 0.125, 0.345, 0.075),
                new THREE.Vector3(side * 0.195, 0.395, 0.050)
            ]);
            const tube = new THREE.Mesh(new THREE.TubeGeometry(curve, 22, 0.0048, 8, false), antennaMat);
            tube.renderOrder = 4;
            antennaGroup.add(tube);

            const tip = new THREE.Mesh(new THREE.SphereGeometry(0.013, 12, 12), antennaTipMat);
            tip.position.set(side * 0.195, 0.395, 0.050);
            tip.renderOrder = 4;
            antennaGroup.add(tip);

            const tipGlow = new THREE.Sprite(
                new THREE.SpriteMaterial({
                    map: violetGlowTex,
                    blending: THREE.AdditiveBlending,
                    transparent: true,
                    depthWrite: false,
                    opacity: 0.85
                })
            );
            tipGlow.position.copy(tip.position);
            tipGlow.scale.set(0.085, 0.085, 1);
            tipGlow.renderOrder = 4;
            antennaGroup.add(tipGlow);
            tipSprites.push(tipGlow);
        }

        const foreW = 0.76;
        const scaleUnit = foreW / 457;
        const foreH = 300 * scaleUnit;
        const hindW = 303 * scaleUnit;
        const hindH = 279 * scaleUnit;
        const foreOffsetY = 125 * scaleUnit;
        const hindOffsetY = -119.5 * scaleUnit;

        const leftForePivot = new THREE.Group();
        const rightForePivot = new THREE.Group();
        const leftHindPivot = new THREE.Group();
        const rightHindPivot = new THREE.Group();

        leftForePivot.position.set(-0.022, 0.02, 0.012);
        rightForePivot.position.set(0.022, 0.02, 0.012);
        leftHindPivot.position.set(-0.020, -0.01, -0.008);
        rightHindPivot.position.set(0.020, -0.01, -0.008);
        bodyPivot.add(leftForePivot, rightForePivot, leftHindPivot, rightHindPivot);

        const leftForeMat = makeWingShader(foreWingTex, false, foreW);
        const rightForeMat = makeWingShader(foreWingTex, true, foreW);
        const leftHindMat = makeWingShader(hindWingTex, false, hindW);
        const rightHindMat = makeWingShader(hindWingTex, true, hindW);
        const wingMats = [leftForeMat, rightForeMat, leftHindMat, rightHindMat];

        const leftForeMesh = new THREE.Mesh(createCurvedWingGeometry(foreW, foreH, foreOffsetY, false), leftForeMat);
        const rightForeMesh = new THREE.Mesh(createCurvedWingGeometry(foreW, foreH, foreOffsetY, true), rightForeMat);
        const leftHindMesh = new THREE.Mesh(createCurvedWingGeometry(hindW, hindH, hindOffsetY, false), leftHindMat);
        const rightHindMesh = new THREE.Mesh(createCurvedWingGeometry(hindW, hindH, hindOffsetY, true), rightHindMat);

        leftForeMesh.renderOrder = 4;
        rightForeMesh.renderOrder = 4;
        leftHindMesh.renderOrder = 3;
        rightHindMesh.renderOrder = 3;

        leftForePivot.add(leftForeMesh);
        rightForePivot.add(rightForeMesh);
        leftHindPivot.add(leftHindMesh);
        rightHindPivot.add(rightHindMesh);

        const leftTipAnchor = new THREE.Object3D();
        leftTipAnchor.position.set(-foreW * 0.92, foreOffsetY + foreH * 0.28, 0.02);
        leftForePivot.add(leftTipAnchor);

        const rightTipAnchor = new THREE.Object3D();
        rightTipAnchor.position.set(foreW * 0.92, foreOffsetY + foreH * 0.28, 0.02);
        rightForePivot.add(rightTipAnchor);

        const auraSprite = new THREE.Sprite(
            new THREE.SpriteMaterial({
                map: auraGlowTex,
                blending: THREE.AdditiveBlending,
                transparent: true,
                depthWrite: false,
                opacity: 0.72
            })
        );
        auraSprite.scale.set(1.65, 1.35, 1);
        auraSprite.position.set(0, -0.08, -0.14);
        auraSprite.renderOrder = 2;
        root.add(auraSprite);

        const fadeBody = (fadeAlpha) => {
            for (const m of segMats) m.opacity = fadeAlpha;
            for (const sp of tipSprites) sp.material.opacity = 0.85 * fadeAlpha;
            for (const wm of wingMats) wm.uniforms.uFade.value = fadeAlpha;
        };

        return {
            root,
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
            auraGlowTex,
            fadeBody
        };
    }

    // Soft radial shockwave ring mesh for cinematic energy transformation
    function createShockwaveRing(scene) {
        const mat = new THREE.ShaderMaterial({
            uniforms: {
                uProgress: { value: 0.0 },
                uOpacity: { value: 0.0 }
            },
            transparent: true,
            blending: THREE.AdditiveBlending,
            depthWrite: false,
            depthTest: false,
            side: THREE.DoubleSide,
            vertexShader: `
            varying vec2 vUv;
            void main() {
                vUv = uv;
                gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
            }`,
            fragmentShader: `
            precision highp float;
            varying vec2 vUv;
            uniform float uProgress;
            uniform float uOpacity;

            void main() {
                if (uOpacity <= 0.001) discard;
                vec2 c = (vUv - 0.5) * 2.0;
                float r = length(c);
                float ringPos = uProgress * 0.92;
                float band = exp(-pow((r - ringPos) * 10.5, 2.0));
                float innerBand = exp(-pow((r - ringPos * 0.78) * 14.0, 2.0)) * 0.55;
                float centerFlash = exp(-r * r * 5.0) * (1.0 - smoothstep(0.0, 0.55, uProgress)) * 0.85;
                vec3 col = mix(vec3(0.18, 0.85, 1.0), vec3(0.68, 0.28, 0.98), smoothstep(0.0, 1.0, r));
                float fadeEdge = 1.0 - smoothstep(0.85, 1.0, r);
                vec3 outRgb = (col * (band + innerBand) + vec3(0.82, 0.94, 1.0) * centerFlash) * fadeEdge * uOpacity;
                gl_FragColor = vec4(outRgb, 1.0);
            }`
        });

        const mesh = new THREE.Mesh(new THREE.PlaneGeometry(10, 10), mat);
        mesh.position.set(0, 0, 2.5);
        mesh.renderOrder = 10;
        mesh.visible = false;
        scene.add(mesh);
        return { mesh, mat };
    }

    return {
        loadSafeTexture,
        makeGlowSpriteTexture,
        createButterflyRig,
        createShockwaveRing
    };
})();

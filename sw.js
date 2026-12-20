/**
 * EchoMind AI — Offline Local Asset Service Worker
 * Caches frontend UI pages, scripts, styles, fonts, and icons locally so EchoMind
 * runs seamlessly across browser restarts without internet access.
 * API endpoints (/api/*) ALWAYS go live to local FastAPI/Ollama and are never cached.
 */

const CACHE_NAME = "echomind-offline-v38";

const PRECACHE_ASSETS = [
    "./manifest.json",
    "./assets/echomind-icon.svg",
    "./offline.html",
    "./home.html",
    "./login.html",
    "./register.html",
    "./forgot-password.html",
    "./explore.html",
    "./chat.css",
    "./chat.js",
    "./chat-scene.js",
    "./voice.js",
    "./study.js",
    "./knowledge.js",
    "./lab.js",
    "./workspace.js",
    "./sos.js",
    "./privacy.css",
    "./privacy.js",
    "./style.css",
    "./script.js",
    "./butterfly-engine.js",
    "./login.css",
    "./login.js",
    "./register.css",
    "./register.js",
    "./forgot-password.css",
    "./forgot-password.js",
    "./assets/vendor/three.min.js",
    "./assets/vendor/fontawesome/css/all.min.css",
    "./assets/vendor/fonts/fonts.css",
    "./assets/chat-cosmic-bg.jpg",
    "./assets/nebula.jpg",
    "./assets/butterfly-ref.png",
    "./assets/atom-core.png",
    "./assets/atom.jpg",
    "./assets/chrome-hand.png",
    "./assets/robot-hand.png",
    "./assets/wing-fore.png",
    "./assets/wing-hind.png",
    "./assets/ast1.png",
    "./assets/ast2.png",
    "./assets/ast3.png"
];

self.addEventListener("install", (event) => {
    event.waitUntil(
        caches.open(CACHE_NAME).then(async (cache) => {
            // Precache in tiny batches of 4 so initial page load requests are never starved
            for (let i = 0; i < PRECACHE_ASSETS.length; i += 4) {
                const chunk = PRECACHE_ASSETS.slice(i, i + 4);
                await Promise.allSettled(
                    chunk.map((url) => cache.add(new Request(url, { cache: "reload" })).catch(() => null))
                );
            }
        })
    );
    self.skipWaiting();
});

self.addEventListener("activate", (event) => {
    event.waitUntil(
        caches.keys().then((keys) =>
            Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
        )
    );
    self.clients.claim();
});

self.addEventListener("fetch", (event) => {
    const req = event.request;
    if (req.method !== "GET") return;

    const url = new URL(req.url);
    if (url.origin !== self.location.origin) return;

    // Never cache live auth, AI chat, memory, PDF upload/RAG, or voice APIs
    if (url.pathname.startsWith("/api/")) return;

    // Never cache private HTML pages; only show offline.html if the laptop backend is unreachable
    if (url.pathname === "/chat.html" || url.pathname === "/privacy.html") {
        if (req.mode === "navigate") {
            event.respondWith(
                fetch(req).catch(() => caches.match("./offline.html"))
            );
        }
        return;
    }

    // Bypass byte-range & video requests so local MP4 loops smoothly via FastAPI 206 Partial Content
    if (req.headers.has("range") || /\.(?:mp4|webm|ogg)$/i.test(url.pathname)) return;

    // Serve local vendor fonts/icons/Three.js/images cache-first for instant page loads
    if (url.pathname.startsWith("/assets/")) {
        event.respondWith(
            caches.match(req).then((cached) => {
                if (cached) return cached;
                return fetch(req).then((networkRes) => {
                    if (networkRes && networkRes.ok) {
                        const copy = networkRes.clone();
                        caches.open(CACHE_NAME).then((cache) => cache.put(req, copy)).catch(() => {});
                    }
                    return networkRes;
                });
            })
        );
        return;
    }

    event.respondWith(
        fetch(req)
            .then((networkRes) => {
                if (networkRes && networkRes.ok) {
                    const copy = networkRes.clone();
                    caches.open(CACHE_NAME).then((cache) => cache.put(req, copy)).catch(() => {});
                }
                return networkRes;
            })
            .catch(() => caches.match(req))
    );
});

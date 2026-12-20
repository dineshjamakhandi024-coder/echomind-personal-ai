"""EchoMind AI — FastAPI Server (Auth, Per-User History, Ollama Chat & Static Web)."""

from contextlib import asynccontextmanager
from datetime import datetime
import asyncio
import json
from pathlib import Path
import re
import time
import uuid

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend import code_assistant, config, data_analyst, database, emotional_intelligence, file_generator, hardware, image_studio, intelligence, knowledge_engine, learning, math_engine, memory, multilingual, ollama_client, rag, safety, security, voice, workspace


@asynccontextmanager
async def lifespan(_app: FastAPI):
    database.init_db()
    file_generator.cleanup_stale_generated_files()
    # Warm local Ollama runtime & hardware GPU probe asynchronously so initial /api/auth/me stays instant
    asyncio.create_task(ollama_client.ensure_ollama_running())
    asyncio.create_task(hardware.get_system_recommendation())
    yield


app = FastAPI(title="EchoMind AI Local Server", version="1.0.0", lifespan=lifespan)


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"ok": False, "error": str(exc.detail)})


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError):
    errs = exc.errors()
    first_msg = errs[0].get("msg", "Invalid request input.") if errs else "Invalid request input."
    return JSONResponse(status_code=422, content={"ok": False, "error": first_msg})

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Accept"],
)

@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault(
        "Permissions-Policy",
        "geolocation=(self), camera=(), payment=(), microphone=(self)",
    )
    response.headers.setdefault(
        "Content-Security-Policy",
        (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; "
            "font-src 'self' data:; "
            "img-src 'self' data: blob:; "
            "media-src 'self' blob:; "
            "manifest-src 'self'; "
            "worker-src 'self'; "
            "connect-src 'self' http://127.0.0.1:11434 http://localhost:11434; "
            "object-src 'none'; "
            "frame-ancestors 'self'; "
            "base-uri 'self'"
        ),
    )
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


# Explicit safe frontend file allowlist so DB, .env, .session_secret & Python sources are never exposed
ALLOWED_STATIC_FILES = {
    "home.html",
    "explore.html",
    "login.html",
    "register.html",
    "forgot-password.html",
    "chat.html",
    "privacy.html",
    "style.css",
    "login.css",
    "register.css",
    "forgot-password.css",
    "chat.css",
    "privacy.css",
    "script.js",
    "butterfly-engine.js",
    "login.js",
    "register.js",
    "forgot-password.js",
    "chat-scene.js",
    "voice.js",
    "study.js",
    "knowledge.js",
    "lab.js",
    "workspace.js",
    "sos.js",
    "chat.js",
    "privacy.js",
    "sw.js",
    "manifest.json",
    "offline.html",
}
PRIVATE_STATIC_PAGES = {"chat.html", "privacy.html"}


EMAIL_PATTERN = r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$"


# -------------------------------------------------------------------------
# Request Schemas
# -------------------------------------------------------------------------
class RegisterRequest(BaseModel):
    fullName: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=254, pattern=EMAIL_PATTERN)
    password: str = Field(..., min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=254, pattern=EMAIL_PATTERN)
    password: str = Field(..., min_length=1, max_length=128)
    rememberMe: bool = False


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=254, pattern=EMAIL_PATTERN)


class ChatMessageItem(BaseModel):
    role: str
    content: str


class RenameConversationRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)


class CreateConversationRequest(BaseModel):
    conversationId: str | None = Field(default=None, max_length=80)
    title: str | None = Field(default="New Chat", max_length=120)
    projectId: str | None = Field(default="", max_length=120)
    assistantId: str | None = Field(default="", max_length=120)


class MessageFeedbackRequest(BaseModel):
    messageId: int | None = Field(default=None, ge=1)
    messageIndex: int | None = Field(default=None, ge=0)
    feedback: str = Field(default="", max_length=16)


class DocumentAnalyzeRequest(BaseModel):
    documentIds: list[str] = Field(..., min_length=1, max_length=10)
    task: str = Field(default="summarize", max_length=24)
    focusPrompt: str = Field(default="", max_length=400)
    language: str | None = Field(default="auto", max_length=16)
    model: str | None = None


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=600)
    category: str = Field(default="all", max_length=40)
    summarize: bool = True
    language: str | None = Field(default="auto", max_length=16)
    model: str | None = None


class KnowledgePackRequest(BaseModel):
    packId: str = Field(..., min_length=2, max_length=64)
    batchSize: int = Field(default=8, ge=2, le=24)


class DataInspectRequest(BaseModel):
    datasetId: str = Field(..., min_length=3, max_length=64)


class DataTransformRequest(BaseModel):
    datasetId: str = Field(..., min_length=3, max_length=64)
    action: str = Field(..., min_length=3, max_length=24)
    fillStrategy: str = Field(default="median", max_length=16)
    filterCol: str = Field(default="", max_length=120)
    filterOp: str = Field(default="contains", max_length=16)
    filterVal: str = Field(default="", max_length=240)
    groupCol: str = Field(default="", max_length=120)
    aggCol: str = Field(default="", max_length=120)
    aggFunc: str = Field(default="mean", max_length=16)


class DataChartRequest(BaseModel):
    datasetId: str = Field(..., min_length=3, max_length=64)
    chartType: str = Field(default="bar", max_length=16)
    xCol: str = Field(default="", max_length=120)
    yCol: str = Field(default="", max_length=120)


class DataAskRequest(BaseModel):
    datasetId: str = Field(..., min_length=3, max_length=64)
    question: str = Field(..., min_length=2, max_length=600)
    model: str | None = None


class DataReportRequest(BaseModel):
    datasetId: str = Field(..., min_length=3, max_length=64)
    aiNotes: str = Field(default="", max_length=8000)


class CodeAssistRequest(BaseModel):
    language: str = Field(default="Python", max_length=40)
    task: str = Field(default="generate", max_length=24)
    prompt: str = Field(default="", max_length=4000)
    code: str = Field(default="", max_length=20000)
    errorText: str = Field(default="", max_length=4000)
    responseLang: str | None = Field(default="auto", max_length=16)
    model: str | None = None


class RunPythonRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=20000)
    stdin: str = Field(default="", max_length=4000)


class ImageGenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=2, max_length=1200)
    negativePrompt: str = Field(default="", max_length=600)
    width: int = Field(default=512, ge=256, le=768)
    height: int = Field(default=512, ge=256, le=768)
    variations: int = Field(default=1, ge=1, le=4)
    seed: int = Field(default=-1)


class ChatRequest(BaseModel):
    conversationId: str | None = None
    message: str = Field(..., min_length=1, max_length=32000)
    messages: list[ChatMessageItem] | None = None
    model: str | None = None
    chatMode: str = Field(default="smart_chat", max_length=24)
    language: str | None = Field(default="auto", max_length=16)
    documentIds: list[str] | None = None
    projectId: str | None = Field(default=None, max_length=120)
    assistantId: str | None = Field(default=None, max_length=120)
    truncateCount: int | None = Field(default=None, ge=0)
    stream: bool = False


class StudyFlashcardsRequest(BaseModel):
    topic: str = Field(..., min_length=2, max_length=300)
    level: str = Field(default="Beginner", max_length=32)
    count: int = Field(default=8, ge=3, le=15)
    language: str | None = Field(default="auto", max_length=16)
    documentIds: list[str] | None = None
    model: str | None = None


class AssistantUpsertRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    description: str = Field(default="", max_length=300)
    instructions: str = Field(..., min_length=5, max_length=4000)
    preferredModel: str = Field(default="", max_length=80)
    documentIds: list[str] = Field(default_factory=list, max_length=25)
    icon: str = Field(default="fa-robot", max_length=50)


class ProjectUpsertRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    description: str = Field(default="", max_length=300)
    instructions: str = Field(default="", max_length=4000)
    documentIds: list[str] = Field(default_factory=list, max_length=40)
    preferredModel: str = Field(default="", max_length=80)


class CanvasDocUpsertRequest(BaseModel):
    title: str = Field(default="Untitled Draft", max_length=120)
    content: str = Field(default="", max_length=120000)
    docType: str = Field(default="document", max_length=30)
    language: str = Field(default="markdown", max_length=30)
    projectId: str = Field(default="", max_length=120)


class CanvasAiActionRequest(BaseModel):
    action: str = Field(..., min_length=3, max_length=24)
    content: str = Field(default="", max_length=80000)
    selection: str = Field(default="", max_length=25000)
    prompt: str = Field(default="", max_length=2000)
    title: str = Field(default="Untitled Draft", max_length=120)
    docType: str = Field(default="document", max_length=30)
    language: str = Field(default="markdown", max_length=30)
    model: str | None = None


class CanvasExportRequest(BaseModel):
    title: str = Field(default="Canvas Draft", max_length=120)
    content: str = Field(..., min_length=1, max_length=120000)
    format: str = Field(default="pdf", max_length=12)


class VoiceTtsRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=12000)
    lang: str = Field(default="en-US", max_length=16)
    rate: int = Field(default=0, ge=-4, le=4)
    voiceName: str | None = Field(default=None, max_length=160)


class TranslateRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=8000)
    sourceLang: str = Field(default="auto", max_length=16)
    targetLang: str = Field(default="en", max_length=16)
    model: str | None = None


class MemoryCreateRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=320)
    category: str = Field(default="context", max_length=32)


class MemoryUpdateRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=320)
    category: str | None = Field(default=None, max_length=32)


class MemoryToggleRequest(BaseModel):
    enabled: bool


class OfflineSettingsRequest(BaseModel):
    offlineMode: bool | None = None
    preferredModel: str | None = Field(default=None, max_length=120)


class StudyExplainRequest(BaseModel):
    topic: str = Field(..., min_length=1, max_length=300)
    level: str = Field(default="Beginner", max_length=32)
    language: str | None = Field(default="auto", max_length=16)
    documentIds: list[str] | None = None
    model: str | None = None


class StudyNotesRequest(BaseModel):
    topic: str = Field(..., min_length=1, max_length=300)
    level: str = Field(default="Beginner", max_length=32)
    language: str | None = Field(default="auto", max_length=16)
    documentIds: list[str] | None = None
    saveNote: bool = True
    model: str | None = None


class StudyPracticeRequest(BaseModel):
    topic: str = Field(..., min_length=1, max_length=300)
    difficulty: str = Field(default="Medium", max_length=24)
    count: int = Field(default=4, ge=2, le=6)
    language: str | None = Field(default="auto", max_length=16)
    documentIds: list[str] | None = None
    model: str | None = None


class StudyDocSummaryRequest(BaseModel):
    documentIds: list[str] | None = None
    focusTopic: str = Field(default="", max_length=240)
    level: str = Field(default="Beginner", max_length=32)
    language: str | None = Field(default="auto", max_length=16)
    model: str | None = None


class StudyQuizCreateRequest(BaseModel):
    topic: str = Field(..., min_length=1, max_length=300)
    questionType: str = Field(default="mcq", max_length=24)
    difficulty: str = Field(default="Medium", max_length=24)
    count: int = Field(default=3, ge=2, le=5)
    language: str | None = Field(default="auto", max_length=16)
    documentIds: list[str] | None = None
    model: str | None = None


class StudyQuizSubmitRequest(BaseModel):
    answers: dict[str, str] = Field(default_factory=dict)


class StudyExamPlanRequest(BaseModel):
    subject: str = Field(..., min_length=1, max_length=160)
    topic: str = Field(..., min_length=1, max_length=240)
    examDate: str = Field(..., min_length=8, max_length=20)
    language: str | None = Field(default="auto", max_length=16)
    documentIds: list[str] | None = None
    model: str | None = None


class StudyTaskToggleRequest(BaseModel):
    completed: bool


class SosSettingsRequest(BaseModel):
    emergencyIdentifier: str | None = Field(default=None, max_length=80)
    emergencyMessage: str | None = Field(default=None, max_length=500)
    silentDefault: bool | None = None
    alarmSound: str | None = Field(default=None, max_length=24)
    alarmVolume: float | None = Field(default=None, ge=0.0, le=1.0)
    relayEndpoint: str | None = Field(default=None, max_length=300)
    smsBridgeEndpoint: str | None = Field(default=None, max_length=300)
    smsGatewayMode: str | None = Field(default=None, max_length=32)
    smsBridgeToken: str | None = Field(default=None, max_length=200)
    allowOptionalOnlineFuture: bool | None = None


class SosContactRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    phoneOrHandle: str = Field(..., min_length=3, max_length=120)
    relationship: str = Field(default="", max_length=50)
    channelPreference: str = Field(default="sms_device", max_length=24)
    priority: int = Field(default=1, ge=1, le=5)
    notes: str = Field(default="", max_length=240)
    selected: bool = True


class SosLocationRequest(BaseModel):
    status: str = Field(default="unavailable", max_length=32)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    accuracyM: float | None = Field(default=None, ge=0.0)
    reason: str = Field(default="", max_length=200)


class SosTestSmsRequest(BaseModel):
    contactId: str = Field(default="", max_length=80)
    phoneNumber: str = Field(default="", max_length=40)
    location: SosLocationRequest | None = None


class SosCancelRequest(BaseModel):
    triggerSource: str = Field(default="sos_button", max_length=32)
    location: SosLocationRequest | None = None


class SosActivateRequest(BaseModel):
    triggerSource: str = Field(default="sos_button", max_length=32)
    isTest: bool = False
    location: SosLocationRequest | None = None
    deviceStatus: dict | None = None
    alarmStatus: str = Field(default="silent", max_length=24)
    contactIds: list[str] | None = Field(default=None, max_length=25)


class SosAlarmStatusRequest(BaseModel):
    alarmStatus: str = Field(..., min_length=3, max_length=24)


class SosTimerStartRequest(BaseModel):
    label: str = Field(default="Safe Journey Timer", max_length=80)
    durationMinutes: float = Field(default=15.0, ge=0.5, le=720.0)


class SosTimerExtendRequest(BaseModel):
    addMinutes: float = Field(default=5.0, ge=1.0, le=120.0)


class SosTimerExpireRequest(BaseModel):
    location: SosLocationRequest | None = None


class SosAssistantRequest(BaseModel):
    prompt: str = Field(default="", max_length=2000)
    model: str | None = None


class FileGenerateRequest(BaseModel):
    topic: str = Field(..., min_length=2, max_length=240)
    fileType: str = Field(..., min_length=3, max_length=8)
    slideCount: int = Field(default=8, ge=3, le=25)
    theme: str = Field(default="midnight", max_length=32)
    docStyle: str = Field(default="report", max_length=32)
    language: str | None = Field(default="auto", max_length=16)
    model: str | None = None
    conversationId: str | None = None
    sourceContent: str = Field(default="", max_length=12000)
    includeDiagrams: bool = True


def _build_title(first_message: str) -> str:
    clean = re.sub(r"\s+", " ", first_message).strip()
    if len(clean) <= 44:
        return clean or "New Chat"
    cut = clean[:44]
    idx = cut.rfind(" ")
    return f"{cut[:idx] if idx > 18 else cut}..."


# -------------------------------------------------------------------------
# Authentication Endpoints
# -------------------------------------------------------------------------
@app.post("/api/auth/register")
async def register(payload: RegisterRequest):
    if not re.search(r"[A-Za-z]", payload.password) or not re.search(r"\d", payload.password):
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"ok": False, "error": "Password must contain at least one letter and one number."},
        )

    with database.get_db() as conn:
        if database.get_user_by_email(conn, payload.email):
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content={"ok": False, "error": "An account with this email already exists."},
            )
        pw_hash = security.hash_password(payload.password)
        user = database.create_user(conn, payload.fullName, payload.email, pw_hash)

    return {"ok": True, "user": {"id": user["id"], "name": user["full_name"], "email": user["email"]}, "redirectUrl": "login.html?registered=1"}


@app.post("/api/auth/login")
async def login(payload: LoginRequest, response: Response):
    with database.get_db() as conn:
        row = database.get_user_by_email(conn, payload.email)
        if not row or not security.verify_password(row["password_hash"], payload.password):
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"ok": False, "error": "Invalid email or password."},
            )

        raw_token = security.generate_raw_token()
        ttl = config.SESSION_TTL_REMEMBER_SEC if payload.rememberMe else config.SESSION_TTL_DEFAULT_SEC
        database.create_session(conn, security.hash_token(raw_token), row["id"], ttl)

    security.set_session_cookie(response, raw_token, ttl, payload.rememberMe)
    return {
        "ok": True,
        "user": {"id": row["id"], "name": row["full_name"], "email": row["email"]},
        "redirectUrl": "chat.html",
    }


@app.post("/api/auth/logout")
async def logout(request: Request, response: Response):
    raw_token = request.cookies.get(config.SESSION_COOKIE_NAME)
    if raw_token:
        with database.get_db() as conn:
            database.delete_session(conn, security.hash_token(raw_token))
    security.clear_session_cookie(response)
    return {"ok": True}


@app.post("/api/auth/logout-all")
async def logout_all_sessions(
    response: Response,
    user: dict = Depends(security.require_authenticated_user),
):
    with database.get_db() as conn:
        revoked = database.delete_all_user_sessions(conn, user["id"])
    security.clear_session_cookie(response)
    return {"ok": True, "revokedSessions": revoked}


@app.get("/api/auth/me")
async def auth_me(user: dict = Depends(security.require_authenticated_user)):
    health = await ollama_client.check_ollama_health(autostart=False, timeout_sec=0.8)
    hw = await hardware.get_system_recommendation()
    with database.get_db() as conn:
        prefs = database.get_user_preferences(conn, user["id"])
        active_sessions = database.count_user_active_sessions(
            conn, user["id"], config.SESSION_IDLE_TIMEOUT_SEC
        )
    effective_model = prefs["preferredModel"] or health["activeModel"] or ""
    if prefs["preferredModel"] and health.get("models") and prefs["preferredModel"] not in health["models"]:
        effective_model = health["activeModel"] or prefs["preferredModel"]
    return {
        "ok": True,
        "authenticated": True,
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "createdAt": user.get("createdAt"),
        "lastActiveAt": user.get("lastActiveAt"),
        "sessionExpiresAt": user.get("sessionExpiresAt"),
        "idleTimeoutSec": config.SESSION_IDLE_TIMEOUT_SEC,
        "activeSessionsCount": active_sessions,
        "passwordHashing": "Argon2id (argon2-cffi)",
        "model": effective_model or None,
        "preferredModel": prefs["preferredModel"],
        "offlineMode": prefs["offlineMode"],
        "models": health.get("models") or [],
        "modelDetails": health.get("modelDetails") or [],
        "supportedLanguages": multilingual.get_model_supported_languages(effective_model),
        "memoryEnabled": prefs["memoryEnabled"],
        "embedModel": health.get("embedModel") or None,
        "embedReady": bool(health.get("embedReady")),
        "aiConnected": health["connected"],
        "aiError": health["error"],
        "hardware": hw,
    }


@app.post("/api/auth/forgot-password")
async def forgot_password(payload: ForgotPasswordRequest):
    with database.get_db() as conn:
        user = database.get_user_by_email(conn, payload.email)
        if user:
            raw_token = security.generate_raw_token()
            database.create_password_reset(conn, security.hash_token(raw_token), user["id"])

    return {
        "ok": True,
        "message": "If an account matches that email, a password reset token has been generated on the local server.",
    }


# -------------------------------------------------------------------------
# Local AI & Per-User Conversation Endpoints
# -------------------------------------------------------------------------
@app.get("/api/health")
async def health_check():
    db_ready = False
    try:
        with database.get_db() as conn:
            conn.execute("SELECT 1").fetchone()
        db_ready = True
    except Exception:
        db_ready = False
    ollama_status = await ollama_client.check_ollama_health(autostart=False, timeout_sec=1.2)
    return {
        "ok": True,
        "backendOnline": True,
        "databaseReady": db_ready,
        "sosReady": db_ready,
        "ollama": ollama_status,
        "supportedLanguages": multilingual.get_model_supported_languages(ollama_status.get("activeModel")),
    }


@app.get("/api/languages")
async def get_languages(
    model: str | None = None,
    user: dict = Depends(security.require_authenticated_user),
):
    _ = user
    health = await ollama_client.check_ollama_health()
    target_model = (model or "").strip() or health.get("activeModel") or ""
    return {
        "ok": True,
        "activeModel": target_model or None,
        "installedModels": health.get("models") or [],
        "languages": multilingual.get_model_supported_languages(target_model),
        "voiceCapabilities": await voice.get_capabilities(),
    }


@app.get("/api/conversations")
async def get_conversations(
    q: str = "",
    projectId: str = "",
    user: dict = Depends(security.require_authenticated_user),
):
    with database.get_db() as conn:
        threads = database.list_user_conversations(conn, user["id"], search_query=q, project_id=projectId)
    return {"ok": True, "conversations": threads}


@app.post("/api/conversations")
async def create_conversation(
    payload: CreateConversationRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    conv_id = (payload.conversationId or "").strip() or f"th_{uuid.uuid4().hex[:14]}"
    clean_title = re.sub(r"\s+", " ", (payload.title or "New Chat")).strip()[:120] or "New Chat"
    with database.get_db() as conn:
        try:
            created = database.create_user_conversation(
                conn,
                conv_id,
                user["id"],
                clean_title,
                project_id=payload.projectId or "",
                assistant_id=payload.assistantId or "",
            )
        except PermissionError:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for this conversation.")
    return {"ok": True, "conversation": created}


@app.get("/api/conversations/{conversation_id}")
async def get_single_conversation(conversation_id: str, user: dict = Depends(security.require_authenticated_user)):
    with database.get_db() as conn:
        conv = database.get_user_conversation(conn, conversation_id, user["id"])
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    return {"ok": True, "conversation": conv}


@app.patch("/api/conversations/{conversation_id}")
async def rename_conversation(
    conversation_id: str,
    payload: RenameConversationRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    clean_title = re.sub(r"\s+", " ", payload.title).strip()[:120]
    if not clean_title:
        return JSONResponse(status_code=400, content={"ok": False, "error": "Conversation title cannot be empty."})
    with database.get_db() as conn:
        updated = database.rename_user_conversation(conn, conversation_id, user["id"], clean_title)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    return {"ok": True, "id": conversation_id, "title": clean_title}


@app.delete("/api/conversations/{conversation_id}")
async def delete_conversation(conversation_id: str, user: dict = Depends(security.require_authenticated_user)):
    with database.get_db() as conn:
        deleted = database.delete_user_conversation(conn, conversation_id, user["id"])
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    return {"ok": True}


@app.delete("/api/conversations")
async def clear_conversations(user: dict = Depends(security.require_authenticated_user)):
    with database.get_db() as conn:
        deleted_count = database.clear_user_conversations(conn, user["id"])
    return {"ok": True, "deletedCount": deleted_count}


@app.post("/api/conversations/{conversation_id}/messages/feedback")
async def set_conversation_message_feedback(
    conversation_id: str,
    payload: MessageFeedbackRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    fb = payload.feedback.strip().lower()
    if fb not in ("up", "down", ""):
        return JSONResponse(status_code=400, content={"ok": False, "error": "Invalid feedback value."})
    with database.get_db() as conn:
        updated = database.set_message_feedback(
            conn,
            conversation_id,
            user["id"],
            fb,
            message_id=payload.messageId,
            message_index=payload.messageIndex,
        )
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation message not found.")
    return {"ok": True, **updated}


@app.post("/api/conversations/{conversation_id}/summary")
async def generate_conversation_summary(
    conversation_id: str,
    user: dict = Depends(security.require_authenticated_user),
):
    with database.get_db() as conn:
        conv = database.get_user_conversation(conn, conversation_id, user["id"])
        prefs = database.get_user_preferences(conn, user["id"])
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    health = await ollama_client.check_ollama_health()
    if not health.get("connected"):
        return JSONResponse(
            status_code=503,
            content={"ok": False, "error": health.get("error") or "Local AI model is not running."},
        )
    target_model = prefs["preferredModel"] or health.get("activeModel") or ""
    res = await memory.refresh_conversation_summary(conversation_id, user["id"], target_model, force=True)
    if not res:
        return JSONResponse(status_code=400, content={"ok": False, "error": "Unable to summarize this conversation yet."})
    return {"ok": True, **res}


@app.get("/api/documents")
async def list_documents(user: dict = Depends(security.require_authenticated_user)):
    with database.get_db() as conn:
        docs = database.list_user_documents(conn, user["id"])
    return {"ok": True, "documents": docs}


@app.delete("/api/documents")
async def clear_documents(user: dict = Depends(security.require_authenticated_user)):
    with database.get_db() as conn:
        deleted_count = database.clear_user_documents(conn, user["id"])
    return {"ok": True, "deletedCount": deleted_count}


@app.post("/api/documents/upload")
async def upload_documents(
    files: list[UploadFile] = File(...),
    user: dict = Depends(security.require_authenticated_user),
):
    if not files:
        return JSONResponse(status_code=400, content={"ok": False, "error": "Please select at least one file."})
    if len(files) > 10:
        return JSONResponse(status_code=400, content={"ok": False, "error": "Upload up to 10 documents per batch."})

    uploaded_docs: list[dict] = []
    for upload in files:
        safe_name = Path(upload.filename or "").name.strip()
        if not safe_name:
            return JSONResponse(status_code=400, content={"ok": False, "error": "Uploaded file is missing a filename."})

        ext = Path(safe_name).suffix.lower()
        if ext not in rag.ALLOWED_DOC_EXTENSIONS:
            return JSONResponse(
                status_code=400,
                content={
                    "ok": False,
                    "error": f"Unsupported file format for '{safe_name}'. Please upload a PDF, DOCX, XLSX, CSV, TXT, JSON, image, or code file.",
                },
            )

        raw_bytes = await upload.read(config.MAX_UPLOAD_BYTES + 1)
        if not raw_bytes:
            return JSONResponse(status_code=400, content={"ok": False, "error": f"'{safe_name}' is empty."})
        if len(raw_bytes) > config.MAX_UPLOAD_BYTES:
            max_mb = config.MAX_UPLOAD_BYTES // (1024 * 1024)
            return JSONResponse(
                status_code=413,
                content={"ok": False, "error": f"'{safe_name}' exceeds the {max_mb} MB file size limit."},
            )

        try:
            doc_meta = await rag.ingest_user_document(user["id"], safe_name, raw_bytes)
        except rag.DocumentExtractionError as exc:
            return JSONResponse(status_code=422, content={"ok": False, "error": str(exc)})
        except ollama_client.OllamaUnavailableError as exc:
            return JSONResponse(status_code=503, content={"ok": False, "error": str(exc)})

        uploaded_docs.append(doc_meta)

    return {"ok": True, "documents": uploaded_docs}


@app.delete("/api/documents/{document_id}")
async def delete_document(document_id: str, user: dict = Depends(security.require_authenticated_user)):
    with database.get_db() as conn:
        deleted = database.delete_user_document(conn, document_id, user["id"])
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    return {"ok": True}


@app.post("/api/documents/analyze")
async def analyze_documents_endpoint(
    payload: DocumentAnalyzeRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    doc_ids = [d.strip() for d in payload.documentIds if d and d.strip()]
    if not doc_ids:
        return JSONResponse(status_code=400, content={"ok": False, "error": "Select at least one document."})

    with database.get_db() as conn:
        owned_ids = {d["id"] for d in database.list_user_documents(conn, user["id"])}
        prefs = database.get_user_preferences(conn, user["id"])
    if any(did not in owned_ids for did in doc_ids):
        return JSONResponse(status_code=403, content={"ok": False, "error": "Access denied for one or more documents."})

    health = await ollama_client.check_ollama_health()
    if not health.get("connected"):
        return JSONResponse(status_code=503, content={"ok": False, "error": health.get("error") or "Local AI model is not running."})

    target_model = (payload.model or "").strip() or prefs["preferredModel"] or health.get("activeModel") or ""
    lang_res = multilingual.resolve_target_language(payload.focusPrompt or payload.task, payload.language, target_model)
    try:
        result = await rag.analyze_selected_documents(
            user["id"],
            doc_ids,
            payload.task,
            payload.focusPrompt,
            target_model,
            lang_res["responseLabel"],
        )
    except rag.DocumentExtractionError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
    except ollama_client.OllamaUnavailableError as exc:
        return JSONResponse(status_code=503, content={"ok": False, "error": str(exc)})
    return {"ok": True, **result}


# -------------------------------------------------------------------------
# Offline File Generation & Secure Download Endpoints (PPTX / PDF / DOCX)
# -------------------------------------------------------------------------
_FILE_MEDIA_TYPES = {
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


@app.post("/api/files/generate")
async def generate_file_endpoint(
    payload: FileGenerateRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    with database.get_db() as conn:
        user_prefs = database.get_user_preferences(conn, user["id"])
    if user_prefs["offlineMode"] and not ollama_client.is_loopback_base_url(config.OLLAMA_BASE_URL):
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"ok": False, "error": "Offline Mode is active: non-local AI runtime endpoints are blocked."},
        )

    try:
        file_rec = await file_generator.generate_file_for_user(
            user["id"],
            file_type=payload.fileType,
            topic=payload.topic,
            slide_count=payload.slideCount,
            theme=payload.theme,
            doc_style=payload.docStyle,
            language=payload.language or "auto",
            requested_model=payload.model,
            conversation_id=payload.conversationId,
            source_context=payload.sourceContent,
            include_diagrams=payload.includeDiagrams,
        )
    except file_generator.FileValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
    except (file_generator.FileDependencyError, file_generator.FileGenerationError, ollama_client.OllamaUnavailableError) as exc:
        return JSONResponse(status_code=503, content={"ok": False, "error": str(exc)})

    return {"ok": True, "file": file_rec}


@app.get("/api/files")
async def list_files_endpoint(user: dict = Depends(security.require_authenticated_user)):
    with database.get_db() as conn:
        files = database.list_user_generated_files(conn, user["id"])
    return {"ok": True, "files": files}


@app.get("/api/files/{file_id}/download")
async def download_generated_file(file_id: str, user: dict = Depends(security.require_authenticated_user)):
    with database.get_db() as conn:
        file_rec = database.get_generated_file(conn, file_id, user["id"])
    if not file_rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Generated file not found.")

    file_path = Path(file_rec["storagePath"]).resolve()
    base_dir = file_generator.GENERATED_DIR.resolve()
    if not file_path.is_relative_to(base_dir) or not file_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Generated file is no longer available on disk.")

    media_type = _FILE_MEDIA_TYPES.get(file_rec["fileType"], "application/octet-stream")
    return FileResponse(
        path=str(file_path),
        media_type=media_type,
        filename=file_rec["filename"],
        headers={"Cache-Control": "no-store"},
    )


@app.post("/api/chat")
async def chat_endpoint(payload: ChatRequest, user: dict = Depends(security.require_authenticated_user)):
    user_message = payload.message.strip()
    if not user_message:
        return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content={"ok": False, "error": "Message cannot be empty."})

    conv_id = (payload.conversationId or "").strip() or f"th_{uuid.uuid4().hex[:14]}"
    requested_doc_ids = [d.strip() for d in (payload.documentIds or []) if d and d.strip()]
    req_project_id = (payload.projectId or "").strip() if payload.projectId is not None else None
    req_assistant_id = (payload.assistantId or "").strip() if payload.assistantId is not None else None

    active_project: dict | None = None
    active_assistant: dict | None = None

    with database.get_db() as conn:
        owner = database.get_conversation_owner(conn, conv_id)
        if owner is not None and owner != user["id"]:
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"ok": False, "error": "Access denied for this conversation."},
            )

        existing_conv = database.get_user_conversation(conn, conv_id, user["id"]) if owner == user["id"] else None
        effective_project_id = req_project_id if req_project_id is not None else (existing_conv.get("projectId", "") if existing_conv else "")
        effective_assistant_id = req_assistant_id if req_assistant_id is not None else (existing_conv.get("assistantId", "") if existing_conv else "")

        if effective_project_id:
            active_project = database.get_project(conn, effective_project_id, user["id"])
            if active_project is None:
                effective_project_id = ""
        if effective_assistant_id:
            workspace.ensure_user_presets(conn, user["id"])
            active_assistant = database.get_custom_assistant(conn, effective_assistant_id, user["id"])
            if active_assistant is None:
                effective_assistant_id = ""

        if requested_doc_ids:
            owned_ids = {d["id"] for d in database.list_user_documents(conn, user["id"])}
            if any(did not in owned_ids for did in requested_doc_ids):
                return JSONResponse(
                    status_code=status.HTTP_403_FORBIDDEN,
                    content={"ok": False, "error": "Access denied for one or more requested documents."},
                )
        else:
            owned_ids = {d["id"] for d in database.list_user_documents(conn, user["id"])}

        # Merge bound project and assistant documents without duplicates
        seen_docs = set(requested_doc_ids)
        for src_docs in (
            (active_project or {}).get("documentIds") or [],
            (active_assistant or {}).get("documentIds") or [],
        ):
            for did in src_docs:
                if did in owned_ids and did not in seen_docs:
                    seen_docs.add(did)
                    requested_doc_ids.append(did)

        if owner == user["id"] and payload.truncateCount is not None:
            database.truncate_conversation_messages(conn, conv_id, user["id"], payload.truncateCount)

        stored_history = database.get_conversation_messages(conn, conv_id, user["id"]) if owner == user["id"] else []
        conv_summary_meta = (
            database.get_conversation_summary_meta(conn, conv_id, user["id"])
            if owner == user["id"]
            else {"summary": ""}
        )

    emotion_analysis = emotional_intelligence.analyze_emotional_context(user_message, stored_history)
    requested_chat_mode = intelligence.normalize_mode(payload.chatMode)
    # In explicit Document Mode with no checked docs, search all documents owned by this user automatically
    if requested_chat_mode == "document" and not requested_doc_ids and owned_ids:
        requested_doc_ids = list(owned_ids)

    early_file_req = file_generator.detect_file_request(user_message)
    early_img_req = image_studio.detect_image_prompt(user_message)
    recent_history, earlier_snippets = memory.select_conversation_window(stored_history, user_message)
    math_res: dict[str, Any] = (
        math_engine.solve_verified_math(user_message)
        if (not emotion_analysis["isSensitive"] and early_file_req is None and early_img_req is None)
        else {"handled": False}
    )
    route_info = intelligence.route_question(
        requested_mode=requested_chat_mode,
        user_message=user_message,
        recent_history=recent_history,
        is_emotional_sensitive=emotion_analysis["isSensitive"],
        has_selected_docs=bool(requested_doc_ids),
        math_handled=bool(math_res.get("handled")),
    )
    mode_info = {
        "mode": route_info["mode"],
        "autoRouted": route_info["autoRouted"],
        "label": route_info["label"],
    }
    style_info = route_info["style"]
    followup_info = route_info["followup"]
    is_emotional_turn = (mode_info["mode"] == "emotional")
    if is_emotional_turn and not emotion_analysis["isSensitive"]:
        emotion_analysis = {
            **emotion_analysis,
            "category": "emotional_distress",
            "isSensitive": True,
            "themes": ["user_requested_emotional_support"],
        }

    rag_context = ""
    rag_sources: list[dict] = []
    kb_context = ""
    kb_sources: list[dict] = []
    if requested_doc_ids and not emotion_analysis["isSensitive"]:
        try:
            rag_context, rag_sources = await rag.retrieve_context_for_query(
                user["id"], user_message, requested_doc_ids
            )
        except ollama_client.OllamaUnavailableError as exc:
            return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content={"ok": False, "error": str(exc)})
    elif route_info["needsKbRetrieval"] and early_file_req is None and early_img_req is None:
        try:
            kb_top_k = 5 if mode_info["mode"] == "document" else 4
            kb_context, kb_sources = await knowledge_engine.retrieve_knowledge_for_chat(user["id"], user_message, top_k=kb_top_k)
            if kb_sources:
                rag_sources = kb_sources
        except Exception:
            kb_context = ""
            kb_sources = []

    with database.get_db() as conn:
        user_prefs = database.get_user_preferences(conn, user["id"])

    if user_prefs["offlineMode"] and not ollama_client.is_loopback_base_url(config.OLLAMA_BASE_URL):
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={
                "ok": False,
                "error": "Offline Mode is active: non-local AI runtime endpoints are blocked.",
            },
        )

    health = await ollama_client.check_ollama_health()
    if not health.get("connected"):
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"ok": False, "error": health.get("error") or "Local AI model is not running."},
        )

    preferred_ws_model = (
        (active_assistant or {}).get("preferredModel")
        or (active_project or {}).get("preferredModel")
        or ""
    ).strip()
    explicit_req_model = (payload.model or "").strip() or preferred_ws_model or (user_prefs.get("preferredModel") or "").strip()
    installed_models = health.get("models") or []
    if explicit_req_model:
        target_model = explicit_req_model
    elif emotion_analysis["isSensitive"]:
        target_model = emotional_intelligence.select_best_emotional_model(installed_models, health.get("activeModel") or "")
    else:
        target_model = health.get("activeModel") or ""
    if explicit_req_model and installed_models and explicit_req_model not in installed_models:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={
                "ok": False,
                "modelMissing": True,
                "error": f"Selected local model '{explicit_req_model}' is missing in Ollama. Installed models: {', '.join(installed_models)}.",
            },
        )
    if not target_model:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"ok": False, "modelMissing": True, "error": "No local Ollama chat model is installed or available."},
        )
    lang_resolution = multilingual.resolve_target_language(user_message, payload.language, target_model)
    if not lang_resolution["supportedByModel"]:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "ok": False,
                "unsupportedLanguage": True,
                "error": lang_resolution["unsupportedReason"],
                "detectedLanguage": lang_resolution["detected"],
                "responseLang": lang_resolution["responseLang"],
            },
        )

    local_now = datetime.now().astimezone()
    current_datetime_str = local_now.strftime("%A, %B %d, %Y at %I:%M %p (%Z)")

    system_msgs = [
        {"role": "system", "content": m.content.strip()}
        for m in (payload.messages or [])
        if m.role == "system" and m.content.strip()
    ]
    custom_parts: list[str] = []
    if system_msgs:
        custom_parts.append(system_msgs[0]["content"])
    if active_assistant and active_assistant.get("instructions"):
        custom_parts.append(f"ACTIVE CUSTOM ASSISTANT ({active_assistant['name']}):\n{active_assistant['instructions']}")
    if active_project and active_project.get("instructions"):
        custom_parts.append(f"PROJECT WORKSPACE ({active_project['name']}):\n{active_project['instructions']}")
    custom_system = "\n\n".join(custom_parts)
    multilingual_instruction = multilingual.build_multilingual_system_instruction(
        lang_resolution,
        custom_system_prompt=custom_system,
        current_datetime_str=current_datetime_str,
    )

    model_user_turn = multilingual.format_user_turn_for_model(user_message, lang_resolution)
    hw_rec = await hardware.get_system_recommendation()
    total_ram_gb = float(hw_rec.get("totalRamGb") or 8.0)
    free_ram_gb = float(hw_rec.get("freeRamGb") or 0.0)
    low_ram = (0.0 < total_ram_gb <= 9.5)
    model_mem_warning = hardware.get_model_memory_warning(target_model, free_ram_gb, total_ram_gb)
    sampling_opts = intelligence.get_sampling_options(
        mode_info["mode"],
        style_info,
        total_ram_gb=total_ram_gb,
        domain=route_info["domain"],
    )

    active_history = intelligence.select_history_for_mode(recent_history, followup_info, low_ram=low_ram)
    prior_assistant_msgs = [
        str(m.get("content") or "")
        for m in stored_history[-6:]
        if str(m.get("role") or "").lower() == "assistant" and m.get("content")
    ]
    retrieved_memories = [] if is_emotional_turn else await memory.retrieve_relevant_memories(user["id"], user_message)
    prior_snippets = [] if (is_emotional_turn or followup_info["isTopicShift"]) else memory.retrieve_prior_thread_context(user["id"], conv_id, user_message)
    memory_context_block = memory.format_memory_context_block(
        retrieved_memories,
        [] if followup_info["isTopicShift"] else earlier_snippets,
        prior_snippets,
        conversation_summary="" if followup_info["isTopicShift"] else conv_summary_meta.get("summary", ""),
    )

    if rag_context:
        rag_extra_mode = ""
        if rag._COMPARE_QUERY_RE.search(user_message):
            rag_extra_mode = (
                "MODE — MULTI-DOCUMENT COMPARISON: Compare all referenced documents side by side. "
                "Highlight Similarities, Key Differences, and present a clear Markdown comparison table, citing filenames and page/sheet numbers.\n"
            )
        elif rag._EXTRACT_QUERY_RE.search(user_message):
            rag_extra_mode = (
                "MODE — INFORMATION EXTRACTION: Extract structured key entities, dates, metrics/numbers, "
                "definitions, and action items cleanly in bullet lists or tables with exact source citations.\n"
            )
        rag_system = {
            "role": "system",
            "content": (
                "You are EchoMind AI Document & Knowledge Assistant. Read the DOCUMENT EXCERPTS provided below carefully "
                "and answer the USER QUESTION with clear citations like (Filename, Page 2).\n"
                "Always clearly distinguish:\n"
                "1. **From local documents:** facts directly stated in the excerpts.\n"
                "2. **General local model knowledge:** helpful background context NOT in the excerpts (only if useful, clearly labeled).\n"
                "3. **Not available offline:** if the excerpts do not contain the answer, say clearly: 'The uploaded document(s) do not mention that information.'\n"
                "Never pretend you have internet access or invent citations.\n"
                f"{rag_extra_mode}"
                f"LOCAL SYSTEM CLOCK: {current_datetime_str}\n"
                f"RESPONSE LANGUAGE: Respond in {lang_resolution['responseLabel']}."
            ),
        }
        rag_user_turn = (
            f"DOCUMENT EXCERPTS:\n{rag_context}\n\n"
            f"USER QUESTION:\n{model_user_turn}"
        )
        model_messages = [rag_system] + active_history[-4:] + [{"role": "user", "content": rag_user_turn}]
    elif is_emotional_turn:
        emotional_system = emotional_intelligence.build_emotional_system_instruction(
            emotion_analysis,
            language_label=lang_resolution["responseLabel"],
        )
        if custom_system:
            emotional_system = f"{custom_system}\n\n{emotional_system}"
        if memory_context_block:
            emotional_system = f"{emotional_system}\n\n{memory_context_block}"
        else:
            emotional_system += "\n\nDo not invent memories or assume facts the user has not shared."
        model_messages = (
            [{"role": "system", "content": emotional_system}]
            + active_history
            + [{"role": "user", "content": model_user_turn}]
        )
    else:
        if lang_resolution["responseLang"] in ("kn", "hi"):
            base_system = multilingual_instruction
        else:
            base_system = intelligence.build_mode_system_prompt(
                mode=mode_info["mode"],
                user_message=user_message,
                language_label=lang_resolution["responseLabel"],
                style_info=style_info,
                followup_info=followup_info,
                current_datetime_str=current_datetime_str,
                custom_system_prompt=custom_system,
                domain=route_info["domain"],
                is_realtime_blocked=route_info["isRealtimeBlocked"],
                is_ambiguous=route_info["isAmbiguous"],
                verified_math_note=str(math_res.get("promptNote") or ""),
            )
        combined_system = (
            f"{base_system}\n\n{memory_context_block}"
            if memory_context_block
            else (
                f"{base_system}\n\n"
                "Do not invent memories or claim to know prior facts about the user unless stated above."
            )
        )
        if kb_context:
            combined_system += (
                "\n\nLOCAL KNOWLEDGE BASE EXCERPTS (cite titles/sections clearly and distinguish:\n"
                "1. From local knowledge base vs 2. General local model knowledge vs 3. Unavailable offline):\n"
                f"{kb_context}"
            )
        elif mode_info["mode"] == "document":
            combined_system += (
                "\n\nLOCAL DOCUMENT STATUS: No matching passages were found in uploaded documents or the local knowledge base for this question. "
                "Explicitly state that this information was not found in your local documents, then only offer clearly labeled general local model knowledge if genuinely known."
            )
        model_messages = (
            [{"role": "system", "content": combined_system}]
            + active_history
            + [{"role": "user", "content": model_user_turn}]
        )

    async def _delayed_summary_refresh(target_conv_id: str, uid: str, used_model: str) -> None:
        await asyncio.sleep(1.5)
        await memory.refresh_conversation_summary(target_conv_id, uid, used_model, force=False)

    def _finalize_chat_turn(
        reply_text: str,
        model_used: str,
        generated_file: dict | None = None,
        generated_images: list[dict] | None = None,
        done_reason: str = "",
        quality_flags: dict | None = None,
    ) -> dict:
        if not generated_file and not generated_images and is_emotional_turn:
            reply_text = emotional_intelligence.sanitize_emotional_response(reply_text, emotion_analysis)
        elif not generated_file and not generated_images:
            qc_final = intelligence.inspect_and_clean_response(
                reply_text,
                prior_assistant_msgs,
                is_followup=bool(followup_info.get("isFollowUp")),
            )
            if qc_final["text"]:
                reply_text = qc_final["text"]
            if quality_flags is None:
                quality_flags = {
                    "hadRepetition": qc_final["hadRepetition"],
                    "echoedPrior": qc_final["echoedPrior"],
                    "droppedRepeats": qc_final["droppedRepeats"],
                }
        msg_meta: dict[str, Any] = {}
        if generated_file:
            msg_meta["generatedFile"] = generated_file
        if generated_images:
            msg_meta["generatedImages"] = generated_images
        if done_reason:
            msg_meta["doneReason"] = done_reason
        if math_res.get("handled"):
            msg_meta["toolUsed"] = math_res.get("verifiedBy", "Local Math Solver")
            msg_meta["verifiedComputation"] = {
                "domain": math_res.get("domain"),
                "problem": math_res.get("problem"),
                "exactResult": math_res.get("exactResult"),
                "verifiedBy": math_res.get("verifiedBy"),
            }
        with database.get_db() as conn:
            saved_title = database.upsert_conversation(
                conn,
                conv_id,
                user["id"],
                _build_title(user_message),
                project_id=effective_project_id,
                assistant_id=effective_assistant_id,
            )
            database.append_message(conn, conv_id, "user", user_message)
            assistant_msg_id = database.append_message(conn, conv_id, "assistant", reply_text, metadata=msg_meta or None)

        if not generated_file and not generated_images:
            asyncio.create_task(_delayed_summary_refresh(conv_id, user["id"], model_used))

        suggested_memory = (
            None
            if (generated_file or generated_images or is_emotional_turn)
            else memory.detect_memory_candidate(user["id"], user_message)
        )
        out = {
            "ok": True,
            "conversationId": conv_id,
            "projectId": effective_project_id,
            "assistantId": effective_assistant_id,
            "assistantMessageId": assistant_msg_id,
            "title": saved_title,
            "updatedAt": int(time.time()) * 1000,
            "reply": reply_text,
            "model": model_used,
            "chatMode": mode_info["mode"],
            "chatModeLabel": mode_info["label"],
            "chatModeAuto": bool(mode_info.get("autoRouted")),
            "domain": route_info["domain"],
            "domainLabel": route_info["domainLabel"],
            "responseStyle": style_info["label"],
            "doneReason": done_reason,
            "truncated": done_reason == "length",
            "modelWarning": model_mem_warning or None,
            "toolUsed": msg_meta.get("toolUsed"),
            "verifiedComputation": msg_meta.get("verifiedComputation"),
            "qualityFlags": quality_flags,
            "language": lang_resolution["responseLang"],
            "detectedLanguage": lang_resolution["detected"],
            "usedMemories": [
                {
                    "id": m["id"],
                    "category": m["category"],
                    "categoryLabel": m["categoryLabel"],
                    "content": m["content"],
                }
                for m in retrieved_memories
            ],
            "suggestedMemory": suggested_memory,
            "sources": rag_sources,
        }
        if generated_file:
            out["generatedFile"] = generated_file
        if generated_images:
            out["generatedImages"] = generated_images
        return out

    # Explicit file-generation intent (PowerPoint, PDF, Word DOCX) -> create real downloadable file
    file_req = file_generator.detect_file_request(user_message)
    if file_req is not None:
        source_ctx = rag_context
        effective_topic = (file_req.get("topic") or "").strip()
        if (not source_ctx) and (file_req["convertPrior"] or file_req.get("needsTopicFallback")) and stored_history:
            source_ctx = "\n\n".join(
                f"{m['role'].capitalize()}: {m['content']}" for m in stored_history[-6:] if m.get("content")
            )
            if not effective_topic:
                last_user = next(
                    (m["content"] for m in reversed(stored_history) if m.get("role") == "user" and m.get("content")),
                    "",
                )
                effective_topic = _build_title(last_user) if last_user else "Conversation Summary"
        file_req["topic"] = effective_topic

        has_uploaded_syllabus = bool(source_ctx and len(source_ctx.strip()) >= 80)
        notes_preview = ""
        if file_req.get("isNotesMode"):
            meta = file_req.get("academicMeta") or {}
            doc_lbl = meta.get("documentTitle") or file_req["topic"]
            lvl_lbl = meta.get("academicLevel") or "General Engineering"
            syllabus_msg = (
                "Using your uploaded/attached syllabus or reference material."
                if has_uploaded_syllabus
                else "No official syllabus was provided, so these notes follow a general engineering structure (not a verified university syllabus)."
            )
            notes_preview = (
                f"**DOCUMENT:** {doc_lbl}\n"
                f"**COURSE:** {meta.get('course') or doc_lbl}\n"
                f"**LEVEL:** {lvl_lbl}\n"
                f"**FORMAT:** Detailed Study Notes\n"
                f"**LANGUAGE:** {lang_resolution['responseLabel']}\n\n"
                f"> *Note:* {syllabus_msg}\n\n"
            )

        async def _execute_file_generation(progress_cb: Any = None):
            return await file_generator.generate_file_for_user(
                user["id"],
                file_type=file_req["fileType"],
                topic=file_req["topic"],
                slide_count=file_req["slideCount"],
                theme=file_req["theme"],
                doc_style=file_req["docStyle"],
                language=lang_resolution["responseLang"],
                requested_model=target_model,
                conversation_id=conv_id,
                source_context=source_ctx,
                include_diagrams=file_req["includeDiagrams"],
                focus_note=file_req.get("focusNote", ""),
                detail_level=file_req.get("detailLevel", "detailed"),
                is_notes_mode=bool(file_req.get("isNotesMode")),
                academic_meta=file_req.get("academicMeta"),
                progress_cb=progress_cb,
            )

        def _build_file_summary(f_rec: dict) -> str:
            if f_rec["fileType"] == "pptx":
                return (
                    f"Generated your **{f_rec['slideCount']}-slide PowerPoint presentation** on **{f_rec['title']}** "
                    f"(`{f_rec['filename']}`) using local model `{f_rec.get('model') or target_model}`.\n\n"
                    "Click **Download PowerPoint** below to save the editable `.pptx` file."
                )
            if f_rec["fileType"] == "pdf":
                subj = f_rec.get("subject") or f_rec["title"]
                header_prefix = notes_preview if notes_preview else ""
                return (
                    f"{header_prefix}"
                    f"**PDF CREATED SUCCESSFULLY**\n\n"
                    f"- **Filename:** `{f_rec['filename']}`\n"
                    f"- **Subject:** {subj}\n"
                    f"- **Pages:** {f_rec['pageCount']}\n"
                    f"- **Model:** `{f_rec.get('model') or target_model}`\n\n"
                    "Click **Download PDF** below to save the document."
                )
            if f_rec["fileType"] == "xlsx":
                return (
                    f"**EXCEL WORKBOOK CREATED SUCCESSFULLY**\n\n"
                    f"- **Filename:** `{f_rec['filename']}`\n"
                    f"- **Subject:** {f_rec.get('subject') or f_rec['title']}\n"
                    f"- **Sheets:** {f_rec.get('sheetCount') or f_rec.get('pageCount') or 2} (includes Excel formulas & chart)\n"
                    f"- **Model:** `{f_rec.get('model') or target_model}`\n\n"
                    "Click **Download Excel** below to save the editable `.xlsx` workbook."
                )
            return (
                f"Generated your **Word document** on **{f_rec['title']}** "
                f"(`{f_rec['filename']}`) using local model `{f_rec.get('model') or target_model}`.\n\n"
                "Click **Download DOCX** below to save the editable `.docx` file."
            )

        if payload.stream:
            async def _file_ndjson_stream():
                yield json.dumps(
                    {
                        "type": "meta",
                        "conversationId": conv_id,
                        "model": target_model,
                        "language": lang_resolution["responseLang"],
                        "detectedLanguage": lang_resolution["detected"],
                        "usedMemories": [],
                        "sources": rag_sources,
                    }
                ) + "\n"
                if notes_preview:
                    yield json.dumps(
                        {
                            "type": "delta",
                            "delta": notes_preview + "*Generating structured subject-wise notes locally via Ollama...*\n",
                            "model": target_model,
                        }
                    ) + "\n"
                progress_q: asyncio.Queue[str] = asyncio.Queue()

                def _push_progress(status_msg: str) -> None:
                    progress_q.put_nowait(status_msg)

                gen_task = asyncio.create_task(_execute_file_generation(progress_cb=_push_progress))
                try:
                    while not gen_task.done():
                        try:
                            msg = await asyncio.wait_for(progress_q.get(), timeout=2.0)
                            yield json.dumps(
                                {"type": "delta", "delta": f"\n- *{msg}*", "model": target_model}
                            ) + "\n"
                        except asyncio.TimeoutError:
                            # Keep NDJSON stream alive cleanly while CPU generates
                            yield "\n"
                    while not progress_q.empty():
                        msg = progress_q.get_nowait()
                        yield json.dumps(
                            {"type": "delta", "delta": f"\n- *{msg}*", "model": target_model}
                        ) + "\n"

                    f_rec = await gen_task
                    summary_txt = _build_file_summary(f_rec)
                    if not notes_preview:
                        yield json.dumps({"type": "delta", "delta": summary_txt, "model": f_rec.get("model") or target_model}) + "\n"
                    final_obj = _finalize_chat_turn(summary_txt, f_rec.get("model") or target_model, generated_file=f_rec)
                    yield json.dumps({"type": "done", **final_obj}) + "\n"
                except (
                    file_generator.FileValidationError,
                    file_generator.FileDependencyError,
                    file_generator.FileGenerationError,
                    ollama_client.OllamaUnavailableError,
                ) as exc:
                    yield json.dumps({"type": "error", "ok": False, "error": str(exc)}) + "\n"
                except Exception as exc:
                    yield json.dumps({"type": "error", "ok": False, "error": f"File generation failed: {exc}"}) + "\n"
                finally:
                    if not gen_task.done():
                        gen_task.cancel()

            return StreamingResponse(
                _file_ndjson_stream(),
                media_type="application/x-ndjson",
                headers={"Cache-Control": "no-store"},
            )

        try:
            f_rec = await _execute_file_generation()
        except file_generator.FileValidationError as exc:
            return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
        except (
            file_generator.FileDependencyError,
            file_generator.FileGenerationError,
            ollama_client.OllamaUnavailableError,
        ) as exc:
            return JSONResponse(status_code=503, content={"ok": False, "error": str(exc)})

        summary_txt = _build_file_summary(f_rec)
        return _finalize_chat_turn(summary_txt, f_rec.get("model") or target_model, generated_file=f_rec)

    # Honest Offline Capability Guard: prevent small local models from fabricating live weather/scores/prices
    if route_info["isRealtimeBlocked"] and not requested_doc_ids and not is_emotional_turn:
        offline_reply = (
            "I am currently running in **100% Offline Mode** with no internet connection, "
            "so I cannot access live or real-time data such as today's weather, live sports scores, "
            "current stock/crypto prices, or breaking news.\n\n"
            "I won't guess or invent current numbers or results. Please check a live source once you are online — "
            "or ask me to explain the underlying concept offline (for example, how weather forecasting or market pricing works)."
        )
        if payload.stream:
            async def _offline_live_stream():
                yield json.dumps(
                    {
                        "type": "meta",
                        "conversationId": conv_id,
                        "model": target_model,
                        "chatMode": mode_info["mode"],
                        "chatModeLabel": mode_info["label"],
                        "domain": route_info["domain"],
                        "domainLabel": route_info["domainLabel"],
                        "language": lang_resolution["responseLang"],
                        "detectedLanguage": lang_resolution["detected"],
                        "usedMemories": [],
                        "sources": [],
                    }
                ) + "\n"
                yield json.dumps({"type": "delta", "delta": offline_reply, "model": target_model}) + "\n"
                final_obj = _finalize_chat_turn(offline_reply, target_model, done_reason="offline_guard")
                yield json.dumps({"type": "done", **final_obj}) + "\n"

            return StreamingResponse(_offline_live_stream(), media_type="application/x-ndjson", headers={"Cache-Control": "no-store"})
        return _finalize_chat_turn(offline_reply, target_model, done_reason="offline_guard")

    img_prompt = image_studio.detect_image_prompt(user_message)
    if img_prompt is not None:
        try:
            img_res = await image_studio.generate_local_images(user["id"], prompt=img_prompt)
            imgs = img_res["images"]
            reply_msg = f"Generated {len(imgs)} image(s) locally offline for **{img_prompt}**."
        except image_studio.ImageUnavailableError as exc:
            imgs = []
            reply_msg = (
                f"**Local Offline Image Generation Unavailable on Current Hardware**\n\n{exc}\n\n"
                "*(EchoMind AI remains strictly 100% offline and does not route prompts to cloud image services.)*"
            )
        except image_studio.ImageStudioError as exc:
            imgs = []
            reply_msg = f"Unable to generate image locally: {exc}"

        if payload.stream:
            async def _img_ndjson_stream():
                yield json.dumps(
                    {
                        "type": "meta",
                        "conversationId": conv_id,
                        "model": target_model,
                        "language": lang_resolution["responseLang"],
                        "detectedLanguage": lang_resolution["detected"],
                        "usedMemories": [],
                        "sources": [],
                    }
                ) + "\n"
                yield json.dumps({"type": "delta", "delta": reply_msg, "model": target_model}) + "\n"
                final_obj = _finalize_chat_turn(reply_msg, target_model, generated_images=imgs or None)
                yield json.dumps({"type": "done", **final_obj}) + "\n"

            return StreamingResponse(_img_ndjson_stream(), media_type="application/x-ndjson", headers={"Cache-Control": "no-store"})
        return _finalize_chat_turn(reply_msg, target_model, generated_images=imgs or None)

    if payload.stream:
        async def _ndjson_stream():
            meta_payload = {
                "type": "meta",
                "conversationId": conv_id,
                "model": target_model,
                "chatMode": mode_info["mode"],
                "chatModeLabel": mode_info["label"],
                "domain": route_info["domain"],
                "domainLabel": route_info["domainLabel"],
                "toolUsed": math_res.get("verifiedBy") if math_res.get("handled") else None,
                "modelWarning": model_mem_warning or None,
                "responseStyle": style_info["label"],
                "language": lang_resolution["responseLang"],
                "detectedLanguage": lang_resolution["detected"],
                "usedMemories": [
                    {
                        "id": m["id"],
                        "category": m["category"],
                        "categoryLabel": m["categoryLabel"],
                        "content": m["content"],
                    }
                    for m in retrieved_memories
                ],
                "sources": rag_sources,
            }
            yield json.dumps(meta_payload) + "\n"
            try:
                async for ev in ollama_client.stream_chat_reply(
                    model_messages,
                    target_model,
                    options_override=sampling_opts,
                ):
                    if ev["type"] == "delta":
                        yield json.dumps({"type": "delta", "delta": ev["delta"], "model": ev["model"]}) + "\n"
                    elif ev["type"] == "done":
                        final_obj = _finalize_chat_turn(
                            ev["reply"],
                            ev["model"],
                            done_reason=str(ev.get("doneReason") or ""),
                        )
                        yield json.dumps({"type": "done", **final_obj}) + "\n"
            except ollama_client.OllamaUnavailableError as exc:
                yield json.dumps({"type": "error", "ok": False, "error": str(exc)}) + "\n"

        return StreamingResponse(
            _ndjson_stream(),
            media_type="application/x-ndjson",
            headers={"Cache-Control": "no-store"},
        )

    try:
        ai_result = await ollama_client.generate_chat_reply(
            model_messages,
            target_model,
            options_override=sampling_opts,
        )
    except ollama_client.OllamaUnavailableError as exc:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"ok": False, "error": str(exc)},
        )

    final_reply = ai_result["reply"]
    final_model = ai_result["model"]
    final_done = str(ai_result.get("doneReason") or "")
    q_flags: dict[str, Any] | None = None
    if not is_emotional_turn:
        qc = intelligence.inspect_and_clean_response(
            final_reply,
            prior_assistant_msgs,
            is_followup=bool(followup_info.get("isFollowUp")),
        )
        retried = False
        if qc["needsRetry"]:
            retry_opts = {
                **sampling_opts,
                "repeat_penalty": max(1.28, float(sampling_opts.get("repeat_penalty") or 1.18)),
                "presence_penalty": max(0.55, float(sampling_opts.get("presence_penalty") or 0.35)),
                "temperature": max(0.45, float(sampling_opts.get("temperature") or 0.35)),
            }
            try:
                retry_res = await ollama_client.generate_chat_reply(
                    model_messages,
                    target_model,
                    options_override=retry_opts,
                )
                qc2 = intelligence.inspect_and_clean_response(
                    retry_res["reply"],
                    prior_assistant_msgs,
                    is_followup=bool(followup_info.get("isFollowUp")),
                )
                if len(qc2["text"]) >= max(16, len(qc["text"]) // 2) and (not qc2["needsRetry"] or qc2["droppedRepeats"] <= qc["droppedRepeats"]):
                    qc = qc2
                    final_model = retry_res["model"]
                    final_done = str(retry_res.get("doneReason") or final_done)
                    retried = True
            except Exception:
                pass
        if qc["text"]:
            final_reply = qc["text"]
        q_flags = {
            "hadRepetition": qc["hadRepetition"],
            "echoedPrior": qc["echoedPrior"],
            "droppedRepeats": qc["droppedRepeats"],
            "retried": retried,
        }

    return _finalize_chat_turn(
        final_reply,
        final_model,
        done_reason=final_done,
        quality_flags=q_flags,
    )


# -------------------------------------------------------------------------
# Per-User Long-Term Memory & Personalization Endpoints
# -------------------------------------------------------------------------
@app.get("/api/memories")
async def list_memories(
    q: str = "",
    category: str = "",
    user: dict = Depends(security.require_authenticated_user),
):
    with database.get_db() as conn:
        enabled = database.get_memory_enabled(conn, user["id"])
        all_items = database.list_user_memories(conn, user["id"])
        items = (
            database.list_user_memories(conn, user["id"], search_query=q, category=category)
            if (q.strip() or category.strip())
            else all_items
        )
    return {
        "ok": True,
        "memoryEnabled": enabled,
        "memories": items,
        "totalCount": len(all_items),
        "categories": memory.MEMORY_CATEGORIES,
    }


@app.patch("/api/memories/settings")
async def update_memory_settings(
    payload: MemoryToggleRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    with database.get_db() as conn:
        enabled = database.set_memory_enabled(conn, user["id"], payload.enabled)
    return {"ok": True, "memoryEnabled": enabled}


@app.post("/api/memories")
async def create_memory(
    payload: MemoryCreateRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    try:
        item = await memory.create_memory_for_user(user["id"], payload.content, payload.category)
    except PermissionError as exc:
        return JSONResponse(status_code=403, content={"ok": False, "error": str(exc)})
    except memory.MemoryValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
    return {"ok": True, "memory": item}


@app.patch("/api/memories/{memory_id}")
async def update_memory(
    memory_id: str,
    payload: MemoryUpdateRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    try:
        updated = await memory.update_memory_for_user(
            user["id"], memory_id, payload.content, payload.category
        )
    except memory.MemoryValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Memory not found.")
    return {"ok": True, "memory": updated}


@app.delete("/api/memories/{memory_id}")
async def delete_memory(memory_id: str, user: dict = Depends(security.require_authenticated_user)):
    with database.get_db() as conn:
        deleted = database.delete_user_memory(conn, memory_id, user["id"])
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Memory not found.")
    return {"ok": True}


@app.delete("/api/memories")
async def clear_memories(user: dict = Depends(security.require_authenticated_user)):
    with database.get_db() as conn:
        deleted_count = database.clear_user_memories(conn, user["id"])
    return {"ok": True, "deletedCount": deleted_count}


# -------------------------------------------------------------------------
# Hardware Inspection, Local Model Management & Offline Mode Settings
# -------------------------------------------------------------------------
def _local_assets_cached() -> bool:
    vendor = Path(config.BASE_DIR) / "assets" / "vendor"
    return (
        (vendor / "three.min.js").is_file()
        and (vendor / "fontawesome" / "css" / "all.min.css").is_file()
        and (vendor / "fonts" / "fonts.css").is_file()
    )


@app.get("/api/system/status")
async def system_status(
    probe_sms: bool = False,
    user: dict = Depends(security.require_authenticated_user),
):
    health = await ollama_client.check_ollama_health(autostart=False, timeout_sec=1.0)
    hw = await hardware.get_system_recommendation()
    db_ready = False
    prefs = {"offlineMode": True, "preferredModel": None}
    try:
        with database.get_db() as conn:
            conn.execute("SELECT 1").fetchone()
            db_ready = True
            prefs = database.get_user_preferences(conn, user["id"])
    except Exception:
        db_ready = False

    telemetry = await safety.get_sms_delivery_telemetry(user["id"], probe_gateway=probe_sms) if db_ready else {
        "emergencyCommsConfigured": False,
        "emergencyCommsStatus": "Not Configured",
        "emergencyCommsDetail": "Database unavailable.",
        "smsDeviceConnected": False,
        "smsDeviceStatus": "Disconnected",
        "contactsCount": 0,
        "gatewayMode": "none",
        "hasSmsBridge": False,
        "hasRelay": False,
        "lastSmsAttempt": "None yet",
        "lastSmsResult": "No attempt recorded",
        "locationCaptureStatus": "Unavailable",
        "locationDeliveryStatus": "Not Yet Sent",
        "lastKnownLocation": {"status": "unavailable", "latitude": None, "longitude": None, "accuracyM": None, "timestamp": 0},
    }

    comms_ready = bool(
        telemetry["emergencyCommsConfigured"]
        and (telemetry["smsDeviceConnected"] or (not telemetry["hasSmsBridge"] and telemetry["hasRelay"]))
    )
    installed_models = health.get("models") or []
    active = prefs["preferredModel"] or health.get("activeModel") or ""
    selected_model_available = bool(health.get("connected") and active and active in installed_models)
    live_prog = safety.get_live_dispatch_progress(user["id"]) if db_ready else {"active": False}
    sos_state = "Active" if live_prog.get("active") else ("Ready" if db_ready else "Error")
    return {
        "ok": True,
        "backendOnline": True,
        "databaseReady": db_ready,
        "sosLocalReady": db_ready,
        "sosSystemReady": bool(db_ready and comms_ready),
        "sosState": sos_state,
        "sosStatusLabel": (
            "Active"
            if live_prog.get("active")
            else (
                "Ready"
                if (db_ready and comms_ready)
                else ("Local Capture Only (SMS Not Configured)" if not telemetry["emergencyCommsConfigured"] else "Local Capture Only (SMS Disconnected)")
            )
        ),
        "offlineMode": prefs["offlineMode"],
        "preferredModel": prefs["preferredModel"],
        "activeModel": active or None,
        "selectedModelAvailable": selected_model_available,
        "selectedModelStatus": "Available" if selected_model_available else "Missing",
        "localAssetsReady": _local_assets_cached(),
        "loopbackOnly": ollama_client.is_loopback_base_url(config.OLLAMA_BASE_URL),
        "hardware": hw,
        "ollama": health,
        "runningModels": await ollama_client.get_running_models(timeout_sec=1.0) if health.get("connected") else [],
        "chatModes": list(intelligence.CHAT_MODES.values()),
        "location": telemetry["lastKnownLocation"],
        "smsDeviceStatus": telemetry["smsDeviceStatus"],
        "smsDeviceConnected": telemetry["smsDeviceConnected"],
        "contactsConfigured": int(telemetry.get("contactsCount") or 0) > 0,
        "selectedContactsCount": int(telemetry.get("selectedContactsCount") or 0),
        "androidGatewayStatus": telemetry.get("smsGatewayStatus") or telemetry["smsDeviceStatus"],
        "lastSmsAttempt": telemetry["lastSmsAttempt"],
        "lastSmsResult": telemetry["lastSmsResult"],
        "locationCaptureStatus": telemetry["locationCaptureStatus"],
        "locationDeliveryStatus": telemetry["locationDeliveryStatus"],
        "emergencyComms": {
            "configured": telemetry["emergencyCommsConfigured"],
            "status": telemetry["emergencyCommsStatus"],
            "detail": telemetry["emergencyCommsDetail"],
            "mode": telemetry["gatewayMode"],
            "endpoint": telemetry.get("smsBridgeEndpoint", ""),
            "hasSmsBridge": telemetry["hasSmsBridge"],
            "hasRelay": telemetry["hasRelay"],
            "contactsCount": telemetry["contactsCount"],
            "selectedContactsCount": int(telemetry.get("selectedContactsCount") or 0),
        },
        "supportedLanguages": multilingual.get_model_supported_languages(active),
        "voice": await voice.get_capabilities(),
    }


@app.post("/api/system/models/unload")
async def unload_local_models(user: dict = Depends(security.require_authenticated_user)):
    _ = user
    running = await ollama_client.get_running_models(timeout_sec=2.0)
    unloaded: list[str] = []
    for rm in running:
        if await ollama_client.unload_model(rm["name"]):
            unloaded.append(rm["name"])
    return {"ok": True, "unloaded": unloaded}


@app.patch("/api/system/settings")
async def update_system_settings(
    payload: OfflineSettingsRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    req_m = (payload.preferredModel or "").strip() if payload.preferredModel is not None else None
    if req_m:
        health = await ollama_client.check_ollama_health()
        installed = health.get("models") or []
        if health.get("connected") and req_m not in installed:
            return JSONResponse(
                status_code=400,
                content={
                    "ok": False,
                    "error": f"Model '{req_m}' is not installed locally in Ollama. Installed: {', '.join(installed) or 'none'}.",
                },
            )
    with database.get_db() as conn:
        updated = database.set_offline_preferences(
            conn,
            user["id"],
            offline_mode=payload.offlineMode,
            preferred_model=payload.preferredModel,
        )
    # On 8 GB RAM laptops, release any other loaded chat model when switching so memory doesn't spike
    if req_m:
        hw = await hardware.get_system_recommendation()
        if 0.0 < float(hw.get("totalRamGb") or 0.0) <= 10.0:
            for rm in await ollama_client.get_running_models(timeout_sec=1.0):
                rm_name = str(rm.get("name") or "")
                if rm_name and rm_name != req_m and not ollama_client._is_embedding_model(rm_name):
                    asyncio.create_task(ollama_client.unload_model(rm_name))
    return {"ok": True, **updated}


# -------------------------------------------------------------------------
# Privacy & Security Dashboard APIs (Factual Telemetry & Data Deletion)
# -------------------------------------------------------------------------
@app.get("/api/privacy/overview")
async def privacy_overview(user: dict = Depends(security.require_authenticated_user)):
    health = await ollama_client.check_ollama_health()
    with database.get_db() as conn:
        prefs = database.get_user_preferences(conn, user["id"])
        active_sessions = database.count_user_active_sessions(
            conn, user["id"], config.SESSION_IDLE_TIMEOUT_SEC
        )
        conv_summaries = database.list_user_conversation_summaries(conn, user["id"])
        docs = database.list_user_documents(conn, user["id"])
        memories = database.list_user_memories(conn, user["id"])

    active_model = prefs["preferredModel"] or health.get("activeModel") or ""
    return {
        "ok": True,
        "account": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "createdAt": user.get("createdAt"),
            "lastActiveAt": user.get("lastActiveAt"),
            "sessionExpiresAt": user.get("sessionExpiresAt"),
            "idleTimeoutSec": config.SESSION_IDLE_TIMEOUT_SEC,
            "activeSessionsCount": active_sessions,
            "passwordHashing": "Argon2id (argon2-cffi)",
            "sessionAuth": "HttpOnly SameSite=Lax cookie + HMAC-SHA256 token hash in SQLite",
        },
        "localAi": {
            "offlineMode": prefs["offlineMode"],
            "loopbackOnly": ollama_client.is_loopback_base_url(config.OLLAMA_BASE_URL),
            "localAssetsReady": _local_assets_cached(),
            "aiConnected": bool(health.get("connected")),
            "activeModel": active_model or None,
            "embedModel": health.get("embedModel") or None,
        },
        "conversations": conv_summaries,
        "documents": docs,
        "memoryEnabled": prefs["memoryEnabled"],
        "memories": memories,
    }


@app.delete("/api/privacy/all-data")
async def erase_all_user_data(user: dict = Depends(security.require_authenticated_user)):
    with database.get_db() as conn:
        conv_count = database.clear_user_conversations(conn, user["id"])
        doc_count = database.clear_user_documents(conn, user["id"])
        mem_count = database.clear_user_memories(conn, user["id"])
        ws_counts = database.clear_all_user_workspace_data(conn, user["id"])
    return {
        "ok": True,
        "deletedConversations": conv_count,
        "deletedDocuments": doc_count,
        "deletedMemories": mem_count,
        "deletedWorkspaceData": ws_counts,
    }


# -------------------------------------------------------------------------
# Smart Learning Mode (Study Mode) Endpoints
# -------------------------------------------------------------------------
@app.get("/api/study/progress")
async def get_study_progress(user: dict = Depends(security.require_authenticated_user)):
    with database.get_db() as conn:
        progress = database.get_user_learning_progress(conn, user["id"])
        notes = database.list_user_study_notes(conn, user["id"])
        plans = database.list_user_study_plans(conn, user["id"])
    return {"ok": True, "progress": progress, "notes": notes, "plans": plans}


@app.post("/api/study/explain")
async def study_explain(payload: StudyExplainRequest, user: dict = Depends(security.require_authenticated_user)):
    try:
        return await learning.explain_topic(
            user["id"],
            payload.topic,
            level=payload.level,
            language=payload.language,
            document_ids=payload.documentIds,
            requested_model=payload.model,
        )
    except learning.LearningValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
    except ollama_client.OllamaUnavailableError as exc:
        return JSONResponse(status_code=503, content={"ok": False, "error": str(exc)})


@app.post("/api/study/notes")
async def study_generate_notes(payload: StudyNotesRequest, user: dict = Depends(security.require_authenticated_user)):
    try:
        return await learning.generate_study_notes(
            user["id"],
            payload.topic,
            level=payload.level,
            language=payload.language,
            document_ids=payload.documentIds,
            save_note=payload.saveNote,
            requested_model=payload.model,
        )
    except learning.LearningValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
    except ollama_client.OllamaUnavailableError as exc:
        return JSONResponse(status_code=503, content={"ok": False, "error": str(exc)})


@app.get("/api/study/notes")
async def study_list_notes(user: dict = Depends(security.require_authenticated_user)):
    with database.get_db() as conn:
        notes = database.list_user_study_notes(conn, user["id"])
    return {"ok": True, "notes": notes}


@app.get("/api/study/notes/{note_id}/download")
async def study_download_note(note_id: str, user: dict = Depends(security.require_authenticated_user)):
    with database.get_db() as conn:
        note = database.get_user_study_note(conn, note_id, user["id"])
    if not note:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study note not found.")
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", note["topic"]).strip("_")[:48] or "study_notes"
    md_body = f"# {note['title']}\n\n{note['contentMarkdown']}\n"
    return Response(
        content=md_body.encode("utf-8"),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{slug}.md"'},
    )


@app.delete("/api/study/notes/{note_id}")
async def study_delete_note(note_id: str, user: dict = Depends(security.require_authenticated_user)):
    with database.get_db() as conn:
        deleted = database.delete_user_study_note(conn, note_id, user["id"])
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study note not found.")
    return {"ok": True}


@app.post("/api/study/practice")
async def study_practice(payload: StudyPracticeRequest, user: dict = Depends(security.require_authenticated_user)):
    try:
        return await learning.generate_practice_questions(
            user["id"],
            payload.topic,
            difficulty=payload.difficulty,
            count=payload.count,
            language=payload.language,
            document_ids=payload.documentIds,
            requested_model=payload.model,
        )
    except learning.LearningValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
    except ollama_client.OllamaUnavailableError as exc:
        return JSONResponse(status_code=503, content={"ok": False, "error": str(exc)})


@app.post("/api/study/flashcards")
async def study_flashcards(payload: StudyFlashcardsRequest, user: dict = Depends(security.require_authenticated_user)):
    try:
        return await learning.generate_flashcards(
            user["id"],
            payload.topic,
            level=payload.level,
            count=payload.count,
            document_ids=payload.documentIds,
            language=payload.language,
            requested_model=payload.model,
        )
    except learning.LearningValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
    except (learning.LearningGenerationError, ollama_client.OllamaUnavailableError) as exc:
        return JSONResponse(status_code=503, content={"ok": False, "error": str(exc)})


@app.post("/api/study/summarize-docs")
async def study_summarize_docs(payload: StudyDocSummaryRequest, user: dict = Depends(security.require_authenticated_user)):
    try:
        return await learning.summarize_documents_for_study(
            user["id"],
            document_ids=payload.documentIds,
            focus_topic=payload.focusTopic,
            level=payload.level,
            language=payload.language,
            requested_model=payload.model,
        )
    except learning.LearningValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
    except ollama_client.OllamaUnavailableError as exc:
        return JSONResponse(status_code=503, content={"ok": False, "error": str(exc)})


@app.post("/api/study/quiz")
async def study_create_quiz(payload: StudyQuizCreateRequest, user: dict = Depends(security.require_authenticated_user)):
    try:
        return await learning.generate_quiz(
            user["id"],
            payload.topic,
            question_type=payload.questionType,
            difficulty=payload.difficulty,
            count=payload.count,
            language=payload.language,
            document_ids=payload.documentIds,
            requested_model=payload.model,
        )
    except learning.LearningValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
    except (learning.LearningGenerationError, ollama_client.OllamaUnavailableError) as exc:
        return JSONResponse(status_code=503, content={"ok": False, "error": str(exc)})


@app.post("/api/study/quiz/{quiz_id}/submit")
async def study_submit_quiz(
    quiz_id: str,
    payload: StudyQuizSubmitRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    try:
        return await learning.submit_quiz_attempt(user["id"], quiz_id, payload.answers)
    except learning.LearningValidationError as exc:
        return JSONResponse(status_code=404, content={"ok": False, "error": str(exc)})


@app.post("/api/study/exam-plan")
async def study_create_exam_plan(payload: StudyExamPlanRequest, user: dict = Depends(security.require_authenticated_user)):
    try:
        return await learning.create_exam_prep_plan(
            user["id"],
            payload.subject,
            payload.topic,
            payload.examDate,
            language=payload.language,
            document_ids=payload.documentIds,
            requested_model=payload.model,
        )
    except learning.LearningValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
    except (learning.LearningGenerationError, ollama_client.OllamaUnavailableError) as exc:
        return JSONResponse(status_code=503, content={"ok": False, "error": str(exc)})


@app.patch("/api/study/tasks/{task_id}")
async def study_toggle_task(
    task_id: str,
    payload: StudyTaskToggleRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    with database.get_db() as conn:
        updated = database.toggle_user_study_task(conn, task_id, user["id"], payload.completed)
        if not updated:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study task not found.")
        progress = database.get_user_learning_progress(conn, user["id"])
    return {"ok": True, "task": updated, "progress": progress}


@app.delete("/api/study/plans/{plan_id}")
async def study_delete_plan(plan_id: str, user: dict = Depends(security.require_authenticated_user)):
    with database.get_db() as conn:
        deleted = database.delete_user_study_plan(conn, plan_id, user["id"])
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exam plan not found.")
    return {"ok": True}


# -------------------------------------------------------------------------
# Offline Knowledge Engine & Wikipedia Collection Endpoints
# -------------------------------------------------------------------------
@app.get("/api/intelligence/status")
async def intelligence_status(user: dict = Depends(security.require_authenticated_user)):
    health = await ollama_client.check_ollama_health(autostart=False, timeout_sec=1.5)
    hw = await hardware.get_system_recommendation()
    with database.get_db() as conn:
        kb_counts = database.get_knowledge_counts(conn, user["id"])
        prefs = database.get_user_preferences(conn, user["id"])
    active_model = prefs["preferredModel"] or health.get("activeModel") or ""
    mem_warn = hardware.get_model_memory_warning(
        active_model,
        float(hw.get("freeRamGb") or 0.0),
        float(hw.get("totalRamGb") or 0.0),
    )
    return {
        "ok": True,
        "engineVersion": "3.0",
        "offlineOnly": True,
        "domains": [{"id": k, "label": v} for k, v in intelligence.DOMAIN_LABELS.items()],
        "modes": list(intelligence.CHAT_MODES.values()),
        "mathCapabilities": math_engine.get_math_capabilities(),
        "knowledgeCounts": kb_counts,
        "installedModels": health.get("models") or [],
        "activeModel": active_model,
        "embedModel": health.get("embedModel"),
        "embedReady": bool(health.get("embedReady")),
        "modelWarning": mem_warn or None,
        "hardware": hw,
    }


@app.get("/api/knowledge/stats")
async def knowledge_stats(
    category: str = "all",
    q: str = "",
    user: dict = Depends(security.require_authenticated_user),
):
    stats = await knowledge_engine.get_knowledge_stats(user["id"], category=category, search_query=q)
    return {"ok": True, **stats}


@app.post("/api/knowledge/import-local")
async def knowledge_import_local_folder(
    category: str = Form(default="general"),
    batchSize: int = Form(default=8),
    user: dict = Depends(security.require_authenticated_user),
):
    res = await knowledge_engine.import_local_folder_packs(
        user["id"], category=category, batch_size=batchSize
    )
    return {"ok": True, **res}


@app.post("/api/knowledge/upload")
async def knowledge_upload(
    files: list[UploadFile] = File(...),
    category: str = Form(default="uploaded"),
    batchSize: int = Form(default=8),
    user: dict = Depends(security.require_authenticated_user),
):
    if not files:
        return JSONResponse(status_code=400, content={"ok": False, "error": "Select at least one file to index."})
    if len(files) > 15:
        return JSONResponse(status_code=400, content={"ok": False, "error": "Upload up to 15 knowledge files per batch."})
    payload_list: list[tuple[str, bytes]] = []
    for up in files:
        fname = Path(up.filename or "").name.strip()
        raw = await up.read(config.MAX_UPLOAD_BYTES + 1)
        if fname and raw and len(raw) <= config.MAX_UPLOAD_BYTES:
            payload_list.append((fname, raw))
    if not payload_list:
        return JSONResponse(status_code=400, content={"ok": False, "error": "No valid non-empty files within size limit."})
    try:
        res = await knowledge_engine.ingest_knowledge_files(
            user["id"], payload_list, category=category, batch_size=batchSize
        )
        return {"ok": True, **res}
    except ollama_client.OllamaUnavailableError as exc:
        return JSONResponse(status_code=503, content={"ok": False, "error": str(exc)})


@app.post("/api/knowledge/wikipedia/import-file")
async def knowledge_import_wiki_file(
    file: UploadFile = File(...),
    category: str = Form(default="wikipedia"),
    batchSize: int = Form(default=8),
    user: dict = Depends(security.require_authenticated_user),
):
    fname = Path(file.filename or "").name.strip()
    raw = await file.read(config.MAX_UPLOAD_BYTES * 2 + 1)
    if not fname or not raw:
        return JSONResponse(status_code=400, content={"ok": False, "error": "Provide a valid Wikipedia XML/JSONL/TXT file."})
    try:
        job = await knowledge_engine.start_wikipedia_file_import(
            user["id"], fname, raw, category=category, batch_size=batchSize
        )
        return {"ok": True, "job": job}
    except knowledge_engine.KnowledgeError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})


@app.post("/api/knowledge/wikipedia/download-pack")
async def knowledge_download_wiki_pack(
    payload: KnowledgePackRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    with database.get_db() as conn:
        prefs = database.get_user_preferences(conn, user["id"])
    if prefs["offlineMode"]:
        return JSONResponse(
            status_code=403,
            content={
                "ok": False,
                "error": (
                    "Offline Mode Lock is active. Turn off Offline Mode briefly in Settings only if you want to "
                    "manually download a starter Wikipedia pack while online, or import a local Wikipedia XML/JSONL file directly offline."
                ),
            },
        )
    try:
        job = await knowledge_engine.download_and_import_wikipedia_pack(
            user["id"], payload.packId, batch_size=payload.batchSize
        )
        return {"ok": True, "job": job}
    except knowledge_engine.KnowledgeError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})


@app.post("/api/knowledge/jobs/{job_id}/pause")
async def knowledge_pause_job(job_id: str, user: dict = Depends(security.require_authenticated_user)):
    job = knowledge_engine.pause_job(user["id"], job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge job not found.")
    return {"ok": True, "job": job}


@app.post("/api/knowledge/jobs/{job_id}/resume")
async def knowledge_resume_job(job_id: str, user: dict = Depends(security.require_authenticated_user)):
    job = knowledge_engine.resume_job(user["id"], job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge job not found.")
    return {"ok": True, "job": job}


@app.post("/api/knowledge/rebuild")
async def knowledge_rebuild(user: dict = Depends(security.require_authenticated_user)):
    try:
        job = await knowledge_engine.start_rebuild_job(user["id"])
        return {"ok": True, "job": job}
    except ollama_client.OllamaUnavailableError as exc:
        return JSONResponse(status_code=503, content={"ok": False, "error": str(exc)})


@app.delete("/api/knowledge/documents/{kb_doc_id}")
async def knowledge_delete_doc(kb_doc_id: str, user: dict = Depends(security.require_authenticated_user)):
    with database.get_db() as conn:
        deleted = database.delete_knowledge_document(conn, kb_doc_id, user["id"])
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge document not found.")
    return {"ok": True}


@app.post("/api/knowledge/search")
async def knowledge_search_endpoint(
    payload: KnowledgeSearchRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    health = await ollama_client.check_ollama_health()
    with database.get_db() as conn:
        prefs = database.get_user_preferences(conn, user["id"])
    target_model = (payload.model or "").strip() or prefs["preferredModel"] or health.get("activeModel") or ""
    lang_res = multilingual.resolve_target_language(payload.query, payload.language, target_model or "qwen2.5:0.5b")
    result = await knowledge_engine.summarize_knowledge_search(
        user["id"],
        payload.query,
        payload.category,
        target_model if (health.get("connected") and payload.summarize) else "",
        lang_res["responseLabel"],
        summarize=bool(payload.summarize and health.get("connected")),
    )
    return {"ok": True, **result}


# -------------------------------------------------------------------------
# Offline Voice Assistant Endpoints (Local Windows SAPI TTS & STT)
# -------------------------------------------------------------------------
@app.get("/api/voice/capabilities")
async def voice_capabilities(user: dict = Depends(security.require_authenticated_user)):
    _ = user
    return await voice.get_capabilities()


@app.post("/api/voice/tts")
async def voice_tts(
    payload: VoiceTtsRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    _ = user
    try:
        wav_bytes = await voice.synthesize_wav_bytes(
            payload.text,
            lang=payload.lang,
            rate=payload.rate,
            voice_name=payload.voiceName,
        )
    except voice.VoiceValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
    except voice.VoiceUnsupportedError as exc:
        return JSONResponse(status_code=501, content={"ok": False, "error": str(exc)})
    except voice.VoiceError as exc:
        return JSONResponse(status_code=503, content={"ok": False, "error": str(exc)})

    return Response(
        content=wav_bytes,
        media_type="audio/wav",
        headers={"Cache-Control": "no-store"},
    )


@app.post("/api/translate")
async def translate_text_endpoint(
    payload: TranslateRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    health = await ollama_client.check_ollama_health()
    if not health.get("connected"):
        return JSONResponse(status_code=503, content={"ok": False, "error": health.get("error") or "Local AI model is not running."})
    with database.get_db() as conn:
        prefs = database.get_user_preferences(conn, user["id"])
    target_model = (payload.model or "").strip() or prefs["preferredModel"] or health.get("activeModel") or ""
    try:
        res = await multilingual.translate_text_with_ollama(
            payload.text,
            payload.targetLang,
            target_model,
            source_lang=payload.sourceLang,
        )
        return {"ok": True, **res}
    except ValueError as exc:
        return JSONResponse(status_code=422, content={"ok": False, "error": str(exc)})
    except ollama_client.OllamaUnavailableError as exc:
        return JSONResponse(status_code=503, content={"ok": False, "error": str(exc)})


@app.post("/api/voice/stt")
async def voice_stt(
    audio: UploadFile = File(...),
    lang: str = Form(default="en-GB"),
    user: dict = Depends(security.require_authenticated_user),
):
    _ = user
    raw_audio = await audio.read(voice.MAX_STT_WAV_BYTES + 1)
    try:
        result = await voice.transcribe_wav_bytes(raw_audio, lang=lang)
    except voice.VoiceValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
    except voice.VoiceUnsupportedError as exc:
        return JSONResponse(status_code=501, content={"ok": False, "error": str(exc)})
    except voice.VoiceError as exc:
        return JSONResponse(status_code=503, content={"ok": False, "error": str(exc)})

    return result


# -------------------------------------------------------------------------
# Offline Data Analysis (CSV/Excel) & Restricted Coding Assistant Endpoints
# -------------------------------------------------------------------------
@app.get("/api/data/datasets")
async def data_list_datasets(user: dict = Depends(security.require_authenticated_user)):
    return {"ok": True, "datasets": data_analyst.list_user_datasets(user["id"])}


@app.post("/api/data/upload")
async def data_upload_dataset(
    file: UploadFile = File(...),
    user: dict = Depends(security.require_authenticated_user),
):
    fname = Path(file.filename or "").name.strip()
    raw = await file.read(15 * 1024 * 1024 + 1)
    try:
        res = await asyncio.to_thread(data_analyst.save_uploaded_dataset_sync, user["id"], fname, raw)
        return {"ok": True, **res}
    except data_analyst.DataAnalysisError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})


@app.delete("/api/data/datasets/{dataset_id}")
async def data_delete_dataset(dataset_id: str, user: dict = Depends(security.require_authenticated_user)):
    deleted = data_analyst.delete_user_dataset(user["id"], dataset_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")
    return {"ok": True}


@app.post("/api/data/inspect")
async def data_inspect(payload: DataInspectRequest, user: dict = Depends(security.require_authenticated_user)):
    try:
        res = await asyncio.to_thread(data_analyst.inspect_dataset_sync, user["id"], payload.datasetId)
        return {"ok": True, **res}
    except data_analyst.DataAnalysisError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})


@app.post("/api/data/transform")
async def data_transform(payload: DataTransformRequest, user: dict = Depends(security.require_authenticated_user)):
    try:
        res = await asyncio.to_thread(
            data_analyst.transform_dataset_sync,
            user["id"],
            payload.datasetId,
            action=payload.action,
            fill_strategy=payload.fillStrategy,
            filter_col=payload.filterCol,
            filter_op=payload.filterOp,
            filter_val=payload.filterVal,
            group_col=payload.groupCol,
            agg_col=payload.aggCol,
            agg_func=payload.aggFunc,
        )
        return {"ok": True, **res}
    except data_analyst.DataAnalysisError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})


@app.post("/api/data/chart")
async def data_chart(payload: DataChartRequest, user: dict = Depends(security.require_authenticated_user)):
    try:
        res = await asyncio.to_thread(
            data_analyst.generate_chart_sync,
            user["id"],
            payload.datasetId,
            chart_type=payload.chartType,
            x_col=payload.xCol,
            y_col=payload.yCol,
        )
        return {"ok": True, **res}
    except data_analyst.DataAnalysisError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})


@app.post("/api/data/report")
async def data_export_report(payload: DataReportRequest, user: dict = Depends(security.require_authenticated_user)):
    try:
        res = await asyncio.to_thread(
            data_analyst.export_analysis_pdf_sync,
            user["id"],
            payload.datasetId,
            payload.aiNotes,
        )
        return {"ok": True, **res}
    except data_analyst.DataAnalysisError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})


@app.post("/api/data/ask")
async def data_ask_ai(payload: DataAskRequest, user: dict = Depends(security.require_authenticated_user)):
    health = await ollama_client.check_ollama_health()
    if not health.get("connected"):
        return JSONResponse(status_code=503, content={"ok": False, "error": health.get("error") or "Local AI model is not running."})
    with database.get_db() as conn:
        prefs = database.get_user_preferences(conn, user["id"])
    target_model = (payload.model or "").strip() or prefs["preferredModel"] or health.get("activeModel") or ""
    try:
        res = await data_analyst.ask_dataset_with_ollama(user["id"], payload.datasetId, payload.question, target_model)
        return {"ok": True, **res}
    except data_analyst.DataAnalysisError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
    except ollama_client.OllamaUnavailableError as exc:
        return JSONResponse(status_code=503, content={"ok": False, "error": str(exc)})


@app.get("/api/data/artifacts/{artifact_name}")
async def data_get_artifact(artifact_name: str, user: dict = Depends(security.require_authenticated_user)):
    safe_name = Path(artifact_name).name
    user_dir = data_analyst._safe_user_dir(data_analyst.ARTIFACTS_DIR, user["id"]).resolve()
    target = (user_dir / safe_name).resolve()
    if not target.is_relative_to(user_dir) or not target.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis artifact not found.")
    media = "image/png" if safe_name.endswith(".png") else ("application/pdf" if safe_name.endswith(".pdf") else "text/csv")
    return FileResponse(path=str(target), media_type=media, filename=safe_name, headers={"Cache-Control": "no-store"})


@app.post("/api/code/assist")
async def code_assist_endpoint(payload: CodeAssistRequest, user: dict = Depends(security.require_authenticated_user)):
    health = await ollama_client.check_ollama_health()
    if not health.get("connected"):
        return JSONResponse(status_code=503, content={"ok": False, "error": health.get("error") or "Local AI model is not running."})
    with database.get_db() as conn:
        prefs = database.get_user_preferences(conn, user["id"])
    target_model = (payload.model or "").strip() or prefs["preferredModel"] or health.get("activeModel") or ""
    lang_res = multilingual.resolve_target_language(payload.prompt or "code", payload.responseLang, target_model)
    try:
        res = await code_assistant.run_coding_task(
            language=payload.language,
            task=payload.task,
            prompt=payload.prompt,
            code=payload.code,
            error_text=payload.errorText,
            target_model=target_model,
            response_lang_label=lang_res["responseLabel"],
        )
        return {"ok": True, **res}
    except code_assistant.CodeAssistantError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
    except ollama_client.OllamaUnavailableError as exc:
        return JSONResponse(status_code=503, content={"ok": False, "error": str(exc)})


@app.post("/api/code/run-python")
async def code_run_python_endpoint(payload: RunPythonRequest, user: dict = Depends(security.require_authenticated_user)):
    _ = user
    try:
        return await code_assistant.execute_restricted_python(payload.code, payload.stdin)
    except code_assistant.CodeAssistantError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})


# -------------------------------------------------------------------------
# Offline Image Studio Endpoints (Hardware-Aware, Strictly Local Loopback)
# -------------------------------------------------------------------------
@app.get("/api/images/capabilities")
async def images_capabilities(user: dict = Depends(security.require_authenticated_user)):
    return await image_studio.check_local_image_capabilities(user["id"])


@app.post("/api/images/generate")
async def images_generate(payload: ImageGenerateRequest, user: dict = Depends(security.require_authenticated_user)):
    try:
        res = await image_studio.generate_local_images(
            user["id"],
            prompt=payload.prompt,
            negative_prompt=payload.negativePrompt,
            width=payload.width,
            height=payload.height,
            variations=payload.variations,
            seed=payload.seed,
        )
        return {"ok": True, **res}
    except image_studio.ImageUnavailableError as exc:
        return JSONResponse(status_code=503, content={"ok": False, "error": str(exc)})
    except image_studio.ImageStudioError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})


@app.get("/api/images/files/{filename}")
async def images_get_file(filename: str, user: dict = Depends(security.require_authenticated_user)):
    safe_name = Path(filename).name
    user_dir = image_studio._safe_user_dir(user["id"]).resolve()
    target = (user_dir / safe_name).resolve()
    if not target.is_relative_to(user_dir) or not target.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found.")
    return FileResponse(path=str(target), media_type="image/png", filename=safe_name, headers={"Cache-Control": "no-store"})


@app.delete("/api/images/files/{filename}")
async def images_delete_file(filename: str, user: dict = Depends(security.require_authenticated_user)):
    if not image_studio.delete_user_image(user["id"], filename):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found.")
    return {"ok": True}


# -------------------------------------------------------------------------
# Custom AI Assistants, Project Workspaces & Canvas Writing Studio
# -------------------------------------------------------------------------
@app.get("/api/assistants")
async def assistants_list(user: dict = Depends(security.require_authenticated_user)):
    return {"ok": True, "assistants": workspace.list_assistants(user["id"])}


@app.post("/api/assistants")
async def assistants_create(payload: AssistantUpsertRequest, user: dict = Depends(security.require_authenticated_user)):
    try:
        item = workspace.save_assistant(
            user["id"],
            name=payload.name,
            description=payload.description,
            instructions=payload.instructions,
            preferred_model=payload.preferredModel,
            document_ids=payload.documentIds,
            icon=payload.icon,
        )
        return {"ok": True, "assistant": item}
    except workspace.WorkspaceValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})


@app.patch("/api/assistants/{assistant_id}")
async def assistants_update(
    assistant_id: str,
    payload: AssistantUpsertRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    try:
        item = workspace.save_assistant(
            user["id"],
            name=payload.name,
            description=payload.description,
            instructions=payload.instructions,
            preferred_model=payload.preferredModel,
            document_ids=payload.documentIds,
            icon=payload.icon,
            assistant_id=assistant_id,
        )
        return {"ok": True, "assistant": item}
    except workspace.WorkspaceValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})


@app.delete("/api/assistants/{assistant_id}")
async def assistants_delete(assistant_id: str, user: dict = Depends(security.require_authenticated_user)):
    try:
        deleted = workspace.remove_assistant(user["id"], assistant_id)
    except workspace.WorkspaceValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assistant not found.")
    return {"ok": True}


@app.get("/api/projects")
async def projects_list(user: dict = Depends(security.require_authenticated_user)):
    return {"ok": True, "projects": workspace.list_projects(user["id"])}


@app.post("/api/projects")
async def projects_create(payload: ProjectUpsertRequest, user: dict = Depends(security.require_authenticated_user)):
    try:
        proj = workspace.save_project(
            user["id"],
            name=payload.name,
            description=payload.description,
            instructions=payload.instructions,
            document_ids=payload.documentIds,
            preferred_model=payload.preferredModel,
        )
        return {"ok": True, "project": proj}
    except workspace.WorkspaceValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})


@app.patch("/api/projects/{project_id}")
async def projects_update(
    project_id: str,
    payload: ProjectUpsertRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    try:
        proj = workspace.save_project(
            user["id"],
            name=payload.name,
            description=payload.description,
            instructions=payload.instructions,
            document_ids=payload.documentIds,
            preferred_model=payload.preferredModel,
            project_id=project_id,
        )
        return {"ok": True, "project": proj}
    except workspace.WorkspaceValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})


@app.delete("/api/projects/{project_id}")
async def projects_delete(project_id: str, user: dict = Depends(security.require_authenticated_user)):
    if not workspace.remove_project(user["id"], project_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    return {"ok": True}


@app.get("/api/projects/{project_id}/conversations")
async def projects_conversations(
    project_id: str,
    q: str = "",
    user: dict = Depends(security.require_authenticated_user),
):
    try:
        items = workspace.list_project_conversations(user["id"], project_id, search_query=q)
        return {"ok": True, "conversations": items}
    except workspace.WorkspaceValidationError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@app.get("/api/canvas")
async def canvas_list(projectId: str = "", user: dict = Depends(security.require_authenticated_user)):
    return {"ok": True, "documents": workspace.list_canvas_docs(user["id"], project_id=projectId)}


@app.post("/api/canvas")
async def canvas_create_or_update(payload: CanvasDocUpsertRequest, user: dict = Depends(security.require_authenticated_user)):
    doc = workspace.save_canvas_doc(
        user["id"],
        title=payload.title,
        content=payload.content,
        doc_type=payload.docType,
        language=payload.language,
        project_id=payload.projectId,
    )
    return {"ok": True, "document": doc}


@app.patch("/api/canvas/{doc_id}")
async def canvas_update(
    doc_id: str,
    payload: CanvasDocUpsertRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    doc = workspace.save_canvas_doc(
        user["id"],
        title=payload.title,
        content=payload.content,
        doc_type=payload.docType,
        language=payload.language,
        project_id=payload.projectId,
        doc_id=doc_id,
    )
    return {"ok": True, "document": doc}


@app.delete("/api/canvas/{doc_id}")
async def canvas_delete(doc_id: str, user: dict = Depends(security.require_authenticated_user)):
    if not workspace.remove_canvas_doc(user["id"], doc_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Canvas document not found.")
    return {"ok": True}


@app.post("/api/canvas/ai-action")
async def canvas_ai_action(payload: CanvasAiActionRequest, user: dict = Depends(security.require_authenticated_user)):
    try:
        return await workspace.run_canvas_ai_action(
            user["id"],
            action=payload.action,
            content=payload.content,
            selection=payload.selection,
            prompt=payload.prompt,
            title=payload.title,
            doc_type=payload.docType,
            language=payload.language,
            requested_model=payload.model,
        )
    except workspace.WorkspaceValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
    except workspace.WorkspaceGenerationError as exc:
        return JSONResponse(status_code=503, content={"ok": False, "error": str(exc)})


@app.post("/api/canvas/export")
async def canvas_export(payload: CanvasExportRequest, user: dict = Depends(security.require_authenticated_user)):
    try:
        return await workspace.export_canvas_document(
            user["id"],
            title=payload.title,
            content=payload.content,
            fmt=payload.format,
        )
    except workspace.WorkspaceValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
    except (workspace.WorkspaceGenerationError, file_generator.FileDependencyError) as exc:
        return JSONResponse(status_code=503, content={"ok": False, "error": str(exc)})


# -------------------------------------------------------------------------
# Women's Safety — Covert SOS System Endpoints (100% Offline-First)
# -------------------------------------------------------------------------
@app.get("/api/sos/state")
async def sos_get_state(
    probe: bool = True,
    user: dict = Depends(security.require_authenticated_user),
):
    data = await safety.get_safety_state_async(user["id"], probe=probe)
    return {"ok": True, **data}


@app.patch("/api/sos/settings")
async def sos_update_settings(
    payload: SosSettingsRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    try:
        updated = safety.save_safety_settings(
            user["id"],
            emergency_identifier=payload.emergencyIdentifier,
            emergency_message=payload.emergencyMessage,
            silent_default=payload.silentDefault,
            alarm_sound=payload.alarmSound,
            alarm_volume=payload.alarmVolume,
            relay_endpoint=payload.relayEndpoint,
            sms_bridge_endpoint=payload.smsBridgeEndpoint,
            sms_gateway_mode=payload.smsGatewayMode,
            sms_bridge_token=payload.smsBridgeToken,
            allow_optional_online_future=payload.allowOptionalOnlineFuture,
        )
        return {"ok": True, "settings": updated}
    except safety.SafetyValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})


@app.post("/api/sos/sms/probe")
async def sos_probe_sms_gateway(user: dict = Depends(security.require_authenticated_user)):
    res = await safety.probe_sms_gateway(user["id"])
    return res


@app.get("/api/sos/sms/discover")
async def sos_discover_sms_devices(user: dict = Depends(security.require_authenticated_user)):
    return await safety.detect_local_sms_devices(user["id"])


@app.get("/api/sos/sms/logs")
async def sos_sms_debug_logs(user: dict = Depends(security.require_authenticated_user)):
    return {"ok": True, "logs": safety.get_sms_debug_logs(user["id"], limit=30)}


@app.get("/api/sos/dispatch-progress")
async def sos_dispatch_progress(user: dict = Depends(security.require_authenticated_user)):
    return {"ok": True, **safety.get_live_dispatch_progress(user["id"])}


@app.post("/api/sos/sms/test")
async def sos_send_demo_test_sms(
    payload: SosTestSmsRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    try:
        return await safety.send_demo_test_sms(
            user,
            contact_id=payload.contactId,
            phone_number=payload.phoneNumber,
            location_input=payload.location.model_dump() if payload.location else None,
        )
    except safety.SafetyDuplicateError as exc:
        return JSONResponse(status_code=409, content={"ok": False, "error": str(exc)})
    except safety.SafetyValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})


@app.post("/api/sos/location")
async def sos_save_location(
    payload: SosLocationRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    resolved = safety.save_location_sample(user["id"], payload.model_dump())
    return {"ok": True, "location": resolved}


@app.post("/api/sos/contacts")
async def sos_create_contact(
    payload: SosContactRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    try:
        contact = safety.save_contact(
            user["id"],
            name=payload.name,
            phone_or_handle=payload.phoneOrHandle,
            relationship=payload.relationship,
            channel_preference=payload.channelPreference,
            priority=payload.priority,
            notes=payload.notes,
            selected=payload.selected,
        )
        return {"ok": True, "contact": contact}
    except safety.SafetyValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})


@app.patch("/api/sos/contacts/{contact_id}")
async def sos_update_contact(
    contact_id: str,
    payload: SosContactRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    try:
        contact = safety.save_contact(
            user["id"],
            name=payload.name,
            phone_or_handle=payload.phoneOrHandle,
            relationship=payload.relationship,
            channel_preference=payload.channelPreference,
            priority=payload.priority,
            notes=payload.notes,
            contact_id=contact_id,
            selected=payload.selected,
        )
        return {"ok": True, "contact": contact}
    except safety.SafetyValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})


@app.delete("/api/sos/contacts/{contact_id}")
async def sos_delete_contact(contact_id: str, user: dict = Depends(security.require_authenticated_user)):
    if not safety.remove_contact(user["id"], contact_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Emergency contact not found.")
    return {"ok": True}


@app.post("/api/sos/countdown/cancel")
async def sos_cancel_countdown(
    payload: SosCancelRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    ev = safety.record_cancelled_countdown(
        user["id"],
        trigger_source=payload.triggerSource,
        location_input=payload.location.model_dump() if payload.location else None,
    )
    return {"ok": True, "event": ev}


@app.post("/api/sos/activate")
async def sos_activate(
    payload: SosActivateRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    try:
        res = await safety.activate_covert_sos(
            user,
            trigger_source=payload.triggerSource,
            is_test=payload.isTest,
            location_input=payload.location.model_dump() if payload.location else None,
            device_status=payload.deviceStatus,
            alarm_status=payload.alarmStatus,
            selected_contact_ids=payload.contactIds,
        )
        return {"ok": True, **res}
    except safety.SafetyDuplicateError as exc:
        return JSONResponse(status_code=409, content={"ok": False, "error": str(exc)})
    except safety.SafetyValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})


@app.get("/api/sos/history")
async def sos_history_list(user: dict = Depends(security.require_authenticated_user)):
    with database.get_db() as conn:
        events = database.list_sos_events(conn, user["id"], limit=50)
    return {"ok": True, "events": events}


@app.patch("/api/sos/history/{event_id}/alarm")
async def sos_history_update_alarm(
    event_id: str,
    payload: SosAlarmStatusRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    clean_alarm = payload.alarmStatus.strip().lower()
    if clean_alarm not in ("silent", "active", "stopped"):
        return JSONResponse(status_code=400, content={"ok": False, "error": "Invalid alarmStatus."})
    with database.get_db() as conn:
        ev = database.update_sos_event_alarm(conn, event_id, user["id"], clean_alarm)
    if not ev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SOS event not found.")
    return {"ok": True, "event": ev}


@app.delete("/api/sos/history/{event_id}")
async def sos_history_delete_item(event_id: str, user: dict = Depends(security.require_authenticated_user)):
    with database.get_db() as conn:
        deleted = database.delete_sos_event(conn, event_id, user["id"])
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SOS event not found.")
    return {"ok": True}


@app.delete("/api/sos/history")
async def sos_history_clear(user: dict = Depends(security.require_authenticated_user)):
    with database.get_db() as conn:
        deleted = database.clear_sos_events(conn, user["id"])
    return {"ok": True, "deletedCount": deleted}


@app.post("/api/sos/timer/start")
async def sos_timer_start(
    payload: SosTimerStartRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    try:
        timer = safety.start_timer(user["id"], payload.label, payload.durationMinutes)
        return {"ok": True, "timer": timer}
    except safety.SafetyValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})


@app.post("/api/sos/timer/{timer_id}/extend")
async def sos_timer_extend(
    timer_id: str,
    payload: SosTimerExtendRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    timer = safety.extend_timer(user["id"], timer_id, payload.addMinutes)
    if not timer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Safety timer not found.")
    return {"ok": True, "timer": timer}


@app.post("/api/sos/timer/{timer_id}/confirm-safe")
async def sos_timer_confirm_safe(timer_id: str, user: dict = Depends(security.require_authenticated_user)):
    timer = safety.finish_timer_safely(user["id"], timer_id, "confirm_safe")
    if not timer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Safety timer not found.")
    return {"ok": True, "timer": timer}


@app.post("/api/sos/timer/{timer_id}/cancel")
async def sos_timer_cancel(timer_id: str, user: dict = Depends(security.require_authenticated_user)):
    timer = safety.finish_timer_safely(user["id"], timer_id, "cancel")
    if not timer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Safety timer not found.")
    return {"ok": True, "timer": timer}


@app.post("/api/sos/timer/{timer_id}/expire")
async def sos_timer_expire(
    timer_id: str,
    payload: SosTimerExpireRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    try:
        res = await safety.expire_timer_and_activate(
            user,
            timer_id,
            location_input=payload.location.model_dump() if payload.location else None,
        )
        return {"ok": True, **res}
    except safety.SafetyDuplicateError as exc:
        return JSONResponse(status_code=409, content={"ok": False, "error": str(exc)})
    except safety.SafetyValidationError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})


@app.post("/api/sos/assistant")
async def sos_assistant_guidance(
    payload: SosAssistantRequest,
    user: dict = Depends(security.require_authenticated_user),
):
    return await safety.get_safety_guidance(user["id"], payload.prompt, payload.model)


@app.get("/api/sos/wearable/status")
async def sos_wearable_status(user: dict = Depends(security.require_authenticated_user)):
    _ = user
    return {"ok": True, "wearable": safety.get_wearable_architecture_status()}


# -------------------------------------------------------------------------
# Safe Frontend Static Delivery
# -------------------------------------------------------------------------
assets_dir = Path(config.BASE_DIR) / "assets"
if assets_dir.exists():
    app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")


@app.get("/")
async def root_redirect():
    return RedirectResponse(url="/home.html")


@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    svg_icon = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0%" stop-color="#22d3ee"/><stop offset="100%" stop-color="#8b5cf6"/>'
        '</linearGradient></defs>'
        '<rect width="64" height="64" rx="16" fill="#060c22"/>'
        '<rect x="14" y="14" width="36" height="36" rx="8" fill="none" stroke="url(#g)" stroke-width="3.5"/>'
        '<circle cx="32" cy="32" r="7" fill="url(#g)"/>'
        '</svg>'
    )
    return Response(content=svg_icon, media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})


@app.get("/{filename}")
async def serve_frontend_file(filename: str, request: Request):
    if filename not in ALLOWED_STATIC_FILES:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    if filename in PRIVATE_STATIC_PAGES:
        user = security.resolve_user_from_request(request)
        if not user:
            return RedirectResponse(url=f"/login.html?next={filename}", status_code=status.HTTP_302_FOUND)
    file_path = config.BASE_DIR / filename
    if not file_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    headers = {"Cache-Control": "no-store"} if filename in PRIVATE_STATIC_PAGES else None
    media_type = "application/manifest+json" if filename == "manifest.json" else None
    return FileResponse(path=str(file_path), media_type=media_type, headers=headers)


if __name__ == "__main__":
    import uvicorn

    ssl_kwargs = (
        {"ssl_certfile": config.SSL_CERTFILE, "ssl_keyfile": config.SSL_KEYFILE}
        if config.HTTPS_ENABLED
        else {}
    )
    uvicorn.run("server:app", host=config.HOST, port=config.PORT, reload=False, **ssl_kwargs)

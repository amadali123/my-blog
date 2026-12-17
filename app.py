"""
====================================================================
 AMAD WORLD — app.py  (النسخة 1.0.0)
 منصة اجتماعية + ترفيه + ألعاب + نظام نقاط واشتراكات
 FastAPI + Supabase (PostgreSQL + Auth + Storage)
 ملف واحد فقط — يشتغل على Render مباشرة
====================================================================

 التشغيل المحلي:
   pip install -r requirements.txt
   uvicorn app:app --reload --port 8000

 متغيرات البيئة المطلوبة (Render > Environment):
   SUPABASE_URL              https://xxxxx.supabase.co
   SUPABASE_ANON_KEY         المفتاح العام (anon)
   SUPABASE_SERVICE_KEY      مفتاح الخدمة (service_role) — سري، لا يُرفع على GitHub
   OWNER_USER_ID             (اختياري) uuid حسابك @AMW
   ALLOWED_ORIGINS           (اختياري) روابط الواجهة مفصولة بفاصلة

 ملاحظة أمنية:
   - كل عمليات المستخدم تمر عبر جلسة المستخدم نفسه (JWT) => سياسات RLS تتحكم فيها.
   - مفتاح الخدمة يُستخدم فقط للعمليات الموثوقة (النقاط، الاشتراكات، الدفع، الإدارة).
====================================================================
"""

from __future__ import annotations

import os
import re
import uuid
import time
import logging
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    Header,
    HTTPException,
    Query,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from supabase import Client, create_client

# ====================================================================
# 1) الإعدادات
# ====================================================================

SUPABASE_URL = (os.getenv("SUPABASE_URL") or "").rstrip("/")
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY") or ""
SUPABASE_SERVICE_KEY = (
    os.getenv("SUPABASE_SERVICE_KEY")
    or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    or ""
)

OWNER_USER_ID = (os.getenv("OWNER_USER_ID") or "").strip()
OWNER_USERNAME = (os.getenv("OWNER_USERNAME") or "AMW").strip().lstrip("@").lower()
PAYMENT_WEBHOOK_SECRET = os.getenv("PAYMENT_WEBHOOK_SECRET") or ""
WEBHOOK_ALLOWED_PROVIDERS = [
    p.strip().lower()
    for p in (os.getenv("PAYMENT_PROVIDERS") or "stripe,paypal,manual").split(",")
    if p.strip()
]

ALLOWED_ORIGINS = [
    o.strip() for o in (os.getenv("ALLOWED_ORIGINS") or "*").split(",") if o.strip()
]

APP_NAME = "Amad World API"
VERSION = "1.0.0"
TIMEZONE = timezone.utc

# أسماء جداول قابلة للتعديل من البيئة (لو اسم جدولك مختلف)
TABLE_PROFILES = os.getenv("TABLE_PROFILES", "profiles")
TABLE_POSTS = os.getenv("TABLE_POSTS", "posts")
TABLE_COMMENTS = os.getenv("TABLE_COMMENTS", "comments")
TABLE_LIKES = os.getenv("TABLE_LIKES", "likes")
TABLE_SAVES = os.getenv("TABLE_SAVES", "saved_posts")
TABLE_FOLLOWS = os.getenv("TABLE_FOLLOWS", "follows")
TABLE_BLOCKS = os.getenv("TABLE_BLOCKS", "blocks")
TABLE_MUTES = os.getenv("TABLE_MUTES", "mutes")
TABLE_STORIES = os.getenv("TABLE_STORIES", "stories")
TABLE_STORY_VIEWS = os.getenv("TABLE_STORY_VIEWS", "story_views")
TABLE_CONVERSATIONS = os.getenv("TABLE_CONVERSATIONS", "conversations")
TABLE_MEMBERS = os.getenv("TABLE_MEMBERS", "conversation_members")
TABLE_MESSAGES = os.getenv("TABLE_MESSAGES", "messages")
TABLE_POINTS = os.getenv("TABLE_POINTS", "points_ledger")
TABLE_MEDIA = os.getenv("TABLE_MEDIA", "external_media")
TABLE_GAMES = os.getenv("TABLE_GAMES", "games")
TABLE_GAME_HISTORY = os.getenv("TABLE_GAME_HISTORY", "game_history")
TABLE_NOTIFICATIONS = os.getenv("TABLE_NOTIFICATIONS", "notifications")
TABLE_REPORTS = os.getenv("TABLE_REPORTS", "reports")
TABLE_ADMINS = os.getenv("TABLE_ADMINS", "admin_users")

# أعمدة قد تختلف أسماؤها بين المشاريع
COL_POST_CONTENT = os.getenv("COL_POST_CONTENT", "content")
COL_POST_VISIBILITY = os.getenv("COL_POST_VISIBILITY", "visibility")
COL_POINTS = os.getenv("COL_POINTS", "points")
COL_MESSAGE_BODY = os.getenv("COL_MESSAGE_BODY", "content")
COL_STORY_MEDIA = os.getenv("COL_STORY_MEDIA", "media_url")

MEDIA_BUCKET = os.getenv("MEDIA_BUCKET", "media")
AVATAR_BUCKET = os.getenv("AVATAR_BUCKET", "avatars")
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "25"))

# نقاط المنصة (قابلة للتعديل من البيئة)
POINTS_DAILY_LOGIN = int(os.getenv("POINTS_DAILY_LOGIN", "500"))
POINTS_POST = int(os.getenv("POINTS_POST", "50"))
POINTS_STORY = int(os.getenv("POINTS_STORY", "20"))
POINTS_DAILY_CHALLENGE = int(os.getenv("POINTS_DAILY_CHALLENGE", "100"))
POINTS_DAILY_CAP = int(os.getenv("POINTS_DAILY_CAP", "2000"))

RESERVED_USERNAMES = {
    "admin", "administrator", "root", "support", "system", "official",
    "amadworld", "amad", "owner", "staff", "help", "api", "null", "undefined",
}
USERNAME_RE = re.compile(r"^[a-zA-Z0-9_]{3,20}$")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
log = logging.getLogger("amadworld")

# ====================================================================
# 2) عميل Supabase
# ====================================================================

_client_cache: Dict[str, Client] = {}


def anon_client() -> Client:
    """عميل بالمفتاح العام — لتسجيل الدخول والتحقق فقط."""
    if not SUPABASE_URL or not SUPABASE_ANON_KEY:
        raise HTTPException(
            503,
            "الخادم غير مهيأ: تأكد من إضافة SUPABASE_URL و SUPABASE_ANON_KEY في متغيرات البيئة.",
        )
    key = "anon"
    if key not in _client_cache:
        _client_cache[key] = create_client(SUPABASE_URL, SUPABASE_ANON_KEY)
    return _client_cache[key]


def svc() -> Client:
    """عميل بصلاحيات الخدمة — للعمليات الموثوقة فقط (يتجاوز RLS)."""
    if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
        raise HTTPException(
            503,
            "الخادم غير مهيأ: مفتاح الخدمة SUPABASE_SERVICE_KEY غير موجود.",
        )
    if "service" not in _client_cache:
        _client_cache["service"] = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)
    return _client_cache["service"]


def user_db(token: str) -> Client:
    """عميل بجلسة المستخدم — كل السياسات (RLS) تُطبق عليه."""
    c = create_client(SUPABASE_URL, SUPABASE_ANON_KEY)
    try:
        c.postgrest.auth(token)
    except Exception:  # إصدارات قديمة
        pass
    return c


# ====================================================================
# 3) أدوات مساعدة
# ====================================================================


def now() -> datetime:
    return datetime.now(TIMEZONE)


def iso(dt: Optional[datetime] = None) -> str:
    return (dt or now()).isoformat()


def sb_error(exc: Exception) -> str:
    """تحويل خطأ Supabase إلى رسالة مقروءة."""
    msg = getattr(exc, "message", None) or str(exc)
    details = getattr(exc, "details", None)
    hint = getattr(exc, "hint", None)
    parts = [str(msg)]
    if details:
        parts.append(f"({details})")
    if hint:
        parts.append(f"[{hint}]")
    text = " ".join(parts).strip()
    return text[:400] or "خطأ غير معروف في قاعدة البيانات"


def ok(data: Any = None, **extra) -> Dict[str, Any]:
    payload: Dict[str, Any] = {"ok": True}
    if data is not None:
        payload["data"] = data
    payload.update(extra)
    return payload


def run(builder) -> Any:
    """تنفيذ استعلام PostgREST مع تحويل الأخطاء إلى HTTP 400."""
    try:
        return builder.execute()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(400, sb_error(exc)) from exc


def first(res) -> Optional[Dict[str, Any]]:
    rows = getattr(res, "data", None) or []
    return rows[0] if rows else None


def rows(res) -> List[Dict[str, Any]]:
    return getattr(res, "data", None) or []


def page(limit: int, offset: int) -> tuple[int, int]:
    limit = max(1, min(limit, 100))
    offset = max(0, offset)
    return limit, offset


def profiles_map(ids: List[str]) -> Dict[str, Dict[str, Any]]:
    """جلب ملفات المستخدمين دفعة واحدة (بدون join معقد)."""
    ids = [i for i in {*ids} if i]
    if not ids:
        return {}
    try:
        res = run(
            svc()
            .table(TABLE_PROFILES)
            .select("id, username, display_name, avatar_url, bio, account_status")
            .in_("id", ids)
        )
        return {r["id"]: r for r in rows(res)}
    except HTTPException:
        return {}


def attach_authors(items: List[Dict[str, Any]], key: str = "user_id") -> List[Dict[str, Any]]:
    pm = profiles_map([i.get(key) for i in items])
    for item in items:
        item["author"] = pm.get(item.get(key) or "")
    return items


def count_of(table: str, column: str, value: Any) -> int:
    try:
        res = run(svc().table(table).select("id", count="exact").eq(column, value).limit(1))
        return int(getattr(res, "count", 0) or 0)
    except HTTPException:
        return 0


def int_or_zero(v: Any) -> int:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return 0


def point_value(row: Dict[str, Any]) -> int:
    for key in (COL_POINTS, "points", "amount", "delta", "change", "value"):
        if key in row and row[key] is not None:
            return int_or_zero(row[key])
    return 0


def level_for(points: int) -> Dict[str, Any]:
    table = [
        (0, "مبتدئ", "Beginner"),
        (1000, "نشيط", "Active"),
        (2500, "متفاعل", "Engaged"),
        (5000, "محترف", "Pro"),
        (10000, "أسطوري", "Legendary"),
        (25000, "نخبة", "Elite"),
        (50000, "إمبراطور", "Emperor"),
    ]
    current = table[0]
    nxt = None
    for i, (threshold, ar, en) in enumerate(table):
        if points >= threshold:
            current = (threshold, ar, en)
            nxt = table[i + 1] if i + 1 < len(table) else None
    return {
        "points": points,
        "level": current[1],
        "level_en": current[2],
        "next_level": nxt[1] if nxt else None,
        "next_level_at": nxt[0] if nxt else None,
        "remaining": (nxt[0] - points) if nxt else 0,
        "progress": round(((points - current[0]) / (nxt[0] - current[0])) * 100, 1) if nxt else 100.0,
    }


def today_key(user_id: str, tag: str) -> str:
    """uuid ثابت لكل مستخدم/يوم — لضمان عدم التكرار (idempotency)."""
    day = now().date().isoformat()
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"amadworld:{tag}:{user_id}:{day}"))


# ====================================================================
# 4) المصادقة
# ====================================================================


def _extract_token(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    parts = authorization.split(None, 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip() or None
    return authorization.strip() or None


def user_from_token(token: str) -> Dict[str, Any]:
    try:
        res = anon_client().auth.get_user(token)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(401, f"جلسة غير صالحة أو منتهية: {sb_error(exc)}") from exc
    user = getattr(res, "user", None)
    if not user:
        raise HTTPException(401, "جلسة غير صالحة.")
    return {
        "id": str(user.id),
        "email": getattr(user, "email", None),
        "phone": getattr(user, "phone", None),
        "user_metadata": getattr(user, "user_metadata", None) or {},
        "created_at": getattr(user, "created_at", None),
        "token": token,
    }


def get_current_user(authorization: str = Header(default=None)) -> Dict[str, Any]:
    token = _extract_token(authorization)
    if not token:
        raise HTTPException(401, "مطلوب تسجيل الدخول (Authorization: Bearer <token>).")
    return user_from_token(token)


def get_optional_user(authorization: str = Header(default=None)) -> Optional[Dict[str, Any]]:
    token = _extract_token(authorization)
    if not token:
        return None
    try:
        return user_from_token(token)
    except HTTPException:
        return None


def is_admin(user_id: str) -> bool:
    if not user_id:
        return False
    if OWNER_USER_ID and user_id == OWNER_USER_ID:
        return True
    try:
        res = run(
            svc().table(TABLE_ADMINS).select("user_id").eq("user_id", user_id).limit(1)
        )
        return bool(rows(res))
    except HTTPException:
        return False


def get_current_admin(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    if not is_admin(user["id"]):
        raise HTTPException(403, "هذه العملية للإدارة فقط.")
    return user


def db_for(user: Dict[str, Any]) -> Client:
    """عميل بجلسة المستخدم: RLS يتحكم في كل قراءة/كتابة."""
    return user_db(user["token"])


# ====================================================================
# 5) النقاط (العمليات الموثوقة فقط — عبر مفتاح الخدمة)
# ====================================================================


def award_points(
    user_id: str,
    amount: int,
    tx_type: str,
    reason: str,
    reference_id: Optional[str] = None,
) -> bool:
    """
    إضافة (أو خصم) نقاط بشكل آمن:
    - reference_id يمنع التكرار (index فريد في قاعدة البيانات).
    - يرجع True إذا أُضيفت، False إذا كانت مكررة.
    """
    if not amount:
        return False
    payload = {
        "user_id": user_id,
        COL_POINTS: amount,
        "reason": reason,
        "transaction_type": tx_type,
        "reference_id": reference_id or str(uuid.uuid4()),
    }
    try:
        run(svc().table(TABLE_POINTS).insert(payload))
        return True
    except HTTPException as exc:
        text = str(exc.detail).lower()
        if "duplicate" in text or "unique" in text or "23505" in text:
            return False
        log.warning("award_points failed: %s", exc.detail)
        return False


def points_balance(user_id: str) -> int:
    try:
        res = run(svc().table(TABLE_POINTS).select("*").eq("user_id", user_id))
        return sum(point_value(r) for r in rows(res))
    except HTTPException:
        return 0


def points_today(user_id: str) -> int:
    start = now().replace(hour=0, minute=0, second=0, microsecond=0)
    try:
        res = run(
            svc()
            .table(TABLE_POINTS)
            .select("*")
            .eq("user_id", user_id)
            .gte("created_at", start.isoformat())
        )
        return sum(point_value(r) for r in rows(res))
    except HTTPException:
        return 0


def award_capped(user_id: str, amount: int, tx_type: str, reason: str, ref: Optional[str]) -> bool:
    """منح النقاط مع احترام السقف اليومي."""
    if points_today(user_id) + amount > POINTS_DAILY_CAP:
        return False
    return award_points(user_id, amount, tx_type, reason, ref)


# ====================================================================
# 6) النماذج (Pydantic)
# ====================================================================


class SignupIn(BaseModel):
    email: str
    password: str = Field(min_length=8, max_length=72)
    username: str
    display_name: Optional[str] = None
    phone: Optional[str] = None


class LoginIn(BaseModel):
    email: str
    password: str


class RefreshIn(BaseModel):
    refresh_token: str


class OtpSendIn(BaseModel):
    email: str


class OtpVerifyIn(BaseModel):
    email: str
    token: str
    type: str = "email"


class PasswordResetIn(BaseModel):
    email: str
    new_password: str = Field(min_length=8, max_length=72)
    token: Optional[str] = None


class ProfileUpdateIn(BaseModel):
    display_name: Optional[str] = Field(default=None, max_length=60)
    bio: Optional[str] = Field(default=None, max_length=300)
    username: Optional[str] = None
    avatar_url: Optional[str] = None
    cover_url: Optional[str] = None


class PostIn(BaseModel):
    content: str = Field(default="", max_length=5000)
    media: List[Dict[str, str]] = Field(default_factory=list)  # [{url,type}]
    visibility: str = "public"
    poll: Optional[Dict[str, Any]] = None


class PostUpdateIn(BaseModel):
    content: Optional[str] = Field(default=None, max_length=5000)
    visibility: Optional[str] = None


class CommentIn(BaseModel):
    content: str = Field(min_length=1, max_length=1000)


class PollVoteIn(BaseModel):
    option_id: str


class StoryIn(BaseModel):
    media_url: str
    caption: Optional[str] = None
    media_type: str = "image"


class HighlightIn(BaseModel):
    title: str = Field(min_length=1, max_length=60)
    cover_url: Optional[str] = None
    story_ids: List[str] = Field(default_factory=list)


class ChatIn(BaseModel):
    members: List[str] = Field(min_length=1)
    conversation_type: str = "direct"
    title: Optional[str] = None


class MessageIn(BaseModel):
    content: str = Field(default="", max_length=5000)
    reply_to: Optional[str] = None
    attachment_url: Optional[str] = None
    attachment_type: Optional[str] = None


class ReactionIn(BaseModel):
    reaction: str = Field(min_length=1, max_length=16)


class MediaInteractionIn(BaseModel):
    interaction_type: str = "like"  # like | save | hide


class WatchEventIn(BaseModel):
    event_type: str  # impression/view/complete/skip/like/share/save/hide/search
    watch_seconds: int = 0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class GamePlayIn(BaseModel):
    score: int = 0
    duration_seconds: int = 0
    result: str = "finished"


class RedeemIn(BaseModel):
    pass


class VerifyRequestIn(BaseModel):
    request_type: str = "official"
    reason: Optional[str] = None
    evidence_url: Optional[str] = None


class SubscribeIn(BaseModel):
    subscription_type: str  # verified | vip
    plan_code: Optional[str] = None


class TicketIn(BaseModel):
    subject: str = Field(min_length=3, max_length=120)
    message: str = Field(min_length=5, max_length=4000)


class TicketReplyIn(BaseModel):
    status: Optional[str] = None
    admin_response: Optional[str] = None


class NotificationSettingsIn(BaseModel):
    likes_enabled: Optional[bool] = None
    comments_enabled: Optional[bool] = None
    follows_enabled: Optional[bool] = None
    messages_enabled: Optional[bool] = None
    system_enabled: Optional[bool] = None


class ReportIn(BaseModel):
    target_type: str
    target_id: str
    reason: str = Field(min_length=3, max_length=1000)


class AnnouncementIn(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    content: str = Field(min_length=2)
    image_url: Optional[str] = None
    is_active: bool = True
    starts_at: Optional[str] = None
    ends_at: Optional[str] = None


class GameIn(BaseModel):
    title: str
    description: Optional[str] = None
    category: Optional[str] = None
    thumbnail_url: Optional[str] = None
    game_url: Optional[str] = None
    provider: Optional[str] = None
    is_active: bool = True


class AdminUserPatchIn(BaseModel):
    account_status: Optional[str] = None
    ban: Optional[bool] = None


class GrantPointsIn(BaseModel):
    user_id: str
    amount: int
    reason: str = "منحة إدارية"


class FeatureFlagIn(BaseModel):
    feature_key: str
    is_enabled: bool = True
    description: Optional[str] = None


class MaintenanceIn(BaseModel):
    is_active: bool
    reason: Optional[str] = None
# ====================================================================
# 7) التطبيق + الوسائط
# ====================================================================

app = FastAPI(
    title=APP_NAME,
    version=VERSION,
    description="واجهة Amad World الكاملة — اجتماعي، سينما، ألعاب، نقاط، اشتراكات، إدارة.",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# حد بسيط لمحاولات الدخول (حماية من التخمين) — في الذاكرة لكل عملية
_attempts: Dict[str, deque] = defaultdict(lambda: deque(maxlen=30))
LOGIN_WINDOW_SECONDS = 300
LOGIN_MAX_ATTEMPTS = 12


def rate_limit(key: str, limit: int = LOGIN_MAX_ATTEMPTS, window: int = LOGIN_WINDOW_SECONDS) -> None:
    q = _attempts[key]
    now_ts = time.time()
    while q and now_ts - q[0] > window:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(429, "محاولات كثيرة. انتظر بضع دقائق ثم أعد المحاولة.")
    q.append(now_ts)


@app.middleware("http")
async def add_meta(request: Request, call_next):
    started = time.time()
    response = await call_next(request)
    response.headers["X-App"] = f"{APP_NAME} {VERSION}"
    response.headers["X-Response-Time"] = f"{round((time.time() - started) * 1000, 1)}ms"
    return response


@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"ok": False, "error": exc.detail, "path": request.url.path},
    )


@app.exception_handler(Exception)
async def unhandled_error(request: Request, exc: Exception):  # noqa: BLE001
    log.exception("unhandled error on %s", request.url.path)
    # تسجيل الخطأ في قاعدة البيانات (بدون أي بيانات حساسة)
    try:
        svc().table("error_logs").insert(
            {
                "error_type": type(exc).__name__,
                "message": str(exc)[:500],
                "severity": "error",
                "metadata": {"path": request.url.path, "method": request.method},
            }
        ).execute()
    except Exception:  # noqa: BLE001
        pass
    return JSONResponse(
        status_code=500,
        content={"ok": False, "error": "صار خطأ في الخادم. جرّب مرة ثانية."},
    )


# ====================================================================
# 8) الصفحة الرئيسية + فحص الصحة
# ====================================================================

HOME_HTML = """<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AMAD WORLD API</title>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  body { margin:0; min-height:100vh; display:grid; place-items:center;
         background: radial-gradient(1200px 600px at 50% -10%, #2a1150 0%, #0a0a0f 55%, #050507 100%);
         font-family: system-ui, -apple-system, "Segoe UI", Tahoma, sans-serif; color:#eee; }
  .card { width:min(680px, 92vw); padding:38px 28px; border-radius:22px;
          background: rgba(20,18,30,.72); border:1px solid rgba(168,120,255,.28);
          box-shadow: 0 24px 80px rgba(120,60,255,.18); text-align:center; }
  .logo { font-size:46px; font-weight:800; letter-spacing:6px;
          background:linear-gradient(90deg,#c9a6ff,#8b5cf6,#e6e6ff);
          -webkit-background-clip:text; background-clip:text; color:transparent; }
  h1 { margin:10px 0 4px; font-size:22px; font-weight:600; }
  p  { margin:6px 0; color:#b9b4c9; font-size:14px; line-height:1.8; }
  .links { display:flex; gap:10px; justify-content:center; flex-wrap:wrap; margin-top:22px; }
  a { padding:10px 18px; border-radius:12px; text-decoration:none; font-size:14px;
      color:#fff; background:linear-gradient(135deg,#7c3aed,#a855f7);
      border:1px solid rgba(255,255,255,.12); }
  a.ghost { background:transparent; border:1px solid rgba(168,120,255,.45); color:#d9c9ff; }
  .badge { display:inline-block; margin-top:16px; font-size:12px; color:#9d95b3; }
</style>
</head>
<body>
  <div class="card">
    <div class="logo">AMW</div>
    <h1>AMAD WORLD</h1>
    <p>كل عالمك في مكان واحد</p>
    <p>الخادم شغّال والواجهة البرمجية جاهزة ✅</p>
    <div class="links">
      <a href="/docs">توثيق الـ API</a>
      <a class="ghost" href="/health">فحص الحالة</a>
      <a class="ghost" href="/api/announcements">الإعلانات</a>
    </div>
    <div class="badge">v__VERSION__</div>
  </div>
</body>
</html>"""


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def home():
    return HOME_HTML.replace("__VERSION__", VERSION)


@app.get("/health", tags=["System"])
def health():
    status = {
        "ok": True,
        "app": APP_NAME,
        "version": VERSION,
        "time": iso(),
        "supabase_url": bool(SUPABASE_URL),
        "anon_key": bool(SUPABASE_ANON_KEY),
        "service_key": bool(SUPABASE_SERVICE_KEY),
    }
    db_ok = False
    try:
        svc().table(TABLE_GAMES).select("id").limit(1).execute()
        db_ok = True
    except Exception as exc:  # noqa: BLE001
        status["db_error"] = str(exc)[:200]
    status["database"] = db_ok
    return status


# ====================================================================
# 9) المصادقة — /api/auth
# ====================================================================


@app.post("/api/auth/signup", tags=["Auth"])
def signup(payload: SignupIn):
    """
    إنشاء حساب جديد:
    بريد + كلمة مرور + معرف فريد. ثم إنشاء الملف الشخصي تلقائياً.
    """
    username = payload.username.strip().lstrip("@").lower()
    if not USERNAME_RE.match(username):
        raise HTTPException(400, "المعرف لازم 3-20 حرف: أحرف إنجليزية وأرقام و _ فقط.")
    if username in RESERVED_USERNAMES or username == OWNER_USERNAME:
        raise HTTPException(400, "هذا المعرف محجوز.")

    # منع تكرار المعرف
    exists = run(svc().table(TABLE_PROFILES).select("id").eq("username", username).limit(1))
    if rows(exists):
        raise HTTPException(409, "المعرف مستخدم من قبل. اختر معرفاً ثانياً.")

    try:
        res = anon_client().auth.sign_up(
            {
                "email": payload.email,
                "password": payload.password,
                "phone": payload.phone or None,
                "options": {"data": {"username": username, "display_name": payload.display_name or username}},
            }
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(400, sb_error(exc)) from exc

    user = getattr(res, "user", None)
    if not user:
        raise HTTPException(400, "تعذر إنشاء الحساب. جرّب بريداً آخر.")

    profile = {
        "id": str(user.id),
        "username": username,
        "display_name": payload.display_name or username,
        "bio": "",
        "account_status": "active",
    }
    try:
        run(svc().table(TABLE_PROFILES).upsert(profile, on_conflict="id"))
    except HTTPException as exc:
        log.warning("profile create failed: %s", exc.detail)

    session = getattr(res, "session", None)
    return ok(
        {
            "user": {"id": str(user.id), "email": user.email},
            "profile": profile,
            "needs_email_confirmation": session is None,
            "access_token": getattr(session, "access_token", None) if session else None,
            "refresh_token": getattr(session, "refresh_token", None) if session else None,
        }
    )


@app.post("/api/auth/login", tags=["Auth"])
def login(payload: LoginIn, request: Request):
    rate_limit(f"login:{request.client.host if request.client else 'unknown'}")
    try:
        res = anon_client().auth.sign_in_with_password(
            {"email": payload.email, "password": payload.password}
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(401, "البريد أو كلمة المرور غير صحيحة.") from exc

    session = getattr(res, "session", None)
    user = getattr(res, "user", None)
    if not session or not user:
        raise HTTPException(401, "تعذر تسجيل الدخول. تأكد من تأكيد البريد أولاً.")

    profile = None
    try:
        profile = first(
            run(svc().table(TABLE_PROFILES).select("*").eq("id", str(user.id)).limit(1))
        )
    except HTTPException:
        pass

    return ok(
        {
            "access_token": session.access_token,
            "refresh_token": session.refresh_token,
            "expires_in": getattr(session, "expires_in", None),
            "token_type": "bearer",
            "user": {"id": str(user.id), "email": user.email},
            "profile": profile,
        }
    )


@app.post("/api/auth/refresh", tags=["Auth"])
def refresh(payload: RefreshIn):
    try:
        res = anon_client().auth.refresh_session(payload.refresh_token)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(401, sb_error(exc)) from exc
    session = getattr(res, "session", None)
    if not session:
        raise HTTPException(401, "تعذر تجديد الجلسة. سجّل الدخول من جديد.")
    return ok(
        {
            "access_token": session.access_token,
            "refresh_token": session.refresh_token,
            "expires_in": getattr(session, "expires_in", None),
        }
    )


@app.post("/api/auth/logout", tags=["Auth"])
def logout(user: Dict[str, Any] = Depends(get_current_user)):
    try:
        user_db(user["token"]).auth.sign_out()
    except Exception:  # noqa: BLE001
        pass
    return ok({"message": "تم تسجيل الخروج."})


@app.post("/api/auth/logout-all", tags=["Auth"])
def logout_all(user: Dict[str, Any] = Depends(get_current_user)):
    """تسجيل الخروج من جميع الأجهزة."""
    try:
        svc().auth.admin.sign_out(user["token"], "global")
    except Exception as exc:  # noqa: BLE001
        log.warning("global signout failed: %s", exc)
    try:
        run(
            svc()
            .table("user_devices")
            .update({"revoked_at": iso()})
            .eq("user_id", user["id"])
            .is_("revoked_at", "null")
        )
    except HTTPException:
        pass
    return ok({"message": "تم إنهاء كل الجلسات."})


@app.post("/api/auth/otp/send", tags=["Auth"])
def otp_send(payload: OtpSendIn):
    try:
        anon_client().auth.sign_in_with_otp({"email": payload.email})
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(400, sb_error(exc)) from exc
    return ok({"message": "أرسلنا رمز التحقق إلى بريدك."})


@app.post("/api/auth/otp/verify", tags=["Auth"])
def otp_verify(payload: OtpVerifyIn):
    try:
        res = anon_client().auth.verify_otp(
            {"email": payload.email, "token": payload.token, "type": payload.type}
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(400, "الرمز غير صحيح أو منتهي.") from exc
    session = getattr(res, "session", None)
    user = getattr(res, "user", None)
    return ok(
        {
            "access_token": getattr(session, "access_token", None) if session else None,
            "refresh_token": getattr(session, "refresh_token", None) if session else None,
            "user": {"id": str(user.id), "email": user.email} if user else None,
        }
    )


@app.post("/api/auth/password/forgot", tags=["Auth"])
def password_forgot(payload: OtpSendIn):
    try:
        anon_client().auth.reset_password_for_email(payload.email)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(400, sb_error(exc)) from exc
    return ok({"message": "إذا كان البريد مسجلاً، وصلتك رسالة إعادة التعيين."})


@app.post("/api/auth/password/reset", tags=["Auth"])
def password_reset(payload: PasswordResetIn, user: Dict[str, Any] = Depends(get_current_user)):
    """تغيير كلمة المرور لمستخدم مسجّل الدخول."""
    try:
        svc().auth.admin.update_user_by_id(user["id"], {"password": payload.new_password})
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(400, sb_error(exc)) from exc
    return ok({"message": "تم تحديث كلمة المرور."})


@app.get("/api/auth/me", tags=["Auth"])
def auth_me(user: Dict[str, Any] = Depends(get_current_user)):
    profile = None
    try:
        profile = first(run(user_db(user["token"]).table(TABLE_PROFILES).select("*").eq("id", user["id"]).limit(1)))
    except HTTPException:
        pass
    points = points_balance(user["id"])
    return ok(
        {
            "user": {"id": user["id"], "email": user["email"]},
            "profile": profile,
            "points": points,
            "level": level_for(points),
            "is_admin": is_admin(user["id"]),
        }
    )


# ====================================================================
# 10) الملفات الشخصية والمتابعة والحظر
# ====================================================================


@app.get("/api/profiles/{username}", tags=["Profiles"])
def get_profile(username: str, viewer: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    uname = username.strip().lstrip("@").lower()
    prof = first(run(svc().table(TABLE_PROFILES).select("*").eq("username", uname).limit(1)))
    if not prof:
        raise HTTPException(404, "المستخدم غير موجود.")
    uid = prof["id"]
    data = dict(prof)
    data["followers"] = count_of(TABLE_FOLLOWS, "followed_id", uid)
    data["following"] = count_of(TABLE_FOLLOWS, "follower_id", uid)
    data["posts_count"] = count_of(TABLE_POSTS, "user_id", uid)
    data["points"] = points_balance(uid)
    data["level"] = level_for(data["points"])
    data["is_following"] = False
    data["is_me"] = bool(viewer and viewer["id"] == uid)
    if viewer and not data["is_me"]:
        try:
            res = run(
                svc()
                .table(TABLE_FOLLOWS)
                .select("follower_id")
                .eq("follower_id", viewer["id"])
                .eq("followed_id", uid)
                .limit(1)
            )
            data["is_following"] = bool(rows(res))
        except HTTPException:
            pass
    return ok(data)


@app.patch("/api/profiles/me", tags=["Profiles"])
def update_my_profile(payload: ProfileUpdateIn, user: Dict[str, Any] = Depends(get_current_user)):
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(400, "لا تغييرات.")
    if "username" in updates:
        uname = updates["username"].strip().lstrip("@").lower()
        if not USERNAME_RE.match(uname):
            raise HTTPException(400, "المعرف لازم 3-20 حرف: أحرف إنجليزية وأرقام و _ فقط.")
        if uname in RESERVED_USERNAMES or uname == OWNER_USERNAME:
            raise HTTPException(400, "هذا المعرف محجوز.")
        taken = run(svc().table(TABLE_PROFILES).select("id").eq("username", uname).limit(1))
        if rows(taken) and rows(taken)[0]["id"] != user["id"]:
            raise HTTPException(409, "المعرف مستخدم من قبل.")
        updates["username"] = uname
    updates["updated_at"] = iso()
    res = run(svc().table(TABLE_PROFILES).update(updates).eq("id", user["id"]))
    return ok(first(res))


def _upload(user: Dict[str, Any], file: UploadFile, bucket: str, kind: str) -> str:
    if not file:
        raise HTTPException(400, "لم يتم إرسال ملف.")
    content = file.file.read()
    size_mb = len(content) / (1024 * 1024)
    if size_mb > MAX_UPLOAD_MB:
        raise HTTPException(413, f"حجم الملف كبير. الحد {MAX_UPLOAD_MB} ميجا.")
    ext = os.path.splitext(file.filename or "")[1].lower() or ".bin"
    path = f"{user['id']}/{kind}-{uuid.uuid4().hex}{ext}"
    ctype = file.content_type or "application/octet-stream"
    try:
        user_db(user["token"]).storage.from_(bucket).upload(
            path, content, {"content-type": ctype, "upsert": "true"}
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(400, f"فشل رفع الملف: {sb_error(exc)}") from exc
    try:
        url = user_db(user["token"]).storage.from_(bucket).get_public_url(path)
        if isinstance(url, dict):
            url = url.get("publicURL") or url.get("publicUrl")
    except Exception:  # noqa: BLE001
        url = f"{SUPABASE_URL}/storage/v1/object/public/{bucket}/{path}"
    return url


@app.post("/api/profiles/me/avatar", tags=["Profiles"])
def upload_avatar(file: UploadFile = File(...), user: Dict[str, Any] = Depends(get_current_user)):
    url = _upload(user, file, AVATAR_BUCKET, "avatar")
    run(svc().table(TABLE_PROFILES).update({"avatar_url": url, "updated_at": iso()}).eq("id", user["id"]))
    return ok({"avatar_url": url})


@app.post("/api/profiles/me/cover", tags=["Profiles"])
def upload_cover(file: UploadFile = File(...), user: Dict[str, Any] = Depends(get_current_user)):
    url = _upload(user, file, AVATAR_BUCKET, "cover")
    run(svc().table(TABLE_PROFILES).update({"cover_url": url, "updated_at": iso()}).eq("id", user["id"]))
    return ok({"cover_url": url})


@app.post("/api/profiles/{user_id}/follow", tags=["Profiles"])
def follow(user_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    if user_id == user["id"]:
        raise HTTPException(400, "ما تقدر تتابع نفسك.")
    target = first(run(svc().table(TABLE_PROFILES).select("id, account_status").eq("id", user_id).limit(1)))
    if not target:
        raise HTTPException(404, "المستخدم غير موجود.")
    existing = run(
        svc().table(TABLE_FOLLOWS).select("*")
        .eq("follower_id", user["id"]).eq("followed_id", user_id).limit(1)
    )
    if not rows(existing):
        run(svc().table(TABLE_FOLLOWS).insert({"follower_id": user["id"], "followed_id": user_id}))
    return ok({"following": True})


@app.delete("/api/profiles/{user_id}/follow", tags=["Profiles"])
def unfollow(user_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    run(svc().table(TABLE_FOLLOWS).delete().eq("follower_id", user["id"]).eq("followed_id", user_id))
    return ok({"following": False})


@app.get("/api/profiles/{user_id}/followers", tags=["Profiles"])
def followers(user_id: str, limit: int = 30, offset: int = 0):
    limit, offset = page(limit, offset)
    res = run(
        svc().table(TABLE_FOLLOWS).select("follower_id, created_at")
        .eq("followed_id", user_id).order("created_at", desc=True).range(offset, offset + limit - 1)
    )
    items = rows(res)
    pm = profiles_map([i["follower_id"] for i in items])
    return ok([{**i, "profile": pm.get(i["follower_id"])} for i in items])


@app.get("/api/profiles/{user_id}/following", tags=["Profiles"])
def following(user_id: str, limit: int = 30, offset: int = 0):
    limit, offset = page(limit, offset)
    res = run(
        svc().table(TABLE_FOLLOWS).select("followed_id, created_at")
        .eq("follower_id", user_id).order("created_at", desc=True).range(offset, offset + limit - 1)
    )
    items = rows(res)
    pm = profiles_map([i["followed_id"] for i in items])
    return ok([{**i, "profile": pm.get(i["followed_id"])} for i in items])


@app.post("/api/users/{user_id}/block", tags=["Profiles"])
def block_user(user_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    if user_id == user["id"]:
        raise HTTPException(400, "ما تقدر تحظر نفسك.")
    try:
        run(svc().table(TABLE_BLOCKS).insert({"blocker_id": user["id"], "blocked_id": user_id}))
    except HTTPException as exc:
        if "duplicate" not in str(exc.detail).lower():
            raise
    run(svc().table(TABLE_FOLLOWS).delete().eq("follower_id", user["id"]).eq("followed_id", user_id))
    return ok({"blocked": True})


@app.delete("/api/users/{user_id}/block", tags=["Profiles"])
def unblock_user(user_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    run(svc().table(TABLE_BLOCKS).delete().eq("blocker_id", user["id"]).eq("blocked_id", user_id))
    return ok({"blocked": False})


@app.post("/api/users/{user_id}/mute", tags=["Profiles"])
def mute_user(user_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    try:
        run(svc().table(TABLE_MUTES).insert({"muter_id": user["id"], "muted_id": user_id}))
    except HTTPException as exc:
        if "duplicate" not in str(exc.detail).lower():
            raise
    return ok({"muted": True})


@app.delete("/api/users/{user_id}/mute", tags=["Profiles"])
def unmute_user(user_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    run(svc().table(TABLE_MUTES).delete().eq("muter_id", user["id"]).eq("muted_id", user_id))
    return ok({"muted": False})


# ====================================================================
# 11) المنشورات + الإعجابات + المحفوظات + التعليقات + الاستطلاعات
# ====================================================================


def _post_ids_of(res) -> List[str]:
    return [r["id"] for r in rows(res) if r.get("id")]


def _decorate_posts(items: List[Dict[str, Any]], viewer_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """إضافة الكاتب + العدادات + حالة الإعجاب/الحفظ."""
    if not items:
        return items
    attach_authors(items)
    ids = [i["id"] for i in items]

    likes_count: Dict[str, int] = defaultdict(int)
    comments_count: Dict[str, int] = defaultdict(int)
    my_likes: set = set()
    my_saves: set = set()

    try:
        like_rows = rows(run(svc().table(TABLE_LIKES).select("post_id, user_id").in_("post_id", ids)))
        for r in like_rows:
            likes_count[r["post_id"]] += 1
            if viewer_id and r.get("user_id") == viewer_id:
                my_likes.add(r["post_id"])
    except HTTPException:
        pass

    try:
        c_rows = rows(run(svc().table(TABLE_COMMENTS).select("post_id").in_("post_id", ids)))
        for r in c_rows:
            comments_count[r["post_id"]] += 1
    except HTTPException:
        pass

    if viewer_id:
        try:
            s_rows = rows(
                run(svc().table(TABLE_SAVES).select("post_id").eq("user_id", viewer_id).in_("post_id", ids))
            )
            my_saves = {r["post_id"] for r in s_rows}
        except HTTPException:
            pass

    for item in items:
        pid = item["id"]
        item["likes"] = likes_count.get(pid, 0)
        item["comments"] = comments_count.get(pid, 0)
        item["liked"] = pid in my_likes
        item["saved"] = pid in my_saves
    return items


@app.post("/api/posts", tags=["Posts"])
def create_post(payload: PostIn, user: Dict[str, Any] = Depends(get_current_user)):
    """
    نشر منشور: نص + وسائط (صور/فيديو) + استطلاع اختياري.
    يمنح 50 نقطة (مرة واحدة لكل منشور، وبسقف يومي).
    """
    if not payload.content.strip() and not payload.media and not payload.poll:
        raise HTTPException(400, "المنشور فاضي: اكتب نص أو أضف صورة/فيديو.")
    if payload.visibility not in ("public", "followers", "private"):
        raise HTTPException(400, "الخصوصية: public / followers / private")

    body = {
        "user_id": user["id"],
        COL_POST_CONTENT: payload.content.strip(),
        COL_POST_VISIBILITY: payload.visibility,
    }
    post = first(run(user_db(user["token"]).table(TABLE_POSTS).insert(body)))
    if not post:
        raise HTTPException(400, "تعذر إنشاء المنشور.")

    post_id = post["id"]

    for idx, media in enumerate(payload.media[:10]):
        if not media.get("url"):
            continue
        try:
            run(
                svc().table("post_media").insert(
                    {
                        "post_id": post_id,
                        "media_url": media["url"],
                        "media_type": media.get("type", "image"),
                        "position": idx,
                    }
                )
            )
        except HTTPException as exc:
            log.warning("post_media insert failed: %s", exc.detail)

    if payload.poll and payload.poll.get("question"):
        poll = first(
            run(
                svc().table("polls").insert(
                    {"post_id": post_id, "question": str(payload.poll["question"])[:300]}
                )
            )
        )
        if poll:
            for i, opt in enumerate(payload.poll.get("options", [])[:6]):
                if str(opt).strip():
                    run(
                        svc().table("poll_options").insert(
                            {"poll_id": poll["id"], "option_text": str(opt)[:120], "position": i}
                        )
                    )

    awarded = award_capped(user["id"], POINTS_POST, "post_publish", "نشر منشور", post_id)
    return ok({"post": _decorate_posts([post], user["id"])[0], "points_awarded": POINTS_POST if awarded else 0})


@app.get("/api/posts/feed", tags=["Posts"])
def feed(
    limit: int = 20,
    offset: int = 0,
    username: Optional[str] = None,
    viewer: Optional[Dict[str, Any]] = Depends(get_optional_user),
):
    """آخر المنشورات (RLS تمنع غير المسموح)."""
    limit, offset = page(limit, offset)
    client = user_db(viewer["token"]) if viewer else svc()
    q = client.table(TABLE_POSTS).select("*").order("created_at", desc=True)
    if not viewer:
        # زائر غير مسجّل: المنشورات العامة فقط (حتى لا يتجاوز مفتاح الخدمة سياسات RLS)
        q = q.eq(COL_POST_VISIBILITY, "public")
    if username:
        prof = first(run(svc().table(TABLE_PROFILES).select("id").eq("username", username.lstrip("@")).limit(1)))
        if not prof:
            raise HTTPException(404, "المستخدم غير موجود.")
        q = q.eq("user_id", prof["id"])
    res = run(q.range(offset, offset + limit - 1))
    items = _decorate_posts(rows(res), viewer["id"] if viewer else None)
    return ok(items, count=len(items), limit=limit, offset=offset)


@app.get("/api/posts/saved", tags=["Posts"])
def saved_posts(
    limit: int = 20, offset: int = 0, user: Dict[str, Any] = Depends(get_current_user)
):
    limit, offset = page(limit, offset)
    s = rows(
        run(
            svc().table(TABLE_SAVES).select("post_id, created_at")
            .eq("user_id", user["id"]).order("created_at", desc=True)
            .range(offset, offset + limit - 1)
        )
    )
    ids = [i["post_id"] for i in s]
    if not ids:
        return ok([])
    p = rows(run(svc().table(TABLE_POSTS).select("*").in_("id", ids)))
    return ok(_decorate_posts(p, user["id"]))


@app.get("/api/posts/{post_id}", tags=["Posts"])
def get_post(post_id: str, viewer: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    post = first(run(svc().table(TABLE_POSTS).select("*").eq("id", post_id).limit(1)))
    if not post:
        raise HTTPException(404, "المنشور غير موجود.")
    if not viewer and post.get(COL_POST_VISIBILITY, "public") != "public":
        raise HTTPException(403, "هذا المنشور خاص.")
    media = rows(run(svc().table("post_media").select("*").eq("post_id", post_id).order("position")))
    poll = first(run(svc().table("polls").select("*").eq("post_id", post_id).limit(1)))
    data = _decorate_posts([post], viewer["id"] if viewer else None)[0]
    data["media"] = media
    if poll:
        options = rows(run(svc().table("poll_options").select("*").eq("poll_id", poll["id"]).order("position")))
        votes = rows(run(svc().table("poll_votes").select("option_id, user_id").eq("poll_id", poll["id"])))
        tally: Dict[str, int] = defaultdict(int)
        for v in votes:
            tally[v["option_id"]] += 1
        for opt in options:
            opt["votes"] = tally.get(opt["id"], 0)
        poll["options"] = options
        poll["total_votes"] = len(votes)
        poll["my_vote"] = next(
            (v["option_id"] for v in votes if viewer and v.get("user_id") == viewer["id"]), None
        )
    data["poll"] = poll
    return ok(data)


@app.patch("/api/posts/{post_id}", tags=["Posts"])
def update_post(post_id: str, payload: PostUpdateIn, user: Dict[str, Any] = Depends(get_current_user)):
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(400, "لا تغييرات.")
    if COL_POST_CONTENT in updates:
        updates[COL_POST_CONTENT] = updates.pop("content")
    updates["updated_at"] = iso()
    res = run(
        user_db(user["token"]).table(TABLE_POSTS).update(updates).eq("id", post_id).eq("user_id", user["id"])
    )
    if not rows(res):
        raise HTTPException(403, "ما تقدر تعدّل هذا المنشور.")
    return ok(first(res))


@app.delete("/api/posts/{post_id}", tags=["Posts"])
def delete_post(post_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    res = run(
        user_db(user["token"]).table(TABLE_POSTS).delete().eq("id", post_id).eq("user_id", user["id"])
    )
    if not rows(res):
        raise HTTPException(403, "ما تقدر تحذف هذا المنشور.")
    return ok({"deleted": True})


@app.post("/api/posts/{post_id}/like", tags=["Posts"])
def like_post(post_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    try:
        run(user_db(user["token"]).table(TABLE_LIKES).insert({"post_id": post_id, "user_id": user["id"]}))
    except HTTPException as exc:
        if "duplicate" not in str(exc.detail).lower():
            raise
    return ok({"liked": True, "likes": count_of(TABLE_LIKES, "post_id", post_id)})


@app.delete("/api/posts/{post_id}/like", tags=["Posts"])
def unlike_post(post_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    run(
        user_db(user["token"]).table(TABLE_LIKES).delete()
        .eq("post_id", post_id).eq("user_id", user["id"])
    )
    return ok({"liked": False, "likes": count_of(TABLE_LIKES, "post_id", post_id)})


@app.post("/api/posts/{post_id}/save", tags=["Posts"])
def save_post(post_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    try:
        run(user_db(user["token"]).table(TABLE_SAVES).insert({"post_id": post_id, "user_id": user["id"]}))
    except HTTPException as exc:
        if "duplicate" not in str(exc.detail).lower():
            raise
    return ok({"saved": True})


@app.delete("/api/posts/{post_id}/save", tags=["Posts"])
def unsave_post(post_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    run(
        user_db(user["token"]).table(TABLE_SAVES).delete()
        .eq("post_id", post_id).eq("user_id", user["id"])
    )
    return ok({"saved": False})


@app.post("/api/posts/{post_id}/repost", tags=["Posts"])
def repost(post_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    original = first(run(svc().table(TABLE_POSTS).select("*").eq("id", post_id).limit(1)))
    if not original:
        raise HTTPException(404, "المنشور غير موجود.")
    body = {
        "user_id": user["id"],
        COL_POST_CONTENT: original.get(COL_POST_CONTENT) or "",
        COL_POST_VISIBILITY: "public",
        "repost_of": post_id,
    }
    try:
        post = first(run(user_db(user["token"]).table(TABLE_POSTS).insert(body)))
    except HTTPException:
        body.pop("repost_of", None)
        post = first(run(user_db(user["token"]).table(TABLE_POSTS).insert(body)))
    return ok({"post": _decorate_posts([post], user["id"])[0] if post else None})


@app.get("/api/posts/{post_id}/comments", tags=["Comments"])
def list_comments(post_id: str, limit: int = 30, offset: int = 0):
    limit, offset = page(limit, offset)
    res = run(
        svc().table(TABLE_COMMENTS).select("*")
        .eq("post_id", post_id).order("created_at", desc=False)
        .range(offset, offset + limit - 1)
    )
    items = [c for c in rows(res) if not c.get("deleted_at")]
    return ok(attach_authors(items))


@app.post("/api/posts/{post_id}/comments", tags=["Comments"])
def add_comment(post_id: str, payload: CommentIn, user: Dict[str, Any] = Depends(get_current_user)):
    body = {"post_id": post_id, "user_id": user["id"], "content": payload.content.strip()}
    comment = first(run(user_db(user["token"]).table(TABLE_COMMENTS).insert(body)))
    if not comment:
        raise HTTPException(400, "تعذر إضافة التعليق.")
    attach_authors([comment])
    return ok(comment)


@app.delete("/api/comments/{comment_id}", tags=["Comments"])
def delete_comment(comment_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    comment = first(run(svc().table(TABLE_COMMENTS).select("*").eq("id", comment_id).limit(1)))
    if not comment:
        raise HTTPException(404, "التعليق غير موجود.")
    if comment.get("user_id") != user["id"] and not is_admin(user["id"]):
        raise HTTPException(403, "ما تقدر تحذف تعليق غيرك.")
    run(svc().table(TABLE_COMMENTS).update({"deleted_at": iso()}).eq("id", comment_id))
    return ok({"deleted": True})


@app.post("/api/posts/{post_id}/poll/vote", tags=["Posts"])
def vote_poll(post_id: str, payload: PollVoteIn, user: Dict[str, Any] = Depends(get_current_user)):
    poll = first(run(svc().table("polls").select("*").eq("post_id", post_id).limit(1)))
    if not poll:
        raise HTTPException(404, "لا يوجد استطلاع على هذا المنشور.")
    if poll.get("expires_at") and str(poll["expires_at"]) < iso():
        raise HTTPException(400, "انتهى وقت التصويت.")
    option = first(
        run(svc().table("poll_options").select("*").eq("id", payload.option_id).eq("poll_id", poll["id"]).limit(1))
    )
    if not option:
        raise HTTPException(404, "الخيار غير موجود.")
    try:
        run(
            user_db(user["token"]).table("poll_votes").insert(
                {"poll_id": poll["id"], "option_id": payload.option_id, "user_id": user["id"]}
            )
        )
    except HTTPException as exc:
        if "duplicate" in str(exc.detail).lower():
            raise HTTPException(409, "صوّتت من قبل.") from exc
        raise
    return ok({"voted": True})


# ====================================================================
# 12) القصص (Stories) والتغطيات المميزة (Highlights)
# ====================================================================


@app.post("/api/stories", tags=["Stories"])
def create_story(payload: StoryIn, user: Dict[str, Any] = Depends(get_current_user)):
    body = {
        "user_id": user["id"],
        COL_STORY_MEDIA: payload.media_url,
        "caption": payload.caption,
        "media_type": payload.media_type,
        "expires_at": (now() + timedelta(hours=24)).isoformat(),
    }
    try:
        story = first(run(user_db(user["token"]).table(TABLE_STORIES).insert(body)))
    except HTTPException:
        body.pop("media_type", None)
        body.pop("caption", None)
        story = first(run(user_db(user["token"]).table(TABLE_STORIES).insert(body)))
    if not story:
        raise HTTPException(400, "تعذر إنشاء القصة.")
    awarded = award_capped(user["id"], POINTS_STORY, "story_publish", "نشر قصة", story.get("id"))
    return ok({"story": story, "points_awarded": POINTS_STORY if awarded else 0})


@app.get("/api/stories/feed", tags=["Stories"])
def stories_feed(user: Dict[str, Any] = Depends(get_current_user)):
    """قصص المتابَعين + قصصي، غير المنتهية."""
    ids = [user["id"]]
    try:
        f = rows(run(svc().table(TABLE_FOLLOWS).select("followed_id").eq("follower_id", user["id"])))
        ids += [i["followed_id"] for i in f]
    except HTTPException:
        pass
    res = run(
        svc().table(TABLE_STORIES).select("*").in_("user_id", ids)
        .gt("expires_at", iso()).order("created_at", desc=True).limit(100)
    )
    items = attach_authors(rows(res))
    grouped: Dict[str, Dict[str, Any]] = {}
    for s in items:
        uid = s["user_id"]
        if uid not in grouped:
            grouped[uid] = {"user_id": uid, "author": s.get("author"), "stories": []}
        grouped[uid]["stories"].append(s)
    return ok(list(grouped.values()))


@app.post("/api/stories/{story_id}/view", tags=["Stories"])
def view_story(story_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    try:
        run(svc().table(TABLE_STORY_VIEWS).insert({"story_id": story_id, "viewer_id": user["id"]}))
    except HTTPException as exc:
        if "duplicate" not in str(exc.detail).lower():
            pass
    return ok({"viewed": True})


@app.get("/api/stories/{story_id}/viewers", tags=["Stories"])
def story_viewers(story_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    story = first(run(svc().table(TABLE_STORIES).select("user_id").eq("id", story_id).limit(1)))
    if not story:
        raise HTTPException(404, "القصة غير موجودة.")
    if story["user_id"] != user["id"] and not is_admin(user["id"]):
        raise HTTPException(403, "هذه القائمة لصاحب القصة فقط.")
    res = run(svc().table(TABLE_STORY_VIEWS).select("viewer_id, created_at").eq("story_id", story_id))
    items = rows(res)
    pm = profiles_map([i["viewer_id"] for i in items])
    return ok([{**i, "profile": pm.get(i["viewer_id"])} for i in items])


@app.delete("/api/stories/{story_id}", tags=["Stories"])
def delete_story(story_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    run(
        user_db(user["token"]).table(TABLE_STORIES).delete()
        .eq("id", story_id).eq("user_id", user["id"])
    )
    return ok({"deleted": True})


@app.post("/api/highlights", tags=["Stories"])
def create_highlight(payload: HighlightIn, user: Dict[str, Any] = Depends(get_current_user)):
    hl = first(
        run(
            svc().table("story_highlights").insert(
                {"user_id": user["id"], "title": payload.title, "cover_url": payload.cover_url}
            )
        )
    )
    if not hl:
        raise HTTPException(400, "تعذر إنشاء التغطية.")
    for idx, sid in enumerate(payload.story_ids[:20]):
        try:
            run(
                svc().table("story_highlight_items").insert(
                    {"highlight_id": hl["id"], "story_id": sid, "position": idx}
                )
            )
        except HTTPException:
            continue
    return ok(hl)


@app.get("/api/highlights", tags=["Stories"])
def list_highlights(user_id: Optional[str] = None, user: Dict[str, Any] = Depends(get_current_user)):
    target = user_id or user["id"]
    if target != user["id"] and not is_admin(user["id"]):
        raise HTTPException(403, "تغطيات غيرك خاصة.")
    res = run(svc().table("story_highlights").select("*").eq("user_id", target).order("created_at", desc=True))
    items = rows(res)
    for hl in items:
        hl["items"] = rows(
            run(svc().table("story_highlight_items").select("*").eq("highlight_id", hl["id"]).order("position"))
        )
    return ok(items)


@app.delete("/api/highlights/{highlight_id}", tags=["Stories"])
def delete_highlight(highlight_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    hl = first(run(svc().table("story_highlights").select("user_id").eq("id", highlight_id).limit(1)))
    if not hl:
        raise HTTPException(404, "التغطية غير موجودة.")
    if hl["user_id"] != user["id"] and not is_admin(user["id"]):
        raise HTTPException(403, "ليست لك.")
    run(svc().table("story_highlights").delete().eq("id", highlight_id))
    return ok({"deleted": True})
# ====================================================================
# 13) الدردشة (محادثات + رسائل + قراءة + تفاعلات + مرفقات)
# ====================================================================


def _conversation_ids(user_id: str) -> List[str]:
    try:
        res = run(svc().table(TABLE_MEMBERS).select("conversation_id").eq("user_id", user_id))
        return [r["conversation_id"] for r in rows(res)]
    except HTTPException:
        return []


def _is_member(conversation_id: str, user_id: str) -> bool:
    try:
        res = run(
            svc().table(TABLE_MEMBERS).select("conversation_id")
            .eq("conversation_id", conversation_id).eq("user_id", user_id).limit(1)
        )
        return bool(rows(res))
    except HTTPException:
        return False


@app.get("/api/chats", tags=["Chat"])
def list_chats(user: Dict[str, Any] = Depends(get_current_user)):
    ids = _conversation_ids(user["id"])
    if not ids:
        return ok([])
    convs = rows(run(svc().table(TABLE_CONVERSATIONS).select("*").in_("id", ids).order("created_at", desc=True)))
    for c in convs:
        members = rows(run(svc().table(TABLE_MEMBERS).select("user_id").eq("conversation_id", c["id"])))
        member_ids = [m["user_id"] for m in members]
        pm = profiles_map(member_ids)
        last = first(
            run(
                svc().table(TABLE_MESSAGES).select("*").eq("conversation_id", c["id"])
                .order("created_at", desc=True).limit(1)
            )
        )
        c["members"] = [pm.get(m) for m in member_ids]
        c["other_user"] = next(
            (pm.get(m) for m in member_ids if m != user["id"]), None
        )
        c["last_message"] = last
    return ok(convs)


@app.post("/api/chats", tags=["Chat"])
def create_chat(payload: ChatIn, user: Dict[str, Any] = Depends(get_current_user)):
    members = list({*payload.members, user["id"]})
    if payload.conversation_type == "direct":
        if len(members) != 2:
            raise HTTPException(400, "المحادثة الفردية تحتاج مستخدمين اثنين.")
        # هل توجد محادثة فردية سابقة بينهم؟
        for cid in _conversation_ids(user["id"]):
            m = rows(run(svc().table(TABLE_MEMBERS).select("user_id").eq("conversation_id", cid)))
            m_ids = {x["user_id"] for x in m}
            if m_ids == set(members):
                conv = first(run(svc().table(TABLE_CONVERSATIONS).select("*").eq("id", cid).limit(1)))
                if conv and conv.get("conversation_type", "direct") == "direct":
                    return ok(conv, existed=True)
        body = {"conversation_type": "direct", "title": None}
    else:
        body = {"conversation_type": "group", "title": payload.title or "مجموعة"}

    try:
        conv = first(run(svc().table(TABLE_CONVERSATIONS).insert(body)))
    except HTTPException:
        conv = first(run(svc().table(TABLE_CONVERSATIONS).insert({"conversation_type": payload.conversation_type})))
    if not conv:
        raise HTTPException(400, "تعذر إنشاء المحادثة.")
    for uid in members:
        try:
            run(svc().table(TABLE_MEMBERS).insert({"conversation_id": conv["id"], "user_id": uid}))
        except HTTPException:
            continue
    return ok(conv)


@app.get("/api/chats/{conversation_id}", tags=["Chat"])
def get_chat(conversation_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    if not _is_member(conversation_id, user["id"]) and not is_admin(user["id"]):
        raise HTTPException(403, "ما أنت عضو في هذه المحادثة.")
    conv = first(run(svc().table(TABLE_CONVERSATIONS).select("*").eq("id", conversation_id).limit(1)))
    if not conv:
        raise HTTPException(404, "المحادثة غير موجودة.")
    members = rows(run(svc().table(TABLE_MEMBERS).select("user_id").eq("conversation_id", conversation_id)))
    pm = profiles_map([m["user_id"] for m in members])
    conv["members"] = [pm.get(m["user_id"]) for m in members]
    return ok(conv)


@app.post("/api/chats/{conversation_id}/members", tags=["Chat"])
def add_members(conversation_id: str, payload: ChatIn, user: Dict[str, Any] = Depends(get_current_user)):
    if not _is_member(conversation_id, user["id"]):
        raise HTTPException(403, "ما أنت عضو في هذه المحادثة.")
    added = []
    for uid in payload.members:
        try:
            run(svc().table(TABLE_MEMBERS).insert({"conversation_id": conversation_id, "user_id": uid}))
            added.append(uid)
        except HTTPException:
            continue
    return ok({"added": added})


@app.get("/api/chats/{conversation_id}/messages", tags=["Chat"])
def list_messages(
    conversation_id: str,
    limit: int = 40,
    before: Optional[str] = None,
    user: Dict[str, Any] = Depends(get_current_user),
):
    if not _is_member(conversation_id, user["id"]) and not is_admin(user["id"]):
        raise HTTPException(403, "ما أنت عضو في هذه المحادثة.")
    limit = max(1, min(limit, 100))
    q = (
        svc().table(TABLE_MESSAGES).select("*")
        .eq("conversation_id", conversation_id)
        .order("created_at", desc=True)
    )
    if before:
        q = q.lt("created_at", before)
    items = [m for m in rows(run(q.limit(limit))) if not m.get("deleted_at")]
    attach_authors(items, key="sender_id")
    items.reverse()
    return ok(items)


@app.post("/api/chats/{conversation_id}/messages", tags=["Chat"])
def send_message(conversation_id: str, payload: MessageIn, user: Dict[str, Any] = Depends(get_current_user)):
    if not _is_member(conversation_id, user["id"]):
        raise HTTPException(403, "ما أنت عضو في هذه المحادثة.")
    if not payload.content.strip() and not payload.attachment_url:
        raise HTTPException(400, "الرسالة فاضية.")
    body = {
        "conversation_id": conversation_id,
        "sender_id": user["id"],
        COL_MESSAGE_BODY: payload.content.strip(),
    }
    if payload.reply_to:
        body["reply_to"] = payload.reply_to
    msg = first(run(user_db(user["token"]).table(TABLE_MESSAGES).insert(body)))
    if not msg:
        raise HTTPException(400, "تعذر إرسال الرسالة.")
    if payload.attachment_url:
        try:
            run(
                svc().table("message_attachments").insert(
                    {
                        "message_id": msg["id"],
                        "uploader_id": user["id"],
                        "file_url": payload.attachment_url,
                        "file_type": payload.attachment_type or "file",
                    }
                )
            )
        except HTTPException as exc:
            log.warning("attachment insert failed: %s", exc.detail)
    attach_authors([msg], key="sender_id")
    return ok(msg)


@app.patch("/api/messages/{message_id}", tags=["Chat"])
def edit_message(message_id: str, payload: CommentIn, user: Dict[str, Any] = Depends(get_current_user)):
    msg = first(run(svc().table(TABLE_MESSAGES).select("*").eq("id", message_id).limit(1)))
    if not msg:
        raise HTTPException(404, "الرسالة غير موجودة.")
    if msg.get("sender_id") != user["id"]:
        raise HTTPException(403, "ما تقدر تعدّل رسالة غيرك.")
    res = run(
        user_db(user["token"]).table(TABLE_MESSAGES)
        .update({COL_MESSAGE_BODY: payload.content.strip(), "edited_at": iso()})
        .eq("id", message_id)
    )
    return ok(first(res))


@app.delete("/api/messages/{message_id}", tags=["Chat"])
def delete_message(message_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    msg = first(run(svc().table(TABLE_MESSAGES).select("*").eq("id", message_id).limit(1)))
    if not msg:
        raise HTTPException(404, "الرسالة غير موجودة.")
    if msg.get("sender_id") != user["id"] and not is_admin(user["id"]):
        raise HTTPException(403, "ما تقدر تحذف رسالة غيرك.")
    run(svc().table(TABLE_MESSAGES).update({"deleted_at": iso()}).eq("id", message_id))
    return ok({"deleted": True})


@app.post("/api/messages/{message_id}/read", tags=["Chat"])
def mark_read(message_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    msg = first(run(svc().table(TABLE_MESSAGES).select("conversation_id").eq("id", message_id).limit(1)))
    if not msg:
        raise HTTPException(404, "الرسالة غير موجودة.")
    if not _is_member(msg["conversation_id"], user["id"]):
        raise HTTPException(403, "ما أنت عضو في هذه المحادثة.")
    try:
        run(svc().table("message_reads").insert({"message_id": message_id, "user_id": user["id"]}))
    except HTTPException as exc:
        if "duplicate" not in str(exc.detail).lower():
            pass
    return ok({"read": True})


@app.get("/api/messages/{message_id}/reads", tags=["Chat"])
def message_reads(message_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    msg = first(run(svc().table(TABLE_MESSAGES).select("conversation_id").eq("id", message_id).limit(1)))
    if not msg:
        raise HTTPException(404, "الرسالة غير موجودة.")
    if not _is_member(msg["conversation_id"], user["id"]):
        raise HTTPException(403, "ما أنت عضو في هذه المحادثة.")
    res = run(svc().table("message_reads").select("user_id, read_at").eq("message_id", message_id))
    items = rows(res)
    pm = profiles_map([i["user_id"] for i in items])
    return ok([{**i, "profile": pm.get(i["user_id"])} for i in items])


@app.post("/api/messages/{message_id}/reactions", tags=["Chat"])
def add_reaction(message_id: str, payload: ReactionIn, user: Dict[str, Any] = Depends(get_current_user)):
    msg = first(run(svc().table(TABLE_MESSAGES).select("conversation_id").eq("id", message_id).limit(1)))
    if not msg:
        raise HTTPException(404, "الرسالة غير موجودة.")
    if not _is_member(msg["conversation_id"], user["id"]):
        raise HTTPException(403, "ما أنت عضو في هذه المحادثة.")
    try:
        run(
            user_db(user["token"]).table("message_reactions").insert(
                {"message_id": message_id, "user_id": user["id"], "reaction": payload.reaction}
            )
        )
    except HTTPException as exc:
        if "duplicate" not in str(exc.detail).lower():
            raise
        run(
            svc().table("message_reactions").update({"reaction": payload.reaction})
            .eq("message_id", message_id).eq("user_id", user["id"])
        )
    return ok({"reacted": True})


@app.get("/api/messages/{message_id}/reactions", tags=["Chat"])
def list_reactions(message_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    res = run(svc().table("message_reactions").select("*").eq("message_id", message_id))
    items = rows(res)
    tally: Dict[str, int] = defaultdict(int)
    for i in items:
        tally[i["reaction"]] += 1
    return ok({"reactions": tally, "details": items})


@app.post("/api/chats/{conversation_id}/attachment", tags=["Chat"])
def upload_chat_file(
    conversation_id: str,
    file: UploadFile = File(...),
    user: Dict[str, Any] = Depends(get_current_user),
):
    if not _is_member(conversation_id, user["id"]):
        raise HTTPException(403, "ما أنت عضو في هذه المحادثة.")
    url = _upload(user, file, MEDIA_BUCKET, "chat")
    return ok({"url": url, "type": file.content_type or "file", "name": file.filename})


# --- البث الفوري (شبه حقيقي) عبر WebSocket: يستعلم الجديد كل ثانيتين ---
@app.websocket("/ws/chat/{conversation_id}")
async def chat_socket(websocket: WebSocket, conversation_id: str, token: str = Query(default="")):
    await websocket.accept()
    try:
        user = await run_in_threadpool(user_from_token, token) if token else None
    except HTTPException:
        user = None
    if not user:
        await websocket.send_json({"ok": False, "error": "unauthorized"})
        await websocket.close()
        return
    try:
        member = await run_in_threadpool(_is_member, conversation_id, user["id"])
    except Exception:  # noqa: BLE001
        member = False
    if not member:
        await websocket.send_json({"ok": False, "error": "not a member"})
        await websocket.close()
        return

    await websocket.send_json({"ok": True, "event": "connected", "conversation_id": conversation_id})

    def fetch_new(since: str) -> List[Dict[str, Any]]:
        q = (
            svc().table(TABLE_MESSAGES).select("*")
            .eq("conversation_id", conversation_id)
            .gt("created_at", since)
            .order("created_at")
            .limit(50)
        )
        items = rows(run(q))
        return attach_authors(items, key="sender_id")

    last_seen = iso()
    try:
        while True:
            await run_in_threadpool(lambda: None)  # فسح للمهام الأخرى
            new_messages = await run_in_threadpool(fetch_new, last_seen)
            if new_messages:
                last_seen = new_messages[-1]["created_at"]
                await websocket.send_json({"ok": True, "event": "messages", "data": new_messages})
            await run_in_threadpool(time.sleep, 2.0)
    except WebSocketDisconnect:
        return
    except Exception:  # noqa: BLE001
        try:
            await websocket.close()
        except Exception:  # noqa: BLE001
            pass


# ====================================================================
# 14) السينما / الوسائط الخارجية + التوصيات
# ====================================================================


@app.get("/api/media", tags=["Cinema"])
def list_media(
    category: Optional[str] = None,
    q: Optional[str] = None,
    featured: bool = False,
    limit: int = 24,
    offset: int = 0,
):
    limit, offset = page(limit, offset)
    query = svc().table(TABLE_MEDIA).select("*").eq("is_active", True)
    if category:
        query = query.eq("category", category)
    if featured:
        query = query.eq("is_featured", True)
    if q:
        query = query.ilike("title", f"%{q}%")
    res = run(query.order("created_at", desc=True).range(offset, offset + limit - 1))
    return ok(rows(res))


@app.get("/api/media/categories", tags=["Cinema"])
def media_categories():
    res = run(svc().table(TABLE_MEDIA).select("category").eq("is_active", True).limit(1000))
    tally: Dict[str, int] = defaultdict(int)
    for r in rows(res):
        if r.get("category"):
            tally[r["category"]] += 1
    return ok([{"category": k, "count": v} for k, v in sorted(tally.items(), key=lambda x: -x[1])])


@app.get("/api/media/{media_id}", tags=["Cinema"])
def get_media(media_id: str, viewer: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    item = first(run(svc().table(TABLE_MEDIA).select("*").eq("id", media_id).limit(1)))
    if not item:
        raise HTTPException(404, "المحتوى غير موجود.")
    item["likes"] = count_of("media_interactions", "media_id", media_id)
    if viewer:
        mine = rows(
            run(
                svc().table("media_interactions").select("interaction_type")
                .eq("user_id", viewer["id"]).eq("media_id", media_id)
            )
        )
        item["my_interactions"] = [m["interaction_type"] for m in mine]
    return ok(item)


@app.get("/api/media/{media_id}/similar", tags=["Cinema"])
def similar_media(media_id: str, limit: int = 12):
    item = first(run(svc().table(TABLE_MEDIA).select("category").eq("id", media_id).limit(1)))
    if not item:
        raise HTTPException(404, "المحتوى غير موجود.")
    query = svc().table(TABLE_MEDIA).select("*").eq("is_active", True).neq("id", media_id)
    if item.get("category"):
        query = query.eq("category", item["category"])
    return ok(rows(run(query.limit(limit))))


@app.post("/api/media/{media_id}/interaction", tags=["Cinema"])
def media_interaction(
    media_id: str, payload: MediaInteractionIn, user: Dict[str, Any] = Depends(get_current_user)
):
    if payload.interaction_type not in ("like", "save", "hide"):
        raise HTTPException(400, "النوع: like / save / hide")
    try:
        run(
            user_db(user["token"]).table("media_interactions").insert(
                {"user_id": user["id"], "media_id": media_id, "interaction_type": payload.interaction_type}
            )
        )
    except HTTPException as exc:
        if "duplicate" in str(exc.detail).lower():
            return ok({"already": True})
        raise
    return ok({"done": True, "type": payload.interaction_type})


@app.delete("/api/media/{media_id}/interaction", tags=["Cinema"])
def remove_media_interaction(
    media_id: str, interaction_type: str = "like", user: Dict[str, Any] = Depends(get_current_user)
):
    run(
        user_db(user["token"]).table("media_interactions").delete()
        .eq("user_id", user["id"]).eq("media_id", media_id).eq("interaction_type", interaction_type)
    )
    return ok({"removed": True})


@app.post("/api/media/{media_id}/event", tags=["Cinema"])
def media_event(media_id: str, payload: WatchEventIn, user: Dict[str, Any] = Depends(get_current_user)):
    """تسجيل مشاهدة/تخطي/إكمال — يُستخدم للتوصيات وللاستئناف من حيث توقفت."""
    allowed = {"impression", "view", "complete", "skip", "like", "share", "save", "hide", "search"}
    if payload.event_type not in allowed:
        raise HTTPException(400, f"النوع يجب أن يكون أحد: {sorted(allowed)}")
    try:
        run(
            svc().table("recommendation_events").insert(
                {
                    "user_id": user["id"],
                    "media_id": media_id,
                    "event_type": payload.event_type,
                    "watch_seconds": max(0, payload.watch_seconds),
                    "metadata": payload.metadata or {},
                }
            )
        )
    except HTTPException as exc:
        log.warning("recommendation_events insert failed: %s", exc.detail)
    return ok({"logged": True})


@app.get("/api/media/continue/watching", tags=["Cinema"])
def continue_watching(user: Dict[str, Any] = Depends(get_current_user)):
    res = run(
        svc().table("recommendation_events").select("*")
        .eq("user_id", user["id"]).in_("event_type", ["view", "skip"])
        .order("created_at", desc=True).limit(200)
    )
    latest: Dict[str, Dict[str, Any]] = {}
    for e in rows(res):
        mid = e.get("media_id")
        if mid and mid not in latest:
            latest[mid] = e
    ids = list(latest.keys())[:20]
    if not ids:
        return ok([])
    media = rows(run(svc().table(TABLE_MEDIA).select("*").in_("id", ids)))
    for m in media:
        m["last_event"] = latest.get(m["id"])
    return ok(media)


@app.get("/api/recommendations", tags=["Cinema"])
def recommendations(limit: int = 12, user: Dict[str, Any] = Depends(get_current_user)):
    """توصيات بسيطة: أكثر ما يتفاعل معه المستخدم + الأكثر مشاهدة عاماً."""
    limit = max(1, min(limit, 50))
    seen: set = set()
    try:
        ev = rows(
            run(
                svc().table("recommendation_events").select("media_id")
                .eq("user_id", user["id"]).limit(300)
            )
        )
        seen = {e["media_id"] for e in ev if e.get("media_id")}
    except HTTPException:
        pass
    query = svc().table(TABLE_MEDIA).select("*").eq("is_active", True)
    if seen:
        query = query.not_.in_("id", list(seen))
    return ok(rows(run(query.order("created_at", desc=True).limit(limit))))


# ====================================================================
# 15) الألعاب + الإنجازات + الترتيب
# ====================================================================


@app.get("/api/games", tags=["Games"])
def list_games(category: Optional[str] = None, q: Optional[str] = None, limit: int = 24, offset: int = 0):
    limit, offset = page(limit, offset)
    query = svc().table(TABLE_GAMES).select("*").eq("is_active", True)
    if category:
        query = query.eq("category", category)
    if q:
        query = query.ilike("title", f"%{q}%")
    return ok(rows(run(query.order("created_at", desc=True).range(offset, offset + limit - 1))))


@app.get("/api/games/leaderboard", tags=["Games"])
def games_leaderboard(limit: int = 50):
    res = run(svc().table(TABLE_POINTS).select("*").limit(5000))
    tally: Dict[str, int] = defaultdict(int)
    for r in rows(res):
        if r.get("user_id"):
            tally[r["user_id"]] += point_value(r)
    top = sorted(tally.items(), key=lambda x: -x[1])[: max(1, min(limit, 100))]
    pm = profiles_map([u for u, _ in top])
    return ok(
        [
            {"rank": i + 1, "user_id": uid, "points": pts, "profile": pm.get(uid)}
            for i, (uid, pts) in enumerate(top)
        ]
    )


@app.get("/api/games/history", tags=["Games"])
def game_history(limit: int = 30, user: Dict[str, Any] = Depends(get_current_user)):
    limit = max(1, min(limit, 100))
    res = run(
        svc().table(TABLE_GAME_HISTORY).select("*")
        .eq("user_id", user["id"]).order("created_at", desc=True).limit(limit)
    )
    return ok(rows(res))


@app.get("/api/games/{game_id}", tags=["Games"])
def get_game(game_id: str):
    game = first(run(svc().table(TABLE_GAMES).select("*").eq("id", game_id).limit(1)))
    if not game:
        raise HTTPException(404, "اللعبة غير موجودة.")
    game["plays"] = count_of(TABLE_GAME_HISTORY, "game_id", game_id)
    game["achievements"] = rows(
        run(svc().table("game_achievements").select("*").eq("game_id", game_id))
    )
    return ok(game)


@app.post("/api/games/{game_id}/play", tags=["Games"])
def play_game(game_id: str, payload: GamePlayIn, user: Dict[str, Any] = Depends(get_current_user)):
    """تسجيل جلسة لعب. النقاط تُمنح فقط عند إكمال اللعب وبسقف يومي."""
    game = first(run(svc().table(TABLE_GAMES).select("id, title").eq("id", game_id).limit(1)))
    if not game:
        raise HTTPException(404, "اللعبة غير موجودة.")
    body = {
        "user_id": user["id"],
        "game_id": game_id,
        "score": max(0, payload.score),
        "duration_seconds": max(0, payload.duration_seconds),
        "result": payload.result,
    }
    try:
        record = first(run(user_db(user["token"]).table(TABLE_GAME_HISTORY).insert(body)))
    except HTTPException:
        body.pop("score", None)
        body.pop("duration_seconds", None)
        body.pop("result", None)
        record = first(run(user_db(user["token"]).table(TABLE_GAME_HISTORY).insert(body)))
    awarded = 0
    if payload.result == "finished":
        if award_capped(user["id"], POINTS_DAILY_CHALLENGE, "game_play", f"لعب {game.get('title')}", str(uuid.uuid4())):
            awarded = POINTS_DAILY_CHALLENGE
    return ok({"record": record, "points_awarded": awarded})


@app.post("/api/games/achievements/{achievement_id}/claim", tags=["Games"])
def claim_game_achievement(
    achievement_id: str, user: Dict[str, Any] = Depends(get_current_user)
):
    ach = first(
        run(svc().table("game_achievements").select("*").eq("id", achievement_id).limit(1))
    )
    if not ach:
        raise HTTPException(404, "الإنجاز غير موجود.")
    try:
        run(
            user_db(user["token"]).table("user_game_achievements").insert(
                {"user_id": user["id"], "achievement_id": achievement_id}
            )
        )
    except HTTPException as exc:
        if "duplicate" in str(exc.detail).lower():
            raise HTTPException(409, "استلمت هذا الإنجاز من قبل.") from exc
        raise
    reward = int_or_zero(ach.get("points_reward"))
    if reward:
        award_points(user["id"], reward, "achievement", f"إنجاز: {ach.get('title')}", achievement_id)
    return ok({"claimed": True, "points_awarded": reward})


# ====================================================================
# 16) البحث الشامل
# ====================================================================


@app.get("/api/search", tags=["Search"])
def search(q: str, limit: int = 8):
    term = (q or "").strip()
    if len(term) < 2:
        raise HTTPException(400, "اكتب حرفين على الأقل.")
    limit = max(1, min(limit, 20))
    results: Dict[str, Any] = {"query": term}

    try:
        results["users"] = rows(
            run(
                svc().table(TABLE_PROFILES).select("id, username, display_name, avatar_url")
                .or_(f"username.ilike.%{term}%,display_name.ilike.%{term}%").limit(limit)
            )
        )
    except HTTPException:
        results["users"] = []

    try:
        results["posts"] = _decorate_posts(
            rows(
                run(
                    svc().table(TABLE_POSTS).select("*")
                    .ilike(COL_POST_CONTENT, f"%{term}%").order("created_at", desc=True).limit(limit)
                )
            )
        )
    except HTTPException:
        results["posts"] = []

    try:
        results["media"] = rows(
            run(
                svc().table(TABLE_MEDIA).select("*").eq("is_active", True)
                .ilike("title", f"%{term}%").limit(limit)
            )
        )
    except HTTPException:
        results["media"] = []

    try:
        results["games"] = rows(
            run(
                svc().table(TABLE_GAMES).select("*").eq("is_active", True)
                .ilike("title", f"%{term}%").limit(limit)
            )
        )
    except HTTPException:
        results["games"] = []

    try:
        games_tags = rows(
            run(svc().table(TABLE_GAMES).select("category").ilike("category", f"%{term}%").limit(50))
        )
        results["categories"] = sorted({g["category"] for g in games_tags if g.get("category")})
    except HTTPException:
        results["categories"] = []

    results["total"] = sum(
        len(results.get(k) or []) for k in ("users", "posts", "media", "games")
    )
    return ok(results)


# ====================================================================
# 17) Nقاط AW: الرصيد، السجل، المكافأة اليومية، الترتيب
# ====================================================================


@app.get("/api/points/balance", tags=["Points"])
def my_points(user: Dict[str, Any] = Depends(get_current_user)):
    total = points_balance(user["id"])
    return ok({"points": total, "today": points_today(user["id"]), "daily_cap": POINTS_DAILY_CAP, "level": level_for(total)})


@app.get("/api/points/ledger", tags=["Points"])
def points_ledger(limit: int = 30, offset: int = 0, user: Dict[str, Any] = Depends(get_current_user)):
    limit, offset = page(limit, offset)
    res = run(
        svc().table(TABLE_POINTS).select("*")
        .eq("user_id", user["id"]).order("created_at", desc=True)
        .range(offset, offset + limit - 1)
    )
    items = rows(res)
    for i in items:
        i["value"] = point_value(i)
    return ok(items)


@app.post("/api/points/daily", tags=["Points"])
def daily_reward(user: Dict[str, Any] = Depends(get_current_user)):
    """مكافأة تسجيل الدخول اليومية: مرة واحدة كل 24 ساعة."""
    ref = today_key(user["id"], "daily_login")
    since = (now() - timedelta(hours=24)).isoformat()
    try:
        recent = rows(
            run(
                svc().table(TABLE_POINTS).select("id, created_at")
                .eq("user_id", user["id"]).eq("transaction_type", "daily_login")
                .gte("created_at", since).limit(1)
            )
        )
    except HTTPException:
        recent = []
    if recent:
        raise HTTPException(409, "استلمت مكافأة اليوم. ارجع بعد 24 ساعة.")

    if not award_points(user["id"], POINTS_DAILY_LOGIN, "daily_login", "مكافأة الدخول اليومية", ref):
        raise HTTPException(409, "استلمت مكافأة اليوم من قبل.")
    total = points_balance(user["id"])
    return ok({"awarded": POINTS_DAILY_LOGIN, "points": total, "level": level_for(total)})


@app.get("/api/points/leaderboard", tags=["Points"])
def points_leaderboard(limit: int = 100):
    return games_leaderboard(limit)


@app.get("/api/points/level", tags=["Points"])
def my_level(user: Dict[str, Any] = Depends(get_current_user)):
    return ok(level_for(points_balance(user["id"])))


# ====================================================================
# 18) متجر المكافآت (استبدال النقاط)
# ====================================================================


@app.get("/api/rewards", tags=["Rewards"])
def list_rewards():
    res = run(svc().table("rewards_catalog").select("*").eq("is_active", True).order("points_cost"))
    return ok(rows(res))


@app.get("/api/rewards/redemptions", tags=["Rewards"])
def my_redemptions(user: Dict[str, Any] = Depends(get_current_user)):
    res = run(
        svc().table("reward_redemptions").select("*")
        .eq("user_id", user["id"]).order("created_at", desc=True)
    )
    items = rows(res)
    for i in items:
        try:
            i["reward"] = first(run(svc().table("rewards_catalog").select("*").eq("id", i["reward_id"]).limit(1)))
        except HTTPException:
            i["reward"] = None
    return ok(items)


@app.post("/api/rewards/{reward_id}/redeem", tags=["Rewards"])
def redeem_reward(reward_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    """
    استبدال نقاط بمكافأة:
    التحقق من الرصيد، خصم النقاط، ثم تسجيل العملية — بخطوات متسلسلة آمنة.
    """
    reward = first(run(svc().table("rewards_catalog").select("*").eq("id", reward_id).limit(1)))
    if not reward or not reward.get("is_active", True):
        raise HTTPException(404, "المكافأة غير متوفرة.")
    cost = int_or_zero(reward.get("points_cost"))
    balance = points_balance(user["id"])
    if balance < cost:
        raise HTTPException(400, f"نقاطك غير كافية. تحتاج {cost - balance} نقطة إضافية.")

    redemption = first(
        run(
            svc().table("reward_redemptions").insert(
                {"user_id": user["id"], "reward_id": reward_id, "points_spent": cost, "status": "pending"}
            )
        )
    )
    if not redemption:
        raise HTTPException(400, "تعذر تسجيل الاستبدال.")
    award_points(user["id"], -cost, "reward_redeem", f"استبدال: {reward.get('title')}", redemption["id"])
    return ok({"redemption": redemption, "points": points_balance(user["id"])})


# ====================================================================
# 19) الاشتراكات والتوثيق والمدفوعات
# ====================================================================


@app.get("/api/subscriptions/plans", tags=["Subscriptions"])
def subscription_plans():
    try:
        items = rows(run(svc().table("subscription_plans").select("*").eq("is_active", True)))
        if items:
            return ok(items)
    except HTTPException:
        pass
    # خطة افتراضية إذا لم تُضف خطط بعد
    return ok(
        [
            {"plan_code": "verified_monthly", "name": "التوثيق الرسمي", "price": 2.99,
             "currency": "USD", "duration_days": 30, "features": {"badge": "verified"}},
            {"plan_code": "vip_monthly", "name": "AW VIP", "price": 4.99,
             "currency": "USD", "duration_days": 30, "features": {"badge": "vip"}},
        ]
    )


@app.get("/api/subscriptions/me", tags=["Subscriptions"])
def my_subscription(user: Dict[str, Any] = Depends(get_current_user)):
    items: List[Dict[str, Any]] = []
    for table in ("subscriptions", "user_subscriptions"):
        try:
            items += rows(
                run(
                    svc().table(table).select("*")
                    .eq("user_id", user["id"]).order("created_at", desc=True).limit(5)
                )
            )
        except HTTPException:
            continue
    active = [i for i in items if i.get("status") == "active"]
    return ok({"items": items, "active": active})


@app.post("/api/subscriptions", tags=["Subscriptions"])
def request_subscription(payload: SubscribeIn, user: Dict[str, Any] = Depends(get_current_user)):
    """طلب اشتراك — يبقى pending حتى تأكيد الدفع من الخادم."""
    if payload.subscription_type not in ("verified", "vip"):
        raise HTTPException(400, "النوع: verified أو vip")
    price = 2.99 if payload.subscription_type == "verified" else 4.99
    body = {
        "user_id": user["id"],
        "subscription_type": payload.subscription_type,
        "price": price,
        "currency": "USD",
        "status": "pending",
    }
    sub = first(run(svc().table("subscriptions").insert(body)))
    return ok({"subscription": sub, "note": "الطلب مسجل. يُنشّط بعد تأكيد الدفع."})


@app.get("/api/payments/me", tags=["Subscriptions"])
def my_payments(user: Dict[str, Any] = Depends(get_current_user)):
    res = run(
        svc().table("payment_transactions").select("*")
        .eq("user_id", user["id"]).order("created_at", desc=True).limit(50)
    )
    return ok(rows(res))


@app.post("/api/payments/webhook", tags=["Subscriptions"])
def payment_webhook(request: Request, payload: Dict[str, Any]):
    """
    نقطة تأكيد الدفع — تُستدعى من مزوّد الدفع (Stripe/PayPal) وليس من العميل.
    الحماية: سر مشترك في الهيدر x-webhook-secret.
    """
    if not PAYMENT_WEBHOOK_SECRET:
        raise HTTPException(503, "Webhook غير مهيأ.")
    if request.headers.get("x-webhook-secret") != PAYMENT_WEBHOOK_SECRET:
        raise HTTPException(401, "توقيع غير صالح.")

    provider = str(payload.get("provider", "")).lower()
    if provider not in WEBHOOK_ALLOWED_PROVIDERS:
        raise HTTPException(400, "مزوّد غير مدعوم.")
    provider_tx = str(payload.get("provider_transaction_id") or "")
    user_id = payload.get("user_id")
    amount = payload.get("amount")
    status_value = str(payload.get("status", "paid")).lower()
    if not user_id or amount is None:
        raise HTTPException(400, "بيانات ناقصة: user_id و amount مطلوبان.")
    if status_value not in ("paid", "completed"):
        return ok({"ignored": True, "status": status_value})

    tx = {
        "user_id": user_id,
        "provider": provider,
        "provider_transaction_id": provider_tx or None,
        "amount": float(amount),
        "currency": str(payload.get("currency", "USD")),
        "status": "paid",
        "verified_at": iso(),
    }
    try:
        record = first(run(svc().table("payment_transactions").insert(tx)))
    except HTTPException as exc:
        if "duplicate" in str(exc.detail).lower():
            return ok({"duplicate": True})
        raise

    # تفعيل الاشتراك
    sub_type = payload.get("subscription_type")
    days = int(payload.get("days", 30))
    if sub_type in ("verified", "vip"):
        starts = now()
        sub_body = {
            "user_id": user_id,
            "subscription_type": sub_type,
            "price": float(amount),
            "currency": tx["currency"],
            "status": "active",
            "starts_at": starts.isoformat(),
            "ends_at": (starts + timedelta(days=days)).isoformat(),
            "provider": provider,
        }
        try:
            run(svc().table("subscriptions").insert(sub_body))
        except HTTPException as exc:
            log.warning("subscription activation failed: %s", exc.detail)
        try:
            badge = "official_verified" if sub_type == "verified" else "vip_gold"
            run(
                svc().table("user_achievement_badges").insert(
                    {"user_id": user_id, "badge_code": badge, "badge_name": sub_type.capitalize()}
                )
            )
        except HTTPException:
            pass
    return ok({"payment": record})


@app.post("/api/verification/request", tags=["Subscriptions"])
def request_verification(payload: VerifyRequestIn, user: Dict[str, Any] = Depends(get_current_user)):
    body = {
        "user_id": user["id"],
        "request_type": payload.request_type,
        "reason": payload.reason,
        "evidence_url": payload.evidence_url,
        "status": "pending",
    }
    item = first(run(svc().table("verification_requests").insert(body)))
    return ok({"request": item, "note": "طلبك وصل للمراجعة."})


@app.get("/api/verification/requests", tags=["Subscriptions"])
def my_verification_requests(user: Dict[str, Any] = Depends(get_current_user)):
    res = run(
        svc().table("verification_requests").select("*")
        .eq("user_id", user["id"]).order("created_at", desc=True)
    )
    return ok(rows(res))


# ====================================================================
# 20) الدعم الفني + الإبلاغ + الإعلانات
# ====================================================================


@app.post("/api/support/tickets", tags=["Support"])
def create_ticket(payload: TicketIn, user: Dict[str, Any] = Depends(get_current_user)):
    body = {
        "user_id": user["id"],
        "subject": payload.subject.strip(),
        "message": payload.message.strip(),
        "status": "open",
    }
    ticket = first(run(user_db(user["token"]).table("support_tickets").insert(body)))
    if not ticket:
        raise HTTPException(400, "تعذر إنشاء التذكرة.")
    return ok(ticket)


@app.get("/api/support/tickets", tags=["Support"])
def my_tickets(user: Dict[str, Any] = Depends(get_current_user)):
    res = run(
        svc().table("support_tickets").select("*")
        .eq("user_id", user["id"]).order("created_at", desc=True)
    )
    return ok(rows(res))


@app.get("/api/support/tickets/{ticket_id}", tags=["Support"])
def get_ticket(ticket_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    ticket = first(run(svc().table("support_tickets").select("*").eq("id", ticket_id).limit(1)))
    if not ticket:
        raise HTTPException(404, "التذكرة غير موجودة.")
    if ticket.get("user_id") != user["id"] and not is_admin(user["id"]):
        raise HTTPException(403, "ليست لك.")
    return ok(ticket)


@app.post("/api/reports", tags=["Support"])
def report_content(payload: ReportIn, user: Dict[str, Any] = Depends(get_current_user)):
    body = {
        "user_id": user["id"],
        "target_type": payload.target_type,
        "target_id": payload.target_id,
        "reason": payload.reason.strip(),
    }
    try:
        item = first(run(user_db(user["token"]).table(TABLE_REPORTS).insert(body)))
    except HTTPException as exc:
        raise HTTPException(400, f"تعذر إرسال البلاغ: {sb_error(exc)}") from exc
    return ok({"report": item, "note": "البلاغ وصل للمراجعة."})


@app.get("/api/announcements", tags=["Announcements"])
def announcements():
    try:
        res = run(
            svc().table("announcements").select("*")
            .eq("is_active", True).order("created_at", desc=True).limit(30)
        )
        return ok(rows(res))
    except HTTPException:
        return ok([])


# ====================================================================
# 21) الإعدادات: إشعارات + أجهزة
# ====================================================================


@app.get("/api/settings/notifications", tags=["Settings"])
def get_notification_settings(user: Dict[str, Any] = Depends(get_current_user)):
    res = run(svc().table("user_notification_settings").select("*").eq("user_id", user["id"]).limit(1))
    item = first(res)
    if not item:
        defaults = {
            "user_id": user["id"],
            "likes_enabled": True,
            "comments_enabled": True,
            "follows_enabled": True,
            "messages_enabled": True,
            "system_enabled": True,
        }
        try:
            item = first(run(svc().table("user_notification_settings").insert(defaults)))
        except HTTPException:
            item = defaults
    return ok(item)


@app.put("/api/settings/notifications", tags=["Settings"])
def update_notification_settings(
    payload: NotificationSettingsIn, user: Dict[str, Any] = Depends(get_current_user)
):
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(400, "لا تغييرات.")
    updates["updated_at"] = iso()
    res = run(svc().table("user_notification_settings").update(updates).eq("user_id", user["id"]))
    if not rows(res):
        updates["user_id"] = user["id"]
        res = run(svc().table("user_notification_settings").insert(updates))
    return ok(first(res))


@app.get("/api/settings/devices", tags=["Settings"])
def my_devices(user: Dict[str, Any] = Depends(get_current_user)):
    res = run(
        svc().table("user_devices").select("*")
        .eq("user_id", user["id"]).order("last_seen_at", desc=True)
    )
    return ok(rows(res))


@app.post("/api/settings/devices", tags=["Settings"])
def register_device(
    device_name: str = Form(default=""),
    device_type: str = Form(default="phone"),
    user: Dict[str, Any] = Depends(get_current_user),
):
    body = {"user_id": user["id"], "device_name": device_name or "جهاز", "device_type": device_type, "last_seen_at": iso()}
    item = first(run(svc().table("user_devices").insert(body)))
    return ok(item)


@app.delete("/api/settings/devices/{device_id}", tags=["Settings"])
def revoke_device(device_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    run(
        svc().table("user_devices").update({"revoked_at": iso()})
        .eq("id", device_id).eq("user_id", user["id"])
    )
    return ok({"revoked": True})


# ====================================================================
# 22) لوحة الإدارة (admin)
# ====================================================================


@app.get("/api/admin/stats", tags=["Admin"])
def admin_stats(admin: Dict[str, Any] = Depends(get_current_admin)):
    def total(table: str) -> int:
        try:
            res = run(svc().table(table).select("id", count="exact").limit(1))
            return int(getattr(res, "count", 0) or 0)
        except HTTPException:
            return 0

    return ok(
        {
            "users": total(TABLE_PROFILES),
            "posts": total(TABLE_POSTS),
            "stories": total(TABLE_STORIES),
            "messages": total(TABLE_MESSAGES),
            "games": total(TABLE_GAMES),
            "media": total(TABLE_MEDIA),
            "tickets_open": len(
                rows(run(svc().table("support_tickets").select("id").eq("status", "open").limit(500)))
            ),
            "verifications_pending": len(
                rows(run(svc().table("verification_requests").select("id").eq("status", "pending").limit(500)))
            ),
            "errors_24h": len(
                rows(
                    run(
                        svc().table("error_logs").select("id")
                        .gte("created_at", (now() - timedelta(hours=24)).isoformat()).limit(500)
                    )
                )
            ),
            "time": iso(),
        }
    )


@app.get("/api/admin/users", tags=["Admin"])
def admin_users(q: Optional[str] = None, limit: int = 30, offset: int = 0, user: Dict[str, Any] = Depends(get_current_admin)):
    limit, offset = page(limit, offset)
    query = svc().table(TABLE_PROFILES).select("*").order("created_at", desc=True)
    if q:
        query = query.or_(f"username.ilike.%{q}%,display_name.ilike.%{q}%")
    items = rows(run(query.range(offset, offset + limit - 1)))
    for i in items:
        i["points"] = points_balance(i["id"])
    return ok(items)


@app.patch("/api/admin/users/{user_id}", tags=["Admin"])
def admin_patch_user(
    user_id: str, payload: AdminUserPatchIn, admin: Dict[str, Any] = Depends(get_current_admin)
):
    if user_id == OWNER_USER_ID and admin["id"] != OWNER_USER_ID:
        raise HTTPException(403, "ما تقدر تعدّل حساب المالك.")
    updates: Dict[str, Any] = {}
    if payload.account_status:
        if payload.account_status not in ("active", "suspended", "banned", "deleted"):
            raise HTTPException(400, "الحالة: active/suspended/banned/deleted")
        updates["account_status"] = payload.account_status
        updates["updated_at"] = iso()
    if updates:
        run(svc().table(TABLE_PROFILES).update(updates).eq("id", user_id))
    if payload.ban is not None:
        try:
            svc().auth.admin.update_user_by_id(
                user_id, {"ban_duration": "876000h" if payload.ban else "none"}
            )
        except Exception as exc:  # noqa: BLE001
            log.warning("ban update failed: %s", exc)
    return ok({"updated": updates, "banned": payload.ban})


@app.get("/api/admin/error-logs", tags=["Admin"])
def admin_error_logs(limit: int = 50, admin: Dict[str, Any] = Depends(get_current_admin)):
    res = run(svc().table("error_logs").select("*").order("created_at", desc=True).limit(min(limit, 200)))
    return ok(rows(res))


@app.get("/api/admin/tickets", tags=["Admin"])
def admin_tickets(status: Optional[str] = None, limit: int = 50, admin: Dict[str, Any] = Depends(get_current_admin)):
    query = svc().table("support_tickets").select("*").order("created_at", desc=True)
    if status:
        query = query.eq("status", status)
    return ok(rows(run(query.limit(min(limit, 200)))))


@app.patch("/api/admin/tickets/{ticket_id}", tags=["Admin"])
def admin_reply_ticket(
    ticket_id: str, payload: TicketReplyIn, admin: Dict[str, Any] = Depends(get_current_admin)
):
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if "status" in updates and updates["status"] not in ("open", "in_progress", "resolved", "closed"):
        raise HTTPException(400, "حالة غير صحيحة.")
    updates["updated_at"] = iso()
    return ok(first(run(svc().table("support_tickets").update(updates).eq("id", ticket_id))))


@app.get("/api/admin/verifications", tags=["Admin"])
def admin_verifications(status: str = "pending", admin: Dict[str, Any] = Depends(get_current_admin)):
    res = run(
        svc().table("verification_requests").select("*")
        .eq("status", status).order("created_at", desc=True).limit(200)
    )
    items = rows(res)
    pm = profiles_map([i["user_id"] for i in items])
    return ok([{**i, "profile": pm.get(i["user_id"])} for i in items])


@app.post("/api/admin/verifications/{request_id}/approve", tags=["Admin"])
def approve_verification(request_id: str, admin: Dict[str, Any] = Depends(get_current_admin)):
    item = first(run(svc().table("verification_requests").select("*").eq("id", request_id).limit(1)))
    if not item:
        raise HTTPException(404, "الطلب غير موجود.")
    run(
        svc().table("verification_requests").update(
            {"status": "approved", "reviewed_by": admin["id"], "reviewed_at": iso()}
        ).eq("id", request_id)
    )
    try:
        run(
            svc().table("user_achievement_badges").insert(
                {"user_id": item["user_id"], "badge_code": "official_verified", "badge_name": "Official"}
            )
        )
    except HTTPException:
        pass
    return ok({"approved": True})


@app.post("/api/admin/verifications/{request_id}/reject", tags=["Admin"])
def reject_verification(request_id: str, admin: Dict[str, Any] = Depends(get_current_admin)):
    run(
        svc().table("verification_requests").update(
            {"status": "rejected", "reviewed_by": admin["id"], "reviewed_at": iso()}
        ).eq("id", request_id)
    )
    return ok({"rejected": True})


@app.post("/api/admin/announcements", tags=["Admin"])
def create_announcement(payload: AnnouncementIn, admin: Dict[str, Any] = Depends(get_current_admin)):
    body = payload.model_dump()
    body["created_by"] = admin["id"]
    return ok(first(run(svc().table("announcements").insert(body))))


@app.delete("/api/admin/announcements/{announcement_id}", tags=["Admin"])
def delete_announcement(announcement_id: str, admin: Dict[str, Any] = Depends(get_current_admin)):
    run(svc().table("announcements").delete().eq("id", announcement_id))
    return ok({"deleted": True})


@app.get("/api/admin/feature-flags", tags=["Admin"])
def admin_feature_flags(admin: Dict[str, Any] = Depends(get_current_admin)):
    return ok(rows(run(svc().table("platform_feature_flags").select("*"))))


@app.post("/api/admin/feature-flags", tags=["Admin"])
def set_feature_flag(payload: FeatureFlagIn, admin: Dict[str, Any] = Depends(get_current_admin)):
    body = payload.model_dump()
    body["updated_by"] = admin["id"]
    body["updated_at"] = iso()
    return ok(
        first(run(svc().table("platform_feature_flags").upsert(body, on_conflict="feature_key")))
    )


@app.post("/api/admin/maintenance", tags=["Admin"])
def set_maintenance(payload: MaintenanceIn, admin: Dict[str, Any] = Depends(get_current_admin)):
    body = {
        "started_by": admin["id"],
        "reason": payload.reason,
        "is_active": payload.is_active,
        "started_at": iso(),
    }
    if not payload.is_active:
        body["ended_by"] = admin["id"]
        body["ended_at"] = iso()
    return ok(first(run(svc().table("maintenance_events").insert(body))))


@app.get("/api/admin/maintenance", tags=["Admin"])
def maintenance_state():
    try:
        item = first(
            run(
                svc().table("maintenance_events").select("*")
                .eq("is_active", True).order("started_at", desc=True).limit(1)
            )
        )
        return ok({"maintenance": bool(item), "event": item})
    except HTTPException:
        return ok({"maintenance": False, "event": None})


@app.post("/api/admin/games", tags=["Admin"])
def create_game(payload: GameIn, admin: Dict[str, Any] = Depends(get_current_admin)):
    return ok(first(run(svc().table(TABLE_GAMES).insert(payload.model_dump()))))


@app.patch("/api/admin/games/{game_id}", tags=["Admin"])
def update_game(game_id: str, payload: GameIn, admin: Dict[str, Any] = Depends(get_current_admin)):
    return ok(first(run(svc().table(TABLE_GAMES).update(payload.model_dump()).eq("id", game_id))))


@app.delete("/api/admin/games/{game_id}", tags=["Admin"])
def delete_game(game_id: str, admin: Dict[str, Any] = Depends(get_current_admin)):
    run(svc().table(TABLE_GAMES).update({"is_active": False}).eq("id", game_id))
    return ok({"disabled": True})


@app.post("/api/admin/points/grant", tags=["Admin"])
def admin_grant_points(payload: GrantPointsIn, admin: Dict[str, Any] = Depends(get_current_admin)):
    added = award_points(
        payload.user_id, payload.amount, "admin_grant", payload.reason, str(uuid.uuid4())
    )
    return ok({"granted": added, "amount": payload.amount, "points": points_balance(payload.user_id)})


@app.get("/api/admin/media-sources", tags=["Admin"])
def admin_media_sources(admin: Dict[str, Any] = Depends(get_current_admin)):
    return ok(rows(run(svc().table("media_sources").select("*"))))


@app.post("/api/admin/media-sources/{source_id}/sync", tags=["Admin"])
def start_sync(source_id: str, admin: Dict[str, Any] = Depends(get_current_admin)):
    """تسجيل عملية مزامنة (المزامنة الفعلية عبر عامل خارجي)."""
    run_id = first(
        run(
            svc().table("content_sync_runs").insert(
                {"source_id": source_id, "status": "pending", "started_at": iso()}
            )
        )
    )
    return ok({"run": run_id, "note": "سُجّلت المزامنة. شغّل العامل الخارجي لتنفيذها."})


# ====================================================================
# 23) تشغيل مباشر
# ====================================================================

if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("app:app", host="0.0.0.0", port=port, reload=False)

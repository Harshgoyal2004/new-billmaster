import uuid
import bcrypt
import httpx
from fastapi import APIRouter, HTTPException, Request, Response, Depends
from datetime import datetime, timezone, timedelta
from database import db
from models import UserRoleUpdate, UserCreate, UserLogin


# ─── Password Helpers ─────────────────────────────────────────────────────────
def _hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))

router = APIRouter(prefix="/auth", tags=["auth"])


# ─── Dependency: Get Current User ────────────────────────────────────────────
async def get_current_user(request: Request) -> dict:
    session_token = request.cookies.get("session_token")
    if not session_token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            session_token = auth_header[7:]
    if not session_token:
        raise HTTPException(status_code=401, detail="Not authenticated")

    session = await db.user_sessions.find_one({"session_token": session_token}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=401, detail="Invalid session")

    expires_at = session.get("expires_at")
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    if expires_at and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at and expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Session expired")

    user = await db.users.find_one({"user_id": session["user_id"]}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    return user


def require_roles(*roles):
    async def _check(user: dict = Depends(get_current_user)):
        if user["role"] not in roles:
            raise HTTPException(status_code=403, detail=f"Access denied. Required: {roles}")
        return user
    return _check


# ─── Routes ──────────────────────────────────────────────────────────────────
@router.post("/login")
async def email_password_login(payload: UserLogin, response: Response):
    """Email + password login. Returns same session_token format as Google OAuth."""
    email = payload.email.lower().strip()
    user = await db.users.find_one({"email": email}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=400, detail="Invalid email or password")
    if not user.get("password_hash"):
        raise HTTPException(status_code=400, detail="This account uses Google sign-in. Please use the Google button.")
    if not user.get("is_active", True):
        raise HTTPException(status_code=403, detail="Account is deactivated. Contact your administrator.")
    if not _verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=400, detail="Invalid email or password")

    session_token = str(uuid.uuid4())
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)
    await db.user_sessions.insert_one({
        "user_id": user["user_id"],
        "session_token": session_token,
        "expires_at": expires_at.isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    })

    clean_user = {k: v for k, v in user.items() if k not in ("_id", "password_hash")}
    return {"user": clean_user, "session_token": session_token}


@router.get("/session")
async def process_session(session_id: str, response: Response):
    """Exchange Emergent session_id for persistent session token. Called from frontend AuthCallback."""
    async with httpx.AsyncClient() as client:
        res = await client.get(
            "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
            headers={"X-Session-ID": session_id},
        )
    if res.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid OAuth session")

    data = res.json()
    email = data.get("email")
    if not email:
        raise HTTPException(status_code=400, detail="No email in session data")

    # Find or create user
    user = await db.users.find_one({"email": email}, {"_id": 0})
    if not user:
        # Check if this is the very first user – make them SUPER_ADMIN
        count = await db.users.count_documents({})
        role = "SUPER_ADMIN" if count == 0 else "BROKER"
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        user = {
            "user_id": user_id,
            "email": email,
            "name": data.get("name", email),
            "picture": data.get("picture", ""),
            "role": role,
            "is_active": True,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.users.insert_one({**user})
    else:
        # Update name/picture if changed
        await db.users.update_one(
            {"email": email},
            {"$set": {"name": data.get("name", user["name"]), "picture": data.get("picture", "")}},
        )
        user = await db.users.find_one({"email": email}, {"_id": 0})

    if not user.get("is_active", True):
        raise HTTPException(status_code=403, detail="Account is deactivated")

    session_token = data.get("session_token", str(uuid.uuid4()))
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)

    await db.user_sessions.insert_one({
        "user_id": user["user_id"],
        "session_token": session_token,
        "expires_at": expires_at.isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    })

    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        secure=True,
        samesite="none",
        path="/",
        max_age=7 * 24 * 3600,
    )

    clean_user = {k: v for k, v in user.items() if k != "_id"}
    return {"user": clean_user, "session_token": session_token}


@router.get("/me")
async def get_me(user: dict = Depends(get_current_user)):
    return {k: v for k, v in user.items() if k != "_id"}


@router.post("/logout")
async def logout(request: Request, response: Response):
    session_token = request.cookies.get("session_token")
    if session_token:
        await db.user_sessions.delete_one({"session_token": session_token})
    response.delete_cookie("session_token", path="/", samesite="none", secure=True)
    return {"message": "Logged out"}


@router.get("/users")
async def list_users(user: dict = Depends(require_roles("SUPER_ADMIN", "ADMIN"))):
    users = await db.users.find({}, {"_id": 0, "password_hash": 0}).to_list(None)
    return users


@router.patch("/users/{user_id}/role")
async def update_user_role(
    user_id: str,
    payload: UserRoleUpdate,
    current_user: dict = Depends(require_roles("SUPER_ADMIN")),
):
    result = await db.users.update_one({"user_id": user_id}, {"$set": {"role": payload.role.value}})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    updated = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    return updated


@router.patch("/users/{user_id}/active")
async def toggle_user_active(
    user_id: str,
    current_user: dict = Depends(require_roles("SUPER_ADMIN")),
):
    user = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    new_state = not user.get("is_active", True)
    await db.users.update_one({"user_id": user_id}, {"$set": {"is_active": new_state}})
    return {"user_id": user_id, "is_active": new_state}


@router.post("/users", status_code=201)
async def create_user(
    payload: UserCreate,
    current_user: dict = Depends(require_roles("SUPER_ADMIN")),
):
    """Pre-register a user. If password provided, they can login with email+password."""
    email = payload.email.lower().strip()
    existing = await db.users.find_one({"email": email}, {"_id": 0})
    if existing:
        raise HTTPException(status_code=400, detail="A user with this email already exists")

    user_id = f"user_{uuid.uuid4().hex[:12]}"
    user_doc = {
        "user_id": user_id,
        "email": email,
        "name": payload.name or email,
        "picture": "",
        "role": payload.role.value,
        "is_active": True,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    if payload.password:
        if len(payload.password) < 6:
            raise HTTPException(status_code=400, detail="Password must be at least 6 characters")
        user_doc["password_hash"] = _hash_password(payload.password)

    await db.users.insert_one({**user_doc})
    return {k: v for k, v in user_doc.items() if k not in ("_id", "password_hash")}


@router.patch("/users/{user_id}/password")
async def set_user_password(
    user_id: str,
    payload: dict,
    current_user: dict = Depends(require_roles("SUPER_ADMIN")),
):
    """Super Admin sets or resets a user's password."""
    password = payload.get("password", "")
    if not password or len(password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters")
    hashed = _hash_password(password)
    result = await db.users.update_one({"user_id": user_id}, {"$set": {"password_hash": hashed}})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    return {"user_id": user_id, "password_set": True}


@router.delete("/users/{user_id}")
async def delete_user(
    user_id: str,
    current_user: dict = Depends(require_roles("SUPER_ADMIN")),
):
    if current_user["user_id"] == user_id:
        raise HTTPException(status_code=400, detail="You cannot delete your own account")
    result = await db.users.delete_one({"user_id": user_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    return {"user_id": user_id, "deleted": True}


@router.patch("/users/{user_id}/linked-parties")
async def update_linked_parties(
    user_id: str,
    payload: dict,
    current_user: dict = Depends(require_roles("SUPER_ADMIN", "ADMIN")),
):
    """Admin/SuperAdmin assigns which parties a Broker user can access."""
    party_ids = payload.get("party_ids", [])
    result = await db.users.update_one(
        {"user_id": user_id},
        {"$set": {"linked_party_ids": party_ids}},
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    return {"user_id": user_id, "linked_party_ids": party_ids}

import json
import urllib.request

from ..auth import Principal
from ..config import Settings
from ..models import ProfileUpdate
from ..timeutil import now_ts

PROFILE_FIELDS = (
    "email",
    "emailOptIn",
    "skills",
    "targetRoles",
    "locations",
    "needsVisaSponsorship",
    "resumeText",
)


def _public_user(user: dict, principal: Principal) -> dict:
    result = {"userId": user["userId"], "role": principal.role}
    result.setdefault("email", principal.email)
    for field in PROFILE_FIELDS:
        if field in user:
            result[field] = user[field]
    for field in ("emailOptIn", "skills", "targetRoles", "locations", "resumeText"):
        if field not in result:
            result[field] = True if field == "emailOptIn" else []
    result.setdefault("needsVisaSponsorship", False)
    result["resumeText"] = result.get("resumeText") or ""
    for field in ("createdAt", "updatedAt"):
        if field in user:
            result[field] = user[field]
    return result


def get_me(store, principal: Principal) -> dict:
    user = store.get_user(principal.user_id)
    if user is None:
        now = now_ts()
        user = {
            "userId": principal.user_id,
            "email": principal.email,
            "emailOptIn": True,
            "skills": [],
            "targetRoles": [],
            "locations": [],
            "needsVisaSponsorship": False,
            "resumeText": "",
            "createdAt": now,
            "updatedAt": now,
        }
        store.put_user(principal.user_id, user)
    return _public_user(user, principal)


def update_profile(store, principal: Principal, patch: ProfileUpdate) -> dict:
    get_me(store, principal)
    user = store.get_user(principal.user_id) or {"userId": principal.user_id}
    updates = patch.model_dump(exclude_unset=True)
    allowed = {"emailOptIn", "skills", "targetRoles", "locations", "needsVisaSponsorship", "resumeText"}
    for key, value in updates.items():
        if key in allowed and value is not None:
            user[key] = value
    user["updatedAt"] = now_ts()
    store.put_user(principal.user_id, user)
    return _public_user(user, principal)


def delete_account(store, principal: Principal, settings: Settings) -> dict:
    user_id = principal.user_id
    store.delete_user_applications(user_id)
    store.delete_user_saved_searches(user_id)
    store.delete_user_agent_runs(user_id)
    store.delete_user_outbox(user_id)
    store.delete_user(user_id)
    if settings.supabase_url and settings.supabase_service_key:
        url = f"{settings.supabase_url.rstrip('/')}/auth/v1/admin/users/{user_id}"
        request = urllib.request.Request(
            url,
            method="DELETE",
            headers={
                "apikey": settings.supabase_service_key,
                "Authorization": f"Bearer {settings.supabase_service_key}",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=5):
                pass
        except Exception:
            pass
    return {"deleted": True, "userId": user_id}


def profile_for_agent(store, user_id: str) -> dict:
    user = store.get_user(user_id) or {}
    return {
        "skills": user.get("skills") or [],
        "targetRoles": user.get("targetRoles") or [],
        "locations": user.get("locations") or [],
        "needsVisaSponsorship": bool(user.get("needsVisaSponsorship")),
        "resumeText": user.get("resumeText") or "",
        "emailOptIn": bool(user.get("emailOptIn", True)),
    }


def json_or_error(data) -> str:
    return json.dumps(data, default=str)

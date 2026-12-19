from ..cursor import paginate
from ..errors import ApiError
from ..ids import new_id
from ..models import SavedSearchCreate, SavedSearchUpdate
from ..timeutil import compute_next_run, now_ts


def create_saved_search(
    store, user_id: str, body: SavedSearchCreate, now: int | None = None
) -> dict:
    now = now or now_ts()
    search_id = new_id()
    item: dict = {
        "name": body.name,
        "filters": body.filters.model_dump(),
        "frequency": body.frequency,
        "enabled": body.enabled,
        "createdAt": now,
        "updatedAt": now,
    }
    if body.enabled:
        item["nextRunAt"] = compute_next_run(body.frequency, now)
    store.put_saved_search(user_id, search_id, item)
    return {**item, "userId": user_id, "searchId": search_id}


def list_saved_searches(
    store,
    user_id: str,
    limit: int = 20,
    next_token: str | None = None,
    secret: str = "dev",
) -> dict:
    items = store.list_saved_searches(user_id)
    items.sort(key=lambda i: int(i.get("createdAt") or 0), reverse=True)
    page, next_value = paginate(items, limit, next_token, secret)
    return {"items": page, "nextToken": next_value}


def update_saved_search(
    store, user_id: str, search_id: str, body: SavedSearchUpdate, now: int | None = None
) -> dict:
    existing = store.get_saved_search(user_id, search_id)
    if not existing:
        raise ApiError(404, "Saved search not found")
    now = now or now_ts()
    was_enabled = bool(existing.get("enabled"))
    item = dict(existing)
    frequency_changed = False
    if body.name is not None:
        item["name"] = body.name
    if body.filters is not None:
        item["filters"] = body.filters.model_dump()
    if body.frequency is not None:
        item["frequency"] = body.frequency
        frequency_changed = True
    if body.enabled is not None:
        item["enabled"] = body.enabled
    if not item.get("enabled"):
        item.pop("nextRunAt", None)
    elif frequency_changed or not was_enabled or "nextRunAt" not in item:
        item["nextRunAt"] = compute_next_run(item["frequency"], now)
    item["updatedAt"] = now
    store.put_saved_search(user_id, search_id, item)
    return item


def delete_saved_search(store, user_id: str, search_id: str) -> dict:
    existing = store.get_saved_search(user_id, search_id)
    if not existing:
        raise ApiError(404, "Saved search not found")
    store.delete_saved_search(user_id, search_id)
    return {"deleted": True, "searchId": search_id}


def list_saved_searches_for_agent(store, user_id: str) -> list[dict]:
    items = store.list_saved_searches(user_id)
    items.sort(key=lambda i: int(i.get("createdAt") or 0), reverse=True)
    return items[:20]

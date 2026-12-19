from datetime import datetime, timedelta, timezone

SGT = timezone(timedelta(hours=8))


def now_ts() -> int:
    return int(datetime.now(tz=timezone.utc).timestamp())


def day_string(epoch: int) -> str:
    return datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y-%m-%d")


def sgt_date(epoch: int | None = None) -> str:
    if epoch is None:
        return datetime.now(tz=SGT).strftime("%Y-%m-%d")
    return datetime.fromtimestamp(epoch, tz=SGT).strftime("%Y-%m-%d")


def iso_utc(epoch: int) -> str:
    return datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def iso_sgt(epoch: int) -> str:
    return datetime.fromtimestamp(epoch, tz=SGT).isoformat()


def compute_next_run(frequency: str, now: int) -> int:
    local = datetime.fromtimestamp(now, tz=SGT)
    candidate = local.replace(hour=8, minute=0, second=0, microsecond=0)
    if frequency == "weekly":
        days_ahead = (0 - candidate.weekday()) % 7
        candidate = candidate + timedelta(days=days_ahead)
        if candidate.timestamp() <= now:
            candidate = candidate + timedelta(days=7)
    else:
        if candidate.timestamp() <= now:
            candidate = candidate + timedelta(days=1)
    return int(candidate.timestamp())

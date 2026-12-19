from ..config import get_settings
from .dynamo import DynamoStore
from .memory import MemoryStore

_memory_store: MemoryStore | None = None
_dynamo_store: DynamoStore | None = None


def get_store():
    global _memory_store, _dynamo_store
    settings = get_settings()
    if settings.store_mode != "dynamodb":
        if _memory_store is None:
            _memory_store = MemoryStore()
        return _memory_store
    if _dynamo_store is None:
        _dynamo_store = DynamoStore(settings)
    return _dynamo_store


def reset_store() -> None:
    global _memory_store, _dynamo_store
    _memory_store = None
    _dynamo_store = None

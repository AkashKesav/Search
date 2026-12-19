from .config import get_settings
from .logging_utils import get_logger, log_event
from .services import agent as agent_service
from .services import indexer, tasks
from .store import get_store

logger = get_logger("job_search.worker")


def handler(event, context=None):
    settings = get_settings()
    store = get_store()
    if not isinstance(event, dict):
        raise ValueError("Unsupported worker event")
    if "task" in event:
        result = tasks.run_task(event["task"], store=store, settings=settings)
        kind = "task"
    elif event.get("Records"):
        result = indexer.handle_stream_event(event, store=store)
        kind = "stream"
    elif event.get("runId") and event.get("userId"):
        result = agent_service.execute_run(
            event["userId"], event["runId"], store=store, settings=settings
        )
        kind = "agent_run"
    else:
        raise ValueError("Unknown worker event")
    log_event(
        logger,
        "worker_task",
        kind=kind,
        task=event.get("task"),
        result=result if isinstance(result, dict) else None,
    )
    return result

import json
import logging
import time

METRIC_NAMESPACE = "JobSearch"
METRIC_ENVIRONMENT = "prod"


def get_logger(name: str = "job_search") -> logging.Logger:
    root = logging.getLogger("job_search")
    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        root.addHandler(handler)
        root.setLevel(logging.INFO)
    return logging.getLogger(name)


def log_event(logger: logging.Logger, event: str, **fields) -> None:
    payload: dict = {"event": event}
    for key, value in fields.items():
        if value is not None:
            payload[key] = value
    logger.info(json.dumps(payload, default=str))


def emit_metric(name: str, value: float = 1, unit: str = "Count") -> None:
    payload = {
        "_aws": {
            "Timestamp": int(time.time() * 1000),
            "CloudWatchMetrics": [
                {
                    "Namespace": METRIC_NAMESPACE,
                    "Dimensions": [["Environment"]],
                    "Metrics": [{"Name": name, "Unit": unit}],
                }
            ],
        },
        "Environment": METRIC_ENVIRONMENT,
        name: value,
    }
    get_logger().info(json.dumps(payload, default=str))

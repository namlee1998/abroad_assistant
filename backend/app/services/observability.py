import logging
from contextlib import contextmanager
from time import perf_counter
from uuid import uuid4

from app.services.metrics import metrics


logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("aboard")


@contextmanager
def span(name: str, **attrs):
    trace_id = attrs.pop("trace_id", str(uuid4()))
    start = perf_counter()
    logger.info({"event": "span_start", "span": name, "trace_id": trace_id, **attrs})
    try:
        yield trace_id
        status = "ok"
    except Exception as exc:
        status = "error"
        attrs["error"] = str(exc)
        raise
    finally:
        latency_ms = round((perf_counter() - start) * 1000, 2)
        payload = {"span": name, "trace_id": trace_id, "status": status, "latency_ms": latency_ms, **attrs}
        logger.info({"event": "span_end", **payload})
        metrics.record("span", payload)

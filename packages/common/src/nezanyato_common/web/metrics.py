from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator

EXCLUDED_HANDLERS = ["/metrics", "/healthz", "/readyz"]


def setup_metrics(app: FastAPI, *, enabled: bool = True) -> None:
    if not enabled:
        return
    Instrumentator(
        should_group_status_codes=False,
        should_ignore_untemplated=True,
        excluded_handlers=EXCLUDED_HANDLERS,
    ).instrument(app).expose(
        app,
        endpoint="/metrics",
        include_in_schema=False,
    )

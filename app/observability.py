import json, logging, os, time, uuid
from fastapi import Request

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(message)s")
logger = logging.getLogger("streamflix")

def event(level="INFO", **fields):
    payload = {"timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "level": level, "service": "streamflix-api", **fields}
    getattr(logger, level.lower(), logger.info)(json.dumps(payload, ensure_ascii=False, default=str))

async def request_observer(request: Request, call_next):
    rid = request.headers.get("x-request-id") or str(uuid.uuid4())
    request.state.request_id = rid
    start = time.perf_counter()
    event(operation="request.start", request_id=rid, method=request.method, path=request.url.path)
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        return response
    except Exception as exc:
        event("ERROR", operation="request.exception", request_id=rid, exception=type(exc).__name__)
        raise
    finally:
        event(operation="request.finish", request_id=rid, method=request.method, path=request.url.path,
              status=getattr(locals().get("response"), "status_code", 500), duration_ms=round((time.perf_counter()-start)*1000, 2))

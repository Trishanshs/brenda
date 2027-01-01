"""
Brenda Tier 2 FastAPI Entrypoint.
Mounts all scoped routers and enforces localhost-only CORS.
"""
from __future__ import annotations

import os
import sys

if len(sys.argv) >= 2 and sys.argv[1] == "--pdf-worker":
    from core.pdf_worker import worker_main
    raise SystemExit(worker_main())

import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

for _k in ("NO_PROXY", "no_proxy"):
    _cur = os.environ.get(_k, "")
    _parts = [p.strip() for p in _cur.split(",") if p.strip()]
    for _h in ("127.0.0.1", "localhost"):
        if _h not in _parts:
            _parts.append(_h)
    os.environ[_k] = ",".join(_parts)

from contextlib import asynccontextmanager
import threading
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from api.aura import router as aura_router
from api.chat import router as chat_router
from api.dag import router as dag_router
from api.draft import router as draft_router
from api.keys import router as keys_router
from api.ledger import router as ledger_router
from api.mcp import router as mcp_router
from api.rag import router as rag_router
from api.security_routes import router as security_router
from api.settings import router as settings_router
from api.site_architect import router as site_architect_router
from api.sovereign import router as sovereign_router
from api.sovereign_docs import router as sovereign_docs_router
from api.system import router as system_router
from api.tunnel import router as tunnel_router
from image_service.api import router as image_router


def _git_commit() -> str:
    try:
        import subprocess
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=os.path.dirname(os.path.dirname(__file__)),
            text=True,
            timeout=2,
        ).strip()
    except Exception:
        return "unknown"


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        from api.dag import run_due_cron_workflows
        from core.dag_executor import mark_interrupted_runs
        from core.secret_store import migrate_plaintext_secrets
        from runtime import _RUNTIME, get_runtime

        try:
            rt = get_runtime()
            mark_interrupted_runs(rt.db)
            migrate_plaintext_secrets(rt.db)
        except Exception:
            pass

        def _loop() -> None:
            while True:
                time.sleep(5)
                try:
                    run_due_cron_workflows(get_runtime())
                except Exception:
                    pass

        threading.Thread(target=_loop, daemon=True, name="dag-cron-scheduler").start()
        yield
        from core.pdf_worker import shutdown_pdf_worker
        shutdown_pdf_worker()
        if _RUNTIME is not None:
            if _RUNTIME.reasoner_manager is not None:
                _RUNTIME.reasoner_manager.unload()
            from core.model_manager import stop_tier1_server
            stop_tier1_server()

    app = FastAPI(title="Brenda Sovereign Backend", version="1.0.1", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1",
            "http://localhost",
            "http://127.0.0.1:18765",
            "http://localhost:18765",
            "tauri://localhost",
            "https://tauri.localhost",
        ],
        allow_origin_regex=r"^https?://(127\.0\.0\.1|localhost)(:\d+)?$",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "app": "brenda", "architecture": "3-tier", "commit": _git_commit()}

    app.include_router(chat_router)
    app.include_router(aura_router)
    app.include_router(rag_router)
    app.include_router(draft_router)
    app.include_router(ledger_router)
    app.include_router(sovereign_router)
    app.include_router(sovereign_docs_router)
    app.include_router(system_router)
    app.include_router(dag_router)
    app.include_router(site_architect_router)
    app.include_router(mcp_router)
    app.include_router(security_router)
    app.include_router(settings_router)
    app.include_router(keys_router)
    app.include_router(tunnel_router)
    app.include_router(image_router)

    @app.middleware("http")
    async def enforce_tunnel_api_key(request: Request, call_next):
        """Require a valid brenda_* key for /api/* calls arriving via a public tunnel."""
        if request.method != "OPTIONS" and request.url.path.startswith("/api/") and request.url.path != "/api/keys/verify":
            host = (request.headers.get("host") or "").split(":")[0].lower()
            has_proxy_headers = any(
                request.headers.get(h) for h in ("cf-connecting-ip", "x-forwarded-for", "x-real-ip")
            )
            is_local = host in ("127.0.0.1", "localhost", "testserver", "") and not has_proxy_headers
            if not is_local:
                token = request.headers.get("x-api-key") or request.cookies.get("brenda_api_key")
                if not token:
                    return JSONResponse(status_code=401, content={"detail": "X-API-Key required for public tunnel access"})
                from runtime import get_runtime
                if not get_runtime().db.validate_api_key(token):
                    return JSONResponse(status_code=401, content={"detail": "Invalid Brenda API key"})
        return await call_next(request)

    frontend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "desktop", "src"))
    if os.path.isdir(frontend_dir):
        app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("BRENDA_PORT", "18765"))
    uvicorn.run(app, host="127.0.0.1", port=port, reload=False)

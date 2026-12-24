"""FastAPI app: the API, plus the built frontend served from the same address."""
import logging
import os

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import config
from .api.routes import router

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

app = FastAPI(title="DataPilot", version="1.0.0")
# Refuse requests addressed to other host names (protects a local app from DNS rebinding).
hosts = os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)
app.include_router(router)


@app.get("/{path:path}", include_in_schema=False)
def frontend(path: str):
    if path.startswith("api/"):
        raise HTTPException(404, "Not found")
    dist = config.FRONTEND_DIST
    file = (dist / path).resolve()
    if path and file.is_file() and file.is_relative_to(dist.resolve()):
        return FileResponse(file)
    index = dist / "index.html"
    if index.exists():
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
    return HTMLResponse("<p>The interface has not been built yet. Run <code>python run.py install</code>.</p>", 503)

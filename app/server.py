"""Thin FastAPI adapter over api.handle, run by uvicorn in a daemon thread."""
import socket
import threading
import time

import uvicorn
from fastapi import FastAPI, Request, Response
from starlette.concurrency import run_in_threadpool

from . import api, config

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.api_route("/{path:path}", methods=["GET", "HEAD", "POST"])
async def dispatch(request: Request, path: str = ""):
    chunks, size = [], 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > api.MAX_BODY:
            return Response(status_code=413)
        chunks.append(chunk)
    status, headers, body = await run_in_threadpool(
        api.handle, request.method, request.url.path, dict(request.query_params),
        {k.lower(): v for k, v in request.headers.items()}, b"".join(chunks))
    return Response(content=body, status_code=status, headers=headers)


def port_in_use():
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex((config.HOST, config.PORT)) == 0


def start():
    server = uvicorn.Server(uvicorn.Config(
        app, host=config.HOST, port=config.PORT, log_config=None, access_log=False))
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(100):
        if server.started:
            return server
        time.sleep(0.05)
    raise RuntimeError(f"Could not start the local server on port {config.PORT}")

# 课序 · Modified 2026-12-31 from GDUTMeow/gdut-course-grabber v3.5.1
"""Keep the local helper private to this computer."""
import logging
import socket
import threading
import webbrowser

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from gdut_course_grabber import api
from gdut_course_grabber.context.path import static_path

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


@app.middleware("http")
async def local_only(request: Request, call_next):
    if request.url.path.startswith("/api"):
        # The custom header requires a preflight from other origins. No CORS.
        if request.headers.get("x-course-client") != "local" or request.headers.get(
            "origin", str(request.base_url).rstrip("/")
        ) != str(request.base_url).rstrip("/"):
            return JSONResponse({"message": "请通过本机助手操作"}, status_code=403)
    response = await call_next(request)
    response.headers.update({
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
        "Content-Security-Policy": "default-src 'self'; base-uri 'none'; object-src 'none'; "
                                   "frame-ancestors 'none'; form-action 'self'",
    })
    return response


app.mount("/api", api.app)
app.mount("/", StaticFiles(directory=static_path, html=True))


def run(port: int = 0, browser: bool = True) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", port))
        sock.listen()
        port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        conf = uvicorn.Config(app, host="127.0.0.1", port=port, access_log=False,
                              proxy_headers=False, ws="none", log_level="warning")
        logging.info("课序 4.0   %s\n请保持本窗口开启。按 Ctrl+C 退出。", url)
        if browser:
            threading.Timer(0.5, webbrowser.open, args=(url,)).start()
        try:
            uvicorn.Server(conf).run(sockets=[sock])
        except KeyboardInterrupt:
            pass


async def self_test() -> None:
    """Exercise the bundled ASGI app offline, without opening a listening port."""
    import httpx

    conf = uvicorn.Config(app, ws="none", access_log=False)
    conf.load()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                 base_url="http://127.0.0.1:51001") as client:
        for path in ("/", "/img/mark.svg", "/img/icons.svg", "/img/campus.svg",
                     "/css/styles.css", "/js/scripts.js"):
            res = await client.get(path)
            if res.status_code != 200 or not res.content:
                raise RuntimeError(f"Missing resource {path}")
        for path in ("/api/account/", "/api/grabber/"):
            res = await client.get(path, headers={"X-Course-Client": "local"})
            if res.status_code != 200 or res.json()["data"] != []:
                raise RuntimeError(f"Local API error {path}")
    print("GDUT Course Assistant offline self-test OK")

"""Live loopback smoke test with no calls to the university."""
import asyncio
import socket

import httpx
import uvicorn

from gdut_course_grabber.application import app


def test_start_server_and_fetch_dashboard():
    async def run():
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            sock.listen()
            host, port = sock.getsockname()
            url = f"http://{host}:{port}"
            server = uvicorn.Server(uvicorn.Config(app, host=host, port=port, ws="none",
                                                   access_log=False, log_level="warning"))
            task = asyncio.create_task(server.serve(sockets=[sock]))
            try:
                async with httpx.AsyncClient(base_url=url, trust_env=False, timeout=4) as web:
                    res = await web.get("/")
                    assert res.status_code == 200 and "课序" in res.text
                    assert (await web.get("/img/icons.svg")).is_success
                    headers = {"Origin": url, "X-Course-Client": "local"}
                    res = await web.get("/api/account/", headers=headers)
                    assert res.json()["data"] == []
                    res = await web.post("/api/account/check?username=missing", headers=headers)
                    assert res.status_code == 404
            finally:
                server.should_exit = True
                await asyncio.wait_for(task, 5)

    asyncio.run(run())

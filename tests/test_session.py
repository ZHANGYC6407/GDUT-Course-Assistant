"""Exercise the session boundaries offline. No credentials or live endpoints."""

import asyncio
import json
import unittest
from unittest.mock import MagicMock, patch

import httpx
from gduter.exception import LoginError

from gdut_course_grabber.models import Account, Course, CourseSource
from gdut_course_grabber.utils import eas


class SessionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = eas.EasClient(Account(username="demo-user", password="demo-password"))
        self.requests = []
        self.responses = []
        transport = httpx.MockTransport(self.respond)
        http = patch.object(
            eas,
            "AsyncClient",
            side_effect=lambda **kw: httpx.AsyncClient(transport=transport, **kw),
        )
        http.start()
        self.addCleanup(http.stop)
        auth = patch.object(self.client, "_authenticate")
        self.login = auth.start()
        self.login.side_effect = lambda: httpx.Cookies(
            {"JSESSIONID": f"secret-{self.login.call_count}"}
        )
        self.addCleanup(auth.stop)
        self.course = Course(
            id=1,
            name="Demo",
            teacher="Teacher",
            category="Optional",
            chosen=1,
            limit=2,
            source=CourseSource.EAS,
        )

    def respond(self, request):
        self.requests.append(request)
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    @staticmethod
    def valid():
        return httpx.Response(200, json={"rows": []})

    async def test_preflight_is_read_only_and_status_is_local(self):
        self.responses.append(self.valid())
        self.assertEqual(self.client.session_status["state"], "unknown")
        result = await self.client.preflight()
        self.assertEqual(result["state"], "valid")
        self.assertIsNotNone(result["checked_at"])
        self.assertIsNone(result["renewed_at"])
        result["state"] = "modified"
        self.assertEqual(self.client.session_status["state"], "valid")
        self.assertEqual(len(self.requests), 1)
        self.assertTrue(self.requests[0].url.path.endswith("!getDataList.action"))
        for secret in ("demo-user", "demo-password", "JSESSIONID", "secret-"):
            self.assertNotIn(secret, json.dumps(result))

    async def test_concurrent_expiry_causes_one_renewal_and_no_stale_cookie(self):
        self.responses.extend(
            [
                self.valid(),
                httpx.Response(200, text="<!doctype html>使用统一认证中心登录"),
                self.valid(),
                self.valid(),
            ]
        )
        await self.client.login()
        await asyncio.gather(self.client.preflight(), self.client.get_courses(10, 1))
        self.assertEqual(self.login.call_count, 2)
        self.assertEqual(self.client.session_status["renewals"], 1)
        self.assertIsNotNone(self.client.session_status["renewed_at"])
        self.assertEqual(
            [r.headers["cookie"] for r in self.requests],
            ["JSESSIONID=secret-1"] * 2 + ["JSESSIONID=secret-2"] * 2,
        )

    async def test_updated_cookie_in_read_response_is_preserved(self):
        jar = httpx.Cookies()
        jar.set("JSESSIONID", "initial", domain="jxfw.gdut.edu.cn", path="/")
        self.login.side_effect = [jar]
        self.responses.extend(
            [
                httpx.Response(
                    200, json={"rows": []}, headers={"Set-Cookie": "JSESSIONID=updated; Path=/"}
                ),
                httpx.Response(200, json=[]),
            ]
        )
        await self.client.preflight()
        self.assertEqual(await self.client.get_lessons(1), [])
        self.assertEqual(self.requests[-1].headers["cookie"], "JSESSIONID=updated")
        self.assertEqual(self.login.call_count, 1)

    async def test_permanent_expiry_cannot_loop(self):
        self.responses.extend([self.valid(), httpx.Response(401), httpx.Response(401)])
        await self.client.login()
        with self.assertRaises(eas.AuthorizationFailed):
            await self.client.preflight()
        self.assertEqual(self.login.call_count, 2)
        self.assertEqual(len(self.requests), 3)
        self.assertEqual(self.client.session_status["state"], "expired")
        self.assertEqual(self.client.session_status["renewals"], 0)

    async def test_verification_is_not_replayed_or_followed(self):
        self.responses.extend(
            [
                self.valid(),
                httpx.Response(307, headers={"Location": "/verify?code=private"}),
            ]
        )
        await self.client.login()
        with self.assertRaises(eas.VerifyNeeded):
            await self.client.get_courses(10, 1)
        self.assertEqual(self.login.call_count, 1)
        self.assertEqual(len(self.requests), 2)
        self.assertEqual(self.client.session_status["state"], "verification")
        self.assertNotIn("private", str(self.client.session_status))

    async def test_no_blind_success_or_renewal_on_unexpected_response(self):
        self.responses.extend(
            [
                self.valid(),
                httpx.Response(200, json={"error": "maintenance"}),
                httpx.Response(200, text="<html>Maintenance</html>"),
                httpx.Response(503),
                httpx.ReadTimeout("not-for-logs"),
            ]
        )
        await self.client.login()
        for _ in range(4):
            with self.assertRaises(eas.SessionError):
                await self.client.preflight()
            self.assertEqual(self.client.session_status["state"], "error")
            self.assertNotIn("not-for-logs", str(self.client.session_status))
        self.assertEqual(self.login.call_count, 1)

    async def test_no_write_replay_on_timeout_or_unauthorized(self):
        for failure, error in (
            (httpx.ReadTimeout("timed out"), eas.SubmissionUncertain),
            (httpx.Response(401), eas.AuthorizationFailed),
            (httpx.Response(307, headers={"Location": "/verify"}), eas.VerifyNeeded),
        ):
            self.responses.extend([self.valid(), failure])
            await self.client.preflight()
            before = len(self.requests)
            with self.assertRaises(error):
                await self.client.select_course(self.course)
            self.assertEqual(len(self.requests) - before, 1)
            self.assertTrue(self.requests[-1].url.path.endswith("!getAdd.action"))

    async def test_idle_session_checked_and_renewed_before_first_write(self):
        self.responses.extend(
            [
                self.valid(),
                httpx.Response(302, headers={"Location": "/login"}),
                self.valid(),
                httpx.Response(200, text="1"),
            ]
        )
        await self.client.preflight()
        self.client._last_valid -= 61
        await self.client.select_course(self.course)
        self.assertEqual(self.login.call_count, 2)
        self.assertEqual(len(self.requests), 4)
        self.assertEqual(self.requests[-1].headers["cookie"], "JSESSIONID=secret-2")

    async def test_portal_errors_hide_private_text_and_close_clients(self):
        client = eas.EasClient(Account(username="demo-user", password="demo-password"))
        portal = MagicMock()
        portal.login.side_effect = LoginError("demo-password")
        with patch.object(eas, "LoginClient", return_value=portal):
            with self.assertRaises(eas.AuthorizationFailed) as cm:
                await client.preflight()
        self.assertNotIn("demo-password", str(cm.exception))
        self.assertNotIn("demo-password", str(client.session_status))
        portal.client.close.assert_called_once()
        self.assertFalse(self.requests)

    async def test_sso_cookies_are_used_after_portal_login(self):
        client = eas.EasClient(Account(username="demo-user", password="demo-password"))
        portal = MagicMock()
        authenticated_client = httpx.Client(transport=httpx.MockTransport(self.respond))

        def login(username, password):
            portal.client = authenticated_client

        portal.login.side_effect = login
        self.responses.extend(
            [
                httpx.Response(200, text="使用统一认证中心登录"),
                httpx.Response(
                    200,
                    text='<a href="/new/logout">注销</a>',
                    headers={"Set-Cookie": "JSESSIONID=renewed; Domain=.gdut.edu.cn; Path=/"},
                ),
                self.valid(),
            ]
        )
        with patch.object(eas, "LoginClient", return_value=portal):
            self.assertEqual((await client.preflight())["state"], "valid")
        self.assertTrue(authenticated_client.is_closed)
        self.assertEqual(self.requests[-1].headers["cookie"], "JSESSIONID=renewed")
        self.assertEqual(portal.login.call_count, 1)

    async def test_academic_sms_challenge_stops_before_ticket_request(self):
        client = eas.EasClient(Account(username="demo-user", password="demo-password"))
        portal = MagicMock()
        portal.client = httpx.Client(transport=httpx.MockTransport(self.respond))
        self.responses.append(httpx.Response(200, text="请输入短信验证码"))
        with patch.object(eas, "LoginClient", return_value=portal):
            with self.assertRaises(eas.VerifyNeeded):
                await client.preflight()
        self.assertEqual(len(self.requests), 1)
        self.assertTrue(portal.client.is_closed)
        self.assertEqual(client.session_status["state"], "verification")

    async def test_json_expired_with_empty_rows_renews(self):
        self.responses.extend([
            self.valid(),
            httpx.Response(200, json={"success": False, "rows": [], "message": "请重新登录"}),
            self.valid(),
        ])
        await self.client.preflight()
        self.assertEqual((await self.client.preflight())["renewals"], 1)
        self.assertEqual(self.login.call_count, 2)

    async def test_course_title_cannot_trigger_reauthentication(self):
        self.responses.append(httpx.Response(200, json={"rows": [{"kcmc": "请重新登录"}]}))
        self.assertEqual((await self.client.preflight())["state"], "valid")
        self.assertEqual(self.login.call_count, 1)

    async def test_school_login_templates_do_not_trigger_false_challenges(self):
        client = eas.EasClient(eas.Account(username="fixture", password="test-only"))
        login = eas.LoginClient()
        login.client.close()
        login.client = httpx.Client(transport=httpx.MockTransport(self.respond), follow_redirects=True)
        form = """<form><input id="pwdEncryptSalt" value="1234567890abcdef">
            <input name="execution" value="demo"><input placeholder="请输入短信验证码">
            <script>var needCaptcha = ""; layer.msg('请输入验证码');</script></form>"""
        landing = """<input placeholder="请输入验证码"><div>{{j_captcha==""?"请输入验证码":""}}</div>
            <a>使用统一认证中心登录</a><script>layer.msg('请输入短信验证码！')</script>"""
        self.responses.extend([
            httpx.ConnectTimeout("temporary"),
            httpx.Response(200, text=form),
            httpx.Response(302, headers={"Location": "/portal"}),
            httpx.Response(200, text="ok"),
            httpx.Response(200, text=landing),
            httpx.Response(200, text='<a href="/new/logout">注销</a>',
                           headers={"Set-Cookie": "JSESSIONID=updated; Domain=.gdut.edu.cn; Path=/"}),
            self.valid(),
        ])
        with patch.object(eas, "LoginClient", return_value=login):
            self.assertEqual((await client.preflight())["state"], "valid")
        self.assertEqual(self.requests[-1].headers["cookie"], "JSESSIONID=updated")
        posts = [r for r in self.requests if r.method == "POST" and r.url.host == "authserver.gdut.edu.cn"]
        self.assertEqual(len(posts), 1)
        self.assertFalse(posts[0].url.query)
        self.assertNotIn(b"test-only", posts[0].content)
        self.assertIn(b"username=fixture", posts[0].content)
        self.assertEqual(self.requests[0].extensions["timeout"]["connect"], 15)
        with self.assertRaises(eas.AuthorizationFailed):
            eas.EasClient._validate(httpx.Response(200, text=landing))

    async def test_verified_challenge_is_not_retried(self):
        for body in ('<div>请输入短信验证码</div>', '<script>var needCaptcha = "true";</script>',
                     '<p>请输入<b>验证码</b></p>'):
            with self.assertRaises(eas.VerifyNeeded):
                eas._check_challenge(httpx.Response(200, text=body))

    async def test_credentials_never_replayed_after_timeout(self):
        login = eas.LoginClient()
        login.client.close()
        login.client = httpx.Client(transport=httpx.MockTransport(self.respond))
        form = '<input id="pwdEncryptSalt" value="1234567890abcdef"><input name="execution" value="x">'
        self.responses.extend([httpx.Response(200, text=form), httpx.ReadTimeout("secret")])
        client = eas.EasClient(eas.Account(username="test", password="test-only"))
        with patch.object(eas, "LoginClient", return_value=login):
            with self.assertRaisesRegex(eas.SessionError, "统一认证响应超时"):
                await client.preflight()
        self.assertEqual([r.method for r in self.requests], ["GET", "POST"])
        self.assertNotIn("secret", str(client.session_status))

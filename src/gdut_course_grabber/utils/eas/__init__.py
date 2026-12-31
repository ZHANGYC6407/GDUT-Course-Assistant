# 课序 · Modified 2026-12-31 from GDUTMeow/gdut-course-grabber v3.5.1
"""
提供教务系统 (EAS) 相关实用工具。
"""

import asyncio
import re
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlsplit

import httpx
from gduter.client import AcademicAffairsOfficeClient, LoginClient as BaseLoginClient
from gduter.utils import encrypt_password, get_salt_and_execution_from_html
from gduter.exception import AcademicLoginError, LoginError
from httpx import AsyncClient, Cookies, HTTPError, Response
from pydantic import TypeAdapter, ValidationError

from gdut_course_grabber.models import Account
from gdut_course_grabber.models import Course as CourseModel
from gdut_course_grabber.models import Lesson as LessonModel

from ._types import Course, Lesson

_BASE_URL = "https://jxfw.gdut.edu.cn/"

_BASE_HEADER = {
    "Host": "jxfw.gdut.edu.cn",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0"
    ),
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "Accept-Language": "en-US,en;q=0.5",
    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
    "X-Requested-With": "XMLHttpRequest",
    "Origin": _BASE_URL,
    "DNT": "1",
    "Connection": "keep-alive",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-origin",
}


class AuthorizationFailed(Exception):
    """
    认证失败。
    """


class CourseSelectionFailed(Exception):
    """
    选课失败。
    """

    reason: str

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)

    @staticmethod
    def from_reason(reason: str) -> "CourseSelectionFailed":
        """
        从错误原因构造相应异常。

        Args:
            reason (str): 错误原因。

        Returns:
            CourseSelectionFailed: 从错误原因构造的相应异常。
        """

        if reason.strip("。！! \r\n") == "当前不是选课时间":
            return NotSelectionTime("当前不是选课时间")
        if "选课人数超出" in reason:
            return CourseIsFull("选课人数超出")
        if "上课时间有冲突" in reason:
            return CourseConflict("上课时间有冲突")
        if "您已经选了该门课程" in reason:
            return AlreadySelected("您已经选了该门课程")
        if "超出选课要求门数" in reason:
            return RequirementExceeded("超出选课要求门数")

        # Do not surface arbitrary server HTML, tickets or personal data in task logs.
        return CourseSelectionFailed("教务系统未确认选课，请在教务系统核对结果")


class NotSelectionTime(CourseSelectionFailed):
    """
    未到选课时间。
    """


class CourseConflict(CourseSelectionFailed):
    """
    课程冲突。
    """


class AlreadySelected(CourseSelectionFailed):
    """
    课程已选择。
    """


class CourseIsFull(CourseSelectionFailed):
    """
    课程人数已满。
    """


class RequirementExceeded(CourseSelectionFailed):
    """
    超出选课要求。
    """


class VerifyNeeded(Exception):
    """
    需要认证。
    """


class SessionError(Exception):
    """无法确定会话状态，例如网络中断或响应格式变化。"""


class SubmissionUncertain(Exception):
    """提交结果未知，不得自动重放写请求。"""


_COURSES = "/xsxklist!getDataList.action"
_COURSE_PAGE = "xsxklist!xsmhxsxk.action"
_SESSION_PROBE = {"sort": "kcrwdm", "order": "asc", "page": 1, "rows": 1}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class _PageText(HTMLParser):
    """Ignore placeholders, inline scripts and inactive template expressions."""

    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = False

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script"):
            self.skip = True

    def handle_endtag(self, tag):
        if tag in ("style", "script"):
            self.skip = False

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(re.sub(r"\{\{.*?\}\}", "", data, flags=re.S))


def _needs_verification(message: str) -> bool:
    return any(text in message for text in (
        "请输入短信验证码", "请输入验证码", "请完成安全验证", "请完成滑块验证",
        "验证码不正确", "验证码错误", "请先完成验证", "请进行二次认证",
    ))


def _check_challenge(resp: Response) -> None:
    if resp.is_redirect:
        path = urlsplit(resp.headers.get("location", "")).path.lower()
        if "captcha" in path or "verify" in path:
            raise VerifyNeeded("学校要求人工验证，请在教务系统完成验证")
        return
    if resp.status_code >= 500:
        return
    resp.read()
    body = resp.text.lstrip()
    if body.startswith(("[", "{")):
        return  # JSON status fields are handled by _validate.
    parser = _PageText()
    parser.feed(body)
    parser.close()
    if _needs_verification("".join(parser.parts)) or re.search(
        r"""\b(?:var|let|const)\s+needCaptcha\s*=\s*["']?true\b""", body, re.I
    ):
        raise VerifyNeeded("学校要求人工验证，请在教务系统完成验证")


_TIMEOUT = httpx.Timeout(20, connect=15)


def _network_message(exc: HTTPError, stage: str) -> str:
    if isinstance(exc, httpx.ConnectTimeout):
        return f"{stage}连接超时，请检查网络或代理设置"
    if isinstance(exc, httpx.TimeoutException):
        return f"{stage}响应超时，请稍后重试"
    if isinstance(exc, httpx.ProxyError):
        return f"{stage}代理连接失败，请检查代理设置"
    if isinstance(exc, httpx.ConnectError) and "CERTIFICATE_VERIFY_FAILED" in str(exc):
        return f"{stage}证书校验失败，请检查系统时间和证书"
    if isinstance(exc, httpx.HTTPStatusError):
        return f"{stage}暂不可用（HTTP {exc.response.status_code}）"
    return f"{stage}连接失败，请检查网络后重试"


class LoginClient(BaseLoginClient):
    """Keep the same client throughout login and send fields in the form body."""

    def login(self, username: str, password: str) -> None:
        client = self.client
        client.timeout = _TIMEOUT
        client.event_hooks["response"].append(_check_challenge)
        # Only retry opening the public form. Never replay a credential POST.
        try:
            page = client.get(self.AUTH_URL)
        except httpx.ConnectTimeout:
            page = client.get(self.AUTH_URL)
        page.raise_for_status()
        if page.url.host != "authserver.gdut.edu.cn" or page.url.scheme != "https":
            raise SessionError("统一认证页面地址异常，请检查网络")
        salt, execution = get_salt_and_execution_from_html(page.text)
        if not salt or not execution:
            raise SessionError("统一认证页面不完整，请稍后重试")
        response = client.post(
            self.AUTH_URL,
            data={
                "username": username,
                "password": encrypt_password(password, salt.encode()),
                "execution": execution,
                "captcha": "",
                "cllt": "userNameLogin",
                "dllt": "generalLogin",
                "lt": "",
                "_eventId": "submit",
            },
            follow_redirects=False,
        )
        if response.status_code in (301, 302, 303):
            target = response.url.join(response.headers.get("location", ""))
            if target.scheme != "https" or target.host != "authserver.gdut.edu.cn":
                raise SessionError("统一认证跳转异常，请通过学校官网检查登录")
            response = client.get(target)
        if response.status_code in (401, 403) or "pwdEncryptSalt" in response.text:
            raise AuthorizationFailed("统一认证未通过，请核对学号、密码或在学校官网查看验证要求")
        response.raise_for_status()
        self.is_logged_in = True


class EasClient:
    """每个账户独立维护会话。只有只读请求可以在重新认证后自动重试。"""

    def __init__(self, account: Account) -> None:
        self._account = account
        self._lock = asyncio.Lock()
        self._cookies: Cookies | None = None
        self._last_valid: float | None = None
        self._has_authenticated = False
        self._status: dict[str, Any] = {
            "state": "unknown",
            "message": "尚未检查",
            "checked_at": None,
            "renewed_at": None,
            "renewals": 0,
        }

    @property
    def session_status(self) -> dict[str, Any]:
        """返回最近一次检查的快照。读取此属性不会请求教务系统。"""
        return self._status.copy()

    def _failed(self, exc: Exception) -> None:
        if isinstance(exc, VerifyNeeded):
            state = "verification"
        elif isinstance(exc, AuthorizationFailed):
            state = "expired"
        else:
            state = "error"
        self._last_valid = None
        self._status.update(state=state, message=str(exc), checked_at=_now())

    def _authenticate(self) -> Cookies:
        portal = LoginClient()
        stage = "统一认证"
        try:
            portal.login(self._account.username, self._account.password.get_secret_value())
            stage = "教务系统登录"
            academic = AcademicAffairsOfficeClient(portal)
            # gduter's liveness check otherwise treats an SMS challenge as a
            # stale login, then requests a new SSO ticket automatically.
            hooks = academic.client.event_hooks["response"]
            if _check_challenge not in hooks:
                hooks.append(_check_challenge)
            academic.login()
            return Cookies(academic.client.cookies)
        except (VerifyNeeded, AuthorizationFailed, SessionError):
            raise
        except (LoginError, AcademicLoginError) as exc:
            if "验证码" in str(exc) or "captcha" in str(exc).lower():
                raise VerifyNeeded("需要在教务系统完成人工验证") from None
            raise AuthorizationFailed("认证失败，请检查账号或手动登录") from None
        except HTTPError as exc:
            raise SessionError(_network_message(exc, stage)) from None
        except Exception:
            raise SessionError("无法完成统一认证，请检查认证服务") from None
        finally:
            portal.client.close()

    @staticmethod
    def _validate(resp: Response) -> None:
        # Never follow a redirect automatically: it could repeat a POST, or hide
        # a verification challenge behind a successful HTML response.
        location = resp.headers.get("location", "").lower()
        body = resp.text.lstrip()[:4096] if resp.status_code < 500 else ""
        # Do not match status text in ordinary course titles.
        if body.startswith(("[", "{")):
            try:
                obj = resp.json()
            except ValueError:
                obj = {}
            body = " ".join(
                value for key in ("message", "msg", "error", "reason")
                if isinstance(obj, dict) and isinstance(value := obj.get(key), str)
            )
            if _needs_verification(body):
                raise VerifyNeeded("需要在教务系统完成人工验证")
        elif body or resp.is_redirect:
            _check_challenge(resp)
        if (
            resp.status_code == 401
            or (resp.is_redirect and "login" in location)
            or any(
                s in body
                for s in (
                    "使用统一认证中心登录",
                    "请先登录",
                    "登录已失效",
                    "登录已过期",
                    "请重新登录",
                )
            )
            or "authserver/login" in body.lower()
            or 'id="loginform"' in body.lower()
        ):
            raise AuthorizationFailed("教务会话已失效，请重新检查登录状态")
        if not resp.is_success or body.lower().startswith(("<!doctype", "<html")):
            raise SessionError("教务系统暂未返回有效数据，请稍后再试")

    async def _request(self, path: str, referer: str, data: dict | None = None) -> Response:
        async with AsyncClient(
            base_url=_BASE_URL,
            headers=_BASE_HEADER,
            cookies=self._cookies,
            follow_redirects=False,
            timeout=_TIMEOUT,
        ) as client:
            try:
                resp = await client.request(
                    "GET" if data is None else "POST",
                    path,
                    headers={"Referer": _BASE_URL + referer},
                    data=data,
                )
            except HTTPError as exc:
                raise SessionError(_network_message(exc, "教务系统")) from None
            # Preserve server-issued cookie changes, including rotation and deletion.
            self._cookies = Cookies(client.cookies)
            self._validate(resp)
            return resp

    async def _read(self, path: str, referer: str, data: dict | None = None) -> list:
        """在账户锁内调用。每次只读操作最多进行一次统一认证。"""
        self._status.update(state="checking", message="正在检查会话")
        authenticated = False
        try:
            while True:
                if self._cookies is None:
                    self._cookies = await asyncio.to_thread(self._authenticate)
                    authenticated = True
                try:
                    response = await self._request(path, referer, data)
                    break
                except AuthorizationFailed:
                    self._cookies = None
                    if authenticated:
                        raise
            try:
                result = response.json()
                if isinstance(result, dict) and (
                    result.get("success") is False or result.get("error")
                ):
                    raise ValueError
                rows = result["rows"] if path == _COURSES else result
                if not isinstance(rows, list):
                    raise ValueError
            except (ValueError, KeyError, TypeError):
                raise SessionError("教务系统返回的数据格式异常") from None
        except asyncio.CancelledError:
            self._failed(SessionError("会话检查已取消"))
            raise
        except (AuthorizationFailed, VerifyNeeded, SessionError) as exc:
            self._failed(exc)
            raise

        checked_at = _now()
        if authenticated and self._has_authenticated:
            self._status["renewed_at"] = checked_at
            self._status["renewals"] += 1
        self._has_authenticated = True
        self._last_valid = time.monotonic()
        self._status.update(state="valid", message="会话有效", checked_at=checked_at)
        return rows

    async def preflight(self) -> dict[str, Any]:
        """验证实际只读课程接口可用，不提交选课或更改课程。"""
        async with self._lock:
            await self._read(_COURSES, _COURSE_PAGE, _SESSION_PROBE)
            return self.session_status

    async def login(self) -> None:
        """保留上游登录入口。"""
        await self.preflight()

    async def select_course(self, course: CourseModel) -> None:
        """长时间空闲后先检查登录。提交后不因超时、重定向等原因重放请求。"""
        async with self._lock:
            if self._last_valid is None or time.monotonic() - self._last_valid >= 60:
                await self._read(_COURSES, _COURSE_PAGE, _SESSION_PROBE)
            try:
                response = await self._request(
                    "/xsxklist!getAdd.action",
                    "xskjcjxx!kjcjList.action",
                    {"kcrwdm": str(course.id), "kcmc": course.name},
                )
            except (AuthorizationFailed, VerifyNeeded) as exc:
                self._failed(exc)
                raise
            except Exception:
                error = SubmissionUncertain("选课结果未知，请先在教务系统核对")
                self._failed(error)
                raise error from None
            result = response.text.strip()
            if result != "1":
                raise CourseSelectionFailed.from_reason(result)

    async def get_courses(self, count: int, page: int, *, keyword: str = "") -> list[CourseModel]:
        if page < 1 or count < 1:
            raise ValueError
        data: dict[str, Any] = {**_SESSION_PROBE, "page": page, "rows": count}
        if keyword:
            data.update(searchKey="kcmc", searchValue=keyword)

        async with self._lock:
            rows = await self._read(_COURSES, _COURSE_PAGE, data)
        try:
            return [
                CourseModel.model_validate(c)
                for c in TypeAdapter(list[Course]).validate_python(rows)
            ]
        except ValidationError:
            raise SessionError("课程数据格式异常，请稍后重试") from None

    async def get_lessons(self, course_id: int) -> list[LessonModel]:
        async with self._lock:
            rows = await self._read(
                f"/xsxklist!getJxrlDataList.action?kcrwdm={course_id}",
                f"xsxklist!viewJxrl.action?kcrwdm={course_id}",
            )
        try:
            return [
                LessonModel.model_validate(item)
                for item in TypeAdapter(list[Lesson]).validate_python(rows)
            ]
        except ValidationError:
            raise SessionError("课表数据格式异常，请稍后重试") from None

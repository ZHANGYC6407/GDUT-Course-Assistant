"""Scheduled course tasks and their public, credential-free progress summaries.

Modified 2026-12-31 from GDUTMeow/gdut-course-grabber v3.5.1.
"""

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import IntEnum
from typing import Iterable

from gdut_course_grabber.models import Course, GrabberConfig
from gdut_course_grabber.utils.eas import (
    AlreadySelected,
    AuthorizationFailed,
    CourseConflict,
    CourseIsFull,
    EasClient,
    NotSelectionTime,
    RequirementExceeded,
    SessionError,
    VerifyNeeded,
)

PREFLIGHT_LEAD = timedelta(minutes=5)
START_GRACE = timedelta(minutes=1)
MAX_RETRIES = 2
MIN_DELAY_SECONDS = 2


class GrabberStatus(IntEnum):
    IDLE = 0
    WAITING = 1
    RUNNING = 2


@dataclass
class TaskProgress:
    status: GrabberStatus
    phase: str
    message: str
    remaining: int
    total: int
    results: dict[int, str]
    requires_reset: bool


class Grabber:
    """One explicitly started schedule with a read-only session preflight."""

    def __init__(
        self,
        client: EasClient,
        config: GrabberConfig,
        courses: Iterable[Course],
    ) -> None:
        self.client = client
        self.config = config
        self._queue = list(courses)
        self._total = len(self._queue)
        self._task: asyncio.Task[None] | None = None
        self._results: dict[int, str] = {}
        self._retries: dict[int, int] = {}
        self._uncertain = False
        self._set_phase("idle", "尚未启动")

    @property
    def queue(self) -> list[Course]:
        return self._queue.copy()

    @property
    def status(self) -> GrabberStatus:
        if self._task is None:
            return GrabberStatus.IDLE
        if self._phase == "running":
            return GrabberStatus.RUNNING
        return GrabberStatus.WAITING

    @property
    def progress(self) -> TaskProgress:
        return TaskProgress(
            self.status,
            self._phase,
            self._message,
            len(self._queue),
            self._total,
            self._results.copy(),
            self._uncertain,
        )

    def _set_phase(self, phase: str, message: str) -> None:
        self._phase, self._message = phase, message

    def expired(self) -> bool:
        start = self.config.start_at
        return start is not None and datetime.now(timezone.utc) - start > START_GRACE

    async def _wait_until(self, target: datetime) -> None:
        # Recheck wall time locally after suspend or a system clock correction.
        while (seconds := (target - datetime.now(timezone.utc)).total_seconds()) > 0:
            await asyncio.sleep(min(seconds, 30))

    async def _prepare(self) -> None:
        start = self.config.start_at
        if start:
            await self._wait_until(start - PREFLIGHT_LEAD)
            if self.expired():
                return

        self._set_phase("checking", "正在检查教务系统登录状态")
        try:
            await self.client.preflight()
        except SessionError:
            # Retry transient read errors once if time permits. Authentication and
            # verification errors always require user action.
            retry_at = datetime.now(timezone.utc) + timedelta(seconds=10)
            if not self.config.retry or not start or retry_at >= start:
                raise
            self._set_phase("checking", "暂时无法连接教务系统，10 秒后重试检查")
            await self._wait_until(retry_at)
            if self.expired():
                return
            await self.client.preflight()
        if start:
            self._set_phase("ready", "登录检查通过，等待开始")
            await self._wait_until(start)

    async def _select_courses(self) -> None:
        for course in self._queue.copy():
            delay = max(MIN_DELAY_SECONDS, self.config.delay.total_seconds())
            retry = False
            try:
                await self.client.select_course(course)
                result = "选课成功"
            except AlreadySelected:
                result = "已选过此课程"
            except CourseIsFull:
                result = "名额已满"
            except CourseConflict:
                result = "上课时间冲突"
            except NotSelectionTime:
                # Only an explicit rejection for being outside the selection window
                # can be retried. Never replay a timeout or an unexpected response.
                retries = self._retries.get(course.id, 0)
                retry = self.config.retry and retries < MAX_RETRIES
                result = "当前不是选课时间"
                if retry:
                    self._retries[course.id] = retries + 1
                    delay = max(delay, 5 * 2**retries)
                    result += f"，等待重试（{retries + 1}/{MAX_RETRIES}）"
            except RequirementExceeded:
                self._results[course.id] = "已达到选课门数上限"
                raise
            except (AuthorizationFailed, VerifyNeeded, SessionError):
                raise
            except (asyncio.CancelledError, Exception):
                # Cancellation can race with a submitted request. Do not pretend the
                # server definitely ignored it, or let a restart resend it silently.
                self._uncertain = True
                self._results[course.id] = "结果待确认，请核对教务系统课表"
                raise

            self._results[course.id] = result
            if not retry:
                self._queue.remove(course)
            if self._queue:
                self._set_phase("running", result + "，任务执行中")
                await asyncio.sleep(delay)
            if self.config.priority_mode:
                break

    async def _worker(self) -> None:
        try:
            await self._prepare()
            if self.expired():
                self._set_phase("error", "已错过计划时间，请修改开始时间")
                return
            self._set_phase("running", "正在提交选课请求")
            while self._queue:
                await self._select_courses()
            count = sum(v in ("选课成功", "已选过此课程") for v in self._results.values())
            self._set_phase("done", f"任务结束，已选 {count}/{self._total} 门")
        except asyncio.CancelledError:
            raise
        except VerifyNeeded:
            self._set_phase("error", "需要手动验证，请先到教务系统完成验证")
        except AuthorizationFailed:
            self._set_phase("error", "登录失效或认证失败，请检查账号并重新登录")
        except RequirementExceeded:
            self._set_phase("error", "已达到选课门数上限，任务已停止")
        except Exception as exc:
            # Raw exceptions may include URLs, response bodies or credentials.
            if self._uncertain:
                message = "提交结果不确定，已停止。请核对教务系统课表后再重置任务"
            elif isinstance(exc, SessionError):
                message = "登录检查未通过，请检查网络和教务系统后再启动"
            else:
                message = "任务遇到异常，已停止。请检查登录状态及课程信息"
            self._set_phase("error", message)
        finally:
            self._task = None

    async def start(self) -> bool:
        if self._task or not self._queue or self._uncertain:
            return False
        self._set_phase("waiting", "等待开始前的登录检查")
        self._task = asyncio.create_task(self._worker())
        return True

    async def cancel(self) -> bool:
        task = self._task
        if not task or not task.cancel():
            return False
        try:
            await task
        except asyncio.CancelledError:
            if not task.cancelled():
                raise
        # A cancellation before the first event-loop turn skips the worker's finally.
        if self._task is task:
            self._task = None
        if self._task is None:
            message = "已停止任务"
            if self._uncertain:
                message += "，提交结果不确定，请核对课表后再重置"
            self._set_phase("stopped", message)
        return True

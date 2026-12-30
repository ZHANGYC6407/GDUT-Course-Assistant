"""Offline tests for scheduling, cancellation and bounded submissions."""

import asyncio
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

from gdut_course_grabber.core import grabber
from gdut_course_grabber.core.grabber import Grabber, GrabberStatus
from gdut_course_grabber.models import Course, GrabberConfig
from gdut_course_grabber.utils.eas import (
    AlreadySelected,
    AuthorizationFailed,
    CourseConflict,
    CourseIsFull,
    NotSelectionTime,
    RequirementExceeded,
    SessionError,
    SubmissionUncertain,
    VerifyNeeded,
)


def course(index=1):
    return Course(
        id=index, name="示例课程", teacher="示例", category="", limit=10, chosen=0, source=0
    )


class TaskTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = AsyncMock()
        self.now = datetime(2027, 1, 1, tzinfo=timezone.utc)
        self.clock = self.enterContext(patch.object(grabber, "datetime"))
        self.clock.now.side_effect = lambda zone: self.now
        self.sleep = self.enterContext(patch.object(grabber.asyncio, "sleep"))
        self.sleep.side_effect = self.advance

    def advance(self, seconds):
        self.now += timedelta(seconds=seconds)

    def task(self, count=1, **kwargs):
        return Grabber(
            self.client, GrabberConfig(**kwargs), [course(i + 1) for i in range(count)]
        )

    async def run_task(self, task):
        self.assertTrue(await task.start())
        self.assertFalse(await task.start())
        await task._task
        self.assertEqual(task.status, GrabberStatus.IDLE)
        return task.progress

    async def test_overnight_schedule_does_not_submit_early(self):
        start = self.now + timedelta(hours=9)
        task = self.task(start_at=start)
        times = []
        self.client.preflight.side_effect = lambda: times.append((task.progress.phase, self.now))
        self.client.select_course.side_effect = lambda c: times.append((task.progress.phase, self.now))
        progress = await self.run_task(task)
        self.assertEqual(times, [("checking", start - timedelta(minutes=5)), ("running", start)])
        self.assertEqual(progress.results, {1: "选课成功"})
        self.assertEqual(progress.remaining, 0)
        self.assertEqual(progress.phase, "done")
        self.assertFalse(await task.start())

    async def test_overdue_schedule_makes_no_requests(self):
        task = self.task(start_at=self.now - timedelta(seconds=61))
        self.assertTrue(task.expired())
        result = await self.run_task(task)
        self.assertIn("修改开始时间", result.message)
        self.client.preflight.assert_not_awaited()
        self.client.select_course.assert_not_awaited()

    async def test_late_wake_after_preflight_prevents_submission(self):
        task = self.task(start_at=self.now + timedelta(minutes=3))
        self.client.preflight.side_effect = lambda: self.advance(3600)
        result = await self.run_task(task)
        self.assertEqual(result.phase, "error")
        self.client.select_course.assert_not_awaited()

    async def test_transient_read_retry_once(self):
        self.client.preflight.side_effect = [SessionError(), SessionError()]
        task = self.task(start_at=self.now + timedelta(minutes=4))
        result = await self.run_task(task)
        self.assertEqual(result.phase, "error")
        self.assertEqual(self.client.preflight.await_count, 2)
        self.sleep.assert_awaited_once_with(10)
        self.client.select_course.assert_not_awaited()

    async def test_transient_recovery_still_waits_until_scheduled_time(self):
        start = self.now + timedelta(minutes=4)
        self.client.preflight.side_effect = [SessionError(), {}]
        task = self.task(start_at=start)
        result = await self.run_task(task)
        self.assertEqual(result.phase, "done")
        self.assertEqual(self.now, start)
        self.client.select_course.assert_awaited_once()

    async def test_verification_and_login_failure_stop_before_submission(self):
        for error in [VerifyNeeded("private"), AuthorizationFailed("private")]:
            self.client.reset_mock()
            self.client.preflight.side_effect = error
            result = await self.run_task(self.task(start_at=self.now + timedelta(minutes=3)))
            self.assertEqual(result.phase, "error")
            self.assertNotIn("private", result.message)
            self.client.preflight.assert_awaited_once()
            self.client.select_course.assert_not_awaited()

    async def test_rejected_outside_window_retries_at_most_twice(self):
        self.client.select_course.side_effect = NotSelectionTime("private")
        result = await self.run_task(self.task(retry=True, delay=0))
        self.assertEqual(result.phase, "done")
        self.assertEqual(self.client.select_course.await_count, 3)
        self.assertEqual([call.args[0] for call in self.sleep.await_args_list], [5, 10])
        self.assertEqual(result.results[1], "当前不是选课时间")

    async def test_no_retry_mode_and_minimum_delay(self):
        self.client.select_course.side_effect = [
            NotSelectionTime(""), AlreadySelected(""), CourseConflict(""), CourseIsFull("")
        ]
        result = await self.run_task(self.task(count=4, retry=False, delay=0))
        self.assertEqual(self.client.select_course.await_count, 4)
        self.assertEqual([call.args[0] for call in self.sleep.await_args_list], [2, 2, 2])
        self.assertEqual(result.remaining, 0)
        self.assertIn("1/4", result.message)

    async def test_priority_order(self):
        for priority, order in [(True, [1, 1, 2]), (False, [1, 2, 1])]:
            self.client.reset_mock()
            self.client.select_course.side_effect = [NotSelectionTime(""), None, None]
            await self.run_task(self.task(count=2, priority_mode=priority))
            self.assertEqual([c.args[0].id for c in self.client.select_course.await_args_list], order)

    async def test_uncertain_result_blocks_resubmission(self):
        for exc in [SubmissionUncertain("private"), TimeoutError("private")]:
            self.client.reset_mock()
            self.client.select_course.side_effect = exc
            task = self.task(count=2)
            result = await self.run_task(task)
            self.assertEqual(result.phase, "error")
            self.assertTrue(result.requires_reset)
            self.assertNotIn("private", str(result))
            self.assertFalse(await task.start())
            self.client.select_course.assert_awaited_once()

    async def test_exceeded_limit_stops_next_course(self):
        self.client.select_course.side_effect = RequirementExceeded("private")
        result = await self.run_task(self.task(count=2))
        self.assertEqual(result.phase, "error")
        self.assertIn("上限", result.message)
        self.client.select_course.assert_awaited_once()

    async def test_cancel_before_start_can_restart(self):
        task = self.task()
        self.assertTrue(await task.start())
        self.assertTrue(await task.cancel())
        self.assertFalse(await task.cancel())
        self.assertEqual(task.progress.phase, "stopped")
        self.client.preflight.assert_not_awaited()
        result = await self.run_task(task)
        self.assertEqual(result.phase, "done")

    async def test_cancel_in_flight_blocks_resubmission(self):
        submitted = asyncio.Event()

        async def wait_forever(course):
            submitted.set()
            await asyncio.Event().wait()

        self.client.select_course.side_effect = wait_forever
        task = self.task()
        self.assertTrue(await task.start())
        await asyncio.wait_for(submitted.wait(), timeout=1)
        self.assertTrue(await task.cancel())
        self.assertEqual(task.progress.phase, "stopped")
        self.assertIn("核对", task.progress.message)
        self.assertFalse(await task.start())

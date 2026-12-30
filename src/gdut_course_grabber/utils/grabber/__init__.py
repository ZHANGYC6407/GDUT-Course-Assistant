# 课序 · Modified 2026-12-31 from GDUTMeow/gdut-course-grabber v3.5.1
"""
提供 Grabber (抢课工具) 相关的实用工具。
"""

from dataclasses import dataclass
from types import MappingProxyType


from gdut_course_grabber.core.grabber import Grabber
from gdut_course_grabber.models import GrabberTask
from gdut_course_grabber.utils.account import AccountHub


@dataclass(kw_only=True)
class GrabberEntry:
    """
    抢课工具条目。

    指示抢课工具及其相关联的抢课任务。
    """

    task: GrabberTask
    conductor: Grabber


class GrabberTaskManager:
    """
    抢课任务管理器。

    提供抢课任务的进程内管理。
    """

    _grabbers: dict[int, GrabberEntry]
    _next_id: int

    accounts: AccountHub

    @property
    def grabbers(self) -> MappingProxyType[int, GrabberEntry]:
        """
        抢课条目。
        """

        return MappingProxyType(self._grabbers)

    def __init__(self, accounts: AccountHub) -> None:
        self._grabbers = {}
        self._next_id = 0
        self.accounts = accounts

    def _create_grabber(self, task: GrabberTask) -> Grabber:
        """
        将抢课任务解析为抢课工具。

        Args:
            task (GrabberTask): 待解析的抢课任务。

        Returns:
            Grabber: 从指定抢课任务解析创建的抢课工具。
        """

        client = self.accounts.accounts[task.username].client
        return Grabber(client, task.config, task.courses)

    async def update_task(self, id: int, task: GrabberTask) -> None:
        """
        更新抢课任务。

        Args:
            id (int): 抢课任务 ID。
            task (GrabberTask): 将要更新为的抢课任务。
        """

        self._grabbers[id].task = task

        await self.reset_task(id)

    async def destroy_task(self, id: int) -> None:
        """
        销毁抢课任务。

        Args:
            id (int): 抢课任务 ID。
        """

        await self._grabbers[id].conductor.cancel()

        del self._grabbers[id]

    async def reset_task(self, id: int) -> None:
        """
        重置抢课任务。

        Args:
            id (int): 抢课任务 ID。
        """

        entry = self._grabbers[id]
        await entry.conductor.cancel()

        entry.conductor = self._create_grabber(entry.task)

    def add_task(self, task: GrabberTask) -> int:
        """
        添加抢课任务。

        Args:
            task (GrabberTask): 待添加的抢课任务。

        Returns:
            int: 抢课任务 ID。
        """

        grabber = self._create_grabber(task)
        entry = GrabberEntry(task=task, conductor=grabber)

        id = self._next_id
        self._grabbers[id] = entry

        self._next_id += 1

        return id

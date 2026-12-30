"""提供抢课工具相关 API。
Modified 2026-12-31 from GDUTMeow/gdut-course-grabber v3.5.1.
"""

from fastapi import APIRouter

from gdut_course_grabber.api.exc import ApiException, entity_not_found_error
from gdut_course_grabber.api.types import ApiResponse, ErrorKind, KeyValuePair
from gdut_course_grabber.context.grabber import grabber_task_manager
from gdut_course_grabber.core.grabber import GrabberStatus, TaskProgress
from gdut_course_grabber.models import Course, GrabberTask
from gdut_course_grabber.utils.grabber import GrabberEntry

router = APIRouter()


def _invalid(message: str, status: int = 400) -> ApiException[None]:
    return ApiException(ApiResponse(error=ErrorKind.VALIDATION, message=message, data=None), status)


def _validate_task(task: GrabberTask) -> None:
    if task.username not in grabber_task_manager.accounts.accounts:
        raise _invalid("请先添加账号")
    if not task.courses:
        raise _invalid("请选择至少一门课程")
    if len({c.id for c in task.courses}) != len(task.courses):
        raise _invalid("请移除重复课程")


def _get_grabber_entry(id: int) -> GrabberEntry:
    try:
        return grabber_task_manager.grabbers[id]
    except KeyError as ex:
        raise entity_not_found_error(id) from ex


def _require_idle(id: int) -> GrabberEntry:
    entry = _get_grabber_entry(id)
    if entry.conductor.status != GrabberStatus.IDLE:
        raise _invalid("请先停止当前任务", 409)
    return entry


@router.get("/")
async def get_tasks() -> ApiResponse[list[KeyValuePair[int, GrabberTask]]]:
    tasks = [
        KeyValuePair(key=key, value=value.task)
        for key, value in grabber_task_manager.grabbers.items()
    ]
    return ApiResponse(data=tasks)


@router.post("/")
async def add_task(task: GrabberTask) -> ApiResponse[int]:
    _validate_task(task)
    return ApiResponse(data=grabber_task_manager.add_task(task))


@router.delete("/{id}")
async def destroy_task(id: int) -> ApiResponse[None]:
    _require_idle(id)
    await grabber_task_manager.destroy_task(id)
    return ApiResponse(data=None)


@router.get("/{id}")
async def get_task(id: int) -> ApiResponse[GrabberTask]:
    return ApiResponse(data=_get_grabber_entry(id).task)


@router.get("/{id}/queue")
async def get_queue(id: int) -> ApiResponse[list[Course]]:
    return ApiResponse(data=_get_grabber_entry(id).conductor.queue)


@router.get("/{id}/status")
async def get_status(id: int) -> ApiResponse[GrabberStatus]:
    return ApiResponse(data=_get_grabber_entry(id).conductor.status)


@router.get("/{id}/progress")
async def get_progress(id: int) -> ApiResponse[TaskProgress]:
    """Reading progress never refreshes the remote session."""
    return ApiResponse(data=_get_grabber_entry(id).conductor.progress)


@router.post("/{id}/reset")
async def reset_task(id: int) -> ApiResponse[None]:
    _require_idle(id)
    await grabber_task_manager.reset_task(id)
    return ApiResponse(data=None)


@router.put("/{id}")
async def update_task(id: int, task: GrabberTask) -> ApiResponse[None]:
    _require_idle(id)
    _validate_task(task)
    await grabber_task_manager.update_task(id, task)
    return ApiResponse(data=None)


@router.post("/{id}/start")
async def start_task(id: int) -> ApiResponse[bool]:
    entry = _get_grabber_entry(id)
    if entry.conductor.expired():
        raise _invalid("已错过计划时间，请修改开始时间")
    if any(
        other.task.username == entry.task.username and other.conductor.status != GrabberStatus.IDLE
        for other in grabber_task_manager.grabbers.values()
        if other is not entry
    ):
        raise _invalid("此账号已有运行或等待中的任务，请先停止该任务", 409)
    return ApiResponse(data=await entry.conductor.start())


@router.post("/{id}/cancel")
async def cancel_task(id: int) -> ApiResponse[bool]:
    return ApiResponse(data=await _get_grabber_entry(id).conductor.cancel())

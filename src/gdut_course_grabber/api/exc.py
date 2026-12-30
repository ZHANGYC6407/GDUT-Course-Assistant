# 课序 · Modified 2026-12-31 from GDUTMeow/gdut-course-grabber v3.5.1
from typing import Generic, TypeVar
from gdut_course_grabber.api.types import ApiResponse, ErrorKind

T = TypeVar("T")


class ApiException(Exception, Generic[T]):
    def __init__(self, inner: ApiResponse[T], status_code: int) -> None:
        self.inner = inner
        self.status_code = status_code


def entity_not_found_error(request: object) -> ApiException[None]:
    return ApiException(ApiResponse(error=ErrorKind.ENTITY_NOT_FOUND,
                                    message="找不到该账号或任务，请刷新页面", data=None), 404)

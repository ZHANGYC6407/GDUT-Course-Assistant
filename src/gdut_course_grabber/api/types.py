# 课序 · Modified 2026-12-31 from GDUTMeow/gdut-course-grabber v3.5.1
from enum import StrEnum, auto
from typing import Generic, TypeVar
from pydantic import BaseModel

T = TypeVar("T")
K = TypeVar("K")
V = TypeVar("V")


class ErrorKind(StrEnum):
    VALIDATION = auto()
    ENTITY_NOT_FOUND = auto()


class ApiResponse(BaseModel, Generic[T]):
    error: ErrorKind | None = None
    message: str = ""
    data: T


class KeyValuePair(BaseModel, Generic[K, V]):
    key: K
    value: V

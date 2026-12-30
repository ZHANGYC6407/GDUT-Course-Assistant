# 课序 · Modified 2026-12-31 from GDUTMeow/gdut-course-grabber v3.5.1
"""Account, passive status and explicit read-only session checks."""
from fastapi import APIRouter
from gdut_course_grabber.api.exc import ApiException
from gdut_course_grabber.api.types import ApiResponse, ErrorKind
from gdut_course_grabber.api.utils.account import AccountDep
from gdut_course_grabber.context.account import account_hub
from gdut_course_grabber.context.grabber import grabber_task_manager
from gdut_course_grabber.models import Account
from gdut_course_grabber.utils.account import AccountEntry
from gdut_course_grabber.utils.eas import EasClient

router = APIRouter()
_pending: set[str] = set()


@router.get("/")
async def get_accounts() -> ApiResponse[list[dict]]:
    return ApiResponse(data=[
        {"username": name, "session": entry.client.session_status}
        for name, entry in account_hub.accounts.items()
    ])


@router.post("/")
async def add_account(account: Account) -> ApiResponse[dict]:
    if account.username in account_hub.accounts or account.username in _pending:
        raise ApiException(ApiResponse(error=ErrorKind.VALIDATION,
                                       message="该账号已添加，请在账号列表中切换", data=None), 409)
    _pending.add(account.username)
    try:
        client = EasClient(account)
        status = await client.preflight()
        account_hub.accounts[account.username] = AccountEntry(account=account, client=client)
        return ApiResponse(data=status)
    finally:
        _pending.discard(account.username)


@router.post("/check")
async def check(account: AccountDep) -> ApiResponse[dict]:
    return ApiResponse(data=await account.client.preflight())


@router.delete("/")
async def remove_account(account: AccountDep) -> ApiResponse[None]:
    name = account.account.username
    if any(e.task.username == name for e in grabber_task_manager.grabbers.values()):
        raise ApiException(ApiResponse(error=ErrorKind.VALIDATION,
                                       message="请先移除该账号的选课任务", data=None), 409)
    account_hub.remove_account(name)
    return ApiResponse(data=None)

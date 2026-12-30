# 课序 · Modified 2026-12-31 from GDUTMeow/gdut-course-grabber v3.5.1
from typing import Annotated
from fastapi import Depends
from gdut_course_grabber.api.exc import entity_not_found_error
from gdut_course_grabber.context.account import account_hub
from gdut_course_grabber.utils.account import AccountEntry


async def _account_parameters(username: str) -> AccountEntry:
    if username not in account_hub.accounts:
        raise entity_not_found_error("account")
    return account_hub.accounts[username]


AccountDep = Annotated[AccountEntry, Depends(_account_parameters)]

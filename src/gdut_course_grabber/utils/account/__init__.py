# 课序 · Modified 2026-12-31 from GDUTMeow/gdut-course-grabber v3.5.1
"""Accounts live only as long as the local process. Never import v3 credentials."""
from dataclasses import dataclass

from gdut_course_grabber.models import Account
from gdut_course_grabber.utils.eas import EasClient


@dataclass(kw_only=True)
class AccountEntry:
    account: Account
    client: EasClient


class AccountHub:
    def __init__(self) -> None:
        self.accounts: dict[str, AccountEntry] = {}

    def remove_account(self, username: str) -> None:
        del self.accounts[username]

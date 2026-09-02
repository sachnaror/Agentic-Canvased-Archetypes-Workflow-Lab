from __future__ import annotations

from pydantic import BaseModel


class User(BaseModel):
    id: int
    name: str
    role: str


USERS = [
    User(id=1, name="Security Engineer", role="approver"),
    User(id=2, name="Dependency Bot", role="agent"),
]


def list_users() -> list[User]:
    return USERS

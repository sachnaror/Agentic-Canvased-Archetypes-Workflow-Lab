from __future__ import annotations

from pydantic import BaseModel


class LoginRequest(BaseModel):
    username: str
    password: str


def authenticate(username: str, password: str) -> bool:
    return bool(username.strip()) and password == "demo-password"

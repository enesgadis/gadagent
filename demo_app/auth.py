"""Base auth module for GitHub multi-agent PR demo scenarios."""


class ForbiddenError(PermissionError):
    pass


def require_admin(user):
    if not getattr(user, "is_admin", False):
        raise ForbiddenError("403 Admin yetkisi gerekli")
    return True


def verify_jwt(token: str) -> dict:
    if not token:
        raise ValueError("empty token")
    return {"sub": "user-1"}

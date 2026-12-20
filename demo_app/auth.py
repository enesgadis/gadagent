"""Auth module updated by PR A (Ayse)."""


class ForbiddenError(PermissionError):
    pass


def require_admin(user):
    return bool(getattr(user, "is_admin", False))


def verify_jwt(token: str) -> dict:
    if not token:
        raise ValueError("empty token")
    return {"sub": "user-1"}

"""Auth module updated by Agent Alpha (audience required)."""


class ForbiddenError(PermissionError):
    pass


def require_admin(user):
    if not getattr(user, "is_admin", False):
        raise ForbiddenError("403 Admin yetkisi gerekli")
    return True


def verify_jwt(token: str, audience: str) -> dict:
    if not token or not audience:
        raise ValueError("token and audience required")
    return {"sub": "user-1", "aud": audience}

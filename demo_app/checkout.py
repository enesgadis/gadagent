"""Base checkout module calling verify_jwt."""

from demo_app.auth import verify_jwt


def standard_checkout(token: str, total: float) -> dict:
    claims = verify_jwt(token)
    return {"user": claims["sub"], "total": total}

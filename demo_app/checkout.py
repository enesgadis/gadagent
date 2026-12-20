"""Checkout module with express_checkout calling 1-arg verify_jwt."""

from demo_app.auth import verify_jwt


def standard_checkout(token: str, total: float) -> dict:
    claims = verify_jwt(token)
    return {"user": claims["sub"], "total": total}


def express_checkout(token: str, total: float) -> dict:
    claims = verify_jwt(token)
    return {"express": True, "user": claims["sub"], "total": total}

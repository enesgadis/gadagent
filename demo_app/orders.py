"""Base orders module calling require_admin."""

from demo_app.auth import require_admin


def list_orders(user):
    require_admin(user)
    return ["ord-101", "ord-102"]

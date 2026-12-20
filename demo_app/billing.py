"""Base billing module for same-file disjoint symbol (TRIZ #1) scenario."""


def calculate_tax(amount: float) -> float:
    return amount * 0.18


def format_invoice_line(item: str, amount: float) -> str:
    return f"{item}: {amount}"

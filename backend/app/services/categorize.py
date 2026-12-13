"""First-pass categories from keywords. The first matching rule wins."""

TRANSFER = "Transfer"
UNCATEGORIZED = "Uncategorized"

RULES: list[tuple[str, tuple[str, ...]]] = [
    (TRANSFER, ("card payment", "payment received", "transfer")),
    ("Income", ("payroll", "direct deposit", "interest paid")),
    ("Housing", ("rent", "mortgage")),
    ("Groceries", ("grocery", "market")),
    ("Dining", ("coffee", "restaurant", "cafe")),
    ("Transport", ("fuel", "transit", "parking")),
    ("Utilities", ("electric", "internet", "water")),
]


def categorize(description: str) -> str:
    text = description.lower()
    for category, keywords in RULES:
        if any(keyword in text for keyword in keywords):
            return category
    return UNCATEGORIZED

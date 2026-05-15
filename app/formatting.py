def format_money(value: int | None) -> str:
    if value is None:
        return "не указан"
    return f"{value:,.0f}".replace(",", " ") + " ₽"


def format_compact_money(value: int | None) -> str:
    if not value:
        return "0 ₽"
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}".replace(".", ",") + " млн ₽"
    if value >= 1000:
        return f"{round(value / 1000)} тыс. ₽"
    return f"{value} ₽"

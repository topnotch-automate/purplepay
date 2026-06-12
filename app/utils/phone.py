def normalize_phone(phone: str) -> str:
    digits = "".join(c for c in phone if c.isdigit())
    if digits.startswith("0"):
        return "233" + digits[1:]
    if not digits.startswith("233") and len(digits) == 9:
        return "233" + digits
    return digits


def phones_match(stored: str, parsed: str | None) -> bool:
    if not parsed:
        return False
    a = normalize_phone(stored)
    b = normalize_phone(parsed)
    return a == b or a[-9:] == b[-9:]

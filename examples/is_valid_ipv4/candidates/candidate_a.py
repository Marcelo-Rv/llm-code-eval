def is_valid_ipv4(address: str) -> bool:
    """Return True if address is a dotted-quad IPv4 address."""
    parts = address.split(".")
    if len(parts) != 4:
        return False
    for part in parts:
        # isascii() matters: str.isdigit() also accepts digits from other scripts.
        if not part or not (part.isascii() and part.isdigit()):
            return False
        if len(part) > 1 and part[0] == "0":
            return False
        if int(part) > 255:
            return False
    return True

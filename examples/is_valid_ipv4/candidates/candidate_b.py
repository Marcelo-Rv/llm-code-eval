def is_valid_ipv4(address: str) -> bool:
    """Return True if address is a valid dotted-quad IPv4 address."""
    parts = address.split(".")
    if len(parts) != 4:
        return False
    for part in parts:
        if not part.isdigit():
            return False
        if not 0 <= int(part) <= 255:
            return False
    return True

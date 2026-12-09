def is_valid_ipv4(address: str) -> bool:
    """Return True if address is a valid IPv4 address."""
    try:
        numbers = eval("[" + address.replace(".", ",") + "]")
    except Exception:
        return False
    return len(numbers) == 4 and all(isinstance(n, int) and 0 <= n <= 255 for n in numbers)

"""Адрес и формат запроса агента."""

from ipaddress import IPv4Address

PORT = 8765
ENDPOINT = "/system"
REPORT_VERSION = 1
TIMEOUT = 5
MAX_REPORT_BYTES = 128 * 1024


def local_address(value: str) -> str:
    try:
        address = IPv4Address(value.strip())
    except ValueError as exc:
        raise ValueError("Укажите IPv4-адрес компьютера.") from exc
    if not address.is_private or address.is_unspecified or address.is_multicast:
        raise ValueError("Укажите IPv4-адрес в локальной сети.")
    return str(address)

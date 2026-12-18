import ipaddress
import socket
from urllib.parse import urlparse


def validate_safe_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"Unsupported URL scheme '{parsed.scheme}'. Only HTTP/HTTPS allowed.")
    host = parsed.hostname
    if not host:
        raise ValueError("URL must contain a valid hostname.")

    lower_host = host.lower()
    if lower_host in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
        raise ValueError("SSRF protection: localhost/loopback addresses are blocked.")

    try:
        ip = ipaddress.ip_address(lower_host)
        _check_ip(ip)
    except ValueError as exc:
        if "SSRF" in str(exc):
            raise
        # Hostname — resolve if possible, skip if offline DNS
        try:
            for info in socket.getaddrinfo(host, None):
                _check_ip(ipaddress.ip_address(info[4][0]))
        except socket.gaierror:
            pass

    return url


def _check_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> None:
    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved:
        raise ValueError(f"SSRF protection: private/internal IP '{ip}' is blocked.")

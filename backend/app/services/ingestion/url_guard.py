import ipaddress
import socket
from urllib.parse import urlparse


BLOCKED_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}


def validate_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Only http and https URLs are allowed")
    if not parsed.hostname:
        raise ValueError("Invalid URL")
    hostname = parsed.hostname.lower()
    if hostname in BLOCKED_HOSTS:
        raise ValueError("URL host is not allowed")
    try:
        ip = ipaddress.ip_address(socket.gethostbyname(hostname))
        if ip.is_private or ip.is_loopback or ip.is_link_local:
            raise ValueError("Private IP addresses are not allowed")
    except socket.gaierror as exc:
        raise ValueError("Could not resolve URL hostname") from exc
    return url

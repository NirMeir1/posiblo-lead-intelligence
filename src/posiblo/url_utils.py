import ipaddress
import re
import socket
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

TRACKING = {"fbclid", "gclid", "dclid", "msclkid", "mc_cid", "mc_eid"}
HOST = re.compile(r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
ESCAPE = re.compile(r"%([0-9a-fA-F]{2})")
UNRESERVED = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~"
NAT64 = (ipaddress.ip_network("64:ff9b::/96"), ipaddress.ip_network("64:ff9b:1::/48"))


def public_ip(value: str) -> bool:
    address = ipaddress.ip_address(value)
    if isinstance(address, ipaddress.IPv6Address):
        if address.ipv4_mapped:
            return public_ip(str(address.ipv4_mapped))
        if address.sixtofour or address.teredo or any(address in network for network in NAT64):
            return False
    if address == ipaddress.ip_address("168.63.129.16"):
        return False
    return address.is_global and not address.is_multicast and not address.is_reserved


def normalize(value: str) -> str:
    value = value.strip()
    if not value or len(value) > 2048 or any(c.isspace() or ord(c) < 32 for c in value) or chr(92) in value:
        raise ValueError("Missing or malformed website URL")
    if value.startswith("//"):
        value = "https:" + value
    elif "://" not in value:
        value = "https://" + value
    parts = urlsplit(value)
    if parts.scheme not in ("http", "https") or parts.username is not None:
        raise ValueError("Only public HTTP(S) URLs without credentials are accepted")
    port = parts.port
    if port is not None and port != {"http": 80, "https": 443}[parts.scheme]:
        raise ValueError("Only standard web ports are accepted")
    host = (parts.hostname or "").rstrip(".").encode("idna").decode("ascii").lower()
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if not HOST.fullmatch(host) or host.rsplit(".", 1)[-1] in {
            "local", "localhost", "internal", "localdomain", "lan", "onion", "invalid"
        } or host.rsplit(".", 1)[-1].isdigit():
            raise ValueError("Invalid or non-public hostname") from None
    else:
        if not public_ip(host):
            raise ValueError("Non-public IP address")
        if address.version == 6:
            host = f"[{address.compressed}]"
    query = urlencode([(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True, max_num_fields=150)
                       if not (k.lower().startswith("utm_") or k.lower() in TRACKING)])
    if re.search(r"%(?![0-9a-fA-F]{2})", parts.path):
        raise ValueError("Malformed URL percent escape")
    path = ESCAPE.sub(lambda match: chr(int(match[1], 16)) if chr(int(match[1], 16)) in UNRESERVED
                      else "%" + match[1].upper(), parts.path or "/")
    path = quote(path, safe="/!$&'()*+,;=:@%")
    return urlunsplit((parts.scheme, host, path, query, ""))


def resolve_public(host: str, port: int) -> list[str]:
    records = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    addresses = list(dict.fromkeys(record[4][0] for record in records))
    if not addresses or any(not public_ip(address) for address in addresses):
        raise ValueError("DNS returned a non-public address")
    return addresses


def shared_host(host: str, shared: list[str]) -> bool:
    return any(host == suffix or host.endswith("." + suffix) for suffix in shared)


def business_key(url: str, shared: list[str]) -> str:
    site = urlsplit(url)
    host = (site.hostname or "").removeprefix("www.")
    # Retain the full route on shared platforms and conservatively on unknown subpaths.
    if shared_host(host, shared) or site.path.strip("/") or site.query:
        return host + site.path.rstrip("/") + ("?" + site.query if site.query else "")
    return host


def same_site(a: str, b: str, shared: list[str]) -> bool:
    left, right = urlsplit(a), urlsplit(b)
    host = (left.hostname or "").removeprefix("www.")
    if host != (right.hostname or "").removeprefix("www."):
        return False
    if not shared_host(host, shared):
        return True
    prefix = left.path.rstrip("/")
    return bool(prefix) and (right.path == prefix or right.path.startswith(prefix + "/"))

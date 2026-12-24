"""Resolve the client IP used for rate-limit keys.

Forwarded headers are used only when the direct peer is in an explicitly
configured trusted-proxy list. No proxy ranges are guessed and wildcards are
rejected during settings validation.
"""

from __future__ import annotations

import ipaddress
from collections.abc import Iterable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fastapi import Request

IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address
IPNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network


def parse_trusted_proxy_ips(values: str | Iterable[str]) -> list[IPNetwork]:
    """Parse configured IPs/CIDRs. Reject wildcard entries."""
    if isinstance(values, str):
        entries = [item.strip() for item in values.split(",") if item.strip()]
    else:
        entries = [str(item).strip() for item in values if str(item).strip()]
    networks: list[IPNetwork] = []
    for entry in entries:
        if "*" in entry:
            raise ValueError("Wildcard trusted proxies are not allowed.")
        network = ipaddress.ip_network(entry, strict=False)
        if network.prefixlen == 0:
            raise ValueError("Wildcard trusted proxies are not allowed.")
        networks.append(network)
    return networks


def _parse_ip(value: str) -> IPAddress | None:
    text = value.strip()
    if not text:
        return None
    if "%" in text:
        text = text.split("%", 1)[0]
    try:
        address = ipaddress.ip_address(text)
    except ValueError:
        return None
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        return address.ipv4_mapped
    return address


def normalize_ip(value: str) -> str:
    """Normalize an IP and unwrap IPv4-mapped IPv6 addresses."""
    address = _parse_ip(value)
    if address is None:
        return value.strip()
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        return str(address.ipv4_mapped)
    return str(address)


def _is_trusted(address: IPAddress | None, networks: list[IPNetwork]) -> bool:
    if address is None:
        return False
    return any(
        address.version == network.version and address in network
        for network in networks
    )


def get_client_ip(
    request: Request, trusted_proxy_ips: str | Iterable[str] = ()
) -> str:
    """Return the rate-limit client IP for a request.

    If no trusted proxies are configured, or the direct peer is not trusted,
    forwarded headers are ignored. When the peer is trusted, the
    X-Forwarded-For chain is walked from right to left while the current hop is
    a trusted proxy. The first untrusted hop is the client.
    """
    peer_raw = request.client.host if request.client else ""
    peer = _parse_ip(peer_raw)
    try:
        networks = parse_trusted_proxy_ips(trusted_proxy_ips)
    except ValueError:
        networks = []

    if not networks or peer is None or not _is_trusted(peer, networks):
        return normalize_ip(peer_raw) if peer_raw else "unknown"

    forwarded_values = request.headers.getlist("x-forwarded-for")
    entries = [
        entry.strip()
        for header in forwarded_values
        for entry in header.split(",")
    ]
    current = peer
    for candidate in reversed(entries):
        if not _is_trusted(current, networks):
            break
        parsed = _parse_ip(candidate)
        if parsed is None:
            break
        current = parsed
    return normalize_ip(str(current))

"""SSDP-based Samsung Frame TV discovery on the local network."""

import asyncio
import socket
import re
import logging
import struct
from concurrent.futures import ThreadPoolExecutor
from typing import AsyncGenerator

import aiohttp

logger = logging.getLogger(__name__)

SSDP_ADDR = "239.255.255.250"
SSDP_PORT = 1900
SSDP_ST = "urn:samsung.com:device:RemoteControlReceiver:1"
SSDP_TIMEOUT = 5  # seconds to listen for responses
TV_INFO_PORT = 8001


def _build_msearch() -> bytes:
    return (
        "M-SEARCH * HTTP/1.1\r\n"
        f"HOST: {SSDP_ADDR}:{SSDP_PORT}\r\n"
        'MAN: "ssdp:discover"\r\n'
        f"MX: {SSDP_TIMEOUT}\r\n"
        f"ST: {SSDP_ST}\r\n"
        "\r\n"
    ).encode()


def _get_local_ip() -> str:
    """Find the local IP that routes to the LAN (not loopback)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "0.0.0.0"


def _parse_ip_from_response(data: str) -> str | None:
    """Extract IP from LOCATION header in SSDP response."""
    match = re.search(r"LOCATION:\s*http://([0-9.]+):", data, re.IGNORECASE)
    return match.group(1) if match else None


def _ssdp_scan() -> list[str]:
    """Blocking SSDP scan — run in a thread. Returns list of candidate IPs."""
    local_ip = _get_local_ip()
    logger.info("SSDP scan from local IP: %s", local_ip)

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
    # Bind outgoing multicast to our LAN interface
    sock.setsockopt(
        socket.IPPROTO_IP,
        socket.IP_MULTICAST_IF,
        socket.inet_aton(local_ip),
    )
    sock.bind((local_ip, 0))
    sock.settimeout(SSDP_TIMEOUT)

    seen: set[str] = set()
    ips: list[str] = []

    try:
        sock.sendto(_build_msearch(), (SSDP_ADDR, SSDP_PORT))
    except OSError as exc:
        logger.error("SSDP send failed: %s", exc)
        sock.close()
        return []

    while True:
        try:
            data, addr = sock.recvfrom(4096)
        except socket.timeout:
            break
        except OSError:
            break

        src_ip = addr[0]
        text = data.decode(errors="ignore")
        location_ip = _parse_ip_from_response(text)
        ip = location_ip or src_ip

        if ip not in seen:
            seen.add(ip)
            ips.append(ip)
            logger.debug("SSDP response from %s", ip)

    sock.close()
    return ips


async def _verify_frame_tv(session: aiohttp.ClientSession, ip: str) -> dict | None:
    """Hit the TV REST API to confirm it's a Frame TV."""
    url = f"http://{ip}:{TV_INFO_PORT}/api/v2/"
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=3)) as resp:
            if resp.status != 200:
                return None
            data = await resp.json(content_type=None)
            device = data.get("device", {})
            if device.get("FrameTVSupport") != "true":
                return None
            return {
                "ip": ip,
                "name": device.get("name") or device.get("modelName") or "Samsung Frame TV",
                "model": device.get("modelName", "Unknown"),
            }
    except Exception as exc:
        logger.debug("Could not verify %s as Frame TV: %s", ip, exc)
        return None


async def discover_frame_tvs() -> AsyncGenerator[dict, None]:
    """
    SSDP-scan the local network and yield verified Samsung Frame TV dicts.
    Each dict: {ip, name, model}
    """
    loop = asyncio.get_event_loop()

    # Run blocking SSDP scan in a thread so it doesn't block the event loop
    with ThreadPoolExecutor(max_workers=1) as executor:
        candidate_ips = await loop.run_in_executor(executor, _ssdp_scan)

    async with aiohttp.ClientSession() as session:
        for ip in candidate_ips:
            result = await _verify_frame_tv(session, ip)
            if result:
                yield result

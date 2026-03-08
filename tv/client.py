"""Samsung Frame TV client — wraps samsungtvws async art API."""

import asyncio
import json
import logging
import os
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)

TOKEN_FILE = "token.json"
APP_NAME = "TVFrameLoader"
TV_PORT = 8001  # NickWaterton fork uses 8001 for both REST and WebSocket
UPLOAD_DELAY = 2.0  # seconds between uploads (TV firmware limitation)


@dataclass
class TVStatus:
    connected: bool = False
    ip: str = ""
    name: str = ""
    model: str = ""
    awaiting_pair: bool = False
    error: str = ""


class TVClient:
    """Singleton wrapper around SamsungTVAsyncArt."""

    def __init__(self):
        self._art = None
        self._status = TVStatus()
        self._mattes: list[dict] = []
        self._lock = asyncio.Lock()

    @property
    def status(self) -> TVStatus:
        return self._status

    def _load_token(self) -> str | None:
        if os.path.exists(TOKEN_FILE):
            try:
                with open(TOKEN_FILE) as f:
                    data = json.load(f)
                    return data.get("token")
            except Exception:
                pass
        return None

    def _save_token(self, token: str) -> None:
        try:
            with open(TOKEN_FILE, "w") as f:
                json.dump({"token": token}, f)
        except Exception as exc:
            logger.warning("Could not save token: %s", exc)

    async def connect(self, ip: str) -> TVStatus:
        async with self._lock:
            self._status = TVStatus()
            self._art = None
            self._mattes = []

            token = self._load_token()

            try:
                from samsungtvws.async_art import SamsungTVAsyncArt

                art = SamsungTVAsyncArt(
                    host=ip,
                    port=TV_PORT,
                    token=token,
                    name=APP_NAME,
                )
                await art.start_listening()

                # Verify Frame TV support
                supported = await art.supported()
                if not supported:
                    self._status = TVStatus(
                        error="This TV does not support Art Mode (not a Frame TV)"
                    )
                    await art.close()
                    return self._status

                # Retrieve and persist token
                new_token = art.token
                if new_token and new_token != token:
                    self._save_token(new_token)
                    logger.info("Saved new TV pairing token")

                self._art = art

                # Get device info for display
                self._status = TVStatus(
                    connected=True,
                    ip=ip,
                    name=await self._get_tv_name(ip),
                    model="",
                )
                logger.info("Connected to Frame TV at %s", ip)

                # Pre-fetch mattes
                self._mattes = await self._fetch_mattes()

            except Exception as exc:
                err = str(exc)
                if "unauthorized" in err.lower() or "not paired" in err.lower():
                    self._status = TVStatus(ip=ip, awaiting_pair=True)
                else:
                    logger.exception("TV connection failed")
                    self._status = TVStatus(error=f"Connection failed: {err}")

            return self._status

    async def _get_tv_name(self, ip: str) -> str:
        try:
            import aiohttp
            url = f"http://{ip}:8001/api/v2/"
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=3)) as r:
                    data = await r.json(content_type=None)
                    device = data.get("device", {})
                    return device.get("name") or device.get("modelName") or "Samsung Frame TV"
        except Exception:
            return "Samsung Frame TV"

    async def _fetch_mattes(self) -> list[dict]:
        if not self._art:
            return []
        try:
            raw = await self._art.get_matte_list(include_colour=True)
            # raw is typically a list of strings like "flexible_polar"
            # or a dict — normalise to [{id, label}]
            result = []
            if isinstance(raw, list):
                for item in raw:
                    if isinstance(item, str):
                        label = item.replace("_", " ").title()
                        result.append({"id": item, "label": label})
                    elif isinstance(item, dict):
                        matte_id = item.get("matte_id") or item.get("id") or str(item)
                        label = item.get("name") or matte_id.replace("_", " ").title()
                        result.append({"id": matte_id, "label": label})
            elif isinstance(raw, dict):
                for matte_id, info in raw.items():
                    if isinstance(info, dict):
                        label = info.get("name") or matte_id.replace("_", " ").title()
                    else:
                        label = matte_id.replace("_", " ").title()
                    result.append({"id": matte_id, "label": label})
            return result or _FALLBACK_MATTES
        except Exception as exc:
            logger.warning("Could not fetch matte list from TV: %s — using fallback", exc)
            return _FALLBACK_MATTES

    async def get_mattes(self) -> list[dict]:
        if not self._mattes and self._art:
            self._mattes = await self._fetch_mattes()
        return self._mattes or _FALLBACK_MATTES

    async def upload_image(self, image_bytes: bytes, matte_id: str) -> str:
        """Upload JPEG bytes to the TV art gallery. Returns content_id."""
        if not self._art:
            raise RuntimeError("Not connected to TV")

        content_id = await self._art.upload(
            image_bytes,
            file_type="JPEG",
            matte=matte_id,
            portrait_matte=matte_id,
        )
        await asyncio.sleep(UPLOAD_DELAY)
        return content_id

    async def disconnect(self) -> None:
        if self._art:
            try:
                await self._art.close()
            except Exception:
                pass
            self._art = None
        self._status = TVStatus()
        self._mattes = []


# Fallback matte list when TV query fails
_FALLBACK_MATTES: list[dict] = [
    {"id": "none", "label": "None"},
    {"id": "flexible_polar", "label": "Flexible Polar"},
    {"id": "flexible_black", "label": "Flexible Black"},
    {"id": "flexible_neutral", "label": "Flexible Neutral"},
    {"id": "modern_polar", "label": "Modern Polar"},
    {"id": "modern_black", "label": "Modern Black"},
    {"id": "modern_apricot", "label": "Modern Apricot"},
    {"id": "shadowbox_polar", "label": "Shadowbox Polar"},
    {"id": "shadowbox_black", "label": "Shadowbox Black"},
    {"id": "modernthin_polar", "label": "Modern Thin Polar"},
    {"id": "modernwide_polar", "label": "Modern Wide Polar"},
]


# Module-level singleton
tv_client = TVClient()

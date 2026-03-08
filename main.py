"""Samsung Frame TV Loader — FastAPI backend."""

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from tv.client import tv_client
from tv.discovery import discover_frame_tvs
from tv.image_prep import prepare_image

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await tv_client.disconnect()


app = FastAPI(title="TV Frame Loader", lifespan=lifespan)


# ── API routes ────────────────────────────────────────────────────────────────


@app.get("/api/status")
async def get_status():
    s = tv_client.status
    return {
        "connected": s.connected,
        "ip": s.ip,
        "name": s.name,
        "model": s.model,
        "awaiting_pair": s.awaiting_pair,
        "error": s.error,
    }


@app.get("/api/discover")
async def discover():
    """Stream discovered Frame TVs as newline-delimited JSON."""
    import json

    async def event_stream() -> AsyncGenerator[bytes, None]:
        async for tv in discover_frame_tvs():
            yield (json.dumps(tv) + "\n").encode()

    return StreamingResponse(event_stream(), media_type="application/x-ndjson")


class ConnectRequest(BaseModel):
    ip: str


@app.post("/api/connect")
async def connect(req: ConnectRequest):
    status = await tv_client.connect(req.ip.strip())
    return {
        "connected": status.connected,
        "ip": status.ip,
        "name": status.name,
        "awaiting_pair": status.awaiting_pair,
        "error": status.error,
    }


@app.get("/api/mattes")
async def get_mattes():
    mattes = await tv_client.get_mattes()
    return {"mattes": mattes}


@app.post("/api/upload")
async def upload_image(
    file: UploadFile = File(...),
    matte_id: str = Form(...),
):
    if not tv_client.status.connected:
        raise HTTPException(status_code=400, detail="Not connected to TV")

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Empty file")

    try:
        jpeg_bytes = prepare_image(raw_bytes)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Image processing failed: {exc}")

    try:
        content_id = await tv_client.upload_image(jpeg_bytes, matte_id)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"TV upload failed: {exc}")

    return {
        "success": True,
        "content_id": content_id,
        "filename": file.filename,
        "matte_id": matte_id,
        "size_bytes": len(jpeg_bytes),
    }


# ── Static files (served last so API routes take precedence) ─────────────────

app.mount("/", StaticFiles(directory="static", html=True), name="static")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

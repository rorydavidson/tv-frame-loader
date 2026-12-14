# TV Frame Loader

> **Work in progress** — expect rough edges.

A local web app for uploading artwork to a Samsung Frame TV with decorative mattes.

## Requirements

- Python 3.11+
- Samsung Frame TV on the same local network
- Git (for installing the TV library)

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Dependencies are declared in `requirements.in` and pinned in `requirements.txt`.
To change one, edit `requirements.in` and re-lock with
`uv pip compile requirements.in -o requirements.txt --python-version 3.12`.

## Run

```bash
.venv/bin/python main.py
```

Then open [http://localhost:8000](http://localhost:8000).

## Usage

1. **Discover** — click "Discover TVs" to scan the local network, or enter your TV's IP manually
2. **Connect** — first connection shows a pairing dialog on the TV; accept it
3. **Drop images** — drag and drop files onto the upload zone (JPEG, PNG, WebP, HEIC accepted)
4. **Pick mattes** — choose a frame/matte per image, or click **Randomize Mattes** to assign one randomly to each file
5. **Upload** — click "Upload All to TV"; images are resized to 3840×2160 and converted to JPEG automatically

## Notes

- The pairing token is saved to `token.json` — subsequent connections won't require re-pairing
- Uploads are sequential with a short delay between each (TV firmware limitation)
- Images are letterboxed/pillarboxed to fit the TV canvas; the matte fills the remaining space

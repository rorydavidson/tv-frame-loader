# Lessons Learned

## Samsung Frame TV API

- The NickWaterton fork of samsungtvws has more robust async art mode than the PyPI version
- Wait 2s between uploads — the TV's embedded system drops connections under load
- Matte IDs from the TV at runtime; never hardcode (firmware varies)
- First connection shows a pairing dialog on the TV; token must be saved to disk immediately
- SSDP ST `urn:samsung.com:device:RemoteControlReceiver:1` is the right service type for Samsung TVs
- `FrameTVSupport: "true"` in the REST `/api/v2/` response confirms art mode capability

# TV Frame Loader — Build Tasks

## Phase 1: Scaffold ✅
- [x] requirements.txt
- [x] main.py (FastAPI app)
- [x] tv/__init__.py

## Phase 2: TV Discovery ✅
- [x] tv/discovery.py — SSDP + REST verification

## Phase 3: TV Client ✅
- [x] tv/client.py — connect, pair, mattes, upload
- [x] Token persistence (token.json)

## Phase 4: Image Processing ✅
- [x] tv/image_prep.py — resize to 3840x2160, JPEG convert

## Phase 5: Frontend ✅
- [x] static/index.html
- [x] static/style.css
- [x] static/app.js

## Phase 6: Polish ✅
- [x] .gitignore
- [x] tasks/todo.md, tasks/lessons.md

## Review

All phases complete. Run with:
  pip install -r requirements.txt
  python main.py
  open http://localhost:8000

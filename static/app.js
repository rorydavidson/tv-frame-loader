// Samsung Frame TV Loader — frontend logic

const API = {
  status:   () => fetch('/api/status').then(r => r.json()),
  discover: () => fetch('/api/discover'),
  connect:  (ip) => fetch('/api/connect', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ip }),
  }).then(r => r.json()),
  mattes:   () => fetch('/api/mattes').then(r => r.json()),
  upload:   (file, matteId) => {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('matte_id', matteId);
    return fetch('/api/upload', { method: 'POST', body: fd }).then(r => r.json());
  },
};

// ── State ────────────────────────────────────────────────────────

let availableMattes = [];   // [{id, label}]
let fileEntries = [];       // [{file, matteId, rowEl, statusEl, selectEl}]
let isConnected = false;
let discoverAbort = null;

// ── DOM refs ─────────────────────────────────────────────────────

const statusDot   = document.getElementById('status-dot');
const statusLabel = document.getElementById('status-label');
const tvSelect    = document.getElementById('tv-select');
const manualIp    = document.getElementById('manual-ip');
const discoverBtn = document.getElementById('discover-btn');
const connectBtn  = document.getElementById('connect-btn');
const connBanner  = document.getElementById('conn-banner');
const dropZone    = document.getElementById('drop-zone');
const fileInput   = document.getElementById('file-input');
const fileSection = document.getElementById('file-section');
const fileList    = document.getElementById('file-list');
const randomizeBtn= document.getElementById('randomize-btn');
const uploadAllBtn= document.getElementById('upload-all-btn');
const clearBtn    = document.getElementById('clear-btn');
const uploadSummary = document.getElementById('upload-summary');

// ── Init ─────────────────────────────────────────────────────────

async function init() {
  const status = await API.status();
  if (status.connected) {
    setConnected(status);
    const { mattes } = await API.mattes();
    availableMattes = mattes;
    updateAllMatteSelects();
  }
}

// ── Connection UI ─────────────────────────────────────────────────

function setStatusDot(state, label) {
  statusDot.className = 'status-dot ' + state;
  statusLabel.textContent = label;
}

function setConnected(status) {
  isConnected = true;
  setStatusDot('connected', status.name || status.ip);
  fileSection.hidden = false;
  connectBtn.textContent = 'Connected';
  connectBtn.disabled = true;
  showBanner(connBanner, 'success', `Connected to ${status.name || status.ip}`);
}

function showBanner(el, type, msg) {
  el.className = `banner ${type}`;
  el.textContent = msg;
}
function hideBanner(el) { el.className = 'banner hidden'; }

discoverBtn.addEventListener('click', async () => {
  discoverBtn.disabled = true;
  discoverBtn.textContent = 'Scanning…';
  tvSelect.innerHTML = '<option value="">Searching…</option>';

  if (discoverAbort) discoverAbort.abort();
  discoverAbort = new AbortController();

  let found = 0;
  try {
    const resp = await fetch('/api/discover', { signal: discoverAbort.signal });
    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buf = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += decoder.decode(value, { stream: true });
      const lines = buf.split('\n');
      buf = lines.pop();
      for (const line of lines) {
        if (!line.trim()) continue;
        try {
          const tv = JSON.parse(line);
          if (found === 0) tvSelect.innerHTML = '';
          const opt = document.createElement('option');
          opt.value = tv.ip;
          opt.textContent = `${tv.name} (${tv.ip})`;
          tvSelect.appendChild(opt);
          found++;
        } catch {}
      }
    }
  } catch (e) {
    if (e.name !== 'AbortError') console.error(e);
  }

  discoverBtn.disabled = false;
  discoverBtn.textContent = 'Discover TVs';

  if (found === 0) {
    tvSelect.innerHTML = '<option value="">No Frame TVs found</option>';
    showBanner(connBanner, 'warning',
      'No TVs found automatically. Enter the TV IP address manually below.');
  }
});

connectBtn.addEventListener('click', async () => {
  const ip = tvSelect.value || manualIp.value.trim();
  if (!ip) {
    showBanner(connBanner, 'error', 'Enter a TV IP address or discover one first.');
    return;
  }

  connectBtn.disabled = true;
  connectBtn.textContent = 'Connecting…';
  setStatusDot('pairing', 'Connecting…');
  hideBanner(connBanner);

  const result = await API.connect(ip);

  if (result.connected) {
    const { mattes } = await API.mattes();
    availableMattes = mattes;
    updateAllMatteSelects();
    setConnected(result);
  } else if (result.awaiting_pair) {
    setStatusDot('pairing', 'Awaiting pair…');
    showBanner(connBanner, 'warning',
      '📺 A pairing request has appeared on your TV. Please accept it, then click Connect again.');
    connectBtn.disabled = false;
    connectBtn.textContent = 'Connect';
  } else {
    setStatusDot('error', 'Error');
    showBanner(connBanner, 'error', result.error || 'Connection failed');
    connectBtn.disabled = false;
    connectBtn.textContent = 'Connect';
  }
});

// ── File drop / pick ──────────────────────────────────────────────

dropZone.addEventListener('dragover', e => {
  e.preventDefault();
  dropZone.classList.add('drag-over');
});
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('drag-over'));
dropZone.addEventListener('drop', e => {
  e.preventDefault();
  dropZone.classList.remove('drag-over');
  addFiles([...e.dataTransfer.files]);
});
dropZone.addEventListener('click', () => fileInput.click());
fileInput.addEventListener('change', () => {
  addFiles([...fileInput.files]);
  fileInput.value = '';
});

function humanSize(bytes) {
  if (bytes < 1024) return bytes + ' B';
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
  return (bytes / 1024 / 1024).toFixed(1) + ' MB';
}

function addFiles(files) {
  const imageFiles = files.filter(f => f.type.startsWith('image/'));
  if (!imageFiles.length) return;

  for (const file of imageFiles) {
    const entry = createFileRow(file);
    fileEntries.push(entry);
    fileList.appendChild(entry.rowEl);
  }

  updateSummary();
}

function createFileRow(file) {
  const row = document.createElement('div');
  row.className = 'file-row';

  // Thumbnail
  const thumb = document.createElement('img');
  thumb.className = 'thumb';
  thumb.alt = '';
  const url = URL.createObjectURL(file);
  thumb.src = url;

  // Info
  const info = document.createElement('div');
  info.className = 'file-info';
  const name = document.createElement('div');
  name.className = 'file-name';
  name.textContent = file.name;
  const meta = document.createElement('div');
  meta.className = 'file-meta';
  meta.textContent = humanSize(file.size);
  info.appendChild(name);
  info.appendChild(meta);

  // Matte select
  const sel = document.createElement('select');
  sel.className = 'matte-select';
  populateMatteSelect(sel);

  // Status indicator
  const statusEl = document.createElement('div');
  statusEl.className = 'file-status';
  statusEl.textContent = '·';

  row.appendChild(thumb);
  row.appendChild(info);
  row.appendChild(sel);
  row.appendChild(statusEl);

  const entry = { file, rowEl: row, selectEl: sel, statusEl, objectUrl: url };
  return entry;
}

function populateMatteSelect(sel) {
  sel.innerHTML = '';
  if (availableMattes.length === 0) {
    const opt = document.createElement('option');
    opt.value = 'none';
    opt.textContent = 'None (connect to load mattes)';
    sel.appendChild(opt);
    return;
  }
  for (const m of availableMattes) {
    const opt = document.createElement('option');
    opt.value = m.id;
    opt.textContent = m.label;
    sel.appendChild(opt);
  }
}

function updateAllMatteSelects() {
  for (const entry of fileEntries) {
    const current = entry.selectEl.value;
    populateMatteSelect(entry.selectEl);
    // Preserve selection if still valid
    if (availableMattes.find(m => m.id === current)) {
      entry.selectEl.value = current;
    }
  }
}

// ── Randomize mattes ──────────────────────────────────────────────

randomizeBtn.addEventListener('click', () => {
  if (availableMattes.length === 0) return;
  for (const entry of fileEntries) {
    const random = availableMattes[Math.floor(Math.random() * availableMattes.length)];
    entry.selectEl.value = random.id;
  }
});

// ── Upload ────────────────────────────────────────────────────────

uploadAllBtn.addEventListener('click', async () => {
  if (!isConnected) {
    showBanner(connBanner, 'error', 'Connect to a TV first.');
    return;
  }
  const pending = fileEntries.filter(e => !e.done && !e.uploading);
  if (!pending.length) return;

  uploadAllBtn.disabled = true;
  randomizeBtn.disabled = true;

  let succeeded = 0;
  let failed = 0;

  for (const entry of pending) {
    entry.uploading = true;
    const spinner = document.createElement('div');
    spinner.className = 'spinner';
    entry.statusEl.textContent = '';
    entry.statusEl.appendChild(spinner);
    entry.rowEl.className = 'file-row';

    const matteId = entry.selectEl.value;
    entry.selectEl.disabled = true;

    try {
      const result = await API.upload(entry.file, matteId);
      if (result.success) {
        entry.statusEl.textContent = '✓';
        entry.rowEl.classList.add('success');
        entry.done = true;
        succeeded++;
        const meta = entry.rowEl.querySelector('.file-meta');
        meta.textContent = `${humanSize(result.size_bytes)} → ${result.content_id}`;
      } else {
        throw new Error(result.detail || 'Upload failed');
      }
    } catch (err) {
      entry.statusEl.textContent = '✗';
      entry.rowEl.classList.add('error');
      entry.selectEl.disabled = false;
      failed++;
      console.error('Upload failed for', entry.file.name, err);
    }
    entry.uploading = false;
    updateSummary(succeeded, failed, pending.length);
  }

  uploadAllBtn.disabled = false;
  randomizeBtn.disabled = false;
  updateSummary();
});

// ── Clear ─────────────────────────────────────────────────────────

clearBtn.addEventListener('click', () => {
  for (const e of fileEntries) URL.revokeObjectURL(e.objectUrl);
  fileEntries = [];
  fileList.innerHTML = '';
  updateSummary();
});

// ── Summary ───────────────────────────────────────────────────────

function updateSummary(succeeded, failed, total) {
  const count = fileEntries.length;
  if (count === 0) {
    uploadSummary.textContent = '';
    return;
  }
  if (succeeded !== undefined) {
    const parts = [`${count} file${count !== 1 ? 's' : ''}`];
    if (succeeded) parts.push(`${succeeded} uploaded`);
    if (failed) parts.push(`${failed} failed`);
    uploadSummary.textContent = parts.join(' · ');
  } else {
    const done = fileEntries.filter(e => e.done).length;
    uploadSummary.textContent = `${count} file${count !== 1 ? 's' : ''}${done ? ` · ${done} uploaded` : ''}`;
  }
}

// ── Boot ──────────────────────────────────────────────────────────

init();

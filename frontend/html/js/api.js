const API_BASE = {
  gateway: '/api/gateway',
  crypto:  '/api/crypto',
};

function getApiKey()  { return localStorage.getItem('api_key'); }
function getUsername() { return localStorage.getItem('username'); }

async function apiFetch(base, path, options = {}) {
  const url = API_BASE[base] + path;
  try {
    const res = await fetch(url, options);
    const data = await res.json().catch(() => ({}));
    return { ok: res.ok, status: res.status, data };
  } catch {
    return { ok: false, status: 0, data: { error: 'Cannot reach server' } };
  }
}

// ── Auth ──────────────────────────────────────────
async function apiLogin(username, password) {
  return apiFetch('gateway', '/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  });
}

async function apiRegister(username, password) {
  return apiFetch('gateway', '/auth/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  });
}

// ── Crypto ────────────────────────────────────────
async function apiGenerateCryptoKey() {
  return apiFetch('crypto', '/generate-key', {
    method: 'POST',
    headers: { 'X-API-Key': getApiKey() },
  });
}

async function apiKeyStatus() {
  return apiFetch('crypto', '/key-status', {
    headers: { 'X-API-Key': getApiKey() },
  });
}

async function apiEncrypt(plaintext) {
  return apiFetch('crypto', '/encrypt', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-API-Key': getApiKey() },
    body: JSON.stringify({ plaintext }),
  });
}

async function apiDecrypt(ciphertext_b64) {
  return apiFetch('crypto', '/decrypt', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-API-Key': getApiKey() },
    body: JSON.stringify({ ciphertext_b64 }),
  });
}

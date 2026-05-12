document.addEventListener('DOMContentLoaded', () => {
  if (!getApiKey()) { window.location.href = 'index.html'; return; }

  const username = getUsername();
  document.getElementById('user-name').textContent = username;
  document.getElementById('user-key').textContent  = getApiKey().substring(0, 12) + '...';
  document.querySelectorAll('.user-avatar').forEach(el => {
    el.textContent = username.charAt(0).toUpperCase();
  });

  document.querySelectorAll('.nav-item').forEach(item => {
    item.addEventListener('click', () => navigateTo(item.dataset.section));
  });

  document.getElementById('btn-logout').addEventListener('click', () => {
    localStorage.clear();
    window.location.href = 'index.html';
  });

  navigateTo('crypto');
  initCryptoSection();
});

// ── Navigation ───────────────────────────────────────────────────────────────
function navigateTo(section) {
  document.querySelectorAll('.section').forEach(s => s.classList.remove('active'));
  document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
  document.getElementById(`section-${section}`)?.classList.add('active');
  document.querySelector(`.nav-item[data-section="${section}"]`)?.classList.add('active');

  const titles = {
    crypto: ['Enkripsi & Dekripsi', 'Enkripsi teks menggunakan AES-256-GCM'],
  };
  const [title, sub] = titles[section] || ['', ''];
  document.getElementById('topbar-title').textContent = title;
  document.getElementById('topbar-sub').textContent   = sub;
}

// ── Toast ────────────────────────────────────────────────────────────────────
function showToast(msg, type = 'success') {
  const container = document.getElementById('toast-container');
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  toast.textContent = msg;
  container.appendChild(toast);
  setTimeout(() => toast.remove(), 3500);
}

// ── Copy ─────────────────────────────────────────────────────────────────────
function copyText(text) {
  navigator.clipboard.writeText(text)
    .then(() => showToast('Disalin ke clipboard!'))
    .catch(() => showToast('Gagal menyalin', 'error'));
}

// ── Crypto Section ────────────────────────────────────────────────────────────
function initCryptoSection() {
  const btnGenerate = document.getElementById('btn-generate-aes');
  const statusDot   = document.getElementById('aes-status-dot');
  const statusText  = document.getElementById('aes-status-text');
  const statusSub   = document.getElementById('aes-status-sub');
  const alertCrypto = document.getElementById('alert-crypto');

  // Tab switching
  document.querySelectorAll('.crypto-tab').forEach(tab => {
    tab.addEventListener('click', () => {
      document.querySelectorAll('.crypto-tab').forEach(t => t.classList.remove('active'));
      document.querySelectorAll('.crypto-pane').forEach(p => p.classList.remove('active'));
      tab.classList.add('active');
      document.getElementById(tab.dataset.tab).classList.add('active');
    });
  });

  async function loadKeyStatus() {
    const { ok, data } = await apiKeyStatus();
    if (ok && data.has_key) {
      statusDot.className   = 'status-dot active';
      statusText.textContent = 'AES-256 key aktif';
      statusSub.textContent  = 'Dibuat: ' + new Date(data.created_at).toLocaleString('id-ID');
      btnGenerate.textContent = '🔄 Rotate Key';
    } else {
      statusDot.className   = 'status-dot inactive';
      statusText.textContent = 'Belum ada AES key';
      statusSub.textContent  = 'Generate key terlebih dahulu sebelum mengenkripsi';
      btnGenerate.textContent = '🔑 Generate AES Key';
    }
  }

  btnGenerate.addEventListener('click', async () => {
    alertCrypto.className = 'alert';
    btnGenerate.disabled = true;
    const { ok, data } = await apiGenerateCryptoKey();
    btnGenerate.disabled = false;
    if (!ok) {
      alertCrypto.textContent = data.error || 'Gagal generate key.';
      alertCrypto.className = 'alert alert-danger show';
      return;
    }
    showToast(data.message.includes('rotated') ? 'AES key berhasil di-rotate!' : 'AES key berhasil dibuat!');
    loadKeyStatus();
  });

  // Encrypt
  document.getElementById('form-encrypt').addEventListener('submit', async (e) => {
    e.preventDefault();
    const plaintext = document.getElementById('input-plaintext').value.trim();
    if (!plaintext) { showToast('Teks tidak boleh kosong.', 'error'); return; }

    const btn = e.target.querySelector('button[type=submit]');
    btn.disabled = true; btn.textContent = 'Mengenkripsi...';
    const { ok, data } = await apiEncrypt(plaintext);
    btn.disabled = false; btn.textContent = '🔒 Enkripsi';

    if (!ok) { showToast(data.error || 'Enkripsi gagal.', 'error'); return; }

    document.getElementById('output-ciphertext').value = data.ciphertext_b64;
    document.getElementById('encrypt-result').style.display = 'block';
    document.getElementById('encrypt-placeholder').style.display = 'none';
    showToast('Teks berhasil dienkripsi!');
  });

  document.getElementById('btn-copy-cipher').addEventListener('click', () => {
    copyText(document.getElementById('output-ciphertext').value);
  });

  // Decrypt
  document.getElementById('form-decrypt').addEventListener('submit', async (e) => {
    e.preventDefault();
    const ciphertext = document.getElementById('input-ciphertext').value.trim();
    if (!ciphertext) { showToast('Ciphertext tidak boleh kosong.', 'error'); return; }

    const btn = e.target.querySelector('button[type=submit]');
    btn.disabled = true; btn.textContent = 'Mendekripsi...';
    const { ok, data } = await apiDecrypt(ciphertext);
    btn.disabled = false; btn.textContent = '🔓 Dekripsi';

    if (!ok) {
      showToast(data.error || 'Dekripsi gagal — ciphertext tidak valid atau key salah.', 'error');
      document.getElementById('decrypt-result').style.display = 'none';
      return;
    }

    document.getElementById('output-plaintext').value = data.plaintext;
    document.getElementById('decrypt-result').style.display = 'block';
    document.getElementById('decrypt-placeholder').style.display = 'none';
    showToast('Teks berhasil didekripsi!');
  });

  document.getElementById('btn-copy-plain').addEventListener('click', () => {
    copyText(document.getElementById('output-plaintext').value);
  });

  document.querySelector('.nav-item[data-section="crypto"]')
    .addEventListener('click', loadKeyStatus);
  loadKeyStatus();
}

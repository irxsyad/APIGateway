document.addEventListener('DOMContentLoaded', () => {
  if (getApiKey()) {
    window.location.href = 'dashboard.html';
    return;
  }

  const tabLogin    = document.getElementById('tab-login');
  const tabRegister = document.getElementById('tab-register');
  const formLogin   = document.getElementById('form-login');
  const formReg     = document.getElementById('form-register');
  const alertLogin  = document.getElementById('alert-login');
  const alertReg    = document.getElementById('alert-register');

  function switchTab(active) {
    tabLogin.classList.toggle('active', active === 'login');
    tabRegister.classList.toggle('active', active === 'register');
    formLogin.style.display = active === 'login' ? 'block' : 'none';
    formReg.style.display   = active === 'register' ? 'block' : 'none';
    hideAlert(alertLogin);
    hideAlert(alertReg);
  }

  tabLogin.addEventListener('click', () => switchTab('login'));
  tabRegister.addEventListener('click', () => switchTab('register'));

  function showAlert(el, msg, type = 'danger') {
    el.textContent = msg;
    el.className = `alert alert-${type} show`;
  }

  function hideAlert(el) {
    el.className = 'alert';
  }

  function setLoading(btn, loading) {
    btn.disabled = loading;
    btn.innerHTML = loading
      ? '<span class="spinner"></span> Memproses...'
      : btn.dataset.label;
  }

  // ── Login ──
  formLogin.addEventListener('submit', async (e) => {
    e.preventDefault();
    hideAlert(alertLogin);
    const btn      = formLogin.querySelector('button[type=submit]');
    const username = document.getElementById('username').value.trim();
    const password = document.getElementById('password').value;

    if (!username || !password) {
      showAlert(alertLogin, 'Username dan password wajib diisi.');
      return;
    }

    setLoading(btn, true);
    const { ok, data } = await apiLogin(username, password);
    setLoading(btn, false);

    if (!ok) {
      showAlert(alertLogin, data.error || 'Login gagal.');
      return;
    }

    localStorage.setItem('api_key',  data.api_key);
    localStorage.setItem('username', data.username);
    localStorage.setItem('expires_at', data.expires_at);
    window.location.href = 'dashboard.html';
  });

  // ── Register ──
  formReg.addEventListener('submit', async (e) => {
    e.preventDefault();
    hideAlert(alertReg);
    const btn      = formReg.querySelector('button[type=submit]');
    const username = document.getElementById('reg_username').value.trim();
    const password = document.getElementById('reg_password').value;
    const confirm  = document.getElementById('reg_confirm').value;

    if (!username || !password) {
      showAlert(alertReg, 'Username dan password wajib diisi.');
      return;
    }
    if (password.length < 8) {
      showAlert(alertReg, 'Password minimal 8 karakter.');
      return;
    }
    if (password !== confirm) {
      showAlert(alertReg, 'Konfirmasi password tidak cocok.');
      return;
    }

    setLoading(btn, true);
    const { ok, data } = await apiRegister(username, password);
    setLoading(btn, false);

    if (!ok) {
      showAlert(alertReg, data.error || 'Registrasi gagal.');
      return;
    }

    showAlert(alertReg, `Akun berhasil dibuat! API key Anda: ${data.api_key.substring(0, 16)}...`, 'success');
    localStorage.setItem('api_key',  data.api_key);
    localStorage.setItem('username', data.username);
    localStorage.setItem('expires_at', data.expires_at);
    setTimeout(() => { window.location.href = 'dashboard.html'; }, 1200);
  });
});

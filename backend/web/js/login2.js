function setMode(mode) {
  var pill = document.getElementById('toggle-pill');
  var toggle = document.getElementById('mode-toggle');
  var tabLogin = document.getElementById('tab-login');
  var tabSignup = document.getElementById('tab-signup');
  var faces = {
    login: document.getElementById('login-face'),
    signup: document.getElementById('signup-face'),
    forgot: document.getElementById('forgot-face'),
    reset: document.getElementById('reset-face'),
  };

  Object.keys(faces).forEach(function (key) {
    if (faces[key]) faces[key].classList.toggle('hidden', key !== mode);
  });

  if (mode === 'login' || mode === 'signup') {
    toggle.classList.remove('hidden');
    if (mode === 'login') {
      pill.style.transform = 'translateX(0)';
      tabLogin.classList.add('text-white');
      tabLogin.classList.remove('text-brandGray');
      tabSignup.classList.add('text-brandGray');
      tabSignup.classList.remove('text-white');
    } else {
      pill.style.transform = 'translateX(100%)';
      tabSignup.classList.add('text-white');
      tabSignup.classList.remove('text-brandGray');
      tabLogin.classList.add('text-brandGray');
      tabLogin.classList.remove('text-white');
    }
  } else {
    toggle.classList.add('hidden');
  }
}

function togglePass(id, btn) {
  const input = document.getElementById(id);
  if (input.type === 'password') {
    input.type = 'text';
    btn.innerText = 'Hide';
  } else {
    input.type = 'password';
    btn.innerText = 'Show';
  }
}

function setStatus(id, message, isError) {
  const el = document.getElementById(id);
  if (!el) return;
  el.textContent = message || '';
  el.classList.toggle('text-red-500', !!isError);
  el.classList.toggle('text-emerald-600', !isError);
}

var apiRequest = CareerCoachAPI.apiRequest;

function withBusyButton(form, fn) {
  return async function (e) {
    if (e && e.preventDefault) e.preventDefault();
    const btn = form.querySelector('button[type="submit"]');
    const originalText = btn ? btn.textContent : null;
    if (btn) {
      btn.disabled = true;
      btn.textContent = 'Please wait…';
    }
    try {
      await fn(e);
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.textContent = originalText;
      }
    }
  };
}

function normalizeAndValidateEmail(raw) {
  const email = (raw || '').trim().toLowerCase();
  if (!email || email.indexOf(' ') !== -1) return null;
  const parts = email.split('@');
  if (parts.length !== 2) return null;
  const local = parts[0];
  const domain = parts[1];
  if (!local || local.length > 64 || local.startsWith('.') || local.endsWith('.') || local.indexOf('..') !== -1) {
    return null;
  }
  if (!/^[a-z0-9.!#$%&'*+/=?^_`{|}~-]+$/.test(local)) return null;
  if (!domain || domain.length > 253 || domain.indexOf('..') !== -1 || domain.indexOf('.') === -1) {
    return null;
  }
  const labels = domain.split('.');
  const labelRe = /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/;
  if (labels.some(function (l) { return !labelRe.test(l); })) return null;
  const tld = labels[labels.length - 1];
  const primary = labels[labels.length - 2];
  if (!/^[a-z]{2,24}$/.test(tld) || primary.length < 2) return null;
  return email;
}

(function () {
  // Send people back to the server-rendered page they were trying to open, else their profile.
  function postLoginUrl() {
    var next = new URLSearchParams(window.location.search).get('next');
    return next && next.indexOf('/app/') === 0 ? next : '/app/profile';
  }

  const loginForm = document.getElementById('login-form');
  if (loginForm) {
    loginForm.addEventListener('submit', withBusyButton(loginForm, async function (e) {
      e.preventDefault();
      setStatus('login-status', '');
      const email = normalizeAndValidateEmail(document.getElementById('login-email').value);
      const password = document.getElementById('login-pass').value;
      if (!email) {
        setStatus('login-status', 'Please enter a valid email address with a real domain (e.g. name@example.com).', true);
        return;
      }
      if (!password) {
        setStatus('login-status', 'Please enter your password.', true);
        return;
      }
      try {
        const data = await apiRequest('/auth/login', {
          method: 'POST',
          body: JSON.stringify({ email: email, password: password }),
        });
        CareerCoachAPI.setToken(data.access_token);
        setStatus('login-status', 'Logged in! Redirecting…', false);
        try { sessionStorage.setItem('careercoach_flash', 'Logged in successfully.'); } catch (err) {}
        setTimeout(function () { window.location.href = postLoginUrl(); }, 450);
      } catch (err) {
        setStatus('login-status', err.message || 'Invalid email or password.', true);
      }
    }));
  }

  const NAME_PATTERN = /^[A-Za-z]+([ '-][A-Za-z]+)*$/;

  const signupForm = document.getElementById('signup-form');
  if (signupForm) {
    signupForm.addEventListener('submit', withBusyButton(signupForm, async function (e) {
      e.preventDefault();
      setStatus('signup-status', '');
      const firstName = document.getElementById('signup-first-name').value.trim();
      const lastName = document.getElementById('signup-last-name').value.trim();
      const email = normalizeAndValidateEmail(document.getElementById('signup-email').value);
      const password = document.getElementById('signup-pass').value;

      if (!NAME_PATTERN.test(firstName) || !NAME_PATTERN.test(lastName)) {
        setStatus('signup-status', 'First and last name must contain alphabets only.', true);
        return;
      }
      if (!email) {
        setStatus('signup-status', 'Please enter a valid email address with a real domain (e.g. name@example.com).', true);
        return;
      }
      if (password.length < 8) {
        setStatus('signup-status', 'Password must be at least 8 characters.', true);
        return;
      }
      const username = (email.split('@')[0] + '-' + Math.random().toString(36).slice(2, 6)).toLowerCase();
      try {
        const data = await apiRequest('/auth/register', {
          method: 'POST',
          body: JSON.stringify({
            username: username,
            full_name: (firstName + ' ' + lastName).trim(),
            email: email,
            password: password,
            user_type: 'student',
          }),
        });
        CareerCoachAPI.setToken(data.access_token);
        setStatus('signup-status', 'Account created! Redirecting…', false);
        try { sessionStorage.setItem('careercoach_flash', 'Account created! Welcome to CareerCoach.'); } catch (err) {}
        setTimeout(function () { window.location.href = postLoginUrl(); }, 450);
      } catch (err) {
        setStatus('signup-status', err.message || 'Could not create account.', true);
      }
    }));
  }

  const forgotForm = document.getElementById('forgot-form');
  if (forgotForm) {
    forgotForm.addEventListener('submit', withBusyButton(forgotForm, async function (e) {
      e.preventDefault();
      const email = normalizeAndValidateEmail(document.getElementById('forgot-email').value);
      if (!email) {
        setStatus('forgot-status', 'Please enter a valid email address with a real domain (e.g. name@example.com).', true);
        return;
      }
      try {
        await apiRequest('/auth/forgot-password', {
          method: 'POST',
          body: JSON.stringify({ email: email }),
        });
        setStatus('forgot-status', 'If that email is registered, a reset link has been sent.', false);
      } catch (err) {
        setStatus('forgot-status', err.message, true);
      }
    }));
  }

  const resetForm = document.getElementById('reset-form');
  const resetToken = new URLSearchParams(window.location.search).get('token');
  if (resetForm) {
    resetForm.addEventListener('submit', withBusyButton(resetForm, async function (e) {
      e.preventDefault();
      const newPassword = document.getElementById('reset-pass').value;
      try {
        await apiRequest('/auth/reset-password', {
          method: 'POST',
          body: JSON.stringify({ token: resetToken, new_password: newPassword }),
        });
        setStatus('reset-status', 'Password updated. Redirecting to log in…', false);
        setTimeout(function () { window.location.href = 'login2.html'; }, 1500);
      } catch (err) {
        setStatus('reset-status', err.message, true);
      }
    }));
  }

  setMode(resetToken ? 'reset' : 'login');
})();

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
      const email = document.getElementById('login-email').value.trim();
      const password = document.getElementById('login-pass').value;
      try {
        const data = await apiRequest('/auth/login', {
          method: 'POST',
          body: JSON.stringify({ email: email, password: password }),
        });
        CareerCoachAPI.setToken(data.access_token);
        window.location.href = postLoginUrl();
      } catch (err) {
        setStatus('login-status', err.message, true);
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
      const email = document.getElementById('signup-email').value.trim();
      const password = document.getElementById('signup-pass').value;

      if (!NAME_PATTERN.test(firstName) || !NAME_PATTERN.test(lastName)) {
        setStatus('signup-status', 'First and last name must contain alphabets only.', true);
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
        window.location.href = postLoginUrl();
      } catch (err) {
        setStatus('signup-status', err.message, true);
      }
    }));
  }

  const forgotForm = document.getElementById('forgot-form');
  if (forgotForm) {
    forgotForm.addEventListener('submit', withBusyButton(forgotForm, async function (e) {
      e.preventDefault();
      const email = document.getElementById('forgot-email').value.trim();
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

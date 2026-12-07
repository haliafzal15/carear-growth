var CareerCoachAPI = (function () {
  var TOKEN_KEY = 'careercoach_token';

  function getToken() {
    try { return localStorage.getItem(TOKEN_KEY); } catch (err) { return null; }
  }

  function setToken(token) {
    try { localStorage.setItem(TOKEN_KEY, token); } catch (err) {}
  }

  function clearToken() {
    try { localStorage.removeItem(TOKEN_KEY); } catch (err) {}
  }

  // ---------- Global loading bar (shown automatically around every apiRequest) ----------
  var pendingRequests = 0;
  var barEl = null;

  function ensureBar() {
    if (barEl || !document.body) return barEl;
    var style = document.createElement('style');
    style.textContent =
      '#cc-global-loader{position:fixed;top:0;left:0;height:3px;width:0%;z-index:9999;' +
      'background:#121826;box-shadow:0 0 8px rgba(18,24,38,0.5);opacity:0;' +
      'transition:width 0.25s ease,opacity 0.2s ease;pointer-events:none;}' +
      '#cc-global-loader.cc-active{opacity:1;width:70%;}' +
      '@keyframes cc-spin{to{transform:rotate(360deg);}}' +
      '.cc-inline-spinner{width:2.5rem;height:2.5rem;border-radius:9999px;' +
      'border:3px solid #E9ECF0;border-top-color:#121826;animation:cc-spin 0.8s linear infinite;' +
      'margin:1.5rem auto;}';
    document.head.appendChild(style);
    barEl = document.createElement('div');
    barEl.id = 'cc-global-loader';
    document.body.appendChild(barEl);
    return barEl;
  }

  function showGlobalLoader() {
    pendingRequests += 1;
    var el = ensureBar();
    if (el) el.classList.add('cc-active');
  }

  function hideGlobalLoader() {
    pendingRequests = Math.max(0, pendingRequests - 1);
    if (pendingRequests === 0 && barEl) {
      barEl.classList.remove('cc-active');
    }
  }

  // ---------- Inline spinner helper for a page's main content container ----------
  function showInlineLoader(container) {
    if (!container) return;
    if (!container.dataset) container.dataset = {};
    container.dataset.ccPrevContent = container.innerHTML;
    container.innerHTML = '<div class="cc-inline-spinner"></div>';
  }

  function hideInlineLoader(container) {
    if (!container) return;
    // No-op: callers replace the container's content with real data right after
    // fetching, so we simply clear the marker used by showInlineLoader.
    if (container.dataset) delete container.dataset.ccPrevContent;
  }

  var AUTH_PUBLIC_PATHS = ['/auth/login', '/auth/register', '/auth/forgot-password', '/auth/reset-password'];

  function isPublicAuthPath(path) {
    return AUTH_PUBLIC_PATHS.some(function (prefix) { return path.indexOf(prefix) === 0; });
  }

  async function apiRequest(path, options) {
    var opts = options || {};
    var isAuthPath = isPublicAuthPath(path);
    var token = isAuthPath ? null : getToken();
    var headers = Object.assign({ 'Content-Type': 'application/json' }, opts.headers || {});
    if (token) headers['Authorization'] = 'Bearer ' + token;

    var controller = !opts.signal && opts.timeoutMs ? new AbortController() : null;
    var timeoutId = controller ? setTimeout(function () { controller.abort(); }, opts.timeoutMs) : null;
    var fetchOptions = Object.assign({}, opts, {
      headers: headers,
      signal: opts.signal || (controller ? controller.signal : undefined),
    });
    delete fetchOptions.timeoutMs;

    showGlobalLoader();
    try {
      var res;
      try {
        res = await fetch(path, fetchOptions);
      } catch (fetchErr) {
        if (fetchErr && fetchErr.name === 'AbortError') {
          throw new Error('Request timed out. Please try again.');
        }
        throw fetchErr;
      }
      if (res.status === 401 && !isAuthPath && (token || window.CC_SSR) && window.location.pathname.indexOf('login2.html') === -1) {
        window.location.href = '/html/login2.html';
        throw new Error('Not authenticated');
      }
      var data = null;
      try { data = await res.json(); } catch (err) {}
      if (!res.ok) {
        var detail = data && data.detail;
        var message = Array.isArray(detail) ? detail.map(function (d) { return d.msg; }).join(', ') : (detail || 'Something went wrong.');
        throw new Error(message);
      }
      return data;
    } finally {
      if (timeoutId) clearTimeout(timeoutId);
      hideGlobalLoader();
    }
  }

  // ---------- Sidebar identity (shared across every page's sidebar/topbar) ----------
  // Reads the real logged-in user from the backend (/auth/me) rather than guessing from
  // localStorage, so the name/initials shown are never a leftover placeholder.
  function getInitials(name) {
    if (!name) return '?';
    var parts = name.trim().split(/\s+/);
    var first = parts[0] ? parts[0][0] : '';
    var last = parts.length > 1 ? parts[parts.length - 1][0] : '';
    return (first + last).toUpperCase() || '?';
  }

  function renderSidebarIdentity(user) {
    var sidebarUserName = document.getElementById('sidebarUserName');
    var sidebarUserEmail = document.getElementById('sidebarUserEmail');
    var sidebarAvatarInitials = document.getElementById('sidebarAvatarInitials');
    var topbarAvatarInitials = document.getElementById('topbarAvatarInitials');
    var initials = getInitials(user.name);
    if (sidebarUserName) sidebarUserName.textContent = user.name || 'Guest';
    if (sidebarUserEmail) sidebarUserEmail.textContent = user.email || 'Not signed in';
    if (sidebarAvatarInitials) sidebarAvatarInitials.textContent = initials;
    if (topbarAvatarInitials) topbarAvatarInitials.textContent = initials;
    return user;
  }

  async function initSidebarIdentity() {
    var signOutBtn = document.getElementById('signOutBtn');
    if (signOutBtn) {
      signOutBtn.addEventListener('click', function () {
        clearToken();
        window.location.href = 'login2.html';
      });
    }
    if (!getToken()) {
      return renderSidebarIdentity({ name: 'Guest', email: 'Not signed in' });
    }
    try {
      var me = await apiRequest('/auth/me');
      return renderSidebarIdentity({ name: me.full_name, email: me.email });
    } catch (err) {
      return renderSidebarIdentity({ name: 'Guest', email: 'Not signed in' });
    }
  }

  // Non-blocking message that replaces window.alert(); styled by .cc-toast in base.css.
  var toastTimer;
  function toast(message, isError) {
    var el = document.getElementById('cc-toast');
    if (!el) {
      el = document.createElement('div');
      el.id = 'cc-toast';
      el.setAttribute('role', 'status');
      el.setAttribute('aria-live', 'polite');
      document.body.appendChild(el);
    }
    el.textContent = message;
    el.className = 'cc-toast' + (isError ? ' cc-toast-error' : '');
    // Force a reflow so the transition replays when toasts fire back to back.
    void el.offsetWidth;
    el.classList.add('cc-toast-show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.classList.remove('cc-toast-show'); }, 3500);
  }

  function confirmDialog(message) {
    return new Promise(function (resolve) {
      var overlay = document.createElement('div');
      overlay.className = 'cc-confirm-overlay';
      
      var escapeHtml = function (text) {
        return String(text).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
      };
      
      overlay.innerHTML = 
        '<div class="cc-confirm-modal">' +
          '<h3 class="cc-confirm-title">Are you sure?</h3>' +
          '<p class="cc-confirm-message">' + escapeHtml(message) + '</p>' +
          '<div class="cc-confirm-actions">' +
            '<button type="button" class="cc-btn-cancel">Cancel</button>' +
            '<button type="button" class="cc-btn-confirm">Delete</button>' +
          '</div>' +
        '</div>';
      
      document.body.appendChild(overlay);
      
      function close(result) {
        overlay.classList.add('cc-confirm-closing');
        setTimeout(function () {
          if (overlay.parentNode) overlay.parentNode.removeChild(overlay);
          resolve(result);
        }, 200);
      }
      
      overlay.querySelector('.cc-btn-cancel').addEventListener('click', function () { close(false); });
      overlay.querySelector('.cc-btn-confirm').addEventListener('click', function () { close(true); });
      
      // Force layout for animation
      void overlay.offsetWidth;
      overlay.classList.add('cc-confirm-show');
    });
  }

  return {
    toast: toast,
    confirm: confirmDialog,
    apiRequest: apiRequest,
    getToken: getToken,
    setToken: setToken,
    clearToken: clearToken,
    showInlineLoader: showInlineLoader,
    hideInlineLoader: hideInlineLoader,
    initSidebarIdentity: initSidebarIdentity,
    getInitials: getInitials,
  };
})();

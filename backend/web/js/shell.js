// Behavior shared by every server-rendered app page: off-canvas sidebar + sign out.
(function () {
  var sidebar = document.getElementById('sidebar');
  var overlay = document.getElementById('sidebar-overlay');
  var openBtn = document.getElementById('sidebar-toggle');
  var closeBtn = document.getElementById('sidebar-close');
  var nav = document.getElementById('sidebar-nav');

  function openSidebar() {
    sidebar.classList.add('sidebar-open');
    overlay.classList.add('overlay-visible');
    document.body.style.overflow = 'hidden';
  }
  function closeSidebar() {
    sidebar.classList.remove('sidebar-open');
    overlay.classList.remove('overlay-visible');
    document.body.style.overflow = '';
  }

  if (openBtn) openBtn.addEventListener('click', openSidebar);
  if (closeBtn) closeBtn.addEventListener('click', closeSidebar);
  if (overlay) overlay.addEventListener('click', closeSidebar);
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeSidebar(); });
  window.addEventListener('resize', function () { if (window.innerWidth >= 1024) closeSidebar(); });
  if (nav) {
    nav.querySelectorAll('a').forEach(function (link) {
      link.addEventListener('click', function () { if (window.innerWidth < 1024) closeSidebar(); });
    });
  }

  var signOutBtn = document.getElementById('signOutBtn');
  if (signOutBtn) {
    signOutBtn.addEventListener('click', function () {
      // Clear the server session cookie and the token the client-side AI calls use.
      fetch('/auth/logout', { method: 'POST', credentials: 'same-origin' }).finally(function () {
        if (window.CareerCoachAPI) CareerCoachAPI.clearToken();
        window.location.href = '/html/login2.html';
      });
    });
  }

  // Mobile Topbar Dynamic Back Button
  var bannerBackLink = document.querySelector('.page-banner a[href]');
  if (bannerBackLink && openBtn) {
    var backBtn = document.createElement('a');
    backBtn.href = bannerBackLink.href;
    backBtn.className = 'p-2 text-brandDark flex items-center';
    backBtn.innerHTML = '<svg class="w-6 h-6" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M15 19l-7-7 7-7"/></svg>';
    backBtn.setAttribute('aria-label', 'Go back');
    var group = document.createElement('div');
    group.className = 'flex items-center';
    openBtn.parentNode.replaceChild(group, openBtn);
    group.appendChild(openBtn);
    group.appendChild(backBtn);
  }

  // Flash message toast queued before page navigation
  try {
    var flash = sessionStorage.getItem('careercoach_flash');
    if (flash) {
      sessionStorage.removeItem('careercoach_flash');
      if (window.CareerCoachAPI && window.CareerCoachAPI.toast) {
        CareerCoachAPI.toast(flash);
      }
    }
  } catch (err) {}
})();

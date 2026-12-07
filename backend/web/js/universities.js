// The university list, filters and paging are rendered by the server (templates/universities.html).
// This script only handles what must run in the browser: the saved list (kept in localStorage)
// and the AI-recommended mode (calls the AI endpoint).
(function () {
  const savedKey = 'careercoach_saved_universities';
  const cacheKey = 'careercoach_university_cache'; // id -> {name, logo}, so chips can show names for universities on other pages

  function readJson(key, fallback) {
    try { return JSON.parse(localStorage.getItem(key) || ''); } catch (err) { return fallback; }
  }
  function writeJson(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch (err) {}
  }
  const getSaved = function () { const v = readJson(savedKey, []); return Array.isArray(v) ? v : []; };
  const setSaved = function (list) { writeJson(savedKey, list); };

  function escapeHtml(str) {
    return String(str == null ? '' : str).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function initials(name) {
    return name.split(' ').filter(function (w) { return /^[A-Z]/.test(w); }).slice(0, 2).map(function (w) { return w[0]; }).join('') || name.slice(0, 2).toUpperCase();
  }
  function fmtMoney(n) {
    return n === null || n === undefined ? '—' : '$' + Math.round(parseFloat(n)).toLocaleString('en-US');
  }

  const grid = document.getElementById('uniGrid');
  const known = readJson(cacheKey, {}) || {};

  function remember(id, name, logo) {
    known[id] = { name: name, logo: logo || '' };
  }
  grid.querySelectorAll('.uni-card').forEach(function (card) {
    remember(card.dataset.id, card.dataset.name, card.dataset.logo);
  });
  writeJson(cacheKey, known);

  // ---------- Saved state ----------
  function paintSaveButtons() {
    const saved = getSaved();
    grid.querySelectorAll('.uni-card').forEach(function (card) {
      const isSaved = saved.indexOf(card.dataset.id) !== -1;
      const btn = card.querySelector('.save-btn');
      card.classList.toggle('profile-added', isSaved);
      if (btn) {
        btn.classList.toggle('saved', isSaved);
        btn.innerHTML = '<i class="bi ' + (isSaved ? 'bi-bookmark-check-fill' : 'bi-bookmark-plus') + ' text-xs"></i> ' + (isSaved ? 'Saved' : 'Save');
      }
    });
  }

  function chipHtml(id, u) {
    const tile = '<span class="relative w-6 h-6 shrink-0 rounded-full bg-brandDark text-mint flex items-center justify-center text-xs font-bold overflow-hidden">' + escapeHtml(initials(u.name)) +
      (u.logo ? '<img src="' + escapeHtml(u.logo) + '" alt="" onerror="this.remove()" class="absolute inset-0 w-full h-full object-contain bg-white p-0.5">' : '') + '</span>';
    return '<span class="saved-chip inline-flex items-center gap-1.5 max-w-full bg-mint/40 border border-mint rounded-full pl-1 pr-1 py-1 text-xs font-semibold text-brandDark">' + tile +
      '<span class="truncate max-w-[14rem]" title="' + escapeHtml(u.name) + '">' + escapeHtml(u.name) + '</span>' +
      '<button type="button" class="chip-remove w-5 h-5 shrink-0 rounded-full flex items-center justify-center text-brandDark hover:bg-brandDark hover:text-white transition-colors" data-id="' + escapeHtml(id) + '" aria-label="Remove ' + escapeHtml(u.name) + ' from saved"><i class="bi bi-x text-sm"></i></button>' +
      '</span>';
  }

  function renderSavedSummary() {
    const saved = getSaved();
    const summary = document.getElementById('savedSummary');
    const title = document.getElementById('savedTitle');
    const continueBtn = document.getElementById('continueBtn');
    title.textContent = 'Added to your profile' + (saved.length ? ' (' + saved.length + ')' : '');
    if (saved.length === 0) {
      summary.textContent = 'No universities added yet.';
      summary.className = 'text-xs text-brandGray';
      continueBtn.setAttribute('aria-disabled', 'true');
      continueBtn.className = 'text-sm font-semibold text-slate-300 bg-slate-100 px-4 py-2.5 rounded-full shrink-0 pointer-events-none transition-all';
      return;
    }
    const chips = saved.filter(function (id) { return known[id]; }).map(function (id) { return chipHtml(id, known[id]); });
    const unknown = saved.length - chips.length;
    if (unknown > 0) chips.push('<span class="text-xs text-brandGray self-center">+' + unknown + ' more saved</span>');
    summary.innerHTML = chips.join('');
    summary.className = 'flex flex-wrap gap-2 mt-2';
    continueBtn.href = '/app/scholarships?ids=' + saved.map(encodeURIComponent).join(',');
    continueBtn.removeAttribute('aria-disabled');
    continueBtn.className = 'cta-btn text-sm font-semibold text-white px-4 py-2.5 rounded-full shrink-0 transition-all';
  }

  function refresh() { paintSaveButtons(); renderSavedSummary(); }

  grid.addEventListener('click', function (e) {
    const btn = e.target.closest('.save-btn');
    if (!btn) return;
    const id = btn.closest('.uni-card').dataset.id;
    const saved = getSaved();
    const pos = saved.indexOf(id);
    if (pos === -1) saved.push(id); else saved.splice(pos, 1);
    setSaved(saved);
    refresh();
  });

  document.getElementById('savedSummary').addEventListener('click', function (e) {
    const rm = e.target.closest('.chip-remove');
    if (!rm) return;
    setSaved(getSaved().filter(function (x) { return x !== rm.dataset.id; }));
    refresh();
  });

  refresh();

  // ---------- AI recommended (client-side) ----------
  const aiToggle = document.getElementById('aiRecommendToggle');
  const aiStatus = document.getElementById('aiRecommendStatus');

  function setAiStatus(message) {
    aiStatus.textContent = message || '';
    aiStatus.classList.toggle('hidden', !message);
  }

  function aiCardHtml(u) {
    const location = u.country + (u.state ? ', ' + u.state : '');
    const rank = u.international_ranking != null ? '#' + u.international_ranking : '—';
    return '<div class="uni-card card-hover bg-white rounded-[20px] shadow-premium p-5 card-pad border border-transparent flex flex-col" data-id="' + escapeHtml(u.id) + '" data-name="' + escapeHtml(u.name) + '" data-logo="' + escapeHtml(u.logo_url || '') + '">' +
      '<div class="flex items-start gap-3 mb-3 min-w-0">' +
        '<div class="relative w-11 h-11 shrink-0"><div class="w-11 h-11 rounded-xl bg-brandDark text-mint flex items-center justify-center text-sm font-bold">' + escapeHtml(initials(u.name)) + '</div>' +
        (u.logo_url ? '<img src="' + escapeHtml(u.logo_url) + '" alt="" onerror="this.remove()" class="absolute inset-0 w-full h-full rounded-xl object-contain bg-white border border-slate-100 p-1">' : '') + '</div>' +
        '<div class="min-w-0"><p class="text-sm font-semibold text-brandDark leading-snug flex items-center gap-1.5 flex-wrap">' + escapeHtml(u.name) +
          (u.rank ? '<span class="text-xs font-bold text-brandDark bg-mint rounded-full px-2 py-0.5">#' + u.rank + ' match</span>' : '') + '</p>' +
          '<p class="text-xs text-brandGray mt-0.5">' + escapeHtml(location) + '</p></div></div>' +
      '<div class="grid grid-cols-3 gap-2 text-center py-3 border-t border-b border-slate-100 mb-3">' +
        '<div><p class="text-xs text-brandGray uppercase tracking-wide">Budget/yr</p><p class="text-xs font-semibold text-brandDark mt-0.5">' + fmtMoney(u.min_budget) + '–' + fmtMoney(u.max_budget) + '</p></div>' +
        '<div><p class="text-xs text-brandGray uppercase tracking-wide">Ranking</p><p class="text-xs font-semibold text-brandDark mt-0.5">' + rank + '</p></div>' +
        '<div><p class="text-xs text-brandGray uppercase tracking-wide">Scholarship</p><p class="text-xs font-semibold mt-0.5 ' + (u.scholarships_available ? 'text-emerald-600' : 'text-brandGray') + '">' + (u.scholarships_available ? 'Available' : 'Limited') + '</p></div></div>' +
      (u.scholarship_deadline_passed
        ? '<div class="mb-3"><span class="inline-flex items-center gap-1 text-[11px] font-semibold text-rose-700 bg-rose-50 border border-rose-200 rounded-full px-2.5 py-0.5"><i class="bi bi-clock-history"></i> ' + escapeHtml(u.scholarship_timeframe || 'Deadline over') + '</span></div>'
        : (u.scholarship_timeframe ? '<div class="mb-3"><span class="inline-flex items-center gap-1 text-[11px] font-semibold text-emerald-700 bg-emerald-50 border border-emerald-100 rounded-full px-2.5 py-0.5"><i class="bi bi-calendar-check"></i> ' + escapeHtml(u.scholarship_timeframe) + '</span></div>' : '')) +
      (u.reason ? '<p class="text-xs text-brandDark bg-mint/40 rounded-lg px-2.5 py-2 mb-3"><span class="font-semibold">Why recommended:</span> ' + escapeHtml(u.reason) + '</p>' : '') +
      '<div class="flex items-center gap-2 mt-auto">' +
        '<a href="/app/universities/' + encodeURIComponent(u.id) + '" class="flex-1 text-xs font-semibold border border-brandDark text-brandDark px-3 py-2 rounded-full hover:bg-brandDark hover:text-white transition-all flex items-center justify-center gap-1.5">View Details <i class="bi bi-arrow-right text-xs"></i></a>' +
        '<button type="button" class="save-btn text-xs font-semibold text-white bg-brandDark px-3 py-2 rounded-full hover:brightness-110 transition-all flex items-center gap-1.5 shrink-0"></button>' +
      '</div></div>';
  }

  async function loadRecommended() {
    setAiStatus('Finding your best-fit universities — this can take up to a minute…');
    grid.innerHTML = '<div class="col-span-full"><div class="cc-inline-spinner"></div></div>';
    ['pagination', 'emptyState'].forEach(function (id) { const el = document.getElementById(id); if (el) el.classList.add('hidden'); });
    try {
      const recs = await CareerCoachAPI.apiRequest('/universities/recommended');
      const list = Array.isArray(recs) ? recs : [];
      grid.innerHTML = list.map(aiCardHtml).join('');
      list.forEach(function (u) { remember(u.id, u.name, u.logo_url); });
      writeJson(cacheKey, known);
      document.getElementById('resultsCount').textContent = list.length
        ? 'Showing ' + list.length + ' AI-recommended universit' + (list.length === 1 ? 'y' : 'ies') + ' for you.'
        : 'No AI recommendations to show yet.';
      setAiStatus(list.length ? null : 'No strong matches found for your current profile. Try widening your budget or preferred countries.');
      refresh();
    } catch (err) {
      grid.innerHTML = '';
      setAiStatus(err.message || 'Could not load AI recommendations right now. Try again.');
    }
  }

  // ---------- Program combobox ----------
  (function () {
    const input = document.getElementById('filterProgram');
    const list = document.getElementById('programOptions');
    if (!input || !list) return;
    const empty = list.querySelector('.option-empty');
    const allItems = Array.prototype.slice.call(list.querySelectorAll('.option-item'));
    let visible = allItems;
    let activeIndex = -1;

    function highlight() {
      allItems.forEach(function (el) { el.classList.remove('active'); });
      const el = visible[activeIndex];
      if (el) { el.classList.add('active'); el.scrollIntoView({ block: 'nearest' }); }
    }
    function render() {
      const q = input.value.trim().toLowerCase();
      visible = allItems.filter(function (el) { return !q || el.dataset.value.toLowerCase().indexOf(q) !== -1; });
      allItems.forEach(function (el) { el.classList.toggle('hidden', visible.indexOf(el) === -1); });
      if (empty) empty.classList.toggle('hidden', visible.length !== 0);
      activeIndex = -1;
      highlight();
    }
    function open() { render(); list.classList.remove('hidden'); input.setAttribute('aria-expanded', 'true'); }
    function close() { list.classList.add('hidden'); input.setAttribute('aria-expanded', 'false'); activeIndex = -1; }
    function choose(el) { input.value = el.dataset.value; close(); }

    if (allItems.length === 0) return; // no programs to suggest — plain text input

    input.addEventListener('focus', open);
    input.addEventListener('input', open);
    input.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown') {
        e.preventDefault();
        if (list.classList.contains('hidden')) { open(); return; }
        activeIndex = Math.min(activeIndex + 1, visible.length - 1);
        highlight();
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        activeIndex = Math.max(activeIndex - 1, 0);
        highlight();
      } else if (e.key === 'Enter') {
        if (activeIndex >= 0 && visible[activeIndex]) { e.preventDefault(); choose(visible[activeIndex]); }
      } else if (e.key === 'Escape') {
        close();
      }
    });
    list.addEventListener('mousedown', function (e) {
      const item = e.target.closest('.option-item');
      if (item) { e.preventDefault(); choose(item); }
    });
    document.addEventListener('click', function (e) {
      if (!e.target.closest('.f-program')) close();
    });
  })();

  aiToggle.addEventListener('change', function () {
    const form = document.getElementById('filterForm');
    form.querySelectorAll('input, select, button').forEach(function (el) { el.disabled = aiToggle.checked; });
    if (aiToggle.checked) {
      loadRecommended();
    } else {
      window.location.reload(); // back to the server-rendered list
    }
  });
})();

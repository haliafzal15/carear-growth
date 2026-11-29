(function () {
  const savedUniKey = 'careercoach_saved_universities';
  const savedSchKey = 'careercoach_saved_scholarships';

  function readList(key) {
    try { return JSON.parse(localStorage.getItem(key) || '[]'); } catch (err) { return []; }
  }

  // Saved universities live in the browser: hand them to the server once via the query string.
  const params = new URLSearchParams(window.location.search);
  if (!params.get('ids')) {
    const ids = readList(savedUniKey);
    if (ids.length) {
      window.location.replace('/app/scholarships?ids=' + encodeURIComponent(ids.join(',')));
      return;
    }
  }

  function getSavedScholarships() { return readList(savedSchKey); }
  function setSavedScholarships(list) {
    try { localStorage.setItem(savedSchKey, JSON.stringify(list)); } catch (err) {}
  }

  const sections = document.getElementById('scholarshipSections');

  function renderShortlist() {
    const saved = getSavedScholarships();
    document.querySelectorAll('.sch-card').forEach(function (card) {
      const isSaved = saved.indexOf(card.dataset.id) !== -1;
      card.querySelector('.save-sch-btn i').className = 'bi ' + (isSaved ? 'bi-bookmark-check-fill' : 'bi-bookmark-plus') + ' text-xs';
      card.querySelector('.save-sch-label').textContent = isSaved ? 'Saved' : 'Save';
    });
    const summary = document.getElementById('savedSummary');
    const continueBtn = document.getElementById('continueBtn');
    if (!summary || !continueBtn) return;
    // Only ids with a card on this page count: a saved scholarship that has since expired
    // (or been removed) no longer renders, so drop it instead of showing a phantom "N saved".
    const titles = [];
    const live = [];
    document.querySelectorAll('.sch-card').forEach(function (card) {
      if (saved.indexOf(card.dataset.id) !== -1) { live.push(card.dataset.id); titles.push(card.dataset.title); }
    });
    if (live.length !== saved.length) setSavedScholarships(live);
    if (!live.length) {
      summary.textContent = 'None saved yet.';
      continueBtn.setAttribute('aria-disabled', 'true');
      continueBtn.className = 'text-sm font-semibold text-slate-300 bg-slate-100 px-4 py-2.5 rounded-full shrink-0 pointer-events-none transition-all';
    } else {
      summary.textContent = titles.join(', ');
      continueBtn.setAttribute('aria-disabled', 'false');
      continueBtn.className = 'cta-btn text-sm font-semibold text-white px-4 py-2.5 rounded-full shrink-0 transition-all';
    }
  }

  async function startApplication(btn, card) {
    if (btn.dataset.loading === '1') return;
    btn.dataset.loading = '1';
    btn.style.opacity = '0.6';
    try {
      const application = await CareerCoachAPI.apiRequest('/applications', {
        method: 'POST',
        body: JSON.stringify({
          university_id: card.dataset.universityId,
          program_id: card.dataset.programId || null,
          scholarship_id: card.dataset.id,
        }),
      });
      window.location.href = '/app/applications/' + application.id;
    } catch (err) {
      btn.dataset.loading = '0';
      btn.style.opacity = '';
      CareerCoachAPI.toast(err.message || 'Could not start this application. Try again.', true);
    }
  }

  if (sections) {
    sections.addEventListener('click', function (e) {
      const apply = e.target.closest('.apply-btn');
      if (apply) { startApplication(apply, apply.closest('.sch-card')); return; }
      const saveBtn = e.target.closest('.save-sch-btn');
      if (saveBtn) {
        const id = saveBtn.closest('.sch-card').dataset.id;
        const saved = getSavedScholarships();
        const pos = saved.indexOf(id);
        if (pos === -1) saved.push(id); else saved.splice(pos, 1);
        setSavedScholarships(saved);
        renderShortlist();
        return;
      }
      const header = e.target.closest('.acc-header');
      if (header) {
        const panel = header.nextElementSibling;
        const open = panel.classList.toggle('hidden') === false;
        header.setAttribute('aria-expanded', String(open));
        header.querySelector('.chev').classList.toggle('open', open);
      }
    });
  }

  renderShortlist();
})();

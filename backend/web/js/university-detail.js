(function () {
  const root = document.getElementById('detailContent');
  if (!root) return;
  const universityId = root.dataset.universityId;

  // Saved universities are kept in the browser (shared with the Universities page).
  const savedKey = 'careercoach_saved_universities';
  function getSaved() {
    try { return JSON.parse(localStorage.getItem(savedKey) || '[]'); } catch (err) { return []; }
  }
  function setSaved(list) {
    try { localStorage.setItem(savedKey, JSON.stringify(list)); } catch (err) {}
  }

  function setDetailTab(tab) {
    const showPrograms = tab === 'programs';
    const programsBtn = document.getElementById('programsTabBtn');
    const scholarshipsBtn = document.getElementById('scholarshipsTabBtn');
    programsBtn.classList.toggle('active', showPrograms);
    programsBtn.setAttribute('aria-selected', String(showPrograms));
    scholarshipsBtn.classList.toggle('active', !showPrograms);
    scholarshipsBtn.setAttribute('aria-selected', String(!showPrograms));
    document.getElementById('programsList').classList.toggle('hidden', !showPrograms);
    document.getElementById('scholarshipsList').classList.toggle('hidden', showPrograms);
  }
  document.getElementById('programsTabBtn').addEventListener('click', function () { setDetailTab('programs'); });
  document.getElementById('scholarshipsTabBtn').addEventListener('click', function () { setDetailTab('scholarships'); });

  function renderSaveButton(saved) {
    const btn = document.getElementById('saveBtn');
    btn.classList.toggle('saved', saved);
    document.getElementById('saveBtnLabel').textContent = saved ? 'Saved' : 'Save';
    btn.querySelector('i').className = 'bi ' + (saved ? 'bi-bookmark-check-fill' : 'bi-bookmark-plus') + ' text-xs';
  }
  renderSaveButton(getSaved().indexOf(universityId) !== -1);
  document.getElementById('saveBtn').addEventListener('click', function () {
    const saved = getSaved();
    const pos = saved.indexOf(universityId);
    if (pos === -1) saved.push(universityId); else saved.splice(pos, 1);
    setSaved(saved);
    renderSaveButton(pos === -1);
  });

  async function startApplication(card, programId, scholarshipId) {
    if (card.dataset.loading === '1') return;
    card.dataset.loading = '1';
    card.style.opacity = '0.6';
    try {
      const application = await CareerCoachAPI.apiRequest('/applications', {
        method: 'POST',
        body: JSON.stringify({
          university_id: universityId,
          program_id: programId || null,
          scholarship_id: scholarshipId || null,
        }),
      });
      window.location.href = '/app/applications/' + application.id;
    } catch (err) {
      card.dataset.loading = '0';
      card.style.opacity = '';
      CareerCoachAPI.toast(err.message || 'Could not start this application. Try again.', true);
    }
  }

  document.getElementById('scholarshipsList').addEventListener('click', function (e) {
    const card = e.target.closest('.scholarship-card');
    if (!card) return;
    if (card.dataset.deadlinePassed === '1') {
      CareerCoachAPI.toast('This scholarship deadline has passed.', true);
      return;
    }
    startApplication(card, card.dataset.programId, card.dataset.scholarshipId);
  });
  document.getElementById('programsList').addEventListener('click', function (e) {
    const card = e.target.closest('.program-card');
    if (card) startApplication(card, card.dataset.programId, null);
  });
})();

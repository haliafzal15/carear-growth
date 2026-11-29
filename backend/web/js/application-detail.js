(function () {
  const root = document.getElementById('appDetail');
  const appId = root.dataset.appId;
  const list = document.getElementById('checklistList');
  const api = '/applications/' + appId;

  // Recompute numbers, progress bar, percent and summary from the DOM.
  function refresh() {
    const all = Array.prototype.slice.call(list.querySelectorAll('.checklist-item'));
    let done = 0;
    all.forEach(function (row, i) {
      row.querySelector('.next-step-num').textContent = i + 1;
      if (row.querySelector('.checklist-toggle').checked) done++;
    });
    const total = all.length;
    const percent = total > 0 ? Math.round(done / total * 100) : 0;
    document.getElementById('progressPercent').textContent = percent + '%';
    document.getElementById('progressBarFill').style.width = percent + '%';
    document.getElementById('progressSummary').textContent = total > 0
      ? done + ' of ' + total + ' requirements done'
      : 'No requirements to track';
    document.getElementById('checklistEmpty').classList.toggle('hidden', total > 0);
  }

  function setDone(row, done) {
    row.querySelector('.checklist-toggle').checked = done;
    row.querySelector('.next-step-num').classList.toggle('is-done', done);
    const label = row.querySelector('.checklist-label');
    label.classList.toggle('text-brandGray', done);
    label.classList.toggle('line-through', done);
    label.classList.toggle('text-brandDark', !done);
  }

  document.getElementById('markSubmittedBtn').addEventListener('click', async function () {
    try {
      await CareerCoachAPI.apiRequest(api, { method: 'PATCH', body: JSON.stringify({ status: 'submitted' }) });
      const badge = document.getElementById('appStatusBadge');
      badge.textContent = 'Submitted';
      badge.className = 'text-xs font-semibold px-2.5 py-1 rounded-full bg-emerald-100 text-emerald-700';
      this.classList.add('hidden');
    } catch (err) {
      CareerCoachAPI.toast(err.message || 'Could not update this application.', true);
    }
  });

  document.getElementById('removeAppBtn').addEventListener('click', async function () {
    const confirmed = await CareerCoachAPI.confirm('Remove this application? This cannot be undone.');
    if (!confirmed) return;
    try {
      await CareerCoachAPI.apiRequest(api, { method: 'DELETE' });
      window.location.href = '/app/applications';
    } catch (err) {
      CareerCoachAPI.toast(err.message || 'Could not remove this application.', true);
    }
  });

  list.addEventListener('click', async function (e) {
    const removeBtn = e.target.closest('.checklist-remove');
    if (!removeBtn) return;
    const row = removeBtn.closest('.checklist-item');
    try {
      await CareerCoachAPI.apiRequest(api + '/checklist-items/' + row.dataset.itemId, { method: 'DELETE' });
      row.remove();
      refresh();
    } catch (err) {
      CareerCoachAPI.toast(err.message || 'Could not remove this requirement.', true);
    }
  });

  list.addEventListener('change', async function (e) {
    const checkbox = e.target.closest('.checklist-toggle');
    if (!checkbox) return;
    const row = checkbox.closest('.checklist-item');
    const desired = checkbox.checked;
    try {
      const updated = await CareerCoachAPI.apiRequest(api + '/checklist-items/' + row.dataset.itemId, {
        method: 'PATCH',
        body: JSON.stringify({ is_completed: desired }),
      });
      setDone(row, !!updated.is_completed);
      refresh();
    } catch (err) {
      checkbox.checked = !desired;
      CareerCoachAPI.toast(err.message || 'Could not update this requirement.', true);
    }
  });
})();

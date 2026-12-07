// The skills list and score history are rendered by the server (templates/skill_verification.html).
// This script handles what must run in the browser: adding/editing/deleting skills (JSON API,
// then reload) and the AI-generated test (generation, taking it, saving the attempt).
(function () {
  const skillsList = document.getElementById('skills-list');
  const attemptTestBtn = document.getElementById('attempt-test-btn');
  const addBtn = document.getElementById('skill-add-btn');
  const skillForm = document.getElementById('skill-form');
  const nameInput = document.getElementById('field-skill_name');
  const levelInput = document.getElementById('field-proficiency_level');
  let editingId = null;
  let attemptSaved = false;

  const skillCount = function () { return skillsList.querySelectorAll('[data-id]').length; };

  function escapeHtml(str) {
    const d = document.createElement('div');
    d.textContent = str == null ? '' : String(str);
    return d.innerHTML;
  }

  // Show times in the visitor's own timezone (the server renders them in UTC).
  document.querySelectorAll('time[data-local]').forEach(function (el) {
    const d = new Date(el.getAttribute('datetime'));
    if (!isNaN(d.getTime())) el.textContent = d.toLocaleString();
  });

  // ---------- View switching ----------
  const mainView = document.getElementById('main-view');
  const guidelinesView = document.getElementById('guidelines-view');
  const loadingView = document.getElementById('loading-view');
  const quizView = document.getElementById('quiz-view');
  const resultsView = document.getElementById('results-view');

  function showView(view) {
    [mainView, guidelinesView, loadingView, quizView, resultsView].forEach(function (v) {
      if (v) v.classList.add('hidden');
    });
    view.classList.remove('hidden');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  // Back to the skills view; reload when a new attempt was saved so the history shows it.
  function backToMain() {
    if (attemptSaved) { window.location.reload(); return; }
    showView(mainView);
  }

  function sectionLabel(key) {
    if (key === 'quantitative') return 'Quantitative';
    if (key === 'general_knowledge') return 'General knowledge';
    if (key === 'verbal_english') return 'Verbal and English';
    return key || 'Section';
  }

  // ---------- Skills: add / edit / delete ----------
  function closeForm() {
    skillForm.classList.add('hidden');
    editingId = null;
  }
  function openForm(item) {
    editingId = item ? item.id : null;
    nameInput.value = item ? item.name : '';
    levelInput.value = item ? item.level : levelInput.options[0].value;
    skillForm.classList.remove('hidden');
    nameInput.focus();
  }

  addBtn.addEventListener('click', function () { openForm(null); });
  document.getElementById('skill-cancel-btn').addEventListener('click', closeForm);

  const SKILL_NAME_RE = /^(?=.*[A-Za-z])[A-Za-z0-9][A-Za-z0-9 .,'&()/+#-]*$/;

  skillForm.addEventListener('submit', async function (e) {
    e.preventDefault();
    const skillName = nameInput.value.trim();
    if (!skillName || !SKILL_NAME_RE.test(skillName)) {
      CareerCoachAPI.toast('Skill name must contain valid text (not random numbers or symbols).', true);
      nameInput.focus();
      return;
    }
    const payload = { skill_name: skillName, proficiency_level: levelInput.value };
    try {
      await CareerCoachAPI.apiRequest('/students/profile/skills' + (editingId ? '/' + editingId : ''), {
        method: editingId ? 'PATCH' : 'POST',
        body: JSON.stringify(payload),
      });
      window.location.reload();
    } catch (err) {
      CareerCoachAPI.toast(err.message, true);
    }
  });

  skillsList.addEventListener('click', async function (e) {
    const row = e.target.closest('[data-id]');
    if (!row) return;
    if (e.target.closest('.edit-btn')) {
      openForm({ id: row.dataset.id, name: row.dataset.name, level: row.dataset.level });
    } else if (e.target.closest('.delete-btn')) {
      const confirmed = await window.CareerCoachAPI.confirm('Delete this entry?');
      if (!confirmed) return;
      try {
        await CareerCoachAPI.apiRequest('/students/profile/skills/' + row.dataset.id, { method: 'DELETE' });
        window.location.reload();
      } catch (err) {
        CareerCoachAPI.toast(err.message, true);
      }
    }
  });

  attemptTestBtn.addEventListener('click', function () {
    if (skillCount() === 0) {
      CareerCoachAPI.toast('Add a skill above first, then attempt the test.', true);
      return;
    }
    showView(guidelinesView);
  });

  // ---------- AI-generated quiz engine ----------
  const loadingText = document.getElementById('loading-text');
  const loadingSubtext = document.getElementById('loading-subtext');
  const loadingSpinner = document.getElementById('loading-spinner');
  const loadingSteps = document.getElementById('loading-steps');
  const loadingPlaceholders = document.getElementById('loading-placeholders');
  const loadingError = document.getElementById('loading-error');
  const loadingRetryBtn = document.getElementById('loading-retry-btn');
  const loadingCancelBtn = document.getElementById('loading-cancel-btn');

  const QUIZ_TIMEOUT_MS = 45000;
  const PROGRESS_STAGES = [
    { delay: 0, text: 'Collecting data…', detail: 'Reading your profile and listed skills.' },
    { delay: 1200, text: 'AI analyzing your skill set…', detail: 'Calibrating question difficulty to your proficiency levels.' },
    { delay: 3000, text: 'Test creating…', detail: 'Assembling aptitude and skill-specific questions.' },
    { delay: 6000, text: 'Test generation in progress…', detail: 'Finalizing your 15-question verification test.' },
  ];
  let progressTimers = [];
  let activeAbortController = null;

  const quizSubjectLabel = document.getElementById('quiz-subject-label');
  const quizQuestionCount = document.getElementById('quiz-question-count');
  const quizQuestionEl = document.getElementById('quiz-question');
  const quizOptionsEl = document.getElementById('quiz-options');
  const quizProgress = document.getElementById('quiz-progress');
  const quizNextBtn = document.getElementById('quiz-next');
  const quizTimerEl = document.getElementById('quiz-timer');
  const quizExitBtn = document.getElementById('quiz-exit');

  const TIME_PER_TEST_SEC = 15 * 60;

  let activeQuestions = [];
  let currentIndex = 0;
  let selectedOptionIndex = null;
  let userAnswers = [];
  let timerInterval = null;
  let timeRemaining = TIME_PER_TEST_SEC;
  let launching = false;
  let finishing = false;

  const SECTION_KEYS = ['quantitative', 'general_knowledge', 'verbal_english'];

  function isValidQuiz(questions) {
    if (!Array.isArray(questions) || questions.length !== 15) return false;
    const counts = { quantitative: 0, general_knowledge: 0, verbal_english: 0 };
    let skillCount = 0;
    for (let i = 0; i < questions.length; i++) {
      const item = questions[i];
      if (!item || typeof item.section !== 'string' || !item.section) return false;
      if (!Array.isArray(item.options) || item.options.length !== 4) return false;
      if (counts.hasOwnProperty(item.section)) counts[item.section]++;
      else skillCount++;
    }
    return counts.quantitative === 2 && counts.general_knowledge === 2 && counts.verbal_english === 1 && skillCount === 10;
  }

  function setLoadingStage(stageIdx) {
    const stage = PROGRESS_STAGES[stageIdx] || PROGRESS_STAGES[0];
    if (loadingText) loadingText.textContent = stage.text;
    if (loadingSubtext) loadingSubtext.textContent = stage.detail;
    if (loadingSteps) {
      loadingSteps.querySelectorAll('.loading-step').forEach(function (el, idx) {
        const dot = el.querySelector('span');
        const active = idx === stageIdx;
        const done = idx < stageIdx;
        el.classList.toggle('bg-mint/40', active);
        el.classList.toggle('text-brandDark', active || done);
        el.classList.toggle('bg-slate-50', !active);
        el.classList.toggle('text-brandGray', !active && !done);
        if (dot) {
          dot.classList.toggle('bg-brandDark', active);
          dot.classList.toggle('bg-emerald-500', done);
          dot.classList.toggle('bg-slate-300', !active && !done);
        }
      });
    }
  }

  function clearLoadingTimers() {
    progressTimers.forEach(function (id) { clearTimeout(id); });
    progressTimers = [];
  }

  function startLoadingStages() {
    clearLoadingTimers();
    setLoadingStage(0);
    PROGRESS_STAGES.slice(1).forEach(function (stage, i) {
      progressTimers.push(setTimeout(function () { setLoadingStage(i + 1); }, stage.delay));
    });
  }

  async function fetchCombinedQuizQuestions(signal) {
    const data = await CareerCoachAPI.apiRequest('/chat/skill-quiz', {
      method: 'POST',
      body: '{}',
      signal: signal,
      timeoutMs: QUIZ_TIMEOUT_MS,
    });
    if (!data || !isValidQuiz(data.questions)) {
      throw new Error('Malformed response');
    }
    return data.questions;
  }

  async function launchCombinedTest() {
    if (skillCount() === 0 || launching) return;
    launching = true;
    finishing = false;

    if (activeAbortController) {
      activeAbortController.abort();
    }
    activeAbortController = new AbortController();
    const controller = activeAbortController;
    const timeoutId = setTimeout(function () { controller.abort(); }, QUIZ_TIMEOUT_MS);

    showView(loadingView);
    loadingSpinner.classList.remove('hidden');
    loadingText.classList.remove('hidden');
    if (loadingSubtext) loadingSubtext.classList.remove('hidden');
    if (loadingSteps) loadingSteps.classList.remove('hidden');
    if (loadingPlaceholders) loadingPlaceholders.classList.remove('hidden');
    loadingError.classList.add('hidden');
    loadingError.classList.remove('flex');
    startLoadingStages();

    try {
      const questions = await fetchCombinedQuizQuestions(controller.signal);
      clearLoadingTimers();
      activeQuestions = questions;
      currentIndex = 0;
      userAnswers = [];
      selectedOptionIndex = null;
      timeRemaining = TIME_PER_TEST_SEC;

      quizSubjectLabel.textContent = 'Skill verification test';
      showView(quizView);
      renderQuestion();
      startTimer();
    } catch (err) {
      clearLoadingTimers();
      loadingSpinner.classList.add('hidden');
      loadingText.classList.add('hidden');
      if (loadingSubtext) loadingSubtext.classList.add('hidden');
      if (loadingSteps) loadingSteps.classList.add('hidden');
      if (loadingPlaceholders) loadingPlaceholders.classList.add('hidden');
      loadingError.classList.remove('hidden');
      loadingError.classList.add('flex');
      const errP = loadingError.querySelector('p');
      if (errP) {
        const isTimeout = err && (err.name === 'AbortError' || /timed out/i.test(err.message || ''));
        errP.textContent = isTimeout
          ? 'Test generation timed out. Please try again.'
          : ((err && err.message) || "Couldn't generate a test just now.");
      }
    } finally {
      clearTimeout(timeoutId);
      clearLoadingTimers();
      if (activeAbortController === controller) activeAbortController = null;
      launching = false;
    }
  }

  const guidelinesStartBtn = document.getElementById('guidelines-start-btn');
  const guidelinesCancelBtn = document.getElementById('guidelines-cancel-btn');
  if (guidelinesStartBtn) guidelinesStartBtn.addEventListener('click', function () { launchCombinedTest(); });
  if (guidelinesCancelBtn) guidelinesCancelBtn.addEventListener('click', backToMain);

  if (loadingRetryBtn) {
    loadingRetryBtn.addEventListener('click', function () {
      launchCombinedTest();
    });
  }
  if (loadingCancelBtn) {
    loadingCancelBtn.addEventListener('click', function () {
      if (activeAbortController) activeAbortController.abort();
      clearLoadingTimers();
      launching = false;
      backToMain();
    });
  }

  function renderQuestion() {
    const item = activeQuestions[currentIndex];
    selectedOptionIndex = null;
    quizQuestionCount.textContent = 'Question ' + (currentIndex + 1) + ' of ' + activeQuestions.length;
    quizQuestionEl.textContent = item.q;
    quizProgress.style.width = ((currentIndex) / activeQuestions.length * 100) + '%';
    quizNextBtn.disabled = true;
    quizNextBtn.textContent = currentIndex === activeQuestions.length - 1 ? 'Finish test →' : 'Next →';
    if (quizSubjectLabel) quizSubjectLabel.textContent = sectionLabel(item.section);

    quizOptionsEl.innerHTML = '';
    item.options.forEach(function (opt, idx) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'option-btn w-full text-left rounded-xl px-4 py-3 text-sm font-medium text-brandDark';
      btn.textContent = opt;
      btn.addEventListener('click', function () {
        selectedOptionIndex = idx;
        Array.from(quizOptionsEl.children).forEach(function (c) { c.classList.remove('selected'); });
        btn.classList.add('selected');
        quizNextBtn.disabled = false;
      });
      quizOptionsEl.appendChild(btn);
    });
  }

  if (quizNextBtn) {
    quizNextBtn.addEventListener('click', function () {
      if (selectedOptionIndex === null) return;
      userAnswers.push(selectedOptionIndex);
      if (currentIndex < activeQuestions.length - 1) {
        currentIndex++;
        renderQuestion();
      } else {
        finishQuiz();
      }
    });
  }

  if (quizExitBtn) {
    quizExitBtn.addEventListener('click', function () {
      stopTimer();
      backToMain();
    });
  }

  function startTimer() {
    stopTimer();
    updateTimerDisplay();
    timerInterval = setInterval(function () {
      timeRemaining--;
      updateTimerDisplay();
      if (timeRemaining <= 0) {
        stopTimer();
        while (userAnswers.length < activeQuestions.length) userAnswers.push(-1);
        finishQuiz();
      }
    }, 1000);
  }
  function stopTimer() {
    if (timerInterval) clearInterval(timerInterval);
    timerInterval = null;
  }
  function updateTimerDisplay() {
    const m = Math.floor(timeRemaining / 60);
    const s = timeRemaining % 60;
    quizTimerEl.textContent = m + ':' + (s < 10 ? '0' : '') + s;
    quizTimerEl.classList.toggle('text-rose-600', timeRemaining <= 30);
  }

  const resultsSubjectLabel = document.getElementById('results-subject-label');
  const resultsScoreEl = document.getElementById('results-score');
  const resultsHeadline = document.getElementById('results-headline');
  const resultsSubtext = document.getElementById('results-subtext');
  const resultsWeak = document.getElementById('results-weak');
  const resultsReview = document.getElementById('results-review');
  const resultsRetakeBtn = document.getElementById('results-retake');
  const resultsContinueBtn = document.getElementById('results-continue');

  async function finishQuiz() {
    if (finishing) return;
    finishing = true;
    stopTimer();

    const bySection = {};
    SECTION_KEYS.forEach(function (key) {
      bySection[key] = { correct: 0, total: 0, name: sectionLabel(key) };
    });
    activeQuestions.forEach(function (item, idx) {
      const key = item.section || 'quantitative';
      if (!bySection[key]) bySection[key] = { correct: 0, total: 0, name: sectionLabel(key) };
      bySection[key].total++;
      if (userAnswers[idx] === item.correct) bySection[key].correct++;
    });

    let overallCorrect = 0;
    activeQuestions.forEach(function (item, idx) {
      if (userAnswers[idx] === item.correct) overallCorrect++;
    });
    const total = activeQuestions.length || 1;
    const overallPct = Math.round((overallCorrect / total) * 100);
    const weakAreas = [];
    Object.keys(bySection).forEach(function (key) {
      const group = bySection[key];
      if (!group.total) return;
      const groupPct = Math.round((group.correct / group.total) * 100);
      if (groupPct < 60) weakAreas.push(group.name);
    });

    let saved = true;
    try {
      await CareerCoachAPI.apiRequest('/students/profile/skill-test-attempts', {
        method: 'POST',
        body: JSON.stringify({
          correct_count: overallCorrect,
          total_questions: total,
          percentage: overallPct,
          weak_areas: weakAreas,
        }),
      });
      attemptSaved = true;
    } catch (err) {
      saved = false;
    }

    resultsSubjectLabel.textContent = 'Skill verification — results';
    resultsScoreEl.textContent = overallPct + '%';
    resultsHeadline.textContent = overallCorrect + ' / ' + total;
    resultsSubtext.textContent = 'You scored ' + overallCorrect + ' out of ' + total + ' (' + overallPct + '%).';
    if (!saved) {
      resultsSubtext.textContent += ' Score was not saved to history.';
    }
    if (resultsWeak) {
      resultsWeak.textContent = weakAreas.length
        ? weakAreas.join(', ')
        : 'None — keep practising to stay sharp.';
    }

    if (resultsReview) resultsReview.innerHTML = '';
    Object.keys(bySection).forEach(function (key) {
      const group = bySection[key];
      if (!group.total) return;
      const groupPct = Math.round((group.correct / group.total) * 100);
      const row = document.createElement('div');
      row.className = 'flex items-center justify-between border-b border-slate-100 pb-3 last:border-0 last:pb-0';
      row.innerHTML =
        '<span class="font-medium text-brandDark">' + escapeHtml(group.name) + '</span>' +
        '<span class="text-sm text-brandGray">' + group.correct + ' / ' + group.total + ' · ' + groupPct + '%</span>';
      if (resultsReview) resultsReview.appendChild(row);
    });

    showView(resultsView);
  }

  if (resultsRetakeBtn) resultsRetakeBtn.addEventListener('click', function () {
    finishing = false;
    showView(guidelinesView);
  });
  if (resultsContinueBtn) {
    resultsContinueBtn.addEventListener('click', function () {
      backToMain();
    });
  }
})();
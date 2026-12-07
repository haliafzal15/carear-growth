// The page, the chat history list and past conversations are rendered by the server
// (templates/career_clarity.html). This script only runs the live AI conversation:
// it sends messages to POST /chat, appends the bubbles, and keeps the history list in sync.
(function () {
  const BASE_URL = '/app/career-clarity';
  const DEFAULT_TITLE = 'AI Career Coach';

  const chatMessages = document.getElementById('chatMessages');
  const chatChips = document.getElementById('chatChips');
  const chatForm = document.getElementById('chatForm');
  const chatInput = document.getElementById('chatInput');
  const newChatBtn = document.getElementById('newChatBtn');
  const historyToggleBtn = document.getElementById('historyToggleBtn');
  const historyPanel = document.getElementById('chatHistoryPanel');
  const historyList = document.getElementById('chatHistoryList');
  const historyEmpty = document.getElementById('chatHistoryEmpty');
  const chatTitle = document.getElementById('chatTitle');

  let currentConversationId = chatMessages.dataset.conversationId || null;
  let chatBusy = false;

  function escapeHtml(text) {
    return String(text)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function renderTable(table) {
    if (!table || !Array.isArray(table.headers) || !Array.isArray(table.rows) || table.headers.length < 2) {
      return '';
    }
    let html = '<div class="chat-table-wrap"><table class="chat-table"><thead><tr>';
    table.headers.forEach(function (h) {
      html += '<th scope="col">' + escapeHtml(h) + '</th>';
    });
    html += '</tr></thead><tbody>';
    table.rows.forEach(function (row) {
      if (!Array.isArray(row)) return;
      html += '<tr>';
      table.headers.forEach(function (_h, i) {
        html += '<td>' + escapeHtml(row[i] || '') + '</td>';
      });
      html += '</tr>';
    });
    html += '</tbody></table></div>';
    return html;
  }

  function renderMarkdown(text) {
    if (typeof marked !== 'undefined') {
      return marked.parse(text, { breaks: true });
    }
    return escapeHtml(text);
  }

  function addMessage(text, fromUser, table) {
    const row = document.createElement('div');
    row.className = fromUser ? 'msg-row flex gap-2 justify-end' : 'msg-row flex gap-2';
    if (fromUser) {
      row.innerHTML = '<div class="msg-bubble msg-user">' + escapeHtml(text) + '</div>';
    } else {
      const tableHtml = renderTable(table);
      const wide = tableHtml ? ' chat-bubble-wide' : '';
      row.innerHTML = '<span class="msg-avatar">AI</span>' +
        '<div class="msg-bubble msg-ai' + wide + '">' +
        (text ? '<div class="chat-bubble-text markdown-prose">' + renderMarkdown(text) + '</div>' : '') +
        tableHtml +
        '</div>';
    }
    chatMessages.appendChild(row);
    chatMessages.scrollTop = chatMessages.scrollHeight;
    return row;
  }

  function formatWhen(iso) {
    const d = new Date(iso);
    if (isNaN(d.getTime())) return '';
    const days = Math.floor((Date.now() - d.getTime()) / 86400000);
    if (days <= 0 && new Date().getDate() === d.getDate()) return 'Today';
    if (days <= 1) return 'Yesterday';
    return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
  }

  // Same markup as the server-rendered list; used after a reply changes the list.
  function renderHistory(conversations) {
    historyEmpty.classList.toggle('hidden', conversations.length > 0);
    historyList.innerHTML = conversations.map(function (c) {
      const active = c.id === currentConversationId;
      return (
        '<div class="chat-history-item group flex items-center gap-1 rounded-xl px-3 py-2 transition-colors ' +
          (active ? 'bg-mint/60' : 'hover:bg-slate-50') + '" data-id="' + escapeHtml(c.id) + '">' +
          '<a href="' + BASE_URL + '?c=' + encodeURIComponent(c.id) + '" class="min-w-0 flex-1 block">' +
            '<p class="text-xs font-semibold text-brandDark truncate">' + escapeHtml(c.title) + '</p>' +
            '<p class="text-xs text-brandGray mt-0.5">' + formatWhen(c.updated_at) + '</p>' +
          '</a>' +
          '<button type="button" class="chat-history-delete text-brandGray hover:text-red-600 text-sm font-semibold px-1 opacity-0 group-hover:opacity-100 focus:opacity-100 transition-opacity" aria-label="Delete chat">&times;</button>' +
        '</div>'
      );
    }).join('');
  }

  async function refreshHistory() {
    try {
      const conversations = await CareerCoachAPI.apiRequest('/chat/conversations');
      renderHistory(conversations);
      const current = conversations.find(function (c) { return c.id === currentConversationId; });
      if (current) chatTitle.textContent = current.title;
    } catch (err) { /* the list stays as it was */ }
  }

  async function askCoach(text) {
    if (!text || chatBusy) return;
    chatBusy = true;
    chatForm.querySelectorAll('input, button').forEach(function (el) { el.disabled = true; });
    chatChips.classList.add('hidden');
    addMessage(text, true);
    const thinking = addMessage('Thinking…', false);
    try {
      const data = await CareerCoachAPI.apiRequest('/chat', {
        method: 'POST',
        body: JSON.stringify({ message: text, conversation_id: currentConversationId }),
        timeoutMs: 35000,
      });
      const reply = (data && data.reply) || 'Sorry, I could not reply just now.';
      if (thinking.parentNode) thinking.parentNode.removeChild(thinking);
      addMessage(reply, false, data && data.table);
      if (data && data.conversation_id) {
        const isNew = currentConversationId !== data.conversation_id;
        currentConversationId = data.conversation_id;
        if (isNew) history.replaceState(null, '', BASE_URL + '?c=' + encodeURIComponent(currentConversationId));
        refreshHistory();
        if (pathsPanel) {
          pathsPanel.dataset.hasChats = '1';
          loadCareerPaths(true);
        }
      }
    } catch (err) {
      if (thinking.parentNode) thinking.parentNode.removeChild(thinking);
      addMessage(err.message || 'Could not reach Career Clarity.', false);
    } finally {
      chatBusy = false;
      chatForm.querySelectorAll('input, button').forEach(function (el) { el.disabled = false; });
      if (chatInput) chatInput.focus();
    }
  }

  chatMessages.scrollTop = chatMessages.scrollHeight;

  chatChips.addEventListener('click', function (e) {
    const chip = e.target.closest('.chat-chip');
    if (chip) askCoach(chip.textContent.trim());
  });

  chatForm.addEventListener('submit', function (e) {
    e.preventDefault();
    const val = chatInput.value.trim();
    if (!val || chatBusy) return;
    chatInput.value = '';
    askCoach(val);
  });

  // "+ New chat" and history entries are plain links; don't navigate away mid-reply.
  document.addEventListener('click', function (e) {
    const link = e.target.closest('#newChatBtn, .chat-history-item a');
    if (link && chatBusy) e.preventDefault();
  });

  historyToggleBtn.addEventListener('click', function () {
    historyPanel.classList.toggle('hidden');
  });

  historyList.addEventListener('click', async function (e) {
    const del = e.target.closest('.chat-history-delete');
    if (!del) return;
    const item = del.closest('.chat-history-item');
    const id = item.dataset.id;
    
    const confirmed = await CareerCoachAPI.confirm('Delete this chat? This cannot be undone.');
    if (!confirmed) return;
    
    try {
      await CareerCoachAPI.apiRequest('/chat/conversations/' + id, { method: 'DELETE' });
    } catch (err) {
      CareerCoachAPI.toast(err.message || 'Could not delete this chat.', true);
      return;
    }
    if (id === currentConversationId) {
      window.location.href = BASE_URL;
      return;
    }
    item.remove();
    historyEmpty.classList.toggle('hidden', historyList.children.length > 0);
  });

  // Parse existing server-rendered AI messages
  document.querySelectorAll('.msg-ai .chat-bubble-text').forEach(function(el) {
    if (!el.dataset.parsed) {
      el.classList.add('markdown-prose');
      el.innerHTML = renderMarkdown(el.textContent);
      el.dataset.parsed = 'true';
    }
  });

  // ---------- Recommended career paths (worked out from the user's saved chat sessions) ----------
  const pathsPanel = document.getElementById('careerPathsPanel');
  const pathsList = document.getElementById('careerPathsList');
  const pathsRefreshBtn = document.getElementById('careerPathsRefresh');
  const PATHS_CACHE_KEY = 'careercoach_career_paths';
  const PATHS_EMPTY_NOTE = 'Chat with the AI Career Coach about your interests and skills, and your recommended career paths will appear here.';
  let selectedPath = pathsPanel ? (pathsPanel.dataset.selected || '') : '';
  let pathsBasis = pathsPanel ? (pathsPanel.dataset.basis || '') : '';
  let currentPaths = [];
  let pathsBusy = false;
  let pathsStale = false;

  // Feather-style icons, picked by keywords in the career title.
  const PATH_ICONS = [
    [/data|machine|learning|analy|statist|financ|econom|\bai\b/i, '<path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 5-6"/>'],
    [/software|develop|program|web|coder|computer|\bit\b|cyber|security/i, '<polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>'],
    [/health|medic|doctor|nurs|pharm|clinic|bio/i, '<path d="M20.8 4.6a5.5 5.5 0 00-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 00-7.8 7.8l1 1.1L12 21l7.8-7.5 1-1.1a5.5 5.5 0 000-7.8z"/>'],
    [/design|creative|art|\bux\b|architect|media|writer|content/i, '<path d="M12 19l7-7 3 3-7 7-3-3z"/><path d="M18 13l-1.5-7.5L2 2l3.5 14.5L13 18l5-5z"/><path d="M2 2l7.6 7.6"/><circle cx="11" cy="11" r="2"/>'],
    [/law|legal|attorney|lawyer|policy|justice/i, '<path d="M12 3v18"/><path d="M5 7h14"/><path d="M5 7l-3 7a4 4 0 006 0L5 7z"/><path d="M19 7l-3 7a4 4 0 006 0l-3-7z"/>'],
    [/business|manage|market|entrepreneur|account|consult|sales|product/i, '<rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 7V5a2 2 0 00-2-2h-4a2 2 0 00-2 2v2"/>'],
    [/educat|teach|research|academ|professor|scien/i, '<path d="M22 10L12 5 2 10l10 5 10-5z"/><path d="M6 12v5c3 2 9 2 12 0v-5"/>'],
    [/engineer|mechanic|electric|civil|robot|technician/i, '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M4.9 19.1L7 17M17 7l2.1-2.1"/>'],
  ];
  const PATH_ICON_DEFAULT = '<circle cx="12" cy="12" r="9"/><path d="M15.5 8.5l-2 5-5 2 2-5 5-2z"/>';

  function pathIconSvg(title) {
    for (let i = 0; i < PATH_ICONS.length; i++) {
      if (PATH_ICONS[i][0].test(title)) return PATH_ICONS[i][1];
    }
    return PATH_ICON_DEFAULT;
  }

  function showPathsNote(text) {
    if (pathsList) pathsList.innerHTML = '<p class="cp-note">' + escapeHtml(text) + '</p>';
  }

  function renderPaths() {
    pathsList.innerHTML = currentPaths.map(function (p, i) {
      const selected = p.title === selectedPath;
      return (
        '<div class="cp-card">' +
          '<div class="cp-icon' + (i === 0 ? ' is-top' : '') + '"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + pathIconSvg(p.title) + '</svg></div>' +
          '<div class="cp-body"><p class="cp-title">' + escapeHtml(p.title) + '</p>' +
            (p.description ? '<p class="cp-desc">' + escapeHtml(p.description) + '</p>' : '') + '</div>' +
          '<div class="cp-side"><span class="cp-match">' + Number(p.match) + '% Match</span>' +
            '<button type="button" class="cp-select' + (i === 0 ? ' is-top' : '') + '" data-title="' + escapeHtml(p.title) + '" aria-pressed="' + selected + '">' +
              (selected ? 'Selected' : 'Select') + '</button></div>' +
        '</div>'
      );
    }).join('');
  }

  async function loadCareerPaths(force) {
    if (!pathsPanel) return;
    if (pathsBusy) {
      if (force) pathsStale = true;
      return;
    }
    if (!force) {
      if (pathsPanel.dataset.hasChats !== '1') { showPathsNote(PATHS_EMPTY_NOTE); return; }
      try {
        const cached = JSON.parse(sessionStorage.getItem(PATHS_CACHE_KEY) || 'null');
        if (cached && cached.basis === pathsBasis) {
          currentPaths = cached.paths || [];
          if (currentPaths.length) renderPaths(); else showPathsNote(PATHS_EMPTY_NOTE);
          return;
        }
      } catch (err) { /* no usable cache; fetch fresh */ }
    }
    pathsBusy = true;
    pathsRefreshBtn.disabled = true;
    pathsList.setAttribute('aria-busy', 'true');
    pathsList.innerHTML = '<div class="cp-skeleton"></div><div class="cp-skeleton"></div><div class="cp-skeleton"></div>';
    try {
      const data = await CareerCoachAPI.apiRequest('/chat/career-paths');
      currentPaths = (data && data.paths) || [];
      pathsBasis = (data && data.basis) || pathsBasis;
      try { sessionStorage.setItem(PATHS_CACHE_KEY, JSON.stringify({ basis: pathsBasis, paths: currentPaths })); } catch (err) { /* cache is optional */ }
      if (currentPaths.length) renderPaths(); else showPathsNote(PATHS_EMPTY_NOTE);
    } catch (err) {
      showPathsNote(err.message || "Couldn't load career recommendations. Try Refresh.");
    } finally {
      pathsBusy = false;
      pathsRefreshBtn.disabled = false;
      pathsList.removeAttribute('aria-busy');
      if (pathsStale) {
        pathsStale = false;
        loadCareerPaths(true);
      }
    }
  }

  if (pathsPanel) {
    pathsRefreshBtn.addEventListener('click', function () { loadCareerPaths(true); });

    pathsList.addEventListener('click', async function (e) {
      const btn = e.target.closest('.cp-select');
      if (!btn || btn.disabled) return;
      const title = btn.dataset.title;
      if (title === selectedPath) return;
      btn.disabled = true;
      try {
        await CareerCoachAPI.apiRequest('/students/profile', { method: 'PATCH', body: JSON.stringify({ preferred_field: title }) });
        selectedPath = title;
        renderPaths();
        CareerCoachAPI.toast('Selected "' + title + '". We will use it when recommending universities.');
      } catch (err) {
        btn.disabled = false;
        const noProfile = /profile not found/i.test(err.message || '');
        CareerCoachAPI.toast(noProfile ? 'Save your profile first, then you can select a career path.' : (err.message || 'Could not save your choice.'), true);
      }
    });

    loadCareerPaths(false);
  }

  // Career Clarity path choice (Yes -> hide chatbot, No -> show chatbot)
  const pathChoice = document.getElementById('pathChoice');
  const chatContainer = document.getElementById('chatContainer');
  const pathKnownCard = document.getElementById('pathKnownCard');
  const STORAGE_KEY = 'careercoach_clarity_path_choice';

  if (pathChoice && chatContainer) {
    function setPathChoice(choice) {
      const isGuidance = choice === 'no';
      const yesRadio = pathChoice.querySelector('input[value="yes"]');
      const noRadio = pathChoice.querySelector('input[value="no"]');
      if (yesRadio) yesRadio.checked = !isGuidance;
      if (noRadio) noRadio.checked = isGuidance;

      chatContainer.classList.toggle('hidden', !isGuidance);
      chatContainer.style.display = isGuidance ? '' : 'none';
      if (pathKnownCard) {
        pathKnownCard.classList.toggle('hidden', isGuidance);
        pathKnownCard.style.display = isGuidance ? 'none' : '';
      }
    }

    const urlParams = new URLSearchParams(window.location.search);
    const hasConversationParam = !!urlParams.get('c');
    let initialChoice = 'no';
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (hasConversationParam) {
        initialChoice = 'no';
      } else if (saved === 'yes' || saved === 'no') {
        initialChoice = saved;
      }
    } catch (err) {
      initialChoice = 'no';
    }

    setPathChoice(initialChoice);

    pathChoice.addEventListener('change', function (e) {
      if (e.target.name === 'pathKnown') {
        const choice = e.target.value;
        setPathChoice(choice);
        try {
          localStorage.setItem(STORAGE_KEY, choice);
        } catch (err) {}
      }
    });
  }
})();

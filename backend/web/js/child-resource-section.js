// Generic add/edit/delete list UI for a student-profile child resource
// (education, scholarships, certifications, awards, skills, work experience).
// Shared by profile.js and skill_verification.js so both drive the same
// CRUD logic against /students/profile/{endpoint} from one implementation.
var ChildResourceSection = (function () {
  function escapeHtml(str) {
    return String(str == null ? '' : str).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function toDateInputValue(value) {
    return value ? String(value).slice(0, 10) : '';
  }

  function buildFieldInput(field, value) {
    const id = 'field-' + field.name;
    if (field.type === 'select') {
      const options = field.options.map(function (opt) {
        return '<option value="' + escapeHtml(opt) + '"' + (opt === value ? ' selected' : '') + '>' + escapeHtml(opt) + '</option>';
      }).join('');
      return '<select id="' + id + '" class="field mt-1 w-full rounded-lg px-3 py-2 text-sm text-brandDark">' + options + '</select>';
    }
    const inputValue = field.type === 'date' ? toDateInputValue(value) : (value == null ? '' : value);
    const reqAttr = field.optional ? '' : ' required';
    const minAttr = field.type === 'number' ? ' min="0" step="any"' : '';
    return '<input type="' + field.type + '" id="' + id + '" value="' + escapeHtml(inputValue) + '"' + reqAttr + minAttr + ' class="field mt-1 w-full rounded-lg px-3 py-2 text-sm text-brandDark">';
  }

  // config: { key, endpoint, title, fields, summary }
  // container: DOM element to mount into
  // deps: {
  //   apiRequest: required, same signature as CareerCoachAPI.apiRequest
  //   onStatus: optional (message, isError) => void, for save/delete errors
  //   enabled: optional bool (default true) — whether the "+ Add" button starts enabled
  //   wrapper: optional bool (default true) — false renders just the list/form/add-button
  //            into `container` instead of building its own card, for pages that already
  //            provide their own card chrome
  //   onChange: optional (items) => void, called after every load/mutation
  //   root: optional element of a server-rendered card (.add-btn, .list rows with data-id + data-item
  //         JSON, .item-form). The list is not fetched or repainted; after add/edit/delete the page
  //         calls deps.afterMutate() (e.g. a reload), so the server renders the fresh list.
  // }
  function init(config, container, deps) {
    deps = deps || {};
    const apiRequest = deps.apiRequest;
    const onStatus = deps.onStatus || function () {};
    const onChange = deps.onChange || function () {};
    const useWrapper = deps.wrapper !== false;
    let enabled = deps.enabled !== false;
    let items = [];
    let editingId = null;

    function afterMutate() {
      return hydrated ? deps.afterMutate() : load();
    }

    const shellHtml =
      '<div class="section-head flex items-center justify-between mb-3">' +
        (useWrapper ? '<h2 class="font-display text-lg font-semibold text-brandDark">' + escapeHtml(config.title) + '</h2>' : '<span></span>') +
        '<button type="button" aria-label="Add ' + escapeHtml(config.title.toLowerCase()) + '" class="add-btn inline-flex items-center gap-1.5 bg-brandDark text-white text-xs font-semibold px-3 py-1.5 rounded-full hover:brightness-110 transition-all disabled:opacity-40 disabled:cursor-not-allowed">+ Add</button>' +
      '</div>' +
      '<div class="list space-y-2"></div>' +
      '<form class="item-form hidden space-y-2.5 mt-3 pt-3 border-t border-slate-100"></form>';

    const hydrated = !!deps.root;
    let root;
    if (hydrated) {
      root = deps.root;
    } else if (useWrapper) {
      root = document.createElement('div');
      root.className = 'relative z-10 bg-white rounded-[24px] shadow-premium border border-white overflow-hidden';
      root.innerHTML = '<div class="p-5 md:p-6 card-pad">' + shellHtml + '</div>';
      container.appendChild(root);
    } else {
      root = document.createElement('div');
      root.innerHTML = shellHtml;
      container.innerHTML = '';
      container.appendChild(root);
    }

    const addBtn = root.querySelector('.add-btn');
    // When the page already renders its own heading row, hand it the "+ Add"
    // button instead of stacking a second, near-empty header row underneath.
    if (deps.addButtonSlot) {
      deps.addButtonSlot.appendChild(addBtn);
      root.querySelector('.section-head').remove();
    }
    const listEl = root.querySelector('.list');
    const formEl = root.querySelector('.item-form');

    addBtn.disabled = !enabled;
    addBtn.title = enabled ? '' : 'Save your profile above first.';

    function renderForm(item) {
      editingId = item ? item.id : null;
      formEl.innerHTML = config.fields.map(function (field) {
        return '<div><label class="text-xs font-semibold text-brandGray uppercase tracking-wide">' + escapeHtml(field.label) + '</label>' +
          buildFieldInput(field, item ? item[field.name] : '') + '</div>';
      }).join('') +
        '<div class="flex items-center justify-end gap-2 pt-1">' +
          '<button type="button" class="cancel-btn text-sm font-semibold text-brandGray hover:text-brandDark px-3 py-2">Cancel</button>' +
          '<button type="submit" class="text-sm font-semibold text-white bg-brandDark px-4 py-2 rounded-full hover:brightness-110">Save</button>' +
        '</div>';
      formEl.classList.remove('hidden');
      formEl.querySelector('.cancel-btn').addEventListener('click', function () {
        formEl.classList.add('hidden');
        editingId = null;
      });
    }

    function renderList() {
      if (!hydrated) {
        if (!items.length) {
          listEl.innerHTML = '<p class="text-xs text-brandGray">Nothing added yet.</p>';
          return;
        }
        listEl.innerHTML = items.map(function (item) {
        return '<div class="flex items-center justify-between gap-2 text-sm text-brandDark bg-brandBg/60 rounded-lg px-3 py-2" data-id="' + item.id + '">' +
          '<span class="truncate">' + config.summary(item) + '</span>' +
          '<span class="flex items-center gap-2 shrink-0">' +
            '<button type="button" class="edit-btn text-xs font-semibold text-brandGray hover:text-brandDark">Edit</button>' +
            '<button type="button" class="delete-btn text-xs font-semibold text-red-500 hover:text-red-700">Delete</button>' +
          '</span>' +
        '</div>';
        }).join('');
      }
      bindRows();
    }

    function bindRows() {
      listEl.querySelectorAll('[data-id]').forEach(function (row) {
        const id = row.getAttribute('data-id');
        row.querySelector('.edit-btn').addEventListener('click', function () {
          const item = items.find(function (i) { return String(i.id) === id; });
          renderForm(item);
        });
        row.querySelector('.delete-btn').addEventListener('click', async function () {
          const confirmed = await window.CareerCoachAPI.confirm('Delete this entry?');
          if (!confirmed) return;
          try {
            await apiRequest('/students/profile/' + config.endpoint + '/' + id, { method: 'DELETE' });
            await afterMutate();
          } catch (err) {
            onStatus(err.message, true);
          }
        });
      });
    }

    async function load() {
      if (!enabled) {
        items = [];
        renderList();
        onChange(items);
        return;
      }
      try {
        items = await apiRequest('/students/profile/' + config.endpoint);
      } catch (err) {
        items = [];
      }
      renderList();
      onChange(items);
    }

    addBtn.addEventListener('click', function () {
      if (addBtn.disabled) return;
      renderForm(null);
    });

    const MEANINGFUL_TEXT = /^(?=.*[A-Za-z])[A-Za-z0-9][A-Za-z0-9 .,'&()/+#-]*$/;

    formEl.addEventListener('submit', async function (e) {
      e.preventDefault();
      const payload = {};
      for (let i = 0; i < config.fields.length; i++) {
        const field = config.fields[i];
        const el = formEl.querySelector('#field-' + field.name);
        const raw = el.value.trim();
        if (!field.optional && raw === '') {
          onStatus(field.label + ' is required.', true);
          el.focus();
          return;
        }
        if (field.type === 'text' && raw !== '' && !MEANINGFUL_TEXT.test(raw)) {
          onStatus(field.label + ' must contain valid text (not random numbers or symbols).', true);
          el.focus();
          return;
        }
        if (field.type === 'number' && raw !== '') {
          const num = Number(raw);
          if (isNaN(num) || num < 0) {
            onStatus(field.label + ' must be a valid non-negative number.', true);
            el.focus();
            return;
          }
        }
        payload[field.name] = raw === '' ? null : raw;
      }
      if (payload.start_date && payload.end_date && payload.end_date < payload.start_date) {
        onStatus('End date cannot be before start date.', true);
        return;
      }
      if (payload.issue_date && payload.expiration_date && payload.expiration_date < payload.issue_date) {
        onStatus('Expiration date cannot be before issue date.', true);
        return;
      }
      try {
        await apiRequest('/students/profile/' + config.endpoint + (editingId ? '/' + editingId : ''), {
          method: editingId ? 'PATCH' : 'POST',
          body: JSON.stringify(payload),
        });
        formEl.classList.add('hidden');
        editingId = null;
        await afterMutate();
        if (!hydrated) onStatus('Saved.');
      } catch (err) {
        onStatus(err.message, true);
      }
    });

    if (hydrated) {
      items = Array.prototype.map.call(listEl.querySelectorAll('[data-item]'), function (row) {
        return JSON.parse(row.getAttribute('data-item'));
      });
      bindRows();
    } else {
      load();
    }

    return {
      setEnabled: function (next) {
        const wasDisabled = !enabled;
        enabled = next;
        addBtn.disabled = !enabled;
        addBtn.title = enabled ? '' : 'Save your profile above first.';
        if (enabled && wasDisabled && !hydrated) load();
      },
      getItems: function () { return items; },
      reload: load,
    };
  }

  return { init: init };
})();

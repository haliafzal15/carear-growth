// The profile form, its saved values, the child-resource lists and the latest skill score are rendered
// by the server (templates/profile.html). This script only handles what must run in the browser:
// saving (JSON API), the add/edit/delete of list entries, the local photo preview and the local draft.
(function () {
  const apiRequest = CareerCoachAPI.apiRequest;
  const FLASH_KEY = 'careercoach_flash';

  // Show a message that was queued right before a page reload.
  try {
    const flash = sessionStorage.getItem(FLASH_KEY);
    if (flash) {
      sessionStorage.removeItem(FLASH_KEY);
      CareerCoachAPI.toast(flash);
    }
  } catch (err) {}

  function reloadWithMessage(message) {
    try { sessionStorage.setItem(FLASH_KEY, message); } catch (err) {}
    window.location.reload();
  }

  // ---------- Photo upload with preview (client-side only; no backend field for it yet) ----------
  const uploadBtn = document.getElementById('uploadBtn');
  const photoInput = document.getElementById('photoInput');
  const avatarPreview = document.getElementById('avatarPreview');

  if (uploadBtn && photoInput && avatarPreview) {
    uploadBtn.addEventListener('click', function () { photoInput.click(); });

    photoInput.addEventListener('change', function () {
      const file = photoInput.files && photoInput.files[0];
      if (!file) return;
      if (!/^image\/(png|jpeg)$/.test(file.type)) {
        CareerCoachAPI.toast('Please choose a PNG or JPG image.', true);
        photoInput.value = '';
        return;
      }
      if (file.size > 5 * 1024 * 1024) {
        CareerCoachAPI.toast('Image must be under 5MB.', true);
        photoInput.value = '';
        return;
      }
      const reader = new FileReader();
      reader.onload = function (e) {
        avatarPreview.style.backgroundImage = 'url(' + e.target.result + ')';
        avatarPreview.classList.add('has-photo');
        try { localStorage.setItem('careercoach_photo', e.target.result); } catch (err) {}
      };
      reader.readAsDataURL(file);
    });

    try {
      const savedPhoto = localStorage.getItem('careercoach_photo');
      if (savedPhoto) {
        avatarPreview.style.backgroundImage = 'url(' + savedPhoto + ')';
        avatarPreview.classList.add('has-photo');
      }
    } catch (err) {}
  }

  // ---------- Profile form (POST on first save, PATCH afterwards) ----------
  const form = document.getElementById('profileForm');
  const statusEl = document.getElementById('formStatus');
  const hasProfile = !!form && form.getAttribute('data-has-profile') === '1';

  function val(id) {
    const input = document.getElementById(id);
    return input ? input.value.trim() : '';
  }

  function showStatus(message, isError) {
    if (!statusEl) return;
    statusEl.textContent = message;
    statusEl.style.opacity = '1';
    statusEl.className = 'text-xs font-semibold h-4 transition-opacity opacity-100 ' + (isError ? 'text-red-500' : 'text-emerald-600');
    setTimeout(function () { statusEl.style.opacity = '0'; }, 2500);
  }

  const MANDATORY_FIELDS = [
    { id: 'university', name: 'Current university' },
    { id: 'degree', name: 'Degree program' },
    { id: 'semester', name: 'Semester' },
    { id: 'gpa', name: 'GPA' },
    { id: 'graduationYear', name: 'Graduation year' },
    { id: 'country', name: 'Country of residence' },
    { id: 'nationality', name: 'Nationality' },
  ];

  function clearFieldErrors() {
    MANDATORY_FIELDS.forEach(function (f) {
      const el = document.getElementById(f.id);
      if (el) el.classList.remove('border-rose-500', 'bg-rose-50/40');
    });
  }

  function markFieldError(id) {
    const el = document.getElementById(id);
    if (el) {
      el.classList.add('border-rose-500', 'bg-rose-50/40');
      el.focus();
    }
  }

  // Clear red border when user types into any mandatory field
  MANDATORY_FIELDS.forEach(function (f) {
    const el = document.getElementById(f.id);
    if (el) {
      el.addEventListener('input', function () {
        el.classList.remove('border-rose-500', 'bg-rose-50/40');
      });
    }
  });

  function validate(data) {
    clearFieldErrors();

    // 1. Mandatory fields check
    for (let i = 0; i < MANDATORY_FIELDS.length; i++) {
      const f = MANDATORY_FIELDS[i];
      const val = data[f.id];
      if (!val || !String(val).trim()) {
        markFieldError(f.id);
        return f.name + ' is mandatory. Please fill it in.';
      }
    }

    // 2. Meaningful text checks (reject random numbers/symbols)
    const MEANINGFUL_TEXT = /^(?=.*[A-Za-z])[A-Za-z0-9][A-Za-z0-9 .,'&()/+#-]*$/;
    const SEMESTER_RE = /^[A-Za-z0-9][A-Za-z0-9 .-]{0,29}$/;
    if (!MEANINGFUL_TEXT.test(data.university)) {
      markFieldError('university');
      return 'Current university must be a valid university name (not random numbers or symbols).';
    }
    if (!MEANINGFUL_TEXT.test(data.degree)) {
      markFieldError('degree');
      return 'Degree program must be a valid program name (not random numbers or symbols).';
    }
    if (!SEMESTER_RE.test(data.semester)) {
      markFieldError('semester');
      return 'Please enter a valid semester (e.g. 6th or Fall 2026).';
    }

    // 3. GPA & scale validation: minimum 2.0 (no university awards degree below 2.0)
    const gpaVal = parseFloat(data.gpa);
    if (isNaN(gpaVal)) {
      markFieldError('gpa');
      return 'GPA must be a valid number.';
    }
    const rawScale = data.gpaScale ? data.gpaScale.trim() : '4.0';
    const scaleVal = Number(rawScale);
    if (!rawScale || isNaN(scaleVal) || scaleVal < 2.0 || scaleVal > 100.0) {
      markFieldError('gpaScale');
      return 'GPA scale must be a valid number between 2.0 and 100.0.';
    }
    if (gpaVal < 2.0) {
      markFieldError('gpa');
      return 'CGPA cannot be below 2.0. Universities do not award degrees below 2.0 CGPA.';
    }
    if (gpaVal > scaleVal) {
      markFieldError('gpa');
      return 'GPA (' + gpaVal + ') cannot exceed GPA scale (' + scaleVal + ').';
    }

    // 4. Graduation year validation
    const gradYear = parseInt(data.graduationYear, 10);
    if (isNaN(gradYear) || gradYear < 1950 || gradYear > 2100) {
      markFieldError('graduationYear');
      return 'Please enter a valid 4-digit graduation year.';
    }

    // 5. Country / nationality must contain alphabets only
    const ALPHABETS_ONLY = /^[A-Za-z]+([ '-][A-Za-z]+)*$/;
    if (!ALPHABETS_ONLY.test(data.country)) {
      markFieldError('country');
      return 'Country of residence must contain alphabets only.';
    }
    if (!ALPHABETS_ONLY.test(data.nationality)) {
      markFieldError('nationality');
      return 'Nationality must contain alphabets only.';
    }

    return null;
  }


  if (form) {
    form.addEventListener('submit', async function (e) {
      e.preventDefault();
      const data = {
        university: val('university'),
        degree: val('degree'),
        semester: val('semester'),
        gpa: val('gpa'),
        gpaScale: val('gpaScale'),
        graduationYear: val('graduationYear'),
        country: val('country'),
        nationality: val('nationality'),
      };
      const error = validate(data);
      if (error) {
        showStatus(error, true);
        CareerCoachAPI.toast(error, true);
        return;
      }

      const payload = {
        current_university: data.university,
        degree_program: data.degree,
        semester: data.semester,
        gpa: data.gpa,
        gpa_scale: data.gpaScale ? data.gpaScale : '4.0',
        graduation_year: parseInt(data.graduationYear, 10),
        country: data.country,
        nationality: data.nationality,
      };

      try {
        await apiRequest('/students/profile', {
          method: hasProfile ? 'PATCH' : 'POST',
          body: JSON.stringify(payload),
        });
        try { sessionStorage.setItem(FLASH_KEY, 'Profile saved.'); } catch (err) {}
        window.location.href = '/app/skill-verification';
      } catch (err) {
        CareerCoachAPI.toast(err.message, true);
      }
    });

    const saveBtn = document.getElementById('saveAndContinueBtn');
    if (saveBtn) {
      saveBtn.addEventListener('click', function (e) {
        if (e.target.form !== form) {
          e.preventDefault();
          if (typeof form.requestSubmit === 'function') {
            form.requestSubmit(saveBtn);
          } else {
            form.dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }));
          }
        }
      });
    }
  }

  // ---------- Child-resource sections (education, scholarships, certifications, awards, work experience) ----------
  // Skills are managed on the Skill verification page instead. The lists themselves are server-rendered;
  // ChildResourceSection only wires up add/edit/delete against /students/profile/<endpoint>.
  const SECTION_CONFIGS = {
    education: {
      endpoint: 'education',
      title: 'Education history',
      fields: [
        { name: 'institution_name', label: 'Institution', type: 'text' },
        { name: 'degree', label: 'Degree', type: 'text' },
        { name: 'field_of_study', label: 'Field of study', type: 'text' },
        { name: 'start_date', label: 'Start date', type: 'date' },
        { name: 'end_date', label: 'End date', type: 'date', optional: true },
      ],
    },
    scholarships: {
      endpoint: 'scholarships',
      title: 'Scholarships won',
      fields: [
        { name: 'scholarship_name', label: 'Scholarship name', type: 'text' },
        { name: 'amount', label: 'Amount', type: 'number' },
        { name: 'awarded_date', label: 'Awarded date', type: 'date' },
      ],
    },
    certifications: {
      endpoint: 'certifications',
      title: 'Certifications',
      fields: [
        { name: 'certification_name', label: 'Certification', type: 'text' },
        { name: 'issuing_organization', label: 'Issuing organization', type: 'text' },
        { name: 'issue_date', label: 'Issue date', type: 'date' },
        { name: 'expiration_date', label: 'Expiration date', type: 'date', optional: true },
      ],
    },
    awards: {
      endpoint: 'awards',
      title: 'Awards',
      fields: [
        { name: 'award_name', label: 'Award name', type: 'text' },
        { name: 'awarding_organization', label: 'Awarding organization', type: 'text' },
        { name: 'award_date', label: 'Award date', type: 'date' },
      ],
    },
    'work-experience': {
      endpoint: 'work-experience',
      title: 'Work experience',
      fields: [
        { name: 'company_name', label: 'Company', type: 'text' },
        { name: 'position_title', label: 'Position', type: 'text' },
        { name: 'job_type', label: 'Job type', type: 'select', options: ['Full-time', 'Part-time', 'Internship', 'Contract', 'Freelance'] },
        { name: 'start_date', label: 'Start date', type: 'date' },
        { name: 'end_date', label: 'End date', type: 'date', optional: true },
      ],
    },
  };

  document.querySelectorAll('[data-section]').forEach(function (card) {
    const config = SECTION_CONFIGS[card.getAttribute('data-section')];
    if (!config) return;
    ChildResourceSection.init(config, null, {
      apiRequest: apiRequest,
      onStatus: function (message, isError) { CareerCoachAPI.toast(message, isError); },
      enabled: hasProfile,
      root: card,
      afterMutate: function () { reloadWithMessage('Saved.'); },
    });
  });
})();

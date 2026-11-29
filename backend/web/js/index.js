// Matrix dataset configuration simulating back-end profile generation
        const dataMatrix = {
            "3.9": {
                "UK & Canada": {
                    "univCount": 12, "scholarCount": 5,
                    "chips": ["Oxford · Reach", "Cambridge · Stretch", "U. of Toronto · Match", "McGill · Match"]
                },
                "USA": {
                    "univCount": 14, "scholarCount": 6,
                    "chips": ["Harvard · Stretch", "MIT · Stretch", "Stanford · Stretch", "UC Berkeley · Match"]
                }
            },
            "3.4": {
                "UK & Canada": {
                    "univCount": 6, "scholarCount": 2,
                    "chips": ["U. of Toronto · Match", "UBC · Match", "Manchester · Reach", "Edinburgh · Reach"]
                },
                "USA": {
                    "univCount": 8, "scholarCount": 3,
                    "chips": ["NYU · Reach", "Boston U. · Match", "Penn State · Match", "Ohio State · Match"]
                }
            },
            "2.8": {
                "UK & Canada": {
                    "univCount": 3, "scholarCount": 0,
                    "chips": ["York U. · Match", "Coventry U. · Match", "Trent U. · Match"]
                },
                "USA": {
                    "univCount": 4, "scholarCount": 1,
                    "chips": ["Arizona State · Match", "Arlington · Match", "Western Michigan · Match"]
                }
            }
        };

        function runChatSimulation() {
            // Target layout nodes
            const gpaValue = document.getElementById('gpa-selector').value;
            const countryValue = document.getElementById('country-selector').value;
            const budgetValue = document.getElementById('budget-selector').value;

            const inputDisplay = document.getElementById('current-user-input');
            const univCountDisplay = document.getElementById('univ-count');
            const scholarCountDisplay = document.getElementById('scholar-count');
            const chipsContainer = document.getElementById('university-chips');

            // 1. Dynamic User Command Output Update
            inputDisplay.innerText = `${gpaValue} GPA, ${countryValue}, budget ~${budgetValue}/year.`;

            // 2. Fetch specific subset parameters from configuration matrix
            const dataset = dataMatrix[gpaValue][countryValue];

            // 3. Update DOM counters
            univCountDisplay.innerText = `${dataset.univCount} universities`;
            scholarCountDisplay.innerText = `${dataset.scholarCount} scholarships`;

            // 4. Flush and build context chips safely
            chipsContainer.innerHTML = "";
            dataset.chips.forEach(chipText => {
                const parts = chipText.split(' · ');
                const schoolName = parts[0];
                const statusType = parts[1];

                // Designate visual identity states based on application categorization rules
                let colorClass = "text-emerald-600";
                if(statusType === "Reach") colorClass = "text-amber-600";
                if(statusType === "Stretch") colorClass = "text-rose-600";

                const chipElement = document.createElement('span');
                chipElement.className = "bg-slate-100 text-brandDark border border-slate-200 px-3 py-1.5 rounded-full text-xs font-semibold opacity-0 transform translate-y-1 transition-all duration-300";
                chipElement.innerHTML = `${schoolName} <span class="${colorClass} font-bold">· ${statusType}</span>`;
                
                chipsContainer.appendChild(chipElement);

                // Quick operational layout fade-in cascade
                setTimeout(() => {
                    chipElement.classList.remove('opacity-0', 'translate-y-1');
                }, 50);
            });
        }

        (function initLandingMotion() {
            const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
            const nav = document.querySelector('.site-nav');

            const onScroll = () => {
                if (!nav) return;
                nav.classList.toggle('is-scrolled', window.scrollY > 8);
            };
            onScroll();
            window.addEventListener('scroll', onScroll, { passive: true });

            const revealEls = document.querySelectorAll('.reveal');
            if (reduce) {
                revealEls.forEach((el) => el.classList.add('is-visible'));
            } else if ('IntersectionObserver' in window) {
                const io = new IntersectionObserver((entries) => {
                    entries.forEach((entry) => {
                        if (!entry.isIntersecting) return;
                        entry.target.classList.add('is-visible');
                        io.unobserve(entry.target);
                    });
                }, { threshold: 0.16, rootMargin: '0px 0px -40px 0px' });
                revealEls.forEach((el) => io.observe(el));
            } else {
                revealEls.forEach((el) => el.classList.add('is-visible'));
            }

            const splitTitles = () => {
                document.querySelectorAll('.title-animate').forEach((el) => {
                    if (el.dataset.split === '1') return;
                    el.dataset.split = '1';
                    const nodes = Array.from(el.childNodes);
                    el.textContent = '';
                    let index = 0;
                    nodes.forEach((node) => {
                        if (node.nodeType === Node.TEXT_NODE) {
                            node.textContent.split(/(\s+)/).forEach((part) => {
                                if (!part) return;
                                if (/^\s+$/.test(part)) {
                                    el.appendChild(document.createTextNode(part));
                                    return;
                                }
                                const wrap = document.createElement('span');
                                wrap.className = 'title-word-wrap';
                                const word = document.createElement('span');
                                word.className = 'title-word';
                                word.style.setProperty('--i', String(index++));
                                word.textContent = part;
                                wrap.appendChild(word);
                                el.appendChild(wrap);
                            });
                            return;
                        }
                        if (node.nodeName === 'BR') {
                            el.appendChild(document.createElement('br'));
                            return;
                        }
                        if (node.nodeType === Node.ELEMENT_NODE) {
                            const wrap = document.createElement('span');
                            wrap.className = 'title-word-wrap';
                            const word = document.createElement('span');
                            word.className = 'title-word' + (node.classList.contains('title-accent') ? ' title-accent' : '');
                            word.style.setProperty('--i', String(index++));
                            word.textContent = node.textContent;
                            node.classList.forEach((cls) => {
                                if (cls !== 'title-accent') word.classList.add(cls);
                            });
                            wrap.appendChild(word);
                            el.appendChild(wrap);
                        }
                    });
                });
            };

            splitTitles();

            const titleEls = document.querySelectorAll('.title-animate');
            if (reduce) {
                titleEls.forEach((el) => el.classList.add('is-in'));
            } else if ('IntersectionObserver' in window) {
                const titleIo = new IntersectionObserver((entries) => {
                    entries.forEach((entry) => {
                        if (!entry.isIntersecting) return;
                        entry.target.classList.add('is-in');
                        titleIo.unobserve(entry.target);
                    });
                }, { threshold: 0.35, rootMargin: '0px 0px -8% 0px' });
                titleEls.forEach((el) => {
                    if (el.tagName === 'H1') {
                        setTimeout(() => el.classList.add('is-in'), 120);
                    } else {
                        titleIo.observe(el);
                    }
                });
            } else {
                titleEls.forEach((el) => el.classList.add('is-in'));
            }

            document.querySelectorAll('.chat-msg').forEach((msg, i) => {
                if (reduce) {
                    msg.classList.add('is-in');
                    return;
                }
                setTimeout(() => msg.classList.add('is-in'), 420 + i * 280);
            });

            const skillSection = document.querySelector('.skill-bars');
            const fillBars = () => {
                document.querySelectorAll('.skill-bar-fill').forEach((bar) => {
                    const width = bar.getAttribute('data-width') || '0';
                    bar.style.width = width + '%';
                });
                document.querySelectorAll('.skill-score').forEach((score) => {
                    const target = parseInt(score.getAttribute('data-target') || '0', 10);
                    if (reduce) {
                        score.textContent = String(target);
                        return;
                    }
                    const start = performance.now();
                    const duration = 900;
                    const tick = (now) => {
                        const t = Math.min(1, (now - start) / duration);
                        const eased = 1 - Math.pow(1 - t, 3);
                        score.textContent = String(Math.round(target * eased));
                        if (t < 1) requestAnimationFrame(tick);
                    };
                    requestAnimationFrame(tick);
                });
            };

            if (skillSection && 'IntersectionObserver' in window && !reduce) {
                const skillIo = new IntersectionObserver((entries) => {
                    entries.forEach((entry) => {
                        if (!entry.isIntersecting) return;
                        fillBars();
                        skillIo.unobserve(entry.target);
                    });
                }, { threshold: 0.35 });
                skillIo.observe(skillSection);
            } else {
                fillBars();
            }
        })();
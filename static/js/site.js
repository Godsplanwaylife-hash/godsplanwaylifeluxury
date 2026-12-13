(function () {
    const $ = function (s, r) { return (r || document).querySelector(s); };
    const $$ = function (s, r) { return Array.from((r || document).querySelectorAll(s)); };
    const fine = window.matchMedia('(pointer: fine)').matches;
    const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    const stack = $('#toasts');
    const dismiss = function (t) {
        t.classList.remove('show');
        setTimeout(function () { t.remove(); }, 400);
    };
    const arm = function (t, ms) {
        requestAnimationFrame(function () { t.classList.add('show'); });
        t.addEventListener('click', function () { dismiss(t); });
        setTimeout(function () { dismiss(t); }, ms);
    };

    function toast(message, type) {
        const t = document.createElement('div');
        t.className = 'toast toast-' + (type || 'info');
        t.textContent = message;
        stack.appendChild(t);
        arm(t, 4200);
    }

    $$('.toast', stack).forEach(function (t) { arm(t, 5600); });
    $$('[data-toast]').forEach(function (b) {
        b.addEventListener('click', function () { toast(b.dataset.toast, 'info'); });
    });

    const money = function (n) { return '₦' + Number(n).toLocaleString('en-US'); };

    const yearEl = $('#year');
    if (yearEl) yearEl.textContent = new Date().getFullYear();

    const nav = $('#nav');
    const bar = $('#progress');
    let lastY = window.scrollY;
    window.addEventListener('scroll', function () {
        const y = window.scrollY;
        const max = document.documentElement.scrollHeight - window.innerHeight;
        nav.classList.toggle('scrolled', y > 10);
        nav.classList.toggle('hide', y > lastY && y > 180 && !document.body.classList.contains('menu-open'));
        if (bar && max > 0) bar.style.transform = 'scaleX(' + Math.min(1, y / max) + ')';
        lastY = y;
    }, { passive: true });

    const burger = $('#burger');
    if (burger) {
        burger.addEventListener('click', function () {
            burger.setAttribute('aria-expanded', document.body.classList.toggle('menu-open'));
        });
        $$('#menu a').forEach(function (a) {
            a.addEventListener('click', function () { document.body.classList.remove('menu-open'); });
        });
    }

    $$('[data-split]').forEach(function (el) {
        const words = el.textContent.trim().split(/\s+/);
        let i = 0;
        el.textContent = '';
        el.setAttribute('aria-label', words.join(' '));
        words.forEach(function (w) {
            const word = document.createElement('span');
            word.className = 'word';
            word.setAttribute('aria-hidden', 'true');
            Array.from(w).forEach(function (ch) {
                const c = document.createElement('span');
                c.className = 'char';
                c.textContent = ch;
                c.style.setProperty('--i', i++);
                word.appendChild(c);
            });
            el.appendChild(word);
            el.appendChild(document.createTextNode(' '));
        });
    });

    const siblings = new Map();
    $$('.reveal').forEach(function (el) {
        const n = siblings.get(el.parentElement) || 0;
        siblings.set(el.parentElement, n + 1);
        el.style.setProperty('--d', n % 6);
    });

    const io = 'IntersectionObserver' in window ? new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
            if (e.isIntersecting) {
                e.target.classList.add('in');
                io.unobserve(e.target);
            }
        });
    }, { threshold: 0.12 }) : null;

    $$('.reveal, [data-split]').forEach(function (el) {
        if (io) io.observe(el); else el.classList.add('in');
    });

    $$('[data-scrub]').forEach(function (el) {
        const words = el.textContent.trim().split(/\s+/);
        el.textContent = '';
        const spans = words.map(function (w) {
            const s = document.createElement('span');
            s.textContent = w + ' ';
            el.appendChild(s);
            return s;
        });
        const update = function () {
            const r = el.getBoundingClientRect();
            const h = window.innerHeight;
            const p = Math.min(1, Math.max(0, (h * 0.85 - r.top) / (r.height + h * 0.35)));
            const upTo = Math.floor(p * spans.length);
            spans.forEach(function (s, i) { s.classList.toggle('on', i < upTo); });
        };
        window.addEventListener('scroll', update, { passive: true });
        window.addEventListener('resize', update);
        update();
    });

    $$('[data-words]').forEach(function (el) {
        const list = el.dataset.words.split('|');
        let i = 0;
        if (calm) return;
        setInterval(function () {
            el.classList.add('out');
            setTimeout(function () {
                i = (i + 1) % list.length;
                el.textContent = list[i];
                el.classList.remove('out');
            }, 350);
        }, 1800);
    });

    if (fine && !calm) {
        $$('.magnetic').forEach(function (el) {
            el.addEventListener('mousemove', function (e) {
                const r = el.getBoundingClientRect();
                const x = e.clientX - r.left - r.width / 2;
                const y = e.clientY - r.top - r.height / 2;
                el.style.transform = 'translate(' + x * 0.22 + 'px,' + y * 0.32 + 'px)';
            });
            el.addEventListener('mouseleave', function () { el.style.transform = ''; });
        });

        const layers = $$('[data-parallax]');
        if (layers.length) {
            window.addEventListener('mousemove', function (e) {
                const x = e.clientX / window.innerWidth - 0.5;
                const y = e.clientY / window.innerHeight - 0.5;
                layers.forEach(function (l) {
                    const d = parseFloat(l.dataset.parallax) || 20;
                    l.style.translate = (x * d) + 'px ' + (y * d) + 'px';
                });
            });
        }
    }

    function setCount(n) {
        const el = $('#cart-count');
        if (!el) return;
        el.textContent = n;
        el.classList.toggle('zero', n === 0);
        el.classList.remove('bump');
        void el.offsetWidth;
        el.classList.add('bump');
    }

    function fly(from) {
        const pill = $('#cart-pill');
        if (!from || !pill || calm || !from.getBoundingClientRect || !Element.prototype.animate) return;
        const a = from.getBoundingClientRect();
        const b = pill.getBoundingClientRect();
        const dot = document.createElement('span');
        dot.className = 'fly';
        dot.style.left = (a.left + a.width / 2 - 9) + 'px';
        dot.style.top = (a.top + a.height / 2 - 9) + 'px';
        document.body.appendChild(dot);
        const dx = b.left + b.width / 2 - (a.left + a.width / 2);
        const dy = b.top + b.height / 2 - (a.top + a.height / 2);
        dot.animate([
            { transform: 'translate(0,0) scale(1)', opacity: 1 },
            { transform: 'translate(' + dx + 'px,' + dy + 'px) scale(0.3)', opacity: 0.2 }
        ], { duration: 750, easing: 'cubic-bezier(.5,0,.2,1)' }).onfinish = function () { dot.remove(); };
    }

    function post(form, extra) {
        const data = new FormData(form);
        return fetch(form.action, {
            method: 'POST',
            body: data,
            headers: { 'X-Requested-With': 'fetch' },
            credentials: 'same-origin'
        }).then(function (r) { return r.json(); });
    }

    document.addEventListener('submit', function (e) {
        const form = e.target.closest('form[data-ajax]');
        if (!form) return;
        e.preventDefault();
        const btn = e.submitter || $('button[type="submit"]', form);
        if (btn) btn.disabled = true;
        post(form).then(function (d) {
            toast(d.message, d.ok ? 'success' : (d.category || 'warning'));
            if (d.ok) {
                setCount(d.count);
                fly(btn);
            }
        }).catch(function () {
            toast('Something went wrong. Please try again.', 'danger');
        }).finally(function () {
            if (btn) btn.disabled = false;
        });
    });

    const cartPage = $('#cart-page');

    function refreshCheckout() {
        const over = $$('[data-row].over', cartPage).length > 0;
        const go = $('[data-checkout]', cartPage);
        if (go) go.classList.toggle('is-off', over);
    }

    document.addEventListener('submit', function (e) {
        const form = e.target.closest('form[data-cart-form]');
        if (!form || !cartPage) return;
        e.preventDefault();
        const row = form.closest('[data-row]');
        post(form).then(function (d) {
            if (!d.ok) {
                toast(d.message, d.category || 'warning');
                return;
            }
            setCount(d.count);
            if (d.removed) {
                toast(d.message, 'success');
                row.classList.add('gone');
                setTimeout(function () {
                    row.remove();
                    if (d.empty) window.location.reload();
                }, 420);
            } else {
                $('[data-q]', row).textContent = d.quantity;
                $('[data-sub]', row).textContent = money(d.subtotal);
                row.classList.toggle('over', d.quantity > parseInt(row.dataset.max, 10));
                $('[data-warn]', row).hidden = d.quantity <= parseInt(row.dataset.max, 10);
            }
            $('[data-total]', cartPage).textContent = money(d.total);
            refreshCheckout();
        }).catch(function () {
            toast('Something went wrong. Please try again.', 'danger');
        });
    });

    if (cartPage) {
        cartPage.addEventListener('click', function (e) {
            const go = e.target.closest('[data-checkout]');
            if (go && go.classList.contains('is-off')) {
                e.preventDefault();
                toast('Lower the quantity of items marked low on stock first.', 'warning');
            }
        });
        $$('[data-row]', cartPage).forEach(function (row) {
            const q = parseInt($('[data-q]', row).textContent, 10);
            row.classList.toggle('over', q > parseInt(row.dataset.max, 10));
        });
        refreshCheckout();
    }

    $$('[data-stepper]').forEach(function (st) {
        const input = $('input', st);
        const form = st.closest('form');
        const total = form ? $('[data-total]', form) : null;
        const set = function (v, warn) {
            const max = parseInt(st.dataset.max || '1', 10);
            const next = Math.max(1, Math.min(max, v));
            if (warn && v > max) toast('Only ' + max + ' in stock.', 'warning');
            input.value = next;
            if (total) total.textContent = (next * parseFloat(form.dataset.unit || 0)).toLocaleString('en-US');
        };
        $('[data-dec]', st).addEventListener('click', function () { set(parseInt(input.value, 10) - 1, false); });
        $('[data-inc]', st).addEventListener('click', function () { set(parseInt(input.value, 10) + 1, true); });
        st.addEventListener('reset', function () { set(1, false); });
    });

    const shop = $('#shop');
    if (shop) {
        const cards = $$('.card', shop);
        const search = $('#search');
        const sort = $('#sort');
        const count = $('#shop-count');
        const empty = $('#shop-empty');
        let mode = 'all';
        cards.forEach(function (c, i) { c.dataset.i = i; });

        const apply = function () {
            const q = search.value.trim().toLowerCase();
            const terms = q.split(/\s+/).filter(Boolean);
            let n = 0;
            cards.forEach(function (c) {
                const hit = terms.every(function (t) { return c.dataset.name.indexOf(t) !== -1; });
                const ok = hit && (mode === 'all' ||
                    (mode === 'stock' && c.dataset.stock === '1') ||
                    (mode === 'sale' && c.dataset.sale === '1'));
                c.hidden = !ok;
                if (ok) n++;
            });
            const by = sort.value;
            cards.slice().sort(function (a, b) {
                if (by === 'low') return a.dataset.price - b.dataset.price;
                if (by === 'high') return b.dataset.price - a.dataset.price;
                if (by === 'name') return a.dataset.title.localeCompare(b.dataset.title);
                return a.dataset.i - b.dataset.i;
            }).forEach(function (c) { shop.appendChild(c); });
            count.textContent = n + (n === 1 ? ' piece' : ' pieces');
            empty.hidden = n !== 0;
        };

        search.addEventListener('input', apply);
        sort.addEventListener('change', apply);
        $$('[data-filter]').forEach(function (b) {
            b.addEventListener('click', function () {
                mode = b.dataset.filter;
                $$('[data-filter]').forEach(function (x) { x.classList.toggle('on', x === b); });
                apply();
            });
        });

        const initial = new URLSearchParams(window.location.search).get('q');
        if (initial) search.value = initial;
        apply();

        document.addEventListener('keydown', function (e) {
            const typing = /input|textarea|select/i.test(document.activeElement.tagName);
            if (e.key === '/' && !typing) {
                e.preventDefault();
                search.focus();
            }
        });
    }

    const quick = $('#quick');
    if (quick) {
        const media = $('.q-media', quick);
        const form = $('.q-form', quick);
        const st = $('[data-stepper]', quick);
        const stock = $('.stock', quick);
        const closeQuick = function () {
            quick.classList.remove('open');
            document.body.classList.remove('lock');
        };

        $$('[data-quick]').forEach(function (btn) {
            btn.addEventListener('click', function () {
                const d = btn.closest('.card').dataset;
                const qty = parseInt(d.qty, 10);
                media.innerHTML = '<span class="ph"></span>';
                $('.ph', media).textContent = d.title.slice(0, 2).toUpperCase();
                if (d.img) {
                    const im = new Image();
                    im.alt = d.title;
                    im.src = d.img;
                    im.onerror = function () { im.remove(); };
                    media.appendChild(im);
                }
                $('.q-title', quick).textContent = d.title;
                $('.q-price', quick).textContent = money(d.price);
                $('.q-old', quick).textContent = d.old && Number(d.old) > Number(d.price) ? money(d.old) : '';
                $('.q-desc', quick).textContent = d.desc;
                $('.q-link', quick).href = d.url;
                stock.className = 'stock ' + (qty <= 0 ? 'out' : qty <= 5 ? 'low' : 'ok');
                $('span', stock).textContent = d.status;
                form.action = d.cart;
                form.dataset.unit = d.price;
                form.hidden = qty <= 0;
                st.dataset.max = qty;
                st.dispatchEvent(new Event('reset'));
                quick.classList.add('open');
                document.body.classList.add('lock');
            });
        });

        quick.addEventListener('click', function (e) {
            if (e.target === quick || e.target.closest('[data-close]')) closeQuick();
        });
        document.addEventListener('keydown', function (e) {
            if (e.key === 'Escape') closeQuick();
        });
    }

    $$('[data-thumb]').forEach(function (t) {
        t.addEventListener('click', function () {
            const main = $('#main-photo');
            if (!main) return;
            main.src = t.dataset.thumb;
            $$('[data-thumb]').forEach(function (x) { x.classList.toggle('on', x === t); });
        });
    });

    $$('[data-zoom]').forEach(function (el) {
        if (!fine) return;
        el.addEventListener('mousemove', function (e) {
            const img = $('img', el);
            if (!img) return;
            const r = el.getBoundingClientRect();
            img.style.transformOrigin = ((e.clientX - r.left) / r.width * 100) + '% ' + ((e.clientY - r.top) / r.height * 100) + '%';
            img.style.transform = 'scale(1.8)';
        });
        el.addEventListener('mouseleave', function () {
            const img = $('img', el);
            if (img) img.style.transform = '';
        });
    });

    $$('[data-drag]').forEach(function (el) {
        let down = false;
        let sx = 0;
        let sl = 0;
        let moved = 0;
        el.addEventListener('pointerdown', function (e) {
            if (e.pointerType !== 'mouse') return;
            down = true;
            moved = 0;
            sx = e.clientX;
            sl = el.scrollLeft;
        });
        window.addEventListener('pointermove', function (e) {
            if (!down) return;
            moved = Math.abs(e.clientX - sx);
            if (moved > 5) el.classList.add('dragging');
            el.scrollLeft = sl - (e.clientX - sx);
        });
        window.addEventListener('pointerup', function () {
            down = false;
            el.classList.remove('dragging');
        });
        el.addEventListener('click', function (e) {
            if (moved > 5) {
                e.preventDefault();
                e.stopPropagation();
                moved = 0;
            }
        }, true);
        el.addEventListener('dragstart', function (e) { e.preventDefault(); });
    });

    $$('[data-toggle-pass]').forEach(function (b) {
        b.addEventListener('click', function () {
            const input = $('input', b.parentElement);
            const show = input.type === 'password';
            input.type = show ? 'text' : 'password';
            b.textContent = show ? 'Hide' : 'Show';
        });
    });

    $$('[data-strength]').forEach(function (input) {
        const box = $('.strength', input.closest('.field'));
        const rules = {
            len: function (v) { return v.length >= 8 && v.length <= 15; },
            upper: function (v) { return /[A-Z]/.test(v); },
            digit: function (v) { return /[0-9]/.test(v); },
            special: function (v) { return /[@#$%^&*!?_\-]/.test(v); }
        };
        input.addEventListener('input', function () {
            let score = 0;
            Object.keys(rules).forEach(function (k) {
                const ok = rules[k](input.value);
                $('[data-rule="' + k + '"]', box).classList.toggle('ok', ok);
                if (ok) score++;
            });
            box.dataset.level = input.value ? score : 0;
        });
    });

    $$('[data-otp]').forEach(function (wrap) {
        const boxes = $$('input', wrap);
        const hidden = $('#otp-value');
        const sync = function () { hidden.value = boxes.map(function (b) { return b.value; }).join(''); };
        boxes[0].focus();
        boxes.forEach(function (b, i) {
            b.addEventListener('input', function () {
                b.value = b.value.replace(/\D/g, '').slice(0, 1);
                sync();
                if (b.value && boxes[i + 1]) boxes[i + 1].focus();
                if (hidden.value.length === 6) b.closest('form').requestSubmit();
            });
            b.addEventListener('keydown', function (e) {
                if (e.key === 'Backspace' && !b.value && boxes[i - 1]) {
                    boxes[i - 1].focus();
                    boxes[i - 1].value = '';
                    sync();
                }
            });
            b.addEventListener('paste', function (e) {
                const text = (e.clipboardData || window.clipboardData).getData('text').replace(/\D/g, '').slice(0, 6);
                if (!text) return;
                e.preventDefault();
                boxes.forEach(function (x, n) { x.value = text[n] || ''; });
                sync();
                (boxes[Math.min(text.length, 5)]).focus();
                if (text.length === 6) b.closest('form').requestSubmit();
            });
        });
    });

    $$('[data-resend]').forEach(function (btn) {
        let left = parseInt(btn.dataset.wait, 10);
        const label = btn.textContent;
        btn.disabled = true;
        const tick = setInterval(function () {
            left--;
            if (left <= 0) {
                clearInterval(tick);
                btn.disabled = false;
                btn.textContent = label;
            } else {
                btn.textContent = 'Send a new code in ' + left + 's';
            }
        }, 1000);
        btn.textContent = 'Send a new code in ' + left + 's';
    });

    $$('[data-copy]').forEach(function (b) {
        b.addEventListener('click', function () {
            if (navigator.clipboard) {
                navigator.clipboard.writeText(window.location.href).then(function () { toast('Link copied.', 'success'); });
            } else {
                toast('Copy is not supported in this browser.', 'warning');
            }
        });
    });

    $$('[data-slot]').forEach(function (slot) {
        const input = $('.photo-input', slot);
        const preview = $('.photo-preview', slot);
        input.addEventListener('change', function () {
            const file = input.files && input.files[0];
            if (!file) return;
            preview.src = URL.createObjectURL(file);
            preview.hidden = false;
            slot.classList.add('has');
        });
        ['dragenter', 'dragover'].forEach(function (n) {
            slot.addEventListener(n, function () { slot.classList.add('over'); });
        });
        ['dragleave', 'drop'].forEach(function (n) {
            slot.addEventListener(n, function () { slot.classList.remove('over'); });
        });
    });

    if (document.body.classList.contains('home') && !calm) {
        window.addEventListener('scroll', function () {
            document.body.style.setProperty('--shift', (-window.scrollY * 0.18) + 'px');
        }, { passive: true });
    }
}());

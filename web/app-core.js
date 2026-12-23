/* ExamHall web app, part 1: helpers, the gate, the driver app shell and the operator console shell. */
(function () {
  'use strict';
  var h = K.h;
  var EH = window.EH = {S: {}, X: {}, A: {}};
  var I = K.registerIcon;
  I('grid', 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z');
  I('swap', 'M7 4L3 8l4 4M3 8h14M17 20l4-4-4-4M21 16H7');
  I('alert', 'M12 3l10 18H2zM12 10v5M12 18h.01');
  I('bell', 'M6 17V11a6 6 0 0112 0v6l2 2H4zM10 21h4');
  I('clock', 'M12 21a9 9 0 100-18 9 9 0 000 18zM12 7v5l3 2');
  I('cog', 'M12 15a3 3 0 100-6 3 3 0 000 6zM19 12l2-1-2-4-2 1a7 7 0 00-2-1l-.5-2h-4L10 7a7 7 0 00-2 1L6 7 4 11l2 1a7 7 0 000 2l-2 1 2 4 2-1a7 7 0 002 1l.5 2h4l.5-2a7 7 0 002-1l2 1 2-4-2-1a7 7 0 000-2z');

  EH.user = function () { return parseInt(localStorage.getItem('eh_u') || '0', 10) || 0; };
  function qs(o) { return Object.keys(o).filter(function (k) { return o[k] !== '' && o[k] !== null && o[k] !== undefined && o[k] !== false; }).map(function (k) { return k + '=' + encodeURIComponent(o[k] === true ? 1 : o[k]); }).join('&'); }
  EH.get = function (path, params) { return K.api(path + '?' + qs(Object.assign({u: EH.user()}, params || {}))); };
  EH.post = function (path, body) { return K.api(path + '?' + qs({u: EH.user()}), body || {}); };
  EH.T = function (t) { return window.I18N && I18N.t ? I18N.t(t) : t; };
  EH.arg = function (i) { return decodeURIComponent((location.hash || '').replace(/^#\/?/, '').split('/')[i === undefined ? 2 : i] || ''); };
  EH.go = function (path) { location.hash = '#/' + path; };
  EH.done = function (msg) { if (msg) K.toast(msg); K.refresh(); };
  EH.me = null;
  function dd(s) { return new Date(String(s).length === 10 ? s + 'T00:00:00' : String(s).replace(' ', 'T').slice(0, 16)); }
  EH.stamp = function (s) { if (!s) return '-'; try { return dd(s).toLocaleString(K.locale(), {day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit'}); } catch (e) { return s; } };
  EH.day = function (s) { if (!s) return '-'; try { return dd(s).toLocaleDateString(K.locale(), {day: 'numeric', month: 'short', year: 'numeric'}); } catch (e) { return s; } };
  EH.time = function (s) { if (!s) return '-'; try { return dd(s).toLocaleTimeString(K.locale(), {hour: 'numeric', minute: '2-digit'}); } catch (e) { return s; } };
  EH.ago = function (s) {
    var m = Math.round((Date.now() - dd(s).getTime()) / 60000);
    if (isNaN(m)) return '';
    if (m < 1) return EH.T('just now');
    if (m < 60) return m + EH.T('m ago');
    if (m < 1440) return Math.round(m / 60) + EH.T('h ago');
    return Math.round(m / 1440) + EH.T('d ago');
  };
  EH.n = function (v, d) { return K.num(v === null || v === undefined ? 0 : v, {maximumFractionDigits: d === undefined ? 0 : d}); };
  EH.$ = function (v) { return K.money(v || 0); };
  EH.title = function (t, sub, right) { return h('div', {class: 'page-title'}, h('div', null, h('h2', null, t), sub ? h('p', null, sub) : null), right || null); };
  EH.kpi = function (label, value, note, color, cls) { return h('div', {class: 'kpi', style: {'--kc': color || 'var(--accent)'}}, h('small', null, label), h('b', null, value), note ? h('em', {class: cls || ''}, note) : null); };
  EH.empty = function (icon, title, text) { return h('div', {style: {textAlign: 'center', padding: '30px 16px'}}, h('div', {style: {color: 'var(--muted)'}}, K.icon(icon, 40)), h('h3', null, title), h('p', {class: 'muted'}, text || '')); };
  EH.tabs = function (items, value, onPick) {
    var box = h('div', {class: 'tabs'});
    items.forEach(function (it) { var b = h('button', {type: 'button', class: String(it[0]) === String(value) ? 'on' : '', onclick: function () { K.$$('button', box).forEach(function (x) { x.classList.remove('on'); }); b.classList.add('on'); onPick(it[0]); }}, it[1]); box.appendChild(b); });
    return box;
  };
  EH.chips = function (items, value, onPick) {
    var box = h('div', {class: 'chips'});
    items.forEach(function (it) { var b = h('button', {type: 'button', class: 'chip' + (String(it[0]) === String(value) ? ' on' : ''), onclick: function () { K.$$('button', box).forEach(function (x) { x.classList.remove('on'); }); b.classList.add('on'); onPick(it[0]); }}, it[1]); box.appendChild(b); });
    return box;
  };
  EH.barRows = function (rows, color) {
    rows = rows.map(function (r) { return Array.isArray(r) ? {label: r[0], value: r[1]} : r; });
    var max = Math.max.apply(null, rows.map(function (r) { return r.value; }).concat([1]));
    return h('div', null, rows.map(function (r) { return h('div', {class: 'bar-row'}, h('span', {title: r.label}, r.label), h('div', {class: 'track'}, h('i', {style: {width: (100 * r.value / max) + '%', background: r.color || color || 'var(--accent)'}})), h('b', null, EH.n(r.value))); }));
  };
  EH.GRADECOL = {A: '#26890C', B: '#1368CE', C: '#D89E00', D: '#E8710A', F: '#E21B3C'};
  EH.state = function (s) { return h('span', {class: 'st st-' + s}, EH.T({published: 'Published', graded: 'Graded', submitted: 'Waiting for marking', in_progress: 'In progress', void: 'Voided', draft: 'Draft', closed: 'Closed', lobby: 'Lobby', running: 'Running', finished: 'Finished', pending: 'Pending', accepted: 'Accepted', rejected: 'Rejected', review: 'Needs review', cleared: 'Cleared', retired: 'Retired', active: 'Active'}[s] || s)); };
  EH.KINDS = {single: 'Single choice', multi: 'Multiple choice', truefalse: 'True or false', numeric: 'Numeric', short: 'Short answer', essay: 'Essay'};
  EH.kind = function (k) { return h('span', {class: 'kind'}, EH.T(EH.KINDS[k] || k)); };
  EH.diff = function (d) { return h('span', {class: 'diff-' + d}, EH.T(d.charAt(0).toUpperCase() + d.slice(1))); };
  EH.pct = function (v) { return v === null || v === undefined ? '-' : EH.n(v, 1) + '%'; };
  EH.grade = function (letter, pct) { return h('span', {class: 'pill', style: {background: EH.GRADECOL[letter] || '#777', color: letter === 'C' ? '#1F1500' : '#FFFFFF'}}, letter + (pct === undefined ? '' : ' ' + EH.pct(pct))); };
  EH.mmss = function (sec) { sec = Math.max(0, Math.floor(sec)); var hh = Math.floor(sec / 3600), m = Math.floor(sec % 3600 / 60), s = sec % 60; return (hh ? hh + ':' + String(m).padStart(2, '0') : m) + ':' + String(s).padStart(2, '0'); };
  EH.phaseBadge = function (p) { var m = {open: ['Open now', 'ok'], upcoming: ['Upcoming', 'info'], closed: ['Closed', 'bad'], draft: ['Draft', 'warn']}[p] || [p, '']; return K.badge(EH.T(m[0]), m[1]); };
  /* exam card: shared by the student and the examiner pages */
  EH.examCard = function (e, o) {
    o = o || {};
    var meta = h('div', {class: 'meta'}, h('span', null, K.icon('clock', 14), ' ' + e.minutes + ' ' + EH.T('min')), h('span', null, e.question_count + ' ' + EH.T('questions')), h('span', null, EH.n(e.total_points, 1) + ' ' + EH.T('points')), h('span', null, EH.T('Pass') + ' ' + EH.n(e.pass_pct) + '%'));
    var foot = o.foot ? o.foot(e) : null;
    return h('div', {class: 'excard', style: {'--cc': e.color}},
      h('div', {class: 'strip'}),
      h('div', {class: 'in'}, h('div', {class: 'row between'}, h('b', {class: 'muted'}, e.course_code), EH.phaseBadge(e.phase)), h('h3', null, e.title), meta,
        h('small', {class: 'muted'}, EH.T('Opens') + ' ' + EH.stamp(e.opens) + ' - ' + EH.T('Closes') + ' ' + EH.stamp(e.closes))),
      foot ? h('div', {class: 'foot'}, foot) : null);
  };

  /* ------------------------------------------------ gate */
  var HOME = {s: 's/home', x: 'x/console', a: 'a/dashboard'};
  EH.gate = function (root) {
    K.clear(root); document.body.className = '';
    function pick(mode) {
      if (["x", "a"].indexOf(mode) >= 0 && sessionStorage.getItem('eh_auth') !== '1') {
        return EH.signin(root, function () { sessionStorage.setItem('eh_auth', '1'); pick(mode); });
      }
      EH.get('who').then(function (w) {
        var u = mode === 's' ? w.students[0] : mode === 'x' ? w.examiners[0] : w.admins[0];
        localStorage.setItem('eh_u', u.id); localStorage.setItem('eh_mode', mode); EH.go(HOME[mode]);
      }).catch(K.fail);
    }
    var cols = ['#E21B3C', '#1368CE', '#D89E00', '#26890C'];
    root.appendChild(h('div', {class: 'gate'}, h('div', {class: 'gate-in'},
      h('div', {class: 'brand'}, h('span', {class: 'logo'}, 'E'), 'ExamHall'),
      h('div', {class: 'strip'}, cols.map(function (c) { return h('span', {style: {background: c}}); })),
      h('h1', null, 'Take it. Mark it. ', h('em', null, 'Trust the result.')),
      h('p', {class: 'lead'}, 'An online exam system with timed attempts, a question bank, random pools, auto and manual marking, proctor flags, regrades, certificates and live quiz games with a PIN.'),
      h('div', {class: 'faces'},
        h('button', {class: 'face f1', type: 'button', onclick: function () { pick('s'); }}, K.icon('book', 30), h('h2', null, 'I am a student'), h('p', null, 'Take exams with a timer and question navigator, review results, join live quizzes.'), h('span', {class: 'go'}, 'Open my exams', K.icon('chevr', 16))),
        h('button', {class: 'face f2', type: 'button', onclick: function () { pick('x'); }}, K.icon('list', 30), h('h2', null, 'I am an examiner'), h('p', null, 'Question bank, exam builder, marking queue, item analysis, regrades and live quizzes.'), h('span', {class: 'go'}, 'Open the console', K.icon('chevr', 16))),
        h('button', {class: 'face f3', type: 'button', onclick: function () { pick('a'); }}, K.icon('chart', 30), h('h2', null, 'Administrator'), h('p', null, 'Dashboard, reports, people, activity log and settings.'), h('span', {class: 'go'}, 'Open the dashboard', K.icon('chevr', 16)))),
      h('div', {class: 'tools'}, K.langPicker(), K.themeButton()),
      h('p', {class: 'demo-line', style: {margin: '14px 0 0', fontSize: '13px', color: 'var(--muted)'}}, 'Demo account: demo \u00b7 demo1234'))));
    if (window.I18N) I18N.apply();
  };

  /* ------------------------------------------------------- demo sign-in */
  EH.signin = function (root, onOk) {
    var T = (EH.T || function (x) { return x; }), user = 'demo', pass = '', msg = h('div', {class: 'res', hidden: true});
    function submit() {
      K.api('signin', {user: user, pass: pass}).then(function () { onOk(); }).catch(function (e) {
        msg.hidden = false; msg.textContent = (e && e.message) || 'Wrong username or password.';
      });
    }
    var userIn = h('input', {class: 'input', value: user, 'aria-label': 'Username', oninput: function (e) { user = e.target.value; }});
    var passIn = h('input', {class: 'input', type: 'password', 'aria-label': 'Password', oninput: function (e) { pass = e.target.value; }, onkeydown: function (e) { if (e.key === 'Enter') submit(); }});
    K.clear(root);
    root.appendChild(h('div', {class: 'gate'}, h('div', {class: 'gate-in', style: {maxWidth: '420px'}},
      h('div', {class: 'brand'}, 'ExamHall'),
      h('h1', {style: {fontSize: '28px'}}, T('Sign in')),
      h('div', {class: 'stack'}, K.field(T('Username'), userIn), K.field(T('Password'), passIn),
        h('button', {class: 'btn primary', type: 'button', onclick: submit}, T('Sign in')), msg),
      h('p', {style: {margin: '14px 0 0', fontSize: '13px', color: 'var(--muted)'}}, 'Demo account: demo \u00b7 demo1234'),
      h('div', {class: 'row', style: {marginTop: '14px'}}, h('a', {class: 'btn ghost', href: '#/gate'}, T('Back'))))));
    if (window.I18N) I18N.apply();
    passIn.focus();
  };

  /* ------------------------------------------------ shell */
  var NAV = {
    s: [['home', 'home', 'Home'], ['exams', 'list', 'My exams'], ['results', 'chart', 'Results'], ['live', 'flame', 'Live quiz'], ['courses', 'book', 'Courses'], ['alerts', 'bell', 'Alerts']],
    x: [['console', 'home', 'Console'], ['bank', 'book', 'Question bank'], ['exams', 'list', 'Exams'], ['marking', 'edit', 'Marking'], ['regrades', 'swap', 'Regrades'], ['flags', 'alert', 'Proctor flags'], ['live', 'flame', 'Live quiz'], ['roster', 'users', 'Courses and roster']],
    a: [['dashboard', 'chart', 'Dashboard'], ['reports', 'list', 'Reports'], ['people', 'users', 'People'], ['activity', 'clock', 'Activity'], ['settings', 'cog', 'Settings']]
  };
  var FACE = {s: 'Student', x: 'Examiner', a: 'Admin'};
  EH.shell = function (root, mode) {
    K.clear(root); document.body.className = 'm-' + mode;
    var sb = h('aside', {class: 'osb no-print', id: 'osb'});
    function closeSb() { sb.classList.remove('open'); }
    sb.appendChild(h('div', {class: 'brandrow'}, h('span', {class: 'logo'}, 'E'), 'ExamHall'));
    sb.appendChild(h('button', {class: 'whoami', type: 'button', onclick: EH.switchUser}, K.avatar('?', 34), h('span', null, h('b', {id: 'sb-name'}, ''), h('small', {id: 'sb-role'}, ''))));
    if (mode === 's' || mode === 'x') {
      var sbSearch = h('input', {type: 'search', class: 'sbsearch', placeholder: EH.T('Search exams, questions'), 'aria-label': 'Search', onkeydown: function (e) { if (e.key === 'Enter' && sbSearch.value.trim()) EH.searchBox(sbSearch.value.trim()); }});
      sb.appendChild(h('div', {class: 'sbsearchbox'}, K.icon('search', 15), sbSearch));
    }
    NAV[mode].forEach(function (n) { sb.appendChild(h('a', {class: 'nav', href: '#/' + mode + '/' + n[0], 'data-p': n[0], onclick: closeSb}, K.icon(n[1], 18), EH.T(n[2]), n[0] === 'alerts' ? h('span', {class: 'count', id: 'cnt-alerts', hidden: true}) : n[0] === 'marking' ? h('span', {class: 'count', id: 'cnt-marking', hidden: true}) : null)); });
    if (mode === 'a') { sb.appendChild(h('h6', null, EH.T('Examiner tools'))); sb.appendChild(h('a', {class: 'nav', href: '#/x/console', onclick: closeSb}, K.icon('list', 18), EH.T('Examiner console'))); }
    sb.appendChild(h('div', {class: 'sp'}));
    sb.appendChild(h('div', {class: 'sbtools'}, K.langPicker(), K.themeButton(), h('a', {class: 'icon-btn', href: '#/gate', title: 'Switch side', 'aria-label': 'Switch side', onclick: function () { localStorage.removeItem('eh_mode'); }}, K.icon('swap', 18))));
    root.appendChild(h('div', {class: 'obar no-print'}, h('button', {class: 'icon-btn', 'aria-label': 'Menu', type: 'button', onclick: function () { sb.classList.toggle('open'); }}, K.icon('menu', 22)), h('b', null, 'ExamHall')));
    root.appendChild(h('div', {class: 'oapp'}, sb, h('main', {class: 'omain', id: 'content'})));
    EH.loadMe();
  };
  EH.isAdmin = function () { return !!(EH.me && EH.me.role === 'admin'); };
  EH.loadMe = function () {
    return EH.get('who').then(function (w) {
      var all = w.admins.concat(w.examiners, w.students), me = all.filter(function (u) { return u.id === EH.user(); })[0] || all[0];
      if (!me) return;
      EH.me = me; if (me.id !== EH.user()) localStorage.setItem('eh_u', me.id);
      var wn = document.getElementById('sb-name'); if (wn) { wn.textContent = me.name; document.getElementById('sb-role').textContent = EH.T({student: 'Student', examiner: 'Examiner', admin: 'Administrator'}[me.role] || me.role) + ' - ' + me.dept; }
      var b = K.$('.whoami'); if (b && b.firstChild) b.replaceChild(K.avatar(me.name, 34), b.firstChild);
      EH.get('notifications').then(function (ns) { var c = ns.filter(function (x) { return !x.read; }).length; var el = document.getElementById('cnt-alerts'); if (el) { el.textContent = c; el.hidden = !c; } }).catch(function () {});
      if (me.role !== 'student') EH.get('console').then(function (c) { var el = document.getElementById('cnt-marking'); if (el) { el.textContent = c.queue; el.hidden = !c.queue; } }).catch(function () {});
    }).catch(function () {});
  };
  EH.switchUser = function () {
    EH.get('who').then(function (w) {
      var mode = (location.hash.split('/')[1] || 's'), list = mode === 's' ? w.students : mode === 'x' ? w.examiners.concat(w.admins) : w.admins;
      var m = K.modal(EH.T('Who is signed in?'), h('div', {class: 'list', style: {maxHeight: '60vh', overflow: 'auto'}}, list.map(function (c) {
        return h('div', {class: 'item', style: {cursor: 'pointer'}, onclick: function () { localStorage.setItem('eh_u', c.id); m.close(); K.toast(EH.T('Switched person')); EH.cache = null; EH.loadMe(); K.refresh(); }},
          K.avatar(c.name, 34), h('div', {class: 'grow'}, h('b', null, c.name), h('small', null, c.dept)), c.id === EH.user() ? K.badge(EH.T('Active'), 'ok') : null); })));
    }).catch(K.fail);
  };
  EH.searchBox = function (q) {
    EH.get('search', {q: q}).then(function (r) {
      var mode = location.hash.split('/')[1] || 's', rows = [];
      (r.exams || []).forEach(function (x) { rows.push({title: x.title, sub: x.code, link: mode === 's' ? 's/exam/' + x.id : mode + '/builder/' + x.id}); });
      (r.questions || []).forEach(function (x) { rows.push({title: x.prompt, sub: x.code + ' - ' + EH.T('Question'), link: 'x/bank'}); });
      var m = K.modal(EH.T('Search') + ': ' + q, h('div', {class: 'list'}, rows.length ? rows.map(function (x) { return h('div', {class: 'item', style: {cursor: 'pointer'}, onclick: function () { m.close(); EH.go(x.link); }}, h('div', {class: 'grow'}, h('b', null, x.title), h('small', null, x.sub))); }) : [EH.empty('search', EH.T('Nothing found'))]));
    }).catch(K.fail);
  };
  EH.mark = function (page) { K.$$('#osb a.nav').forEach(function (a) { a.classList.toggle('on', a.getAttribute('data-p') === page); }); };
  EH.lookups = function () { return EH.cache ? Promise.resolve(EH.cache) : EH.get('lookups').then(function (l) { EH.cache = l; return l; }); };
})();

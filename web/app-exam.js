/* ExamHall web app, part 3: examiner pages (console, bank, exams, builder, results, marking, regrades, flags, live, roster). */
(function () {
  'use strict';
  var h = K.h, EH = window.EH, X = EH.X, T = EH.T;
  function after() { if (window.I18N) I18N.apply(); }
  function dt(s) { return s ? String(s).slice(0, 16).replace(' ', 'T') : ''; }
  function myCourses() { var c = EH.cache ? EH.cache.courses : []; return EH.isAdmin() ? c : c.filter(function (x) { return x.examiner_id === EH.user(); }); }
  function courseSelect(v, attrs) { return K.select(myCourses().map(function (c) { return [c.id, c.code + ' - ' + c.title]; }), v, attrs); }
  function ta(attrs, v) { var t = h('textarea', attrs); t.value = v || ''; return t; }
  function dialog(title, body, okLabel, onOk, wide) {
    var m = K.modal(title, body, [K.btn(T('Cancel'), 'ghost', function () { m.close(); }), K.btn(okLabel, 'primary', function () { onOk(m); })], {wide: wide});
    return m;
  }

  X.console = function (m) {
    EH.get('console').then(function (d) {
      var k = d.kpi;
      m.appendChild(EH.title(T('Examiner console'), T('What is running, what is waiting for you.'), h('div', {class: 'row'}, K.btn(T('New exam'), 'primary', function () { newExam(); }, 'plus'), K.btn(T('New question'), 'ghost', function () { questionEditor(null, function () { EH.go('x/bank'); }); }, 'plus'))));
      m.appendChild(h('div', {class: 'kpis'}, EH.kpi(T('Running now'), k.running, T('exams open'), '#F98012'), EH.kpi(T('Upcoming'), k.upcoming, T('scheduled'), '#1368CE'), EH.kpi(T('Drafts'), k.drafts, T('not published'), '#8A8A8A'), EH.kpi(T('Questions'), k.questions, T('in your bank'), '#26890C'),
        EH.kpi(T('Essays to mark'), d.queue, T('waiting'), '#E21B3C'), EH.kpi(T('Open regrades'), d.regrades, T('requests'), '#D89E00'), EH.kpi(T('Flagged attempts'), d.flags, T('to review'), '#8E5BD6')));
      m.appendChild(h('div', {class: 'grid cols-main'}, K.card(T('Exams'), K.table({rows: d.exams, pageSize: 7, search: true, onRow: function (e) { EH.go('x/builder/' + e.id); }, cols: [
        {key: 'title', label: T('Exam'), render: function (e) { return h('div', {class: 'cell'}, h('span', {class: 'pill', style: {background: e.color, color: '#FFFFFF'}}, e.course_code), h('b', null, e.title)); }}, {key: 'phase', label: T('Phase'), render: function (e) { return EH.phaseBadge(e.phase); }},
        {key: 'attempts', label: T('Attempts')}, {key: 'avg_pct', label: T('Average'), render: function (e) { return e.attempts ? EH.pct(e.avg_pct) : '-'; }}, {key: 'needs_marking', label: T('To mark'), render: function (e) { return e.needs_marking ? K.badge(e.needs_marking, 'warn') : '-'; }}]})),
        K.card(T('Taking an exam right now'), d.inprogress.length ? h('div', {class: 'list'}, d.inprogress.map(function (a) { return h('div', {class: 'item'}, K.avatar(a.student, 30), h('div', {class: 'grow'}, h('b', null, a.student), h('small', null, a.title + ' - ' + T('ends') + ' ' + EH.time(a.deadline))), a.flags ? K.badge(a.flags + ' ' + T('flags'), 'bad') : null); })) : EH.empty('clock', T('Nobody is taking an exam'))))); 
      after();
    }).catch(K.fail);
  };

  /* ------------------------------------------------ question bank and editor */
  function questionEditor(q, done) {
    q = q || {kind: 'single', difficulty: 'medium', points: 1, options: []};
    var course = courseSelect(q.course_id || (myCourses()[0] || {}).id), kind = K.select(EH.cache.kinds.map(function (k) { return [k, T(EH.KINDS[k] || k)]; }), q.kind),
      prompt = ta({rows: 3, placeholder: T('Write the question')}, q.prompt), points = K.input({type: 'number', min: 0.5, step: 0.5, value: q.points || 1}), diff = K.select(EH.cache.difficulty.map(function (d) { return [d, T(d.charAt(0).toUpperCase() + d.slice(1))]; }), q.difficulty),
      expl = ta({rows: 2, placeholder: T('Shown to students after the exam')}, q.explanation), num = K.input({type: 'number', step: 'any', value: q.numeric_answer === null || q.numeric_answer === undefined ? '' : q.numeric_answer}), tol = K.input({type: 'number', step: 'any', value: q.numeric_tol || 0}),
      short = ta({rows: 2, placeholder: T('One accepted answer per line')}, (q.short_answers || '').split('|').join('\n')), tf = K.select([['1', T('True')], ['0', T('False')]], q.options && q.options[0] && q.options[0].text === 'True' && !q.options[0].correct ? '0' : '1');
    var optBox = h('div', {class: 'stack', style: {gap: '8px'}}), opts = (q.options && q.options.length ? q.options : [{}, {}, {}, {}]).map(function (o) { return {text: o.text || '', correct: !!o.correct}; });
    var dyn = h('div', {class: 'stack'});
    function drawOpts() {
      K.clear(optBox);
      opts.forEach(function (o, i) {
        optBox.appendChild(h('div', {class: 'row', style: {flexWrap: 'nowrap'}}, h('input', {type: kind.value === 'multi' ? 'checkbox' : 'radio', name: 'okc', checked: o.correct ? true : null, 'aria-label': T('Correct'), onchange: function (e) { if (kind.value !== 'multi') opts.forEach(function (x) { x.correct = false; }); o.correct = e.target.checked; }}),
          h('input', {type: 'text', value: o.text, placeholder: T('Option') + ' ' + (i + 1), style: {flex: 1}, oninput: function (e) { o.text = e.target.value; }}), h('button', {class: 'icon-btn', type: 'button', 'aria-label': T('Remove'), onclick: function () { opts.splice(i, 1); drawOpts(); }}, K.icon('trash', 16))));
      });
      optBox.appendChild(K.btn(T('Add option'), 'ghost', function () { opts.push({text: '', correct: false}); drawOpts(); }, 'plus'));
    }
    function layout() {
      K.clear(dyn); var k = kind.value;
      if (k === 'single' || k === 'multi') { drawOpts(); dyn.appendChild(h('div', null, h('b', null, k === 'multi' ? T('Options (tick every correct one)') : T('Options (select the correct one)')), optBox)); }
      if (k === 'truefalse') dyn.appendChild(K.field(T('Correct answer'), tf));
      if (k === 'numeric') dyn.appendChild(h('div', {class: 'row2'}, K.field(T('Correct number'), num), K.field(T('Tolerance (plus or minus)'), tol)));
      if (k === 'short') dyn.appendChild(K.field(T('Accepted answers'), short, T('Not case sensitive.')));
      if (k === 'essay') dyn.appendChild(h('div', {class: 'alert info'}, K.icon('edit', 16), T('Essays are marked by hand in the marking queue.')));
    }
    kind.onchange = layout; layout();
    var body = h('div', {class: 'stack'}, h('div', {class: 'row2'}, K.field(T('Course'), course), K.field(T('Type'), kind)), K.field(T('Question'), prompt), h('div', {class: 'row2'}, K.field(T('Points'), points), K.field(T('Difficulty'), diff)), dyn, K.field(T('Explanation'), expl));
    var mm = dialog(q.id ? T('Edit question') : T('New question'), body, T('Save'), function (m2) {
      var data = {id: q.id || 0, course_id: parseInt(course.value, 10), kind: kind.value, prompt: prompt.value, points: parseFloat(points.value), difficulty: diff.value, explanation: expl.value, options: opts, tf_true: tf.value === '1', numeric_answer: num.value, numeric_tol: tol.value, short_answers: short.value.split('\n').join(',')};
      EH.post('question/save', data).then(function () { m2.close(); K.toast(T('Question saved')); done(); }).catch(K.fail);
    }, true);
    return mm;
  }
  X.bank = function (m) {
    var f = {course: '', kind: '', difficulty: '', text: ''}, box = h('div');
    function load() {
      EH.get('bank', f).then(function (rows) {
        K.clear(box);
        box.appendChild(K.card(rows.length + ' ' + T('questions'), h('div', null, rows.map(function (q) {
          return h('div', {class: 'qrow'}, h('span', {class: 'pill', style: {background: 'var(--head)'}}, q.course_code), h('div', null, h('b', null, q.prompt), h('div', {class: 'row', style: {gap: '8px'}}, EH.kind(q.kind), EH.diff(q.difficulty), h('small', {class: 'muted'}, EH.n(q.points, 1) + ' ' + T('pts') + ' - ' + T('used in') + ' ' + q.used + ' ' + T('exams')), q.status === 'retired' ? EH.state('retired') : null)),
            K.btn(T('Edit'), 'ghost', function () { questionEditor(q, load); }, 'edit'), q.status === 'active' ? K.btn(T('Retire'), 'ghost', function () { K.confirm(T('Retire this question?'), T('It stays in old exams but cannot be added to new ones.'), T('Retire'), function () { EH.post('question/retire', {id: q.id}).then(function () { K.toast(T('Retired')); load(); }).catch(K.fail); }, true); }, 'trash') : h('span'));
        }))));
        after();
      }).catch(K.fail);
    }
    m.appendChild(EH.title(T('Question bank'), T('Reusable questions of your courses.'), K.btn(T('New question'), 'primary', function () { questionEditor(null, load); }, 'plus')));
    var cs = K.select([['', T('All courses')]].concat(myCourses().map(function (c) { return [c.id, c.code]; })), '', {onchange: function (e) { f.course = e.target.value; load(); }});
    var ks = K.select([['', T('All types')]].concat(EH.cache.kinds.map(function (k) { return [k, T(EH.KINDS[k] || k)]; })), '', {onchange: function (e) { f.kind = e.target.value; load(); }});
    var ds = K.select([['', T('Any difficulty')]].concat(EH.cache.difficulty.map(function (d) { return [d, T(d)]; })), '', {onchange: function (e) { f.difficulty = e.target.value; load(); }});
    var tx = h('input', {type: 'search', placeholder: T('Search questions'), 'aria-label': T('Search questions'), oninput: function (e) { f.text = e.target.value; clearTimeout(tx._t); tx._t = setTimeout(load, 250); }});
    m.appendChild(h('div', {class: 'row', style: {marginBottom: '14px'}}, cs, ks, ds, tx)); m.appendChild(box); load();
  };

  /* ------------------------------------------------ exams and builder */
  function newExam() {
    var title = K.input({placeholder: T('Exam title')}), course = courseSelect();
    dialog(T('New exam'), h('div', {class: 'stack'}, K.field(T('Title'), title), K.field(T('Course'), course)), T('Create draft'), function (mm) {
      var n = new Date(), p = function (x) { return String(x).padStart(2, '0'); }, fmt = function (d) { return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) + 'T' + p(d.getHours()) + ':' + p(d.getMinutes()); }, e = new Date(n.getTime() + 7 * 86400000);
      EH.post('exam/save', {course_id: parseInt(course.value, 10), title: title.value, minutes: 45, attempts_allowed: 1, pass_pct: 50, show_answers: 'after_submit', opens: fmt(n), closes: fmt(e)}).then(function (r) { mm.close(); EH.go('x/builder/' + r.id); }).catch(K.fail);
    });
  }
  X.exams = function (m) {
    EH.get('exams').then(function (rows) {
      m.appendChild(EH.title(T('Exams'), T('All exams of your courses.'), K.btn(T('New exam'), 'primary', newExam, 'plus')));
      m.appendChild(h('div', {class: 'excards'}, rows.map(function (e) { return EH.examCard(e, {foot: function () { return [h('span', {class: 'code', title: T('Access code')}, e.access_code || T('no code')), h('div', {class: 'row'}, K.btn(T('Results'), 'ghost', function () { EH.go('x/results/' + e.id); }, 'chart'), K.btn(T('Open'), 'primary', function () { EH.go('x/builder/' + e.id); }, 'edit'))]; }}); }))); after();
    }).catch(K.fail);
  };
  function sectionEditor(e, s, done) {
    var title = K.input({value: s ? s.title : '', placeholder: T('Section title')}),
      mins = K.input({type: 'number', min: 0, max: 300, value: s ? s.minutes : 0}),
      neg = K.select([['-1', T('Use the exam penalty')], ['0', T('No penalty')], ['0.25', '-0.25'], ['0.33', '-0.33'], ['0.5', '-0.5']], String(s ? s.negative_marking : -1));
    var mm = dialog(s ? T('Edit section') : T('New section'), h('div', {class: 'stack'}, K.field(T('Title'), title),
      K.field(T('Its own time in minutes (0 for none, the exam clock governs)'), mins), K.field(T('Wrong answer penalty in this section'), neg)), T('Save'), function (m2) {
      EH.post('exam/section/save', {exam: e.id, id: s ? s.id : 0, title: title.value, minutes: mins.value, negative_marking: neg.value})
        .then(function () { m2.close(); K.toast(T('Section saved')); done(); }).catch(K.fail);
    });
    return mm;
  }

  X.builder = function (m) {
    var id = EH.arg(2);
    EH.get('exam', {id: id}).then(function (e) {
      var locked = e.status !== 'draft' && e.attempts > 0, F = {};
      function inp(k, o) { F[k] = K.input(o); return F[k]; }
      var title = inp('title', {value: e.title}), minutes = inp('minutes', {type: 'number', value: e.minutes, min: 5, max: 300}), tries = inp('attempts_allowed', {type: 'number', value: e.attempts_allowed, min: 1, max: 5}), pass = inp('pass_pct', {type: 'number', value: e.pass_pct, min: 0, max: 100}),
        opens = inp('opens', {type: 'datetime-local', value: dt(e.opens)}), closes = inp('closes', {type: 'datetime-local', value: dt(e.closes)}), code = inp('access_code', {value: e.access_code || '', placeholder: T('optional')}),
        neg = K.select([['0', T('No penalty')], ['0.25', '-0.25'], ['0.33', '-0.33'], ['0.5', '-0.5']], String(e.negative_marking)), show = K.select(EH.cache.show_modes.map(function (s) { return [s, T({after_submit: 'After submit', after_close: 'After close', never: 'Never'}[s] || s)]; }), e.show_answers),
        desc = ta({rows: 2}, e.description), sq = h('input', {type: 'checkbox', checked: e.shuffle_questions ? true : null}), so = h('input', {type: 'checkbox', checked: e.shuffle_options ? true : null}), one = h('input', {type: 'checkbox', checked: e.one_at_a_time ? true : null});
      [title, minutes, tries, pass, opens, closes, code, neg, show, desc, sq, so, one].forEach(function (x) { if (locked) x.disabled = true; });
      m.appendChild(EH.title(e.title, e.course_code + ' - ' + e.course_title, h('div', {class: 'row'}, EH.state(e.status), EH.phaseBadge(e.phase), K.btn(T('Results'), 'ghost', function () { EH.go('x/results/' + e.id); }, 'chart'),
        e.status === 'draft' ? K.btn(T('Publish'), 'primary', function () { EH.post('exam/status', {exam: e.id, status: 'published'}).then(function () { EH.done(T('Published')); }).catch(K.fail); }, 'check') : null,
        e.status === 'published' ? K.btn(T('Close exam'), 'ghost', function () { K.confirm(T('Close this exam?'), T('Students can no longer start it.'), T('Close'), function () { EH.post('exam/status', {exam: e.id, status: 'closed'}).then(function () { EH.done(T('Closed')); }).catch(K.fail); }, true); }, 'x') : null)));
      if (locked) m.appendChild(h('div', {class: 'alert warn'}, K.icon('alert', 18), T('Students already started this exam. Settings and questions are locked.')));
      m.appendChild(K.card(T('Settings'), h('div', {class: 'stack'}, h('div', {class: 'form-grid'}, K.field(T('Title'), title), K.field(T('Time limit (minutes)'), minutes), K.field(T('Attempts'), tries), K.field(T('Pass mark (%)'), pass), K.field(T('Opens'), opens), K.field(T('Closes'), closes), K.field(T('Access code'), code), K.field(T('Wrong answer penalty'), neg), K.field(T('Show answers'), show)),
        K.field(T('Description'), desc), h('div', {class: 'row'}, h('label', {class: 'row'}, sq, T('Shuffle questions')), h('label', {class: 'row'}, so, T('Shuffle options')), h('label', {class: 'row'}, one, T('One question at a time'))),
        locked ? null : K.btn(T('Save settings'), 'primary', function () {
          EH.post('exam/save', {id: e.id, course_id: e.course_id, title: title.value, minutes: minutes.value, attempts_allowed: tries.value, pass_pct: pass.value, opens: opens.value, closes: closes.value, access_code: code.value, negative_marking: neg.value, show_answers: show.value, description: desc.value, shuffle_questions: sq.checked, shuffle_options: so.checked, one_at_a_time: one.checked}).then(function () { EH.done(T('Saved')); }).catch(K.fail);
        }, 'check'))));
      var qs = e.questions;
      m.appendChild(K.card(qs.length + ' ' + T('questions') + ' - ' + EH.n(e.total_points, 1) + ' ' + T('points'), h('div', null, qs.map(function (q) {
        return h('div', {class: 'qrow'}, h('b', null, q.pos), h('div', null, h('b', null, q.prompt), h('div', {class: 'row', style: {gap: '8px'}}, EH.kind(q.kind), EH.diff(q.difficulty))), h('b', null, EH.n(q.exam_points, 1) + ' ' + T('pts')),
          (!locked && (e.sections || []).length) ? K.select([['0', T('No section')]].concat(e.sections.map(function (s2) { return [String(s2.id), s2.title]; })), String(q.section_id || 0), {onchange: function (ev) { EH.post('exam/question/section', {exam: e.id, question: q.id, section: ev.target.value}).then(function () { EH.done(); }).catch(K.fail); }}) : null,
          locked ? h('span') : h('button', {class: 'icon-btn', type: 'button', 'aria-label': T('Remove'), onclick: function () { EH.post('exam/question/remove', {exam: e.id, question: q.id}).then(function () { EH.done(); }).catch(K.fail); }}, K.icon('trash', 16)));
      }).concat(e.pools.map(function (p) { return h('div', {class: 'qrow'}, K.icon('swap', 18), h('div', null, h('b', null, T('Random pool') + ': ' + p.picks + ' ' + T('from') + ' ' + (p.tag || T('any tag')) + (p.difficulty ? ' / ' + T(p.difficulty) : ''))), h('b', null, EH.n(p.points, 1) + ' ' + T('pts')), locked ? h('span') : h('button', {class: 'icon-btn', type: 'button', 'aria-label': T('Remove'), onclick: function () { EH.post('exam/pool/remove', {exam: e.id, pool: p.id}).then(function () { EH.done(); }).catch(K.fail); }}, K.icon('trash', 16))); }))),
        locked ? null : h('div', {class: 'row'}, K.btn(T('Add from the bank'), 'primary', function () { pickQuestions(e); }, 'plus'), K.btn(T('Add a random pool'), 'ghost', function () { addPool(e); }, 'swap')), 'card'));
      m.lastChild.style.marginTop = '16px';
      var secCard = K.card(T('Sections'), h('div', null, (e.sections || []).length ? h('div', {class: 'list'}, e.sections.map(function (s2) {
        return h('div', {class: 'item'}, h('div', {class: 'grow'}, h('b', null, s2.title),
          h('small', null, (s2.minutes ? s2.minutes + ' ' + T('min') + ' - ' : '') + s2.questions + ' ' + T('questions') + ' - ' + EH.n(s2.marks, 1) + ' ' + T('pts') + ' - ' +
            (s2.inherits_negative ? T('penalty from the exam') : '-' + s2.negative + ' ' + T('per wrong answer')))),
          locked ? null : h('div', {class: 'row'}, K.btn(T('Edit'), 'ghost', function () { sectionEditor(e, s2, function () { EH.done(); }); }, 'edit')));
      })) : h('p', {class: 'muted'}, T('One part holding every question. Add a section to give part of the paper its own time and wrong-answer penalty.')),
        locked ? null : h('div', {class: 'row', style: {marginTop: '10px'}}, K.btn(T('Add a section'), 'ghost', function () { sectionEditor(e, null, function () { EH.done(); }); }, 'plus'))));
      secCard.style.marginTop = '16px'; m.appendChild(secCard);
      var acc = K.card(T('Accommodations'), h('div', null, e.accommodations.length ? h('div', {class: 'list'}, e.accommodations.map(function (a) { return h('div', {class: 'item'}, K.avatar(a.name, 30), h('div', {class: 'grow'}, h('b', null, a.name), h('small', null, '+' + a.extra_pct + '% ' + T('time') + ', +' + a.extra_attempts + ' ' + T('attempts') + (a.note ? ' - ' + a.note : '')))); })) : h('p', {class: 'muted'}, T('No accommodations yet.')),
        h('div', {style: {marginTop: '10px'}}, K.btn(T('Add accommodation'), 'ghost', function () { addAccommodation(e); }, 'plus'))));
      acc.style.marginTop = '16px'; m.appendChild(acc); after();
    }).catch(K.fail);
  };
  function pickQuestions(e) {
    EH.get('bank', {course: e.course_id}).then(function (rows) {
      var have = {}; e.questions.forEach(function (q) { have[q.id] = 1; });
      var pool = rows.filter(function (q) { return q.status === 'active' && !have[q.id]; }), sel = {};
      var list = h('div', {style: {maxHeight: '55vh', overflow: 'auto'}}, pool.map(function (q) { return h('label', {class: 'qrow', style: {gridTemplateColumns: '28px 1fr auto'}}, h('input', {type: 'checkbox', onchange: function (ev) { if (ev.target.checked) sel[q.id] = 1; else delete sel[q.id]; }}), h('span', null, q.prompt), EH.kind(q.kind)); }));
      dialog(T('Add from the bank'), pool.length ? list : EH.empty('book', T('Every question is already in this exam')), T('Add selected'), function (mm) { EH.post('exam/questions', {exam: e.id, ids: Object.keys(sel).map(Number)}).then(function () { mm.close(); EH.done(T('Added')); }).catch(K.fail); }, true);
    }).catch(K.fail);
  }
  function addPool(e) {
    var tag = K.select([['', T('Any tag')]].concat(EH.cache.tags.map(function (t) { return [t, t]; })), ''), diff = K.select([['', T('Any difficulty')]].concat(EH.cache.difficulty.map(function (d) { return [d, T(d)]; })), ''), picks = K.input({type: 'number', value: 5, min: 1}), pts = K.input({type: 'number', value: 1, step: 0.5});
    dialog(T('Add a random pool'), h('div', {class: 'stack'}, h('p', {class: 'muted'}, T('Each student gets a different random draw from the bank.')), K.field(T('Tag'), tag), K.field(T('Difficulty'), diff), h('div', {class: 'row2'}, K.field(T('Questions to draw'), picks), K.field(T('Points each'), pts))), T('Add pool'), function (mm) {
      EH.post('exam/pool', {exam: e.id, tag: tag.value, difficulty: diff.value, picks: picks.value, points: pts.value}).then(function () { mm.close(); EH.done(T('Pool added')); }).catch(K.fail);
    });
  }
  function addAccommodation(e) {
    EH.get('roster', {course: e.course_id}).then(function (rs) {
      var st = K.select(rs.map(function (r) { return [r.id, r.name]; }), ''), pct = K.select([['25', '+25%'], ['50', '+50%'], ['100', '+100%']], '50'), att = K.select([['0', '+0'], ['1', '+1']], '0'), note = K.input({placeholder: T('Reason')});
      dialog(T('Add accommodation'), h('div', {class: 'stack'}, K.field(T('Student'), st), h('div', {class: 'row2'}, K.field(T('Extra time'), pct), K.field(T('Extra attempts'), att)), K.field(T('Note'), note)), T('Save'), function (mm) {
        EH.post('exam/accommodation', {exam: e.id, student: st.value, extra_pct: pct.value, extra_attempts: att.value, note: note.value}).then(function () { mm.close(); EH.done(T('Saved')); }).catch(K.fail);
      });
    }).catch(K.fail);
  }

  X.results = function (m) {
    var id = EH.arg(2);
    if (!id) {
      /* The Results nav item carries no exam: offer the list rather than an empty results screen. */
      EH.get('exams').then(function (rows) {
        m.appendChild(EH.title(T('Results'), T('Pick an exam to see its results and item analysis.')));
        if (!rows.length) { m.appendChild(K.card('', EH.empty('chart', T('No exams yet')))); after(); return; }
        m.appendChild(h('div', {class: 'excards'}, rows.map(function (e) { return EH.examCard(e, {foot: function () { return [h('span', {class: 'code'}, e.course_code), h('div', {class: 'row'}, K.btn(T('Results'), 'primary', function () { EH.go('x/results/' + e.id); }, 'chart'))]; }}); })));
        after();
      }).catch(K.fail);
      return;
    }
    EH.get('exam/results', {id: id}).then(function (r) {
      var s = r.stats;
      m.appendChild(EH.title(r.exam.title, T('Results and item analysis'), K.btn(T('Export CSV'), 'ghost', function () { K.csv('exam-results', ['Student', 'Attempt', 'Score %', 'Grade', 'Status', 'Flags'], r.attempts.map(function (a) { return [a.student, a.number, a.pct, a.letter, a.status, a.flags]; })); }, 'download')));
      m.appendChild(h('div', {class: 'kpis'}, EH.kpi(T('Attempts'), s.count, '', '#F98012'), EH.kpi(T('Average'), EH.pct(s.avg), '', '#1368CE'), EH.kpi(T('Highest'), EH.pct(s.high), '', '#26890C'), EH.kpi(T('Lowest'), EH.pct(s.low), '', '#E21B3C'), EH.kpi(T('Pass rate'), EH.pct(s.pass_rate), '', '#D89E00')));
      var cols = ['#E21B3C', '#E8710A', '#D89E00', '#1368CE', '#26890C'];
      m.appendChild(h('div', {class: 'grid cols-2'}, K.card(T('Score distribution'), K.bars(r.bands.map(function (b, i) { return {label: b.label, value: b.value, color: cols[i % 5]}; }))),
        K.card(T('Hardest questions'), EH.barRows(r.items.slice().sort(function (a, b) { return a.correct_pct - b.correct_pct; }).slice(0, 6).map(function (i) { return {label: i.prompt, value: i.correct_pct, color: i.correct_pct < 40 ? '#E21B3C' : i.correct_pct < 70 ? '#D89E00' : '#26890C'}; })))));
      m.appendChild(K.card(T('Item analysis'), K.table({rows: r.items, pageSize: 10, cols: [{key: 'prompt', label: T('Question'), render: function (i) { return h('b', null, i.prompt); }}, {key: 'kind', label: T('Type'), render: function (i) { return EH.kind(i.kind); }}, {key: 'difficulty', label: T('Difficulty'), render: function (i) { return EH.diff(i.difficulty); }}, {key: 'n', label: T('Answers')}, {key: 'correct_pct', label: T('Correct'), render: function (i) { return EH.pct(i.correct_pct); }}]})));
      m.lastChild.style.marginTop = '16px';
      var c2 = K.card(T('Attempts'), K.table({search: true, pageSize: 10, rows: r.attempts, onRow: function (a) { EH.go('s/result/' + a.id); }, cols: [{key: 'student', label: T('Student'), render: function (a) { return h('div', {class: 'cell'}, K.avatar(a.student, 28), h('b', null, a.student)); }}, {key: 'number', label: '#'}, {key: 'pct', label: T('Score'), render: function (a) { return a.status === 'graded' ? EH.grade(a.letter, a.pct) : '-'; }}, {key: 'status', label: T('Status'), render: function (a) { return EH.state(a.status); }}, {key: 'flags', label: T('Flags'), render: function (a) { return a.flags ? K.badge(a.flags, 'bad') : '-'; }}]}));
      c2.style.marginTop = '16px'; m.appendChild(c2); after();
    }).catch(K.fail);
  };

  X.marking = function (m) {
    EH.get('marking').then(function (rows) {
      m.appendChild(EH.title(T('Marking queue'), rows.length + ' ' + T('essay and written answers are waiting.')));
      if (!rows.length) { m.appendChild(K.card('', EH.empty('check', T('Nothing to mark')))); return; }
      rows.slice(0, 20).forEach(function (r) {
        var sc = K.input({type: 'number', min: 0, max: r.points, step: 0.5, value: '', placeholder: '0 - ' + r.points, 'aria-label': T('Score')}), fb = h('input', {type: 'text', placeholder: T('Feedback for the student'), 'aria-label': T('Feedback')});
        var card = K.card(r.student + ' - ' + r.exam, h('div', {class: 'stack'}, h('div', {class: 'prompt', style: {fontWeight: 700}}, r.prompt), h('div', {class: 'opt', style: {cursor: 'default', display: 'block'}}, r.response || h('i', null, T('No answer'))),
          r.rubric && r.rubric.length ? h('div', {class: 'row'}, r.rubric.map(function (x) { return h('button', {class: 'chip', type: 'button', title: x.text || x.label || '', onclick: function () { sc.value = x.points !== undefined ? x.points : x.score; }}, (x.label || x.text || '') + ' (' + (x.points !== undefined ? x.points : x.score) + ')'); })) : null,
          h('div', {class: 'row'}, h('div', {style: {width: '140px'}}, sc), h('div', {class: 'grow'}, fb), K.btn(T('Save mark'), 'primary', function () { EH.post('marking/save', {attempt: r.attempt_id, question: r.question_id, score: sc.value, feedback: fb.value}).then(function () { K.toast(T('Marked')); EH.loadMe(); K.refresh(); }).catch(K.fail); }, 'check'))));
        card.style.marginBottom = '14px'; m.appendChild(card);
      });
      after();
    }).catch(K.fail);
  };

  X.regrades = function (m) {
    EH.get('regrades').then(function (rows) {
      m.appendChild(EH.title(T('Regrade requests'), T('Students asking for a second look.')));
      if (!rows.length) { m.appendChild(K.card('', EH.empty('check', T('No requests')))); return; }
      rows.forEach(function (r) {
        var sc = K.input({type: 'number', min: 0, max: r.points, step: 0.5, value: r.score, 'aria-label': T('New score')}), rp = h('input', {type: 'text', placeholder: T('Reply to the student'), 'aria-label': T('Reply')});
        var body = h('div', {class: 'stack'}, h('div', {class: 'prompt', style: {fontWeight: 700}}, r.prompt), h('div', {class: 'opt', style: {cursor: 'default', display: 'block'}}, r.response || '-'), h('div', {class: 'alert info'}, K.icon('swap', 16), h('span', null, h('b', null, T('Reason') + ': '), r.reason)), h('small', {class: 'muted'}, T('Current score') + ' ' + EH.n(r.score, 1) + ' / ' + EH.n(r.points, 1)));
        if (r.status === 'open') body.appendChild(h('div', {class: 'row'}, h('div', {style: {width: '120px'}}, sc), h('div', {class: 'grow'}, rp), K.btn(T('Accept'), 'primary', function () { EH.post('regrade/decide', {id: r.id, accept: true, score: sc.value, reply: rp.value}).then(function () { EH.done(T('Accepted')); }).catch(K.fail); }, 'check'), K.btn(T('Reject'), 'ghost', function () { EH.post('regrade/decide', {id: r.id, accept: false, score: r.score, reply: rp.value}).then(function () { EH.done(T('Rejected')); }).catch(K.fail); }, 'x')));
        else body.appendChild(h('div', {class: 'row'}, EH.state(r.status), h('small', null, r.reply)));
        var c = K.card(r.student + ' - ' + r.exam, body, EH.state(r.status)); c.style.marginBottom = '14px'; m.appendChild(c);
      });
      after();
    }).catch(K.fail);
  };

  X.flags = function (m) {
    EH.get('flags').then(function (rows) {
      m.appendChild(EH.title(T('Proctor flags'), T('Attempts with tab switches, copy and paste, or long idle time.')));
      m.appendChild(K.card('', K.table({rows: rows, pageSize: 12, search: true, empty: T('No flagged attempts'), cols: [
        {key: 'student', label: T('Student'), render: function (r) { return h('div', {class: 'cell'}, K.avatar(r.student, 28), h('b', null, r.student)); }}, {key: 'exam', label: T('Exam')}, {key: 'flags', label: T('Flags'), render: function (r) { return K.badge(r.flags, r.flags >= 6 ? 'bad' : r.flags >= 3 ? 'warn' : 'info'); }}, {key: 'kinds', label: T('What happened')}, {key: 'status', label: T('Status'), render: function (r) { return EH.state(r.status); }},
        {key: 'attempt_id', label: '', render: function (r) { return h('div', {class: 'row'}, K.btn(T('Clear'), 'ghost', function () { EH.post('flags/review', {attempt: r.attempt_id, verdict: 'cleared'}).then(function () { EH.done(T('Cleared')); }).catch(K.fail); }), K.btn(T('Confirm'), 'ghost', function () { EH.post('flags/review', {attempt: r.attempt_id, verdict: 'confirmed'}).then(function () { EH.done(T('Confirmed')); }).catch(K.fail); })); }}]})));
      after();
    }).catch(K.fail);
  };

  /* ------------------------------------------------ live quiz (host) */
  X.live = function (m) {
    var sid = EH.arg(2);
    if (sid) return hostLive(m, sid);
    EH.get('live').then(function (rows) {
      m.appendChild(EH.title(T('Live quiz'), T('Kahoot-style games for your class.'), K.btn(T('New live quiz'), 'primary', newLive, 'plus')));
      m.appendChild(K.card('', rows.length ? h('div', {class: 'list'}, rows.map(function (l) { return h('div', {class: 'item', style: {cursor: 'pointer'}, onclick: function () { EH.go('x/live/' + l.id); }}, h('div', {class: 'grow'}, h('b', null, l.title), h('small', null, l.code + ' - PIN ' + l.pin + ' - ' + l.players + ' ' + T('players') + ' - ' + l.questions + ' ' + T('questions'))), EH.state(l.status)); })) : EH.empty('flame', T('No live quizzes yet'))));
      after();
    }).catch(K.fail);
  };
  function newLive() {
    var course = courseSelect(), title = K.input({placeholder: T('Quiz title')}), secs = K.input({type: 'number', value: 20, min: 5, max: 120}), box = h('div', {style: {maxHeight: '36vh', overflow: 'auto'}}), sel = {};
    function loadQs() { EH.get('bank', {course: course.value, kind: ''}).then(function (rows) { K.clear(box); rows.filter(function (q) { return q.status === 'active' && (q.kind === 'single' || q.kind === 'truefalse'); }).forEach(function (q) { box.appendChild(h('label', {class: 'qrow', style: {gridTemplateColumns: '28px 1fr'}}, h('input', {type: 'checkbox', onchange: function (e) { if (e.target.checked) sel[q.id] = 1; else delete sel[q.id]; }}), h('span', null, q.prompt))); }); }).catch(K.fail); }
    course.onchange = function () { sel = {}; loadQs(); }; loadQs();
    dialog(T('New live quiz'), h('div', {class: 'stack'}, K.field(T('Course'), course), K.field(T('Title'), title), K.field(T('Seconds per question'), secs), h('b', null, T('Pick the questions (single choice or true/false)')), box), T('Create'), function (mm) {
      EH.post('live/create', {course: course.value, title: title.value, seconds: secs.value, questions: Object.keys(sel).map(Number)}).then(function (r) { mm.close(); EH.go('x/live/' + r.id); }).catch(K.fail);
    }, true);
  }
  function hostLive(m, sid) {
    var box = h('div'), timer = 0;
    m.appendChild(box);
    function poll() {
      EH.get('live/view', {id: sid}).then(function (v) {
        K.clear(box); var s = v.session, q = v.question;
        var inner = h('div', {class: 'livebox'}, h('div', {class: 'row between'}, h('h2', null, s.title), EH.state(s.status)));
        if (s.status === 'lobby') inner.appendChild(h('div', {class: 'stack'}, h('p', null, T('Students join at the Live quiz page with this PIN')), h('div', null, h('span', {class: 'pin'}, s.pin)), h('p', null, v.board.length + ' ' + T('players in the lobby')), h('div', {class: 'row'}, v.board.map(function (p) { return h('span', {class: 'pill'}, p.nickname); })), h('div', null, K.btn(T('Start the game'), 'primary', function () { step('start'); }, 'flame'))));
        else if (s.status === 'running' && q) {
          var mx = Math.max.apply(null, Object.keys(q.counts || {}).map(function (k) { return q.counts[k]; }).concat([1]));
          inner.appendChild(h('div', {class: 'stack'}, h('small', null, T('Question') + ' ' + q.pos + ' / ' + v.total + ' - ' + q.answered + ' / ' + q.players + ' ' + T('answered')), h('h2', {style: {fontSize: '26px'}}, q.prompt),
            h('div', {class: 'tiles'}, q.options.map(function (o, i) { return h('div', {class: 'tile t' + i, style: {cursor: 'default'}}, h('span', {class: 'shape'}), h('span', {style: {flex: 1}}, o.text), h('b', null, (q.counts[o.id] || 0)), o.correct ? h('span', null, ' \u2714') : null); })), h('div', null, K.btn(q.pos >= v.total ? T('Finish') : T('Next question'), 'primary', function () { step('next'); }, 'chevr'))));
        } else if (s.status === 'finished') inner.appendChild(h('h2', null, T('Game over')));
        var lb = h('div', {class: 'lb'}); v.board.slice(0, 8).forEach(function (p, i) { lb.appendChild(h('div', {class: 'lbrow'}, h('span', {class: 'rk'}, i + 1), h('span', null, p.nickname), h('span', null, p.score))); });
        inner.appendChild(h('h3', null, T('Leaderboard'))); inner.appendChild(lb); box.appendChild(inner); after();
      }).catch(K.fail);
    }
    function step(a) { EH.post('live/step', {id: sid, action: a}).then(poll).catch(K.fail); }
    poll(); timer = setInterval(function () { if (location.hash.indexOf('x/live/') < 0) { clearInterval(timer); return; } poll(); }, 2500);
  }

  X.roster = function (m) {
    var cs = myCourses(), cur = cs[0], box = h('div');
    function load() {
      EH.get('roster', {course: cur.id}).then(function (rows) {
        K.clear(box);
        box.appendChild(K.card(cur.code + ' - ' + cur.title, K.table({rows: rows, search: true, pageSize: 10, cols: [{key: 'name', label: T('Student'), render: function (r) { return h('div', {class: 'cell'}, K.avatar(r.name, 28), h('div', null, h('b', null, r.name), h('small', null, r.email))); }}, {key: 'avg', label: T('Average'), render: function (r) { return r.avg === null ? '-' : EH.pct(r.avg); }}, {key: 'extra_time_pct', label: T('Extra time'), render: function (r) { return r.extra_time_pct ? '+' + r.extra_time_pct + '%' : '-'; }}]}), K.btn(T('Announce'), 'primary', announce, 'bell')));
        after();
      }).catch(K.fail);
    }
    function announce() {
      var t = K.input({placeholder: T('Title')}), b = ta({rows: 4, placeholder: T('Message')});
      dialog(T('Post an announcement'), h('div', {class: 'stack'}, K.field(T('Title'), t), K.field(T('Message'), b)), T('Post'), function (mm) { EH.post('announce', {course: cur.id, title: t.value, body: b.value}).then(function () { mm.close(); K.toast(T('Posted to the class')); }).catch(K.fail); });
    }
    if (!cs.length) { m.appendChild(EH.empty('users', T('You have no courses'))); return; }
    m.appendChild(EH.title(T('Courses and roster'), T('Students, averages and announcements.')));
    m.appendChild(EH.chips(cs.map(function (c) { return [c.id, c.code]; }), cur.id, function (v) { cur = cs.filter(function (c) { return String(c.id) === String(v); })[0]; load(); }));
    m.appendChild(h('div', {style: {height: '14px'}})); m.appendChild(box); load();
  };
})();

/* ExamHall web app, part 2: student pages (home, exams, exam, take, result, results, live, courses, alerts). */
(function () {
  'use strict';
  var h = K.h, EH = window.EH, S = EH.S, T = EH.T;
  function after() { if (window.I18N) I18N.apply(); }
  var LETTERS = 'ABCDEFGH';

  function startFoot(e) {
    var b = [];
    if (e.phase === 'open' && (e.used < e.allowed || e.open_attempt)) b.push(K.btn(e.open_attempt ? T('Resume attempt') : T('Start'), 'primary', function () { EH.go('s/exam/' + e.id); }, 'chevr'));
    else b.push(K.btn(T('Details'), 'ghost', function () { EH.go('s/exam/' + e.id); }));
    return [h('small', {class: 'muted'}, T('Attempts') + ' ' + e.used + '/' + e.allowed + (e.best ? ' - ' + T('best') + ' ' + EH.pct(e.best.pct) : '')), b];
  }

  S.home = function (m) {
    EH.get('student/home').then(function (d) {
      var k = d.kpi, me = EH.me ? EH.me.name.split(' ')[0] : '';
      m.appendChild(h('div', {class: 'hero'}, h('h2', null, T('Hello') + ' ' + me), h('p', null, d.open.length + ' ' + T('exams are open now') + ', ' + d.upcoming.length + ' ' + T('are coming up') + '.'),
        h('div', {class: 'row'}, K.btn(T('My exams'), 'primary', function () { EH.go('s/exams'); }, 'list'), K.btn(T('Join a live quiz'), 'primary', function () { EH.go('s/live'); }, 'flame'))));
      m.appendChild(h('div', {class: 'kpis', style: {marginTop: '16px'}}, EH.kpi(T('Average score'), EH.pct(k.avg), k.taken + ' ' + T('attempts'), 'var(--t3)'), EH.kpi(T('Passed'), EH.n(k.passed), T('of') + ' ' + k.taken, 'var(--t1)'),
        EH.kpi(T('Pass streak'), EH.n(k.streak), T('in a row'), 'var(--t2)'), EH.kpi(T('Waiting for marking'), EH.n(k.waiting), T('essays with the examiner'), 'var(--t0)')));
      var grid = h('div', {class: 'grid cols-main'}, h('div', null,
        K.card(T('Open now'), d.open.length ? h('div', {class: 'excards'}, d.open.slice(0, 6).map(function (e) { return EH.examCard(e, {foot: startFoot}); })) : EH.empty('check', T('Nothing is open right now'))),
        K.card(T('Coming up'), h('div', {class: 'list'}, d.upcoming.slice(0, 5).map(function (e) { return h('div', {class: 'item'}, h('span', {class: 'logo', style: {background: e.color, color: '#FFFFFF', width: '30px', height: '30px'}}, e.course_code.charAt(0)), h('div', {class: 'grow'}, h('b', null, e.title), h('small', null, e.course_code + ' - ' + EH.stamp(e.opens))), h('span', {class: 'pill'}, e.minutes + ' ' + T('min'))); })))),
        h('div', null, K.card(T('Recent results'), h('div', {class: 'list'}, d.results.slice(0, 5).map(function (r) { return h('div', {class: 'item', style: {cursor: 'pointer'}, onclick: function () { EH.go('s/result/' + r.id); }}, h('div', {class: 'grow'}, h('b', null, r.title), h('small', null, r.code + ' - ' + EH.day(r.submitted))), r.status === 'graded' ? EH.grade(r.letter, r.pct) : EH.state(r.status)); }))),
          K.card(T('Score trend'), d.trend.length ? K.line(d.trend) : EH.empty('chart', T('No results yet')))));
      grid.children[0].children[1].style.marginTop = '16px'; grid.children[1].children[1].style.marginTop = '16px';
      m.appendChild(grid);
      var ann = []; d.courses.forEach(function (c) { (c.announcements || []).forEach(function (a) { ann.push([c, a]); }); });
      if (ann.length) m.appendChild(K.card(T('Announcements'), h('div', {class: 'list'}, ann.slice(0, 4).map(function (x) { return h('div', {class: 'item'}, h('span', {class: 'pill', style: {background: x[0].color, color: '#FFFFFF'}}, x[0].code), h('div', {class: 'grow'}, h('b', null, x[1].title), h('small', null, x[1].body))); })), null, ''));
      after();
    }).catch(K.fail);
  };

  S.exams = function (m) {
    EH.get('student/exams').then(function (rows) {
      var filter = 'all', box = h('div');
      function draw() {
        K.clear(box);
        var list = rows.filter(function (e) { return filter === 'all' || e.phase === filter; });
        box.appendChild(list.length ? h('div', {class: 'excards'}, list.map(function (e) { return EH.examCard(e, {foot: startFoot}); })) : EH.empty('list', T('No exams here')));
        after();
      }
      m.appendChild(EH.title(T('My exams'), T('Every exam of the courses you are enrolled in.')));
      m.appendChild(EH.chips([['all', T('All')], ['open', T('Open')], ['upcoming', T('Upcoming')], ['closed', T('Closed')]], 'all', function (v) { filter = v; draw(); }));
      m.appendChild(h('div', {style: {height: '14px'}})); m.appendChild(box); draw();
    }).catch(K.fail);
  };

  S.exam = function (m) {
    var id = EH.arg(2);
    EH.get('student/exams').then(function (rows) {
      var e = rows.filter(function (x) { return String(x.id) === String(id); })[0];
      if (!e) { m.appendChild(EH.empty('alert', T('Exam not found'))); return; }
      var code = K.input({placeholder: T('Access code'), 'aria-label': T('Access code')});
      var rules = [[T('Time limit'), e.minutes + ' ' + T('min') + (e.extra_pct ? ' (+' + e.extra_pct + '%)' : '')], [T('Questions'), e.question_count], [T('Points'), EH.n(e.total_points, 1)], [T('Pass mark'), e.pass_pct + '%'],
        [T('Attempts'), e.used + ' / ' + e.allowed], [T('Wrong answers'), e.negative_marking ? '-' + e.negative_marking + ' ' + T('points per point') : T('no penalty')], [T('Question order'), e.shuffle_questions ? T('shuffled') : T('fixed')],
        [T('Layout'), e.one_at_a_time ? T('one question at a time') : T('all on one page')], [T('Answers shown'), T({after_submit: 'after you submit', after_close: 'after the exam closes', never: 'never'}[e.show_answers] || e.show_answers)]];
      m.appendChild(EH.title(e.title, e.course_code + ' - ' + e.course_title, EH.phaseBadge(e.phase)));
      var go = e.phase === 'open' && (e.used < e.allowed || e.open_attempt);
      m.appendChild(h('div', {class: 'grid cols-main'},
        K.card(T('Before you start'), h('div', null, rules.map(function (r) { return h('div', {class: 'sumrow'}, h('span', {class: 'muted'}, r[0]), h('b', null, r[1])); }),
          h('div', {class: 'alert info', style: {marginTop: '12px'}}, K.icon('alert', 18), T('Your answers are saved as you go. Switching tabs, copying and pasting are recorded as proctor flags.')))),
        K.card(T('Start'), h('div', {class: 'stack'}, e.needs_code && !e.open_attempt ? K.field(T('Access code'), code, T('Your examiner gave you this code.')) : null,
          h('div', null, go ? K.btn(e.open_attempt ? T('Resume attempt') : T('Start attempt'), 'primary', function () {
            EH.post('attempt/start', {exam: e.id, code: code.value}).then(function (r) { EH.go('s/take/' + r.attempt); }).catch(K.fail);
          }, 'chevr') : h('div', {class: 'alert warn'}, K.icon('alert', 18), e.used >= e.allowed ? T('You used all your attempts.') : T('This exam is not open.'))),
          e.best ? h('div', null, h('small', {class: 'muted'}, T('Best result')), h('div', {class: 'big'}, EH.pct(e.best.pct))) : null))));
      after();
    }).catch(K.fail);
  };

  /* ------------------------------------------------ taking the exam */
  var live = {timer: 0, saveT: 0, idle: 0};
  function stopLive() { clearInterval(live.timer); clearTimeout(live.saveT); document.removeEventListener('visibilitychange', live.vis || function () {}); document.removeEventListener('copy', live.copy || function () {}); document.removeEventListener('paste', live.paste || function () {}); }
  window.addEventListener('hashchange', stopLive);
  function answerEl(q, st) {
    var wrap = h('div', {class: 'stack', style: {gap: '8px'}}), cur = q.response || '';
    function save() { clearTimeout(live.saveT); live.saveT = setTimeout(function () { flush(q); }, 400); }
    function flush(qq) { EH.post('attempt/save', {attempt: st.attempt.id, question: qq.question_id, response: qq.response, flagged: qq.flagged}).then(function (r) { st.answered = r.answered; EH.paint(); }).catch(function (e) { K.fail(e); }); }
    q._flush = flush;
    if (q.kind === 'single' || q.kind === 'truefalse') {
      q.options.forEach(function (o, i) {
        var b = h('button', {type: 'button', class: 'opt' + (String(cur) === String(o.id) ? ' on' : ''), onclick: function () { q.response = String(o.id); K.$$('.opt', wrap).forEach(function (x) { x.classList.remove('on'); }); b.classList.add('on'); save(); }}, h('span', {class: 'k'}, LETTERS[i]), o.text);
        wrap.appendChild(b);
      });
    } else if (q.kind === 'multi') {
      var set = {}; String(cur).split(',').forEach(function (x) { if (x) set[x] = 1; });
      q.options.forEach(function (o, i) {
        var b = h('button', {type: 'button', class: 'opt' + (set[o.id] ? ' on' : ''), onclick: function () { if (set[o.id]) delete set[o.id]; else set[o.id] = 1; b.classList.toggle('on'); q.response = Object.keys(set).join(','); save(); }}, h('span', {class: 'k'}, LETTERS[i]), o.text);
        wrap.appendChild(b);
      });
      wrap.appendChild(h('small', {class: 'muted'}, T('Choose all that apply.')));
    } else if (q.kind === 'essay') {
      wrap.appendChild(h('textarea', {rows: 9, placeholder: T('Write your answer here'), 'aria-label': T('Answer'), oninput: function (e) { q.response = e.target.value; save(); }}, cur));
    } else {
      wrap.appendChild(h('input', {type: q.kind === 'numeric' ? 'text' : 'text', inputmode: q.kind === 'numeric' ? 'decimal' : 'text', value: cur, placeholder: q.kind === 'numeric' ? T('Type a number') : T('Type your answer'), 'aria-label': T('Answer'), oninput: function (e) { q.response = e.target.value; save(); }}));
    }
    return wrap;
  }
  S.take = function (m) {
    stopLive();
    var id = EH.arg(2);
    EH.get('attempt', {id: id}).then(function (st) {
      if (st.attempt.status !== 'in_progress') { EH.go('s/result/' + id); return; }
      var cur = 0, one = !!st.exam.one_at_a_time, end = Date.now() + st.remaining * 1000, body = h('div'), nav = h('div', {class: 'qnav'}), timerEl = h('span', {class: 'timer'}, EH.mmss(st.remaining)), done = false;
      function flag(kind) { EH.post('attempt/flag', {attempt: st.attempt.id, kind: kind}).then(function (r) { if (r.void) { K.toast(T('Your attempt was voided.')); EH.go('s/result/' + id); } }).catch(function () {}); }
      live.vis = function () { if (document.hidden) { flag('tab switch'); K.toast(T('Tab switch recorded'), 'error'); } };
      live.copy = function () { flag('copy'); }; live.paste = function () { flag('paste'); };
      document.addEventListener('visibilitychange', live.vis); document.addEventListener('copy', live.copy); document.addEventListener('paste', live.paste);
      function submit(auto) {
        if (done) return; done = true; stopLive();
        st.questions.forEach(function (q) { if (q._flush) q._flush(q); });
        setTimeout(function () { EH.post('attempt/submit', {attempt: st.attempt.id}).then(function () { K.toast(auto ? T('Time is up. Your answers were submitted.') : T('Submitted')); EH.go('s/result/' + id); }).catch(K.fail); }, 450);
      }
      function qcard(q, i) {
        return h('div', {class: 'qcard', id: 'q' + i}, q.section ? h('div', {class: 'sechead'}, h('b', null, q.section), q.section_minutes ? h('small', null, ' - ' + q.section_minutes + ' ' + T('min')) : null) : null, h('div', {class: 'qh'}, h('span', null, T('Question') + ' ' + (i + 1) + ' / ' + st.questions.length), h('span', null, EH.kind(q.kind), ' ', h('b', null, EH.n(q.points, 1) + ' ' + T('pts')))),
          h('div', {class: 'prompt'}, q.prompt), answerEl(q, st),
          h('div', {class: 'row between'}, K.btn(q.flagged ? T('Unflag') : T('Flag for review'), 'ghost', function () { q.flagged = !q.flagged; q._flush ? q._flush(q) : EH.post('attempt/save', {attempt: st.attempt.id, question: q.question_id, response: q.response, flagged: q.flagged}); draw(); }, 'star'),
            one ? h('div', {class: 'row'}, K.btn(T('Previous'), 'ghost', function () { cur = Math.max(0, cur - 1); draw(); }, 'chevl'), cur < st.questions.length - 1 ? K.btn(T('Next'), 'primary', function () { cur++; draw(); }, 'chevr') : K.btn(T('Finish'), 'primary', confirmSubmit, 'check')) : null));
      }
      function confirmSubmit() {
        var left = st.questions.filter(function (q) { return !q.response; }).length, fl = st.questions.filter(function (q) { return q.flagged; }).length;
        K.confirm(T('Submit your exam?'), (left ? left + ' ' + T('questions are unanswered.') + ' ' : '') + (fl ? fl + ' ' + T('are flagged.') + ' ' : '') + T('You cannot change answers after you submit.'), T('Submit'), function () { submit(false); });
      }
      function draw() {
        K.clear(body); K.clear(nav);
        if (one) body.appendChild(qcard(st.questions[cur], cur)); else st.questions.forEach(function (q, i) { body.appendChild(qcard(q, i)); });
        var answered = st.questions.filter(function (q) { return q.response; }).length;
        nav.appendChild(h('b', null, T('Questions'))); 
        var groups = [];
        st.questions.forEach(function (q, i) { var key = q.section || '', found = null; groups.forEach(function (g2) { if (g2.key === key) found = g2; }); if (!found) { found = {key: key, mins: q.section_minutes, items: []}; groups.push(found); } found.items.push({q: q, i: i}); });
        groups.forEach(function (grp) {
          if (grp.key) nav.appendChild(h('small', {class: 'secnav'}, grp.key + (grp.mins ? ' - ' + grp.mins + ' ' + T('min') : '')));
          var g = h('div', {class: 'qgrid'});
          grp.items.forEach(function (it) { var q = it.q, i = it.i; g.appendChild(h('button', {type: 'button', class: (q.response ? 'done ' : '') + (q.flagged ? 'flag ' : '') + (one && i === cur ? 'cur' : ''), onclick: function () { cur = i; draw(); }}, String(i + 1))); });
          nav.appendChild(g);
        });
        nav.appendChild(h('div', {class: 'legend2'}, h('span', null, h('i', {style: {background: 'var(--accent-soft)', border: '2px solid var(--accent)'}}), T('Answered')), h('span', null, h('i', {style: {background: '#E21B3C'}}), T('Flagged'))));
        nav.appendChild(h('div', {class: 'progress'}, h('i', {style: {width: (100 * answered / st.questions.length) + '%'}})));
        nav.appendChild(h('small', {class: 'muted'}, answered + ' / ' + st.questions.length + ' ' + T('answered')));
        nav.appendChild(K.btn(T('Submit exam'), 'primary', confirmSubmit, 'check'));
        after();
      }
      EH.paint = function () { var answered = st.questions.filter(function (q) { return q.response; }).length; var g = K.$$('.qgrid button', nav); st.questions.forEach(function (q, i) { if (g[i]) { g[i].classList.toggle('done', !!q.response); g[i].classList.toggle('flag', !!q.flagged); } }); var p = K.$('.progress i', nav); if (p) p.style.width = (100 * answered / st.questions.length) + '%'; };
      m.appendChild(h('div', {class: 'takebar'}, h('div', {class: 'grow'}, h('b', null, st.exam.title), h('small', null, st.exam.course_code + ' - ' + st.exam.course_title)), h('small', null, T('Time left')), timerEl));
      m.appendChild(h('div', {class: 'take'}, body, nav));
      draw();
      live.timer = setInterval(function () { var left = Math.round((end - Date.now()) / 1000); timerEl.textContent = EH.mmss(left); timerEl.classList.toggle('low', left <= 300); if (left <= 0) submit(true); }, 500);
    }).catch(function (e) { K.fail(e); EH.go('s/exams'); });
  };

  S.result = function (m) {
    var id = EH.arg(2);
    EH.get('result', {id: id}).then(function (r) {
      var a = r.attempt, ex = r.exam;
      m.appendChild(EH.title(ex.title, ex.course_code + ' - ' + T('attempt') + ' ' + a.number, h('div', {class: 'row'}, EH.state(a.status), K.btn(T('Print'), 'ghost', function () { window.print(); }, 'printer'))));
      var head = a.status === 'graded' ? h('div', {class: 'hero'}, h('div', {class: 'row'}, h('div', {class: 'big', style: {color: '#FFFFFF'}}, EH.pct(a.pct)), EH.grade(r.letter), a.passed ? K.badge(T('Passed'), 'ok') : K.badge(T('Not passed'), 'bad')), h('p', null, EH.n(a.score, 1) + ' / ' + EH.n(a.max_score, 1) + ' ' + T('points') + ' - ' + T('pass mark') + ' ' + ex.pass_pct + '%'))
        : a.status === 'void' ? h('div', {class: 'alert bad'}, K.icon('alert', 18), T('This attempt was voided after too many proctor flags.'))
        : h('div', {class: 'alert warn'}, K.icon('clock', 18), T('Your essay answers are waiting for the examiner. The score will appear when marking is done.'));
      m.appendChild(head);
      if (r.certificate) m.appendChild(h('div', {class: 'cert', style: {marginTop: '16px'}}, K.icon('star', 34), h('h2', null, T('Certificate of achievement')), h('p', null, r.student + ' - ' + ex.course_title), h('p', null, T('Code') + ' ', h('span', {class: 'code'}, r.certificate.code), ' - ' + EH.day(r.certificate.issued))));
      if (r.flags && r.flags.length) m.appendChild(h('div', {class: 'alert warn', style: {marginTop: '16px'}}, K.icon('alert', 18), r.flags.length + ' ' + T('proctor flags were recorded during this attempt.')));
      if (r.sections && r.sections.length) {
        m.appendChild(h('div', {class: 'card', style: {marginTop: '16px'}}, h('b', null, T('By section')),
          h('div', {class: 'stack', style: {gap: '6px', marginTop: '8px'}}, r.sections.map(function (s2) {
            return h('div', {class: 'row between'}, h('div', null, h('b', null, s2.title), h('small', {class: 'muted'}, ' - ' + s2.questions + ' ' + T('questions') + (s2.minutes ? ', ' + s2.minutes + ' ' + T('min') : ''))),
              h('b', null, EH.n(s2.score, 1) + ' / ' + EH.n(s2.marks, 1) + ' ' + T('pts')));
          }))));
      }
      var list = h('div', {style: {marginTop: '16px'}});
      if (!r.visible) list.appendChild(h('div', {class: 'alert info'}, K.icon('clock', 18), T('The answers will be shown after the exam closes.')));
      else r.questions.forEach(function (q) {
        var ok = q.marked && q.score >= q.points, wait = !q.marked;
        var optsBox = h('div', {class: 'stack', style: {gap: '6px'}});
        var chosen = String(q.response || '').split(',');
        (q.options || []).forEach(function (o, i) { optsBox.appendChild(h('div', {class: 'opt ' + (o.correct ? 'right' : (chosen.indexOf(String(o.id)) >= 0 ? 'wrong' : ''))}, h('span', {class: 'k'}, LETTERS[i]), o.text, chosen.indexOf(String(o.id)) >= 0 ? h('small', {style: {marginInlineStart: 'auto'}}, T('your answer')) : null)); });
        var reg = q.regrade ? h('div', {class: 'alert info'}, K.icon('swap', 16), T('Regrade') + ': ', EH.state(q.regrade.status), q.regrade.reply ? ' - ' + q.regrade.reply : '') : (a.status === 'graded' && q.marked && q.score < q.points ? K.btn(T('Ask for a regrade'), 'ghost', function () {
          var why = h('textarea', {rows: 4, placeholder: T('Explain why this answer deserves more points')});
          var mm = K.modal(T('Ask for a regrade'), K.field(T('Reason'), why), [K.btn(T('Cancel'), 'ghost', function () { mm.close(); }), K.btn(T('Send'), 'primary', function () { EH.post('regrade/request', {attempt: a.id, question: q.question_id, reason: why.value}).then(function () { mm.close(); EH.done(T('Regrade requested')); }).catch(K.fail); })]);
        }, 'swap') : null);
        list.appendChild(h('div', {class: 'rev ' + (wait ? 'wait' : ok ? 'ok' : 'no')}, h('div', {class: 'qh row between'}, h('b', null, T('Question') + ' ' + q.pos + ' ', EH.kind(q.kind)), h('b', null, wait ? T('waiting') : EH.n(q.score, 1) + ' / ' + EH.n(q.points, 1))),
          h('div', {class: 'prompt', style: {fontWeight: 600}}, q.prompt), optsBox.children.length ? optsBox : h('div', {class: 'stack'}, h('div', {class: 'opt'}, h('small', {class: 'muted'}, T('Your answer') + ':'), ' ' + (q.response || '-')), q.numeric_answer !== null && q.numeric_answer !== undefined ? h('small', null, T('Correct answer') + ': ' + q.numeric_answer) : (q.short_answers ? h('small', null, T('Accepted answers') + ': ' + q.short_answers.split('|').join(', ')) : null)),
          q.feedback ? h('div', {class: 'expl'}, h('b', null, T('Examiner feedback') + ': '), q.feedback) : null, q.explanation ? h('div', {class: 'expl'}, q.explanation) : null, reg));
      });
      m.appendChild(list); after();
    }).catch(K.fail);
  };

  S.results = function (m) {
    EH.get('student/results').then(function (rows) {
      m.appendChild(EH.title(T('Results'), T('Every attempt you finished.'), K.btn(T('Export CSV'), 'ghost', function () { K.csv('results', ['Exam', 'Course', 'Attempt', 'Score %', 'Grade', 'Status'], rows.map(function (r) { return [r.title, r.code, r.number, r.pct, r.letter, r.status]; })); }, 'download')));
      var graded = rows.filter(function (r) { return r.status === 'graded'; });
      m.appendChild(h('div', {class: 'grid cols-2'}, K.card(T('Score by exam'), graded.length ? K.bars(graded.slice(0, 10).map(function (r) { return {label: r.code, value: r.pct, color: r.color}; })) : EH.empty('chart', T('No results yet'))),
        K.card(T('Grades'), K.donut(['A', 'B', 'C', 'D', 'F'].map(function (g) { return {label: g, value: graded.filter(function (r) { return r.letter === g; }).length, color: EH.GRADECOL[g]}; }).filter(function (x) { return x.value; })))));
      m.appendChild(K.card(T('All attempts'), K.table({search: true, pageSize: 10, rows: rows, onRow: function (r) { EH.go('s/result/' + r.id); }, cols: [
        {key: 'title', label: T('Exam'), render: function (r) { return h('div', {class: 'cell'}, h('span', {class: 'pill', style: {background: r.color, color: '#FFFFFF'}}, r.code), h('b', null, r.title)); }}, {key: 'number', label: T('Attempt')},
        {key: 'pct', label: T('Score'), render: function (r) { return r.status === 'graded' ? EH.grade(r.letter, r.pct) : '-'; }}, {key: 'status', label: T('Status'), render: function (r) { return EH.state(r.status); }}, {key: 'submitted', label: T('Submitted'), render: function (r) { return EH.stamp(r.submitted); }}]})));
      after();
    }).catch(K.fail);
  };

  /* ------------------------------------------------ live quiz (player) */
  S.live = function (m) {
    var sid = EH.arg(2);
    if (sid) return playLive(m, sid);
    EH.get('live').then(function (rows) {
      var pin = K.input({placeholder: '000000', inputmode: 'numeric', maxlength: 6, 'aria-label': 'PIN', style: {fontSize: '30px', textAlign: 'center', letterSpacing: '.2em', fontWeight: '800'}}), nick = K.input({placeholder: T('Nickname'), maxlength: 16, 'aria-label': T('Nickname')});
      m.appendChild(EH.title(T('Live quiz'), T('Join with the PIN on the host screen.')));
      m.appendChild(h('div', {class: 'livebox'}, h('h2', null, T('Enter the game PIN')), h('div', {class: 'stack', style: {maxWidth: '360px'}}, pin, nick,
        K.btn(T('Join'), 'primary', function () { EH.post('live/join', {pin: pin.value, nickname: nick.value}).then(function (r) { EH.go('s/live/' + r.session); }).catch(K.fail); }, 'flame'))));
      m.appendChild(K.card(T('Games in your courses'), rows.length ? h('div', {class: 'list'}, rows.map(function (l) { return h('div', {class: 'item', style: {cursor: 'pointer'}, onclick: function () { EH.go('s/live/' + l.id); }}, h('div', {class: 'grow'}, h('b', null, l.title), h('small', null, l.code + ' - ' + l.players + ' ' + T('players') + ' - ' + l.questions + ' ' + T('questions'))), EH.state(l.status)); })) : EH.empty('flame', T('No live games right now'))));
      m.lastChild.style.marginTop = '16px'; after();
    }).catch(K.fail);
  };
  function playLive(m, sid) {
    var box = h('div'), t0 = Date.now(), lastQ = 0, timer = 0;
    m.appendChild(box);
    function poll() {
      EH.get('live/view', {id: sid}).then(function (v) {
        K.clear(box); var s = v.session, q = v.question;
        if (q && q.id !== lastQ) { lastQ = q.id; t0 = Date.now(); }
        var inner = h('div', {class: 'livebox'}, h('div', {class: 'row between'}, h('h2', null, s.title), v.me ? h('b', null, v.me.nickname + ' - ' + v.me.score + ' ' + T('pts') + (v.me.streak > 1 ? ' - ' + v.me.streak + 'x' : '')) : K.btn(T('Join'), 'primary', function () { EH.go('s/live'); })));
        if (s.status === 'lobby') inner.appendChild(h('div', {class: 'stack'}, h('p', null, T('You are in. Waiting for the host to start...')), h('div', {class: 'row'}, v.board.map(function (p) { return h('span', {class: 'pill'}, p.nickname); }))));
        else if (s.status === 'running' && q) {
          var mine = q.mine;
          inner.appendChild(h('div', {class: 'stack'}, h('small', null, T('Question') + ' ' + q.pos + ' / ' + v.total + ' - ' + q.seconds + ' ' + T('seconds')), h('h2', {style: {fontSize: '26px'}}, q.prompt),
            h('div', {class: 'tiles'}, q.options.map(function (o, i) {
              var b = h('button', {type: 'button', class: 'tile t' + i + (mine && mine.option_id === o.id ? ' picked' : ''), disabled: mine ? true : null, onclick: function () { EH.post('live/answer', {id: sid, option: o.id, ms: Date.now() - t0}).then(function (r) { K.toast(r.correct ? T('Correct') + ' +' + r.points : T('Wrong answer')); poll(); }).catch(K.fail); }}, h('span', {class: 'shape'}), o.text, mine && mine.option_id === o.id ? h('small', null, ' \u2714') : null);
              return b;
            })), mine ? h('div', {class: 'alert ' + (mine.correct ? 'ok' : 'bad')}, mine.correct ? T('Correct') + ' +' + mine.points : T('Wrong answer') + '. ' + T('Waiting for the others...')) : null));
        } else if (s.status === 'finished') inner.appendChild(h('h2', null, v.me ? T('Final rank') + ' #' + v.me.rank : T('The quiz is over')));
        else inner.appendChild(h('p', null, T('Next question is coming...')));
        var lb = h('div', {class: 'lb'}); v.board.slice(0, 8).forEach(function (p, i) { lb.appendChild(h('div', {class: 'lbrow' + (v.me && v.me.id === p.id ? ' me' : '')}, h('span', {class: 'rk'}, i + 1), h('span', null, p.nickname), h('span', null, p.score))); });
        inner.appendChild(h('h3', null, T('Leaderboard'))); inner.appendChild(lb);
        box.appendChild(inner); after();
      }).catch(K.fail);
    }
    poll(); timer = setInterval(function () { if (location.hash.indexOf('s/live/') < 0) { clearInterval(timer); return; } poll(); }, 2500);
  }

  S.courses = function (m) {
    EH.get('courses').then(function (rows) {
      m.appendChild(EH.title(T('Courses'), T('Your enrolled courses and their latest news.')));
      m.appendChild(h('div', {class: 'excards'}, rows.map(function (c) {
        return h('div', {class: 'excard', style: {'--cc': c.color}}, h('div', {class: 'strip'}), h('div', {class: 'in'}, h('b', {class: 'muted'}, c.code + ' - ' + c.term), h('h3', null, c.title), h('div', {class: 'meta'}, h('span', null, c.exams + ' ' + T('exams')), h('span', null, c.students + ' ' + T('students'))),
          (c.announcements || []).slice(0, 2).map(function (a) { return h('div', {class: 'alert info'}, K.icon('bell', 16), h('span', null, h('b', null, a.title), ' ', a.body)); })));
      }))); after();
    }).catch(K.fail);
  };

  S.alerts = function (m) {
    EH.get('notifications').then(function (rows) {
      m.appendChild(EH.title(T('Alerts'), T('Results, regrades and announcements.'), K.btn(T('Mark all read'), 'ghost', function () { EH.post('notifications/read').then(function () { EH.loadMe(); EH.done(); }); }, 'check')));
      m.appendChild(K.card('', rows.length ? h('div', {class: 'list'}, rows.map(function (n) { return h('div', {class: 'item', style: {cursor: n.link ? 'pointer' : 'default', opacity: n.read ? .8 : 1}, onclick: function () { if (n.link) EH.go(n.link); }}, K.icon('bell', 18), h('div', {class: 'grow'}, h('b', null, n.title), h('small', null, n.body + ' - ' + EH.ago(n.created))), n.read ? null : K.badge(T('New'), 'info')); })) : EH.empty('bell', T('No alerts'))));
      after();
    }).catch(K.fail);
  };
})();

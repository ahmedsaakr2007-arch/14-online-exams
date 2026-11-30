/* ExamHall web app, part 4: admin pages (dashboard, reports, people, activity, settings). */
(function () {
  'use strict';
  var h = K.h, EH = window.EH, A = EH.A, T = EH.T;
  function after() { if (window.I18N) I18N.apply(); }
  function rows(a, color) { return EH.barRows(a.map(function (x) { return {label: T(x.name), value: x.n}; }), color); }
  var PAL = ['#C81E22', '#2D3B45', '#1368CE', '#D89E00', '#26890C', '#8E5BD6'];

  A.dashboard = function (m) {
    EH.get('dashboard').then(function (d) {
      var k = d.kpi;
      m.appendChild(EH.title(T('Dashboard'), T('How exams are going across the institution.')));
      m.appendChild(h('div', {class: 'kpis'}, EH.kpi(T('Students'), EH.n(k.students), k.examiners + ' ' + T('examiners'), '#C81E22'), EH.kpi(T('Courses'), EH.n(k.courses), k.exams + ' ' + T('exams'), '#2D3B45'), EH.kpi(T('Attempts'), EH.n(k.attempts), k.questions + ' ' + T('questions in banks'), '#1368CE'),
        EH.kpi(T('Average score'), EH.pct(k.avg), T('pass rate') + ' ' + EH.pct(k.pass_rate), '#26890C'), EH.kpi(T('Open flags'), EH.n(k.open_flags), k.voided + ' ' + T('voided attempts'), '#D89E00')));
      m.appendChild(h('div', {class: 'grid cols-2'}, K.card(T('Attempts, last 14 days'), K.line(d.trend.days.map(function (x, i) { return {label: x.slice(5), value: d.trend.attempts[i]}; }))),
        K.card(T('Questions by type'), K.donut(d.by_kind.map(function (x, i) { return {label: T(EH.KINDS[x.name] || x.name), value: x.n, color: PAL[i % 6]}; })))));
      m.appendChild(h('div', {class: 'grid cols-2', style: {marginTop: '16px'}}, K.card(T('Average score by course'), EH.barRows(d.by_course.map(function (x) { return {label: x.name, value: x.avg, color: x.avg < 55 ? '#E21B3C' : '#26890C'}; }))), K.card(T('Hardest questions'), EH.barRows(d.hardest.map(function (x) { return {label: x.name, value: x.pct, color: '#C81E22'}; })))));
      after();
    }).catch(K.fail);
  };

  A.reports = function (m) {
    EH.get('reports').then(function (d) {
      m.appendChild(EH.title(T('Reports'), T('Grades, integrity and workload.'), K.btn(T('Export top courses'), 'ghost', function () { K.csv('top-courses', ['Course', 'Average', 'Attempts'], d.top.map(function (x) { return [x.name, x.avg, x.n]; })); }, 'download')));
      m.appendChild(h('div', {class: 'kpis'}, EH.kpi(T('Auto-submitted'), EH.n(d.auto_submitted), T('timer ran out'), '#D89E00'), EH.kpi(T('Certificates'), EH.n(d.certificates), T('issued'), '#26890C'), EH.kpi(T('Accommodations'), EH.n(d.accommodations), T('approved'), '#1368CE')));
      m.appendChild(h('div', {class: 'grid cols-2'}, K.card(T('Grade distribution'), EH.barRows(d.grades.map(function (x) { return {label: x.name, value: x.n, color: EH.GRADECOL[x.name]}; }))), K.card(T('Proctor flags by kind'), rows(d.flag_kinds, '#E21B3C')),
        K.card(T('Question difficulty'), rows(d.difficulty, '#1368CE')), K.card(T('Questions per examiner'), rows(d.examiners, '#2D3B45')), K.card(T('Regrade requests'), rows(d.regrades, '#D89E00')),
        K.card(T('Best courses'), EH.barRows(d.top.map(function (x) { return {label: x.name, value: x.avg, color: '#26890C'}; })))));
      after();
    }).catch(K.fail);
  };

  A.people = function (m) {
    EH.get('people').then(function (list) {
      var role = '';
      var box = h('div');
      function draw() {
        K.clear(box);
        box.appendChild(K.card('', K.table({search: true, pageSize: 12, rows: list.filter(function (p) { return !role || p.role === role; }), cols: [
          {key: 'name', label: T('Person'), render: function (p) { return h('div', {class: 'cell'}, K.avatar(p.name, 30), h('div', null, h('b', null, p.name), h('small', null, p.email))); }}, {key: 'role', label: T('Role'), render: function (p) { return K.select([['student', T('Student')], ['examiner', T('Examiner')], ['admin', T('Administrator')]], p.role, {'aria-label': T('Role'), onchange: function (e) { EH.post('user/set', {id: p.id, field: 'role', value: e.target.value}).then(function () { K.toast(T('Role changed')); p.role = e.target.value; }).catch(function (er) { K.fail(er); e.target.value = p.role; }); }}); }},
          {key: 'dept', label: T('Department')}, {key: 'attempts', label: T('Attempts')}, {key: 'extra_time_pct', label: T('Extra time'), render: function (p) { return p.role === 'student' ? K.select([['0', '0%'], ['25', '+25%'], ['50', '+50%'], ['100', '+100%']], String(p.extra_time_pct), {'aria-label': T('Extra time'), onchange: function (e) { EH.post('user/set', {id: p.id, field: 'extra_time_pct', value: e.target.value}).then(function () { K.toast(T('Saved')); }).catch(K.fail); }}) : '-'; }},
          {key: 'active', label: T('Active'), render: function (p) { return h('input', {type: 'checkbox', checked: p.active ? true : null, 'aria-label': T('Active'), onchange: function (e) { EH.post('user/set', {id: p.id, field: 'active', value: e.target.checked ? 1 : 0}).then(function () { K.toast(T('Saved')); }).catch(function (er) { K.fail(er); e.target.checked = !e.target.checked; }); }}); }}]})));
        after();
      }
      m.appendChild(EH.title(T('People'), list.length + ' ' + T('accounts')));
      m.appendChild(EH.chips([['', T('Everyone')], ['student', T('Students')], ['examiner', T('Examiners')], ['admin', T('Administrators')]], '', function (v) { role = v; draw(); }));
      m.appendChild(h('div', {style: {height: '14px'}})); m.appendChild(box); draw();
    }).catch(K.fail);
  };

  A.activity = function (m) {
    EH.get('activity').then(function (list) {
      m.appendChild(EH.title(T('Activity'), T('The latest actions by everyone.'), K.btn(T('Export CSV'), 'ghost', function () { K.csv('activity', ['When', 'Who', 'Action', 'Subject', 'Detail'], list.map(function (x) { return [x.at, x.actor, x.action, x.subject, x.detail]; })); }, 'download')));
      m.appendChild(K.card('', K.table({search: true, pageSize: 15, rows: list, cols: [{key: 'at', label: T('When'), render: function (x) { return EH.stamp(x.at); }}, {key: 'actor', label: T('Who')}, {key: 'action', label: T('Action'), render: function (x) { return h('span', {class: 'code'}, x.action); }}, {key: 'subject', label: T('Subject')}, {key: 'detail', label: T('Detail')}]})));
      after();
    }).catch(K.fail);
  };

  A.settings = function (m) {
    var s = EH.cache.settings, F = {};
    ['app_name', 'institution', 'default_minutes', 'default_pass'].forEach(function (k) { F[k] = K.input({value: s[k], type: k.indexOf('default') === 0 ? 'number' : 'text'}); });
    m.appendChild(EH.title(T('Settings'), T('Defaults used when an examiner creates an exam.')));
    m.appendChild(K.card(T('Institution'), h('div', {class: 'stack'}, h('div', {class: 'form-grid'}, K.field(T('Application name'), F.app_name), K.field(T('Institution'), F.institution), K.field(T('Default time limit (minutes)'), F.default_minutes), K.field(T('Default pass mark (%)'), F.default_pass)),
      K.btn(T('Save settings'), 'primary', function () { var body = {}; Object.keys(F).forEach(function (k) { body[k] = F[k].value; }); EH.post('settings/save', body).then(function () { EH.cache = null; K.toast(T('Saved')); }).catch(K.fail); }, 'check'))));
    m.appendChild(K.card(T('Integrity rules'), h('div', null, h('div', {class: 'sumrow'}, h('span', null, T('Flags before an examiner must review')), h('b', null, '3')), h('div', {class: 'sumrow'}, h('span', null, T('Flags that void an attempt')), h('b', null, '6')), h('div', {class: 'sumrow'}, h('span', null, T('Proctor signals')), h('b', null, T('tab switch, copy, paste, fullscreen exit, right click, long idle'))))));
    m.lastChild.style.marginTop = '16px'; after();
  };
})();

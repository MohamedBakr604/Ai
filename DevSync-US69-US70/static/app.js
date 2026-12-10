/* DevSync front-end (US-69 + US-70). Vanilla JS, no build step. EN/AR with RTL. */
(() => {
  'use strict';

  /* ---------------------------------------------------------------- i18n */
  const I18N = {
    en: {
      signed_in_as: 'Viewing as', lang_switch: 'العربية',
      tab_team: 'My Team', tab_teamrecs: 'Team projects', tab_forme: 'For Me', tab_client: 'Match suggestions',
      tab_hidden: 'Hidden matches', tab_admin: 'Feedback totals',
      loading: 'Loading…', nothing: 'Nothing to show yet',
      members: 'Members', lead_badge: 'Team Lead', members_count: '{n} of {max} members',
      find_missing: 'Find Missing Skills', team_full_reason: 'Your team is full',
      target: 'Target', target_project: 'A project', target_skills: 'Skills',
      choose_project: 'Choose a project…',
      no_open_projects: 'No open project accepts your team right now. Choose skills instead.',
      pick_skills: 'Pick 1 to 5 skills', skills_selected: '{n} of 5 selected',
      analyze: 'Analyze', analyzing: 'Analyzing…',
      summary_covers: 'Your team covers {a} of {b} skills',
      covered_skills: 'Covered skills', missing_skills: 'Missing skills', by_member: 'by {name}', none: 'None',
      all_covered: 'Your team already covers all the required skills',
      view_recommended: 'View Recommended Projects',
      suggestion_note: 'This list is a suggestion. An invitation depends on the developer, who can refuse.',
      suggested_devs: 'Suggested developers', covers: 'Covers', match_score: 'Match score',
      years: '{n} yrs experience', avail_Available: 'Available', avail_Unavailable: 'Unavailable',
      mark_unavailable: 'Unavailable', mark_at_limit: 'At the limit of projects', mark_verified: 'Verified',
      view_profile: 'View Profile', invite: 'Invite to Team', invited: 'Invited', invite_ok: 'Invitation sent',
      empty_candidates: 'No developers cover the missing skills yet. Try again later or search by hand',
      search_devs: 'Search Developers', search_note: 'Developer search is a separate story (DEVSYNC-US-35).',
      prev: 'Previous', next: 'Next', page_of: 'Page {p} of {n}',
      profile_title: 'Public profile', close: 'Close',
      fb_good: 'Good Match', fb_bad: 'Not a Good Match', why: 'Why?',
      reason_skills: 'Skills do not fit', reason_experience: 'Experience level does not fit',
      reason_not_available: 'Not available', reason_budget: 'Budget or rate does not fit',
      reason_not_interested: 'Not interested in this kind of work', reason_other: 'Other',
      comment_label: 'Comment (optional)', send: 'Send', skip: 'Skip', cancel: 'Cancel',
      thanks_hide: 'Thanks for your feedback. We will hide this match', thanks_good: 'Thanks for your feedback',
      undo: 'Undo',
      hidden_hint: 'Matches you marked as not a good match are hidden from your suggestions only.',
      no_hidden: 'No hidden matches', show_again: 'Show Again', for_ctx: 'for {ctx}',
      client_pick_project: 'Project', client_title: 'Suggested matches', kind_developer: 'Developer', kind_team: 'Team',
      members_n: '{n} members', required_skills: 'Required skills', not_interested: 'Not Interested',
      by_client: 'by {name}',
      forme_title: 'Recommended projects for me', teamrecs_title: 'Recommended projects for your team',
      admin_title: 'Feedback totals', good_total: 'Good', bad_total: 'Not good', by_reason: 'By reason',
      no_reason: 'No reason given', admin_note: 'Totals only. Comments and authors are never shown.',
      err_comment_len: 'The comment cannot exceed 300 characters',
      err_choose_target: 'Choose a project or at least one skill',
      err_too_many_skills: 'You can choose up to 5 skills',
    },
    ar: {
      signed_in_as: 'تعرض بصفة', lang_switch: 'English',
      tab_team: 'فريقي', tab_teamrecs: 'مشاريع الفريق', tab_forme: 'لي', tab_client: 'اقتراحات المطابقة',
      tab_hidden: 'المطابقات المخفية', tab_admin: 'إجماليات التقييمات',
      loading: 'جارٍ التحميل…', nothing: 'لا يوجد شيء لعرضه حاليًا',
      members: 'الأعضاء', lead_badge: 'قائد الفريق', members_count: '{n} من {max} أعضاء',
      find_missing: 'البحث عن المهارات الناقصة', team_full_reason: 'فريقك مكتمل',
      target: 'الهدف', target_project: 'مشروع', target_skills: 'مهارات',
      choose_project: 'اختر مشروعًا…',
      no_open_projects: 'لا يوجد مشروع مفتوح يقبل فريقك حاليًا. اختر المهارات بدلًا من ذلك.',
      pick_skills: 'اختر من 1 إلى 5 مهارات', skills_selected: 'تم اختيار {n} من 5',
      analyze: 'تحليل', analyzing: 'جارٍ التحليل…',
      summary_covers: 'يغطي فريقك {a} من {b} مهارة',
      covered_skills: 'المهارات المغطاة', missing_skills: 'المهارات الناقصة', by_member: 'بواسطة {name}', none: 'لا شيء',
      all_covered: 'يغطي فريقك جميع المهارات المطلوبة',
      view_recommended: 'عرض المشاريع المقترحة',
      suggestion_note: 'هذه القائمة مجرد اقتراح. الدعوة تعتمد على المطور، ويمكنه رفضها.',
      suggested_devs: 'المطورون المقترحون', covers: 'يغطي', match_score: 'درجة المطابقة',
      years: '{n} سنوات خبرة', avail_Available: 'متاح', avail_Unavailable: 'غير متاح',
      mark_unavailable: 'غير متاح', mark_at_limit: 'وصل للحد الأقصى من المشاريع', mark_verified: 'موثّق',
      view_profile: 'عرض الملف الشخصي', invite: 'دعوة إلى الفريق', invited: 'تمت الدعوة', invite_ok: 'تم إرسال الدعوة',
      empty_candidates: 'لا يوجد مطورون يغطون المهارات الناقصة حاليًا. حاول لاحقًا أو ابحث يدويًا',
      search_devs: 'البحث عن مطورين', search_note: 'البحث عن المطورين ضمن قصة منفصلة (DEVSYNC-US-35).',
      prev: 'السابق', next: 'التالي', page_of: 'صفحة {p} من {n}',
      profile_title: 'الملف الشخصي العام', close: 'إغلاق',
      fb_good: 'مطابقة جيدة', fb_bad: 'مطابقة غير مناسبة', why: 'لماذا؟',
      reason_skills: 'المهارات غير مناسبة', reason_experience: 'مستوى الخبرة غير مناسب',
      reason_not_available: 'غير متاح', reason_budget: 'الميزانية أو السعر غير مناسب',
      reason_not_interested: 'غير مهتم بهذا النوع من العمل', reason_other: 'أخرى',
      comment_label: 'تعليق (اختياري)', send: 'إرسال', skip: 'تخطي', cancel: 'إلغاء',
      thanks_hide: 'شكرًا لتقييمك، سنخفي هذه المطابقة', thanks_good: 'شكرًا لتقييمك',
      undo: 'تراجع',
      hidden_hint: 'المطابقات التي علّمتها بأنها غير مناسبة مخفية من اقتراحاتك أنت فقط.',
      no_hidden: 'لا توجد مطابقات مخفية', show_again: 'إظهار مرة أخرى', for_ctx: 'لـ {ctx}',
      client_pick_project: 'المشروع', client_title: 'المطابقات المقترحة', kind_developer: 'مطور', kind_team: 'فريق',
      members_n: '{n} أعضاء', required_skills: 'المهارات المطلوبة', not_interested: 'غير مهتم',
      by_client: 'من {name}',
      forme_title: 'مشاريع مقترحة لي', teamrecs_title: 'مشاريع مقترحة لفريقك',
      admin_title: 'إجماليات التقييمات', good_total: 'جيدة', bad_total: 'غير مناسبة', by_reason: 'حسب السبب',
      no_reason: 'بدون سبب', admin_note: 'إجماليات فقط. لا تُعرض التعليقات ولا كاتبوها.',
      err_comment_len: 'لا يمكن أن يتجاوز التعليق 300 حرف',
      err_choose_target: 'اختر مشروعًا أو مهارة واحدة على الأقل',
      err_too_many_skills: 'يمكنك اختيار 5 مهارات كحد أقصى',
    },
  };
  const REASONS = ['skills', 'experience', 'not_available', 'budget', 'not_interested', 'other'];

  /* ---------------------------------------------------------------- helpers */
  const LS = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* storage unavailable */ } },
  };
  const state = {
    lang: LS.get('lang') === 'ar' ? 'ar' : 'en', users: [], uid: Number(LS.get('uid')) || null, me: null,
    tab: null, skills: [], team: null, projects: [],
    finder: { open: false, type: 'project', project_id: null, skill_ids: [], error: '', result: null, page: 1, busy: false },
  };
  const $ = (s, r = document) => r.querySelector(s);
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const t = (k, p) => {
    let s = (I18N[state.lang][k] != null ? I18N[state.lang][k] : (I18N.en[k] != null ? I18N.en[k] : k));
    if (p) for (const key in p) s = s.split('{' + key + '}').join(p[key]);
    return s;
  };
  const num = (n) => '<bdi>' + esc(n) + '</bdi>';

  async function api(method, path, body) {
    let res;
    try {
      res = await fetch(path, {
        method, headers: { 'Content-Type': 'application/json', 'X-User-Id': String(state.uid || '') },
        body: body === undefined ? undefined : JSON.stringify(body),
      });
    } catch (e) {
      throw { status: 0, message: { en: 'Something went wrong. Please try again later', ar: 'حدث خطأ ما، يرجى المحاولة لاحقًا' }, code: 'network' };
    }
    if (res.status === 204) return null;
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const e = data.error || {};
      throw { status: res.status, code: e.code, message: e.message || { en: 'Error', ar: 'خطأ' } };
    }
    return data;
  }
  const errText = (e) => (e && e.message && (e.message[state.lang] || e.message.en)) || 'Error';

  function toast(msg, opts = {}) {
    const el = document.createElement('div');
    el.className = 'toast' + (opts.error ? ' err' : '');
    el.setAttribute('role', opts.error ? 'alert' : 'status');
    el.innerHTML = '<span>' + esc(msg) + '</span>';
    let timer;
    const kill = () => { clearInterval(timer); el.remove(); };
    if (opts.undo) {
      let left = 10;
      const sec = document.createElement('span'); sec.className = 'secs'; sec.textContent = left;
      const btn = document.createElement('button'); btn.type = 'button'; btn.textContent = t('undo');
      btn.onclick = async () => { kill(); await opts.undo(); };
      el.append(btn, sec);
      timer = setInterval(() => { left -= 1; sec.textContent = left; if (left <= 0) kill(); }, 1000);
    } else {
      setTimeout(kill, opts.error ? 5000 : 2600);
    }
    $('#toasts').append(el);
  }
  const errToast = (e) => toast(errText(e), { error: true });

  const hue = (id) => (Number(id) * 67) % 360;
  const initials = (n) => String(n || '?').trim().split(/\s+/).slice(0, 2).map((w) => w[0]).join('').toUpperCase();
  const avatar = (u, lg) => u.photo
    ? '<img class="avatar' + (lg ? ' lg' : '') + '" alt="" src="' + esc(u.photo) + '">'
    : '<span class="avatar' + (lg ? ' lg' : '') + '" style="background:hsl(' + hue(u.id) + ' 45% 42%)" aria-hidden="true">' + esc(initials(u.name)) + '</span>';

  const ICON_UP = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 11v9H4v-9h3zm0 0l4-8a2 2 0 0 1 2 2v4h6a2 2 0 0 1 2 2.3l-1.3 7A2 2 0 0 1 17.7 20H7"/></svg>';
  const ICON_DOWN = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M17 13V4h3v9h-3zm0 0l-4 8a2 2 0 0 1-2-2v-4H5a2 2 0 0 1-2-2.3l1.3-7A2 2 0 0 1 6.3 4H17"/></svg>';

  /* ---------------------------------------------------------------- shell */
  function tabsFor(me) {
    const tabs = [];
    if (me.team_ids.length) tabs.push('team');
    if (me.led_team_id) tabs.push('teamrecs');
    if (me.role === 'developer') tabs.push('forme');
    if (me.role === 'client') tabs.push('client');
    if (me.role === 'admin') tabs.push('admin');
    else tabs.push('hidden');
    return tabs;
  }

  function renderShell() {
    document.documentElement.lang = state.lang;
    document.documentElement.dir = state.lang === 'ar' ? 'rtl' : 'ltr';
    $('#whoLabel').textContent = t('signed_in_as');
    $('#langBtn').textContent = t('lang_switch');
    const groups = { client: [], developer: [], admin: [] };
    state.users.forEach((u) => groups[u.role].push(u));
    const label = { client: 'Clients', developer: 'Developers', admin: 'Admin' };
    $('#userSel').innerHTML = Object.keys(groups).map((r) =>
      '<optgroup label="' + label[r] + '">' + groups[r].map((u) =>
        '<option value="' + u.id + '"' + (u.id === state.uid ? ' selected' : '') + '>' + esc(u.name) +
        (u.status !== 'Active' ? ' (' + esc(u.status) + ')' : '') + '</option>').join('') + '</optgroup>').join('');
    $('#tabs').innerHTML = state.me ? tabsFor(state.me).map((k) =>
      '<button class="tab" role="tab" type="button" data-act="tab" data-tab="' + k + '" aria-selected="' + (state.tab === k) + '">' + esc(t('tab_' + k)) + '</button>').join('') : '';
  }

  async function boot() {
    state.users = await api('GET', '/api/users');
    if (!state.users.some((u) => u.id === state.uid)) {
      state.uid = (state.users.find((u) => u.id === 10) || state.users[0]).id;
    }
    state.skills = [];
    await switchUser(state.uid);
  }

  async function switchUser(uid) {
    state.uid = Number(uid); LS.set('uid', state.uid);
    $('#toasts').innerHTML = ''; // a pending "Undo" belongs to the previous user
    state.finder = { open: false, type: 'project', project_id: null, skill_ids: [], error: '', result: null, page: 1, busy: false };
    state.me = await api('GET', '/api/me');
    const tabs = tabsFor(state.me);
    state.tab = tabs[0];
    if (!state.skills.length) state.skills = await api('GET', '/api/skills');
    renderShell();
    await loadTab();
  }

  async function loadTab() {
    renderShell();
    const view = $('#view');
    view.innerHTML = '<div class="spinner">' + esc(t('loading')) + '</div>';
    try {
      const fn = { team: loadTeam, teamrecs: loadTeamRecs, forme: loadForMe, client: loadClient, hidden: loadHidden, admin: loadAdmin }[state.tab];
      await fn();
    } catch (e) {
      view.innerHTML = '<div class="card error" role="alert">' + esc(errText(e)) + '</div>';
    }
  }

  /* ---------------------------------------------------------------- feedback widgets (US-70) */
  function reasonList(ctx) {
    return REASONS.filter((r) => !(r === 'budget' && ctx.item_type === 'developer' && ctx.context_type === 'team'));
  }
  function fbBar(ctx, my, extra) {
    const on = my && my.value === 'good';
    return '<div class="fb" data-ctx="' + esc(JSON.stringify(ctx)) + '" data-fid="' + (my ? my.id : '') + '" data-val="' + (my ? my.value : '') + '">' +
      '<button type="button" class="fb-btn good' + (on ? ' on' : '') + '" data-act="fb-good" aria-pressed="' + (!!on) + '">' + ICON_UP + esc(t('fb_good')) + '</button>' +
      '<button type="button" class="fb-btn bad" data-act="fb-bad">' + ICON_DOWN + esc(t('fb_bad')) + '</button>' +
      (extra || '') + '</div>';
  }
  function setBar(bar, my) {
    bar.dataset.fid = my ? my.id : ''; bar.dataset.val = my ? my.value : '';
    const g = $('.good', bar); g.classList.toggle('on', !!my && my.value === 'good'); g.setAttribute('aria-pressed', String(!!my && my.value === 'good'));
  }
  function fbForm(ctx) {
    return '<form class="fb-form" data-ctx="' + esc(JSON.stringify(ctx)) + '" novalidate>' +
      '<fieldset><legend>' + esc(t('why')) + '</legend><div class="reasons">' +
      reasonList(ctx).map((r) => '<label><input type="radio" name="reason" value="' + r + '"> ' + esc(t('reason_' + r)) + '</label>').join('') +
      '</div></fieldset>' +
      '<div class="small muted">' + esc(t('comment_label')) + '</div>' +
      '<textarea class="field" name="comment" rows="2" aria-label="' + esc(t('comment_label')) + '" data-act-input="count"></textarea>' +
      '<div class="counter"><span class="n">0</span>/300</div><div class="error" hidden></div>' +
      '<div class="row" style="margin-top:8px"><button class="btn small" type="submit" data-act="fb-send">' + esc(t('send')) + '</button>' +
      '<button class="btn small secondary" type="button" data-act="fb-skip">' + esc(t('skip')) + '</button>' +
      '<button class="btn small secondary" type="button" data-act="fb-cancel">' + esc(t('cancel')) + '</button></div></form>';
  }

  async function fbGood(bar) {
    const ctx = JSON.parse(bar.dataset.ctx);
    try {
      if (bar.dataset.val === 'good') {
        await api('DELETE', '/api/feedback/' + bar.dataset.fid); setBar(bar, null);
      } else {
        const r = await api('PUT', '/api/feedback', Object.assign({}, ctx, { value: 'good' }));
        setBar(bar, { id: r.id, value: 'good' }); toast(t('thanks_good'));
      }
    } catch (e) { errToast(e); }
  }

  async function submitBad(itemEl, ctx, reason, comment) {
    const body = Object.assign({}, ctx, { value: 'bad' });
    if (reason) body.reason = reason;
    if (comment && comment.trim()) body.comment = comment;
    const r = await api('PUT', '/api/feedback', body);
    const list = itemEl.parentElement;
    itemEl.classList.add('removing');
    setTimeout(() => { itemEl.remove(); if (list && !$('.item', list)) refreshEmpty(list); }, 300);
    toast(t('thanks_hide'), { undo: async () => {
      try { await api('POST', '/api/feedback/' + r.id + '/undo'); await refreshCurrent(); } catch (e) { errToast(e); }
    } });
  }
  function refreshEmpty(list) {
    if (!$('.empty', list)) list.insertAdjacentHTML('beforeend', '<div class="card empty">' + esc(t('nothing')) + '</div>');
  }
  async function refreshCurrent() {
    if (state.tab === 'team' && state.finder.result) await runAnalysis(state.finder.page, true);
    else await loadTab();
  }

  /* ---------------------------------------------------------------- US-69: team page */
  async function loadTeam() {
    const tid = state.me.led_team_id || state.me.team_ids[0];
    state.team = await api('GET', '/api/teams/' + tid);
    if (state.team.show_find_missing) {
      state.projects = await api('GET', '/api/teams/' + tid + '/projects').catch(() => []);
      if (!state.projects.length) state.finder.type = 'skills';
    }
    $('#view').innerHTML = '<div id="teamCard"></div><div id="finder"></div><div id="results"></div>';
    drawTeamCard(); drawFinder(); drawResults();
  }

  function drawTeamCard() {
    const tm = state.team;
    $('#teamCard').innerHTML =
      '<section class="card"><div class="row between"><div><h1 style="margin:0">' + esc(tm.name) + '</h1>' +
      '<div class="muted small">' + t('members_count', { n: num(tm.member_count), max: num(tm.max_members) }) + '</div></div>' +
      (tm.show_find_missing ? '<div class="row">' +
        (tm.find_missing_disabled ? '<span class="muted small">' + esc(t('team_full_reason')) + '</span>' : '') +
        '<button class="btn" type="button" data-act="find-open"' + (tm.find_missing_disabled ? ' disabled aria-disabled="true"' : '') + '>' + esc(t('find_missing')) + '</button></div>' : '') +
      '</div><h2 style="margin-top:16px">' + esc(t('members')) + '</h2><div class="members">' +
      tm.members.map((m) => '<div class="member">' + avatar(m) + '<div><div><b>' + esc(m.name) + '</b>' +
        (m.is_lead ? ' <span class="chip brand">' + esc(t('lead_badge')) + '</span>' : '') + '</div>' +
        '<div class="chips" style="margin-top:4px">' + m.skills.map((s) => '<span class="chip">' + esc(s) + '</span>').join('') + '</div></div></div>').join('') +
      '</div></section>';
  }

  function drawFinder() {
    const f = state.finder, box = $('#finder');
    if (!f.open) { box.innerHTML = ''; return; }
    const noProjects = !state.projects.length;
    const skillCount = f.skill_ids.length;
    box.innerHTML =
      '<section class="card stack"><h2 style="margin:0">' + esc(t('target')) + '</h2>' +
      '<div class="seg" role="radiogroup" aria-label="' + esc(t('target')) + '">' +
      (noProjects ? '' : '<label><input type="radio" name="ttype" value="project" ' + (f.type === 'project' ? 'checked' : '') + '>' + esc(t('target_project')) + '</label>') +
      '<label><input type="radio" name="ttype" value="skills" ' + (f.type === 'skills' ? 'checked' : '') + '>' + esc(t('target_skills')) + '</label></div>' +
      (noProjects ? '<div class="note">' + esc(t('no_open_projects')) + '</div>' : '') +
      (f.type === 'project' && !noProjects
        ? '<select id="projSel" class="field" aria-label="' + esc(t('target_project')) + '"><option value="">' + esc(t('choose_project')) + '</option>' +
          state.projects.map((p) => '<option value="' + p.id + '"' + (f.project_id === p.id ? ' selected' : '') + '>' + esc(p.title) + '</option>').join('') + '</select>'
        : '') +
      (f.type === 'skills'
        ? '<div><div class="muted small" style="margin-bottom:6px">' + esc(t('pick_skills')) + ' · ' + t('skills_selected', { n: num(skillCount) }) + '</div><div class="chips">' +
          state.skills.map((s) => '<button type="button" class="chip" data-act="skill" data-id="' + s.id + '" aria-pressed="' + f.skill_ids.includes(s.id) + '">' + esc(s.name) + '</button>').join('') + '</div></div>'
        : '') +
      '<div class="error" id="finderError" role="alert"' + (f.error ? '' : ' hidden') + '>' + esc(f.error) + '</div>' +
      '<div><button class="btn" type="button" data-act="analyze"' + (f.busy ? ' disabled' : '') + '>' + esc(f.busy ? t('analyzing') : t('analyze')) + '</button></div></section>';
  }

  function targetFromForm() {
    const f = state.finder;
    if (f.type === 'project') return f.project_id ? { type: 'project', project_id: f.project_id } : null;
    return f.skill_ids.length ? { type: 'skills', skill_ids: f.skill_ids.slice() } : null;
  }

  async function runAnalysis(page, silent) {
    const f = state.finder, target = f.result ? f.result._target : targetFromForm();
    if (!target) { f.error = t('err_choose_target'); drawFinder(); return; }
    f.error = ''; f.busy = !silent; if (!silent) drawFinder();
    try {
      const r = await api('POST', '/api/teams/' + state.team.id + '/analysis', { target, page });
      r._target = target; f.result = r; f.page = r.page;
    } catch (e) {
      f.result = null; f.error = errText(e);
    }
    f.busy = false; drawFinder(); drawResults();
  }

  function chip(cls, text) { return '<span class="chip ' + cls + '">' + esc(text) + '</span>'; }

  function drawResults() {
    const box = $('#results'), r = state.finder.result;
    if (!r || !state.finder.open) { box.innerHTML = ''; return; }
    const ctxBase = { item_type: 'developer', context_type: 'team', context_id: state.team.id };
    let html = '<section class="card stack"><div class="summary">' + t('summary_covers', { a: num(r.summary.covered), b: num(r.summary.total) }) + '</div>' +
      '<div class="cols"><div><h2>' + esc(t('covered_skills')) + '</h2>' +
      (r.covered.length ? r.covered.map((c) => '<div class="cov-line">' + chip('ok', c.skill) + '<span class="muted small">' +
        esc(t('by_member', { name: c.members.map((m) => m.name).join(', ') })) + '</span></div>').join('') : '<span class="muted">' + esc(t('none')) + '</span>') +
      '</div><div><h2>' + esc(t('missing_skills')) + '</h2><div class="chips">' +
      (r.missing.length ? r.missing.map((m) => chip('miss', m.skill)).join('') : '<span class="muted">' + esc(t('none')) + '</span>') + '</div></div></div>';
    if (r.all_covered) {
      html += '<div class="callout">' + esc(t('all_covered')) + '</div><div><button class="btn secondary" type="button" data-act="goto-recs">' + esc(t('view_recommended')) + '</button></div></section>';
      box.innerHTML = html; return;
    }
    html += '<div class="note">' + esc(t('suggestion_note')) + '</div></section>';
    if (!r.candidates.length) {
      html += '<section class="card empty"><p>' + esc(t('empty_candidates')) + '</p><button class="btn" type="button" data-act="search-devs">' + esc(t('search_devs')) + '</button></section>';
      box.innerHTML = html; return;
    }
    html += '<h2>' + esc(t('suggested_devs')) + '</h2><div id="cands">' + r.candidates.map((c) => candidateCard(c, ctxBase)).join('') + '</div>';
    if (r.total_pages > 1) {
      html += '<div class="pager"><button class="btn secondary small" type="button" data-act="page" data-p="' + (r.page - 1) + '"' + (r.page <= 1 ? ' disabled' : '') + '>' + esc(t('prev')) + '</button>' +
        '<span class="muted">' + t('page_of', { p: num(r.page), n: num(r.total_pages) }) + '</span>' +
        '<button class="btn secondary small" type="button" data-act="page" data-p="' + (r.page + 1) + '"' + (r.page >= r.total_pages ? ' disabled' : '') + '>' + esc(t('next')) + '</button></div>';
    }
    box.innerHTML = html;
  }

  function candidateCard(c, ctxBase) {
    const marks = [];
    if (c.marks.verified) marks.push(chip('ok', t('mark_verified')));
    if (c.marks.unavailable) marks.push(chip('warn', t('mark_unavailable')));
    if (c.marks.at_limit) marks.push(chip('warn', t('mark_at_limit')));
    const ctx = Object.assign({}, ctxBase, { item_id: c.id });
    return '<article class="card item" data-dev="' + c.id + '"><div class="item-head">' + avatar(c, true) +
      '<div class="item-main"><div class="item-title">' + esc(c.name) + '</div><div class="muted">' + esc(c.headline) + '</div>' +
      '<div class="small muted" style="margin:6px 0 4px">' + esc(t('covers')) + '</div><div class="chips">' + c.covered_skills.map((s) => chip('ok', s)).join('') + '</div>' +
      '<div class="chips" style="margin-top:8px">' + chip('', t('avail_' + c.availability)) + chip('', t('years', { n: c.years_experience })) + marks.join('') + '</div></div>' +
      '<div class="score"><div class="muted small">' + esc(t('match_score')) + '</div><b>' + num(c.score) + '</b><span class="bar"><i style="width:' + c.score + '%"></i></span></div></div>' +
      '<div class="item-actions">' +
      '<button class="btn secondary small" type="button" data-act="profile" data-id="' + c.id + '">' + esc(t('view_profile')) + '</button>' +
      '<button class="btn small" type="button" data-act="invite" data-id="' + c.id + '">' + esc(t('invite')) + '</button>' +
      '<span class="grow"></span>' + fbBar(ctx, c.my_feedback) + '</div></article>';
  }

  async function openProfile(id) {
    try {
      const p = await api('GET', '/api/developers/' + id);
      api('POST', '/api/events', { type: 'opened', item_type: 'developer', item_id: id, context_type: 'team', context_id: state.team.id }).catch(() => {});
      const m = $('#modal');
      m.innerHTML = '<div class="card stack" role="dialog" aria-modal="true" aria-label="' + esc(t('profile_title')) + '">' +
        '<div class="row">' + avatar(p, true) + '<div><div class="item-title">' + esc(p.name) + '</div><div class="muted">' + esc(p.headline) + '</div></div></div>' +
        '<div class="chips">' + p.skills.map((s) => chip('', s)).join('') + '</div>' +
        '<div class="chips">' + chip('', t('avail_' + p.availability)) + chip('', t('years', { n: p.years_experience })) + '</div>' +
        '<div><button class="btn secondary" type="button" data-act="close-modal">' + esc(t('close')) + '</button></div></div>';
      m.hidden = false; $('.btn', m).focus();
    } catch (e) { errToast(e); }
  }

  async function invite(btn) {
    try {
      await api('POST', '/api/teams/' + state.team.id + '/invitations', { developer_id: Number(btn.dataset.id), source: 'missing_member' });
      btn.disabled = true; btn.textContent = t('invited'); toast(t('invite_ok'));
    } catch (e) {
      if (e.code === 'already_invited') { btn.disabled = true; btn.textContent = t('invited'); }
      errToast(e);
    }
  }

  /* ---------------------------------------------------------------- US-68 / US-66 stand-ins */
  function projectCard(p, ctx, withNotInterested) {
    const c = Object.assign({}, ctx, { item_type: 'project', item_id: p.id });
    return '<article class="card item"><div class="item-head"><div class="item-main"><div class="item-title">' + esc(p.title) + '</div>' +
      '<div class="muted small">' + esc(t('by_client', { name: p.client_name })) + '</div>' +
      '<div class="small muted" style="margin:6px 0 4px">' + esc(t('required_skills')) + '</div>' +
      '<div class="chips">' + p.skills.map((s) => chip(s.matched ? 'ok' : '', s.name)).join('') + '</div></div>' +
      '<div class="score"><div class="muted small">' + esc(t('match_score')) + '</div><b>' + num(p.score) + '</b><span class="bar"><i style="width:' + p.score + '%"></i></span></div></div>' +
      '<div class="item-actions"><span class="grow"></span>' +
      fbBar(c, p.my_feedback, withNotInterested ? '<button type="button" class="fb-btn bad" data-act="not-interested">' + esc(t('not_interested')) + '</button>' : '') +
      '</div></article>';
  }
  function listOrEmpty(items, render) { return items.length ? items.map(render).join('') : '<div class="card empty">' + esc(t('nothing')) + '</div>'; }

  async function loadForMe() {
    const r = await api('GET', '/api/recommendations/projects');
    const ctx = { context_type: 'self', context_id: 0 };
    $('#view').innerHTML = '<h1>' + esc(t('forme_title')) + '</h1><div id="list">' + listOrEmpty(r.items, (p) => projectCard(p, ctx, true)) + '</div>';
  }
  async function loadTeamRecs() {
    const tid = state.me.led_team_id;
    const r = await api('GET', '/api/recommendations/projects?team_id=' + tid);
    const ctx = { context_type: 'team', context_id: tid };
    $('#view').innerHTML = '<h1>' + esc(t('teamrecs_title')) + '</h1><div id="list">' + listOrEmpty(r.items, (p) => projectCard(p, ctx, false)) + '</div>';
  }
  async function loadClient() {
    const projects = await api('GET', '/api/client/projects');
    if (!state.clientProject || !projects.some((p) => p.id === state.clientProject)) state.clientProject = projects.length ? projects[0].id : null;
    const view = $('#view');
    view.innerHTML = '<h1>' + esc(t('client_title')) + '</h1><label class="row" style="margin-bottom:14px"><span class="muted">' + esc(t('client_pick_project')) + '</span>' +
      '<select id="clientProj" class="field" style="max-width:340px">' + projects.map((p) => '<option value="' + p.id + '"' + (p.id === state.clientProject ? ' selected' : '') + '>' + esc(p.title) + (p.status !== 'Open' ? ' (' + esc(p.status) + ')' : '') + '</option>').join('') + '</select></label><div id="list"></div>';
    await drawClientList();
  }
  async function drawClientList() {
    if (!state.clientProject) { $('#list').innerHTML = '<div class="card empty">' + esc(t('nothing')) + '</div>'; return; }
    const r = await api('GET', '/api/projects/' + state.clientProject + '/suggestions');
    $('#list').innerHTML = listOrEmpty(r.items, (it) => {
      const ctx = { item_type: it.kind, item_id: it.id, context_type: 'project', context_id: state.clientProject };
      if (it.kind === 'developer') return candidateCardClient(it, ctx);
      return '<article class="card item"><div class="item-head"><div class="item-main"><div class="item-title">' + esc(it.name) + ' ' + chip('brand', t('kind_team')) + '</div>' +
        '<div class="muted small">' + esc(t('members_n', { n: it.member_count })) + '</div><div class="chips" style="margin-top:8px">' + it.covered_skills.map((s) => chip('ok', s)).join('') + '</div></div>' +
        '<div class="score"><div class="muted small">' + esc(t('match_score')) + '</div><b>' + num(it.score) + '</b><span class="bar"><i style="width:' + it.score + '%"></i></span></div></div>' +
        '<div class="item-actions"><span class="grow"></span>' + fbBar(ctx, it.my_feedback) + '</div></article>';
    });
  }
  function candidateCardClient(c, ctx) {
    const marks = [];
    if (c.marks.verified) marks.push(chip('ok', t('mark_verified')));
    if (c.marks.unavailable) marks.push(chip('warn', t('mark_unavailable')));
    if (c.marks.at_limit) marks.push(chip('warn', t('mark_at_limit')));
    return '<article class="card item"><div class="item-head">' + avatar(c, true) + '<div class="item-main"><div class="item-title">' + esc(c.name) + ' ' + chip('brand', t('kind_developer')) + '</div>' +
      '<div class="muted">' + esc(c.headline) + '</div><div class="chips" style="margin-top:8px">' + c.covered_skills.map((s) => chip('ok', s)).join('') + marks.join('') + '</div></div>' +
      '<div class="score"><div class="muted small">' + esc(t('match_score')) + '</div><b>' + num(c.score) + '</b><span class="bar"><i style="width:' + c.score + '%"></i></span></div></div>' +
      '<div class="item-actions"><span class="grow"></span>' + fbBar(ctx, c.my_feedback) + '</div></article>';
  }

  /* ---------------------------------------------------------------- hidden matches (US-70) + admin */
  async function loadHidden() {
    const rows = await api('GET', '/api/feedback/hidden');
    $('#view').innerHTML = '<h1>' + esc(t('tab_hidden')) + '</h1><p class="muted">' + esc(t('hidden_hint')) + '</p>' +
      (rows.length ? rows.map((r) => '<div class="card row between item"><div><div class="item-title">' + esc(r.item_name) + '</div>' +
        '<div class="muted small">' + [
          r.item_type === 'project' ? '' : t('kind_' + r.item_type),
          r.context_name ? t('for_ctx', { ctx: r.context_name }) : '',
          r.reason ? t('reason_' + r.reason) : '',
        ].filter(Boolean).map(esc).join(' · ') + '</div></div>' +
        '<button class="btn secondary small" type="button" data-act="show-again" data-id="' + r.id + '">' + esc(t('show_again')) + '</button></div>').join('')
        : '<div class="card empty">' + esc(t('no_hidden')) + '</div>');
  }
  async function loadAdmin() {
    const d = await api('GET', '/api/admin/feedback-totals');
    $('#view').innerHTML = '<h1>' + esc(t('admin_title')) + '</h1><p class="muted">' + esc(t('admin_note')) + '</p>' +
      '<div class="card cols"><div><div class="muted">' + esc(t('good_total')) + '</div><div class="summary">' + num(d.by_value.good) + '</div></div>' +
      '<div><div class="muted">' + esc(t('bad_total')) + '</div><div class="summary">' + num(d.by_value.bad) + '</div></div></div>' +
      '<div class="card"><h2>' + esc(t('by_reason')) + '</h2>' + Object.keys(d.by_reason).map((k) =>
        '<div class="row between"><span>' + esc(k === 'none' ? t('no_reason') : t('reason_' + k)) + '</span><b>' + num(d.by_reason[k]) + '</b></div>').join('') + '</div>';
  }

  /* ---------------------------------------------------------------- events */
  document.addEventListener('click', async (ev) => {
    const el = ev.target.closest('[data-act]');
    if (!el) { if (ev.target.id === 'modal') closeModal(); return; }
    const act = el.dataset.act;
    switch (act) {
      case 'tab': state.tab = el.dataset.tab; await loadTab(); break;
      case 'lang': state.lang = state.lang === 'ar' ? 'en' : 'ar'; LS.set('lang', state.lang); $('#toasts').innerHTML = ''; renderShell(); await loadTab(); break;
      case 'find-open': state.finder.open = true; drawFinder(); drawResults(); $('#finder').scrollIntoView({ block: 'nearest', behavior: 'smooth' }); break;
      case 'skill': {
        const id = Number(el.dataset.id), f = state.finder, i = f.skill_ids.indexOf(id);
        if (i >= 0) { f.skill_ids.splice(i, 1); f.error = ''; }
        else if (f.skill_ids.length >= 5) { f.error = t('err_too_many_skills'); }
        else { f.skill_ids.push(id); f.error = ''; }
        drawFinder(); break;
      }
      case 'analyze': { state.finder.result = null; await runAnalysis(1); break; }
      case 'page': await runAnalysis(Number(el.dataset.p), true); break;
      case 'profile': await openProfile(Number(el.dataset.id)); break;
      case 'invite': await invite(el); break;
      case 'close-modal': closeModal(); break;
      case 'goto-recs': state.tab = 'teamrecs'; await loadTab(); break;
      case 'search-devs': toast(t('search_note')); break;
      case 'fb-good': await fbGood(el.closest('.fb')); break;
      case 'fb-bad': {
        const bar = el.closest('.fb'), host = bar.closest('.item');
        if (!$('.fb-form', host)) { $('.item-actions', host).insertAdjacentHTML('beforeend', fbForm(JSON.parse(bar.dataset.ctx))); $('.fb-form input', host).focus(); }
        break;
      }
      case 'not-interested': {
        const bar = el.closest('.fb'), host = bar.closest('.item');
        try { await submitBad(host, JSON.parse(bar.dataset.ctx), 'not_interested', ''); } catch (e) { errToast(e); }
        break;
      }
      case 'fb-cancel': el.closest('.fb-form').remove(); break;
      case 'fb-skip': case 'fb-send': {
        ev.preventDefault();
        const form = el.closest('.fb-form'), host = form.closest('.item');
        const reason = act === 'fb-skip' ? '' : ((form.querySelector('input[name=reason]:checked') || {}).value || '');
        const comment = act === 'fb-skip' ? '' : form.comment.value;
        if (comment.trim().length > 300) { const er = $('.error', form); er.textContent = t('err_comment_len'); er.hidden = false; break; }
        try { await submitBad(host, JSON.parse(form.dataset.ctx), reason, comment); } catch (e) { const er = $('.error', form); er.textContent = errText(e); er.hidden = false; }
        break;
      }
      case 'show-again':
        try { await api('DELETE', '/api/feedback/' + el.dataset.id); await loadTab(); } catch (e) { errToast(e); }
        break;
    }
  });
  document.addEventListener('submit', (e) => { if (e.target.closest('.fb-form')) { e.preventDefault(); $('[data-act=fb-send]', e.target).click(); } });
  document.addEventListener('input', (e) => {
    if (e.target.matches('[data-act-input=count]')) {
      const form = e.target.closest('.fb-form'), n = e.target.value.trim().length, c = $('.counter', form);
      $('.n', c).textContent = n; c.classList.toggle('over', n > 300);
    }
  });
  document.addEventListener('change', async (e) => {
    const el = e.target;
    if (el.id === 'userSel') { try { await switchUser(el.value); } catch (er) { errToast(er); } }
    else if (el.name === 'ttype') { state.finder.type = el.value; state.finder.error = ''; drawFinder(); }
    else if (el.id === 'projSel') { state.finder.project_id = el.value ? Number(el.value) : null; state.finder.error = ''; }
    else if (el.id === 'clientProj') { state.clientProject = Number(el.value); await drawClientList(); }
  });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeModal(); });
  function closeModal() { const m = $('#modal'); m.hidden = true; m.innerHTML = ''; }

  boot().catch((e) => { $('#view').innerHTML = '<div class="card error">' + esc(errText(e)) + '</div>'; });
})();

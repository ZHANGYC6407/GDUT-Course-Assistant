'use strict';
const $ = (s) => document.querySelector(s);
const icon = (name) => `<svg aria-hidden="true"><use href="/img/icons.svg#${name}"/></svg>`;
const esc = (val) =>
  String(val ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
const page = $('#page'),
  dialog = $('dialog');
const screens = {
  home: ['概览', 'LayoutGrid'],
  browse: ['课程浏览', 'BookOpen'],
  plan: ['选课清单', 'ListChecks'],
  tasks: ['定时任务', 'CalendarClock'],
};
const states = {
  unknown: '未检查',
  checking: '检查中',
  valid: '检查通过',
  expired: '认证失败',
  verification: '需验证',
  error: '检查异常',
};
const phases = {
  idle: '未启动',
  waiting: '等待预检',
  checking: '预检中',
  ready: '等待开始',
  running: '进行中',
  done: '已结束',
  stopped: '已停止',
  error: '需处理',
};
const formatTime = (stamp) =>
  stamp
    ? new Date(stamp).toLocaleString('zh-CN', {
        hour12: false,
        month: 'numeric',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
      })
    : '—';
const mask = (username) => (username ? '学号 ···· ' + esc(username.slice(-4)) : '未登录');
const action = (act, label, cls = 'secondary', opt = '') =>
  `<button type="button" class="${cls}" data-act="${act}" ${opt}>${label}</button>`;
const more = (act, label) => action(act, label + icon('ChevronRight'), 'link');
const tile = (name, color = '') => `<span class="tile ${color}">${icon(name)}</span>`;
const blank = (name, title, desc, button = '') =>
  `<div class="empty"><div class="badge-icon">${icon(name)}</div><h3>${title}</h3><small>${desc}</small>${button}</div>`;
const repo = 'https://github.com/ZHANGYC6407/GDUT-Course-Assistant';
let screen = 'home',
  user = '',
  accounts = [],
  tasks = [],
  results = [],
  currentPage = 0,
  keyword = '',
  hasMore = false,
  timer,
  loading = false,
  pollBusy = false,
  revision = 0;
let plans = new Map();
const plan = () => plans.get(user) || [];
const session = () => accounts.find((a) => a.username === user)?.session;
const myTasks = () => tasks.filter((t) => t.value.username === user);
const query = () => 'username=' + encodeURIComponent(user);
const modal = (title, body) => {
  $('#modalContent').innerHTML =
    `<div class="title"><h2 id="modalTitle">${title}</h2>${action('close', icon('X'), 'tool', 'aria-label="关闭"')}</div><div class="stack">${body}<div id="alert" role="alert" class="warning" hidden></div></div>`;
  if (!dialog.open) dialog.showModal();
};
const toast = (text) => {
  if (dialog.open) {
    $('#alert').hidden = false;
    $('#alert').textContent = text;
    return;
  }
  clearTimeout(timer);
  $('#toast').textContent = text;
  $('#toast').hidden = false;
  timer = setTimeout(() => ($('#toast').hidden = true), 3800);
};
function showError(e) {
  toast(e.message || '操作未能完成');
  if (dialog.open && e.message?.includes('人工验证')) {
    $('#alert').append('。浏览器与助手的会话独立，若仍提示验证，请改用学校网页办理。');
  }
}
async function api(path, method = 'GET', data) {
  let response;
  try {
    response = await fetch('/api' + path, {
      method,
      headers: { 'X-Course-Client': 'local', 'Content-Type': 'application/json' },
      body: data === undefined ? undefined : JSON.stringify(data),
      cache: 'no-store',
    });
  } catch {
    $('#offline').hidden = false;
    throw Error('无法连接本机助手，请检查程序是否仍在运行');
  }
  $('#offline').hidden = true;
  const body = await response.json().catch(() => ({}));
  if (!response.ok || body.error || !Object.hasOwn(body, 'data'))
    throw Error(body.message || '服务暂时不可用，请稍后重试');
  return body.data;
}
function setTheme(dark) {
  document.documentElement.classList.toggle('dark', dark);
  $('[data-act=theme]').innerHTML = icon(dark ? 'Sun' : 'Moon');
}
const theme = localStorage.getItem('theme');
setTheme(theme ? theme === 'dark' : matchMedia('(prefers-color-scheme:dark)').matches);
document.querySelectorAll('[data-icon]').forEach((i) => (i.outerHTML = icon(i.dataset.icon)));
function shell() {
  const count = plan().length;
  $('nav').innerHTML = Object.entries(screens)
    .map(([k, [name, glyph]]) =>
      action(
        k,
        icon(glyph) + name + (k === 'plan' && count ? `<em>${count}</em>` : ''),
        screen === k ? 'selected' : '',
        screen === k ? 'aria-current="page"' : '',
      ),
    )
    .join('');
  $('h1').textContent = screens[screen][0];
  $('#today').textContent = new Date().toLocaleDateString('zh-CN', {
    month: 'long',
    day: 'numeric',
    weekday: 'long',
  });
  $('#account').innerHTML =
    `<span class="avatar ${user ? 'active' : ''}">${icon('UserRound')}</span><div><strong>${mask(user)}</strong><small>${user ? '管理账号' : '连接教务系统'}</small></div>${icon('ChevronRight')}`;
}
function resetSearch() {
  currentPage = 0;
  results = [];
  keyword = '';
  hasMore = false;
  loading = false;
  revision++;
}
async function refresh() {
  const list = await api('/account/');
  accounts = list;
  if (!list.some((a) => a.username === user)) {
    user = list[0]?.username || '';
    resetSearch();
  }
  const next = await api('/grabber/');
  await Promise.all(
    next
      .filter((t) => t.value.username === user)
      .map(async (t) => (t.progress = await api('/grabber/' + t.key + '/progress'))),
  );
  tasks = next;
}
function go(where) {
  screen = where;
  dialog.close();
  render();
  window.scrollTo(0, 0);
  if (screen === 'browse' && user && !currentPage && !loading) lookup(1, '').catch(showError);
}
function statusPanel() {
  const s = session(),
    state = s?.state;
  const tone =
    state === 'valid' ? 'good' : state && !['checking', 'unknown'].includes(state) ? 'bad' : '';
  return `<div class="card"><div class="title"><h2>会话状态</h2>${more('session', '详情')}</div>
    <div class="item">${tile('ShieldCheck', 'mint')}教务登录<span class="pill ${tone}">${states[state] || '未登录'}</span></div>
    <div class="item">${tile('RefreshCw')}自动续期<span>${user ? '按需启用' : '登录后启用'}</span></div>
    <div class="item">${tile('Clock3', 'violet')}上次检查<span>${formatTime(s?.checked_at)}</span></div>
    ${tone === 'bad' ? `<p class="bad">${esc(s.message)}</p>` : ''}</div>`;
}
function showSession() {
  const s = session();
  modal(
    '会话详情',
    `<div><div class="item">登录状态<span>${esc(s?.message || '未登录')}</span></div>
    <div class="item">最近检查<span>${formatTime(s?.checked_at)}</span></div>
    <div class="item">最近重新认证<span>${formatTime(s?.renewed_at)}</span></div>
    <div class="item">重新认证次数<span>${s?.renewals || 0} 次</span></div></div>
    <p class="instructions">检查时只读取一条课程记录。若 JSESSIONID 过期，助手会尝试一次统一认证。出现验证码时需手动处理。这里显示上次检查的结果。</p>
    ${user ? action('check', icon('RefreshCw') + '立即检查', 'primary') : action('login', '登录教务系统', 'primary')}`,
  );
}
function overview() {
  const h = new Date().getHours(),
    greet = h < 5 ? '夜深了' : h < 11 ? '早上好' : h < 14 ? '中午好' : h < 18 ? '下午好' : '晚上好';
  const first = myTasks().find((t) => t.progress?.status) || myTasks()[0];
  const count = plan().length;
  return `<div class="stack">
    <section class="hero"><h2>${greet}，同学</h2><p>${user ? '查看课程，安排你的选课计划。' : '登录教务系统，开始规划你的课程。'}</p>
    ${action(user ? 'browse' : 'login', (user ? '浏览课程' : '登录教务系统') + icon('ArrowRight'), 'primary')}</section>
    <div class="grid"><div class="card"><div class="title"><h2>选课清单<span>${count} 门</span></h2>${more('plan', '查看全部')}</div>
    ${
      count
        ? plan()
            .slice(0, 2)
            .map((c) => courseRow(c, 'preview'))
            .join('')
        : blank('BookMarked', '清单还是空的', '浏览课程后，点加号加入清单')
    }</div>
    ${statusPanel()}</div>
    <div class="card"><div class="title"><h2>定时任务</h2>${more('tasks', '管理任务')}</div>
    ${first ? taskCard(first, true) : `<div class="timeline"><div class="badge-icon">${icon('CalendarClock')}</div><div><h3>还没有定时任务</h3><small>在清单中设置开始时间，助手会提前 5 分钟检查登录状态。</small></div></div>`}</div>
  </div>`;
}
function courseRow(c, mode, i) {
  const chosen = plan().some((a) => a.id === c.id);
  const n = Math.max(0, c.limit - c.chosen);
  const mini = (act, name, title, disabled = false) =>
    action(
      act,
      icon(name),
      '',
      `title="${title}" aria-label="${title}" data-id="${c.id}" ${disabled ? 'disabled' : ''}`,
    );
  return `<div class="entry">
    <button data-act="details" data-id="${c.id}" class="summary">${tile('BookOpen', ['', 'mint', 'violet', 'orange'][Math.abs(c.id) % 4])}
    <span class="desc"><strong>${esc(c.name)}</strong><small>${esc(c.teacher || '待定')} · ${esc(c.category || '课程')} · ${c.id}</small></span></button>
    ${
      mode === 'plan'
        ? `<div class="mini">${mini('up', 'ArrowUp', '上移', i === 0)}${mini('down', 'ArrowDown', '下移', i === plan().length - 1)}${mini('remove', 'Trash2', '移出清单')}</div>`
        : `<small class="${n ? 'good' : ''}">${n ? '余 ' + n + ' 名' : '已满'}</small>${mode === 'browse' ? action('toggle', icon(chosen ? 'Check' : 'Plus') + (chosen ? '已加入' : '加入'), 'secondary', `data-id="${c.id}" aria-pressed="${chosen}"`) : ''}`
    }
    </div>`;
}
function browse() {
  return `<div class="card"><form id="lookup" class="row"><label class="search">${icon('Search')}<input name="keyword" type="search" aria-label="搜索课程名称" value="${esc(keyword)}" placeholder="搜索课程名称" maxlength="60"></label><button class="primary" ${loading ? 'disabled' : ''}>查询</button></form>
  <div class="row"><small>点击课程名称查看上课安排</small>${more('plan', '清单 · ' + plan().length)}</div>
  ${results.map((c) => courseRow(c, 'browse')).join('')}
  ${loading ? blank('RefreshCw', '正在获取课程', '正在检查登录状态并读取教务数据') : !currentPage ? blank('Search', '暂未加载课程', '请点击查询重试') : !results.length ? blank('Search', '没有匹配的课程', '试试其他名称，或确认选课批次已开放') : ''}
  ${hasMore && !loading ? action('more', '加载更多', 'secondary') : ''}</div>`;
}
async function lookup(number, key) {
  if (loading) return;
  const token = ++revision;
  keyword = key;
  loading = true;
  if (number === 1) {
    results = [];
    currentPage = 0;
    hasMore = false;
  }
  render();
  try {
    const rows = await api(
      `/eas/courses?${query()}&page=${number}&count=20&keyword=${encodeURIComponent(key)}`,
    );
    if (token !== revision) return;
    results.push(...rows);
    currentPage = number;
    hasMore = rows.length === 20;
  } finally {
    if (token === revision) {
      loading = false;
      render();
    }
  }
}
function planner() {
  const list = plan();
  if (!list.length)
    return `<div class="card">${blank('ListChecks', '选课清单为空', '将想选的课程加入清单后再设置时间。', action('browse', '浏览课程', 'primary'))}</div>`;
  return `<div class="stack"><div class="card">
    <div class="title"><h2>待选课程<span>${list.length} 门</span></h2>${more('browse', '继续添加')}</div>
    ${list.map((c, i) => courseRow(c, 'plan', i)).join('')}
    </div><div class="card"><div class="title"><h2>任务设置</h2></div>
    <p>按清单顺序执行，可在创建时设置定时启动或手动启动。</p>
    <div class="actions">${action('schedule', icon('CalendarClock') + '创建任务', 'primary')}</div>
    </div></div>`;
}
function schedule(existing) {
  const cfg = existing?.value.config;
  const d = cfg?.start_at ? new Date(cfg.start_at) : new Date(Date.now() + 600000);
  d.setMilliseconds(0);
  if (!cfg?.start_at) d.setSeconds(0);
  const time = new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 19);
  const interval = Number(cfg?.delay?.match?.(/^PT([\d.]+)S$/)?.[1]) || 3;
  modal(
    existing ? '修改任务' : '创建任务',
    `<form id="schedule" class="stack" data-id="${existing?.key ?? ''}">
    <p>${mask(user)} · ${(existing?.value.courses || plan()).length} 门课程</p>
    <label>启动方式<select name="mode"><option value="timed">定时启动</option><option value="manual" ${cfg && !cfg.start_at ? 'selected' : ''}>手动启动</option></select></label>
    <label id="when" ${cfg && !cfg.start_at ? 'hidden' : ''}>开始时间（本机时间）<input name="time" type="datetime-local" value="${time}" step="1"></label>
    <label>课程间隔（秒）<input type="number" name="delay" value="${interval}" min="2" max="600" required></label>
    <label class="formline">未到选课时间时有限重试<input name="retry" type="checkbox" ${cfg?.retry === false ? '' : 'checked'}></label>
    <label class="formline">优先完成前面的课程<input name="priority" type="checkbox" ${cfg?.priority_mode ? 'checked' : ''}></label>
    <p class="instructions">保存后需在任务页确认启动。请保持电脑唤醒，并保持程序运行。${existing ? '修改会重置任务，请先确认此前提交的结果。' : ''}</p>
    <button class="primary">保存任务</button></form>`,
  );
  $('[name=mode]').onchange = (e) => ($('#when').hidden = e.target.value === 'manual');
}
function taskCard(t, preview = false) {
  const { key, value: v, progress: p } = t;
  if (!p) return '';
  const btn = (a, label, style = 'secondary') => action(a, label, style, `data-id="${key}"`);
  const start = v.config.start_at ? formatTime(v.config.start_at) : '手动启动';
  const content = `<div class="title"><h3>${icon('CalendarClock')} ${start}</h3><span class="tag ${p.phase === 'error' ? 'bad' : p.status ? 'good' : ''}">${phases[p.phase]}</span></div>
    <p>${esc(p.message)} · 共 ${p.total} 门</p>
    ${preview ? '' : v.courses.map((c) => `<div class="item"><strong>${esc(c.name)}</strong><small>${esc(p.results[c.id] || '待处理')}</small></div>`).join('')}
    ${preview ? '' : `<div class="actions">${p.status ? btn('stop', icon('Square') + '停止', 'danger') : btn('delete', '删除', 'danger') + btn('edit', '修改') + (p.phase === 'done' || p.requires_reset ? btn('reset', '重置') : btn('start', icon('Play') + '启动', 'primary'))}</div>`}`;
  return preview ? `<div class="more">${content}</div>` : `<div class="card">${content}</div>`;
}
function taskView() {
  return myTasks().length
    ? `<div class="stack">${myTasks()
        .map((t) => taskCard(t))
        .join('')}<small>请保持电脑唤醒。退出本机程序会清除任务及登录信息。</small></div>`
    : `<div class="card">${blank('CalendarClock', '还没有定时任务', '从选课清单创建任务，保存后再确认启动。', action('plan', '前往清单', 'primary'))}</div>`;
}
function render() {
  shell();
  if (screen !== 'home' && !user)
    page.innerHTML = `<div class="card">${blank('LockKeyhole', '请先登录', '使用广东工业大学统一认证账号连接教务系统。', action('login', '登录教务系统', 'primary'))}</div>`;
  else page.innerHTML = { home: overview, browse, plan: planner, tasks: taskView }[screen]();
}
function showLogin() {
  modal(
    '登录教务系统',
    `<form class="stack" id="login" autocomplete="off">
    <label>学号<input required maxlength="64" name="username" placeholder="请输入学号" autocapitalize="off" spellcheck="false" autofocus></label>
    <label>统一认证密码<input type="password" autocomplete="off" name="password" required maxlength="256" placeholder="请输入密码"></label>
    <p class="instructions">凭据仅保留在本机助手运行期间，用于登录和续期。</p>
    <button class="primary">登录并检查会话</button></form>
    <a href="https://jxfw.gdut.edu.cn/" rel="noopener noreferrer" target="_blank">打开学校教务系统 ↗</a>`,
  );
}
function showAccounts() {
  modal(
    '账号管理',
    `<div>${accounts.map((a, i) => `<div class="item">${action('switch', icon(a.username === user ? 'CircleCheck' : 'UserRound') + mask(a.username), 'link', `data-id="${i}"`)}${action('logout', '移除', 'danger', `data-id="${i}"`)}</div>`).join('') || '<p>尚未登录教务系统</p>'}</div>
    ${action('login', icon('UserRoundPlus') + '添加账号', 'primary')}${more('session', '会话详情')}${more('about', '关于课序')}`,
  );
}
function showAbout() {
  modal(
    '关于课序',
    `<div class="summary"><img width="52" alt="" src="/img/mark.svg"><div><strong>课序 4.0.1</strong><small>GDUT 选课助手 · 独立社区版</small></div></div>
   <p>本版由 <a target="_blank" rel="noopener" href="https://github.com/GDUTMeow/gdut-course-grabber/tree/v3.5.1">GDUTMeow / gdut-course-grabber v3.5.1</a> 修改而来。感谢原作者及所有贡献者。</p>
   <p>加入全新界面、会话自动续期和任务预检。请遵守学校选课规则，最终结果以教务系统为准。</p>
   <a href="${repo}/tree/v4.0.1" target="_blank" rel="noopener">获取本版源代码 · AGPL-3.0 ↗</a>`,
  );
}
let confirmed;
function confirmAction(title, text, button, fn, danger = false) {
  confirmed = fn;
  modal(
    title,
    `<p>${esc(text)}</p><div class="actions">${action('close', '取消')}${action('confirm', button, danger ? 'danger' : 'primary')}</div>`,
  );
}
async function taskOp(id, op) {
  const result = await api('/grabber/' + id + (op ? '/' + op : ''), op ? 'POST' : 'DELETE');
  if (result === false) throw Error('任务无法执行。请检查状态，若提交结果未确认，请先核对课表。');
  dialog.close();
  await refresh();
  render();
}
async function handle(act, id) {
  if (Object.hasOwn(screens, act)) {
    go(act);
    return;
  }
  const t = myTasks().find((t) => t.key === id),
    list = plan(),
    idx = list.findIndex((c) => c.id === id);
  const found = results.find((c) => c.id === id) || list[idx];
  switch (act) {
    case 'close':
      dialog.close();
      break;
    case 'theme':
      setTheme(!document.documentElement.classList.contains('dark'));
      localStorage.setItem(
        'theme',
        document.documentElement.classList.contains('dark') ? 'dark' : 'light',
      );
      break;
    case 'about':
      showAbout();
      break;
    case 'login':
      showLogin();
      break;
    case 'accounts':
      showAccounts();
      break;
    case 'session':
      showSession();
      break;
    case 'check':
      try {
        await api('/account/check?' + query(), 'POST');
      } finally {
        await refresh();
        render();
        if (dialog.open) showSession();
      }
      break;
    case 'logout': {
      const target = accounts[id].username;
      confirmAction(
        '移除账号',
        '将清除这个账号的登录信息和清单。请先移除已有任务。',
        '移除',
        async () => {
          await api('/account/?username=' + encodeURIComponent(target), 'DELETE');
          plans.delete(target);
          dialog.close();
          await refresh();
          go('home');
        },
        true,
      );
      break;
    }
    case 'switch':
      user = accounts[id].username;
      resetSearch();
      dialog.close();
      await refresh();
      go('home');
      break;
    case 'toggle':
      if (idx === -1 && found) {
        list.push(found);
        toast('已加入选课清单');
      } else if (idx >= 0) {
        list.splice(idx, 1);
        toast('已移出选课清单');
      }
      plans.set(user, list);
      render();
      break;
    case 'up':
    case 'down': {
      const k = idx + (act === 'up' ? -1 : 1);
      if (idx >= 0 && list[k]) [list[idx], list[k]] = [list[k], list[idx]];
      render();
      break;
    }
    case 'remove':
      if (idx >= 0) list.splice(idx, 1);
      render();
      break;
    case 'details': {
      if (!found) return;
      modal('课程安排', `<h3>${esc(found.name)}</h3><p>正在获取课程安排…</p>`);
      const target = $('#modalTitle');
      const lessons = await api(`/eas/courses/${id}/lessons?${query()}`);
      if (dialog.open && target === $('#modalTitle'))
        modal(
          '课程安排',
          `<div><h3>${esc(found.name)}</h3><p>${esc(found.teacher)} · 已选 ${found.chosen} / ${found.limit}</p></div>
      <div class="details">${lessons.map((l) => `<div class="entry"><div><strong>第 ${l.week} 周 · ${l.day ? '周' + '日一二三四五六日'[l.day] : '待定'} · ${l.sessions?.length ? '第 ' + esc(l.sessions.join('、')) + ' 节' : '节次待定'}</strong><small>${esc(l.location || '地点待定')} · ${esc(l.teachers.join('、'))}</small></div></div>`).join('') || '<p>暂未公布上课安排</p>'}</div>`,
        );
      break;
    }
    case 'more':
      await lookup(currentPage + 1, keyword);
      break;
    case 'schedule':
      schedule();
      break;
    case 'edit':
      schedule(t);
      break;
    case 'start':
      confirmAction(
        '确认启动任务',
        mask(user) +
          (t.value.config.start_at
            ? ' 将于 ' + formatTime(t.value.config.start_at)
            : ' 将在确认后立即') +
          ' 提交选课申请。课程包括 ' +
          t.value.courses.map((c) => c.name + '（' + c.teacher + '）').join('、') +
          '。请保持本机程序运行。',
        '确认启动',
        () => taskOp(id, 'start'),
      );
      break;
    case 'stop':
      await taskOp(id, 'cancel');
      break;
    case 'delete':
      confirmAction(
        '删除任务',
        '删除本地任务不会退选已经选中的课程。',
        '删除',
        () => taskOp(id, ''),
        true,
      );
      break;
    case 'reset':
      confirmAction('重置任务', '重置会恢复全部待选课程，请先核对教务系统的实际选课结果。', '重置', () =>
        taskOp(id, 'reset'),
      );
      break;
    case 'confirm':
      await confirmed();
      break;
  }
}
async function submit(form) {
  const fd = new FormData(form);
  if (form.id === 'login') {
    const username = fd.get('username').trim();
    if (!username) throw Error('请输入学号');
    form.elements.password.value = '';
    await api('/account/', 'POST', { username, password: fd.get('password') });
    user = username;
    resetSearch();
    dialog.close();
    await refresh();
    go('home');
    toast('登录成功，已检查教务会话');
  } else if (form.id === 'lookup') {
    await lookup(1, fd.get('keyword').trim());
  } else if (form.id === 'schedule') {
    const id = form.dataset.id,
      editing = id !== '';
    const start = fd.get('mode') === 'timed' ? new Date(fd.get('time')) : null;
    if (start && (!Number.isFinite(+start) || start <= new Date())) throw Error('请选择未来的开始时间');
    const courses = editing ? myTasks().find((t) => t.key === Number(id)).value.courses : plan();
    const config = {
      delay: Number(fd.get('delay')),
      retry: fd.has('retry'),
      priority_mode: fd.has('priority'),
      start_at: start?.toISOString() || null,
    };
    await api('/grabber/' + id, editing ? 'PUT' : 'POST', { username: user, courses, config });
    dialog.close();
    await refresh();
    go('tasks');
    toast('已保存，请确认启动任务');
  }
}
document.addEventListener('submit', async (e) => {
  e.preventDefault();
  const form = e.target,
    btn = form.querySelector('button:not([type=button])');
  if (btn.disabled) return;
  const old = btn.innerHTML;
  btn.disabled = true;
  btn.textContent = '处理中…';
  if (dialog.open) $('#alert').hidden = true;
  try {
    await submit(form);
  } catch (err) {
    showError(err);
  } finally {
    btn.disabled = false;
    btn.innerHTML = old;
  }
});
document.addEventListener('click', async (e) => {
  const b = e.target.closest('button[data-act]');
  if (!b || b.disabled) return;
  b.disabled = true;
  const old = b.innerHTML;
  if (b.dataset.act === 'check') b.textContent = '正在检查…';
  try {
    await handle(b.dataset.act, Number(b.dataset.id));
  } catch (err) {
    showError(err);
  } finally {
    b.disabled = false;
    if (b.dataset.act === 'check') b.innerHTML = old;
  }
});
dialog.addEventListener('close', () => {
  if (!dialog.open) {
    $('#modalContent').replaceChildren();
    confirmed = null;
  }
});
async function poll() {
  if (pollBusy || loading || dialog.open) return;
  pollBusy = true;
  const prev = JSON.stringify([accounts, tasks]);
  try {
    await refresh();
    if (!dialog.open && (prev !== JSON.stringify([accounts, tasks]) || !page.children.length)) {
      if (screen === 'home' || screen === 'tasks' || !user || !page.children.length) render();
      else shell();
    }
  } catch (e) {
    if (!page.children.length) showError(e);
  } finally {
    pollBusy = false;
  }
}
render();
poll();
setInterval(poll, 4500);

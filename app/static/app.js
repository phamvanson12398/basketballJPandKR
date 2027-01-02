const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
let P = null;          // dự án đang mở
let tab = 'script';
let pollTimer = null;
let voiceInfo = {voices: [], design: {}};
let LANGS = [];
// 🎵 TikTok / 📘 Facebook: 2 chế độ làm việc, bấm ở thanh trên cùng. Chủ đề dùng chung; thời lượng, danh sách video, ý tưởng, số liệu tách riêng.
let PF = 'tiktok';
try { const v = localStorage.getItem('shorts_platform'); if (v === 'facebook' || v === 'youtube') PF = v; } catch {}
const isFb = x => ((x && x.platform) || 'tiktok') === 'facebook';
const pfOf = x => ((x && x.platform) || 'tiktok');
const inPf = x => pfOf(x) === PF;
const pk = (k, pf = PF) => k + (pf === 'facebook' ? '_fb' : '');       // khóa ghi nhớ riêng từng chế độ
// các yêu cầu này cần biết đang làm cho nền tảng nào
const PF_API = ['/api/projects', '/api/ideas', '/api/stories', '/api/trending', '/api/calendar/ideas', '/api/articles', '/api/news/make'];

async function api(url, opt = {}) {
  if (opt.json !== undefined) {
    if (PF_API.includes(url)) opt.json = {platform: PF, ...opt.json};
    opt.body = JSON.stringify(opt.json);
    opt.headers = {'Content-Type': 'application/json'};
    delete opt.json;
  }
  const r = await fetch(url, opt);
  const t = await r.text();
  let d; try { d = JSON.parse(t); } catch { d = t; }
  if (!r.ok && String(url).startsWith('/api/') && (r.status === 405 || (r.status === 404 && d.detail === 'Not Found'))) {
    // chức năng mới chưa có trên server → tool vừa cập nhật nhưng cửa sổ run.bat vẫn chạy code cũ
    const m = 'Tool vừa được cập nhật nhưng chương trình đang chạy vẫn là bản cũ.\n→ Tắt cửa sổ đen run.bat rồi mở lại run.bat, sau đó tải lại trang (F5).';
    alert('⚠️ ' + m); throw new Error(m);
  }
  if (!r.ok) { alert('⚠️ ' + (d.detail || t)); throw new Error(d.detail || t); }
  return d;
}
let YT = null, ytTimer = null, YT_IDEAS = [];   // 📺 video YouTube đang mở (youtube.py)
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const f = path => `/files/${P.id}/${path}?v=${Date.now() % 1e7}`;
const plain = sc => (sc.chunks || []).join('').replace(/\n/g, '').replace(/[〔〕【】《》]/g, '');
const est = sc => {
  if (sc.duration) return sc.duration;
  const t = plain(sc) || sc.tts || '';
  return Math.max(1, /[\uac00-\ud7a3]/.test(t) ? t.replace(/ /g, '').length / 7.0 : t.length / 6.5);
};

// ------------------------------------------------------------- dự án
let PROJECTS = [];
async function loadList() {
  PROJECTS = await api('/api/projects');
  drawList();
}
// nhãn chủ đề ở danh sách bên trái: môn / thể loại · kiểu video · ngôn ngữ
const TAG_SPORT = {baseball: ['⚾ Bóng chày', '#e0f2fe', '#075985'], basketball: ['🏀 Bóng rổ', '#ffedd5', '#9a3412'],
  soccer: ['⚽ Bóng đá', '#dcfce7', '#166534'], sumo: ['🤼 Sumo', '#fef3c7', '#92400e'], boxing: ['🥊 Boxing', '#fee2e2', '#991b1b'],
  horse: ['🏇 Đua ngựa', '#ecfccb', '#3f6212'], esports: ['🎮 eSports', '#ede9fe', '#5b21b6'], idol: ['🎤 Idol', '#fce7f3', '#9d174d'],
  kpop: ['🎶 K-pop', '#fae8ff', '#86198f'], owarai: ['😂 Hài', '#fef9c3', '#854d0e'], history: ['🏯 Lịch sử', '#f5f5f4', '#44403c'],
  golf: ['⛳ Golf', '#dcfce7', '#14532d'], volleyball: ['🏐 Bóng chuyền', '#fef3c7', '#78350f'], figure: ['⛸️ Trượt băng', '#e0f2fe', '#0c4a6e'],
  tabletennis: ['🏓 Bóng bàn', '#ffe4e6', '#9f1239'], badminton: ['🏸 Cầu lông', '#f0fdf4', '#166534'],
  archery: ['🏹 Bắn cung', '#fff7ed', '#9a3412'], shorttrack: ['⛸️ Short track', '#eff6ff', '#1d4ed8'], tennis: ['🎾 Tennis', '#ecfccb', '#365314'], rugby: ['🏉 Rugby', '#fee2e2', '#7f1d1d'],
  ekiden: ['🏃 Ekiden', '#e0e7ff', '#3730a3'], motorsport: ['🏎️ F1', '#fee2e2', '#991b1b'], tycoon: ['💼 Tỷ phú', '#f1f5f9', '#0f172a'],
  showa_star: ['🎤 Sao Showa', '#fdf4ff', '#701a75'], country: ['🌏 Vì sao nước X', '#ecfeff', '#155e75'],
  jp_tech: ['🚄 Công nghệ Nhật', '#eff6ff', '#1e3a8a'], train_car: ['🚂 Tàu & xe cổ', '#f5f5f4', '#292524'],
  showa_life: ['📺 Đời sống Showa', '#fff7ed', '#7c2d12'], prowres: ['🤼‍♂️ プロレス', '#fee2e2', '#7f1d1d'],
  keirin: ['🚴‍♂️ 競輪・競艇', '#e0f2fe', '#075985'], shogi: ['♟️ Cờ', '#fef3c7', '#78350f'], celeb: ['🎭 Nghệ sĩ', '#fce7f3', '#831843'],
  trot: ['🎙️ Trot', '#fae8ff', '#701a75'], chaebol: ['🏰 Tài phiệt', '#f1f5f9', '#1e293b'], lottery: ['🎫 Trúng số', '#fef9c3', '#713f12']};
const TAG_GENRE = {biography: '👤 Tiểu sử', brand: '🏢 Thương hiệu', history: '🏯 Lịch sử', news: '📰 Tin tức',
  ranking: '🏆 Top', general: '💡 Chung'};
const TAG_KIND = {money: '💴 Lương & gia đình', spend: '💸 Chịu chơi', comeback: '🔥 Hồi sinh', farewell: '👋 Giải nghệ', incident: '⚡ Sự cố',
  sumo_money: '💴 Tiền & hậu trường', sumo_then: '⏳ Xưa & nay', sumo_judge: '⚖ Trọng tài', sumo_showa: '📺 Shōwa', sumo_life: '🎞 Chuyện đời', sumo_ritual: '⛩ Nghi lễ',
  sumo_chanko: '🍲 Chanko'};
function projTopic(p) {     // nhóm để lọc: môn thể thao, hoặc thể loại (tin tức, lịch sử…)
  if (['news', 'brand', 'history', 'general'].includes(p.genre)) return 'g:' + p.genre;
  return p.sport && p.sport !== 'other' ? p.sport : 'g:' + (p.genre || 'sports');
}
function topicLabel(t) {
  return t.startsWith('g:') ? (TAG_GENRE[t.slice(2)] || '🏅 Khác') : (TAG_SPORT[t] || ['🏅 Khác'])[0];
}
function projTags(p) {
  const tags = [];
  const sp = TAG_SPORT[p.sport];
  if (['news', 'brand', 'history', 'general'].includes(p.genre)) tags.push(`<span class="ptag">${TAG_GENRE[p.genre]}</span>`);
  else if (sp) tags.push(`<span class="ptag" style="background:${sp[1]};color:${sp[2]}">${sp[0]}</span>`);
  if (p.genre === 'biography' || p.genre === 'ranking') tags.push(`<span class="ptag">${TAG_GENRE[p.genre]}</span>`);
  if (TAG_KIND[p.kind]) tags.push(`<span class="ptag kind">${TAG_KIND[p.kind]}</span>`);
  tags.push(`<span class="ptag lang">${langFlag(p.lang)}</span>`);
  if (p.vgroup) tags.push(p.vno
    ? `<span class="ptag var" title="Biến thể số ${p.vno}${p.vangle ? ' · ' + esc(p.vangle) : ''} (cùng câu chuyện với video gốc)">🔀 Biến thể ${p.vno}</span>`
    : '<span class="ptag var" title="Video gốc, đã có biến thể">🔀 Gốc</span>');
  return tags.join('');
}
let LIST_FILTER = '', LIST_LANG = '';
try { LIST_FILTER = localStorage.getItem('shorts_list_filter') || ''; LIST_LANG = localStorage.getItem('shorts_list_lang') || ''; } catch {}
function langLabel(l) {
  const x = (LANGS || []).find(v => v.id === l);
  return x ? x.vi : ({ja: '🇯🇵 Tiếng Nhật', ko: '🇰🇷 Tiếng Hàn'}[l] || l);
}
// 👀 đã xem lại video đã xuất chưa (seen / new / changed – xem project.check_state)
const CHECK_ICON = {new: '<span class="ck-dot" title="Chưa xem lại">🔵</span> ', changed: '<span title="Video đã bị xuất lại / làm lại sau khi bạn xem">⚠️</span> ', seen: '<span title="Đã xem lại">👀</span> '};
const CHECK_TXT = {new: '🔵 chưa xem', changed: '⚠️ sửa sau khi xem', seen: '👀 đã xem'};
function renderCheckBtn() {
  const b = $('#btnChecked');
  if (!b) return;
  const st = P && P.output ? (P.check || 'new') : '';
  b.classList.toggle('hidden', !st || !!P.posted);
  b.classList.toggle('on', st === 'seen');
  b.textContent = st === 'seen' ? '👀 Đã xem ✓' : st === 'changed' ? '⚠️ Đã sửa sau khi xem – đánh dấu lại' : '👀 Đánh dấu đã xem';
  b.title = st === 'seen' ? 'Bạn đã xem lại bản video này. Bấm để bỏ dấu.' : 'Đánh dấu bạn đã xem lại video này (xuất lại / làm lại sau đó → dấu tự bỏ)';
}
$('#btnChecked').onclick = async () => {
  if (!P) return;
  try {
    const r = await api(`/api/projects/${P.id}/checked`, {method: 'POST', json: {on: P.check !== 'seen'}});
    P.check = r.check; P.checked = r.checked; renderCheckBtn(); loadList();
  } catch (e) { alert(e.message); }
};
function drawList() {
  const q = ($('#projSearch').value || '').trim().toLowerCase();
  const mine = PROJECTS.filter(inPf);      // chỉ video của chế độ đang mở
  // hàng lọc theo chủ đề (chỉ hiện chủ đề đang có video)
  const counts = {};
  mine.forEach(p => { const t = projTopic(p); counts[t] = (counts[t] || 0) + 1; });
  if (LIST_FILTER && !counts[LIST_FILTER]) LIST_FILTER = '';
  const topics = Object.keys(counts).sort((a, b) => counts[b] - counts[a]);
  $('#projFilter').innerHTML = topics.length > 1 ? [`<button data-t="" class="${LIST_FILTER ? '' : 'on'}">Tất cả ${mine.length}</button>`,
    ...topics.map(t => `<button data-t="${t}" class="${LIST_FILTER === t ? 'on' : ''}">${topicLabel(t)} ${counts[t]}</button>`)].join('') : '';
  $$('#projFilter button').forEach(b => b.onclick = () => {
    LIST_FILTER = b.dataset.t;
    try { localStorage.setItem('shorts_list_filter', LIST_FILTER); } catch {}
    drawList();
  });
  const langs = {};
  mine.forEach(p => { langs[p.lang || 'ja'] = (langs[p.lang || 'ja'] || 0) + 1; });
  if (LIST_LANG && !langs[LIST_LANG]) LIST_LANG = '';
  if (Object.keys(langs).length > 1) {
    $('#projFilter').innerHTML += `<div class="pf-break"></div><button data-l="" class="${LIST_LANG ? '' : 'on'}">🌏 Mọi nước</button>`
      + Object.keys(langs).map(l => `<button data-l="${l}" class="${LIST_LANG === l ? 'on' : ''}">${langLabel(l)} ${langs[l]}</button>`).join('');
    $$('#projFilter button[data-l]').forEach(b => b.onclick = () => {
      LIST_LANG = b.dataset.l;
      try { localStorage.setItem('shorts_list_lang', LIST_LANG); } catch {}
      drawList();
    });
    $$('#projFilter button[data-t]').forEach(b => b.onclick = () => {
      LIST_FILTER = b.dataset.t;
      try { localStorage.setItem('shorts_list_filter', LIST_FILTER); } catch {}
      drawList();
    });
  }
  const list = mine.filter(p => (!LIST_FILTER || projTopic(p) === LIST_FILTER) && (!LIST_LANG || (p.lang || 'ja') === LIST_LANG)
    && (!q || `${p.title || ''} ${topicLabel(projTopic(p))} ${TAG_KIND[p.kind] || ''}`.toLowerCase().includes(q)));
  const item = p => `<li data-id="${p.id}" class="${(P && P.id === p.id) || (YT && YT.id === p.id) ? 'active' : ''}${p.output && p.check !== 'seen' ? ' unseen' : ''}">${CHECK_ICON[p.check] || ''}${esc(p.title || '(chưa có title)')}
      <div class="ptags">${projTags(p)}</div>
      <small>${pfOf(p) === 'youtube' ? Math.round(p.duration / 60) + ' phút' : p.duration + 's'}${p.output ? ' · ✅ đã xuất' : ''}${CHECK_TXT[p.check] ? ' · ' + CHECK_TXT[p.check] : ''}</small></li>`;
  const doing = list.filter(p => !p.output), done = list.filter(p => p.output);
  $('#projList').innerHTML =
    (doing.length ? `<div class="grp">Đang làm (${doing.length})</div>` + doing.map(item).join('') : '') +
    (done.length ? `<div class="grp">Đã xuất (${done.length})</div>` + done.map(item).join('') : '') ||
    '<div class="grp">Chưa có video nào</div>';
  $$('#projList li').forEach(li => li.onclick = () => openProject(li.dataset.id));
}
$('#projSearch').oninput = drawList;

async function openProject(id, keepTab) {
  P = await api(`/api/projects/${id}`);
  if (pfOf(P) === 'youtube') { if (PF !== 'youtube') setPlatform('youtube', false); return ytOpen(P); }
  if (!inPf(P)) setPlatform(pfOf(P), false);     // mở video của chế độ kia → đổi chế độ theo
  showOnly('#proj');
  $('#pTitle').value = P.title || '';
  renderTwinBtns();
  renderVarBox(false);
  $('#pMeta').textContent = `${P.duration}s mục tiêu · ${P.scenes.length} cảnh`;
  if (!keepTab) setTab(P.output ? 'render' : P.script_approved ? (P.scenes.some(s => s.items?.length) ? 'media' : 'voice') : 'script');
  renderAll();
  renderAutoBar();
  loadList();
  showJob(P.job);
  if (P.job.status === 'running') startPoll();
}

function renderTwinBtns() {
  if (!P) return;
  $('#twinBtns').innerHTML = LANGS.filter(l => l.id !== (P.lang || 'ja')).map(l =>
    `<button data-lang="${l.id}" title="Viết lại content cho khán giả nước đó, dùng lại y nguyên ảnh/video">🌐 Tạo bản ${l.vi}</button>`).join('');
  $$('#twinBtns button').forEach(b => b.onclick = async () => {
    if (!P.scenes.length) return alert('Video này chưa có content.');
    if (!confirm(`Tạo thêm 1 video ${b.textContent.replace('🌐 Tạo bản ', '')} từ video này?\nẢnh/video giữ nguyên, Claude viết lại content cho khán giả nước đó.`)) return;
    const r = await api(`/api/projects/${P.id}/twin`, {method: 'POST', json: {lang: b.dataset.lang}});
    await openProject(r.id); setTab('script'); startPoll();
  });
}
// 🔀 biến thể: cùng câu chuyện → nhiều video khác cách kể / ảnh / title (đăng ở nhiều kênh)
let VAR_ANGLES = null;
async function renderVarBox(open) {
  const box = $('#varBox');
  const sib = (P.variants || []).map(v => `<a href="#" data-open="${v.id}">${v.no ? 'Bản ' + v.no : 'Bản gốc'} · ${esc(v.angle)}</a>`).join('');
  const me = P.variant_angle ? `<b>🔀 Bản ${P.variant_no || ''}</b>` : (P.variants || []).length ? '<b>🔀 Bản gốc</b>' : '';
  $('#varSib').innerHTML = sib ? `${me} · cùng câu chuyện: ${sib}` : '';
  if (!open) {
    box.innerHTML = '';
    box.classList.add('hidden');
  } else {
    VAR_ANGLES = VAR_ANGLES || await api('/api/variant_angles');
    box.innerHTML = `<div class="var-form"><b>🔀 Tạo biến thể</b> – cùng câu chuyện, mỗi bản 1 cách kể khác, tự tìm ảnh khác, viết title khác (để đăng ở nhiều kênh).
      <div class="var-row">Số bản <select id="varN"><option>2</option><option selected>3</option><option>4</option><option>5</option></select>
        Sau khi tạo <select id="varAuto"><option value="">Chỉ viết content</option><option value="voice">🎙️ Content + giọng đọc</option>
        <option value="post">📝 Bước 1, 2, 5</option><option value="review">🤖 Tự chạy, dừng ở duyệt</option><option value="full">🚀 Chạy thẳng ra video</option></select></div>
      <div class="var-row">Cách kể <span class="muted">(bỏ trống = tool tự chọn cách chưa dùng)</span>:
        ${VAR_ANGLES.map(a => `<label class="chk"><input type="checkbox" value="${a.key}"> ${esc(a.vi)}</label>`).join('')}</div>
      <div class="var-row"><button class="primary" id="varGo">🔀 Tạo</button> <button class="ghost" id="varCancel">Đóng</button> <span class="hint" id="varMsg"></span></div>
      </div>`;
    box.classList.remove('hidden');
    try { $('#varAuto').value = localStorage.getItem('shorts_var_auto') ?? 'voice'; } catch {}
    $('#varCancel').onclick = () => renderVarBox(false);
    $('#varGo').onclick = async () => {
      const angles = $$('#varBox input[type=checkbox]:checked').map(x => x.value);
      const auto = $('#varAuto').value;
      try { localStorage.setItem('shorts_var_auto', auto); } catch {}
      $('#varGo').disabled = true; $('#varMsg').textContent = '⏳ Đang tạo...';
      try {
        const r = await api(`/api/projects/${P.id}/variants`, {method: 'POST', json: {n: +$('#varN').value, angles, auto}});
        notify('🔀', `Đã tạo ${r.ids.length} biến thể`, r.angles.join(' · '), 'ok');
        P = await api(`/api/projects/${P.id}`); renderVarBox(false); loadList();
      } finally { if ($('#varGo')) $('#varGo').disabled = false; }
    };
  }
  $$('#varSib a[data-open]').forEach(a => a.onclick = e => { e.preventDefault(); openProject(a.dataset.open); });
}
$('#btnVariants').onclick = () => {
  if (!P || !P.scenes.length) return alert('Video này chưa có content – viết content trước rồi mới tạo biến thể.');
  renderVarBox(!$('#varBox').querySelector('.var-form'));
};
function setTab(t) {
  tab = t;
  $$('.tabs button').forEach(b => b.classList.toggle('active', b.dataset.tab === t));
  $$('section[data-pane]').forEach(s => s.classList.toggle('hidden', s.dataset.pane !== t));
  if (P) renderAll();
}
$$('.tabs button').forEach(b => b.onclick = () => {
  if (b.dataset.tab !== 'script' && !P.script_approved && !confirm('Content chưa được duyệt. Vẫn chuyển bước?')) return;
  setTab(b.dataset.tab);
});

function renderAll() {
  const tabsDone = {script: P.script_approved, voice: P.scenes.length && P.scenes.every(s => s.audio && !s.audio_stale),
    media: P.scenes.length && P.scenes.every(s => s.items?.length), render: !!P.output,
    tiktok: !!P.tiktok?.caption};
  $$('.tabs button').forEach(b => b.classList.toggle('done', !!tabsDone[b.dataset.tab]));
  if (tab === 'script') renderScript();
  if (tab === 'voice') renderVoice();
  if (tab === 'media') renderMedia();
  if (tab === 'render') renderRender();
  if (tab === 'tiktok') renderTiktok();
  renderFresh();
  renderCheckBtn();
}
// 🔄 tin tức: content viết lúc nào, tin đã có diễn biến mới chưa (kiểm tra lại trước khi đọc giọng / xuất)
const NEWS_STALE_H = 12;
function renderFresh() {
  const box = $('#freshBox');
  if (!box) return;
  if (!P || P.genre !== 'news' || !P.scenes.length) { box.classList.add('hidden'); return; }
  const hm = t => new Date(t * 1000).toLocaleString('vi-VN', {hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit'});
  const age = P.script_at ? (Date.now() / 1000 - P.script_at) / 3600 : null;
  const ageTxt = age === null ? '' : age < 1 ? `${Math.max(1, Math.round(age * 60))} phút trước` : `${age.toFixed(age < 10 ? 1 : 0)} giờ trước`;
  const old = age !== null && age >= NEWS_STALE_H && !P.posted;
  const f = P.fresh && (P.fresh.script_at === P.script_at || P.fresh.rewritten) ? P.fresh : null;
  let res = '';
  if (f && f.rewritten) res = `<div>✍️ Đã tự viết lại theo diễn biến mới (${hm(f.rewritten)}): ${esc(f.note_vi)}</div>`;
  else if (f && f.status === 'same') res = `<div>✅ Kiểm tra lúc ${hm(f.at)}: chưa có diễn biến mới.</div>`;
  else if (f) res = `<div class="fresh-warn">⚠️ <b>${f.status === 'changed' ? 'Tin đã bị đính chính / thay đổi' : 'Tin đã có diễn biến mới'}</b>
      (kiểm tra lúc ${hm(f.at)}): ${esc(f.note_vi)}
      ${(f.sources || []).map(s => s.url ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">🔗 ${esc(s.name || 'nguồn')}</a>` : '').join(' ')}</div>
      <button class="primary small" id="btnFreshRewrite">✍️ Viết lại theo tin mới</button>`;
  box.classList.toggle('stale', old || (f && f.status !== 'same' && !f.rewritten));
  box.innerHTML = `<div>📰 Content tin tức viết lúc <b>${P.script_at ? hm(P.script_at) : '?'}</b>${ageTxt ? ` (${ageTxt})` : ''}
      ${old ? ` · <b>⏰ Tin đã cũ (quá ${NEWS_STALE_H} giờ)</b> – nên kiểm tra lại trước khi đăng` : ''}</div>${res}
    <button class="ghost small" id="btnFresh">🔄 Kiểm tra tin mới</button>`;
  box.classList.remove('hidden');
  $('#btnFresh').onclick = () => runJob(`/api/projects/${P.id}/fresh`, {});
  const rw = $('#btnFreshRewrite');
  if (rw) rw.onclick = () => {
    if (!confirm('Viết lại toàn bộ content theo diễn biến mới nhất? (giọng đọc / ảnh đã làm của content cũ sẽ phải làm lại)')) return;
    runJob(`/api/projects/${P.id}/script`, {feedback: '【最新の続報を反映（最優先）】台本を書いた後にニュースが更新されました。'
      + '次の最新情報に合わせて台本を書き直してください（古い数字・古い発言は使わない）。\n' + (f.latest || f.note_vi)});
  };
}

function ratioBar(el) {
  let tot = 0, vid = 0;
  P.scenes.forEach(s => { const d = est(s); tot += d; if (s.kind === 'video') vid += d; });
  if (!tot) { el.innerHTML = ''; return; }
  const vp = Math.round(100 * vid / tot);
  el.innerHTML = `<div class="i" style="width:${100 - vp}%">Ảnh ${100 - vp}%</div><div class="v" style="width:${vp}%">${vp ? 'Video ' + vp + '%' : ''}</div>`;
  const tv = P.video_pct ?? 30;
  el.title = `Tổng ~${tot.toFixed(1)} giây (mục tiêu ${P.duration}s) · Mục tiêu: ảnh ${100 - tv}% / video ${tv}%`;
}

// ------------------------------------------------------------- 1. CONTENT
function renderSources() {
  const el = $('#sources'), src = P.sources || [];
  el.classList.toggle('hidden', !src.length);
  el.innerHTML = '<b>📎 Nguồn tin AI đã dùng (bấm để kiểm tra):</b>' + src.map(s =>
    `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.date || '')} · ${esc(s.title || s.url)}</a>`).join('');
}
// ---- bố cục & chữ trên màn hình
const LAYOUT_NAMES = ['sports', 'news', 'ranking', 'biography', 'general', 'korea', 'fullscreen', 'fullscreen_plain', 'drama', 'journey', 'tactics', 'analysis', 'dohyo'];
function effLayout() {
  if (P.layout && P.layout !== 'auto') return P.layout;
  if (P.story_type === 'incident') return 'drama';
  if (P.eff_layout === 'drama' && (!P.story_type || P.story_type === 'auto')) return 'drama';
  const g = P.genre || 'sports';
  if (g === 'sports' && P.lang === 'ko' && !['idol', 'kpop'].includes(P.sport)) return 'korea';
  return LAYOUT_NAMES.includes(g) ? g : 'sports';
}
function renderScreenBox() {
  const lay = effLayout(), box = $('#screenBox');
  P.screen = P.screen || {};
  const S = P.screen;
  const sportV = lay === 'sports' && ['sumo', 'soccer'].includes(P.sport) ? P.sport : null;
  const noBox = (lay === 'sports' && !sportV) || lay === 'fullscreen_plain';   // toàn màn hình không tiêu đề: không có chữ cố định
  box.classList.toggle('hidden', noBox);
  if (noBox) return;
  const inp = (k, label, ph = '') => `<div><label>${label}</label><input data-s="${k}" value="${esc(S[k] || '')}" placeholder="${esc(ph)}"></div>`;
  let html = '<h3>🖥️ Chữ trên màn hình (tiêu đề cố định, nhãn…)</h3>';
  if (lay === 'dohyo') {
    const sel = (k, label, opts) => `<div><label>${label}</label><select data-s="${k}">${opts.map(([v, t]) => `<option value="${v}" ${(S[k] || '') === v ? 'selected' : ''}>${t}</option>`).join('')}</select></div>`;
    html += `${inp('title', 'Tiêu đề trên võ đài (luôn hiện ở trên cùng)', '体重差65kg、それでも勝てた理由')}
      <div class="two">${inp('east', 'Tên rikishi bên Đông (東)', '翔の山')}${inp('east_kg', 'Cân nặng Đông (kg)', '110')}</div>
      <div class="two">${inp('west', 'Tên rikishi bên Tây (西)', '大海')}${inp('west_kg', 'Cân nặng Tây (kg)', '175')}</div>
      <div class="two">${sel('winner', 'Người thắng', [['east', 'Đông (東)'], ['west', 'Tây (西)']])}${inp('kimarite', 'Kỹ thuật thắng (決まり手) – hiện trên dấu triện', '下手投げ')}</div>
      ${sel('family', 'Kiểu thắng (để tool biên đạo chuyển động)', [['', 'Tự đoán theo tên kỹ thuật'], ['push', 'Đẩy ra (押し出し, 突き出し)'], ['force', 'Ép ra khi nắm まわし (寄り切り, 吊り出し)'], ['throw', 'Quăng ngã (投げ技, 掛け技)'], ['slap', 'Kéo / đập cho ngã về trước (はたき込み, 突き落とし)'], ['pivot', 'Xoay người ở mép (うっちゃり)']])}
      <p class="hint">Cảnh có ô <b>Võ đài</b> hiện võ đài nhìn từ trên xuống, 2 rikishi chuyển động nối tiếp từ cảnh trước. Cảnh để trống = ảnh / video thật toàn màn hình (nên dùng cho cảnh mở đầu). Người thắng luôn ở phía dưới võ đài.</p>`;
  } else if (lay === 'analysis') {
    html += `<p class="hint">Dừng hình phân tích: video thật chạy tới khoảnh khắc quan trọng thì dừng lại, vẽ vòng tròn / đường đo / mũi tên / vùng sáng, có cảnh siêu chậm và bảng tóm tắt ở cuối (không hỏi khán giả). Chỗ vẽ do AI xem ảnh tìm (Cài đặt → AI xem ảnh/video, VD Antigravity) – kéo chỉnh ở bước Ảnh &amp; video.</p>`;
  } else if (lay === 'tactics') {
    html += `${inp('title', 'Tiêu đề trên sa bàn (luôn hiện ở trên cùng)', 'シフト禁止の本当の理由')}
      <div class="two">${inp('team_a', 'Tên đội đỏ', '攻撃 / リバプール')}${inp('team_b', 'Tên đội xanh', '守備 / 相手')}</div>
      <p class="hint">Sa bàn của từng cảnh (vị trí cầu thủ, đường chuyền, vùng tô màu) chỉnh ở ô “Sa bàn” của cảnh bên dưới. Chỉ có sân bóng chày (khi môn là Bóng chày) và sân bóng đá (các môn khác).</p>`;
  } else if (lay === 'journey') {
    html += `${inp('title', 'Tiêu đề trên bản đồ (luôn hiện ở trên cùng)', '大谷翔平の道のり')}
      <p class="hint">Địa điểm của từng chặng (tên, tọa độ, hộp chữ 2 dòng) chỉnh ở từng cảnh bên dưới. Số km tool tự tính.</p>`;
  } else if (lay === 'fullscreen') {
    html += `<div class="two">${inp('title1', 'Tiêu đề dòng 1 – tên (vàng cam)', '井上尚弥')}${inp('title2', 'Dòng 2 – chuyện gì (trắng)', 'オリンピックを')}</div>
      ${inp('title3', 'Dòng 3 – kết cục sốc (đỏ)', '一晩で諦めた')}
      <p class="hint">Hiện rất to trên ảnh của cảnh 1 (thay cho sub cảnh 1). Mỗi dòng ≤ 8 chữ.</p>`;
  } else if (lay === 'korea') {
    html += `<div class="two">${inp('title1', 'Tiêu đề dòng trên (chữ vàng)', '롯데가 정철원 먼저')}${inp('title2', 'Tiêu đề dòng dưới (chữ đỏ)', '팔아넘긴 진짜 이유')}</div>
      <p class="hint">Hộp số liệu và chia đôi khung (so sánh 2 người): chỉnh ở từng cảnh bên dưới.</p>`;
  } else if (sportV === 'sumo') {
    html += `${inp('basho', 'Nhãn giải đấu ở góc ảnh (để trống nếu không nói về giải cụ thể)', '九州場所 13日目')}
      <p class="hint">Cấp bậc, tên + thành tích, con dấu kỹ thuật thắng: chỉnh ở từng cảnh bên dưới. Cảnh nào để trống thì chỉ có ảnh + sub như bóng chày.</p>`;
  } else if (sportV === 'soccer') {
    html += `<div class="two">${inp('league', 'Nhãn giải đấu ở góc ảnh', 'プレミアリーグ 第10節')}
      <div class="two">${inp('home', 'Đội nhà (viết tắt)', 'COV')}${inp('away', 'Đội khách (viết tắt)', 'SUN')}</div></div>
      <p class="hint">Tỉ số, phút, tên cầu thủ: chỉnh ở từng cảnh. Bảng tỉ số chỉ hiện ở cảnh có điền tỉ số.</p>`;
  } else if (lay === 'news') {
    S.stories = S.stories && S.stories.length ? S.stories : [{headline: P.title || '', subhead: '', source: ''}];
    html += `<div class="two">${inp('band', 'Dải đỏ: quốc gia · ngày', '韓国 ・ 11月19日')}
      <label class="chk" style="margin-top:22px"><input type="checkbox" data-s="breaking" ${S.breaking ? 'checked' : ''}> Hiện nhãn 速報 / 속보 (tin nóng)</label></div>
      <label>Tiêu đề từng tin (điểm tin nhiều tin thì mỗi tin 1 dòng; cảnh nào thuộc tin số mấy chỉnh ở ô "Tin số" của cảnh)</label>`;
    html += S.stories.map((st, i) => `<div class="row" data-st="${i}">
      <div><label>Tin ${i + 1}: tiêu đề</label><input data-f="headline" value="${esc(st.headline || '')}"></div>
      <div><label>Dòng phụ</label><input data-f="subhead" value="${esc(st.subhead || '')}"></div>
      <div><label>Nguồn</label><input data-f="source" value="${esc(st.source || '')}"></div>
      <button data-del="${i}" title="Xóa tin">✕</button></div>`).join('');
    html += '<button id="btnAddStory">＋ Thêm tin</button>';
  } else if (lay === 'ranking' || lay === 'general') {
    html += `<div class="two">${inp('title1', 'Tiêu đề dòng trên (nhỏ)')}${inp('title2', lay === 'ranking' ? 'Tiêu đề dòng dưới (to, vàng)' : 'Dòng dưới (đỏ, có vệt bút dạ vàng)')}</div>`;
  } else if (lay === 'biography') {
    html += inp('title', 'Tiêu đề cố định (VD: 大谷翔平の人生)', P.title || '') +
      '<p class="hint">Nên ngắn (≤ 10 chữ). Để trống thì dùng title video – dài quá tool tự ngắt 2 dòng, chữ nhỏ hơn. Sửa xong chỉ cần xuất lại video.</p>';
  }
  box.innerHTML = html;
  box.querySelectorAll('[data-s]').forEach(el => el.oninput = el.onchange = () => {
    S[el.dataset.s] = el.type === 'checkbox' ? el.checked : el.value;
  });
  box.querySelectorAll('.row[data-st]').forEach(row => row.querySelectorAll('[data-f]').forEach(el =>
    el.oninput = () => { S.stories[+row.dataset.st][el.dataset.f] = el.value; }));
  box.querySelectorAll('[data-del]').forEach(b => b.onclick = () => { S.stories.splice(+b.dataset.del, 1); renderScreenBox(); });
  const add = $('#btnAddStory');
  if (add) add.onclick = () => { S.stories.push({headline: '', subhead: '', source: ''}); renderScreenBox(); };
}
function sceneLabelFields(s) {
  const lay = effLayout();
  const f = (k, label, type = 'text', ph = '') => `<div class="lbl"><label>${label}</label>
    <input data-k="${k}" type="${type}" value="${esc(s[k] ?? '')}" placeholder="${esc(ph)}"></div>`;
  if (lay === 'drama') {
    const mp = s.mark_pos || {};
    return f('mark', 'Khoanh (circle / arrow / question / none)', 'text', 'none') + f('mark_target', 'Khoanh cái gì', 'text', 'ボール / 主審 / 捕手')
      + (mp.key ? `<div class="lbl"><label>AI đã tìm</label><span class="muted">${mp.found ? `✅ (${(+mp.x).toFixed(2)}, ${(+mp.y).toFixed(2)}) ${esc(mp.why || '')}` : '❌ không thấy trong khung hình'}</span></div>` : '');
  }
  if (lay === 'news') return f('story', 'Tin số', 'number', '1');
  if (lay === 'analysis') {
    const js = v => v ? (typeof v === 'string' ? v : JSON.stringify(v)) : '';
    return `<div class="lbl"><label>Pha bóng <span class="opt">(cảnh cùng chữ = dùng chung đoạn video)</span></label><input data-k="play" value="${esc(s.play || '')}" placeholder="A"></div>
      <div class="lbl"><label>Siêu chậm</label><label class="check" style="margin:0"><input type="checkbox" data-k="slow" ${s.slow ? 'checked' : ''}> Xem lại pha bóng thật chậm</label></div>
      <div class="lbl" style="grid-column:1/-1"><label>Dừng hình (JSON – để trống = không dừng)</label>
      <textarea data-k="freeze" rows="3" style="font-family:monospace;font-size:12px" placeholder='{"moment":"1塁走者がリードを取っている","marks":[{"type":"ring","target":"1塁走者","label":"주자"},{"type":"line","target":"1塁ベース","to":"1塁走者","label":"3.8m"}],"badge":{"label":"리드 폭","value":"3.8m","note":"≈ 승용차 1대"}}'>${esc(js(s.freeze))}</textarea></div>
      <div class="lbl" style="grid-column:1/-1"><label>Bảng tóm tắt (JSON – chỉ cảnh cuối)</label>
      <textarea data-k="summary" rows="2" style="font-family:monospace;font-size:12px" placeholder='{"title":"이 도루를 만든 3가지","points":[{"label":"리드 폭","value":"3.8m"},{"label":"퀵모션","value":"1.3초"}]}'>${esc(js(s.summary))}</textarea></div>`;
  }
  if (lay === 'dohyo') {
    const js = v => v ? (typeof v === 'string' ? v : JSON.stringify(v)) : '';
    return `<div class="lbl" style="grid-column:1/-1"><label>Võ đài (JSON – để trống = ảnh / video thật toàn màn hình). phase: intro / ifstraight / tachiai / dodge / grip / drive / throw / slap / finish / summary</label>
      <textarea data-k="bout" rows="2" style="font-family:monospace;font-size:12px" placeholder='{"phase":"grip","grip":"shitate","note":"まわしの内側","badge":{"label":"体重差","value":"65kg","note":"≈ 大人ひとり分"}}'>${esc(js(s.bout))}</textarea></div>
      <div class="lbl" style="grid-column:1/-1"><label>Bảng tóm tắt (JSON – chỉ cảnh cuối, kèm phase summary)</label>
      <textarea data-k="summary" rows="2" style="font-family:monospace;font-size:12px" placeholder='{"title":"この一番を決めた3つ","points":[{"label":"ななめに当たる","value":"正面で受けない"}]}'>${esc(js(s.summary))}</textarea></div>`;
  }
  if (lay === 'tactics') {
    const bj = s.board ? (typeof s.board === 'string' ? s.board : JSON.stringify(s.board)) : '';
    return `<div class="lbl" style="grid-column:1/-1"><label>Sa bàn (JSON – để trống = ảnh / video toàn màn hình)</label>
      <textarea data-k="board" rows="3" style="font-family:monospace;font-size:12px" placeholder='{"view":"full","formation_a":"4-3-3","formation_b":"4-4-2","ball":"A6","note":"..."}'>${esc(bj)}</textarea></div>`;
  }
  if (lay === 'journey')
    return `<div class="lbl"><label>Cảnh cuối: cả hành trình</label><label class="check" style="margin:0"><input type="checkbox" data-k="map_all" ${s.map_all ? 'checked' : ''}> Thu nhỏ thấy cả hành trình + tổng km</label></div>`
      + (s.map_all ? '' : f('map_place', 'Địa điểm trên bản đồ (trống = ảnh toàn màn hình)', 'text', '花巻 / 함부르크 / London')
        + f('map_lat', 'Vĩ độ', 'text', '39.39') + f('map_lon', 'Kinh độ', 'text', '141.12')
        + f('map_info', 'Hộp chữ cạnh điểm (dấu / = xuống dòng)', 'text', '15歳・花巻東高校へ/寮生活'));
  if (lay === 'korea')
    return f('stat', 'Hộp số liệu', 'text', '타율 2할 8리 / 1홈런') +
      `<div class="lbl"><label>Chia đôi khung</label><label class="check" style="margin:0"><input type="checkbox" data-k="split" ${s.split ? 'checked' : ''}> So sánh 2 người (2 ảnh cạnh nhau)</label></div>` +
      (s.split ? f('image_query2', 'Từ khóa người thứ 2', 'text', '정철원 두산') : '');
  if (lay === 'ranking') return f('rank', 'Hạng', 'number', 'trống = mở đầu/kết') + f('rank_label', 'Dải tên', 'text', '渡邊雄太 875得点');
  if (lay === 'biography') return f('year', 'Năm', 'text', '2010') + f('chapter', 'Chương', 'text', '第2章・高校時代');
  const era = lay === 'sports' && P.sport !== 'horse' && P.genre !== 'history' && P.sport !== 'history'
    && P.scenes && P.scenes[0] === s ? f('era', 'Nhãn năm (cảnh đầu, chỉ hiện khi bật ở Cài đặt)', 'text', '1985年 / 1997年 ヤクルト') : '';
  if (era && !['sumo', 'soccer'].includes(P.sport)) return era;
  if (lay === 'sports' && P.sport === 'sumo')
    return f('banzuke', 'Cấp bậc', 'text', '横綱') + f('name', 'Tên võ sĩ', 'text', '大の里') +
           f('record', 'Thành tích', 'text', '11勝1敗') + f('kimarite', 'Con dấu', 'text', 'kỹ thuật thắng, VD: 寄り切り') + era;
  if (lay === 'sports' && P.sport === 'soccer')
    return f('score', 'Tỉ số', 'text', '1-0') + f('minute', 'Phút', 'text', "17'") +
           f('player', 'Cầu thủ', 'text', '坂元達裕') + f('team', 'CLB · số áo', 'text', 'コヴェントリー #7') + era;
  return '';
}

function renderScript() {
  renderSources();
  renderScreenBox();
  $('#pLayout').value = P.layout || 'auto';
  $('#pBg').value = P.bg === 'blur' ? 'blur' : 'white';
  $('#pBgBox').classList.toggle('hidden', !(effLayout() === 'sports' && P.genre !== 'history' && P.sport !== 'history'));
  $('#subHint').innerHTML = effLayout() === 'drama'
    ? 'Kiểu ⚡ kịch tính trên sân: mỗi dòng trong ô sub = 1 cụm hiện PHÍA TRÊN khung, chữ xám đậm dần theo giọng đọc (karaoke). Ô "Khoanh" của từng cảnh: circle (vòng tròn vàng) / arrow (mũi tên đỏ) / question (dấu ? đỏ) / none + "Khoanh cái gì" – AI xem ảnh sẽ tự tìm đúng chỗ ở bước Ảnh & video.'
    : effLayout() === 'fullscreen'
    ? 'Kiểu Shorts Nhật toàn màn hình: cảnh 1 = tiêu đề 3 dòng to (sửa ở 🖥️ Chữ trên màn hình: title1 vàng / title2 trắng / title3 đỏ). Các cảnh sau: mỗi dòng trong ô sub = 1 cụm hiện giữa màn hình. <code>〈chữ〉</code> = vàng, <code>〔chữ〕</code> = đỏ, <code>/</code> = xuống dòng.'
    : effLayout() === 'dohyo'
    ? 'Võ đài sumo: cảnh có ô <b>Võ đài</b> hiện võ đài nhìn từ trên xuống, 2 rikishi đi từng bước của trận (立ち合い → né → nắm まわし → quăng / đẩy ra) kèm mũi tên, vòng khoanh, dấu triện 決まり手. Cảnh để trống ô Võ đài = ảnh / video thật (cảnh mở đầu). Cảnh cuối có <b>Bảng tóm tắt</b>. Sub hiện dưới võ đài: <code>〈chữ〉</code> = vàng, <code>〔chữ〕</code> = đỏ, <code>/</code> = xuống dòng.'
    : effLayout() === 'analysis'
    ? 'Dừng hình phân tích: cảnh có <b>Dừng hình</b> chạy video thật tới khoảnh khắc đó rồi dừng, vẽ vòng tròn / đường đo / mũi tên (AI xem ảnh đặt chỗ vẽ, bạn kéo chỉnh ở bước Ảnh &amp; video). Cảnh <b>Siêu chậm</b> xem lại pha bóng thật chậm. Cảnh cuối có <b>Bảng tóm tắt</b>. Sub hiện dưới cùng: <code>〈chữ〉</code> = vàng, <code>〔chữ〕</code> = đỏ, <code>/</code> = xuống dòng.'
    : effLayout() === 'tactics'
    ? 'Sa bàn chiến thuật: cảnh có <b>Sa bàn</b> hiện sân (bóng chày / bóng đá) với chấm cầu thủ, đường chuyền, vùng tô màu – các cảnh nối tiếp nhau (cầu thủ giữ vị trí cuối của cảnh trước). Cảnh để trống ô Sa bàn = ảnh / video toàn màn hình (mở đầu, kết quả thật). Sub hiện dưới sa bàn: <code>〈chữ〉</code> = vàng, <code>〔chữ〕</code> = đỏ, <code>/</code> = xuống dòng.'
    : effLayout() === 'journey'
    ? 'Bản đồ hành trình: cảnh có <b>Địa điểm + tọa độ</b> hiện bản đồ thật (camera bay từ điểm trước tới điểm này, ảnh của cảnh thành thẻ ảnh trên bản đồ). Cảnh để trống địa điểm = ảnh / video toàn màn hình (mở đầu, cú ngoặt, cao trào). Cảnh cuối tích “cả hành trình”. Sub hiện dưới bản đồ: <code>〈chữ〉</code> = vàng, <code>〔chữ〕</code> = đỏ, <code>/</code> = xuống dòng.'
    : effLayout() === 'fullscreen_plain'
    ? 'Toàn màn hình, không tiêu đề 3 dòng: ảnh / video phủ kín màn hình, mỗi dòng trong ô sub = 1 cụm hiện giữa màn hình (cả cảnh 1). <code>〈chữ〉</code> = vàng, <code>〔chữ〕</code> = đỏ, <code>/</code> = xuống dòng.'
    : effLayout() === 'korea'
    ? 'Kiểu Shorts Hàn: mỗi dòng trong ô sub = 1 cụm ngắn hiện giữa ảnh (chữ trắng viền đen). Dùng dấu <code>/</code> để chia nhỏ thêm.'
    : effLayout() === 'sports'
    ? 'Mỗi dòng trong ô sub = 1 lần hiện chữ. Dùng dấu <code>/</code> để xuống dòng. Lần hiện thứ 1, 3, 5... nằm <b>trên</b> khung, lần 2, 4, 6... hiện thêm <b>dưới</b> khung (giống video mẫu).'
    : 'Mỗi dòng trong ô sub = 1 lần hiện chữ (bật ra dưới khung ảnh, tối đa 2 dòng). Dùng dấu <code>/</code> để gợi ý chỗ xuống dòng.';
  const tv = P.video_pct ?? 30;
  $('#pRatio').value = tv; $('#pVidPct').textContent = tv; $('#pImgPct').textContent = 100 - tv;
  $('#pGenre').value = P.genre || 'sports';
  if ($('#pLang').options.length) $('#pLang').value = P.lang || 'ja';
  if ($('#pSport').options.length) $('#pSport').value = P.sport || 'other';
  $('#pAudience').value = P.audience || 'all';
  $('#pSport').classList.toggle('hidden', ['news', 'brand', 'history'].includes(P.genre));
  $('#pStoryBox').classList.toggle('hidden', !STORY_OPTS[P.sport] || !['sports', 'biography'].includes(P.genre || 'sports'));
  fillStory($('#pStory'), P.sport, P.story_type || 'auto');
  $('#btnRebalance').textContent = `⚖️ Tự chia lại ${100 - tv}% ảnh / ${tv}% video`;
  ratioBar($('#ratio'));
  $('#pWriter').value = P.writer || WRITER_DEFAULT;
  $('#pArticle').classList.toggle('hidden', !P.article?.url);
  $('#pArticle').innerHTML = P.article?.url ? articleHtml(P.article, true) : '';
  if (P.article?.url) $('#artRemove').onclick = async () => {
    if (!confirm('Bỏ bài báo gốc? Lần viết sau AI sẽ không viết theo bài báo này nữa.')) return;
    P.article = null; await api(`/api/projects/${P.id}`, {method: 'PUT', json: {article: null}}); renderScript();
  };
  $('#btnGen').textContent = P.scenes.length ? '✍️ Viết lại từ đầu' : '✍️ Viết content';
  $('#btnGen').className = P.scenes.length ? 'soft' : 'primary';
  const rt = P.retention;
  const RK = {hook: 'Hook 2 giây đầu', open_loop: 'Câu mồi', pacing: 'Nhịp đảo chiều', density: 'Gọn, không thừa', concreteness: 'Cụ thể', payoff: 'Cái kết'};
  if (rt && rt.after) {
    const avg = d => (Object.values(d || {}).reduce((a, b) => a + b, 0) / Math.max(1, Object.keys(d || {}).length)).toFixed(1);
    $('#retSummary').innerHTML = `<b>✨ Điểm giữ chân: ${avg(rt.before)} → ${avg(rt.after)}/10</b>
      <div class="scores">${Object.keys(RK).map(k => `<span>${RK[k]}: ${rt.before?.[k] ?? '–'} → <b>${rt.after?.[k] ?? '–'}</b></span>`).join('')}</div>
      ${rt.notes ? `<div>${esc(rt.notes)}</div>` : ''}
      ${(rt.hooks || []).length ? `<details><summary>🎣 ${rt.hooks.length} câu mở đầu AI đã thử (bấm để đổi)</summary>
        ${rt.hooks.map((h, i) => `<div class="hook ${i === rt.chosen ? 'on' : ''}"><span class="hs">${h.score ?? ''}</span>
          <span class="ht">${esc((h.chunks || []).join(' ').replace(/\n/g, ''))}</span>
          <span class="muted">${esc(h.why || '')}</span>
          ${i === rt.chosen ? '<b>✓ đang dùng</b>' : `<button class="small" data-hook="${i}">Dùng câu này</button>`}</div>`).join('')}</details>` : ''}`;
  } else $('#retSummary').innerHTML = '';
  $('#retSummary').classList.toggle('hidden', !$('#retSummary').innerHTML);
  $$('#retSummary [data-hook]').forEach(b => b.onclick = async () => {
    P = Object.assign(await api(`/api/projects/${P.id}/hook`, {method: 'POST', json: {index: +b.dataset.hook}}), {job: P.job});
    renderScript();
  });
  const fc = P.fact_check;
  $('#factSummary').innerHTML = fc ? `<b>🔍 Kiểm tra sự thật (${esc(fc.at || '')}):</b> ✅ ${fc.counts?.ok || 0} đúng · 🛠 ${fc.counts?.fixed || 0} đã sửa · ⚠️ ${fc.counts?.unsure || 0} chưa chắc chắn<br>${esc(fc.summary || '')}`
    : (P.scenes.length ? '🔍 Content này <b>chưa được kiểm tra sự thật</b> – bấm “🔍 Kiểm tra sự thật” trước khi duyệt.' : '');
  $('#factSummary').classList.toggle('hidden', !$('#factSummary').innerHTML);
  $('#scenes').innerHTML = P.scenes.map((s, i) => `
    <div class="scene" data-i="${i}">
      <div class="scene-head">
        <span class="sid">#${i + 1}</span>
        <span class="tag ${s.kind}" data-act="kind" title="Bấm để đổi ảnh / video">${s.kind === 'video' ? '🎞 Video' : '🖼 Ảnh'}${s.locked_kind ? ' 🔒' : ''}</span>
        <span class="est">~${est(s).toFixed(1)}s</span>
        ${factBadge(s)}
        <span class="grow"></span>
        <div class="mini">
          <button data-act="up" title="Lên">↑</button><button data-act="down" title="Xuống">↓</button>
          <button data-act="del" title="Xóa cảnh">🗑</button>
        </div>
      </div>
      <textarea class="chunks" data-k="chunks" title="Mỗi dòng = 1 lần hiện chữ, dấu / = xuống dòng">${esc((s.chunks || []).map(c => c.replace(/\n/g, '/')).join('\n'))}</textarea>
      ${s.fact && (s.fact.note || (s.fact.sources || []).length) ? `<details class="fact ${s.fact.status}"><summary>${FACT_LABEL[s.fact.status] || ''} ${esc(s.fact.note || '')}</summary>
        ${(s.fact.sources || []).map(x => `<a href="${esc(x.url)}" target="_blank" rel="noopener">🔗 ${esc(x.title || x.url)}</a>`).join('')}</details>` : ''}
      ${sceneLabelFields(s) ? `<div class="labels">${sceneLabelFields(s)}</div>` : ''}
      <details class="adv"><summary>Tùy chọn: câu đọc, từ khóa tìm ảnh/video</summary>
        <div class="adv-grid">
          <div class="full"><label>Câu để đọc <span class="opt">(tên người, số viết bằng hiragana/hangul để đọc chuẩn)</span></label>
            <input data-k="tts" value="${esc(s.tts)}"></div>
          <div><label>Từ khóa tìm ảnh</label><input data-k="image_query" value="${esc(s.image_query)}"></div>
          <div><label>Từ khóa tìm video</label><input data-k="video_query" value="${esc(s.video_query)}"></div>
          <div><label>Người trong cảnh <span class="opt">(tên đầy đủ – lọc ảnh/video sai người)</span></label><input data-k="who" value="${esc(s.who || '')}"></div>
          <div><label>Từ khóa dự phòng <span class="opt">(khi từ khóa chính ít kết quả)</span></label><input data-k="query_alt" value="${esc(s.query_alt || '')}"></div>
          <div><label>Đội / số áo lúc đó <span class="opt">(AI xem video nhận người)</span></label><input data-k="uniform" value="${esc(s.uniform || '')}" placeholder="ヤクルト 背番号23"></div>
          <div><label>Tên bình luận viên gọi <span class="opt">(tìm trong phụ đề video)</span></label><input data-k="call" value="${esc(s.call || '')}" placeholder="田畑・タバタ"></div>
          <div><label>Hình minh họa <span class="opt">(1 emoji, VD 🍎 ❤️ 🐐 – để trống = không có)</span></label><input data-k="sticker" value="${esc(s.sticker || '')}" placeholder="🍎"></div>
          <div><label>Vị trí hình minh họa <span class="opt">(tl/tr/bl/br = trên trái / trên phải / dưới trái / dưới phải)</span></label><input data-k="sticker_pos" value="${esc(s.sticker_pos || '')}" placeholder="br"></div>
          <div><label>Độ "hành động" <span class="opt">(0–10, cao → ưu tiên video)</span></label>
            <input data-k="action" type="number" min="0" max="10" value="${s.action ?? 0}"></div>
        </div>
      </details>
    </div>`).join('') || '<div class="panel center muted">Chưa có content. Bấm “✍️ Viết content”.</div>';
  $$('#scenes .scene').forEach(el => {
    const i = +el.dataset.i;
    el.querySelectorAll('[data-k]').forEach(inp => inp.oninput = () => { readScene(el, i); ratioBar($('#ratio')); el.querySelector('.est').textContent = '~' + est(P.scenes[i]).toFixed(1) + 's'; });
    el.querySelectorAll('input[type=checkbox][data-k]').forEach(inp => inp.onchange = () => { readScene(el, i); renderScript(); });
    el.querySelectorAll('[data-act]').forEach(b => b.onclick = () => {
      const a = b.dataset.act, s = P.scenes;
      if (a === 'kind') { s[i].kind = s[i].kind === 'video' ? 'image' : 'video'; s[i].locked_kind = true; }
      if (a === 'up' && i > 0) [s[i - 1], s[i]] = [s[i], s[i - 1]];
      if (a === 'down' && i < s.length - 1) [s[i + 1], s[i]] = [s[i], s[i + 1]];
      if (a === 'del' && confirm('Xóa cảnh này?')) s.splice(i, 1);
      P.script_approved = false;
      renderScript();
    });
  });
}
function readScene(el, i) {
  const s = P.scenes[i];
  el.querySelectorAll('[data-k]').forEach(inp => {
    const k = inp.dataset.k;
    if (k === 'chunks') s.chunks = inp.value.split('\n').map(x => x.trim()).filter(Boolean).map(x => x.replace(/\s*\/\s*/g, '\n'));
    else if (inp.type === 'checkbox') s[k] = inp.checked;
    else if (k === 'action') s.action = +inp.value || 0;
    else if (k === 'story') s.story = inp.value === '' ? null : +inp.value;
    else if (k === 'rank') s.rank = inp.value === '' ? null : +inp.value;
    else s[k] = inp.value;
  });
}
async function saveScript(extra = {}) {
  P = Object.assign(await api(`/api/projects/${P.id}`, {method: 'PUT', json: {title: $('#pTitle').value, scenes: P.scenes, screen: P.screen || {}, ...extra}}), {job: P.job});
  renderAll(); loadList();
}
$('#btnSaveScript').onclick = () => saveScript();
const FACT_LABEL = {ok: '✅ Đúng', fixed: '🛠 Đã sửa', unsure: '⚠️ Chưa chắc', edited: '✏️ Bạn đã sửa – nên kiểm tra lại', unchecked: '❔ Chưa kiểm tra'};
function factBadge(s) {
  if (!s.fact) return '';
  const st = s.fact.status;
  return `<span class="fbadge ${st}" title="${esc(s.fact.note || '')}">${FACT_LABEL[st] || ''}</span>`;
}
$('#btnRet').onclick = async () => { await saveScript(); await runJob(`/api/projects/${P.id}/retention`, {}); };
$('#btnFact').onclick = async () => { await saveScript(); await runJob(`/api/projects/${P.id}/factcheck`, {}); };
$('#btnApprove').onclick = async () => {
  const warn = P.scenes.filter(s => !s.fact || ['unsure', 'edited', 'unchecked'].includes(s.fact.status)).length;
  if (warn && !confirm(`Còn ${warn} cảnh chưa kiểm tra / chưa chắc chắn (⚠️ ✏️ ❔).\nNên bấm “🔍 Kiểm tra sự thật” hoặc tự xem lại các cảnh đó.\n\nVẫn duyệt luôn?`)) return;
  await saveScript({script_approved: true}); setTab('voice');
  if ((P.auto || {}).state === 'waiting') await openProject(P.id, true);   // 🤖 tự chạy: duyệt xong → tool làm tiếp
};
$('#btnAddScene').onclick = () => { P.scenes.push({id: '', chunks: [], tts: '', kind: 'image', action: 0}); renderScript(); };
$('#pRatio').oninput = () => { const v = +$('#pRatio').value; $('#pVidPct').textContent = v; $('#pImgPct').textContent = 100 - v; };
$('#pRatio').onchange = async () => {
  P.video_pct = +$('#pRatio').value;
  await api(`/api/projects/${P.id}`, {method: 'PUT', json: {video_pct: P.video_pct}});
  $('#btnRebalance').click();   // chia lại ngay theo tỉ lệ mới
};
$('#pLang').onchange = async () => {
  P.lang = $('#pLang').value;
  await api(`/api/projects/${P.id}`, {method: 'PUT', json: {lang: P.lang}});
  if (P.scenes.length && confirm('Đã đổi ngôn ngữ. Viết lại content bằng ngôn ngữ mới luôn không?')) runJob(`/api/projects/${P.id}/script`, {});
};
$('#pAudience').onchange = async () => {
  P.audience = $('#pAudience').value;
  P = Object.assign(await api(`/api/projects/${P.id}`, {method: 'PUT', json: {audience: P.audience}}), {job: P.job});
  notify('👥', P.audience === '35plus' ? 'Khán giả: 35+' : 'Khán giả: mọi lứa tuổi',
    'Áp dụng khi viết lại content, đọc giọng và chọn nhạc nền');
};
$('#pStory').onchange = async () => {
  P.story_type = $('#pStory').value;
  await api(`/api/projects/${P.id}`, {method: 'PUT', json: {story_type: P.story_type}});
};
// kiểu video theo môn (mỗi kiểu 1 cách kể riêng)
const STORY_OPTS = {
  baseball: [['zatsugaku', '🔎 Chuyện ít ai biết (雑学・裏話)'], ['money', '💴 Lương, gia đình & chuyện đời'],
             ['spend', '💸 Tiêu phung phí chịu chơi'], ['comeback', '🔥 Hồi sinh / trở lại'], ['farewell', '👋 Chia tay giải nghệ'], ['incident', '⚡ Sự cố / kịch tính trên sân']],
  ...Object.fromEntries(['soccer', 'boxing'].map(sp => [sp, [['zatsugaku', '🔎 Như cũ (chuyện ít ai biết)'], ['money', '💴 Lương, gia đình & chuyện đời'],
           ['spend', '💸 Tiêu phung phí chịu chơi'], ['comeback', '🔥 Hồi sinh / trở lại'], ['farewell', '👋 Chia tay giải nghệ'], ['incident', '⚡ Sự cố / kịch tính trên sân']]])),
  ...Object.fromEntries(['basketball', 'esports', 'other', 'golf', 'volleyball', 'figure', 'tabletennis',
                         'tennis', 'rugby', 'ekiden', 'motorsport', 'badminton', 'archery', 'shorttrack', 'prowres', 'keirin'].map(sp =>
    [sp, [['zatsugaku', '🔎 Như cũ (chuyện ít ai biết)'], ['money', '💴 Lương, gia đình & chuyện đời'],
          ['spend', '💸 Tiêu phung phí chịu chơi'], ['incident', '⚡ Sự cố / kịch tính trên sân']]])),
  ...Object.fromEntries(['tycoon', 'showa_star', 'shogi', 'celeb', 'trot', 'chaebol'].map(sp =>
    [sp, [['zatsugaku', '🔎 Như cũ (chuyện ít ai biết)'], ['money', '💴 Lương, gia đình & chuyện đời'],
          ['spend', '💸 Tiêu phung phí chịu chơi']]])),
  sumo: [['sumo_money', '💴 Tiền & hậu trường (懸賞・給料・賞金…)'], ['sumo_then', '⏳ Xưa & nay (tiền, con số thời Shōwa ↔ bây giờ)'],
         ['sumo_showa', '📺 Hoài niệm trận hay thời Shōwa'], ['sumo_life', '🎞 Chuyện đời đô vật (kiểu 朝ドラ, cả đô vật nước ngoài)'],
         ['sumo_judge', '⚖ Trọng tài & 物言い (kịch tính nhẹ nhàng)'],
         ['sumo_ritual', '⛩ Ý nghĩa nghi lễ (1 câu hỏi)'], ['sumo_chanko', '🍲 Chanko nabe nấu tại nhà']],
};
function fillStory(sel, sport, val) {
  const list = STORY_OPTS[sport] || [];
  sel.innerHTML = ['<option value="auto">🤖 Tự động (đoán theo title / chủ đề)</option>',
    ...list.map(([v, t]) => `<option value="${v}">${t}</option>`)].join('');
  sel.value = list.some(x => x[0] === val) ? val : 'auto';
}
function storyBoxToggle() {
  const sp = $('#newSport').value, on = !!STORY_OPTS[sp] && ['sports', 'biography'].includes($('#newGenre').value);
  if (on && $('#newStory').dataset.sport !== sp) { fillStory($('#newStory'), sp, $('#newStory').value); $('#newStory').dataset.sport = sp; }
  $('#storyBox').classList.toggle('hidden', !on);
}
$('#pSport').onchange = async () => {
  P.sport = $('#pSport').value;
  const r = await api(`/api/projects/${P.id}`, {method: 'PUT', json: {sport: P.sport}});
  if (r.video_pct !== P.video_pct) P.video_pct = r.video_pct;   // Lịch sử → 100% ảnh
  renderScript();
};
$('#pLayout').onchange = async () => {
  P.layout = $('#pLayout').value;
  await saveScript({layout: P.layout});
  $('#pBgBox').classList.toggle('hidden', !(effLayout() === 'sports' && P.genre !== 'history' && P.sport !== 'history'));
};
$('#pBg').onchange = async () => {      // 🌫️ nền mờ / ⬜ nền trắng (bố cục bóng chày) – có hiệu lực khi xuất lại video
  P.bg = $('#pBg').value;
  await saveScript({bg: P.bg});
};
$('#pGenre').onchange = async () => {
  P.genre = $('#pGenre').value;
  const r = await api(`/api/projects/${P.id}`, {method: 'PUT', json: {genre: P.genre}});
  if (r.video_pct !== P.video_pct) { P.video_pct = r.video_pct; renderAll(); }   // Lịch sử → 100% ảnh
};
$('#btnRebalance').onclick = async () => {
  P.scenes.forEach(s => delete s.locked_kind);
  await saveScript(); P = Object.assign(await api(`/api/projects/${P.id}/rebalance`, {method: 'POST'}), {job: P.job}); renderAll();
};
$('#pWriter').onchange = async () => {
  P.writer = $('#pWriter').value;
  await api(`/api/projects/${P.id}`, {method: 'PUT', json: {writer: P.writer}});
};
$('#btnGen').onclick = async () => {
  if (P.scenes.length && !confirm('Viết lại toàn bộ content từ đầu?')) return;
  await runJob(`/api/projects/${P.id}/script`, {});
};
$('#btnRegen').onclick = async () => {
  const fb = $('#feedback').value.trim();
  if (!fb) return alert('Nhập góp ý trước nhé');
  await saveScript();
  document.querySelector('.inline-pop')?.removeAttribute('open');
  await runJob(`/api/projects/${P.id}/script`, {feedback: fb});
};
$('#pTitle').onchange = () => api(`/api/projects/${P.id}`, {method: 'PUT', json: {title: $('#pTitle').value}}).then(loadList);

// ------------------------------------------------------------- 2. GIỌNG
async function loadVoices() {
  voiceInfo = await api('/api/voices');
  VOICE_LIB = voiceInfo.voices || [];    // giọng mới upload → có luôn ở ô chọn giọng khi tạo / hàng loạt
  const v = P?.voice || {};
  $('#voiceSel').innerHTML = '<option value="">— chọn giọng mẫu —</option>' +
    voiceInfo.voices.map(x => `<option ${x.name === v.voice ? 'selected' : ''}>${esc(x.name)}</option>`).join('');
  const d = voiceInfo.design, cur = (v.instruct || '').split(',').map(x => x.trim());
  const opt = (id, arr, label) => $(id).innerHTML = arr.map(x => `<option value="${x}" ${cur.includes(x) ? 'selected' : ''}>${x || label}</option>`).join('');
  opt('#dGender', d.gender || [], ''); opt('#dAge', d.age || [], ''); opt('#dPitch', d.pitch || [], ''); opt('#dStyle', d.style || [], '(bình thường)');
  if (!v.instruct) { $('#dAge').value = 'middle-aged'; $('#dPitch').value = 'low pitch'; }
  previewVoice();
}
function previewVoice() {
  const v = voiceInfo.voices.find(x => x.name === $('#voiceSel').value);
  $('#voicePrev').src = v ? `/library/voices/${encodeURIComponent(v.file)}` : '';
}
function renderVoice() {
  const v = P.voice || {};
  $$('input[name=vmode]').forEach(r => r.checked = r.value === (v.mode || 'clone'));
  $$('[data-vmode]').forEach(d => d.classList.toggle('hidden', d.dataset.vmode !== (v.mode || 'clone')));
  $('#autoInstruct').textContent = v.auto_instruct || '(viết content trước để AI đề xuất)';
  $('#speed').value = v.speed || 1; $('#speedVal').textContent = (+$('#speed').value).toFixed(2);
  $('#autoSpeed').checked = v.auto_speed ?? P.audience !== '35plus';   // 35+ mặc định giữ 0.94
  $('#speed').disabled = $('#autoSpeed').checked;   // tự chỉnh → thanh trượt chỉ hiện tốc độ đã chốt
  if (!voiceInfo.voices.length || $('#voiceSel').options.length <= 1) loadVoices();
  else {
    $('#voiceSel').value = v.voice || '';
    const cur = (v.instruct || '').split(',').map(x => x.trim());   // mô tả giọng của đúng video này (VD đặt từ làm hàng loạt)
    const pick = (id, def) => { const o = [...$(id).options].find(x => x.value && cur.includes(x.value)); $(id).value = o ? o.value : def; };
    pick('#dGender', $('#dGender').options[0]?.value || ''); pick('#dAge', 'middle-aged'); pick('#dPitch', 'low pitch'); pick('#dStyle', '');
  }
  $('#voiceScenes').innerHTML = P.scenes.map(s => `
    <div class="vrow"><b>${s.id}</b><span class="t">${esc(plain(s))}</span>
      ${s.audio_stale ? '<span class="stale">đã sửa chữ → nên đọc lại</span>' : ''}
      ${s.audio ? `<audio controls preload="none" src="${f(s.audio)}"></audio><span class="muted">${(+s.duration).toFixed(1)}s</span>` : '<span class="muted">chưa đọc</span>'}
      <button data-sid="${s.id}">🎙️ Đọc lại</button></div>`).join('');
  $$('#voiceScenes button').forEach(b => b.onclick = async () => { await saveVoice(); runJob(`/api/projects/${P.id}/tts`, {only: [b.dataset.sid]}); });
}
function voiceFromUI() {
  const mode = $$('input[name=vmode]').find(r => r.checked)?.value || 'clone';
  const instruct = ['#dGender', '#dAge', '#dPitch', '#dStyle'].map(id => $(id).value).filter(Boolean).join(', ');
  return {...P.voice, mode, voice: $('#voiceSel').value, instruct, speed: +$('#speed').value, auto_speed: $('#autoSpeed').checked};
}
async function saveVoice() {
  P.voice = voiceFromUI();
  await api(`/api/projects/${P.id}`, {method: 'PUT', json: {voice: P.voice}});
}
$$('input[name=vmode]').forEach(r => r.onchange = () => { P.voice = voiceFromUI(); renderVoice(); saveVoice(); });
['#dGender', '#dAge', '#dPitch', '#dStyle'].forEach(id => $(id).onchange = saveVoice);
$('#voiceSel').onchange = () => { previewVoice(); saveVoice(); };
$('#speed').oninput = () => $('#speedVal').textContent = (+$('#speed').value).toFixed(2);
$('#speed').onchange = saveVoice;
$('#autoSpeed').onchange = () => { $('#speed').disabled = $('#autoSpeed').checked; saveVoice(); };
$('#btnVoiceUp').onclick = async () => {
  const file = $('#vFile').files[0], name = $('#vName').value.trim();
  if (!file || !name) return alert('Nhập tên và chọn file giọng');
  const fd = new FormData(); fd.append('name', name); fd.append('ref_text', $('#vText').value); fd.append('file', file);
  const r = await api('/api/voices', {method: 'POST', body: fd});
  P.voice.voice = r.name; await loadVoices(); $('#voiceSel').value = r.name; previewVoice(); saveVoice();
};
$('#btnTTS').onclick = async () => { await saveVoice(); runJob(`/api/projects/${P.id}/tts`, {}); };
$('#btnTTSStale').onclick = async () => {
  const only = P.scenes.filter(s => !s.audio || s.audio_stale).map(s => s.id);
  if (!only.length) return alert('Không có cảnh nào cần đọc lại');
  await saveVoice(); runJob(`/api/projects/${P.id}/tts`, {only});
};

// ------------------------------------------------------------- 3. ẢNH & VIDEO
function renderMedia() {
  ratioBar($('#ratio2'));
  $('#mediaScenes').innerHTML = P.scenes.map((s, i) => {
    const items = s.items || [];
    const cands = [...(s.candidates || [])];
    items.forEach(it => { if (!cands.some(c => c.file === it.file && c.start === it.start)) cands.unshift(it); });
    s.candidates = cands;
    const isVid = items[0]?.kind === 'video';
    const sel = new Set(items.map(x => x.kind === 'video' ? x.file + '@' + x.start : x.file));
    let chosen = '';
    if (isVid) {
      const it = items[0];
      chosen = `<div class="chosen"><video controls muted preload="metadata" src="/files/${P.id}/${it.file}#t=${it.start},${(+it.start + est(s)).toFixed(2)}"></video>
        <div class="muted">Đoạn ${(+it.start).toFixed(1)}s → ${(+it.start + est(s)).toFixed(1)}s${it.crop ? ' · ✂️ đã cắt khung' : ''}<br>${it.url && it.url !== 'upload' ? `<a href="${esc(it.url)}" target="_blank">nguồn</a>` : ''}</div></div>`;
    }
    const thumbs = cands.map((c, k) => {
      const key = c.kind === 'video' ? c.file + '@' + c.start : c.file;
      const idx = items.findIndex(x => (x.kind === 'video' ? x.file + '@' + x.start : x.file) === key);
      return `<div class="thumb ${sel.has(key) ? 'sel' : ''}" data-k="${k}">
        <img loading="lazy" decoding="async" src="/thumb/${P.id}/${c.kind === 'video' ? c.thumb : c.file}"${c.kind !== 'video' ? thumbPos(c) : ''}>
        ${idx >= 0 ? `<span class="n">${idx + 1}</span>` : ''}
        <button class="crop-btn" data-crop="${esc(c.file)}" data-k="${k}" title="${c.kind === 'video' ? 'Cắt khung video (bỏ logo, chữ, viền đen…)' : 'Cắt ảnh (bỏ chữ, logo…)'}">✂️</button>
        ${c.cropped_from || c.crop ? '<span class="cut">đã cắt</span>' : ''}
        ${c.rejected ? '<span class="cut" style="background:#b91c1c" title="Claude thấy ảnh này sai người hoặc không hợp nội dung">AI loại</span>' : ''}
        ${/^ai-/.test(c.src || '') ? '<span class="cut" style="background:#6d28d9" title="Hình minh họa do AI tạo">🤖 AI</span>' : ''}
        ${c.kind === 'video' ? `<span class="t">${(+c.start).toFixed(1)}s</span>` : ''}</div>`;
    }).join('');
    $('#btnMarks').classList.toggle('hidden', effLayout() !== 'drama');
    $('#btnFreeze').classList.toggle('hidden', effLayout() !== 'analysis');
    const fzTool = effLayout() === 'analysis' && s.freeze && isVid
      ? `<div class="fztool"><button data-act="fzedit">✏️ Chỉnh chỗ vẽ trên khung dừng</button>
         <span class="muted small">${s.freeze_pos ? (s.freeze_pos.manual ? 'bạn đã chỉnh tay' : s.freeze_pos.ai ? `AI: ${esc(s.freeze_pos.why || '')}` : 'chưa có AI đặt chỗ vẽ') : 'chưa đặt chỗ vẽ – bấm 🔍 AI đặt lại chỗ vẽ'}</span>
         <div class="fzbox"></div></div>` : '';
  const sw = (P.genre === 'history' || (P.sport === 'history' && !['news', 'brand'].includes(P.genre))
      || (P.sport === 'baseball' && ['sports', 'biography'].includes(P.genre || 'sports'))) ? 2.5 : 3;   // lịch sử / bóng chày đổi ảnh nhanh hơn
    const need = s.kind === 'image' ? Math.max(1, Math.round(est(s) / sw)) : 1;
    const vres = (s.video_results || []).map(r => `<a data-url="${esc(r.url)}" title="${esc(r.title)}">▶ ${esc(r.title.slice(0, 40))} (${Math.round(r.duration || 0)}s)</a>`).join('');
    return `<div class="mscene" data-i="${i}" data-sid="${s.id}">
      <div class="top"><b>${s.id}</b><span class="tag ${s.kind}" data-act="kind">${s.kind === 'video' ? '🎞 Video' : '🖼 Ảnh'}</span>
        <span class="text">${esc(plain(s))}</span><span class="muted">~${est(s).toFixed(1)}s · ${s.kind === 'image' ? `cần ${need} ảnh (${(est(s) / need).toFixed(1)}s/ảnh)` : '1 đoạn video'}</span></div>
      ${chosen}${typeof fzTool === 'string' ? fzTool : ''}
      ${['fullscreen', 'fullscreen_plain', 'journey', 'tactics', 'analysis', 'dohyo'].includes(effLayout()) && s.kind !== 'video' && !(s.bout && s.bout.phase) ? `<div class="fittool small" title="Ảnh ngang 16:9 cắt thành khung dọc sẽ mất 2 bên. Lia máy: ảnh vẫn tràn màn hình nhưng trượt ngang để thấy hết">🎥 Ảnh ngang:
        <select data-act="fit"><option value="">Tự động (rộng / nhiều người → lia máy)</option><option value="pan" ${s.fit === 'pan' ? 'selected' : ''}>Luôn lia máy</option><option value="fill" ${s.fit === 'fill' ? 'selected' : ''}>Cắt tràn, không lia</option></select></div>` : ''}
      <div class="thumbs">${thumbs || (s.bout && s.bout.phase && effLayout() === 'dohyo' ? '<span class="muted">⚪ Cảnh võ đài – tool tự vẽ, không cần ảnh</span>' : '') || (s.media_error ? `<span class="auto-err">⚠️ ${esc(s.media_error)}</span>` : '<span class="muted">Chưa có ảnh/video</span>')}</div>
      <div class="mtools">
        <input class="q" placeholder="Từ khóa khác..." value="${esc(s.kind === 'video' ? s.video_query : s.image_query)}">
        <button data-act="search">🔎 Tìm lại</button>
        ${s.kind === 'video' ? `<input class="url" placeholder="Hoặc dán link YouTube / TikTok / X / Facebook..."><button data-act="url">Dùng link</button>` : ''}
        <label class="btn"><input type="file" class="up hidden" accept="image/*,video/*"><button data-act="upload">⬆ Tải lên</button></label>
        <button data-ai="image" title="Antigravity tạo 1 ảnh minh họa cho cảnh này (1–3 phút)">🤖 Ảnh AI</button>
        <button data-ai="video" title="Antigravity tạo 1 video minh họa – chỉ được khi Antigravity đã cài plugin tạo video; không được thì tool tạo ảnh">🎬 Video AI</button>
      </div>
      ${vres ? `<div class="vres">Video khác: ${vres}</div>` : ''}
    </div>`;
  }).join('');
  $$('#mediaScenes .mscene').forEach(el => {
    const i = +el.dataset.i, sid = el.dataset.sid, s = P.scenes[i];
    el.querySelectorAll('.crop-btn').forEach(b => b.onclick = e => {
      e.stopPropagation();
      const c = (s.candidates || [])[+b.dataset.k] || (s.candidates || []).find(x => x.file === b.dataset.crop);
      if (c && c.kind === 'video') openCrop(sid, c.file, !!c.crop, c);
      else openCrop(sid, b.dataset.crop, !!(c && c.cropped_from));
    });
    const fit = el.querySelector('[data-act=fit]');
    if (fit) fit.onchange = async () => { s.fit = fit.value; await saveScript(); };
    const fzb = el.querySelector('[data-act=fzedit]');
    if (fzb) fzb.onclick = () => openFreezeEditor(el.querySelector('.fzbox'), s);
    el.querySelectorAll('.thumb').forEach(t => t.onclick = async () => {
      P = Object.assign(await api(`/api/projects/${P.id}/scenes/${sid}/pick`, {method: 'POST', json: {index: +t.dataset.k}}), {job: P.job});
      renderMedia();
    });
    el.querySelector('[data-act=kind]').onclick = async () => {
      s.kind = s.kind === 'video' ? 'image' : 'video'; s.locked_kind = true;
      await saveScript(); runJob(`/api/projects/${P.id}/media`, {only: [sid]});
    };
    el.querySelector('[data-act=search]').onclick = async () => {
      const q = el.querySelector('.q').value.trim();
      if (s.kind === 'video') s.video_query = q; else s.image_query = q;
      await saveScript(); runJob(`/api/projects/${P.id}/media`, {only: [sid], query: q});
    };
    el.querySelectorAll('[data-ai]').forEach(b => b.onclick = () => {
      const note = prompt(`Muốn ${b.dataset.ai === 'video' ? 'video' : 'ảnh'} AI như thế nào? (tiếng Việt được, để trống = AI tự làm theo lời của cảnh)\nAI không vẽ mặt người thật; hình có nhãn AI nhỏ.`, '');
      if (note !== null) runJob(`/api/projects/${P.id}/scenes/${sid}/ai`, {kind: b.dataset.ai, note});
    });
    const ub = el.querySelector('[data-act=url]');
    if (ub) ub.onclick = () => { const u = el.querySelector('.url').value.trim(); if (u) runJob(`/api/projects/${P.id}/media`, {only: [sid], url: u}); };
    vresBind(el, sid);
    const up = el.querySelector('.up');
    el.querySelector('[data-act=upload]').onclick = e => { e.preventDefault(); up.click(); };
    up.onchange = async () => {
      const fd = new FormData(); fd.append('file', up.files[0]);
      const r = await api(`/api/projects/${P.id}/scenes/${sid}/upload`, {method: 'POST', body: fd});
      if (r.status === 'running') { showJob(r); startPoll(); } else { P = Object.assign(r, {job: P.job}); renderMedia(); }
    };
  });
}
// ---- khung cắt ảnh
const CROP = {sid: null, file: null, box: null, ratio: null, video: null};
async function openCrop(sid, file, isCropped, video = null) {
  CROP.sid = sid; CROP.file = file; CROP.video = video;
  $('#cropTitle').textContent = video ? '✂️ Cắt khung video' : '✂️ Cắt ảnh';
  $('#cropReset').textContent = video ? '↺ Bỏ cắt (dùng cả khung)' : '↺ Về ảnh gốc';
  try { const st = await api('/api/settings'); CROP.ratio = 1080 / (+st.media_height || 680); } catch { CROP.ratio = 1080 / 680; }
  const lay0 = effLayout();
  if (['sports', 'general'].includes(lay0) && (P.genre === 'history' || P.sport === 'history')) CROP.ratio = 1080 / 824;   // bố cục lịch sử
  else if (lay0 === 'sports' && P.sport === 'horse') CROP.ratio = 1080 / 724;   // bố cục đua ngựa
  // toàn màn hình (boxing / Shorts Nhật): khung cắt đúng tỉ lệ video xuất ra 9:16 → bạn tự chọn chỗ có nhân vật
  const fs = ['fullscreen', 'fullscreen_plain', 'journey', 'tactics', 'analysis', 'dohyo'].includes(lay0);
  if (fs) { CROP.ratio = 1080 / 1920; $('#cropLock').checked = true; }
  const sc0 = P.scenes.find(x => x.id === sid);
  $('#cropGuide').classList.toggle('hidden', !fs);
  $('#cropGuide').classList.toggle('title', lay0 === 'fullscreen' && P.scenes[0] === sc0);
  $('#cropHint').textContent = fs
    ? 'Khung = đúng màn hình video xuất ra (dọc 9:16). Kéo khung tới chỗ có nhân vật · kéo 4 góc để phóng to / thu nhỏ. '
      + 'Vùng gạch chéo ở giữa là chỗ hiện chữ (tiêu đề / phụ đề) – tránh để mặt nhân vật nằm dưới chữ.'
    : 'Kéo khung để chọn vùng giữ lại · kéo 4 góc để phóng to / thu nhỏ · phần mờ sẽ bị cắt bỏ.';
  if (effLayout() === 'korea') {
    let hk = 1140;
    try { hk = Math.max(700, Math.min(1500, +(await api('/api/settings')).media_height_korea || 1140)); } catch {}
    const sc = P.scenes.find(x => x.id === sid);
    CROP.ratio = sc && sc.split ? 537 / hk : 1080 / hk;   // theo chiều cao khung bố cục Hàn (nửa khung khi chia đôi)
  }
  $('#cropReset').classList.toggle('hidden', !isCropped);
  const img = $('#cropImg');
  img.onload = () => {
    const W = img.clientWidth, H = img.clientHeight;
    // khung mặc định: lớn nhất có thể theo tỉ lệ khung video, nằm giữa ảnh
    let w = W, h = W / CROP.ratio;
    if (h > H) { h = H; w = H * CROP.ratio; }
    CROP.box = {x: (W - w) / 2, y: (H - h) / 2, w, h};
    const vc = CROP.video && CROP.video.crop;   // video đã cắt → mở lại đúng vùng đã chọn
    if (vc) CROP.box = {x: vc.x * W, y: vc.y * H, w: vc.w * W, h: vc.h * H};
    drawCrop();
  };
  // ảnh đã cắt → mở lại ảnh gốc để cắt lại
  if (video) {
    // khung hình lớn của video tại đoạn đang chọn (ảnh nhỏ thì khó chọn vùng)
    let fr = video.thumb;
    try { fr = (await api(`/api/projects/${P.id}/scenes/${sid}/vframe`, {method: 'POST', json: {file: video.file, start: video.start}})).file; } catch {}
    img.src = `/files/${P.id}/${fr}?v=${Date.now() % 1e7}`;
  } else {
    const cand = P.scenes.find(x => x.id === sid)?.candidates?.find(c => c.file === file);
    img.src = `/files/${P.id}/${cand?.cropped_from || file}?v=${Date.now() % 1e7}`;
  }
  $('#cropModal').classList.remove('hidden');
}
function drawCrop() {
  const b = CROP.box, el = $('#cropBox');
  el.style.left = b.x + 'px'; el.style.top = b.y + 'px'; el.style.width = b.w + 'px'; el.style.height = b.h + 'px';
}
(function cropDrag() {
  let mode = null, sx = 0, sy = 0, start = null;
  const stage = $('#cropStage');
  const pt = e => { const r = stage.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
  stage.addEventListener('pointerdown', e => {
    if (!CROP.box) return;
    const h = e.target.dataset && e.target.dataset.h;
    if (!h && e.target.id !== 'cropBox') return;
    mode = h || 'move'; [sx, sy] = pt(e); start = {...CROP.box};
    stage.setPointerCapture(e.pointerId); e.preventDefault();
  });
  stage.addEventListener('pointermove', e => {
    if (!mode) return;
    const [x, y] = pt(e), dx = x - sx, dy = y - sy;
    const W = $('#cropImg').clientWidth, H = $('#cropImg').clientHeight, MIN = 40;
    let b = {...start};
    if (mode === 'move') {
      b.x = Math.min(Math.max(0, start.x + dx), W - b.w);
      b.y = Math.min(Math.max(0, start.y + dy), H - b.h);
    } else {
      const left = mode.includes('w'), top = mode.includes('n');
      // điểm neo = góc đối diện
      const ax = left ? start.x + start.w : start.x, ay = top ? start.y + start.h : start.y;
      let w = Math.max(MIN, left ? ax - (start.x + dx) : start.w + dx);
      let h = Math.max(MIN, top ? ay - (start.y + dy) : start.h + dy);
      if ($('#cropLock').checked) { if (w / h > CROP.ratio) w = h * CROP.ratio; else h = w / CROP.ratio; }
      w = Math.min(w, left ? ax : W - ax); h = Math.min(h, top ? ay : H - ay);
      if ($('#cropLock').checked) { if (w / h > CROP.ratio) w = h * CROP.ratio; else h = w / CROP.ratio; }
      b = {x: left ? ax - w : ax, y: top ? ay - h : ay, w, h};
    }
    CROP.box = b; drawCrop();
  });
  const end = () => { mode = null; };
  stage.addEventListener('pointerup', end); stage.addEventListener('pointercancel', end);
})();
$('#cropLock').onchange = () => {
  if (!$('#cropLock').checked || !CROP.box) return;
  const b = CROP.box, cx = b.x + b.w / 2, cy = b.y + b.h / 2;
  let w = b.w, h = w / CROP.ratio;
  if (h > b.h) { h = b.h; w = h * CROP.ratio; }
  CROP.box = {x: cx - w / 2, y: cy - h / 2, w, h}; drawCrop();
};
$('#cropClose').onclick = () => $('#cropModal').classList.add('hidden');
$('#cropModal').onclick = e => { if (e.target.id === 'cropModal') $('#cropModal').classList.add('hidden'); };
$('#cropSave').onclick = async () => {
  const img = $('#cropImg'), W = img.clientWidth, H = img.clientHeight, b = CROP.box;
  P = Object.assign(await api(`/api/projects/${P.id}/scenes/${CROP.sid}/crop`, {method: 'POST',
    json: {file: CROP.file, kind: CROP.video ? 'video' : 'image', x: b.x / W, y: b.y / H, w: b.w / W, h: b.h / H}}), {job: P.job});
  $('#cropModal').classList.add('hidden');
  renderMedia();
};
$('#cropReset').onclick = async () => {
  P = Object.assign(await api(`/api/projects/${P.id}/scenes/${CROP.sid}/uncrop`, {method: 'POST', json: {file: CROP.file, kind: CROP.video ? 'video' : 'image'}}), {job: P.job});
  $('#cropModal').classList.add('hidden');
  renderMedia();
};

function vresBind(el, sid) {
  el.querySelectorAll('.vres a').forEach(a => a.onclick = () => runJob(`/api/projects/${P.id}/media`, {only: [sid], url: a.dataset.url}));
}
$('#btnMarks').onclick = () => runJob(`/api/projects/${P.id}/marks`, {});
$('#btnFreeze').onclick = () => runJob(`/api/projects/${P.id}/freeze`, {});

// 🔍 kéo chỉnh chỗ vẽ (vòng tròn / đường / mũi tên / vùng) trên khung hình dừng – tọa độ 0–1 của khung dọc 1080×1920
function openFreezeEditor(box, s) {
  if (!s.freeze_pos || !(s.freeze_pos.marks || []).length) {
    box.innerHTML = '<p class="muted small">Chưa có chỗ vẽ – bấm “🔍 AI đặt lại chỗ vẽ” (hoặc xuất video, tool tự tìm) rồi chỉnh ở đây.</p>';
    return;
  }
  const marks = JSON.parse(JSON.stringify(s.freeze_pos.marks));
  const CW = 300, CH = 533;
  box.innerHTML = `<div style="display:flex;gap:12px;flex-wrap:wrap;margin-top:8px">
    <canvas width="${CW}" height="${CH}" style="border-radius:8px;touch-action:none;cursor:crosshair;background:#000"></canvas>
    <div style="min-width:220px"><p class="muted small">Kéo các chấm tròn để dời chỗ vẽ. Bỏ tích = không vẽ cái đó.</p>
    ${marks.map((m, k) => `<label class="check"><input type="checkbox" data-m="${k}" ${m.found ? 'checked' : ''}> ${k + 1}. ${{ring: '⭕ vòng tròn', line: '📏 đường đo', arrow: '➜ mũi tên', zone: '🟨 vùng'}[m.type]} ${esc(m.label || '')}</label>`).join('')}
    <div style="margin-top:8px"><button class="primary" data-act="fzsave">💾 Lưu chỗ vẽ</button> <button data-act="fzclose">Đóng</button></div></div></div>`;
  const cv = box.querySelector('canvas'), ctx = cv.getContext('2d');
  const img = new Image();
  img.onload = draw;
  img.src = `/api/projects/${P.id}/freeze_frame/${s.id}?t=${Date.now()}`;
  const col = m => ({gold: '#ffd246', white: '#fff', red: '#f03c3c', cyan: '#5adcff', green: '#5ae678'}[m.color] || '#ffd246');
  function handles() {
    const out = [];
    marks.forEach((m, k) => {
      if (m.type === 'ring') { out.push([k, 'c', m.x * CW, m.y * CH]); out.push([k, 'r', (m.x + m.r) * CW, m.y * CH]); }
      else if (m.type === 'zone') { out.push([k, 'c', m.x * CW, m.y * CH]); out.push([k, 'e', (m.x + m.rx) * CW, (m.y + m.ry) * CH]); }
      else { out.push([k, 'a', m.x0 * CW, m.y0 * CH]); out.push([k, 'b', m.x1 * CW, m.y1 * CH]); }
    });
    return out;
  }
  function draw() {
    ctx.clearRect(0, 0, CW, CH);
    if (img.complete && img.naturalWidth) ctx.drawImage(img, 0, 0, CW, CH);
    marks.forEach(m => {
      ctx.globalAlpha = m.found ? 1 : 0.35;
      ctx.strokeStyle = col(m); ctx.fillStyle = col(m); ctx.lineWidth = 3;
      ctx.beginPath();
      if (m.type === 'ring') ctx.arc(m.x * CW, m.y * CH, m.r * CW, 0, 7);
      else if (m.type === 'zone') ctx.ellipse(m.x * CW, m.y * CH, m.rx * CW, m.ry * CH, 0, 0, 7);
      else { ctx.moveTo(m.x0 * CW, m.y0 * CH); ctx.lineTo(m.x1 * CW, m.y1 * CH); }
      ctx.stroke();
      if (m.label) { ctx.font = 'bold 13px sans-serif'; const p = m.type === 'ring' || m.type === 'zone' ? [m.x * CW, m.y * CH - (m.r || m.ry || 0) * CW - 6] : [(m.x0 + m.x1) / 2 * CW, (m.y0 + m.y1) / 2 * CH - 8]; ctx.fillText(m.label, p[0] - 20, p[1]); }
    });
    ctx.globalAlpha = 1;
    handles().forEach(([k, , x, y]) => { ctx.beginPath(); ctx.arc(x, y, 6, 0, 7); ctx.fillStyle = '#fff'; ctx.fill(); ctx.strokeStyle = '#000'; ctx.lineWidth = 2; ctx.stroke(); });
  }
  let drag = null;
  const at = e => { const r = cv.getBoundingClientRect(); return [(e.clientX - r.left) * CW / r.width, (e.clientY - r.top) * CH / r.height]; };
  cv.onpointerdown = e => {
    const [x, y] = at(e);
    let best = null, bd = 18;
    handles().forEach(h => { const d = Math.hypot(h[2] - x, h[3] - y); if (d < bd) { bd = d; best = h; } });
    if (best) { drag = best; cv.setPointerCapture(e.pointerId); }
  };
  cv.onpointermove = e => {
    if (!drag) return;
    const [x, y] = at(e), m = marks[drag[0]], cl = v => Math.max(0, Math.min(1, v));
    const nx = cl(x / CW), ny = cl(y / CH);
    if (drag[1] === 'c') { m.x = nx; m.y = ny; }
    else if (drag[1] === 'r') m.r = Math.max(0.03, Math.min(0.25, Math.hypot(nx - m.x, (ny - m.y) * CH / CW)));
    else if (drag[1] === 'e') { m.rx = Math.max(0.05, Math.min(0.45, Math.abs(nx - m.x))); m.ry = Math.max(0.05, Math.min(0.45, Math.abs(ny - m.y))); }
    else if (drag[1] === 'a') { m.x0 = nx; m.y0 = ny; } else { m.x1 = nx; m.y1 = ny; }
    if (!m.found) { m.found = true; const c = box.querySelector(`[data-m="${drag[0]}"]`); if (c) c.checked = true; }
    draw();
  };
  cv.onpointerup = () => { drag = null; };
  box.querySelectorAll('[data-m]').forEach(c => c.onchange = () => { marks[+c.dataset.m].found = c.checked; draw(); });
  box.querySelector('[data-act=fzsave]').onclick = async () => {
    s.freeze_pos = Object.assign({}, s.freeze_pos, {marks});
    await saveScript();
    renderMedia();
  };
  box.querySelector('[data-act=fzclose]').onclick = () => { box.innerHTML = ''; };
}
$('#btnMedia').onclick = () => {
  if (P.scenes.some(s => s.items?.length) && !confirm('Tìm lại toàn bộ? Ảnh/video đã chọn sẽ bị thay.')) return;
  if (!P.scenes.every(s => s.audio)) alert('Mẹo: nên đọc giọng trước để tool biết chính xác mỗi cảnh dài bao nhiêu giây.');
  runJob(`/api/projects/${P.id}/media`, {});
};

function thumbPos(c) {     // ô xem trước cắt giống lúc xuất video: theo chỗ AI khoanh, không có thì theo mặt
  let x, y;
  if (Array.isArray(c.focus) && c.focus.length === 4) { x = (c.focus[0] + c.focus[2]) / 2; y = c.focus[1] + (c.focus[3] - c.focus[1]) * 0.35; }
  else if (c.fx != null) { x = c.fx; y = c.fy - 0.12; }
  else return '';
  return ` style="object-position:${Math.round(Math.min(1, Math.max(0, x)) * 100)}% ${Math.round(Math.min(1, Math.max(0, y)) * 100)}%"`;
}
$('#btnFixImg').onclick = () => runJob(`/api/projects/${P.id}/fiximg`, {});

// ------------------------------------------------------------- 4. XUẤT
async function loadBgm() {
  const list = await api('/api/bgm');
  const cur = P.bgm?.file ?? '';
  const mine = list.filter(x => !x.endsWith('(tool).m4a'));
  $('#bgmSel').innerHTML = `<option value="__auto__">🎵 Tự chọn (theo ⚙️ Cài đặt → Nhạc nền mặc định)</option>
    ${mine.length ? `<option value="__mine__">📁 Nhạc của tôi – bài ngẫu nhiên (${mine.length} bài)</option>` : ''}
    <option value="">— Không dùng nhạc nền —</option>` +
    list.map(x => `<option value="${esc(x)}">${x.endsWith('(tool).m4a') ? '🎼 ' : '📁 '}${esc(x.replace(' (tool).m4a', ''))}</option>`).join('');
  $('#bgmSel').value = cur;
  const real = ['__auto__', '__mine__'].includes(cur) ? (P.bgm_resolved || '') : cur;
  $('#bgmPrev').src = real ? `/library/bgm/${encodeURIComponent(real)}` : '';
  $('#bgmHint').textContent = ['__auto__', '__mine__'].includes(cur)
    ? (real ? `Video này sẽ dùng: ${real.replace(' (tool).m4a', '')}${real.endsWith('(tool).m4a') ? '. Nhạc do tool tự soạn, không bản quyền.' : ' (nhạc của bạn).'}`
            : 'Nhạc đang được soạn lần đầu (khoảng 2 phút), mở lại tab này sau ít phút.')
    : (list.some(x => x.endsWith('(tool).m4a')) ? '🎼 = nhạc tool tự soạn (không bản quyền) · 📁 = nhạc bạn upload' : '');
}
// ------------------------------------------------------------- 5. TIKTOK
function tkTagsText() { return (P.tiktok?.hashtags || []).filter(t => t.on).map(t => t.tag).join(' '); }
function tkCompose() {
  const t = P.tiktok || {};
  $('#tkFinal').value = (t.caption || '') + '\n\n' + tkTagsText();
  tkCount();
}
function tkCount() {
  const n = [...$('#tkFinal').value].length, tags = (P.tiktok?.hashtags || []).filter(t => t.on).length;
  $('#tkCount').textContent = `${n} ký tự · ${tags}/5 hashtag${isFb(P) ? '' : ' (TikTok cho tối đa 4000 ký tự, tối đa 5 hashtag)'}`
    + (tags > 5 ? (isFb(P) ? ' ⚠️ Quá 5 hashtag: nên tắt bớt' : ' ⚠️ Quá 5 hashtag: TikTok chỉ nhận 5, hãy tắt bớt') : '');
}
function renderTiktok() {
  const t = P.tiktok;
  $('#btnTiktok').textContent = t ? '🔁 Tạo bộ khác' : '✨ Tạo title & hashtag';
  $('#tkBody').classList.toggle('hidden', !t);
  if (!t) return;
  $('#tkCaps').innerHTML = (t.captions || []).map((c, i) => `<div class="cap ${c.ja === t.caption ? 'sel' : ''}" data-i="${i}">
      <div><div class="ja">${esc(c.ja)}</div><div class="vi">${esc(c.vi || '')}</div></div></div>`).join('');
  $$('#tkCaps .cap').forEach(el => el.onclick = () => { t.caption = t.captions[+el.dataset.i].ja; saveTiktok(); renderTiktok(); });
  const groupVi = {big: 'rộng', mid: 'chủ đề', niche: 'cụ thể', discover: 'đề xuất',
    sport: '① tên môn', pro: '② môn chuyên nghiệp', category: '① môn / thể loại', topic: '② giải / đội / chủ đề', person: '③ nhân vật chính', angle: '④ kiểu video', community: '⑤ nhóm fan'};
  $('#tkTags').innerHTML = (t.hashtags || []).map((h, i) => `<span class="chip ${h.on ? 'on' : 'off'} ${h.group || ''}" data-i="${i}"
      title="${esc((groupVi[h.group] || '') + (h.vi ? ' · ' + h.vi : ''))}">${esc(h.tag)}<small>${esc(h.vi || '')}</small></span>`).join('');
  $$('#tkTags .chip').forEach(el => el.onclick = () => { const h = t.hashtags[+el.dataset.i]; h.on = !h.on; saveTiktok(); renderTiktok(); });
  const copyRow = (x) => `<div class="cap"><div><div class="ja">${esc(x.text).replace(/\n/g, '<br>')}</div><div class="vi">${esc(x.vi || '')}</div></div>
      <button class="soft small" data-copy="${esc(x.text)}">📋 Copy</button></div>`;
  $('#tkPins').innerHTML = (t.pinned || []).map(copyRow).join('') || '<span class="muted">Bấm “🔁 Tạo bộ khác” để có gợi ý bình luận ghim.</span>';
  $('#tkCovers').innerHTML = (t.covers || []).map(copyRow).join('') || '<span class="muted">Bấm “🔁 Tạo bộ khác” để có gợi ý chữ ảnh bìa.</span>';
  $$('#tkPins [data-copy], #tkCovers [data-copy]').forEach(b => b.onclick = async () => {
    await navigator.clipboard.writeText(b.dataset.copy); b.textContent = '✅ Đã copy'; setTimeout(() => b.textContent = '📋 Copy', 1500);
  });
  const ko = P.lang === 'ko', old = P.audience === '35plus';
  $('#tkTime').innerHTML = old
    ? `${ko ? '🇰🇷' : '🇯🇵'} Khán giả 35+: <b>21:00–23:00</b> (xem sau khi xong việc nhà, đông nhất) · <b>12:00–13:00</b> (nghỉ trưa) · <b>7:00–8:30</b> (đi làm).
       Cuối tuần: <b>9:00–11:00</b> sáng.<br>• Đăng đều 1 khung giờ để người theo dõi quen.
       • Giữ 1 chủ đề kênh (VD “huyền thoại bóng chày Showa–Heisei”) để ${isFb(P) ? 'Facebook' : 'TikTok'} học đúng nhóm khán giả.${isFb(P) ? '' : `
       • Muốn chắc chắn tới người 35+: dùng <b>TikTok Promote</b> (trả phí ít) chọn độ tuổi 35–44, 45–54, 55+ cho vài video đầu.`}`
    : `${ko ? '🇰🇷' : '🇯🇵'} <b>18:00–19:00</b> (tan học, tan làm) · <b>21:00–23:00</b> (đông nhất) · <b>12:00–13:00</b> (nghỉ trưa).<br>
       • Đăng đều 1 khung giờ · giữ 1 chủ đề kênh để ${isFb(P) ? 'Facebook' : 'TikTok'} học đúng nhóm khán giả.`;
  tkCompose();
}
async function saveTiktok() { await api(`/api/projects/${P.id}`, {method: 'PUT', json: {tiktok: P.tiktok}}); }
$('#btnTiktok').onclick = () => runJob(`/api/projects/${P.id}/tiktok`, {});
$('#btnAddTag').onclick = () => {
  const v = $('#tkNewTag').value.trim().replace(/\s+/g, '');
  if (!v) return;
  const tag = '#' + v.replace(/^#+/, '');
  if (!P.tiktok.hashtags.some(h => h.tag === tag)) P.tiktok.hashtags.push({tag, group: '', vi: '', on: true});
  $('#tkNewTag').value = ''; saveTiktok(); renderTiktok();
};
$('#tkFinal').oninput = tkCount;
async function copyText(text, btn) {
  try { await navigator.clipboard.writeText(text); }
  catch { const ta = document.createElement('textarea'); ta.value = text; document.body.appendChild(ta); ta.select(); document.execCommand('copy'); ta.remove(); }
  const old = btn.textContent; btn.textContent = '✅ Đã copy'; setTimeout(() => btn.textContent = old, 1200);
}
$('#btnCopyAll').onclick = e => copyText($('#tkFinal').value, e.target);
$('#btnCopyCap').onclick = e => copyText($('#tkFinal').value.split('\n\n')[0], e.target);
$('#btnCopyTags').onclick = e => copyText(tkTagsText(), e.target);

function renderRender() {
  loadBgm();
  const vol = Math.round((P.bgm?.volume ?? 0.15) * 100);
  $('#bgmVol').value = vol; $('#bgmVolVal').textContent = vol;
  $('#output').innerHTML = P.output ? `<div class="card"><h3>Video đã xuất</h3>
    <video controls src="${f(P.output)}"></video>
    <button class="primary" id="btnReveal">📂 Mở thư mục chứa video</button>
    <a href="/files/${P.id}/${P.output}" download><button>⬇ Tải video</button></a>
    <button class="ghost" id="btnCopyPath">📋 Copy đường dẫn</button>
    <p class="hint">Video đã nằm sẵn trên máy: <code id="outPath">projects/${P.id}/${esc(P.output)}</code><br>
      Trình duyệt báo “Tổ chức của bạn đã chặn tệp này” (máy / trình duyệt do công ty quản lý) → bấm <b>📂 Mở thư mục chứa video</b>
      rồi kéo file video lên ${isFb(P) ? 'Facebook' : 'TikTok'}, không cần tải qua trình duyệt.</p></div>` : '';
  if (P.output) {
    $('#btnReveal').onclick = async () => {
      try { const r = await api(`/api/projects/${P.id}/reveal`, {method: 'POST'}); $('#outPath').textContent = r.path; }
      catch (e) { alert(e.message || e); }
    };
    $('#btnCopyPath').onclick = async () => {
      let path = $('#outPath').textContent;
      try { path = (await api(`/api/projects/${P.id}/reveal?dry=1`, {method: 'POST'})).path || path; } catch {}
      try { await navigator.clipboard.writeText(path); $('#btnCopyPath').textContent = '✅ Đã copy'; } catch { prompt('Đường dẫn video:', path); }
    };
  }
}
async function saveBgm() {
  P.bgm = {file: $('#bgmSel').value, volume: +$('#bgmVol').value / 100};
  await api(`/api/projects/${P.id}`, {method: 'PUT', json: {bgm: P.bgm}});
  P = Object.assign(await api(`/api/projects/${P.id}`), {job: P.job});
  loadBgm();
}
$('#bgmSel').onchange = saveBgm;
$('#bgmVol').oninput = () => { $('#bgmVolVal').textContent = $('#bgmVol').value; $('#bgmPrev').volume = $('#bgmVol').value / 100; };
$('#bgmVol').onchange = saveBgm;
async function uploadBgm(files) {   // upload nhiều bài một lúc → trả về tên các bài
  const names = [];
  for (const file of files) { const fd = new FormData(); fd.append('file', file); names.push((await api('/api/bgm', {method: 'POST', body: fd})).name); }
  return names;
}
$('#bgmFile').onchange = async () => {
  const names = await uploadBgm([...$('#bgmFile').files]); if (!names.length) return;
  P.bgm = {...(P.bgm || {}), file: names.length > 1 ? '__mine__' : names[0]}; await loadBgm(); $('#bgmSel').value = P.bgm.file; saveBgm();
};
$('#btnRender').onclick = async () => { await saveBgm(); runJob(`/api/projects/${P.id}/render`, {}); };

// ------------------------------------------------------------- job
async function runJob(url, body) {
  const j = await api(url, {method: 'POST', json: body});
  showJob(j); startPoll();
}
function showJob(j) {
  const box = $('#jobBox');
  if (!j || j.status === 'idle') { box.classList.add('hidden'); return; }
  box.classList.remove('hidden');
  box.classList.toggle('err', j.status === 'error');
  box.classList.toggle('done', j.status === 'done');
  $('#jobBar').style.width = Math.round((j.progress || 0) * 100) + '%';
  const lines = j.log || [];
  const last = (lines[lines.length - 1] || '').replace(/^\[[\d:]+\]\s*/, '');
  $('#jobLast').textContent = j.status === 'error' ? '⚠️ ' + (j.error || last) : last || 'Đang chạy...';
  $('#jobLog').textContent = lines.join('\n');
  $('#jobLog').scrollTop = 1e9;
  $$('#proj button.primary, #btnRegen').forEach(b => { b.disabled = j.status === 'running'; });
}
function startPoll() {
  clearInterval(pollTimer);
  const id = P.id;
  watchJob(id);
  pollTimer = setInterval(async () => {
    if (!P || P.id !== id) return clearInterval(pollTimer);
    const j = await api(`/api/projects/${id}/job`);
    if (!P || P.id !== id) return;        // vừa mở video khác / đổi chế độ trong lúc hỏi
    showJob(j);
    if (j.status !== 'running') {
      clearInterval(pollTimer);
      await openProject(id, true);
      if (j.status === 'done' && j.name === 'script') setTab('script');
      if (j.status === 'done' && j.name === 'tiktok') setTab('tiktok');
    }
  }, 1500);
}

// ------------------------------------------------------------- 🔔 thông báo khi xong việc
const JOB_MSG = {
  script: ['✍️', 'Đã viết xong content', 'Vào bước 1 để đọc & duyệt'],
  tts: ['🎙️', 'Đã đọc xong giọng', 'Vào bước 2 để nghe thử'],
  media: ['🖼️', 'Đã tìm xong ảnh & video', 'Vào bước 3 để xem lại'],
  render: ['🎬', 'Đã xuất xong video!', 'Vào bước 4 để xem & tải video'],
  tiktok: ['#️⃣', 'Đã tạo xong title & hashtag', 'Vào bước 5 để copy đi đăng'],
};
const JOB_TAB = {script: 'script', tts: 'voice', media: 'media', render: 'render', tiktok: 'tiktok'};
const WATCH = new Set();
let watchTimer = null;
function watchJob(pid) {
  WATCH.add(pid);
  if (!watchTimer) watchTimer = setInterval(checkWatch, 2000);
}
async function checkWatch() {
  for (const pid of [...WATCH]) {
    let j;
    try { j = await (await fetch(`/api/projects/${pid}/job`)).json(); } catch { continue; }
    if (j.status === 'running') continue;
    WATCH.delete(pid);
    if (j.status !== 'done' && j.status !== 'error') continue;
    const title = (PROJECTS.find(p => p.id === pid) || (P && P.id === pid ? P : {})).title || 'Video của bạn';
    const m = JOB_MSG[j.name] || ['✅', 'Đã xong', ''];
    if (j.status === 'done') {
      notify(m[0], m[1], `${title} · ${m[2]}`, 'ok', () => openProject(pid).then(() => setTab(JOB_TAB[j.name] || 'script')));
    } else {
      notify('⚠️', 'Có lỗi: ' + m[1].replace('Đã ', '').replace(' xong', ''), `${title} · ${(j.error || '').slice(0, 120)}`, 'err',
             () => openProject(pid));
    }
    loadList();
  }
  if (!WATCH.size) { clearInterval(watchTimer); watchTimer = null; }
}

// tiếng "ting ting" (tự tạo, không cần file)
function chime(ok = true) {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    (ok ? [880, 1320] : [440, 330]).forEach((f, i) => {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.frequency.value = f; o.type = 'sine';
      const t = ctx.currentTime + i * 0.18;
      g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.25, t + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, t + 0.5);
      o.connect(g).connect(ctx.destination); o.start(t); o.stop(t + 0.55);
    });
    setTimeout(() => ctx.close(), 1500);
  } catch {}
}

// tên tab nhấp nháy khi bạn đang ở tab khác
const BASE_TITLE = document.title;
let flashTimer = null;
function flashTitle(text) {
  clearInterval(flashTimer);
  let on = false;
  flashTimer = setInterval(() => { document.title = (on = !on) ? text : BASE_TITLE; }, 1000);
  document.title = text;
}
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) { clearInterval(flashTimer); document.title = BASE_TITLE; }
});

function notify(icon, title, body, kind = 'ok', onClick = null) {
  chime(kind !== 'err');
  // hộp thông báo trong trang
  const t = document.createElement('div');
  t.className = 'toast ' + kind;
  t.innerHTML = `<span class="ic">${icon}</span><div><b>${esc(title)}</b><small>${esc(body)}</small></div><button class="x" title="Đóng">✕</button>`;
  t.onclick = e => { if (e.target.classList.contains('x')) { t.remove(); return; } t.remove(); onClick && onClick(); };
  $('#toasts').appendChild(t);
  setTimeout(() => t.remove(), 12000);
  // đang ở tab khác → nhấp nháy tên tab + thông báo của máy
  if (document.hidden) {
    flashTitle(`${kind === 'err' ? '⚠️ Lỗi' : '✅ Xong'}! ${title}`);
    if ('Notification' in window && Notification.permission === 'granted') {
      try {
        const n = new Notification(`${icon} ${title}`, {body, tag: 'shorts-maker-' + Date.now()});
        n.onclick = () => { window.focus(); n.close(); onClick && onClick(); };
      } catch {}
    }
  }
}

// nút chuông: xin phép hiện thông báo của máy
function drawNotifyBtn() {
  const b = $('#btnNotify');
  if (!('Notification' in window)) { b.classList.add('hidden'); return; }
  const p = Notification.permission;
  b.classList.toggle('on', p === 'granted');
  b.textContent = p === 'granted' ? '🔔 Thông báo: bật' : p === 'denied' ? '🔕 Thông báo bị chặn' : '🔔 Bật thông báo';
  b.title = p === 'denied'
    ? 'Trình duyệt đang chặn thông báo. Bấm biểu tượng ổ khóa cạnh địa chỉ trang → Thông báo → Cho phép, rồi tải lại trang.'
    : 'Báo khi tool làm xong việc, kể cả khi bạn đang ở tab khác';
}
$('#btnNotify').onclick = async () => {
  if (!('Notification' in window)) return;
  if (Notification.permission === 'default') await Notification.requestPermission();
  drawNotifyBtn();
  if (Notification.permission === 'granted') notify('🔔', 'Đã bật thông báo', 'Tool sẽ báo mỗi khi làm xong một việc.', 'info');
  else if (Notification.permission === 'denied') alert($('#btnNotify').title);
};
drawNotifyBtn();

// ------------------------------------------------------------- tạo mới, cài đặt
// ---- chip chọn nhanh (ô chọn vẫn còn, chỉ ẩn đi)
var CHIPS = [];
function chipify(id) {
  const sel = $('#' + id);
  if (!sel || sel.dataset.chips) return;
  sel.dataset.chips = '1';
  sel.classList.add('hidden');
  const box = document.createElement('div');
  box.className = 'chips';
  sel.after(box);
  const draw = () => {
    box.innerHTML = [...sel.options].map(o =>
      `<button type="button" class="chip-btn ${o.value === sel.value ? 'on' : ''}" data-v="${esc(o.value)}">${esc(o.textContent)}</button>`).join('');
    box.querySelectorAll('button').forEach(b => b.onclick = () => {
      sel.value = b.dataset.v; sel.dispatchEvent(new Event('change')); refreshChips();
    });
  };
  CHIPS.push(draw); draw();
}
function refreshChips() { CHIPS.forEach(f => f()); }
['newGenre', 'rankN', 'newsDays', 'newsCount', 'newDur'].forEach(chipify);

// ---- tin tức
function newsParams() {
  return {region: $('#newsRegion').value, custom_region: $('#newsCustom').value.trim(),
          days: +$('#newsDays').value, category: $('#newsCat').value, lang: $('#newLang').value,
          count: +$('#newsCount').value};
}
// Lịch sử (thể loại hoặc lĩnh vực): khó tìm video → mặc định 100% ảnh; đổi sang thể loại khác thì trả lại tỉ lệ cũ
let RATIO_BEFORE_HISTORY = null;
function historyRatio() {
  const g = $('#newGenre').value;
  const hist = g === 'history' || (!['news', 'brand'].includes(g) && $('#newSport').value === 'history');
  const incident = $('#newStory') && $('#newStory').value === 'incident' && !$('#storyBox').classList.contains('hidden');
  const want = hist ? 0 : incident ? 90 : null;   // lịch sử: 100% ảnh · ⚡ sự cố: gần như toàn video như video mẫu
  if (want !== null) { if (RATIO_BEFORE_HISTORY === null) RATIO_BEFORE_HISTORY = $('#newRatio').value; $('#newRatio').value = want; }
  else if (RATIO_BEFORE_HISTORY !== null) { $('#newRatio').value = RATIO_BEFORE_HISTORY; RATIO_BEFORE_HISTORY = null; }
  if (typeof newRatioLabel === 'function') newRatioLabel();
}
function toggleNewsBox() {
  refreshChips();
  historyRatio();
  if (typeof storyBoxToggle === 'function') storyBoxToggle();
  $('#rankBox').classList.toggle('hidden', $('#newGenre').value !== 'ranking');
  $('#sportBox').classList.toggle('hidden', ['news', 'brand', 'history'].includes($('#newGenre').value));
  const isNews = $('#newGenre').value === 'news';
  $('#newsBox').classList.toggle('hidden', !isNews);
  $('#newTopic').placeholder = isNews ? 'Để trống = AI tự chọn tin nóng nhất. Hoặc chọn tin đã quét / gõ chủ đề tin.'
    : 'VD: kể chuyện Kawamura Yuki được Grizzlies ký hợp đồng...';
}
async function initNews() {
  const d = await api('/api/news/regions');
  $('#newsRegion').innerHTML = d.regions.map(r => `<option value="${r.id}">${r.vi}</option>`).join('');
  $('#newsCat').innerHTML = d.categories.map(c => `<option value="${c.id}">${c.vi}</option>`).join('');
  LANGS = d.langs;
  const sportOpts = d.sports.map(s => `<option value="${s.id}">${s.vi}</option>`).join('');
  $('#newSport').innerHTML = sportOpts; $('#pSport').innerHTML = sportOpts;
  try { const ds = JSON.parse(localStorage.getItem('shorts_defaults') || '{}').sport; $('#newSport').value = ds || 'basketball'; } catch { $('#newSport').value = 'basketball'; }
  if (P) $('#pSport').value = P.sport || 'other';
  chipify('newSport');
  buildHotChips(d.sports.filter(s => s.id !== 'other'));
  $('#artSport').innerHTML = d.sports.filter(s => s.id !== 'other').map(s => `<option value="${s.id}">${s.vi}</option>`).join('');
  try { $('#artSport').value = localStorage.getItem('shorts_art_sport') || 'basketball'; } catch {}
  $('#newSport').addEventListener('change', historyRatio);
  $('#newSport').addEventListener('change', storyBoxToggle);
  $('#newStory').addEventListener('change', historyRatio);
  const langOpts = d.langs.map(l => `<option value="${l.id}">${l.vi}</option>`).join('');
  $('#newLang').innerHTML = langOpts; $('#pLang').innerHTML = langOpts; $('#ideaLang').innerHTML = langOpts;
  try { renderCountryChips(); } catch {}
  if (P) renderTwinBtns();
  try { const dl = JSON.parse(localStorage.getItem('shorts_defaults') || '{}').lang; if (dl) $('#newLang').value = dl; } catch {}
  chipify('newLang');
  if (P) $('#pLang').value = P.lang || 'ja';
  try {
    const n = (JSON.parse(localStorage.getItem('shorts_defaults') || '{}')).news;
    if (n) { $('#newsRegion').value = n.region; $('#newsDays').value = n.days; $('#newsCat').value = n.category; $('#newsCustom').value = n.custom_region || ''; }
  } catch {}
  $('#newsCustom').classList.toggle('hidden', $('#newsRegion').value !== 'custom');
}
$('#newGenre').onchange = toggleNewsBox;
$('#newsCount').onchange = () => {
  const n = +$('#newsCount').value;
  $('#newsHint').textContent = n > 1 ? `Điểm tin: bấm chọn tối đa ${n} tin ở trên, hoặc để trống → AI tự chọn ${n} tin nóng nhất.`
    : 'Chọn 1 tin ở trên, hoặc để trống chủ đề → AI tự chọn tin nóng nhất.';
};
$('#newsRegion').onchange = () => $('#newsCustom').classList.toggle('hidden', $('#newsRegion').value !== 'custom');
$('#btnScan').onclick = async () => {
  const b = $('#btnScan'); b.disabled = true; b.textContent = '⏳ Đang quét báo (1–2 phút)...';
  $('#newsList').innerHTML = '';
  try {
    const items = await api('/api/news/suggest', {method: 'POST', json: newsParams()});
    notify('📰', `Đã quét xong ${items.length} tin`, 'Bấm chọn tin để làm video', 'ok', () => openCreate());
    $('#newsList').innerHTML = items.map((n, i) => `<div class="news" data-i="${i}">
      <b>${esc(n.headline_vi)}</b>${esc(n.headline || n.headline_ja)}<br><small>${esc(n.date || '')} · ${esc(n.source || '')} · 🔥${n.score ?? ''}</small>
      <div>${esc(n.summary_vi || '')}</div></div>`).join('') || '<small>Không tìm thấy tin nào.</small>';
    $$('#newsList .news').forEach(el => el.onclick = () => {
      const multi = +$('#newsCount').value > 1;
      if (multi) el.classList.toggle('sel');
      else $$('#newsList .news').forEach(x => x.classList.toggle('sel', x === el));
      const picked = $$('#newsList .news.sel').map(x => items[+x.dataset.i]);
      $('#newTopic').value = picked.map((n, k) => (multi ? `${k + 1}. ` : '') +
        `${n.headline || n.headline_ja}\n${n.date || ''} ${n.source || ''}\n${n.url || ''}`).join('\n');
    });
  } finally { b.disabled = false; b.textContent = '🔎 Quét tin mới nhất'; }
};
initNews().then(() => { toggleNewsBox(); refreshChips(); });
// khán giả mặc định (Cài đặt) → chọn sẵn ở form tạo video và gợi ý ý tưởng
function applyDefaultAudience(a) {
  if (!a) return;
  if ($('#newAudience')) $('#newAudience').value = a;
  if ($('#ideaAudience')) $('#ideaAudience').value = a;
  refreshChips();
}
var WRITER_DEFAULT = 'claude';   // AI viết content mặc định (Cài đặt)
api('/api/settings').then(s => { applyDefaultAudience(s.default_audience || 'all'); WRITER_DEFAULT = s.writer_provider || 'claude'; }).catch(() => {});

function newRatioLabel() { const v = +$('#newRatio').value; $('#newVidPct').textContent = v; $('#newImgPct').textContent = 100 - v; }
$('#newRatio').oninput = () => { RATIO_BEFORE_HISTORY = null; newRatioLabel(); };   // bạn tự kéo → giữ lựa chọn của bạn
try {  // nhớ lựa chọn lần trước
  const d = JSON.parse(localStorage.getItem('shorts_defaults') || '{}');
  if (d.video_pct !== undefined) $('#newRatio').value = d.video_pct;
  if (d.genre) $('#newGenre').value = d.genre;
} catch {}
newRatioLabel();
$('#newDur').onchange = () => $('#newDurCustom').classList.toggle('hidden', $('#newDur').value !== 'custom');
const NEW_DUR = {tiktok: $('#newDur').innerHTML,
  facebook: [25, 30, 35, 40, 45, 60].map(v => `<option value="${v}"${v === 30 ? ' selected' : ''}>${v} giây</option>`).join('') + '<option value="custom">Tự nhập</option>'};
const NEW_DUR_LAST = {};      // thời lượng đang chọn của từng chế độ
function fillNewDur(from) {
  if (from) NEW_DUR_LAST[from] = [$('#newDur').value, $('#newDurCustom').value];
  $('#newDur').innerHTML = NEW_DUR[PF];
  const [v, c] = NEW_DUR_LAST[PF] || [PF === 'facebook' ? '30' : '60', ''];
  $('#newDur').value = v; $('#newDurCustom').value = c;
  $('#newDur').onchange(); refreshChips();
}
// đọc form "Tạo video mới" → dữ liệu gửi /api/projects (dùng chung cho nút Tạo và "Làm các video đã chọn")
function createPayload() {
  const dur = $('#newDur').value === 'custom' ? +$('#newDurCustom').value : +$('#newDur').value;
  if (!dur) { alert('Nhập thời lượng'); return null; }
  if (PF === 'facebook' && dur <= 20) { alert('Video Facebook phải trên 20 giây – nhập từ 22 giây trở lên nhé'); return null; }
  const video_pct = +$('#newRatio').value, genre = $('#newGenre').value, lang = $('#newLang').value;
  const news = genre === 'news' ? newsParams() : null;
  try { localStorage.setItem('shorts_defaults', JSON.stringify({video_pct: RATIO_BEFORE_HISTORY ?? video_pct, genre, news, lang})); } catch {}
  const ranking_n = genre === 'ranking' ? +$('#rankN').value : null;
  const sport = ['news', 'brand', 'history'].includes(genre) ? 'other' : $('#newSport').value;
  try { const d0 = JSON.parse(localStorage.getItem('shorts_defaults') || '{}'); d0.sport = $('#newSport').value; localStorage.setItem('shorts_defaults', JSON.stringify(d0)); } catch {}
  try { localStorage.setItem('shorts_auto', $('#newAuto').value); localStorage.setItem('shorts_preset', $('#newPreset').value); } catch {}
  return {title: $('#newTitle').value, topic: $('#newTopic').value, duration: dur, genre, video_pct, news, lang, ranking_n, sport, audience: $('#newAudience').value,
    story_type: STORY_OPTS[sport] ? $('#newStory').value : 'auto', article: ART,
    auto: $('#newAuto').value !== 'off' ? $('#newAuto').value : undefined, ...PRESET_EXTRA,
    layout: $('#newLayout').value !== 'auto' ? $('#newLayout').value : undefined,
    bg: $('#newBg').value === 'blur' ? 'blur' : undefined,
    voice_name: $('#newVoice').value || undefined};
}
$('#btnCreate').onclick = async () => {
  const body = createPayload();
  if (!body) return;
  const p = await api('/api/projects', {method: 'POST', json: body});
  ART = null;
  $('#newsList').innerHTML = '';
  $('#newTitle').value = ''; $('#newTopic').value = '';
  await openProject(p.id);
  setTab('script');
  if (!body.auto) runJob(`/api/projects/${p.id}/script`, {});   // tự chạy: hàng đợi tự bắt đầu viết content
  else if (!P.job || P.job.status !== 'running') startPoll();
};
$('#btnDelete').onclick = async () => {
  if (!confirm('Xóa video này? Video vào 🗑️ Thùng rác (📋 Tổng quan → 🗑️ Thùng rác), khôi phục được trong 30 ngày.'
    + (P.job && P.job.status === 'running' ? '\nVideo đang chạy → tool dừng hẳn việc đang làm rồi mới xóa.' : ''))) return;
  clearInterval(pollTimer);
  await api(`/api/projects/${P.id}`, {method: 'DELETE'});
  P = null; $('#proj').classList.add('hidden'); $('#empty').classList.remove('hidden'); loadList();
};
// ------------------------------------------------------------- gợi ý ý tưởng
const GENRE_VI = {sports: '⚾ Thể thao', biography: '👤 Tiểu sử', brand: '🏢 Thương hiệu', history: '🏯 Lịch sử', news: '📰 Tin tức', ranking: '🏆 Top', general: '💡 Chủ đề chung'};
function showOnly(id) {
  const changed = $(id).classList.contains('hidden');
  ['#empty', '#proj', '#settings', '#ideas', '#create', '#board', '#newsPage', '#statsPage', '#fbPostsPage', '#ytPage'].forEach(x => $(x).classList.toggle('hidden', x !== id));
  if (changed) window.scrollTo(0, 0);   // chỉ cuộn lên đầu khi đổi màn hình
}
let ART = null;     // 📰 bài báo gốc của video sắp tạo (chọn từ "Ý tưởng từ bài báo")
function articleHtml(a, removable) {
  return `📰 <b>Viết theo bài báo:</b> ${esc(a.title_vi || a.title)} <span class="muted">(${esc(a.source || '')}${a.date ? ' · ' + esc(a.date) : ''})</span>
    ${removable ? '<button type="button" class="ghost small x" id="artRemove" title="Không viết theo bài báo này nữa">✕</button>' : ''}
    <br><a href="${esc(a.url)}" target="_blank" rel="noopener">🔗 ${esc(a.title)}</a>`;
}
function renderNewArticle() {
  $('#newArticle').classList.toggle('hidden', !ART);
  $('#newArticle').innerHTML = ART ? articleHtml(ART, true) : '';
  if (ART) $('#artRemove').onclick = () => { ART = null; renderNewArticle(); };
}
function openCreate(article) {
  ART = article && article.url ? article : null;
  renderNewArticle();
  showOnly('#create'); toggleNewsBox(); refreshChips(); historyRatio();
  $$('#projList li').forEach(li => li.classList.remove('active'));
}
$('#btnNew').onclick = openCreate;
$('#btnNewEmpty').onclick = openCreate;
$('#btnIdeasEmpty').onclick = () => $('#btnIdeasOpen').click();
$('#btnCreateCancel').onclick = () => showOnly(P ? '#proj' : '#empty');
function loadSavedIdeas() {
  try { const s = JSON.parse(localStorage.getItem(pk('shorts_ideas')) || 'null'); if (s && !$('#ideaList').innerHTML) renderIdeas(s); } catch {}
  try { const s = JSON.parse(localStorage.getItem(pk('shorts_stories')) || 'null'); if (s && !$('#storyList').innerHTML) renderStories(s); } catch {}
  try { const s = JSON.parse(localStorage.getItem(pk('shorts_articles')) || 'null'); if (s && !$('#articleList').innerHTML) renderArticles(s); } catch {}
}
$('#btnIdeasOpen').onclick = () => {
  showOnly('#ideas');
  $('#ideaLang').value = $('#newLang').value;
  loadSavedIdeas();
};
$('#btnIdeasClose').onclick = () => showOnly(P ? '#proj' : '#empty');
// môn của nút ngách đang chọn → mọi ý tưởng gợi ý ra đều thuộc môn đó (gõ tay ngách khác → bỏ, để AI tự ghi môn)
let IDEA_SP = '';
// 🌍 nút ngách gợi sẵn theo nước đang chọn (Mỹ / Anh / Pháp / Đức)
const COUNTRY_CHIPS = {
  en: [['🏈 NFL', 'nfl', 'sports', 'NFL: hợp đồng kỷ lục, draft bust / steal, Super Bowl, cầu thủ phá sản, chuyện đời (Brady, Mahomes, Kelce)'],
       ['🏀 NBA', 'basketball', 'sports', 'NBA: hợp đồng, draft, cầu thủ phá sản, untold story, huyền thoại (Jordan, Kobe, Shaq, LeBron)'],
       ['⚾ MLB', 'baseball', 'sports', 'MLB: hợp đồng kỳ lạ (Bobby Bonilla), Ohtani, Judge, huyền thoại (Babe Ruth, Jeter), cầu thủ Nhật ở MLB'],
       ['🏒 NHL', 'other', 'sports', 'NHL (khúc côn cầu): Gretzky, Ovechkin, McDavid; kỷ lục, đánh nhau trên sân, chuyện đời'],
       ['🎓 March Madness', 'basketball', 'sports', 'Bóng rổ đại học Mỹ (March Madness, NCAA): đội lót đường thắng sốc, ngôi sao trước khi lên NBA'],
       ['🥊 UFC', 'boxing', 'sports', 'UFC / MMA cho khán giả Mỹ: Conor McGregor, Jon Jones, Ronda Rousey; tiền thưởng, lội ngược dòng'],
       ['💴 Tiền & gia đình', 'other', 'sports', 'Vận động viên Mỹ: hợp đồng đầu tiên mua gì cho bố mẹ, từ nghèo khó lên triệu đô, phá sản sau khi giải nghệ', 'money'],
       ['💸 Chịu chơi', 'other', 'sports', 'Vận động viên Mỹ tiêu tiền chịu chơi: dinh thự, bộ sưu tập siêu xe, khao cả đội, mua nhà cho mẹ, tiêu hết hợp đồng rồi phá sản', 'spend'],
       ['🇯🇵🇰🇷 Nhật & Hàn kể cho người Mỹ', 'other', 'any', 'Nhật & Hàn kể cho người Mỹ: Ohtani, Inoue Naoya, Yamamoto, Son Heung-min, Faker; Why Japan…? văn hóa thể thao Nhật / Hàn khác Mỹ thế nào'],
       ['🏢 Thương hiệu Mỹ', 'other', 'brand', 'Thương hiệu Mỹ: khởi nguồn bất ngờ (Nike, Coca-Cola, McDonald\'s, Apple, Disney), suýt phá sản rồi lội ngược dòng']],
  en_gb: [['⚽ Premier League', 'soccer', 'sports', 'Premier League: where are they now (thập niên 90–2000), chuyển nhượng hụt, bom xịt đắt nhất, non-league lên Premier League'],
          ["🏴 Bóng đá: chỉ cầu thủ Anh", 'soccer', 'sports', "Bóng đá Anh, chỉ cầu thủ Anh (Anh, Scotland, xứ Wales, Bắc Ireland: Three Lions, Premier League, Championship, non-league, huyền thoại: Beckham, Gerrard, Lampard, Rooney, Kane, Rashford, Bellingham, Vardy…): mọi kiểu chuyện – chuyện ít ai biết, lương & gia đình, chịu chơi, hồi sinh, giải nghệ"],
          ["🔥 Bóng đá: hồi sinh", 'soccer', 'sports', "Bóng đá Anh, chỉ cầu thủ Anh (Anh, Scotland, xứ Wales, Bắc Ireland: Three Lions, Premier League, Championship, non-league, huyền thoại: Beckham, Gerrard, Lampard, Rooney, Kane, Rashford, Bellingham, Vardy…): cầu thủ HỒI SINH sau khi sa sút (chuyển đội, chấn thương, phẫu thuật, đổi vị trí, đổi HLV, trở lại đội tuyển) – so sánh số liệu trước/sau"],
          ["👋 Bóng đá: chia tay giải nghệ", 'soccer', 'sports', "Bóng đá Anh, chỉ cầu thủ Anh (Anh, Scotland, xứ Wales, Bắc Ireland: Three Lions, Premier League, Championship, non-league, huyền thoại: Beckham, Gerrard, Lampard, Rooney, Kane, Rashford, Bellingham, Vardy…): huyền thoại vừa / sắp GIẢI NGHỆ hoặc chia tay CLB / đội tuyển – sự nghiệp, trận cuối cùng, khoảnh khắc với gia đình / người hâm mộ, thành tích cả sự nghiệp, giờ làm gì"],
          ["💴 Bóng đá: lương, gia đình & chuyện đời", 'soccer', 'sports', "Bóng đá Anh, chỉ cầu thủ Anh (Anh, Scotland, xứ Wales, Bắc Ireland: Three Lions, Premier League, Championship, non-league, huyền thoại: Beckham, Gerrard, Lampard, Rooney, Kane, Rashford, Bellingham, Vardy…): chỉ chuyện LƯƠNG – TUỔI THƠ – CÁCH BỐ MẸ DẠY – NGƯỜI XUNG QUANH (bố mẹ, vợ con, HLV đầu tiên, đồng đội) – CHUYỆN ĐỜI do chính cầu thủ kể trên TV / podcast / phỏng vấn / tự truyện; không kể thành tích thi đấu, không kể chuyện tiêu xài phung phí", "money"],
          ["👨‍👩‍👧 Bóng đá: bố mẹ & vợ con", 'soccer', 'sports', "Bóng đá Anh, chỉ cầu thủ Anh (Anh, Scotland, xứ Wales, Bắc Ireland: Three Lions, Premier League, Championship, non-league, huyền thoại: Beckham, Gerrard, Lampard, Rooney, Kane, Rashford, Bellingham, Vardy…): chỉ chuyện GIA ĐÌNH – bố dạy con, mẹ hy sinh, vợ đứng sau, con cái, anh em, ông bà – do chính cầu thủ hoặc người nhà kể", "family"],
          ["💰 Bóng đá: lương & tiền thưởng", 'soccer', 'sports', "Bóng đá Anh, chỉ cầu thủ Anh (Anh, Scotland, xứ Wales, Bắc Ireland: Three Lions, Premier League, Championship, non-league, huyền thoại: Beckham, Gerrard, Lampard, Rooney, Kane, Rashford, Bellingham, Vardy…): chỉ chuyện LƯƠNG VÀ TIỀN THƯỞNG – lương tuần (£ a week) tăng giảm, tiền ký hợp đồng, lương Championship / League Two / non-league, thưởng vô địch / World Cup, phí chuyển nhượng, điều khoản giải phóng, từ chối tiền triệu", "salary"],
          ["💸 Bóng đá: tiêu phung phí chịu chơi", 'soccer', 'sports', "Bóng đá Anh, chỉ cầu thủ Anh (Anh, Scotland, xứ Wales, Bắc Ireland: Three Lions, Premier League, Championship, non-league, huyền thoại: Beckham, Gerrard, Lampard, Rooney, Kane, Rashford, Bellingham, Vardy…): chỉ chuyện TIÊU TIỀN CHỊU CHƠI – siêu xe, biệt thự, đồng hồ, khao cả đội, báo hiếu bố mẹ, tiêu quá tay rồi phá sản – do chính cầu thủ kể hoặc báo lớn đưa tin", "spend"],
          ["🌍 Bóng đá: cầu thủ thế giới", 'soccer', 'sports', "Bóng đá – cầu thủ mọi quốc tịch ở Premier League và các giải lớn châu Âu, World Cup (cả cầu thủ nước ngoài): mọi kiểu chuyện – chuyện ít ai biết, lương & gia đình, chịu chơi, hồi sinh, giải nghệ"],
          ['🏴 Đội tuyển Anh', 'soccer', 'sports', 'Đội tuyển Anh: Euro 96, Gazza, Beckham, những lần đá luân lưu, Football\'s coming home'],
          ["🥊 Boxing Anh: chỉ võ sĩ Anh", 'boxing', 'sports', "Boxing Anh, chỉ võ sĩ Anh (Henry Cooper, Frank Bruno, Chris Eubank, Nigel Benn, Lennox Lewis, Naseem Hamed, Ricky Hatton, Joe Calzaghe, Carl Froch, Anthony Joshua, Tyson Fury, Nicola Adams…): mọi kiểu chuyện – trận kinh điển, hậu trường, ép cân, chuyện đời"],
          ["🔥 Boxing Anh: hồi sinh / tái xuất", 'boxing', 'sports', "Boxing Anh, chỉ võ sĩ Anh (Henry Cooper, Frank Bruno, Chris Eubank, Nigel Benn, Lennox Lewis, Naseem Hamed, Ricky Hatton, Joe Calzaghe, Carl Froch, Anthony Joshua, Tyson Fury, Nicola Adams…): võ sĩ HỒI SINH / TÁI XUẤT sau thất bại, chấn thương hay giải nghệ – so sánh trước/sau bằng con số"],
          ["👋 Boxing Anh: chia tay giải nghệ", 'boxing', 'sports', "Boxing Anh, chỉ võ sĩ Anh (Henry Cooper, Frank Bruno, Chris Eubank, Nigel Benn, Lennox Lewis, Naseem Hamed, Ricky Hatton, Joe Calzaghe, Carl Froch, Anthony Joshua, Tyson Fury, Nicola Adams…): trận CHIA TAY / GIẢI NGHỆ – sự nghiệp, trận cuối cùng, khoảnh khắc với gia đình / khán giả, thành tích cả sự nghiệp"],
          ["💴 Boxing Anh: lương, gia đình & chuyện đời", 'boxing', 'sports', "Boxing Anh, chỉ võ sĩ Anh (Henry Cooper, Frank Bruno, Chris Eubank, Nigel Benn, Lennox Lewis, Naseem Hamed, Ricky Hatton, Joe Calzaghe, Carl Froch, Anthony Joshua, Tyson Fury, Nicola Adams…): chỉ chuyện TIỀN ĐẤU – TUỔI THƠ – CÁCH BỐ MẸ DẠY – NGƯỜI XUNG QUANH – CHUYỆN ĐỜI do chính võ sĩ kể; không kể diễn biến trận đấu, không kể chuyện tiêu xài phung phí", "money"],
          ["👨‍👩‍👧 Boxing Anh: bố mẹ & vợ con", 'boxing', 'sports', "Boxing Anh, chỉ võ sĩ Anh (Henry Cooper, Frank Bruno, Chris Eubank, Nigel Benn, Lennox Lewis, Naseem Hamed, Ricky Hatton, Joe Calzaghe, Carl Froch, Anthony Joshua, Tyson Fury, Nicola Adams…): chỉ chuyện GIA ĐÌNH – bố dạy con, mẹ hy sinh, vợ / chồng đứng sau, con cái, anh em – do chính võ sĩ hoặc người nhà kể", "family"],
          ["💰 Boxing Anh: tiền đấu & tiền thưởng", 'boxing', 'sports', "Boxing Anh, chỉ võ sĩ Anh (Henry Cooper, Frank Bruno, Chris Eubank, Nigel Benn, Lennox Lewis, Naseem Hamed, Ricky Hatton, Joe Calzaghe, Carl Froch, Anthony Joshua, Tyson Fury, Nicola Adams…): chỉ chuyện TIỀN ĐẤU – tiền đấu (purse) tăng giảm, PPV Sky Sports Box Office / DAZN, nhà tổ chức Matchroom / Queensberry, trận ở Wembley, tài trợ, thời vừa đi làm vừa đấu, từ chối tiền triệu", "salary"],
          ["💸 Boxing Anh: tiêu phung phí chịu chơi", 'boxing', 'sports', "Boxing Anh, chỉ võ sĩ Anh (Henry Cooper, Frank Bruno, Chris Eubank, Nigel Benn, Lennox Lewis, Naseem Hamed, Ricky Hatton, Joe Calzaghe, Carl Froch, Anthony Joshua, Tyson Fury, Nicola Adams…): chỉ chuyện TIÊU TIỀN ĐẤU CHỊU CHƠI – siêu xe, biệt thự, tiệc, tiêu hết tiền rồi phá sản – do chính võ sĩ kể hoặc báo lớn đưa tin", "spend"],
          ["🌍 Boxing: thế giới", 'boxing', 'sports', "Boxing khắp thế giới cho khán giả Anh (Muhammad Ali, Mike Tyson, Mexico, Mỹ… và cả võ sĩ Anh): trận kinh điển, lội ngược dòng, hậu trường, tiền đấu, chuyện đời"],
          ['🎯 Darts & Snooker', 'other', 'sports', 'Phi tiêu (darts) và bi-a snooker ở Anh: Phil Taylor, Luke Littler, Ronnie O\'Sullivan; tiền thưởng, chuyện đời'],
          ['🏉 Rugby', 'rugby', 'sports', 'Rugby Anh / Six Nations: huyền thoại, trận kinh điển, chuyện đời cầu thủ'],
          ['👑 Hoàng gia & lịch sử Anh', 'history', 'history', 'Hoàng gia và lịch sử Anh: luật lạ của hoàng gia, nhà Tudor, thời Victoria – sự thật ít ai biết'],
          ['💴 Tiền & gia đình', 'soccer', 'sports', 'Cầu thủ Anh: lương tuần từ vài trăm bảng lên vài trăm nghìn bảng, từng làm công nhân, phá sản, báo đáp CLB quê nhà', 'money'],
          ['💸 Chịu chơi', 'soccer', 'sports', 'Cầu thủ Anh tiêu tiền chịu chơi: lương tuần vài trăm nghìn bảng tiêu vào siêu xe, đồng hồ, tiệc, quà cho nhân viên CLB, phá sản', 'spend'],
          ['🇯🇵🇰🇷 Nhật & Hàn kể cho người Anh', 'other', 'any', 'Nhật & Hàn kể cho người Anh: Mitoma, Endo, Son Heung-min, Tomiyasu; văn hóa bóng đá Nhật / Hàn khác Anh thế nào'],
          ['🏢 Thương hiệu Anh', 'other', 'brand', 'Thương hiệu Anh: Rolls-Royce, Cadbury, Burberry, Aston Martin – khởi nguồn bất ngờ, suýt phá sản']],
  fr: [['⚽ Les Bleus', 'soccer', 'sports', 'Đội tuyển Pháp: World Cup 1998 và 2018, Zidane, Henry, Mbappé – chuyện hậu trường'],
       ["🇫🇷 Bóng đá: chỉ cầu thủ Pháp", 'soccer', 'sports', "Bóng đá Pháp, chỉ cầu thủ Pháp (les Bleus, Ligue 1, Ligue 2, cầu thủ Pháp ở nước ngoài, huyền thoại: Platini, Zidane, Henry, Giroud, Griezmann, Mbappé, Kanté…): mọi kiểu chuyện – chuyện ít ai biết, lương & gia đình, chịu chơi, hồi sinh, giải nghệ"],
       ["🔥 Bóng đá: hồi sinh", 'soccer', 'sports', "Bóng đá Pháp, chỉ cầu thủ Pháp (les Bleus, Ligue 1, Ligue 2, cầu thủ Pháp ở nước ngoài, huyền thoại: Platini, Zidane, Henry, Giroud, Griezmann, Mbappé, Kanté…): cầu thủ HỒI SINH sau khi sa sút (chuyển đội, chấn thương, phẫu thuật, đổi vị trí, đổi HLV, trở lại đội tuyển) – so sánh số liệu trước/sau"],
       ["👋 Bóng đá: chia tay giải nghệ", 'soccer', 'sports', "Bóng đá Pháp, chỉ cầu thủ Pháp (les Bleus, Ligue 1, Ligue 2, cầu thủ Pháp ở nước ngoài, huyền thoại: Platini, Zidane, Henry, Giroud, Griezmann, Mbappé, Kanté…): huyền thoại vừa / sắp GIẢI NGHỆ hoặc chia tay CLB / đội tuyển – sự nghiệp, trận cuối cùng, khoảnh khắc với gia đình / người hâm mộ, thành tích cả sự nghiệp, giờ làm gì"],
       ["💴 Bóng đá: lương, gia đình & chuyện đời", 'soccer', 'sports', "Bóng đá Pháp, chỉ cầu thủ Pháp (les Bleus, Ligue 1, Ligue 2, cầu thủ Pháp ở nước ngoài, huyền thoại: Platini, Zidane, Henry, Giroud, Griezmann, Mbappé, Kanté…): chỉ chuyện LƯƠNG – TUỔI THƠ – CÁCH BỐ MẸ DẠY – NGƯỜI XUNG QUANH (bố mẹ, vợ con, HLV đầu tiên, đồng đội) – CHUYỆN ĐỜI do chính cầu thủ kể trên TV / podcast / phỏng vấn / tự truyện; không kể thành tích thi đấu, không kể chuyện tiêu xài phung phí", "money"],
       ["👨‍👩‍👧 Bóng đá: bố mẹ & vợ con", 'soccer', 'sports', "Bóng đá Pháp, chỉ cầu thủ Pháp (les Bleus, Ligue 1, Ligue 2, cầu thủ Pháp ở nước ngoài, huyền thoại: Platini, Zidane, Henry, Giroud, Griezmann, Mbappé, Kanté…): chỉ chuyện GIA ĐÌNH – bố dạy con, mẹ hy sinh, vợ đứng sau, con cái, anh em, ông bà – do chính cầu thủ hoặc người nhà kể", "family"],
       ["💰 Bóng đá: lương & tiền thưởng", 'soccer', 'sports', "Bóng đá Pháp, chỉ cầu thủ Pháp (les Bleus, Ligue 1, Ligue 2, cầu thủ Pháp ở nước ngoài, huyền thoại: Platini, Zidane, Henry, Giroud, Griezmann, Mbappé, Kanté…): chỉ chuyện LƯƠNG VÀ TIỀN THƯỞNG – lương tháng tăng giảm, tiền ký hợp đồng (prime de signature), lương Ligue 2 / National, thưởng vô địch / World Cup, phí chuyển nhượng, điều khoản giải phóng, từ chối tiền triệu", "salary"],
       ["💸 Bóng đá: tiêu phung phí chịu chơi", 'soccer', 'sports', "Bóng đá Pháp, chỉ cầu thủ Pháp (les Bleus, Ligue 1, Ligue 2, cầu thủ Pháp ở nước ngoài, huyền thoại: Platini, Zidane, Henry, Giroud, Griezmann, Mbappé, Kanté…): chỉ chuyện TIÊU TIỀN CHỊU CHƠI – siêu xe, biệt thự, đồng hồ, khao cả đội, báo hiếu bố mẹ, tiêu quá tay rồi phá sản – do chính cầu thủ kể hoặc báo lớn đưa tin", "spend"],
       ["🌍 Bóng đá: cầu thủ thế giới", 'soccer', 'sports', "Bóng đá – cầu thủ mọi quốc tịch ở Ligue 1 và các giải lớn châu Âu, World Cup (cả cầu thủ nước ngoài): mọi kiểu chuyện – chuyện ít ai biết, lương & gia đình, chịu chơi, hồi sinh, giải nghệ"],
       ['⚽ Ligue 1 & PSG', 'soccer', 'sports', 'Ligue 1, PSG, Marseille: chuyển nhượng điên rồ, lương, ngôi sao trước khi nổi tiếng'],
       ["🥊 Boxing Pháp: chỉ võ sĩ Pháp", 'boxing', 'sports', "Boxing Pháp, chỉ võ sĩ Pháp (Georges Carpentier, Marcel Cerdan, Jean-Claude Bouttier, Brahim Asloum, Jean-Marc Mormeck, Mahyar Monshipour, Tony Yoka, Estelle Mossely…): mọi kiểu chuyện – trận kinh điển, hậu trường, ép cân, chuyện đời"],
       ["🔥 Boxing Pháp: hồi sinh / tái xuất", 'boxing', 'sports', "Boxing Pháp, chỉ võ sĩ Pháp (Georges Carpentier, Marcel Cerdan, Jean-Claude Bouttier, Brahim Asloum, Jean-Marc Mormeck, Mahyar Monshipour, Tony Yoka, Estelle Mossely…): võ sĩ HỒI SINH / TÁI XUẤT sau thất bại, chấn thương hay giải nghệ – so sánh trước/sau bằng con số"],
       ["👋 Boxing Pháp: chia tay giải nghệ", 'boxing', 'sports', "Boxing Pháp, chỉ võ sĩ Pháp (Georges Carpentier, Marcel Cerdan, Jean-Claude Bouttier, Brahim Asloum, Jean-Marc Mormeck, Mahyar Monshipour, Tony Yoka, Estelle Mossely…): trận CHIA TAY / GIẢI NGHỆ – sự nghiệp, trận cuối cùng, khoảnh khắc với gia đình / khán giả, thành tích cả sự nghiệp"],
       ["💴 Boxing Pháp: lương, gia đình & chuyện đời", 'boxing', 'sports', "Boxing Pháp, chỉ võ sĩ Pháp (Georges Carpentier, Marcel Cerdan, Jean-Claude Bouttier, Brahim Asloum, Jean-Marc Mormeck, Mahyar Monshipour, Tony Yoka, Estelle Mossely…): chỉ chuyện TIỀN ĐẤU – TUỔI THƠ – CÁCH BỐ MẸ DẠY – NGƯỜI XUNG QUANH – CHUYỆN ĐỜI do chính võ sĩ kể; không kể diễn biến trận đấu, không kể chuyện tiêu xài phung phí", "money"],
       ["👨‍👩‍👧 Boxing Pháp: bố mẹ & vợ con", 'boxing', 'sports', "Boxing Pháp, chỉ võ sĩ Pháp (Georges Carpentier, Marcel Cerdan, Jean-Claude Bouttier, Brahim Asloum, Jean-Marc Mormeck, Mahyar Monshipour, Tony Yoka, Estelle Mossely…): chỉ chuyện GIA ĐÌNH – bố dạy con, mẹ hy sinh, vợ / chồng đứng sau, con cái, anh em – do chính võ sĩ hoặc người nhà kể", "family"],
       ["💰 Boxing Pháp: tiền đấu & tiền thưởng", 'boxing', 'sports', "Boxing Pháp, chỉ võ sĩ Pháp (Georges Carpentier, Marcel Cerdan, Jean-Claude Bouttier, Brahim Asloum, Jean-Marc Mormeck, Mahyar Monshipour, Tony Yoka, Estelle Mossely…): chỉ chuyện TIỀN ĐẤU – tiền đấu (bourse) tăng giảm, hợp đồng truyền hình Canal+ / RMC / DAZN, nhà tổ chức, tài trợ, thời vừa đi làm vừa đấu, từ chối tiền triệu", "salary"],
       ["💸 Boxing Pháp: tiêu phung phí chịu chơi", 'boxing', 'sports', "Boxing Pháp, chỉ võ sĩ Pháp (Georges Carpentier, Marcel Cerdan, Jean-Claude Bouttier, Brahim Asloum, Jean-Marc Mormeck, Mahyar Monshipour, Tony Yoka, Estelle Mossely…): chỉ chuyện TIÊU TIỀN ĐẤU CHỊU CHƠI – siêu xe, biệt thự, tiệc, tiêu hết tiền rồi phá sản – do chính võ sĩ kể hoặc báo lớn đưa tin", "spend"],
       ["🌍 Boxing: thế giới", 'boxing', 'sports', "Boxing khắp thế giới cho khán giả Pháp (Muhammad Ali, Mike Tyson, Carlos Monzón, Mexico, Anh… và cả võ sĩ Pháp): trận kinh điển, lội ngược dòng, hậu trường, tiền đấu, chuyện đời"],
       ['🏀 NBA Pháp', 'basketball', 'sports', 'Cầu thủ Pháp ở NBA: Wembanyama, Tony Parker, Gobert – chuyện đời, hợp đồng, kỷ lục'],
       ['🎾 Roland-Garros', 'tennis', 'sports', 'Roland-Garros và tennis Pháp: Nadal ở Paris, Noah, huyền thoại, tiền thưởng'],
       ['🏉 Rugby Top 14', 'rugby', 'sports', 'Rugby Pháp: Top 14, XV de France, Antoine Dupont – chuyện đời, trận kinh điển'],
       ['👑 Lịch sử Pháp', 'history', 'history', 'Lịch sử Pháp: Napoléon, Versailles, Marie-Antoinette, Cách mạng – sự thật ít ai biết'],
       ['💴 Tiền & gia đình', 'soccer', 'sports', 'Cầu thủ Pháp: từ khu banlieue lên ngôi sao thế giới, lương đầu tiên làm gì cho mẹ, mất hết tài sản', 'money'],
       ['💸 Chịu chơi', 'soccer', 'sports', 'Cầu thủ Pháp tiêu tiền chịu chơi: siêu xe, nhà ở Paris / Côte d’Azur, mua nhà cho cả gia đình, xây trường ở quê, mất hết tài sản', 'spend'],
       ['🇯🇵🇰🇷 Nhật & Hàn kể cho người Pháp', 'other', 'any', 'Nhật & Hàn kể cho người Pháp: Ohtani, Inoue, Son Heung-min, Ito Junya, Minamino; văn hóa Nhật / Hàn khác Pháp thế nào'],
       ['🏢 Thương hiệu Pháp', 'other', 'brand', 'Thương hiệu Pháp: Louis Vuitton, Chanel, Michelin, Renault, Peugeot – khởi nguồn bất ngờ']],
  de: [['🔥 Đang nóng ở Đức', 'soccer', 'any', 'Chuyện thể thao đang được người Đức bàn nhiều nhất tuần này (tra tin mới nhất: Bundesliga, tuyển Đức của HLV Klopp, bóng rổ, bóng ném, darts) – kể theo kiểu giải thích có con số'],
       ["🇩🇪 Bóng đá: chỉ cầu thủ Đức", 'soccer', 'sports', "Bóng đá Đức, chỉ cầu thủ Đức (tuyển Đức, Bundesliga, 2. Bundesliga, cầu thủ Đức ở nước ngoài, huyền thoại): mọi kiểu chuyện – chuyện ít ai biết, lương & gia đình, chịu chơi, hồi sinh, giải nghệ"],
       ["🔥 Bóng đá: hồi sinh", 'soccer', 'sports', "Bóng đá Đức, chỉ cầu thủ Đức (tuyển Đức, Bundesliga, 2. Bundesliga, cầu thủ Đức ở nước ngoài, huyền thoại): cầu thủ HỒI SINH mùa này sau khi sa sút (chuyển đội, chấn thương, phẫu thuật, đổi vị trí, đổi HLV) – so sánh số liệu trước/sau"],
       ["👋 Bóng đá: chia tay giải nghệ", 'soccer', 'sports', "Bóng đá Đức, chỉ cầu thủ Đức (tuyển Đức, Bundesliga, 2. Bundesliga, cầu thủ Đức ở nước ngoài, huyền thoại): huyền thoại vừa / sắp GIẢI NGHỆ – sự nghiệp, trận cuối cùng (Abschiedsspiel), khoảnh khắc với gia đình / người hâm mộ, thành tích cả sự nghiệp, giờ làm gì"],
       ["💴 Bóng đá: lương, gia đình & chuyện đời", 'soccer', 'sports', "Bóng đá Đức, chỉ cầu thủ Đức (tuyển Đức, Bundesliga, 2. Bundesliga, cầu thủ Đức ở nước ngoài, huyền thoại): chỉ chuyện LƯƠNG – TUỔI THƠ – CÁCH BỐ MẸ DẠY – NGƯỜI XUNG QUANH (bố mẹ, vợ con, HLV đầu tiên, đồng đội) – CHUYỆN ĐỜI do chính cầu thủ kể trên TV / podcast / phỏng vấn / tự truyện; không kể thành tích thi đấu, không kể chuyện tiêu xài phung phí", "money"],
       ["👨‍👩‍👧 Bóng đá: bố mẹ & vợ con", 'soccer', 'sports', "Bóng đá Đức, chỉ cầu thủ Đức (tuyển Đức, Bundesliga, 2. Bundesliga, cầu thủ Đức ở nước ngoài, huyền thoại): chỉ chuyện GIA ĐÌNH – bố dạy con, mẹ hy sinh, vợ đứng sau, con cái, anh em, ông bà – do chính cầu thủ hoặc người nhà kể", "family"],
       ["💰 Bóng đá: lương & tiền thưởng", 'soccer', 'sports', "Bóng đá Đức, chỉ cầu thủ Đức (tuyển Đức, Bundesliga, 2. Bundesliga, cầu thủ Đức ở nước ngoài, huyền thoại): chỉ chuyện LƯƠNG VÀ TIỀN THƯỞNG – lương tăng giảm, tiền lót tay khi ký (Handgeld), thưởng vô địch / World Cup, phí chuyển nhượng, điều khoản giải phóng, lương 2. / 3. Liga, từ chối tiền triệu", "salary"],
       ["💸 Bóng đá: tiêu phung phí chịu chơi", 'soccer', 'sports', "Bóng đá Đức, chỉ cầu thủ Đức (tuyển Đức, Bundesliga, 2. Bundesliga, cầu thủ Đức ở nước ngoài, huyền thoại): chỉ chuyện TIÊU TIỀN CHỊU CHƠI – siêu xe, biệt thự, đồng hồ, khao cả đội, báo hiếu bố mẹ, tiêu quá tay rồi phá sản – do chính cầu thủ kể hoặc báo lớn đưa tin", "spend"],
       ["🌍 Bóng đá: cầu thủ thế giới", 'soccer', 'sports', "Bóng đá – cầu thủ mọi quốc tịch ở Bundesliga và các giải lớn châu Âu, World Cup (cả cầu thủ nước ngoài): mọi kiểu chuyện – chuyện ít ai biết, lương & gia đình, chịu chơi, hồi sinh, giải nghệ"],
       ['⚽ Bundesliga', 'soccer', 'sports', 'Bundesliga: Bayern, Dortmund, Leverkusen – chuyển nhượng điên rồ, Was wurde aus…?, từ Kreisliga lên ngôi sao, chuyện ít ai biết có con số'],
       ['🏆 Đội tuyển Đức', 'soccer', 'sports', 'Đội tuyển Đức: Jürgen Klopp làm HLV tuyển (từ 8/2026), bị loại ở World Cup 2026 (thua Paraguay trên chấm luân lưu), Sommermärchen 2006, vô địch 2014, 7-1 với Brazil, huyền thoại (Beckenbauer, Klose, Müller, Kroos)'],
       ['📼 Was wurde aus…?', 'soccer', 'sports', 'Was wurde aus…? cầu thủ Bundesliga và tuyển Đức thập niên 90–2000 giờ ra sao: nghề mới, tiền bạc, gia đình, cuộc sống sau giải nghệ'],
       ['💴 Tiền & gia đình', 'soccer', 'sports', 'Cầu thủ Đức: vừa đi làm vừa đá ở Kreisliga, lương ngày xưa và bây giờ, phá sản, chọn trung thành với CLB quê nhà', 'money'],
       ['💸 Chịu chơi', 'soccer', 'sports', 'Cầu thủ Đức và tiền: bộ sưu tập siêu xe hay lương triệu euro mà vẫn đi xe cũ, đầu tư thất bại, phá sản', 'spend'],
       ['💶 Gehalt-Check', 'soccer', 'sports', 'Series Gehalt-Check (mỗi tập 1 người): lương thật của cầu thủ Bundesliga, 2. Bundesliga, 3. Liga, Kreisliga, tuyển thủ bóng ném / bóng rổ / phi tiêu Đức – so với lương người bình thường ở Đức, có con số cụ thể bằng euro', 'money'],
       ['🏟️ Văn hóa sân cỏ', 'soccer', 'sports', 'Văn hóa sân cỏ Đức: Gelbe Wand ở Dortmund, Revierderby Dortmund – Schalke, Schalke xuống hạng, St. Pauli, Union Berlin, giá vé đứng rẻ nhất châu Âu, Stadionwurst và bia, luật 50+1 – chuyện ít ai biết có con số'],
       ['🎉 Khoảnh khắc lịch sử', 'soccer', 'sports', 'Khoảnh khắc người Đức nào cũng nhớ: Wunder von Bern 1954, vô địch World Cup 1990, Euro 1996, Sommermärchen 2006, 7-1 với Brazil và vô địch 2014 – hậu trường, con số, giờ các nhân vật ra sao'],
       ["🥊 Boxing Đức: chỉ võ sĩ Đức", 'boxing', 'sports', "Boxing Đức, chỉ võ sĩ Đức (Max Schmeling, Henry Maske, Axel Schulz, Dariusz Michalczewski, Sven Ottke, Regina Halmich, Felix Sturm, Arthur Abraham, Agit Kabayel…): mọi kiểu chuyện – thời 'Boxboom' thập niên 90 trên TV tối thứ Bảy, trận kinh điển, hậu trường, ép cân, chuyện đời"],
       ["🔥 Boxing Đức: hồi sinh / tái xuất", 'boxing', 'sports', "Boxing Đức, chỉ võ sĩ Đức (Max Schmeling, Henry Maske, Axel Schulz, Dariusz Michalczewski, Sven Ottke, Regina Halmich, Felix Sturm, Arthur Abraham, Agit Kabayel…): võ sĩ HỒI SINH / TÁI XUẤT sau thất bại, chấn thương hay giải nghệ (VD tái xuất sau nhiều năm) – so sánh trước/sau bằng con số"],
       ["👋 Boxing Đức: chia tay giải nghệ", 'boxing', 'sports', "Boxing Đức, chỉ võ sĩ Đức (Max Schmeling, Henry Maske, Axel Schulz, Dariusz Michalczewski, Sven Ottke, Regina Halmich, Felix Sturm, Arthur Abraham, Agit Kabayel…): trận CHIA TAY / GIẢI NGHỆ – sự nghiệp, trận cuối cùng, khoảnh khắc với gia đình / khán giả, thành tích cả sự nghiệp"],
       ["💴 Boxing Đức: lương, gia đình & chuyện đời", 'boxing', 'sports', "Boxing Đức, chỉ võ sĩ Đức (Max Schmeling, Henry Maske, Axel Schulz, Dariusz Michalczewski, Sven Ottke, Regina Halmich, Felix Sturm, Arthur Abraham, Agit Kabayel…): chỉ chuyện TIỀN ĐẤU – TUỔI THƠ – CÁCH BỐ MẸ DẠY – NGƯỜI XUNG QUANH – CHUYỆN ĐỜI do chính võ sĩ kể; không kể diễn biến trận đấu, không kể chuyện tiêu xài phung phí", "money"],
       ["👨‍👩‍👧 Boxing Đức: bố mẹ & vợ con", 'boxing', 'sports', "Boxing Đức, chỉ võ sĩ Đức (Max Schmeling, Henry Maske, Axel Schulz, Dariusz Michalczewski, Sven Ottke, Regina Halmich, Felix Sturm, Arthur Abraham, Agit Kabayel…): chỉ chuyện GIA ĐÌNH – bố dạy con, mẹ hy sinh, vợ / chồng đứng sau, con cái, anh em – do chính võ sĩ hoặc người nhà kể", "family"],
       ["💰 Boxing Đức: tiền đấu & tiền thưởng", 'boxing', 'sports', "Boxing Đức, chỉ võ sĩ Đức (Max Schmeling, Henry Maske, Axel Schulz, Dariusz Michalczewski, Sven Ottke, Regina Halmich, Felix Sturm, Arthur Abraham, Agit Kabayel…): chỉ chuyện TIỀN ĐẤU (Kampfbörse) – tiền đấu tăng giảm, hợp đồng truyền hình RTL / ARD / ZDF / Sat.1, nhà tổ chức Universum / Sauerland, tài trợ, thời vừa đi làm vừa đấu, từ chối tiền triệu", "salary"],
       ["💸 Boxing Đức: tiêu phung phí chịu chơi", 'boxing', 'sports', "Boxing Đức, chỉ võ sĩ Đức (Max Schmeling, Henry Maske, Axel Schulz, Dariusz Michalczewski, Sven Ottke, Regina Halmich, Felix Sturm, Arthur Abraham, Agit Kabayel…): chỉ chuyện TIÊU TIỀN ĐẤU CHỊU CHƠI – siêu xe, biệt thự, tiệc, tiêu hết tiền rồi phá sản – do chính võ sĩ kể hoặc báo lớn đưa tin", "spend"],
       ["🌍 Boxing: thế giới", 'boxing', 'sports', "Boxing khắp thế giới cho khán giả Đức (Muhammad Ali, Mike Tyson, anh em Klitschko ở Hamburg, Mexico, Anh… và cả võ sĩ Đức): trận kinh điển, lội ngược dòng, hậu trường, tiền đấu, chuyện đời"],
       ['🏀 Basketball', 'basketball', 'sports', 'Bóng rổ Đức: vô địch thế giới 2023, vô địch châu Âu 2025 (Dennis Schröder MVP), anh em Wagner ở NBA, Dirk Nowitzki – chuyện đời, tiền, kỷ lục'],
       ['🤾 Handball', 'other', 'sports', 'Bóng ném Đức (Handball): World Cup bóng ném 2027 tổ chức tại Đức (13–31/1/2027, khai mạc ở München, chung kết ở Köln), vô địch thế giới 2007 trên sân nhà, huyền thoại, chuyện đời cầu thủ, lương cầu thủ bóng ném'],
       ['🎯 Darts', 'other', 'sports', 'Phi tiêu (Darts) ở Đức: cơn sốt Darts-WM mỗi dịp cuối năm (Ally Pally), Gabriel Clemens, Martin Schindler, Luke Littler, Phil Taylor; tiền thưởng, chuyện đời, vì sao người Đức mê darts'],
       ['🤾 Handball cho người mới', 'other', 'sports', 'Bóng ném giải thích cho người mới xem (nhiều fan mới biết môn này trong 3 năm gần đây, World Cup 2027 ở Đức 13–31/1): luật trong 60 giây, vì sao được cầm bóng 3 bước, lương cầu thủ bóng ném so với cầu thủ bóng đá, cầu thủ ban ngày vẫn đi làm, ngôi sao tuyển Đức'],
       ['🏚️ Đội truyền thống sa sút', 'soccer', 'sports', 'Wie konnte Verein X so tief fallen? Đội bóng truyền thống Đức sa sút (Schalke, Kaiserslautern, 1860 München, Dynamo Dresden, Hertha, HSV…): nợ, quyết định sai, lương, khán giả vẫn trung thành – kể bằng con số, tôn trọng fan'],
       ['🇩🇩 Thể thao Đông Đức', 'soccer', 'sports', 'Bóng đá và thể thao Đông Đức (DDR-Oberliga 1949–1991): BFC Dynamo bị gọi là Schiebermeister, Dynamo Dresden, 1. FC Magdeburg vô địch cúp châu Âu 1974, cầu thủ bỏ trốn sang Tây Đức, bóng đá Đông Đức bị rút ruột sau thống nhất – chỉ kể chuyện thể thao và chuyện đời, không bình luận chính trị'],
       ['🪖 Lính thể thao', 'other', 'sports', 'Sportsoldaten: vì sao nhiều vận động viên Olympic Đức là quân nhân Bundeswehr, cảnh sát, hải quan – lương bao nhiêu, tập luyện thế nào, ai nổi tiếng nhất (biathlon, trượt tuyết, xe trượt); vận động viên Olympic sống bằng gì', 'money'],
       ['📏 Luật lạ & trọng tài', 'soccer', 'sports', 'Luật bóng đá ít ai biết, luật đã thay đổi qua các thời kỳ, quyết định trọng tài kỳ lạ nhất Bundesliga, trọng tài Bundesliga kiếm bao nhiêu – kết bằng câu hỏi để người xem tranh luận'],
       ['📀 Tuổi thơ 2000er', 'soccer', 'sports', 'Hoài niệm cho người Đức 25–40 tuổi (lớn lên thập niên 2000–2010): Sommermärchen 2006, Ballack, Klose, Podolski & Schweinsteiger, album Panini, ran trên Sat.1, game FIFA thời đó, áo đấu huyền thoại – Was macht eigentlich… heute?'],
       ['⛷️ Thể thao mùa đông', 'other', 'sports', 'Thể thao mùa đông Đức: Biathlon (Franziska Preuß, Magdalena Neuner), nhảy cầu trượt tuyết Vierschanzentournee (cuối năm – đầu năm), xe trượt Bob / Rodel thống trị Olympic; tiền thưởng, chuyện đời'],
       ['🏎️ F1 & Schumacher', 'motorsport', 'sports', 'F1 ở Đức: Michael Schumacher, Sebastian Vettel, Nico Rosberg, Nico Hülkenberg – kỷ lục, lương, chuyện đời'],
       ['🎾 Tennis Đức', 'tennis', 'sports', 'Tennis Đức: Boris Becker vô địch Wimbledon năm 17 tuổi, Steffi Graf Golden Slam, Alexander Zverev – tiền thưởng, gia đình, chuyện đời'],
       ['🥊 Boxen', 'boxing', 'sports', 'Quyền anh Đức: anh em Klitschko, Henry Maske, Regina Halmich, Arthur Abraham; tiền đấu, trận kinh điển, chuyện đời'],
       ['🏈 NFL ở Đức', 'nfl', 'sports', 'NFL ở Đức: các trận NFL tổ chức ở München / Frankfurt / Berlin, Amon-Ra St. Brown (mẹ người Đức), Sebastian Vollmer, Björn Werner; vì sao người Đức mê NFL, lương cầu thủ'],
       ['🏢 Thương hiệu Đức', 'other', 'brand', 'Thương hiệu Đức: Adidas và Puma (2 anh em thù nhau), Haribo, BMW, Porsche, Aldi, Nivea – khởi nguồn bất ngờ, nguồn gốc tên và logo'],
       ['💼 Tỷ phú Đức', 'tycoon', 'biography', 'Tỷ phú, doanh nhân Đức: anh em Aldi (Albrecht), Dietmar Hopp (SAP, Hoffenheim), Reinhold Würth, Dieter Schwarz (Lidl); khởi nghiệp, tiền đầu tiên, cách tiêu tiền, chuyện gia đình', 'money'],
       ['🚗 Xe & tàu Đức', 'other', 'general', 'Xe và tàu Đức huyền thoại: VW Käfer, Trabant, Porsche 911, Mercedes, ICE, Transrapid (chạy ở Thượng Hải): ra đời thế nào, giá ngày xưa, chuyện ít ai biết'],
       ['📺 Đức thập niên 80–90', 'other', 'general', 'Đời sống ở Đức thập niên 80–90 (cả Tây và Đông Đức): giá cả ngày xưa (Mark), đồ ăn vặt, TV (Wetten, dass..?), Trabant, đồ dùng đã biến mất – kể vui, hoài niệm, không bàn chính trị'],
       ['🏰 Chuyện lạ thời Trung cổ', 'history', 'history', 'Chuyện lạ thời Trung cổ ở Đức: luật lệ kỳ quặc, hình phạt, nghề đã biến mất, lâu đài, Oktoberfest và bia ra đời thế nào (không đụng tới thời 1933–1945)']],
};
// 🌏 tab theo nước: mỗi nút lĩnh vực thuộc 1 hay nhiều nước (data-t), bấm tab = đổi luôn ô Nước / ngôn ngữ
const CTRY_TABS = [['ja', '🇯🇵 Nhật'], ['ko', '🇰🇷 Hàn'], ['en', '🇺🇸 Mỹ'], ['en_gb', '🇬🇧 Anh'], ['fr', '🇫🇷 Pháp'], ['de', '🇩🇪 Đức']];
function chipTabs(a) { return (a.dataset.t || a.dataset.l || 'ja ko').split(' '); }
function renderCountryChips() {
  // nút gợi sẵn của các nước Âu – Mỹ: vẽ 1 lần cho tất cả các nước, tab sẽ ẩn / hiện
  if (!$('#countryChips').dataset.done) {
    $('#countryChips').innerHTML = Object.entries(COUNTRY_CHIPS).map(([lang, list]) => list.map(([label, sp, g, n, story]) =>
      `<a data-t="${lang}" data-sp="${sp}" data-g="${g}" data-l="${lang}" data-n="${esc(n)}"${story ? ` data-story="${story}"` : ''}>${esc(label)}</a>`).join('')).join('');
    $$('#countryChips a').forEach(a => a.onclick = () => pickChip(a));
    $('#countryChips').dataset.done = '1';
  }
  const lang = $('#ideaLang').value, langs = [...$('#ideaLang').options].map(o => o.value);
  const chips = $$('#nichePresets a');
  $('#ctryTabs').innerHTML = CTRY_TABS.filter(([k]) => langs.includes(k)).map(([k, t]) =>
    `<button type="button" data-tab="${k}" class="${k === lang ? 'on' : ''}">${t}<span class="n">${chips.filter(a => chipTabs(a).includes(k)).length}</span></button>`).join('');
  $$('#ctryTabs button').forEach(b => b.onclick = () => {
    if ($('#ideaLang').value === b.dataset.tab) return;
    $('#ideaLang').value = b.dataset.tab;
    $('#ideaLang').dispatchEvent(new Event('change'));
    try { localStorage.setItem('shorts_idea_tab', b.dataset.tab); } catch {}
  });
  chips.forEach(a => a.classList.toggle('tab-off', !chipTabs(a).includes(lang)));
}
// ⚾ nút dùng chung Nhật + Hàn nhưng nội dung khác nhau (Nhật → cầu thủ Nhật, Hàn → cầu thủ Hàn): data-n-ko
function chipNiche(a, lang) { return (lang === 'ko' && a.dataset.nKo) || a.dataset.n; }
function chipLang(a) {      // nút dùng cho nhiều nước: giữ nước đang chọn; nút của 1 nước: chuyển sang nước đó
  const tabs = chipTabs(a), cur = $('#ideaLang').value;
  return tabs.includes(cur) ? cur : (a.dataset.l || tabs[0]);
}
function pickChip(a) {
  $('#ideaNiche').value = chipNiche(a, chipLang(a));
  IDEA_SP = a.dataset.sp === 'other' ? '' : (a.dataset.sp || '');
  if (a.dataset.g) $('#ideaGenre').value = a.dataset.g;
  const lg = chipLang(a);
  if ($('#ideaLang').value !== lg) { $('#ideaLang').value = lg; renderCountryChips(); }
  $('#ideaStory').value = a.dataset.story || 'any';
  ideaStoryOpts();
  refreshChips();
  $$('.presets a').forEach(x => x.classList.toggle('on', x === a));
}
$$('#nichePresets > a').forEach(a => a.onclick = () => {
  $('#ideaNiche').value = chipNiche(a, chipLang(a));
  IDEA_SP = a.dataset.sp || '';
  if (a.dataset.g) $('#ideaGenre').value = a.dataset.g;     // VD 🏯 Lịch sử → thể loại Lịch sử
  const lg = chipLang(a);     // Lịch sử Hàn → tiếng Hàn; nút chung (Vì sao nước X) → giữ nước đang chọn
  if ($('#ideaLang').value !== lg) { $('#ideaLang').value = lg; renderCountryChips(); }
  $('#ideaStory').value = a.dataset.story || 'any';           // 💴 … lương, gia đình & chuyện đời → chỉ kiểu đó
  ideaStoryOpts();
  refreshChips();
  $$('.presets a').forEach(x => x.classList.toggle('on', x === a));
});
$('#ideaLang').addEventListener('change', renderCountryChips);
$('#ideaLang').addEventListener('change', () => {      // đổi tab nước khi đang chọn nút ⚾ → đổi luôn chữ trong ô Ngách
  const cur = $('#ideaNiche').value, a = $$('#nichePresets a').find(x => x.dataset.nKo && [x.dataset.n, x.dataset.nKo].includes(cur));
  if (a) { $('#ideaNiche').value = chipNiche(a, $('#ideaLang').value); ideaStoryOpts(); }
});
// ⚡ sự cố chỉ có cho các môn thể thao (không có cho sumo, tỷ phú, ngôi sao Showa, lịch sử…) – giống incident_ok ở extras.py
const INCIDENT_RE = new RegExp(['bóng chày', '野球', 'npb', 'kbo', 'mlb', '야구', 'baseball', '甲子園', 'bóng rổ', 'バスケ', 'nba',
  'b\\.league', 'kbl', '농구', 'bóng đá', 'サッカー', 'j리그', 'jリーグ', 'k league', '축구', 'boxing', 'ボクシング', '복싱', '권투',
  'esports', 'eスポーツ', 'e스포츠', 'faker', 'lck', 'valorant', 'golf', 'ゴルフ', '골프', 'bóng chuyền', 'バレー', '배구',
  'trượt băng', 'フィギュア', '피겨', 'bóng bàn', '卓球', '탁구', 'tennis', 'テニス', '테니스', 'rugby', 'ラグビー', '럭비',
  'marathon', 'ekiden', '駅伝', 'マラソン', '마라톤', 'f1', 'đua xe', 'モータースポーツ', '레이싱',
  'premier league', 'bundesliga', 'ligue 1', 'nfl', 'super bowl', 'bóng bầu dục', 'cricket', 'tour de france', 'đua xe đạp', 'grand slam',
  'cầu lông', 'バドミントン', '배드민턴', 'bắn cung', 'アーチェリー', '양궁', 'short track', 'ショートトラック', '쇼트트랙',
  'プロレス', '프로레슬링', 'wrestling', '競輪', '競艇', 'ボートレース', 'keirin', '경륜'].join('|'));
function ideaStoryOpts() {
  const n = $('#ideaNiche').value.toLowerCase();
  const ok = INCIDENT_RE.test(n) && !/sumo|相撲|力士|横綱|스모|씨름/.test(n);
  const o = $('#ideaStory option[value="incident"]');      // ⚡ sự cố đã bỏ khỏi gợi ý ý tưởng
  if (o) { o.hidden = o.disabled = !ok; }
  if ($('#ideaStory').value === 'incident') $('#ideaStory').value = 'any';
  const isSumo = /sumo|相撲|力士|横綱|스모|씨름/i.test($('#ideaNiche').value);        // sumo có kiểu tiền & chuyện đời riêng
  document.querySelectorAll('#ideaStory option[value="family"], #ideaStory option[value="salary"]').forEach(x => { x.hidden = x.disabled = isSumo; });
  if (isSumo && ['family', 'salary'].includes($('#ideaStory').value)) $('#ideaStory').value = 'any';
  const isBaseball = /bóng chày|野球|npb|mlb|kbo|야구|baseball|甲子園/i.test($('#ideaNiche').value);   // 👤 chỉ có cho bóng chày
  const ro = $('#ideaStory option[value="roster"]');
  if (ro) { ro.hidden = ro.disabled = !isBaseball; }
  if ($('#ideaStory').value === 'roster') $('#ideaStory').value = 'money';   // 👤 giờ tự bật cho 💴 / 💰 bóng chày
}
$('#ideaNiche').addEventListener('input', ideaStoryOpts);
$('#ideaNiche').addEventListener('input', () => { IDEA_SP = ''; $$('.presets a').forEach(x => x.classList.remove('on')); });
ideaStoryOpts();
// lĩnh vực mở rộng: đoán từ ô "ngách kênh" (preset) → nút "Làm video này" chọn sẵn lĩnh vực
function detectSport(t) {   // đoán môn / lĩnh vực từ chữ của ý tưởng; không đoán được → null
  if (!t) return null;
  const niche = t;
  return fieldFromNiche(niche) || (/boxing|ボクシング|ボクサー|복싱|권투|quyền anh|井上尚弥|rizin|ライジン|라이진|総合格闘技/i.test(niche) ? 'boxing' : /lịch sử|samurai|侍|武士|武将|戦国|幕末|歴史|사무라이|역사|조선/.test(niche) ? 'history' : /đua ngựa|競馬|jra|uma musume|ウマ娘/.test(niche) ? 'horse' : /esports|e스포츠|eスポーツ|faker|lck|valorant/.test(niche) ? 'esports'
      : /m-1|hài|お笑い|芸人|漫才|コント/.test(niche) ? 'owarai' : /k-pop|kpop|케이팝|bts|blackpink/.test(niche) ? 'kpop' : /idol|アイドル|akb|乃木坂|nogizaka/.test(niche) ? 'idol' : /sumo|相撲/.test(niche) ? 'sumo' : /bóng chày|野球|npb|kbo|mlb/.test(niche) ? 'baseball'
      : /bóng đá|サッカー|league|k league/.test(niche) && !/b\.league/.test(niche) ? 'soccer' : /bóng rổ|バスケ|nba/.test(niche) ? 'basketball' : null);
}
function fieldFromNiche(n) {
  const R = [['prowres', /プロレス|프로레슬링|pro ?wrestling/], ['keirin', /競輪|競艇|ボートレ|keirin|경륜/], ['shogi', /将棋|囲碁|shogi|cờ vây|바둑/],
    ['trot', /트로트|トロット|nhạc trot/], ['chaebol', /재벌가|財閥|gia đình tài phiệt/], ['lottery', /宝くじ|로또|trúng số|lottery/],
    ['celeb', /芸能人の下積み|下積み時代|무명 시절|nghệ sĩ thời nghèo/],
    ['showa_life', /đời sống showa|昭和の暮らし|응답하라|1970〜90年代の韓国/], ['showa_star', /ngôi sao showa|スター|昭和歌謡|추억의 스타/],
    ['tycoon', /tỷ phú|ceo|経営者|大富豪|기업가|재벌/], ['country', /vì sao nước|世界の国|국가의 비밀/],
    ['jp_tech', /công nghệ nhật|日本の技術|일본 기술/], ['train_car', /tàu hỏa|xe cổ|鉄道|旧車|철도|클래식카/],
    ['shorttrack', /short ?track|trượt băng tốc độ|ショートトラック|쇼트트랙/], ['badminton', /cầu lông|badminton|バドミントン|배드민턴/],
    ['archery', /bắn cung|archery|アーチェリー|양궁/],
    ['golf', /golf|ゴルフ|골프/], ['volleyball', /bóng chuyền|バレー|배구/], ['figure', /trượt băng|フィギュア|피겨/],
    ['tabletennis', /bóng bàn|卓球|탁구/], ['tennis', /tennis|テニス|테니스/], ['rugby', /rugby|ラグビー|럭비/],
    ['ekiden', /ekiden|marathon|駅伝|マラソン|마라톤/], ['nfl', /\bnfl\b|super bowl|bóng bầu dục|american football|アメフト|미식축구/],
    ['cricket', /cricket|\bipl\b|the ashes|クリケット|크리켓/], ['cycling', /tour de france|đua xe đạp|cycling|cyclisme|radsport|ツール・ド・フランス|사이클/],
    ['motorsport', /\bf1\b|đua xe|モータースポーツ|레이싱/]];
  const hit = R.find(([, re]) => re.test(n));
  return hit ? hit[0] : null;
}
function fmtPostDate(s) {   // 2026-12-20 → 20/12 (hôm nay / mai / còn N ngày)
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s || ''); if (!m) return s;
  const d = Math.round((new Date(+m[1], +m[2] - 1, +m[3]) - new Date(new Date().toDateString())) / 864e5);
  return `${+m[3]}/${+m[2]}` + (d === 0 ? ' (hôm nay)' : d === 1 ? ' (mai)' : d > 1 ? ` (còn ${d} ngày)` : ' (đã qua)');
}
function renderIdeas(list, info) {
  renderIdeaCards('#ideaList', list);
  const m = ideaInfoText(info);
  if (m) $('#ideaList').insertAdjacentHTML('afterbegin', `<div class="idea-info">${m}</div>`);
}
// ℹ️ vì sao ra ít hơn số đã chọn: AI quá giờ / lọc trùng / sai quốc tịch / sai kiểu – và tool đã hỏi bù mấy lượt
function ideaInfoText(i) {
  if (!i || !i.asked) return '';
  const parts = [];
  if (i.timeouts) parts.push(`⏱️ AI tra web quá giờ ${i.timeouts} lần (lượt đó bị bỏ, tool hỏi tiếp lượt nhỏ)`);
  if (i.rounds > 1) parts.push(`➕ đã hỏi ${i.rounds} lượt (tự hỏi bù khi thiếu)`);
  const drop = [i.drop_dup && `${i.drop_dup} vì trùng video đã làm / ý tưởng đã gợi ý`, i.drop_nat && `${i.drop_nat} vì sai quốc tịch`,
    i.drop_type && `${i.drop_type} vì sai kiểu chuyện`].filter(Boolean);
  if (drop.length) parts.push(`🧹 AI đưa ${i.raw} ý tưởng, bỏ ${drop.join(', ')}`);
  if (i.error === 'time') parts.push('⌛ đã quá 20 phút nên dừng hỏi bù');
  else if (i.error) parts.push('⚠️ lượt hỏi bù bị lỗi, giữ các ý tưởng đã có');
  const ro = i.roster ? `👤 Danh sách cầu thủ: <b>${i.roster.total}</b> người, còn <b>${i.roster.left}</b> người chưa làm video${i.roster.more ? `, ${i.roster.more} người đã làm còn đào tiếp chuyện khác` : ''}. Lần này tìm ${i.roster.picked} người, ra ý tưởng cho ${i.roster.got} người`
    + (i.roster.miss && i.roster.miss.length ? ` (chưa tìm được chuyện: ${esc(i.roster.miss.slice(0, 8).join(', '))}${i.roster.miss.length > 8 ? '…' : ''} → lần sau thử lại, 2 lần không có thì bỏ qua)` : '')
    + ' – lần sau tool tự bốc người khác.' : '';
  if (i.got >= i.asked && !i.timeouts) return ro;                   // đủ số → chỉ báo danh sách cầu thủ
  const head = i.got < i.asked ? `ℹ️ Có ${i.got}/${i.asked} ý tưởng.` : `ℹ️ Đủ ${i.got}/${i.asked} ý tưởng.`;
  const tip = i.got < i.asked && i.drop_dup >= Math.max(3, i.raw / 2)
    ? '. Ngách này đã gợi ý / làm nhiều rồi → thử đổi Kiểu ý tưởng, gõ tên nhân vật ở ô yêu cầu, hoặc chọn ngách gần đó.' : '';
  return `<b>${head}</b> ${esc(parts.join(' · '))}${tip}${ro ? '<br>' + ro : ''}`;
}
function renderIdeaCards(sel, list, before) {
  $(sel).innerHTML = list.map((x, i) => `<div class="idea">
    <div class="body">
      <div class="t">${esc(x.title)}</div><div class="vi">${esc(x.title_vi || '')}</div>
      <div class="why">💬 ${esc(x.why_vi || '')}</div>
      <div class="meta"><span class="badge">${GENRE_VI[x.genre] || x.genre}${x.genre === 'ranking' && x.ranking_n ? ' ' + x.ranking_n : ''}</span>
        ${x.timely ? '<span class="badge hot">🔥 đang hot</span>' : '<span class="badge">♻️ không lỗi thời</span>'}
        ${x.layout ? `<span class="badge hot">${{analysis: '🔍 Dừng hình phân tích', tactics: '🏟️ Sa bàn chiến thuật', journey: '🗺️ Bản đồ hành trình', dohyo: '⚪ Võ đài sumo'}[x.layout] || ''}</span>` : ''}
        ${x.hot ? `<span class="badge">📌 ${esc(x.hot)}</span>` : ''}${x.post_date ? `<span class="badge hot">📅 đăng ${esc(fmtPostDate(x.post_date))}</span>` : ''}${x.deadline_vi ? `<span class="badge">⏰ ${esc(x.deadline_vi)}</span>` : ''}
        điểm ${x.score ?? '-'}/10</div>
    </div>
    <div class="idea-btns"><button class="primary" data-i="${i}">🎬 Làm video này</button>
      ${PF === 'facebook' ? `<button class="soft" data-fp="${i}" title="Bài đăng Facebook: 1 ảnh có chữ to + nội dung + hashtag">🖼️ Làm bài viết ảnh</button>` : ''}</div></div>`).join('') || '<p class="muted">Không có gợi ý nào.</p>';
  $$(sel + ' button[data-fp]').forEach(b => b.onclick = () => makeFbPosts([list[+b.dataset.fp]], b));
  $$(sel + ' button[data-i]').forEach(b => b.onclick = () => {
    if (before) before();
    fillFromIdea(list[+b.dataset.i]);
    openCreate();
    $('#newTitle').focus();
  });
  addBatch(sel, list.map(x => ({title: x.title, subject: x.subject, lang: x.lang, idea: x, fill: () => { if (before) before(); fillFromIdea(x); }})));
}
// Ô tích + thanh "🚀 Làm N video đã chọn" cho MỌI danh sách có nút "Làm video này"
// (gợi ý ý tưởng, lĩnh vực đang hot, ý tưởng từ bài báo, chuyện đời nhân vật).
// entries[k] ứng với khung .idea thứ k trong danh sách: {title, fill() điền form tạo video, article (bài báo gốc, nếu có)}
// 🌏 ngôn ngữ khi làm hàng loạt: "" = theo ngôn ngữ lúc tìm ý tưởng · mã nước · "all" = mỗi ý tưởng làm đủ các nước
function langFlag(id) {   // cờ nước của ngôn ngữ video
  const l = LANGS.find(x => x.id === id);
  return (l && l.flag) || {ja: '🇯🇵', ko: '🇰🇷', en: '🇺🇸', en_gb: '🇬🇧', fr: '🇫🇷', de: '🇩🇪', vi: '🇻🇳'}[id] || '🇯🇵';
}
function batchLangOptions() {
  const ls = LANGS.length ? LANGS : [{id: 'ja', vi: '🇯🇵 Tiếng Nhật'}, {id: 'ko', vi: '🇰🇷 Tiếng Hàn'}];
  const src = ($('#ideaLang') && $('#ideaLang').value) || 'ja';
  const cur = ls.find(l => l.id === src);
  return `<option value="">🌏 Theo ý tưởng${cur ? ' (' + esc(cur.vi) + ')' : ''}</option>`
    + ls.map(l => `<option value="${l.id}">${esc(l.vi)}</option>`).join('')
    + `<option value="all">🌏 Mỗi ý tưởng làm đủ ${ls.length} nước</option>`;
}
// 🖼️ tỉ lệ ảnh/video khi làm hàng loạt: "" = theo mẫu kênh / lần tạo gần nhất · số = % video
function batchRatioOptions() {
  let o = '<option value="">🖼️ Tỉ lệ ảnh/video: theo mẫu / lần trước</option>';
  for (let v = 0; v <= 100; v += 10) o += `<option value="${v}">🖼️ Ảnh ${100 - v}% · 🎬 Video ${v}%</option>`;
  return o;
}
// ⏱️ thời lượng khi làm hàng loạt: "" = theo mẫu kênh / lần tạo gần nhất · số giây
function batchDurOptions(custom = false, pf = PF) {
  const secs = pf === 'facebook' ? [25, 30, 35, 40, 45, 60].map(v => [v, v + ' giây'])
    : [[30, '30 giây'], [45, '45 giây'], [60, '60 giây'], [75, '75 giây'], [90, '90 giây'], [120, '2 phút'], [180, '3 phút']];
  return '<option value="">⏱️ Thời lượng: theo mẫu / lần trước</option>'
    + secs.map(([v, t]) => `<option value="${v}">⏱️ ${t}</option>`).join('')
    + (custom ? '<option value="custom">⏱️ Tự nhập số giây…</option>' : '');
}
function addBatch(sel, entries) {
  const box = $(sel);
  const cards = $$(sel + ' .idea');
  if (!box || !entries.length || cards.length !== entries.length) return;
  const bar = document.createElement('div');
  bar.className = 'idea-batch';
  bar.innerHTML = `<label><input type="checkbox" class="pick-all"> Chọn tất cả</label>
    <select class="batch-preset" title="Mẫu cài đặt theo kênh">${presetOptions($('#newPreset').value)}</select>
    <select class="batch-lang" title="Làm video tiếng nước nào">${batchLangOptions()}</select>
    <select class="batch-voice voice-pick" title="Giọng đọc">${voiceOptions($('#newVoice').value)}</select>
    <select class="batch-dur" title="Mỗi video dài bao lâu">${batchDurOptions(true)}</select>
    <input type="number" class="batch-dur-custom hidden" min="10" max="600" step="1" placeholder="số giây" title="Mỗi video dài bao nhiêu giây (10–600)">
    <select class="batch-ratio" title="Tỉ lệ ảnh / video trong mỗi video">${batchRatioOptions()}</select>
    <select class="batch-auto" title="Sau khi tạo">
      <option value="off">Chỉ viết content</option>
      <option value="voice">🎙️ Chạy content + giọng đọc</option>
      <option value="post">📝 Chạy bước 1, 2, 5 (content + giọng đọc + title, hashtag)</option>
      <option value="review">🤖 Tự chạy, dừng ở duyệt content</option>
      <option value="full">🚀 Chạy thẳng ra video</option></select>
    <select class="batch-var" title="🔀 Mỗi video làm thêm vài bản cùng câu chuyện, khác cách kể / ảnh / title (đăng ở nhiều kênh). Bản thêm có nhãn 🔀 Biến thể">
      <option value="0">Không làm biến thể</option><option value="1">🔀 +1 biến thể / video</option><option value="2">🔀 +2 biến thể / video</option>
      <option value="3">🔀 +3 biến thể / video</option></select>
    <button class="primary batch-go" disabled>🚀 Làm các video đã chọn</button>
    ${PF === 'facebook' && entries.every(e => e.idea) ? '<button class="soft batch-fbpost" disabled title="Mỗi ý tưởng đã chọn → 1 bài viết ảnh Facebook (1 ảnh có chữ to + nội dung)">🖼️ Làm bài viết ảnh</button>' : ''}
    <button class="ghost batch-hot" title="Đo mỗi ý tưởng: bao nhiêu báo nhắc tới trong 48 giờ, có trong xu hướng tìm kiếm Google không, tuần này YouTube đã có bao nhiêu video về nó (không tốn lượt Claude, khoảng 10–30 giây)">🌡️ Chấm độ hot</button>
    <span class="muted">Tích nhiều ý tưởng → tool tạo hết và viết content cùng lúc, mỗi video mở ở 1 tab mới.</span>
    <div class="hint batch-msg"></div>`;
  box.prepend(bar);
  bar.querySelector('.batch-auto').value = (() => { try { return localStorage.getItem('shorts_batch_auto') || 'review'; } catch { return 'review'; } })();
  bar.querySelector('.batch-var').value = (() => { try { return localStorage.getItem('shorts_batch_var') || '0'; } catch { return '0'; } })();
  const br = bar.querySelector('.batch-ratio');
  try { const v = localStorage.getItem('shorts_batch_ratio') || ''; if ([...br.options].some(o => o.value === v)) br.value = v; } catch {}
  const bd = bar.querySelector('.batch-dur'), bdc = bar.querySelector('.batch-dur-custom');
  try { const v = localStorage.getItem(pk('shorts_batch_dur')) || ''; if ([...bd.options].some(o => o.value === v)) bd.value = v;
        bdc.value = localStorage.getItem(pk('shorts_batch_dur_custom')) || ''; } catch {}
  const bdSync = () => bdc.classList.toggle('hidden', bd.value !== 'custom');
  bd.onchange = () => { bdSync(); if (bd.value === 'custom') bdc.focus(); };
  bdSync();
  const bl = bar.querySelector('.batch-lang');
  try { const v = localStorage.getItem('shorts_batch_lang') || ''; if ([...bl.options].some(o => o.value === v)) bl.value = v; } catch {}
  const checks = cards.map((card, k) => {
    const lab = document.createElement('label');
    lab.className = 'pick';
    lab.title = 'Tích để làm nhiều video một lúc';
    lab.innerHTML = `<input type="checkbox" data-pick="${k}">`;
    card.prepend(lab);
    return lab.firstChild;
  });
  const btn = bar.querySelector('.batch-go'), all = bar.querySelector('.pick-all');
  const picks = () => checks.filter(c => c.checked).map(c => entries[+c.dataset.pick]);
  const sync = () => {
    checks.forEach(c => c.closest('.idea').classList.toggle('picked', c.checked));
    const n = picks().length;
    btn.disabled = !n;
    btn.textContent = n ? `🚀 Làm ${n} video đã chọn` : '🚀 Làm các video đã chọn';
    const fpb = bar.querySelector('.batch-fbpost');
    if (fpb) { fpb.disabled = !n; fpb.textContent = n ? `🖼️ Làm ${n} bài viết ảnh` : '🖼️ Làm bài viết ảnh'; }
    all.checked = !!n && n === checks.length;
  };
  checks.forEach(c => c.onchange = sync);
  bar.querySelector('.batch-hot').onclick = () => scoreHot(box, bar, cards, entries);
  if (bar.querySelector('.batch-fbpost')) bar.querySelector('.batch-fbpost').onclick = async e => {
    await makeFbPosts(picks().map(x => x.idea), e.target);
    checks.forEach(c => { c.checked = false; }); sync();
  };
  all.onchange = () => { checks.forEach(c => { c.checked = all.checked; }); sync(); };
  btn.onclick = async () => {
    const auto = bar.querySelector('.batch-auto').value, preset = bar.querySelector('.batch-preset').value;
    const voice = bar.querySelector('.batch-voice').value, lang = bar.querySelector('.batch-lang').value;
    const ratio = br.value, nvar = +bar.querySelector('.batch-var').value || 0;
    try { localStorage.setItem('shorts_batch_var', String(nvar)); } catch {}
    let dur = bd.value;
    if (dur === 'custom') {
      const s = Math.round(+bdc.value);
      if (!(s >= 10 && s <= 600)) { alert('Nhập thời lượng từ 10 đến 600 giây'); bdc.focus(); return; }
      if (PF === 'facebook' && s <= 20) { alert('Video Facebook phải trên 20 giây – nhập từ 22 giây trở lên nhé'); bdc.focus(); return; }
      dur = String(s);
      try { localStorage.setItem(pk('shorts_batch_dur_custom'), dur); } catch {}
    }
    try { localStorage.setItem(pk('shorts_batch_dur'), bd.value); localStorage.setItem('shorts_batch_auto', auto); localStorage.setItem('shorts_batch_lang', lang); localStorage.setItem('shorts_batch_ratio', ratio); } catch {}
    await makeIdeas(picks(), bar.querySelector('.batch-msg'), btn, {auto, preset, voice, lang, ratio, dur, nvar});
    checks.forEach(c => { c.checked = false; });
    sync();
  };
}
// 🌡️ chấm độ hot: gắn nhãn vào từng ý tưởng, danh sách phẳng thì xếp ý tưởng hot nhất lên đầu
async function scoreHot(box, bar, cards, entries) {
  const b = bar.querySelector('.batch-hot'), msg = bar.querySelector('.batch-msg');
  b.disabled = true; b.textContent = '⏳ Đang đo độ hot...';
  try {
    const lang = $('#ideaLang').value;
    const r = await api('/api/hotness', {method: 'POST', json: {lang, items: entries.map(e => ({title: e.title, subject: e.subject || ''}))}});
    const res = r.results || [];
    cards.forEach((card, k) => {
      const x = res[k]; if (!x) return;
      card.querySelectorAll('.hotness').forEach(e => e.remove());
      const el = document.createElement('div');
      el.className = 'hotness' + (x.score >= 60 ? ' hi' : x.score < 25 ? ' lo' : '');
      el.innerHTML = x.error ? `🌡️ <span class="muted">${esc(x.error)}</span>`
        : `🌡️ <b>${x.score}</b> · ${x.tags.map(esc).join(' · ')}
           <span class="muted">· “${esc(x.subject)}”: ${x.news.items} tin / ${x.news.sources} báo trong 48h${x.trend ? ' · 📈 có trong Google Trends' : ''}
           · ▶️ YouTube tuần này ${x.youtube.videos} video${x.youtube.views ? ' (' + x.youtube.views.toLocaleString('vi-VN') + ' lượt xem)' : ''}</span>`
          + (x.warn ? ` <span class="muted" title="${esc(x.warn)}">⚠️</span>` : '');
      (card.querySelector('.body') || card).appendChild(el);
      card.dataset.hot = x.error ? -1 : x.score;
    });
    if (cards.every(c => c.parentElement === box)) {      // danh sách phẳng → hot nhất lên đầu
      [...cards].sort((a, c) => (+c.dataset.hot) - (+a.dataset.hot)).forEach(c => box.appendChild(c));
    }
    msg.textContent = '🌡️ Đã chấm độ hot' + (cards.every(c => c.parentElement === box) ? ' – ý tưởng hot nhất đã xếp lên đầu.' : '.');
  } finally { b.disabled = false; b.textContent = '🌡️ Chấm độ hot'; }
}
// "🚀 Làm N video đã chọn": tạo N video (thời lượng, khán giả lấy theo mẫu / lần tạo gần nhất; tỉ lệ ảnh/video chọn ở thanh),
// bắt đầu viết content cho cả N cùng lúc, mỗi video mở ở 1 tab mới (/?p=<id>)
async function makeIdeas(sel0, msg, btn, opt = {}) {
  if (!sel0.length) return;
  const langIds = opt.lang === 'all' ? (LANGS.length ? LANGS.map(l => l.id) : ['ja', 'ko']) : [opt.lang || ''];
  const sel = sel0.flatMap(x => langIds.map(l => ({...x, lang: l})));
  if (!confirm(`Tạo ${sel.length} video${langIds.length > 1 ? ` (${sel0.length} ý tưởng × ${langIds.length} nước)` : ''} và bắt đầu viết content cho cả ${sel.length} cùng lúc?\n`
               + 'Mỗi video mở ở 1 tab mới. ' + (opt.dur ? `Mỗi video dài ${opt.dur} giây; khán giả` : 'Thời lượng, khán giả') + ' lấy theo mẫu / lần tạo video gần nhất'
               + (opt.ratio ? `; tỉ lệ ảnh ${100 - opt.ratio}% · video ${opt.ratio}%.` : ', tỉ lệ ảnh/video cũng vậy.')
               + (opt.nvar ? `\n🔀 Mỗi video làm thêm ${opt.nvar} biến thể (tổng ${sel.length * (1 + opt.nvar)} video), bản thêm có nhãn 🔀 Biến thể, không mở tab.` : ''))) return;
  const ratioBefore = $('#newRatio').value;
  // mở sẵn các tab ngay lúc bấm (trình duyệt chỉ cho mở tab trong lúc bấm; mở sau khi chờ sẽ bị chặn)
  const wins = sel.map(() => { try { return window.open('', '_blank'); } catch { return null; } });
  wins.forEach(w => { try { if (w) w.document.write('<p style="font:16px sans-serif;padding:24px">⏳ Đang tạo video...</p>'); } catch {} });
  btn.disabled = true;
  const made = [];
  let nvMade = 0;
  for (const [i, x] of sel.entries()) {
    msg.textContent = `⏳ Đang tạo video ${i + 1}/${sel.length}: ${x.title}`;
    try {
      if (opt.preset !== undefined) applyPreset(opt.preset);
      x.fill();
      if (opt.ratio !== undefined && opt.ratio !== '') { $('#newRatio').value = opt.ratio; newRatioLabel(); }
      const srcLang = $('#newLang').value;
      if (x.lang && x.lang !== srcLang) {
        // 🌏 làm bằng tiếng nước khác ý tưởng: title gốc → chủ đề, để AI tự viết title bằng tiếng nước đó
        const t = $('#newTitle').value.trim(), tp = $('#newTopic').value.trim();
        $('#newTopic').value = [t && `元のアイデア（別の言語のタイトル。内容をこの動画の言語で書き、タイトルも新しく作る）: ${t}`, tp].filter(Boolean).join('\n');
        $('#newTitle').value = '';
        $('#newLang').value = x.lang;
      }
      const body = createPayload();
      if (!body) break;
      if (opt.dur) body.duration = +opt.dur;                                         // ⏱️ thời lượng chọn ở thanh hàng loạt
      if (opt.ratio !== undefined && opt.ratio !== '') body.ratio_locked = true;   // tỉ lệ bạn chọn ở thanh hàng loạt → giữ đúng
      body.article = x.article || null;
      body.auto = opt.auto && opt.auto !== 'off' ? opt.auto : (opt.auto === 'off' ? undefined : body.auto);
      if (opt.voice !== undefined) body.voice_name = opt.voice || undefined;
      const p = await api('/api/projects', {method: 'POST', json: body});
      if (!body.auto) await api(`/api/projects/${p.id}/script`, {method: 'POST', json: {}});
      made.push({id: p.id, title: x.title, win: wins[i]});
      if (wins[i]) wins[i].location.href = `/?p=${encodeURIComponent(p.id)}`;
      if (opt.nvar) {                                                             // 🔀 biến thể của video vừa tạo
        try {
          const r = await api(`/api/projects/${p.id}/variants`, {method: 'POST', json: {n: opt.nvar, auto: body.auto || ''}});
          nvMade += (r.ids || []).length;
        } catch {}
      }
    } catch (e) {
      if (wins[i]) wins[i].close();
    }
  }
  $('#newTitle').value = ''; $('#newTopic').value = '';
  if (opt.ratio !== undefined && opt.ratio !== '') { $('#newRatio').value = ratioBefore; newRatioLabel(); }
  loadList();
  const blocked = made.filter(m => !m.win);
  msg.innerHTML = `✅ Đã tạo ${made.length}/${sel.length} video${nvMade ? ` + ${nvMade} biến thể (nhãn 🔀)` : ''}, ${opt.auto && opt.auto !== 'off' ? 'đã xếp hàng tự chạy (xem ở 📋 Tổng quan)' : 'đang viết content'}.`
    + (blocked.length ? ` Trình duyệt đã chặn mở ${blocked.length} tab – bấm để mở (hoặc cho phép pop-up cho trang này ở thanh địa chỉ để lần sau tự mở):<br>`
      + blocked.map(m => `<a href="/?p=${encodeURIComponent(m.id)}" target="_blank" rel="noopener">🔗 ${esc(m.title)}</a>`).join('<br>') : '');
}
// Claude hay gắn "🏯 Lịch sử" cho chuyện thể thao ngày xưa → vẫn là video thể thao (không ép 100% ảnh, không dùng bố cục lịch sử)
const REAL_SPORTS = ['baseball', 'basketball', 'soccer', 'sumo', 'boxing', 'horse', 'esports', 'golf', 'volleyball', 'figure',
  'tabletennis', 'tennis', 'rugby', 'ekiden', 'motorsport', 'nfl', 'cricket', 'cycling', 'badminton', 'archery', 'shorttrack', 'prowres', 'keirin'];
function sportsNotHistory(sp) {
  if ($('#newGenre').value === 'history' && REAL_SPORTS.includes(sp)) { $('#newGenre').value = 'sports'; toggleNewsBox(); }
}
// điền form "Tạo video mới" từ 1 ý tưởng (môn, kiểu video, thể loại, ngôn ngữ…)
function fillFromIdea(x) {
  {
    $('#newLang').value = x.lang || $('#ideaLang').value;     // ngôn ngữ ý tưởng được viết
    $('#newGenre').value = x.genre; toggleNewsBox();
    if (x.genre === 'ranking' && x.ranking_n) {
      const n = String(x.ranking_n); if ([...$('#rankN').options].some(o => o.value === n)) $('#rankN').value = n;
    }
    $('#newTitle').value = x.title; $('#newTopic').value = x.topic || '';
    // 🎨 ý tưởng gợi ý cho 1 bố cục riêng → video dùng luôn bố cục đó
    if (x.layout && [...$('#newLayout').options].some(o => o.value === x.layout)) $('#newLayout').value = x.layout;
    // môn theo CHÍNH ý tưởng: AI ghi sẵn → đoán theo title / nội dung ý tưởng → "Khác"
    // (không dựa vào ô Ngách lúc gợi ý, không giữ môn của lần tạo trước)
    const sp = (x.sport && SPORT_IDS.includes(x.sport) && x.sport)
      || detectSport([x.title, x.title_vi, x.topic, x.subject].filter(Boolean).join(' ').toLowerCase()) || 'other';
    $('#newSport').value = sp;
    sportsNotHistory(sp);
    storyBoxToggle();
    fillStory($('#newStory'), $('#newSport').value, x.story_type
      || (['money', 'family', 'salary', 'roster'].includes($('#ideaStory').value) ? ($('#newSport').value === 'sumo' ? 'sumo_money' : 'money')
          : $('#ideaStory').value === 'incident' ? 'incident'
          : $('#ideaStory').value === 'spend' && $('#newSport').value !== 'sumo' ? 'spend' : 'auto'));
    historyRatio();
  }
}
// ---- tìm chuyện đời nhân vật
const SPORT_IDS = ['baseball', 'basketball', 'soccer', 'sumo', 'boxing', 'horse', 'esports', 'idol', 'kpop', 'owarai', 'history', 'other',
  'golf', 'volleyball', 'figure', 'tabletennis', 'tennis', 'rugby', 'ekiden', 'motorsport', 'tycoon', 'showa_star',
  'badminton', 'archery', 'shorttrack', 'nfl', 'cricket', 'cycling',
  'prowres', 'keirin', 'shogi', 'celeb', 'trot', 'chaebol', 'lottery',
  'country', 'jp_tech', 'train_car', 'showa_life'];
function renderStories(list) {
  $('#storyList').innerHTML = list.map((x, i) => `<div class="idea">
    <div class="body">
      <div class="t">${esc(x.title)}</div><div class="vi">${esc(x.title_vi || '')}</div>
      ${x.hook ? `<div class="why">🎣 ${esc(x.hook)}</div>` : ''}
      <div class="why">📖 ${esc(x.summary_vi || '')}</div>
      <div class="meta"><span class="badge">${GENRE_VI[x.genre] || x.genre}</span>
        ${x.era ? `<span class="badge">🕰 ${esc(x.era)}</span>` : ''}
        ${x.known ? `<span class="badge ${/あまり|덜|잘 알려지지/.test(x.known) ? 'hot' : ''}">${esc(x.known)}</span>` : ''}
        điểm ${x.score ?? '-'}/10</div>
      ${(x.sources || []).map(s => `<a class="src-link" href="${esc(s.url)}" target="_blank" rel="noopener">🔗 ${esc(s.title || s.url)}</a>`).join('')}
    </div>
    <button class="primary" data-s="${i}">🎬 Làm video này</button></div>`).join('') || '<p class="muted">Không tìm được chuyện nào.</p>';
  $$('#storyList button[data-s]').forEach(b => b.onclick = () => {
    fillFromStory(list[+b.dataset.s]);
    openCreate();
    $('#newTitle').focus();
  });
  addBatch('#storyList', list.map(x => ({title: x.title, subject: x.subject || x.person || $('#storyPerson')?.value, fill: () => fillFromStory(x)})));
}
function fillFromStory(x) {
  {
    $('#newLang').value = $('#ideaLang').value;
    $('#newGenre').value = x.genre; toggleNewsBox();
    // môn luôn lấy theo chuyện (kể cả thể loại 👤 Tiểu sử): chuyện cầu thủ bóng chày → bóng chày, không giữ môn đang chọn sẵn
    $('#newSport').value = SPORT_IDS.includes(x.sport) ? x.sport : 'other';
    if ($('#newAudience')) $('#newAudience').value = $('#ideaAudience').value;
    $('#newTitle').value = x.title;
    $('#newTopic').value = [x.topic || '', x.hook ? `冒頭の一文の案: ${x.hook}` : '',
      ...(x.sources || []).map(s => `出典: ${s.title || ''} ${s.url}`)].filter(Boolean).join('\n');
    storyBoxToggle();
    fillStory($('#newStory'), $('#newSport').value, x.story_type || 'auto');
    historyRatio();
  }
}
$('#btnStories').onclick = async () => {
  const person = $('#storyPerson').value.trim();
  if (!person) return alert('Nhập tên nhân vật nhé');
  const b = $('#btnStories'); b.disabled = true; b.textContent = '⏳ Claude đang tra cứu (3–7 phút)...';
  const pf = PF;
  try {
    const list = await api('/api/stories', {method: 'POST', json: {lang: $('#ideaLang').value, person,
      count: +$('#storyCount').value, audience: $('#ideaAudience').value}});
    try { localStorage.setItem(pk('shorts_stories', pf), JSON.stringify(list)); } catch {}
    notify('📖', `Đã tìm được ${list.length} chuyện về ${person}`, 'Bấm “Làm video này” ở chuyện bạn thích', 'ok', () => showOnly('#ideas'));
    if (pf === PF) renderStories(list);
  } finally { b.disabled = false; b.textContent = '🔎 Tìm chuyện đời'; }
};
// 🔥 [lĩnh vực] đang hot
function buildHotChips(sports) {
  $('#hotChips').innerHTML = sports.map(s => {
    const name = s.vi.replace(/…$/, '');
    return `<a data-sp="${s.id}" title="Xem ${esc(name)} đang hot chuyện gì">🔥 ${esc(name)} đang hot</a>`;
  }).join('');
  $$('#hotChips a').forEach(a => a.onclick = () => runHot(a));
}
function renderHot(d) {
  renderIdeas(d.ideas || []);
  const hot = (d.hot || []).map(h => `<div class="h"><b>${esc(h.topic_vi || h.topic)}</b>${h.date ? ` <span class="muted">(${esc(h.date)})</span>` : ''}
      — ${esc(h.why_vi || '')} ${(h.sources || []).slice(0, 2).map(s => `<a class="src-link" href="${esc(s.url)}" target="_blank" rel="noopener">🔗 ${esc(s.title || 'nguồn')}</a>`).join(' ')}</div>`).join('');
  const name = d.name || '';
  $('#ideaList').insertAdjacentHTML('afterbegin', `<div class="hotbox"><h4>🔥 ${esc(name)} đang hot</h4>${hot || '<span class="muted">Không tìm được chủ đề nổi bật.</span>'}</div>`);
}
async function runHot(a) {
  const name = a.textContent.replace(/^🔥 /, '').replace(/ đang hot$/, '');
  $$('#hotChips a').forEach(x => { x.classList.toggle('on', x === a); x.classList.add('busy'); });
  const old = a.textContent; a.textContent = `⏳ Đang tra ${name}... (3–7 phút)`;
  const pf = PF;
  try {
    const d = await api('/api/trending', {method: 'POST', json: {lang: $('#ideaLang').value, sport: a.dataset.sp,
      count: +$('#ideaCount').value, audience: $('#ideaAudience').value}});
    d.name = name;
    try { localStorage.setItem(pk('shorts_ideas', pf), JSON.stringify(d.ideas || [])); } catch {}
    notify('🔥', `${name} đang hot: ${(d.ideas || []).length} ý tưởng`, 'Bấm “Làm video này” ở ý tưởng bạn thích', 'ok', () => showOnly('#ideas'));
    if (pf !== PF) return;
    renderHot(d);
    $('#ideaList').scrollIntoView({behavior: 'smooth'});
  } finally { a.textContent = old; $$('#hotChips a').forEach(x => x.classList.remove('busy')); }
}
// 📅 dịp sắp tới & 🎂 ngày này năm xưa
async function loadCalendar() {
  if (!$('#calSport').options.length) {
    $('#calSport').innerHTML = $('#artSport').innerHTML
      + '<option value="other">🏅 Môn khác (darts, bóng ném, thể thao mùa đông…)</option>';
    try { const v = localStorage.getItem('shorts_cal_sport'); if (v && [...$('#calSport').options].some(o => o.value === v)) $('#calSport').value = v; } catch {}
  }
  let d = {events: []};
  try { d = await api(`/api/calendar?lang=${encodeURIComponent($('#ideaLang').value)}&sport=${encodeURIComponent($('#calSport').value)}`); } catch {}
  CAL_EVENTS = d.events || [];
  $('#calEvents').innerHTML = CAL_EVENTS.map((e, i) => `<div class="cal-ev${e.now ? ' now' : ''}">
      <span class="when">${e.now ? '🟢 đang diễn ra' : '⏳ ' + esc(e.label_vi)}</span>
      <b>${esc(e.name_vi)}</b> <span class="muted">${esc(e.start.slice(5).split('-').reverse().join('/'))}–${esc(e.end.slice(5).split('-').reverse().join('/'))}</span>
      <button class="soft small" data-cal="${i}">💡 Gợi ý ý tưởng cho dịp này</button></div>`).join('')
    || '<p class="muted">30 ngày tới chưa có dịp nào trong lịch cho lĩnh vực này – bấm 🎂 để tìm ngày kỷ niệm.</p>';
  $$('#calEvents button[data-cal]').forEach(b => b.onclick = () => runCal(b, CAL_EVENTS[+b.dataset.cal]));
}
let CAL_EVENTS = [];
async function runCal(btn, event) {
  const all = [$('#btnCalAll'), ...$$('#calEvents button')];
  all.forEach(x => { x.disabled = true; });
  const old = btn.textContent; btn.textContent = '⏳ Claude đang tra lịch (3–7 phút)...';
  const sport = $('#calSport').value;
  try { localStorage.setItem('shorts_cal_sport', sport); } catch {}
  const pf = PF;
  try {
    const d = await api('/api/calendar/ideas', {method: 'POST', json: {lang: $('#ideaLang').value, sport, event: event || null,
      count: +$('#ideaCount').value, audience: $('#ideaAudience').value}});
    const name = event ? event.name_vi : 'dịp sắp tới & ngày này năm xưa';
    notify('📅', `${name}: ${(d.ideas || []).length} ý tưởng`, 'Bấm “Làm video này” ở ý tưởng bạn thích', 'ok', () => showOnly('#ideas'));
    if (pf !== PF) return;
    $('#calHot').innerHTML = `<div class="hotbox"><h4>📅 ${esc(name)}</h4>${(d.hot || []).map(h => `<div class="h"><b>${esc(h.topic_vi || h.topic)}</b>${h.date ? ` <span class="muted">(${esc(h.date)})</span>` : ''}
      — ${esc(h.why_vi || '')} ${(h.sources || []).slice(0, 2).map(s => `<a class="src-link" href="${esc(s.url)}" target="_blank" rel="noopener">🔗 ${esc(s.title || 'nguồn')}</a>`).join(' ')}</div>`).join('')
      || '<span class="muted">Không tìm được dịp nào.</span>'}</div>`;
    renderIdeaCards('#calList', d.ideas || []);
    $('#calHot').scrollIntoView({behavior: 'smooth'});
  } finally { btn.textContent = old; all.forEach(x => { x.disabled = false; }); }
}
$('#calSport').onchange = loadCalendar;
$('#ideaLang').addEventListener('change', loadCalendar);
$('#btnCalAll').onclick = () => runCal($('#btnCalAll'), null);
$('#btnIdeasOpen').addEventListener('click', loadCalendar);
// 📰 ý tưởng từ bài báo mới nhất
function renderArticles(d) {
  const arts = d.articles || [];
  $('#articleList').innerHTML = arts.map((a, i) => `<div class="art">
    <div class="head">
      <div class="t">📰 ${esc(a.title)}</div><div class="vi">${esc(a.title_vi || '')}</div>
      <div class="meta">${esc(a.source || '')}${a.date ? ' · ' + esc(a.date) : ''}</div>
      <div class="sum">${esc(a.summary_vi || '')}</div>
      <a class="src-link" href="${esc(a.url)}" target="_blank" rel="noopener">🔗 Đọc bài báo</a>
    </div>
    ${(a.ideas || []).map((x, j) => `<div class="idea">
      <div class="body"><div class="t">${esc(x.title)}</div><div class="vi">${esc(x.title_vi || '')}</div>
        ${x.angle_vi ? `<div class="why">🎯 ${esc(x.angle_vi)}</div>` : ''}
        <div class="meta"><span class="badge">${GENRE_VI[x.genre] || x.genre}${x.genre === 'ranking' && x.ranking_n ? ' ' + x.ranking_n : ''}</span> điểm ${x.score ?? '-'}/10</div></div>
      <button class="primary" data-a="${i}" data-j="${j}">🎬 Làm video này</button></div>`).join('')}
  </div>`).join('') || '<p class="muted">Không tìm được bài báo nào trong khoảng thời gian này. Thử chọn khoảng dài hơn.</p>';
  $$('#articleList button[data-a]').forEach(b => b.onclick = () => {
    const art = fillFromArticle(d, arts[+b.dataset.a], arts[+b.dataset.a].ideas[+b.dataset.j]);
    openCreate(art);
    $('#newTitle').focus();
  });
  addBatch('#articleList', arts.flatMap(a => (a.ideas || []).map(x => {
    const {ideas, ...art} = a;
    return {title: x.title, subject: x.subject, fill: () => fillFromArticle(d, a, x), article: art};
  })));
}
// điền form tạo video từ 1 ý tưởng của bài báo → trả về bài báo gốc (để viết theo bài báo)
function fillFromArticle(d, a, x) {
  {
    $('#newLang').value = $('#ideaLang').value;
    $('#newGenre').value = x.genre; toggleNewsBox();
    if (x.genre === 'ranking' && x.ranking_n) {
      const n = String(x.ranking_n); if ([...$('#rankN').options].some(o => o.value === n)) $('#rankN').value = n;
    }
    if (SPORT_IDS.includes(x.sport || d.sport)) $('#newSport').value = x.sport || d.sport;
    sportsNotHistory($('#newSport').value);
    if ($('#newAudience')) $('#newAudience').value = $('#ideaAudience').value;
    $('#newTitle').value = x.title; $('#newTopic').value = x.topic || '';
    storyBoxToggle();
    fillStory($('#newStory'), $('#newSport').value, x.story_type || 'auto');
    historyRatio();
    const {ideas, ...art} = a;
    return art;
  }
}
$('#btnArticles').onclick = async () => {
  const b = $('#btnArticles'); b.disabled = true; b.textContent = '⏳ Claude đang đọc báo (3–6 phút)...';
  const sport = $('#artSport').value, name = $('#artSport').selectedOptions[0]?.textContent || '';
  try { localStorage.setItem('shorts_art_sport', sport); } catch {}
  const pf = PF;
  try {
    const d = await api('/api/articles', {method: 'POST', json: {lang: $('#ideaLang').value, sport,
      days: +$('#artDays').value, count: +$('#artCount').value, audience: $('#ideaAudience').value}});
    try { localStorage.setItem(pk('shorts_articles', pf), JSON.stringify(d)); } catch {}
    notify('📰', `${name}: ${(d.articles || []).length} bài báo mới`, 'Bấm “Làm video này” ở ý tưởng bạn thích', 'ok', () => showOnly('#ideas'));
    if (pf !== PF) return;
    renderArticles(d);
    $('#articleList').scrollIntoView({behavior: 'smooth'});
  } finally { b.disabled = false; b.textContent = '📰 Tìm bài báo mới nhất'; }
};
// ✍️ tự nhập yêu cầu → Claude tìm ý tưởng đúng theo yêu cầu
$('#btnIdeaReq').onclick = async () => {
  const req = $('#ideaRequest').value.trim();
  if (!req) return alert('Nhập yêu cầu trước nhé (VD: cầu thủ từng làm nghề khác trước khi nổi tiếng)');
  const b = $('#btnIdeaReq'); b.disabled = true; b.textContent = '⏳ Claude đang tìm theo yêu cầu (2–6 phút)...';
  try { localStorage.setItem('shorts_idea_req', req); } catch {}
  const pf = PF;
  try {
    const r = await api('/api/ideas', {method: 'POST', json: {lang: $('#ideaLang').value, niche: '', request: req,
      genre: $('#ideaGenre').value, count: +$('#ideaCount').value, audience: $('#ideaAudience').value, story: $('#ideaStory').value,
      layout: $('#ideaLayout').value}});
    const list = Array.isArray(r) ? r : (r.ideas || []), info = r.info;
    try { localStorage.setItem(pk('shorts_ideas', pf), JSON.stringify(list)); } catch {}
    notify("✍️", `Đã có ${list.length}${info && list.length < info.asked ? "/" + info.asked : ""} ý tưởng theo yêu cầu`, 'Bấm “Làm video này” ở ý tưởng bạn thích', 'ok', () => showOnly('#ideas'));
    if (pf !== PF) return;
    renderIdeas(list, info);
    $('#ideaList').scrollIntoView({behavior: 'smooth'});
  } finally { b.disabled = false; b.textContent = '🔎 Tìm ý tưởng theo yêu cầu'; }
};
try { const r = localStorage.getItem('shorts_idea_req'); if (r) $('#ideaRequest').value = r; } catch {}
// 🎨 bố cục cho gợi ý ý tưởng: nhớ lựa chọn; chọn bố cục riêng thì ô Kiểu ý tưởng không dùng
function ideaLayoutUi() { $('#ideaStory').disabled = !!$('#ideaLayout').value; }
try { const v = localStorage.getItem('shorts_idea_layout'); if (v && [...$('#ideaLayout').options].some(o => o.value === v)) $('#ideaLayout').value = v; } catch {}
$('#ideaLayout').onchange = () => { try { localStorage.setItem('shorts_idea_layout', $('#ideaLayout').value); } catch {} ideaLayoutUi(); };
ideaLayoutUi();
$('#btnIdeas').onclick = async () => {
  const b = $('#btnIdeas'); b.disabled = true; b.textContent = '⏳ Claude đang tra cứu (2–6 phút)...';
  const pf = PF;
  try {
    const r = await api('/api/ideas', {method: 'POST', json: {lang: $('#ideaLang').value, niche: $('#ideaNiche').value,
      genre: $('#ideaGenre').value, count: +$('#ideaCount').value, audience: $('#ideaAudience').value,
      story: $('#ideaStory').value, layout: $('#ideaLayout').value}});
    const list = Array.isArray(r) ? r : (r.ideas || []), info = r.info;
    if (IDEA_SP) list.forEach(x => { x.sport = IDEA_SP; });
    try { localStorage.setItem(pk('shorts_ideas', pf), JSON.stringify(list)); } catch {}
    notify("💡", `Đã có ${list.length}${info && list.length < info.asked ? "/" + info.asked : ""} ý tưởng`, 'Bấm “Làm video này” ở ý tưởng bạn thích', 'ok', () => showOnly('#ideas'));
    if (pf === PF) renderIdeas(list, info);
  } finally { b.disabled = false; b.textContent = '✨ Gợi ý ngay'; }
};

$('#lnkSettings').onclick = async e => {
  e.preventDefault();
  const s = await api('/api/settings');
  gLoginLabel();
  $('#sAudience').value = s.default_audience || 'all';
  await loadVoiceLib();
  $('#sDefVoices').innerHTML = (LANGS.length ? LANGS : [{id: 'ja', vi: '🇯🇵 Tiếng Nhật'}, {id: 'ko', vi: '🇰🇷 Tiếng Hàn'}]).map(l =>
    `<div><label>${esc(l.vi)}</label><select data-dv="${l.id}">${voiceOptions((s.default_voices || {})[l.id] || '', '— chưa đặt —')}</select></div>`).join('');
  await loadMyBgm(s.default_bgm || 'auto');
  $('#sBgmVol').value = Math.round((s.default_bgm_volume ?? 0.15) * 100); $('#sBgmVolVal').textContent = $('#sBgmVol').value;
  $('#sSlotC').value = s.auto_claude_slots || 2; $('#sSlotM').value = s.auto_media_slots || 2; $('#sSlotT').value = s.auto_tts_slots || 1; $('#sReadyDir').value = s.ready_dir || ''; $('#sCleanH').value = s.clean_hours ?? 24; $('#sCleanOld').checked = !!s.clean_old;
  setModel(s.claude_model || ''); $('#sWriter').value = s.writer_provider || 'claude';
  let srcOn = s.sources_v2 ? (s.image_sources || []) : [...(s.image_sources || []), 'naver', 'news'];
  if (!s.sources_v3) srcOn = [...srcOn, 'google'];
  $$('.src').forEach(c => c.checked = srcOn.includes(c.value));
  $('#sEnc').value = s.video_encoder; $('#sSize').value = s.subtitle_size; $('#sMediaH').value = s.media_height; $('#sMediaHK').value = s.media_height_korea; $('#sGap').value = s.sub_gap; $('#sFont').value = s.subtitle_font;
  $('#sHL').checked = s.use_claude_for_highlight; $('#sFB').checked = s.facebook_video !== false; $('#sVerify').checked = s.verify_person_video !== false; $('#sPick').checked = s.smart_image_pick !== false;
  $('#sCoverAi').value = s.cover_ai || 'antigravity'; $('#sAiMedia').value = s.ai_media || 'image'; $('#sCoverText').checked = !!s.cover_labels; $('#sAiEditLabel').checked = !!s.ai_edit_label; $('#sVision').value = s.vision_provider || 'claude'; $('#sAgyCmd').value = s.agy_command || ''; $('#sGemKey').value = s.gemini_api_key || '';
  $('#sGemModel').value = s.gemini_model || ''; visToggle(); $('#visTestOut').textContent = ''; $('#sFact').checked = s.fact_check !== false; $('#sRet').checked = s.retention_edit !== false; $('#sZoom').checked = !!s.image_zoom; $('#sYtCk').value = s.youtube_cookies || 'auto'; $('#sYtCkFile').value = s.youtube_cookies_file || ''; $('#sSteps').value = s.tts_num_step;
  showOnly('#settings');
  loadRefs();
  $('#checkOut').textContent = 'Đang kiểm tra...';
  const c = await api('/api/check');
  $('#checkOut').textContent = [
    `FFmpeg: ${c.ffmpeg ? '✅' : '❌ chưa cài'}`, `Claude CLI: ${c.claude ? '✅' : '❌ chưa cài'}`,
    `Font sub: ${c.font ? '✅' : '❌ chạy install.bat lại'}`, `OmniVoice: ${c.omnivoice ? '✅' : '❌ chưa cài'}`,
    `GPU NVIDIA: ${c.cuda ? '✅ ' + c.gpu : '❌ không thấy (giọng đọc sẽ rất chậm)'}`].join('\n');
};
async function loadMyBgm(cur) {   // ⚙️ Cài đặt → 🎵 Nhạc nền mặc định + danh sách nhạc của bạn
  const list = await api('/api/bgm'), mine = list.filter(x => !x.endsWith('(tool).m4a'));
  $('#sDefBgm').innerHTML = `<option value="auto">🎼 Nhạc tool tự soạn, chọn theo thể loại</option>
    <option value="mine">📁 Nhạc của tôi – mỗi video 1 bài ngẫu nhiên${mine.length ? ` (${mine.length} bài)` : ' (chưa có bài nào)'}</option>` +
    mine.map(x => `<option value="${esc(x)}">📁 Luôn dùng: ${esc(x)}</option>`).join('');
  $('#sDefBgm').value = [...$('#sDefBgm').options].some(o => o.value === cur) ? cur : 'auto';
  $('#sMyBgm').innerHTML = mine.length
    ? '📁 Nhạc của bạn: ' + mine.map(x => `<span class="bgm-chip">${esc(x)} <a href="#" data-delbgm="${esc(x)}" title="Xóa">✕</a></span>`).join(' ')
    : 'Chưa có nhạc của bạn — chọn file ở ô bên trên (chọn được nhiều bài một lúc).';
  $$('[data-delbgm]').forEach(a => a.onclick = async e => {
    e.preventDefault(); if (!confirm(`Xóa bài ${a.dataset.delbgm}?`)) return;
    await api(`/api/bgm/${encodeURIComponent(a.dataset.delbgm)}`, {method: 'DELETE'}); loadMyBgm($('#sDefBgm').value);
  });
}
$('#sBgmVol').oninput = () => $('#sBgmVolVal').textContent = $('#sBgmVol').value;
$('#sBgmFiles').onchange = async () => {
  const names = await uploadBgm([...$('#sBgmFiles').files]); $('#sBgmFiles').value = '';
  await loadMyBgm(names.length ? 'mine' : $('#sDefBgm').value);   // upload xong → chọn sẵn "nhạc của tôi" (bấm 💾 Lưu cài đặt)
};
async function saveSettings() {
  applyDefaultAudience($('#sAudience').value); WRITER_DEFAULT = $('#sWriter').value;
  await api('/api/settings', {method: 'PUT', json: {claude_model: getModel(), writer_provider: $('#sWriter').value, default_audience: $('#sAudience').value,
    image_sources: $$('.src').filter(c => c.checked).map(c => c.value), sources_v2: true, sources_v3: true, video_encoder: $('#sEnc').value, subtitle_size: +$('#sSize').value, media_height: +$('#sMediaH').value, media_height_korea: +$('#sMediaHK').value, sub_gap: +$('#sGap').value,
    subtitle_font: $('#sFont').value.trim(), use_claude_for_highlight: $('#sHL').checked, facebook_video: $('#sFB').checked, verify_person_video: $('#sVerify').checked, smart_image_pick: $('#sPick').checked,
    cover_ai: $('#sCoverAi').value, ai_media: $('#sAiMedia').value, cover_labels: $('#sCoverText').checked, ai_edit_label: $('#sAiEditLabel').checked, vision_provider: $('#sVision').value, agy_command: $('#sAgyCmd').value.trim() || 'agy -p {prompt}',
    gemini_api_key: $('#sGemKey').value.trim(), gemini_model: $('#sGemModel').value.trim() || 'gemini-2.5-flash', fact_check: $('#sFact').checked, retention_edit: $('#sRet').checked, image_zoom: $('#sZoom').checked, youtube_cookies: $('#sYtCk').value, youtube_cookies_file: $('#sYtCkFile').value.trim(), tts_num_step: +$('#sSteps').value,
    default_bgm: $('#sDefBgm').value || 'auto', default_bgm_volume: +$('#sBgmVol').value / 100,
    default_voices: Object.fromEntries($$('#sDefVoices select[data-dv]').map(x => [x.dataset.dv, x.value]).filter(x => x[1])),
    auto_claude_slots: Math.max(1, +$('#sSlotC').value || 2), auto_media_slots: Math.max(1, +$('#sSlotM').value || 2), auto_tts_slots: Math.min(4, Math.max(1, +$('#sSlotT').value || 1)), ready_dir: $('#sReadyDir').value.trim(),
    clean_hours: $('#sCleanH').value === '' ? 24 : Math.max(0, +$('#sCleanH').value || 0), clean_old: $('#sCleanOld').checked}});
}
$('#btnSaveSettings').onclick = async () => { await saveSettings(); alert('Đã lưu');
};
// ---- thư viện kịch bản mẫu
async function loadRefs() {
  const list = await api('/api/refs');
  $('#refList').innerHTML = list.length ? list.map(r => `<details class="ref"><summary><b>${esc(r.title)}</b>
      <span class="muted">· ${langFlag(r.lang)} ${GENRE_VI[r.genre] || r.genre}${r.views ? ' · ' + esc(r.views) + ' view' : ''} · ${r.text.length} chữ</span>
      <button class="ghost small" data-del="${r.id}" title="Xóa">🗑</button></summary>
      ${r.note ? `<p class="hint">${esc(r.note)}</p>` : ''}<p class="ref-text">${esc(r.text)}</p></details>`).join('')
    : '<p class="muted">Chưa có kịch bản mẫu.</p>';
  $$('#refList [data-del]').forEach(b => b.onclick = async e => {
    e.preventDefault();
    if (!confirm('Xóa kịch bản mẫu này?')) return;
    await api('/api/refs/' + b.dataset.del, {method: 'DELETE'}); loadRefs();
  });
}
$('#refAdd').onclick = async () => {
  const text = $('#refText').value.trim();
  if (text.length < 40) return alert('Kịch bản quá ngắn');
  await api('/api/refs', {method: 'POST', json: {title: $('#refTitle').value.trim(), views: $('#refViews').value.trim(),
    lang: $('#refLang').value, genre: $('#refGenre').value, text}});
  $('#refTitle').value = $('#refViews').value = $('#refText').value = '';
  loadRefs();
};
$('#btnGVerify').onclick = async e => {
  e.preventDefault();
  await api('/api/google/verify', {method: 'POST'});
  alert('Cửa sổ Google (chính là cửa sổ tool dùng để tìm ảnh) sẽ hiện lên.\n• Nếu Google hỏi “Tôi không phải robot” → tích vào, thấy kết quả ảnh là xong, cửa sổ tự ẩn đi.\n• Nếu không bị hỏi → cửa sổ hiện 2–3 giây rồi tự ẩn: Google đang chạy tốt.\nĐừng đóng cửa sổ đó bằng dấu ✕ nhé (tool vẫn đang dùng).');
};
async function gLoginLabel() {
  try { const r = await api('/api/google/status'); $('#btnGLogin').textContent = r.logged_in ? '✅ Đã đăng nhập Google' : '🔑 Đăng nhập Google'; } catch {}
}
$('#btnGLogin').onclick = async e => {
  e.preventDefault();
  await api('/api/google/login', {method: 'POST'});
  alert('Cửa sổ Chrome (chính là cửa sổ tool dùng để tìm ảnh) sẽ hiện trang đăng nhập Google.\n'
    + '• Đăng nhập tài khoản Google của bạn như bình thường. Đăng nhập xong cửa sổ tự ẩn đi, tool nhớ đăng nhập cho các lần sau.\n'
    + '• Đã đăng nhập sẵn → cửa sổ hiện 3 giây rồi tự ẩn.\n'
    + '• Tool chờ tối đa 6 phút. Đừng đóng cửa sổ đó bằng dấu ✕ nhé.\n'
    + '• Nếu Google báo "trình duyệt này có thể không an toàn" → nên dùng một tài khoản Google phụ, hoặc chỉ bấm 🤖 Xác minh.');
  let n = 0; const t = setInterval(async () => { await gLoginLabel(); if (++n > 40 || $('#btnGLogin').textContent.startsWith('✅')) clearInterval(t); }, 10000);
};
function visToggle() {
  const v = $('#sVision').value;
  $('#visAgy').classList.toggle('hidden', v !== 'antigravity' && $('#sWriter').value !== 'antigravity');
  $('#visGem').classList.toggle('hidden', v !== 'gemini');
}
$('#sVision').onchange = visToggle;
$('#sWriter').onchange = visToggle;
$('#btnVisTest').onclick = async () => {
  const out = $('#visTestOut'); out.textContent = '⏳ Đang hỏi AI (tối đa ~3 phút)...';
  await saveSettings();                    // lưu lựa chọn trước rồi mới thử
  try {
    const r = await api('/api/vision/test', {method: 'POST'});
    out.textContent = r.ok ? `✅ ${r.provider} xem ảnh được: ${JSON.stringify(r.answer)}`
      : `❌ ${r.provider} chưa chạy được: ${r.error || JSON.stringify(r.answer)}`;
  } catch (e) { out.textContent = '❌ ' + e.message; }
};
$('#btnCloseSettings').onclick = () => showOnly(P ? '#proj' : '#empty');

// ------------------------------------------------------------- 🎙️ chọn giọng khi tạo (lẻ / hàng loạt) & đổi giọng hàng loạt
let VOICE_LIB = [];
const DESIGN_PRESETS = (() => {   // ✍️ mô tả giọng (OmniVoice tự tạo giọng): giới tính × tuổi × độ trầm
  const G = {male: 'Nam', female: 'Nữ'}, A = {'young adult': 'trẻ', 'middle-aged': 'trung niên', elderly: 'lớn tuổi'},
        H = {'low pitch': 'trầm', 'moderate pitch': 'vừa', 'high pitch': 'cao'};
  const out = [];
  for (const g in G) for (const a in A) for (const h in H) out.push({v: `@design:${g}, ${a}, ${h}`, t: `${G[g]} ${A[a]}, giọng ${H[h]}`, g: G[g]});
  return out;
})();
function voiceOptions(cur, emptyLabel = '🎙️ Giọng mặc định của từng nước') {
  const o = (v, t) => `<option value="${esc(v)}" ${v === cur ? 'selected' : ''}>${esc(t)}</option>`;
  return `<option value="">${emptyLabel}</option>` +
    (VOICE_LIB.length ? `<optgroup label="🎙️ Giọng mẫu (nhân bản)">${VOICE_LIB.map(v => o(v.name, '🎙️ ' + v.name)).join('')}</optgroup>` : '') +
    `<optgroup label="🤖 Để tool chọn">${o('@auto', '🤖 Để tool chọn giọng hợp nội dung')}</optgroup>` +
    ['Nam', 'Nữ'].map(g => `<optgroup label="✍️ Mô tả giọng – ${g}">${DESIGN_PRESETS.filter(d => d.g === g).map(d => o(d.v, '✍️ ' + d.t)).join('')}</optgroup>`).join('');
}
async function loadVoiceLib() {
  try { VOICE_LIB = (await api('/api/voices')).voices || []; } catch { VOICE_LIB = []; }
  let cur = '';
  try { cur = localStorage.getItem('shorts_voice') || ''; } catch {}
  $('#newVoice').innerHTML = voiceOptions(cur);
  $$('.batch-voice').forEach(sel => { const v = sel.value; sel.innerHTML = voiceOptions(v); });
  $('#boardVoice').innerHTML = voiceOptions('', '— chọn giọng —');
}
$('#newVoice').onchange = () => { try { localStorage.setItem('shorts_voice', $('#newVoice').value); } catch {} };
loadVoiceLib();

// ------------------------------------------------------------- 📋 mẫu cài đặt theo kênh
let PRESETS = [], PRESET_EXTRA = {};
function presetOptions(cur) {
  return '<option value="">— Không dùng mẫu —</option>' + PRESETS.map(x =>
    `<option value="${esc(x.name)}" ${x.name === cur ? 'selected' : ''}>📋 ${esc(x.name)}</option>`).join('');
}
async function loadPresets() {
  try { PRESETS = await api('/api/presets'); } catch { PRESETS = []; }
  let cur = '';
  try { cur = localStorage.getItem('shorts_preset') || ''; } catch {}
  $('#newPreset').innerHTML = presetOptions(cur);
  if (cur && PRESETS.some(x => x.name === cur)) applyPreset(cur);
  $$('.batch-preset').forEach(sel => { const v = sel.value; sel.innerHTML = presetOptions(v); });
}
// điền form tạo video theo mẫu; giọng / nhạc nền / bố cục gửi kèm khi tạo (PRESET_EXTRA)
function applyPreset(name) {
  const pr = PRESETS.find(x => x.name === name);
  $('#newPreset').value = pr ? name : '';
  PRESET_EXTRA = {};
  if (!pr) return;
  if (pr.duration && inPf(pr)) {        // mẫu lưu từ chế độ kia → không lấy thời lượng của nó
    const d = String(pr.duration);
    if ([...$('#newDur').options].some(o => o.value === d)) $('#newDur').value = d;
    else { $('#newDur').value = 'custom'; $('#newDurCustom').value = d; }
    $('#newDurCustom').classList.toggle('hidden', $('#newDur').value !== 'custom');
  }
  if (pr.video_pct !== undefined) { $('#newRatio').value = pr.video_pct; newRatioLabel(); }
  if (pr.audience) $('#newAudience').value = pr.audience;
  for (const k of ['voice', 'bgm', 'screen', 'writer']) if (pr[k]) PRESET_EXTRA[k] = pr[k];
  $('#newLayout').value = pr.layout && [...$('#newLayout').options].some(o => o.value === pr.layout) ? pr.layout : 'auto';
  $('#newBg').value = pr.bg === 'blur' ? 'blur' : 'white';
  refreshChips();
}
$('#newPreset').onchange = () => {
  applyPreset($('#newPreset').value);
  const pr = PRESETS.find(x => x.name === $('#newPreset').value);
  if (pr && pr.lang) $('#newLang').value = pr.lang;        // chọn mẫu ở form → theo luôn ngôn ngữ / môn của mẫu
  if (pr && pr.genre) { $('#newGenre').value = pr.genre; toggleNewsBox(); }
  if (pr && pr.sport && [...$('#newSport').options].some(o => o.value === pr.sport)) { $('#newSport').value = pr.sport; storyBoxToggle(); }
  historyRatio(); refreshChips();
};
try { const a = localStorage.getItem('shorts_auto'); if (a) $('#newAuto').value = a; } catch {}
loadPresets();

// ------------------------------------------------------------- 🤖 thanh tự chạy trong 1 video
const STEP_VI = {clean: '🧹 Dọn video nguồn', extend: '⏱️ Viết thêm cho đủ dài', fiximg: '🩺 Sửa ảnh', fresh: '🔄 Kiểm tra tin mới', script: '✍️ Viết content', approve: '👀 Duyệt content', tts: '🎙️ Đọc giọng', media: '🖼️ Tìm ảnh & video',
  render: '🎬 Xuất video', tiktok: '#️⃣ Title & hashtag', export: '📦 Chép vào chờ đăng', done: '✅ Xong'};
const AUTO_VI = {queued: '⏳ Đang xếp hàng chờ tới lượt', running: '🤖 Đang tự chạy', waiting: '👀 Chờ bạn duyệt content',
  done: '✅ Tự chạy xong', error: '❌ Tự chạy bị lỗi', stopped: '⏹ Đã dừng tự chạy'};
function renderAutoBar() {
  if (!P) return;
  const a = P.auto || {}, on = ['queued', 'running', 'waiting'].includes(a.state);
  const head = AUTO_VI[a.state]
    ? `<b>${AUTO_VI[a.state]}</b>${a.step && a.state !== 'waiting' ? ' · ' + (STEP_VI[a.step] || a.step) : ''}
       <span class="muted">(${a.mode === 'full' ? 'chạy thẳng ra video' : a.mode === 'voice' ? 'chỉ content + giọng đọc' : a.mode === 'post' ? 'bước 1, 2, 5: content + giọng + title, hashtag' : 'dừng ở bước duyệt content'})</span>
       ${a.state === 'waiting' ? '<span> → đọc content rồi bấm <b>✅ Duyệt</b>, tool tự làm tiếp tới hết</span>' : ''}
       ${a.state === 'error' && a.error ? `<div class="auto-err">${esc(a.error)}</div>` : ''}`
    : '<span class="muted">🤖 Tự làm các bước còn lại:</span>';
  $('#autoBar').innerHTML = `<div class="auto-head">${head}</div><div class="auto-btns">
    ${on ? '<button data-auto="off" class="ghost small">⏹ Dừng tự chạy</button>'
         : `<button data-auto="review" class="small">🤖 ${a.state === 'error' ? 'Chạy lại' : 'Tự chạy'} (dừng ở duyệt)</button>
            <button data-auto="full" class="small">🚀 Chạy thẳng ra video</button>`}
    <button class="ghost small" id="btnSavePreset" title="Thời lượng, tỉ lệ ảnh/video, khán giả, giọng, nhạc nền, bố cục của video này">💾 Lưu cài đặt video này thành mẫu</button>
    ${P.output ? `<button class="ghost small" id="btnExport">📦 ${P.exported ? 'Chép lại' : 'Chép'} vào thư mục chờ đăng</button>` : ''}</div>`;
  $$('#autoBar button[data-auto]').forEach(b => b.onclick = async () => {
    await api(`/api/projects/${P.id}/auto`, {method: 'POST', json: {mode: b.dataset.auto}});
    await openProject(P.id, true);
    if (P.job && P.job.status === 'running') startPoll();
  });
  $('#btnSavePreset').onclick = async () => {
    const name = prompt('Tên mẫu (VD: ⚾ Kênh bóng chày JP 35+):', PRESETS[0]?.name || '');
    if (!name) return;
    await api('/api/presets', {method: 'POST', json: {name, from_project: P.id}});
    await loadPresets();
    alert(`Đã lưu mẫu “${name}”. Chọn mẫu này ở form Tạo video mới hoặc ở thanh 🚀 làm hàng loạt.`);
  };
  if ($('#btnExport')) $('#btnExport').onclick = async () => {
    const r = await api(`/api/projects/${P.id}/export`, {method: 'POST'});
    P.exported = r.path; renderAutoBar();
    alert('Đã chép vào thư mục chờ đăng:\n' + r.path);
  };
}
// video đang tự chạy: giữa 2 bước không có việc nào chạy → hỏi lại để thấy bước kế tiếp bắt đầu
setInterval(async () => {
  if (!P || $('#proj').classList.contains('hidden')) return;
  const a = P.auto || {};
  if (!['queued', 'running'].includes(a.state) || (P.job && P.job.status === 'running')) return;
  try {
    const q = await api(`/api/projects/${P.id}`);
    if (!P || q.id !== P.id) return;
    const qa = q.auto || {};
    if (qa.state !== a.state || qa.step !== a.step || (q.job || {}).status === 'running') {
      await openProject(q.id, true);
      if (P.job && P.job.status === 'running') startPoll();
    }
  } catch {}
}, 4000);

// ------------------------------------------------------------- 📋 tổng quan mọi video
let BOARD = [], BOARD_SEL = new Set();
let BF = {status: '', lang: '', topic: ''};
try { BF = Object.assign(BF, JSON.parse(localStorage.getItem('shorts_board_f') || '{}')); } catch {}
const BSTATUS = {running: '⏳ Đang chạy', queued: '🕒 Xếp hàng', review: '👀 Cần duyệt', error: '❌ Lỗi',
  ready: '🔵 Chờ xem lại', checked: '👀 Đã xem, chờ đăng', posted: '📤 Đã đăng', todo: '📝 Đang làm dở'};
let BOARD_SIG = '';
async function loadBoard() {
  let nb; try { nb = await api('/api/board'); } catch { return; }
  const sig = JSON.stringify(nb);
  if (sig === BOARD_SIG) return;      // không đổi gì → khỏi vẽ lại cả bảng
  BOARD_SIG = sig; BOARD = nb.filter(inPf);
  const ids = new Set(BOARD.map(x => x.id));
  BOARD_SEL = new Set([...BOARD_SEL].filter(id => ids.has(id)));
  drawBoard();
}
function boardChips(el, key, counts, label, allLabel) {
  const keys = Object.keys(counts);
  if (BF[key] && !counts[BF[key]]) BF[key] = '';
  $(el).innerHTML = [`<button data-v="" class="${BF[key] ? '' : 'on'}">${allLabel}</button>`,
    ...keys.map(k => `<button data-v="${esc(k)}" class="${BF[key] === k ? 'on' : ''}">${label(k)} ${counts[k]}</button>`)].join('');
  $$(el + ' button').forEach(b => b.onclick = () => {
    BF[key] = b.dataset.v;
    try { localStorage.setItem('shorts_board_f', JSON.stringify(BF)); } catch {}
    drawBoard();
  });
}
function drawBoard() {
  const q = ($('#boardSearch').value || '').trim().toLowerCase();
  const stOf = x => x.status === 'queued' ? 'running' : x.status;
  const pass = (x, skip) => (skip === 'status' || !BF.status || stOf(x) === BF.status)
    && (skip === 'lang' || !BF.lang || x.lang === BF.lang) && (skip === 'topic' || !BF.topic || projTopic(x) === BF.topic)
    && (!q || (x.title || '').toLowerCase().includes(q));
  const cnt = (key, f) => { const c = {}; BOARD.filter(x => pass(x, key)).forEach(x => { const k = f(x); c[k] = (c[k] || 0) + 1; }); return c; };
  const order = ['review', 'error', 'running', 'ready', 'checked', 'todo', 'posted'];
  const sc = cnt('status', stOf), sorted = {};
  order.forEach(k => { if (sc[k]) sorted[k] = sc[k]; });
  boardChips('#bfStatus', 'status', sorted, k => BSTATUS[k] || k, `Tất cả ${BOARD.filter(x => pass(x, 'status')).length}`);
  boardChips('#bfLang', 'lang', cnt('lang', x => x.lang), langLabel, '🌏 Mọi nước');
  boardChips('#bfTopic', 'topic', cnt('topic', projTopic), topicLabel, 'Tất cả');
  const rows = BOARD.filter(x => pass(x));
  const stepCell = x => {
    const j = x.job || {};
    if (j.status === 'running') return `${STEP_VI[j.name] || j.name}<div class="bar small"><div style="width:${Math.round((j.progress || 0) * 100)}%"></div></div>
      <div class="muted tiny">${esc((j.last || '').replace(/^\[[\d:]+\]\s*/, '').slice(0, 90))}</div>`;
    if (x.status === 'error') return `<span class="auto-err">${esc((x.auto.error || j.error || 'Lỗi').slice(0, 160))}</span>`;
    if (x.status === 'queued') return `chờ tới lượt: ${STEP_VI[x.auto.step] || ''}`;
    return (STEP_VI[x.stage] || x.stage) + (x.check === 'changed' && !x.posted ? '<div class="auto-err tiny">⚠️ Đã xuất lại / làm lại sau khi bạn xem – xem lại nhé</div>' : '') + (x.missing?.length ? `<div class="auto-err tiny">⚠️ thiếu ảnh ${x.missing.length} cảnh: ${esc(x.missing.slice(0, 6).join(', '))}</div>` : '');
  };
  const when = t => t ? new Date(t * 1000).toLocaleString('vi-VN', {day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit'}) : '';
  $('#boardBody').innerHTML = rows.map(x => `<tr class="${BOARD_SEL.has(x.id) ? 'sel' : ''}">
    <td><input type="checkbox" data-id="${x.id}" ${BOARD_SEL.has(x.id) ? 'checked' : ''}></td>
    <td><a href="#" data-open="${x.id}" class="b-title">${esc(x.title || '(chưa có title)')}</a><div class="ptags">${projTags(x)}</div></td>
    <td><span class="bst ${x.status}">${BSTATUS[x.status] || x.status}</span>${x.auto && x.auto.mode && ['queued', 'running', 'waiting'].includes(x.auto.state) ? `<div class="muted tiny">🤖 ${x.auto.mode === 'full' ? 'chạy thẳng' : x.auto.mode === 'voice' ? 'content + giọng' : x.auto.mode === 'post' ? 'bước 1, 2, 5' : 'dừng ở duyệt'}</div>` : ''}</td>
    <td class="b-step">${stepCell(x)}</td>
    <td class="muted tiny">${when(x.created)}</td>
    <td><a href="/?p=${encodeURIComponent(x.id)}" target="_blank" rel="noopener" title="Mở ở tab mới">↗</a></td></tr>`).join('')
    || '<tr><td colspan="6" class="muted">Không có video nào khớp bộ lọc.</td></tr>';
  $$('#boardBody input[data-id]').forEach(c => c.onchange = () => {
    c.checked ? BOARD_SEL.add(c.dataset.id) : BOARD_SEL.delete(c.dataset.id);
    c.closest('tr').classList.toggle('sel', c.checked); boardSelN();
  });
  $$('#boardBody a[data-open]').forEach(a => a.onclick = e => { e.preventDefault(); openProject(a.dataset.open); });
  $('#boardAll').checked = rows.length > 0 && rows.every(x => BOARD_SEL.has(x.id));
  $('#boardAll').onchange = () => {
    rows.forEach(x => $('#boardAll').checked ? BOARD_SEL.add(x.id) : BOARD_SEL.delete(x.id));
    drawBoard();
  };
  boardSelN();
}
function boardSelN() { $('#boardSelN').textContent = BOARD_SEL.size; }
$('#boardSearch').oninput = drawBoard;
// ⏸ Tạm dừng khẩn cấp / ▶ Tiếp tục
let PAUSED = false;
function renderPause(st) {
  PAUSED = !!st.paused;
  $('#btnPause').textContent = PAUSED ? '▶ Tiếp tục' : '⏸ Tạm dừng tất cả';
  $('#btnPause').classList.toggle('danger', PAUSED);
  $('#pauseBanner').classList.toggle('hidden', !PAUSED);
  document.body.classList.toggle('is-paused', PAUSED);
}
async function setPause(on) {
  if (on && !confirm('Tạm dừng NGAY mọi thứ đang chạy?\nBấm ▶ Tiếp tục để chạy tiếp đúng chỗ đang dừng.')) return;
  renderPause(await api('/api/pause', {method: 'POST', json: {on}}));
}
$('#btnPause').onclick = () => setPause(!PAUSED);
// ⏹ Dừng hẳn tất cả: tắt mọi việc đang chạy + bỏ hàng đợi tự chạy (khác ⏸: không chạy tiếp được)
async function stopAll() {
  if (!confirm('⏹ Dừng HẲN mọi việc đang chạy?\n- Tắt ngay việc đang làm (viết content, đọc giọng, tìm ảnh, xuất video).\n'
    + '- Bỏ mọi video khỏi hàng đợi tự chạy, autopilot tin tức không tạo thêm video trong lượt đang chạy.\n'
    + 'Sau đó bạn xóa được các video đó. Muốn chạy lại video nào: 📋 Tổng quan → tích → 🤖 Tự chạy / 🚀 Chạy thẳng.')) return;
  const r = await api('/api/stop_all', {method: 'POST'});
  pollPause();
  alert(`⏹ Đã dừng: ${r.jobs} việc đang chạy, bỏ ${r.queue} video khỏi hàng đợi tự chạy.`
    + (r.still ? `\n${r.still} việc đang tắt nốt, vài giây nữa là xong.` : '') + '\nGiờ bạn có thể xóa các video đó.');
  if (!$('#board').classList.contains('hidden')) loadBoard();
  loadList();
  if (P) { try { const q = await api(`/api/projects/${P.id}`); P = Object.assign(q, {job: q.job || P.job}); } catch {} }
}
$('#btnStopAll').onclick = stopAll;
$('#btnStopAll2').onclick = stopAll;
$('#btnResume').onclick = () => setPause(false);
async function pollPause() { try { renderPause(await api('/api/pause')); } catch (e) { /* server tắt */ } }
pollPause(); setInterval(() => { if (!document.hidden) pollPause(); }, 3000);

$('#btnBoard').onclick = () => { showOnly('#board'); $$('#projList li').forEach(li => li.classList.remove('active')); loadBoard(); };
$('#btnBoardClose').onclick = () => showOnly(P ? '#proj' : '#empty');
$('#btnReadyOpen').onclick = async () => { const r = await api('/api/ready/open', {method: 'POST'}); $('#boardMsg').textContent = '📂 ' + r.path; };
const BULK_ASK = {delete: n => `Xóa ${n} video? Các video vào 🗑️ Thùng rác, khôi phục được trong 30 ngày.\nVideo nào đang chạy → tool dừng hẳn việc đang làm rồi mới xóa.`,
  stop: n => `⏹ Dừng hẳn ${n} video? Bỏ khỏi hàng đợi tự chạy và tắt luôn bước đang chạy.`,
  variants: n => `🔀 Tạo ${$('#boardVarN').value} biến thể cho mỗi video trong ${n} video (tổng ${n * +$('#boardVarN').value} video mới)?\n`
    + `Sau khi tạo: ${$('#boardVarAuto').selectedOptions[0].textContent}. Các bản mới có nhãn 🔀 Biến thể.`,
  full: n => `Cho ${n} video chạy thẳng ra video (tự duyệt content, không chờ bạn đọc)?`,
  fiximg: n => `🩺 Kiểm tra & sửa ảnh ${n} video?\n- Ảnh trùng / không thấy rõ mặt → thay ảnh khác, cảnh thiếu ảnh → tìm lại (cảnh bạn tự chọn ảnh giữ nguyên).\n- Video đã xuất mà chưa đánh dấu đã đăng → xuất lại (ảnh cắt theo mặt) và chép đè vào thư mục chờ đăng.\nChạy lần lượt theo hàng đợi, có thể mất khá lâu.`};
// 🗂️ mở mỗi video đã tích ở 1 tab mới (link /?p=<mã video> mở thẳng trang video đó)
$('#boardOpenTabs').onclick = () => {
  const ids = [...BOARD_SEL];
  if (!ids.length) return alert('Tích chọn video trước nhé');
  if (ids.length > 15 && !confirm(`Mở ${ids.length} tab cùng lúc? Nhiều tab quá máy có thể chậm.`)) return;
  let blocked = 0;
  for (const id of ids) {
    const w = window.open(`/?p=${encodeURIComponent(id)}`, '_blank');
    if (!w) blocked++;
  }
  $('#boardMsg').textContent = blocked
    ? `🗂️ Mở được ${ids.length - blocked}/${ids.length} tab. Trình duyệt đang chặn cửa sổ bật lên: bấm biểu tượng 🚫 ở cuối thanh địa chỉ → chọn "Luôn cho phép cửa sổ bật lên" cho trang này → bấm lại nút.`
    : `🗂️ Đã mở ${ids.length} video, mỗi video 1 tab.`;
};
$$('.board-bulk button[data-bulk]').forEach(b => b.onclick = async () => {
  const ids = [...BOARD_SEL];
  if (!ids.length) return alert('Tích chọn video trước nhé');
  const act = b.dataset.bulk;
  if (BULK_ASK[act] && !confirm(BULK_ASK[act](ids.length))) return;
  if (act === 'voice' && !$('#boardVoice').value) return alert('Chọn giọng ở ô bên cạnh trước nhé');
  const value = act === 'layout' ? $('#boardLayout').value : act === 'bg' ? $('#boardBg').value : undefined;
  const r = await api('/api/board/bulk', {method: 'POST', json: {ids, action: act, value, voice: $('#boardVoice').value, volume: Math.min(60, Math.max(0, +$('#boardVol').value || 0)) / 100,
    n: +$('#boardVarN').value, auto: $('#boardVarAuto').value}});
  $('#boardMsg').textContent = `${b.textContent.trim()}: xong ${r.ok}/${ids.length} video` + (r.made ? ` · tạo ${r.made} biến thể mới (nhãn 🔀)` : '') + (r.rerender ? ` · ${r.rerender} video đã xuất đang được xuất lại (chép đè vào thư mục chờ đăng)` : '')
    + (r.later ? ` · ${r.later} video đang tắt nốt, sẽ tự vào thùng rác sau vài giây` : '')
    + (r.errors.length ? ' · ⚠️ ' + r.errors.join(' · ') : '');
  if (act === 'delete') { BOARD_SEL.clear(); if (P && ids.includes(P.id)) P = null; }
  await loadBoard(); loadList();
});
setInterval(() => { if (!document.hidden && !$('#board').classList.contains('hidden')) loadBoard(); }, 4000);

// ------------------------------------------------------------- 🌅 ý tưởng mỗi ngày
let DAILY_NICHES = [];
async function loadDaily() {
  try {
    const s = await api('/api/settings');
    DAILY_NICHES = s.daily_niches || [];
    $('#dailyOn').checked = !!s.daily_ideas; $('#dailyTime').value = s.daily_time || '07:00';
    $('#dailyCal').checked = s.daily_calendar !== false;
  } catch {}
  $('#dailyNiches').innerHTML = DAILY_NICHES.map((n, i) => `<span class="dn">${esc(n.label)} <small>${langLabel(n.lang).split(' ')[0]}
    ${n.story && n.story !== 'any' ? (n.story === 'money' ? '💴' : n.story === 'family' ? '👨‍👩‍👧' : n.story === 'salary' ? '💰' : n.story === 'spend' ? '💸' : n.story === 'incident' ? '⚡' : '') : ''}</small>
    <button class="x" data-del="${i}" title="Bỏ ngách này">✕</button></span>`).join('') || '<span class="muted">Chưa lưu ngách nào.</span>';
  $$('#dailyNiches button[data-del]').forEach(b => b.onclick = async () => {
    DAILY_NICHES.splice(+b.dataset.del, 1);
    await api('/api/settings', {method: 'PUT', json: {daily_niches: DAILY_NICHES}}); loadDaily();
  });
  let d = {};
  try { d = await api('/api/daily'); } catch {}
  const today = new Date().toISOString().slice(0, 10);
  $('#dailyStatus').textContent = d.status === 'running' ? `⏳ Đang gợi ý (${(d.groups || []).length}/${DAILY_NICHES.length} ngách)...`
    : d.date ? `Lần chạy gần nhất: ${d.date}${d.date === today ? ' (hôm nay)' : ''}` : '';
  const groups = d.groups || [];
  $('#dailyList').innerHTML = groups.map((g, i) => `<div class="daily-group"><h4>🌅 ${esc(g.label)} <small class="muted">${langLabel(g.lang)} · ${esc(d.date || '')}</small></h4>
    ${g.error ? `<p class="auto-err">${esc(g.error)}</p>` : ''}<div id="dailyG${i}"></div></div>`).join('');
  groups.forEach((g, i) => renderIdeaCards('#dailyG' + i, (g.ideas || []).map(x => g.sport ? {...x, sport: g.sport} : x), () => {
    $('#ideaLang').value = g.lang; $('#ideaNiche').value = g.niche; ideaStoryOpts();
    $('#ideaStory').value = [...$('#ideaStory').options].some(o => o.value === g.story && !o.disabled) ? g.story : 'any';
  }));
  if (d.status === 'running') setTimeout(() => { if (!$('#ideas').classList.contains('hidden')) loadDaily(); }, 10000);
}
$('#btnDailyAdd').onclick = async () => {
  const niche = $('#ideaNiche').value.trim();
  if (!niche) return alert('Gõ hoặc bấm chọn 1 ngách ở trên trước nhé');
  const on = $$('.presets a.on')[0];
  const label = prompt('Tên ngách (hiện ở danh sách):', on ? on.textContent.trim() : niche.slice(0, 40));
  if (!label) return;
  DAILY_NICHES.push({label, niche, sport: IDEA_SP || undefined, lang: $('#ideaLang').value, genre: $('#ideaGenre').value, story: $('#ideaStory').value,
                     audience: $('#ideaAudience').value, count: +$('#ideaCount').value});
  await api('/api/settings', {method: 'PUT', json: {daily_niches: DAILY_NICHES, daily_ideas: true}});
  loadDaily();
};
$('#dailyOn').onchange = () => api('/api/settings', {method: 'PUT', json: {daily_ideas: $('#dailyOn').checked}});
$('#dailyCal').onchange = () => api('/api/settings', {method: 'PUT', json: {daily_calendar: $('#dailyCal').checked}});
$('#dailyTime').onchange = () => api('/api/settings', {method: 'PUT', json: {daily_time: $('#dailyTime').value || '07:00'}});
$('#btnDailyRun').onclick = async () => {
  await api('/api/daily/run', {method: 'POST'});
  $('#dailyStatus').textContent = '⏳ Đang gợi ý cho các ngách đã lưu (mỗi ngách 1–2 phút)...';
  setTimeout(loadDaily, 3000);
};
$('#btnIdeasOpen').addEventListener('click', loadDaily);

// ============================ 🎵 TIKTOK / 📘 FACEBOOK ============================
function applyPlatform() {       // chữ và nút theo chế độ đang mở
  const fb = PF === 'facebook', yt = PF === 'youtube', name = fb ? 'Facebook' : yt ? 'YouTube' : 'TikTok';
  document.body.classList.toggle('pf-fb', fb);
  document.body.classList.toggle('pf-yt', yt);
  $$('.no-yt').forEach(e => e.classList.toggle('hidden', yt));
  $$('.only-yt').forEach(e => e.classList.toggle('hidden', !yt));
  $$('#pfTabs button').forEach(b => { b.classList.toggle('on', b.dataset.pf === PF); b.setAttribute('aria-pressed', b.dataset.pf === PF); });
  $$('.pf-name').forEach(e => { e.textContent = name; });
  $$('.pf-only-fb').forEach(e => e.classList.toggle('hidden', !fb));
}
function setPlatform(pf, byUser = true) {
  if (pf === PF) return;
  const from = PF;
  PF = pf;
  if (byUser) { try { localStorage.setItem('shorts_platform', pf); } catch {} }
  applyPlatform(); fillNewDur(from);
  // danh sách ý tưởng / tin đang hiện là của chế độ cũ → thay bằng của chế độ mới
  ['#ideaList', '#storyList', '#articleList', '#calHot', '#calList'].forEach(s => { $(s).innerHTML = ''; });
  $('#nwCat').innerHTML = ''; NW_PRESET0 = ''; $('#nwPreset').value = '';
  if ($('#naDur').options.length) $('#naDur').innerHTML = batchDurOptions();
  BOARD_SIG = ''; drawList();
  if (!byUser) return;
  if (P && !inPf(P)) { clearInterval(pollTimer); P = null; if (!$('#proj').classList.contains('hidden')) showOnly('#empty'); }
  if (PF === 'youtube') return ytHome();
  if (!$('#ytPage').classList.contains('hidden')) { YT = null; clearInterval(ytTimer); showOnly('#empty'); }
  const at = id => !$(id).classList.contains('hidden');
  if (at('#ideas')) loadSavedIdeas();
  else if (at('#newsPage')) { nwOpen(); loadNewsAuto(); }
  else if (at('#statsPage')) loadStats();
  else if (at('#board')) loadBoard();
}
$$('#pfTabs button').forEach(b => b.onclick = () => setPlatform(b.dataset.pf));
if (PF === 'facebook') fillNewDur();

loadList();
{
  const qp = new URLSearchParams(location.search).get('p');
  applyPlatform();
  if (qp) openProject(qp).catch(() => {});
  else if (PF === 'youtube') ytHome();
}
api('/api/check').then(c => $('#checkBadge').textContent = (c.ffmpeg && c.claude && c.omnivoice && c.cuda) ? '✅ sẵn sàng' : '⚠️ xem cài đặt');

// số phiên bản ở góc trái trên → biết đang chạy bản nào (cập nhật xong mà vẫn số cũ = đang mở tool cũ)
api('/api/version').then(v => { $('#appVersion').textContent = 'bản ' + v.version; }).catch(() => {});

// ---- 🗑️ thùng rác: video đã xóa (giữ 30 ngày), khôi phục / xóa hẳn
async function loadTrash() {
  const d = await api('/api/trash');
  const it = d.items || [];
  $('#btnTrash').textContent = `🗑️ Thùng rác${it.length ? ' (' + it.length + ')' : ''}`;
  $('#trashAll').checked = false;
  $('#trashList').innerHTML = it.length ? it.map(x => `<label class="trash-row"><input type="checkbox" data-tid="${esc(x.id)}">
      <span class="ptag lang">${langFlag(x.lang)}</span> <b>${esc(x.title)}</b>
      <span class="muted">· xóa ${new Date(x.deleted_at * 1000).toLocaleString('vi-VN')} · còn ${x.days_left} ngày${x.has_video ? ' · đã có video xuất' : ''}</span></label>`).join('')
    : '<p class="muted">Thùng rác trống.</p>';
}
const trashPicked = () => $$('#trashList input[data-tid]:checked').map(c => c.dataset.tid);
$('#btnTrash').onclick = async () => {
  const box = $('#trashBox');
  box.classList.toggle('hidden');
  if (!box.classList.contains('hidden')) { $('#trashMsg').textContent = ''; await loadTrash(); }
};
$('#trashAll').onchange = () => $$('#trashList input[data-tid]').forEach(c => { c.checked = $('#trashAll').checked; });
$('#btnTrashRestore').onclick = async () => {
  const ids = trashPicked();
  if (!ids.length) return alert('Tích chọn video cần khôi phục trước nhé');
  const r = await api('/api/trash/restore', {method: 'POST', json: {ids}});
  $('#trashMsg').textContent = `↩️ Đã khôi phục ${r.restored.length}/${ids.length} video` + (r.errors.length ? ' · ⚠️ ' + r.errors.join(' · ') : '');
  await loadTrash(); loadList(); if (typeof loadBoard === 'function') loadBoard();
};
$('#btnTrashRemove').onclick = async () => {
  const ids = trashPicked();
  if (!ids.length) return alert('Tích chọn video cần xóa hẳn trước nhé');
  if (!confirm(`Xóa HẲN ${ids.length} video? Không lấy lại được nữa.`)) return;
  await api('/api/trash/remove', {method: 'POST', json: {ids}});
  $('#trashMsg').textContent = `Đã xóa hẳn ${ids.length} video.`;
  loadTrash();
};
$('#btnTrashEmpty').onclick = async () => {
  if (!confirm('Dọn sạch thùng rác? Mọi video trong thùng rác bị xóa HẲN, không lấy lại được.')) return;
  const r = await api('/api/trash/remove', {method: 'POST', json: {all: true}});
  $('#trashMsg').textContent = `Đã dọn sạch ${r.removed} video.`;
  loadTrash();
};
api('/api/trash').then(d => { const n = (d.items || []).length; if (n) $('#btnTrash').textContent = `🗑️ Thùng rác (${n})`; }).catch(() => {});

// ---- 🎨 ô chọn bố cục ở form tạo video & 📋 Tổng quan (lấy đúng danh sách của ô bố cục trong trang video)
(function initLayoutPickers() {
  const opts = $('#pLayout').innerHTML;
  $('#newLayout').innerHTML = opts;
  $('#boardLayout').innerHTML = opts;
  try { const d = JSON.parse(localStorage.getItem('shorts_layout_pick') || '{}'); if (d.layout) $('#newLayout').value = d.layout; if (d.bg) $('#newBg').value = d.bg; } catch {}
  const save = () => { try { localStorage.setItem('shorts_layout_pick', JSON.stringify({layout: $('#newLayout').value, bg: $('#newBg').value})); } catch {} };
  $('#newLayout').addEventListener('change', save);
  $('#newBg').addEventListener('change', save);
})();

// ---- 📰 tự làm video từ báo mỗi sáng
let NA_JOBS = [];
async function loadNewsAuto() {
  if (!$('#naSport').options.length) {
    $('#naSport').innerHTML = '<option value="news">📰 Thời sự (tin nóng mọi chủ đề)</option>' + $('#artSport').innerHTML;
    $('#naLang').innerHTML = $('#ideaLang').innerHTML;
    $('#naRatio').innerHTML = batchRatioOptions();
    $('#naDur').innerHTML = batchDurOptions();
  }
  $('#naPreset').innerHTML = '<option value="">— Không dùng mẫu kênh —</option>'
    + (PRESETS || []).map(p => `<option value="${esc(p.name)}">📋 ${esc(p.name)}</option>`).join('');
  try {
    const s = await api('/api/settings');
    NA_JOBS = s.news_auto_jobs || [];
    $('#naOn').checked = !!s.news_auto; $('#naTime').value = s.news_auto_time || '06:30';
  } catch {}
  const spName = id => ($('#naSport').querySelector(`option[value="${id}"]`) || {}).textContent || id;
  $('#naJobs').innerHTML = NA_JOBS.map((j, i) => `<span class="dn">${isFb(j) ? '📘' : '🎵'} ${langFlag(j.lang)} ${esc(spName(j.sport))} · ${j.count} video
    · ${j.mode === 'full' ? '🚀' : '🤖'}${j.preset ? ' · 📋 ' + esc(j.preset) : ''}
    · <label class="na-hot" title="Quét ⚡ tin nóng giữa ngày cho lĩnh vực này"><input type="checkbox" data-nahot="${i}"${j.hot === false ? '' : ' checked'}>⚡</label>
    · <select class="na-dur" data-nadur="${i}" title="Mỗi video dài bao lâu (đổi được bất cứ lúc nào)">${batchDurOptions(false, j.platform || 'tiktok')}</select>
    · <select class="na-ratio" data-naratio="${i}" title="Tỉ lệ ảnh / video (đổi được bất cứ lúc nào)">${batchRatioOptions()}</select>
    <button class="x" data-nadel="${i}" title="Bỏ">✕</button></span>`).join('') || '<span class="muted">Chưa thêm lĩnh vực nào.</span>';
  $$('#naJobs select[data-naratio]').forEach(sel => {
    const j = NA_JOBS[+sel.dataset.naratio];
    sel.value = j.video_pct === undefined || j.video_pct === null ? '' : String(j.video_pct);
    sel.onchange = async () => {
      if (sel.value === '') delete j.video_pct; else j.video_pct = +sel.value;
      await api('/api/settings', {method: 'PUT', json: {news_auto_jobs: NA_JOBS}});
    };
  });
  $$('#naJobs select[data-nadur]').forEach(sel => {
    const j = NA_JOBS[+sel.dataset.nadur];
    sel.value = j.duration ? String(j.duration) : '';
    sel.onchange = async () => {
      if (sel.value === '') delete j.duration; else j.duration = +sel.value;
      await api('/api/settings', {method: 'PUT', json: {news_auto_jobs: NA_JOBS}});
    };
  });
  $$('#naJobs input[data-nahot]').forEach(c => c.onchange = async () => {
    NA_JOBS[+c.dataset.nahot].hot = c.checked;
    await api('/api/settings', {method: 'PUT', json: {news_auto_jobs: NA_JOBS}});
  });
  $$('#naJobs button[data-nadel]').forEach(b => b.onclick = async () => {
    NA_JOBS.splice(+b.dataset.nadel, 1);
    await api('/api/settings', {method: 'PUT', json: {news_auto_jobs: NA_JOBS}}); loadNewsAuto();
  });
  let d = {};
  try { d = await api('/api/news_auto'); } catch {}
  const today = new Date().toISOString().slice(0, 10);
  $('#naStatus').textContent = d.status === 'running' ? `⏳ Đang đọc báo và tạo video (${(d.runs || []).length}/${NA_JOBS.length} lĩnh vực, mỗi lĩnh vực 3–6 phút)...`
    : d.date ? `Lần chạy gần nhất: ${d.date}${d.date === today ? ' (hôm nay)' : ''}` : '';
  $('#naRuns').innerHTML = (d.runs || []).map(r => `<div class="na-run"><b>${isFb(r) ? '📘' : '🎵'} ${langFlag(r.lang)} ${esc(spName(r.sport))}</b>
    ${r.made.map(m => `<div>🎬 <a href="/?p=${encodeURIComponent(m.id)}" target="_blank" rel="noopener">${esc(m.title)}</a>
      <a class="src-link" href="${esc(m.url)}" target="_blank" rel="noopener">🔗 ${esc(m.source || 'bài báo')}</a></div>`).join('')}
    ${r.error ? `<div class="auto-err">${esc(r.error)}</div>` : ''}</div>`).join('');
  if (d.status === 'running') setTimeout(() => { if (!$('#newsPage').classList.contains('hidden')) loadNewsAuto(); }, 15000);
}
$('#btnNaAdd').onclick = async () => {
  NA_JOBS.push({platform: PF, sport: $('#naSport').value, lang: $('#naLang').value, count: +$('#naCount').value,
                mode: $('#naMode').value, preset: $('#naPreset').value || undefined, days: 1,
                video_pct: $('#naRatio').value === '' ? undefined : +$('#naRatio').value,
                duration: $('#naDur').value === '' ? undefined : +$('#naDur').value});
  await api('/api/settings', {method: 'PUT', json: {news_auto_jobs: NA_JOBS}});
  loadNewsAuto();
};
$('#naOn').onchange = () => api('/api/settings', {method: 'PUT', json: {news_auto: $('#naOn').checked}});
$('#naTime').onchange = () => api('/api/settings', {method: 'PUT', json: {news_auto_time: $('#naTime').value || '06:30'}});
$('#btnNaRun').onclick = async () => {
  if (!NA_JOBS.length) return alert('Thêm ít nhất 1 lĩnh vực trước nhé');
  if (!confirm(`Đọc báo và tạo video ngay cho ${NA_JOBS.length} lĩnh vực? (mỗi lĩnh vực 3–6 phút)`)) return;
  await api('/api/news_auto/run', {method: 'POST'});
  setTimeout(loadNewsAuto, 1500);
};
$('#btnNewsOpen').addEventListener('click', loadNewsAuto);
// ⚡ tin nóng giữa ngày
async function loadHotNews() {
  try {
    const s = await api('/api/settings');
    $('#nhOn').checked = !!s.news_hot; $('#nhEvery').value = String(s.news_hot_every || 120);
    $('#nhFrom').value = s.news_hot_from || '07:00'; $('#nhTo').value = s.news_hot_to || '23:00';
    $('#nhMax').value = String(s.news_hot_max || 3); $('#nhMin').value = String(s.news_hot_min || 3);
  } catch {}
  let d = {};
  try { d = await api('/api/hot_news'); } catch {}
  const t = ts => new Date(ts * 1000).toLocaleString('vi-VN', {hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit'});
  const today = new Date().toISOString().slice(0, 10);
  $('#nhStatus').textContent = d.running ? '⏳ Đang quét tin nóng...'
    : d.last_check ? `Lần quét gần nhất: ${t(d.last_check)} · hôm nay đã làm ${d.date === today ? d.made_today || 0 : 0} video tin nóng` : 'Chưa quét lần nào.';
  $('#nhRuns').innerHTML = (d.runs || []).slice(-10).reverse().map(r => `<div class="na-run"><span class="muted">${t(r.at)}</span>
    ${r.title ? `${langFlag(r.lang)} <b>${esc(r.title)}</b> <span class="muted">(${r.n} báo: ${esc((r.sources || []).join(', '))})</span>` : ''}
    ${r.made ? `<div>🎬 <a href="/?p=${encodeURIComponent(r.made.id)}" target="_blank" rel="noopener">${esc(r.made.title)}</a>
      <a class="src-link" href="${esc(r.made.url)}" target="_blank" rel="noopener">🔗 ${esc(r.made.source || 'bài báo')}</a></div>` : ''}
    ${r.skip ? `<div class="muted">⏭️ Bỏ qua: ${esc(r.skip)}</div>` : ''}${r.note ? `<span class="muted">${esc(r.note)}</span>` : ''}
    ${r.error ? `<div class="auto-err">${r.lang ? langFlag(r.lang) : ''} ${esc(r.error)}</div>` : ''}</div>`).join('');
  if (d.running) setTimeout(() => { if (!$('#newsPage').classList.contains('hidden')) loadHotNews(); }, 10000);
}
const saveHot = () => api('/api/settings', {method: 'PUT', json: {news_hot: $('#nhOn').checked, news_hot_every: +$('#nhEvery').value,
  news_hot_from: $('#nhFrom').value || '07:00', news_hot_to: $('#nhTo').value || '23:00', news_hot_max: +$('#nhMax').value, news_hot_min: +$('#nhMin').value}});
['#nhOn', '#nhEvery', '#nhFrom', '#nhTo', '#nhMax', '#nhMin'].forEach(id => { $(id).onchange = saveHot; });
$('#btnNhRun').onclick = async () => {
  if (!NA_JOBS.length) return alert('Thêm ít nhất 1 lĩnh vực ở trên trước nhé');
  await api('/api/hot_news/run', {method: 'POST'});
  setTimeout(loadHotNews, 1500);
};
$('#btnNewsOpen').addEventListener('click', loadHotNews);

// ---- 📦 sao lưu & chuyển máy
$('#btnBackup').onclick = async () => {
  const full = (document.querySelector('input[name="bkKind"]:checked') || {}).value === 'full';
  const b = $('#btnBackup'); b.disabled = true; b.textContent = full ? '⏳ Đang gói (có thể vài phút)...' : '⏳ Đang gói...';
  try {
    const r = await api('/api/backup', {method: 'POST', json: {full}});
    const mb = (r.size / 1048576).toFixed(r.size > 10485760 ? 0 : 1);
    $('#bkMsg').innerHTML = `✅ Đã tạo <b>${esc(r.name)}</b> (${mb} MB) – trình duyệt đang tải về. Bản sao cũng nằm ở: <code>${esc(r.path)}</code>`;
    const a = document.createElement('a'); a.href = '/api/backup/download/' + encodeURIComponent(r.name); a.download = r.name;
    document.body.appendChild(a); a.click(); a.remove();
  } finally { b.disabled = false; b.textContent = '📦 Tạo file sao lưu'; }
};
$('#bkFile').onchange = async () => {
  const f = $('#bkFile').files[0];
  if (!f) return;
  if (!confirm(`Khôi phục từ ${f.name}?\nVideo, lịch sử, mẫu kênh, giọng mẫu, nhạc nền được THÊM vào máy này (không xóa gì). Cài đặt lấy theo máy cũ.`)) { $('#bkFile').value = ''; return; }
  $('#bkMsg').textContent = '⏳ Đang khôi phục...';
  const fd = new FormData(); fd.append('file', f);
  try {
    const r = await api('/api/backup/restore', {method: 'POST', body: fd});
    $('#bkMsg').innerHTML = `✅ Đã khôi phục: ${r.projects} video${r.projects_skipped ? ` (bỏ qua ${r.projects_skipped} video đã có)` : ''}, `
      + `${r.voices} giọng mẫu, ${r.bgm} bài nhạc nền, ${r.history} mục lịch sử${r.settings ? ', cài đặt' : ''}. Tải lại trang để thấy hết.`;
    loadList();
  } finally { $('#bkFile').value = ''; }
};


// ---- 📰 Tab Tin tức: quét tin nóng theo nước → làm video · danh sách video tin tức (tin cũ / có diễn biến mới)
const NW_REGION = {ja: 'jp', ko: 'kr', de: 'de', en: 'us', en_gb: 'gb', fr: 'fr'};
const NW_ORDER = ['ja', 'ko', 'de', 'en', 'en_gb', 'fr'];
const NW_NAME = {ja: 'Nhật', ko: 'Hàn', de: 'Đức', en: 'Mỹ', en_gb: 'Anh', fr: 'Pháp'};
let NW_LANG = 'ja', NW = null;      // NW = lượt quét đang hiện {at, days, cat, items}
try { NW_LANG = localStorage.getItem('shorts_nw_lang') || 'ja'; } catch {}
const nwAgo = ts => {
  const m = Math.max(0, (Date.now() / 1000 - ts) / 60);
  return m < 60 ? `${Math.max(1, Math.round(m))} phút trước` : m < 60 * 48 ? `${(m / 60).toFixed(m < 600 ? 1 : 0)} giờ trước` : `${Math.round(m / 1440)} ngày trước`;
};
function nwSaveOpts() {
  try { localStorage.setItem(pk('shorts_nw_opts'), JSON.stringify({days: $('#nwDays').value, cat: $('#nwCat').value,
    dur: $('#nwDur').value, mode: $('#nwMode').value, preset: $('#nwPreset').value, only: $('#nwOnlyLang').checked})); } catch {}
}
function nwOpen() {
  showOnly('#newsPage');
  $$('#projList li').forEach(li => li.classList.remove('active'));
  if (!$('#nwCat').options.length) {
    $('#nwCat').innerHTML = $('#newsCat').innerHTML;
    $('#nwDur').innerHTML = batchDurOptions();
    try {
      const o = JSON.parse(localStorage.getItem(pk('shorts_nw_opts')) || '{}');
      if (o.days) $('#nwDays').value = o.days;
      if (o.cat) $('#nwCat').value = o.cat;
      if (o.dur !== undefined) $('#nwDur').value = o.dur;
      if (o.mode) $('#nwMode').value = o.mode;
      if (o.only !== undefined) $('#nwOnlyLang').checked = o.only;
      NW_PRESET0 = o.preset || '';
    } catch {}
  }
  const cur = $('#nwPreset').value || NW_PRESET0;
  $('#nwPreset').innerHTML = '<option value="">— Không dùng mẫu kênh —</option>'
    + (PRESETS || []).map(p => `<option value="${esc(p.name)}">📋 ${esc(p.name)}</option>`).join('');
  $('#nwPreset').value = cur;
  nwTabs(); nwLoadScan(); nwVideos();
}
let NW_PRESET0 = '';
function nwTabs() {
  const ids = (LANGS.length ? LANGS.map(l => l.id) : ['ja', 'ko', 'de']).filter(id => NW_REGION[id])
    .sort((a, b) => NW_ORDER.indexOf(a) - NW_ORDER.indexOf(b));
  if (!ids.includes(NW_LANG)) NW_LANG = ids[0] || 'ja';
  const name = id => (LANGS.find(l => l.id === id) || {}).vi || id;
  $('#nwLangs').innerHTML = ids.map(id => `<button type="button" data-l="${id}" class="${id === NW_LANG ? 'on' : ''}">${langFlag(id)} ${esc(NW_NAME[id] || name(id))}</button>`).join('');
  $$('#nwLangs button').forEach(b => b.onclick = () => {
    NW_LANG = b.dataset.l;
    try { localStorage.setItem('shorts_nw_lang', NW_LANG); } catch {}
    nwTabs(); nwLoadScan(); nwVideos();
  });
}
function nwLoadScan() {
  NW = null;
  try { NW = JSON.parse(localStorage.getItem('shorts_nw_scan_' + NW_LANG) || 'null'); } catch {}
  nwRender();
}
function nwRender() {
  const mk = pk('made');
  $('#nwMsg').textContent = '';
  if (!NW || !NW.items) {
    $('#nwScanInfo').textContent = `Bấm 🔎 Quét tin nóng → Claude tìm tin đang được nói nhiều nhất ở ${langFlag(NW_LANG)} trong khung giờ đã chọn (khoảng 1–2 phút).`;
    $('#nwList').innerHTML = ''; $('#nwBar').classList.add('hidden'); return;
  }
  const win = ($('#nwDays').querySelector(`option[value="${NW.days}"]`) || {}).textContent || '';
  const old = Date.now() / 1000 - NW.at > 3600;
  $('#nwScanInfo').innerHTML = `Quét lúc ${new Date(NW.at * 1000).toLocaleTimeString('vi-VN', {hour: '2-digit', minute: '2-digit'})} (${nwAgo(NW.at)})`
    + (win ? ` · trong vòng ${esc(win)}` : '') + ` · ${NW.items.length} tin`
    + (old ? ' · <b class="warn-txt">⏰ Đã quét hơn 1 giờ – nên quét lại để lấy tin mới nhất</b>' : '');
  $('#nwList').innerHTML = NW.items.map((n, i) => `<div class="idea nw-item${n[mk] ? ' made' : ''}">
    <label class="pick"><input type="checkbox" data-i="${i}"${n[mk] ? ' disabled' : ''}></label>
    <div class="body"><div class="t">${esc(n.headline_vi || n.headline)}</div><div class="vi">${esc(n.headline || '')}</div>
      ${n.summary_vi ? `<div class="why">${esc(n.summary_vi)}</div>` : ''}
      <div class="meta">${esc(n.date || '')} · ${esc(n.source || '')}${n.score ? ` · 🔥${esc(n.score)}` : ''}
        ${n.url ? ` · <a href="${esc(n.url)}" target="_blank" rel="noopener">🔗 Mở bài báo</a>` : ''}
        ${n[mk] ? ` · ✅ <a href="/?p=${encodeURIComponent(n[mk])}" data-open="${esc(n[mk])}">Đã làm video</a>` : ''}</div></div>
    <button class="soft" data-make="${i}"${n[mk] ? ' disabled' : ''}>🎬 Làm video</button></div>`).join('')
    || '<p class="muted">Không tìm thấy tin nào – thử khung giờ dài hơn.</p>';
  $('#nwBar').classList.toggle('hidden', !NW.items.length);
  $('#nwAll').checked = false;
  $$('#nwList button[data-make]').forEach(b => b.onclick = () => nwMake([+b.dataset.make]));
  $$('#nwList a[data-open]').forEach(a => a.onclick = e => { e.preventDefault(); openProject(a.dataset.open); });
}
$('#nwAll').onchange = () => $$('#nwList input[data-i]:not([disabled])').forEach(c => { c.checked = $('#nwAll').checked; });
$('#btnNwScan').onclick = async () => {
  const b = $('#btnNwScan'), lang = NW_LANG; b.disabled = true; b.textContent = '⏳ Đang quét (1–2 phút)...';
  nwSaveOpts();
  try {
    const days = +$('#nwDays').value, cat = $('#nwCat').value;
    const items = await api('/api/news/suggest', {method: 'POST', json: {region: NW_REGION[lang] || 'world', days, category: cat, lang}});
    const scan = {at: Date.now() / 1000, days: String(days), cat, items};
    try { localStorage.setItem('shorts_nw_scan_' + lang, JSON.stringify(scan)); } catch {}
    if (lang === NW_LANG) { NW = scan; nwRender(); }
    notify('📰', `${langFlag(lang)} Đã quét xong ${items.length} tin`, 'Chọn tin để làm video', 'ok', () => $('#btnNewsOpen').click());
  } finally { b.disabled = false; b.textContent = '🔎 Quét tin nóng'; }
};
async function nwMake(idx) {
  const mk = pk('made');
  idx = idx.filter(i => NW.items[i] && !NW.items[i][pk('made')]);
  if (!idx.length) return alert('Chọn ít nhất 1 tin nhé');
  const dur = $('#nwDur').value;
  if (idx.length > 1 && !confirm(`Làm ${idx.length} video tin tức ${langFlag(NW_LANG)}? Mỗi tin 1 video, viết theo đúng bài báo.`)) return;
  nwSaveOpts();
  const scan = NW, lang = NW_LANG;
  $('#btnNwMake').disabled = true; $('#nwMsg').textContent = `⏳ Đang tạo ${idx.length} video...`;
  try {
    const r = await api('/api/news/make', {method: 'POST', json: {lang, days: +scan.days || 0.25, mode: $('#nwMode').value,
      preset: $('#nwPreset').value || undefined, duration: dur === '' ? undefined : +dur, items: idx.map(i => scan.items[i])}});
    r.made.forEach((m, k) => { scan.items[idx[k]][mk] = m.id; });
    try { localStorage.setItem('shorts_nw_scan_' + lang, JSON.stringify(scan)); } catch {}
    if (lang === NW_LANG) nwRender();
    $('#nwMsg').innerHTML = `✅ Đã tạo ${r.made.length} video – đang tự viết content (${$('#nwMode').value === 'full' ? '🚀 chạy thẳng ra video' : '🤖 dừng ở bước duyệt'}).`
      + (r.errors.length ? `<div class="auto-err">${r.errors.map(esc).join('<br>')}</div>` : '');
    loadList(); nwVideos();
  } finally { $('#btnNwMake').disabled = false; }
}
$('#btnNwMake').onclick = () => nwMake($$('#nwList input[data-i]:checked').map(c => +c.dataset.i));
async function nwVideos() {
  let rows = [];
  try { rows = await api('/api/board'); } catch {}
  rows = rows.filter(x => inPf(x) && x.genre === 'news' && (!$('#nwOnlyLang').checked || x.lang === NW_LANG))
    .sort((a, b) => (b.created || 0) - (a.created || 0)).slice(0, 40);
  $('#nwVideos').innerHTML = rows.map(x => {
    const age = x.script_at ? (Date.now() / 1000 - x.script_at) / 3600 : null;
    const f = x.fresh && (x.fresh.script_at === x.script_at || x.fresh.rewritten) ? x.fresh : null;
    let tag = '';
    if (f && f.rewritten) tag = '<span class="nw-tag ok">✍️ Đã viết lại theo tin mới</span>';
    else if (f && f.status !== 'same') tag = `<span class="nw-tag bad" title="${esc(f.note_vi || '')}">⚠️ Tin có diễn biến mới</span>`;
    else if (f) tag = '<span class="nw-tag ok">✅ Tin vẫn đúng</span>';
    if (age !== null && age >= NEWS_STALE_H && !x.posted) tag += '<span class="nw-tag bad">⏰ Tin đã cũ</span>';
    return `<div class="nw-vid" data-id="${esc(x.id)}">${langFlag(x.lang)} <b>${esc(x.title || '(chưa có tiêu đề)')}</b>
      <span class="muted">${esc(BSTATUS[x.status] || x.status || '')}${x.posted ? ' · 📤 đã đăng' : ''}${age !== null ? ' · viết ' + nwAgo(x.script_at) : ''}</span> ${tag}</div>`;
  }).join('') || '<p class="muted">Chưa có video tin tức nào.</p>';
  $$('#nwVideos .nw-vid').forEach(el => el.onclick = () => openProject(el.dataset.id));
}
$('#btnNwReload').onclick = nwVideos;
$('#nwOnlyLang').onchange = () => { nwSaveOpts(); nwVideos(); };
['#nwDays', '#nwCat', '#nwDur', '#nwMode', '#nwPreset'].forEach(id => $(id).addEventListener('change', nwSaveOpts));
$('#btnNewsOpen').addEventListener('click', nwOpen);
$('#btnNewsClose').onclick = () => showOnly(P ? '#proj' : '#empty');

// ============================ 📊 SỐ LIỆU TIKTOK ============================
let ST = null, ST_LANG = '';
try { ST_LANG = localStorage.getItem('shorts_st_lang') || ''; } catch {}
const ST_DIM = {topic: 'Lĩnh vực', kind: 'Kiểu chuyện', hook: 'Câu mở đầu', length: 'Độ dài', cover: 'Ảnh đầu tiên'};
const ST_VERDICT = {good: ['🔥 Đang ăn', 'ok'], mid: ['Bình thường', ''], bad: ['Yếu', 'bad'], few: ['Chưa đủ video', '']};
const stViews = n => n == null ? '–' : Math.round(n).toLocaleString('vi-VN');
const stNum = (n, unit) => n == null ? '–' : String(n).replace('.', ',') + unit;
async function loadStats() {
  ST = await api('/api/stats?platform=' + PF);
  const langs = Object.keys(ST.reports);
  if (!langs.includes(ST_LANG)) ST_LANG = langs[0] || '';
  drawStats();
}
function stName(dim, key) {
  if (dim === 'topic') return topicLabel(key);
  if (dim === 'kind') return TAG_KIND[key] || '🔎 Chuyện ít ai biết';
  return (ST.names[dim] || {})[key] || key;
}
function drawStatsReport() {
  const r = ST.reports[ST_LANG];
  if (!r) { $('#stReport').innerHTML = '<p class="muted">Chưa có video nào đã xuất. Làm và đăng video trước, rồi quay lại đây nhập số liệu.</p>'; return; }
  if (!r.ready) {
    $('#stReport').innerHTML = `<p class="hint">Đã có số liệu <b>${r.n}/${r.need}</b> video ${langFlag(ST_LANG)}. Nhập đủ ${r.need} video thì tool bắt đầu so sánh và học theo.</p>`;
    return;
  }
  const dims = Object.entries(r.dims);
  $('#stReport').innerHTML = `<p class="hint">Từ ${r.n} video ${langFlag(ST_LANG)} · mức giữa: ${stViews(r.median.views)} lượt xem · ${stNum(r.median.avg_sec, 's')} xem TB · ${stNum(r.median.full_pct, '%')} xem hết.
      Nhóm dưới 3 video thì chưa kết luận. Càng nhiều video càng chắc.</p>`
    + dims.map(([d, rows]) => `<h4 class="st-h">${ST_DIM[d]}</h4><div class="st-wrap"><table class="board-table st-rep"><thead><tr><th>Nhóm</th><th>Đánh giá</th><th>Số video</th><th>Lượt xem</th><th>Giây xem TB</th><th>% xem hết</th></tr></thead><tbody>`
      + rows.map(x => `<tr class="${x.verdict === 'few' ? 'few' : ''}"><td><b>${esc(stName(d, x.key))}</b></td><td><span class="nw-tag ${ST_VERDICT[x.verdict][1]}">${ST_VERDICT[x.verdict][0]}</span></td>
        <td>${x.n}</td><td>${stViews(x.views)}</td><td>${stNum(x.avg_sec, 's')}</td><td>${stNum(x.full_pct, '%')}</td></tr>`).join('') + '</tbody></table></div>').join('')
    + (dims.length ? '' : '<p class="muted">Các video đang cùng một kiểu nên chưa có gì để so.</p>');
}
function drawStats() {
  $('#stLearn').checked = !!ST.learn;
  $('#stLangs').innerHTML = Object.keys(ST.reports).map(l => `<button data-l="${esc(l)}" class="${l === ST_LANG ? 'on' : ''}">${langLabel(l)}</button>`).join('');
  $$('#stLangs button').forEach(b => b.onclick = () => {
    ST_LANG = b.dataset.l; try { localStorage.setItem('shorts_st_lang', ST_LANG); } catch {}
    drawStats();
  });
  drawStatsReport();
  const rows = ST.items.filter(x => x.lang === ST_LANG).sort((a, b) => (b.posted - a.posted) || String(b.id).localeCompare(String(a.id)));
  const inp = (x, k, ph, lab) => `<input data-k="${k}" aria-label="${lab}" placeholder="${ph}" value="${x[k] == null ? '' : k === 'views' ? stViews(x[k]) : String(x[k]).replace('.', ',')}">`;
  $('#stBody').innerHTML = rows.map(x => `<tr data-id="${esc(x.id)}">
      <td>${x.gone ? `<b>${esc(x.title)}</b> <span class="muted tiny">(video đã xóa)</span>` : `<a href="#" class="b-title" data-open="${esc(x.id)}">${esc(x.title || '(chưa có title)')}</a>`}
        <div class="ptags">${projTags(x)}</div><div class="st-msg muted tiny">${x.posted ? '📤 Đã đăng' : 'Chưa đánh dấu đăng'}${x.sec ? ' · ' + Math.round(x.sec) + 's' : ''}</div></td>
      <td>${inp(x, 'views', 'VD: 12,3K', 'Lượt xem')}</td><td>${inp(x, 'avg_sec', 'VD: 18,7', 'Giây xem trung bình')}</td><td>${inp(x, 'full_pct', 'VD: 9,2', 'Phần trăm xem hết')}</td></tr>`).join('')
    || '<tr><td colspan="4" class="muted">Chưa có video nào đã xuất ở ngôn ngữ này.</td></tr>';
  $$('#stBody a[data-open]').forEach(a => a.onclick = e => { e.preventDefault(); openProject(a.dataset.open); });
  $$('#stBody tr[data-id]').forEach(tr => tr.querySelectorAll('input').forEach(i => i.onchange = () => stSave(tr)));
}
const ST_SAVE = {};      // mỗi video lưu lần lượt (gõ nhanh nhiều ô không bị lần trước đè lần sau)
function stSave(tr) {
  const id = tr.dataset.id;
  ST_SAVE[id] = (ST_SAVE[id] || Promise.resolve()).then(async () => {
    const msg = tr.querySelector('.st-msg'), data = {};
    tr.querySelectorAll('input').forEach(i => { data[i.dataset.k] = i.value; });
    try {
      const res = await fetch('/api/stats/' + encodeURIComponent(id), {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)});
      const r = await res.json();
      if (!res.ok) throw new Error(r.detail || 'Không lưu được');
      msg.className = 'st-msg tiny st-ok'; msg.textContent = '✅ Đã lưu';
      const x = ST.items.find(v => v.id === id);
      if (x) { ['views', 'avg_sec', 'full_pct'].forEach(k => { x[k] = r[k]; }); if (Object.values(data).some(v => v.trim())) x.posted = true; }
      ST.reports = (await api('/api/stats?platform=' + PF)).reports;
      drawStatsReport();       // chỉ vẽ lại phần so sánh, không đụng ô đang gõ
    } catch (e) { msg.className = 'st-msg auto-err'; msg.textContent = '⚠️ ' + e.message; }
  });
  return ST_SAVE[id];
}
$('#stLearn').onchange = () => api('/api/settings', {method: 'PUT', json: {learn_stats: $('#stLearn').checked}});
// ============================ 🖼️ BÀI VIẾT ẢNH FACEBOOK ============================
async function makeFbPosts(ideas, btn) {
  ideas = (ideas || []).filter(Boolean);
  if (!ideas.length) return;
  const old = btn ? btn.textContent : '';
  if (btn) { btn.disabled = true; btn.textContent = '⏳ Đang thêm...'; }
  try {
    const r = await api('/api/fbposts', {method: 'POST', json: {ideas, lang: ideas[0].lang || $('#ideaLang').value}});
    const n = (r.made || []).length, sk = (r.skipped || []).length;
    notify('🖼️', n ? `Đang làm ${n} bài viết ảnh` : 'Không có bài mới',
      (n ? 'AI viết bài → tìm ảnh → in chữ to lên ảnh. Xem ở 🖼️ Bài viết ảnh.' : '') + (sk ? ` Bỏ qua ${sk} ý tưởng đã làm bài viết rồi.` : ''),
      n ? 'ok' : 'warn', () => openFbPosts());
    if (btn) btn.textContent = n ? `✅ Đã thêm ${n} bài` : '✅ Đã có bài này';
  } catch (e) { alert('Không tạo được bài viết: ' + e.message); if (btn) btn.textContent = old; }
  finally { if (btn) setTimeout(() => { btn.disabled = false; btn.textContent = old; }, 2500); }
}
let FP_LIST = [], FP_TIMER = null;
const FP_KEY = {};
const FP_STEP = {write: '✍️ AI đang viết bài', images: '🔎 Đang tìm & chọn ảnh', render: '🖼️ Đang in chữ lên ảnh'};
function openFbPosts() {
  showOnly('#fbPostsPage'); $$('#projList li').forEach(li => li.classList.remove('active'));
  $('#fpList').innerHTML = '<p class="muted">Đang tải...</p>'; Object.keys(FP_KEY).forEach(k => delete FP_KEY[k]);
  loadFbPosts();
  clearInterval(FP_TIMER);
  FP_TIMER = setInterval(() => {
    if ($('#fbPostsPage').classList.contains('hidden')) { clearInterval(FP_TIMER); return; }
    if (FP_LIST.some(p => ['queued', 'running'].includes(p.state))) loadFbPosts();
  }, 4000);
}
async function loadFbPosts() {
  try { FP_LIST = await api('/api/fbposts'); } catch (e) { $('#fpList').innerHTML = `<p class="err">${esc(e.message)}</p>`; return; }
  drawFbPosts();
}
function fpCopy(text, b) {
  const done = () => { const o = b.textContent; b.textContent = '✅ Đã copy'; setTimeout(() => { b.textContent = o; }, 1500); };
  if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(done, () => fallback());
  else fallback();
  function fallback() {
    const t = document.createElement('textarea'); t.value = text; document.body.appendChild(t); t.select();
    try { document.execCommand('copy'); done(); } catch { alert('Không copy được – bôi đen rồi Ctrl+C nhé'); }
    t.remove();
  }
}
function fpCard(p) {
  const busy = ['queued', 'running'].includes(p.state), img = `/fbposts/${p.id}/final.jpg?t=${p.rendered || 0}`;
  const hl = p.headline || [], idea = p.idea || {};
  const st = p.state === 'error' ? '<span class="badge err">❌ Lỗi</span>' : busy ? `<span class="badge hot">⏳ ${esc(p.state === 'queued' ? 'Đang chờ' : (FP_STEP[p.step] || 'Đang làm'))}</span>`
    : p.posted ? '<span class="badge ok">✅ Đã đăng</span>' : '<span class="badge">📝 Chưa đăng</span>';
  const cands = (p.cands || []).map((c, i) => `<img src="/fbposts/${p.id}/${c.file}" data-pick="${i}" class="${i === p.pick ? 'on' : ''}${c.rejected ? ' rej' : ''}"
      title="${esc((c.rejected ? '🤖 AI thấy ảnh này không hợp · ' : '') + (c.title || c.src || ''))}">`).join('');
  return `<div class="fp-card" data-id="${p.id}">
    <div class="fp-img">${p.rendered ? `<a href="${img}" target="_blank"><img src="${img}" alt=""></a>` : `<div class="fp-ph">${busy ? '⏳' : '🖼️'}</div>`}
      ${cands ? `<div class="fp-cands" title="Bấm ảnh khác để thay">${cands}</div>` : ''}
      <div class="fp-row"><button class="soft small fp-find" ${busy ? 'disabled' : ''}>🔎 Tìm ảnh khác</button>
        <label class="soft small btn-like fp-up">⬆️ Ảnh của bạn<input type="file" accept="image/*" hidden></label>
        ${p.rendered ? `<a class="soft small btn-like" href="${img}" download="fb_${p.id}.jpg">⬇️ Tải ảnh</a>` : ''}</div>
    </div>
    <div class="fp-body">
      <div class="fp-top">${st} <span class="muted small">${esc(langFlag(p.lang))} ${esc(idea.title_vi || idea.title || '')}</span></div>
      ${p.error ? `<div class="err small">${esc(p.error)}</div>` : ''}
      <label class="small muted">Chữ trên ảnh – dòng 1 (trắng)</label><input class="fp-h1" value="${esc(hl[0] || '')}">
      <label class="small muted">Dòng 2 (vàng, to nhất)</label><input class="fp-h2" value="${esc(hl[1] || '')}">
      ${p.title_vi ? `<div class="muted small">🇻🇳 ${esc(p.title_vi)}</div>` : ''}
      <button class="soft small fp-apply" ${busy || !p.cands?.length ? 'disabled' : ''}>🖼️ Cập nhật chữ trên ảnh</button>
      <label class="small muted">Nội dung bài</label><textarea class="fp-text" rows="8">${esc(p.body || '')}</textarea>
      ${p.body_vi ? `<div class="muted small">🇻🇳 ${esc(p.body_vi)}</div>` : ''}
      <label class="small muted">Hashtag</label><input class="fp-tags" value="${esc((p.hashtags || []).join(' '))}">
      <label class="small muted">Bình luận đầu (ghim)</label><textarea class="fp-cmt" rows="2">${esc(p.first_comment || '')}</textarea>
      <div class="fp-row">
        <button class="primary small fp-copy" ${p.body ? '' : 'disabled'}>📋 Copy nội dung</button>
        <button class="soft small fp-copy-c" ${p.first_comment ? '' : 'disabled'}>📋 Copy bình luận</button>
        <label class="check small"><input type="checkbox" class="fp-posted" ${p.posted ? 'checked' : ''}> Đã đăng</label>
        <span class="grow"></span>
        ${p.state === 'error' ? '<button class="soft small fp-retry">↻ Làm lại</button>' : ''}
        <button class="ghost small fp-rewrite" ${busy ? 'disabled' : ''} title="Nhờ AI viết lại chữ & nội dung (giữ ảnh)">✍️ Viết lại</button>
        <button class="ghost small danger fp-del">🗑️</button>
      </div>
      ${(p.log || []).length ? `<details class="fp-log" ${busy || p.state === 'error' ? 'open' : ''}><summary class="small muted">Nhật ký</summary><pre>${esc((p.log || []).slice(-8).join('\n'))}</pre></details>` : ''}
    </div></div>`;
}
function drawFbPosts() {
  const f = $('#fpFilter').value, box = $('#fpList');
  const list = FP_LIST.filter(p => !f || (f === 'posted' ? p.posted : !p.posted));
  if (!list.length) { box.innerHTML = '<p class="muted">Chưa có bài viết nào. Vào 💡 Gợi ý ý tưởng (chế độ 📘 Facebook) → bấm 🖼️ Làm bài viết ảnh.</p>'; return; }
  if (box.querySelector('p.muted')) box.innerHTML = '';
  const ids = list.map(p => p.id);
  [...box.children].forEach(el => { if (!ids.includes(el.dataset.id)) { el.remove(); delete FP_KEY[el.dataset.id]; } });
  let prev = null;
  list.forEach(p => {
    const key = [p.state, p.step, p.rendered, (p.cands || []).length, p.pick, p.error, p.posted, (p.log || []).length, (p.headline || []).join('|')].join('~');
    let el = box.querySelector(`.fp-card[data-id="${p.id}"]`);
    if (!el || (FP_KEY[p.id] !== key && !el.contains(document.activeElement))) {
      const tmp = document.createElement('div'); tmp.innerHTML = fpCard(p);
      const neu = tmp.firstElementChild;
      if (el) el.replaceWith(neu); else box.appendChild(neu);
      el = neu; FP_KEY[p.id] = key; bindFbCard(el, p);
    }
    if (prev ? prev.nextElementSibling !== el : box.firstElementChild !== el) (prev ? prev.after(el) : box.prepend(el));
    prev = el;
  });
}
function bindFbCard(el, p) {
  const q = s => el.querySelector(s);
  const save = async data => {
    try { const np = await api(`/api/fbposts/${p.id}`, {method: 'POST', json: data}); Object.assign(p, np); FP_LIST = FP_LIST.map(x => x.id === p.id ? np : x); return np; }
    catch (e) { alert('Không lưu được: ' + e.message); }
  };
  const redraw = () => { delete FP_KEY[p.id]; drawFbPosts(); };
  q('.fp-text').onchange = () => save({body: q('.fp-text').value});
  q('.fp-cmt').onchange = () => save({first_comment: q('.fp-cmt').value});
  q('.fp-tags').onchange = () => save({hashtags: q('.fp-tags').value.split(/[\s,、]+/).filter(Boolean)});
  q('.fp-posted').onchange = async () => { await save({posted: q('.fp-posted').checked}); redraw(); };
  q('.fp-apply').onclick = async () => { q('.fp-apply').textContent = '⏳...'; await save({headline: [q('.fp-h1').value, q('.fp-h2').value]}); redraw(); };
  q('.fp-copy').onclick = e => fpCopy(q('.fp-text').value.trim() + (q('.fp-tags').value.trim() ? '\n\n' + q('.fp-tags').value.trim() : ''), e.target);
  q('.fp-copy-c').onclick = e => fpCopy(q('.fp-cmt').value.trim(), e.target);
  el.querySelectorAll('.fp-cands img').forEach(im => im.onclick = async () => { im.style.opacity = .5; await save({pick: +im.dataset.pick}); redraw(); });
  q('.fp-find').onclick = async () => {
    const kw = prompt('Từ khóa tìm ảnh (bỏ trống = dùng từ khóa của bài):', p.who || '');
    if (kw === null) return;
    await api(`/api/fbposts/${p.id}/images`, {method: 'POST', json: {query: kw}}); setTimeout(openFbPosts, 600);
  };
  q('.fp-up input').onchange = async e => {
    const file = e.target.files[0]; if (!file) return;
    const fd = new FormData(); fd.append('file', file);
    try { await api(`/api/fbposts/${p.id}/upload`, {method: 'POST', body: fd}); loadFbPosts(); redraw(); } catch (er) { alert('Không tải ảnh lên được: ' + er.message); }
  };
  if (q('.fp-retry')) q('.fp-retry').onclick = async () => { await api(`/api/fbposts/${p.id}/retry`, {method: 'POST', json: {}}); openFbPosts(); };
  q('.fp-rewrite').onclick = async () => {
    if (!confirm('Nhờ AI viết lại chữ trên ảnh và nội dung bài (giữ ảnh)?')) return;
    await api(`/api/fbposts/${p.id}/retry`, {method: 'POST', json: {rewrite: true}}); openFbPosts();
  };
  q('.fp-del').onclick = async () => {
    if (!confirm('Xóa bài viết này?')) return;
    await api(`/api/fbposts/${p.id}`, {method: 'DELETE'}); FP_LIST = FP_LIST.filter(x => x.id !== p.id); drawFbPosts();
  };
}
$('#btnFbPosts').onclick = openFbPosts;
$('#btnFbPostsClose').onclick = () => showOnly(P ? '#proj' : '#empty');
$('#fpFilter').onchange = drawFbPosts;
$('#btnStats').onclick = () => { showOnly('#statsPage'); $$('#projList li').forEach(li => li.classList.remove('active')); loadStats(); };
$('#btnStatsClose').onclick = () => showOnly(P ? '#proj' : '#empty');

// ============================ 🧠 CHỌN MODEL CLAUDE ============================
function getModel() { const v = $('#sModelSel').value; return v === '*' ? $('#sModel').value.trim() : v; }
function setModel(m) {      // tên lạ (đã gõ tay trước đây) → hiện ở ô "Tên model khác"
  const known = [...$('#sModelSel').options].some(o => o.value === m && m !== '*');
  $('#sModelSel').value = known ? m : '*';
  $('#sModel').value = known ? '' : m;
  $('#sModel').classList.toggle('hidden', known);
  $('#modelTestOut').textContent = '';
}
$('#sModelSel').onchange = () => {
  const other = $('#sModelSel').value === '*';
  $('#sModel').classList.toggle('hidden', !other);
  if (other) $('#sModel').focus();
  $('#modelTestOut').textContent = '';
};
$('#btnModelTest').onclick = async () => {
  const b = $('#btnModelTest'), out = $('#modelTestOut');
  if ($('#sModelSel').value === '*' && !getModel()) { out.textContent = '⚠️ Gõ tên model trước nhé'; return; }
  b.disabled = true; out.textContent = '⏳ Đang hỏi Claude (tối đa 2 phút)...';
  try {
    const res = await fetch('/api/claude/test', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({model: getModel()})});
    const r = await res.json();
    out.textContent = res.ok ? `✅ Dùng được. Model thật đang chạy: ${r.model || '(Claude CLI không báo tên)'}. Nhớ bấm Lưu nếu vừa đổi.` : '⚠️ ' + (r.detail || 'Không gọi được Claude');
  } catch (e) { out.textContent = '⚠️ ' + e.message; } finally { b.disabled = false; }
};


// ================================================================== 📺 YOUTUBE VIDEO DÀI (youtube.py)
const ytf = p => `/files/${YT.id}/${p}?v=${Date.now() % 1e7}`;
const YT_STEPS = [['write', '✍️ Viết content'], ['voice', '🎙️ Đọc giọng'], ['media', '🖼️ Tìm ảnh + mặt thật'],
  ['render', '🎬 Dựng video'], ['thumb', '🖼️ Thumbnail'], ['desc', '📄 Mô tả']];
const YT_VIS = {photo: '📷 ảnh', replay: '⚽ dựng lại pha bóng', board: '🧭 sa bàn', counter: '🔢 số chạy', bars: '📊 cột',
  streak: '✅ chuỗi', ladder: '🪜 bậc thang', versus: '🆚 đối đầu', quote: '💬 câu nói', question: '❓ câu hỏi',
  choice: '🅰️🅱️ chọn A/B'};

async function ytHome() {
  YT = null; clearInterval(ytTimer); P = null;
  showOnly('#ytPage');
  $('#ytHome').classList.remove('hidden'); $('#ytProj').classList.add('hidden');
  const s = await api('/api/yt/settings');
  $('#ytChannel').value = s.channel || ''; $('#ytSubs').checked = !!s.subs; $('#ytAb').checked = !!s.ab;
  $('#ytGreeting').value = s.greeting || ''; $('#ytMinutes').value = String(s.minutes || 10);
  if (![...$('#ytMinutes').options].some(o => o.value === $('#ytMinutes').value)) $('#ytMinutes').value = '10';
  $('#ytRembgRow').innerHTML = s.rembg ? '🧩 Bộ tách nền (rembg) đã cài → thumbnail tách người khỏi nền như video mẫu.'
    : (s.rembg_job && s.rembg_job.status === 'running') ? '🧩 Đang cài bộ tách nền…'
    : '🧩 Chưa cài bộ tách nền → thumbnail cắt mềm quanh người. <button id="ytBtnRembg" class="soft small">🧩 Cài bộ tách nền (1 lần, ~400 MB)</button>';
  if ($('#ytBtnRembg')) $('#ytBtnRembg').onclick = async () => { await api('/api/yt/rembg', {method: 'POST'}); $('#ytRembgRow').textContent = '🧩 Đang cài bộ tách nền (vài phút)… mở lại trang này để xem đã xong chưa.'; };
  ytDrawIdeas();
  ytVoiceUI($('#ytVoiceHome'), s.voice, v => api('/api/yt/settings', {method: 'PUT', json: {yt_voice: v}}), async () => {
    if (!confirm('Trả cài đặt giọng YouTube về mặc định?\n- Giọng video mới: giọng mẫu trống, mô tả "nam, trẻ, cao độ vừa", tốc độ 1.0\n'
      + '- Bảng 🗣️ Cách đọc tên riêng: về bảng có sẵn (bỏ các dòng tool / bạn đã thêm)\nVideo đã tạo giữ nguyên giọng của nó.')) return;
    await api('/api/yt/voice_reset', {method: 'POST'});
    notify('↺', 'Đã trả giọng YouTube về mặc định', 'Giọng video mới + bảng cách đọc tên riêng', 'ok');
    ytHome();
  });
  const rd = (await api('/api/yt/reading')).items || {};
  $('#ytReading').value = Object.entries(rd).map(([k, v]) => `${k} = ${v}`).join('\n');
  $('#ytReadingMsg').textContent = '';
}
async function ytSaveSettings() {
  await api('/api/yt/settings', {method: 'PUT', json: {yt_channel: $('#ytChannel').value.trim(), yt_subs: $('#ytSubs').checked,
    yt_ab: $('#ytAb').checked, yt_greeting: $('#ytGreeting').value.trim(), yt_minutes: +$('#ytMinutes').value}});
}
['#ytChannel', '#ytGreeting', '#ytMinutes', '#ytSubs', '#ytAb'].forEach(s => { $(s).onchange = ytSaveSettings; });

function ytDrawIdeas() {
  $('#ytIdeas').innerHTML = YT_IDEAS.map((x, i) => `<div class="yt-idea">
    <div class="yt-thumbtxt"><b>${esc(x.thumb.line1)}</b><b class="gold">${esc(x.thumb.line2)}</b></div>
    <div class="grow"><b>${esc(x.title)}</b>
      <div class="muted">${esc(x.angle)}</div>
      ${x.question ? `<div>❓ ${esc(x.question)}</div>` : ''}
      ${x.opening ? `<div>🎬 Mở đầu: ${esc(x.opening)}</div>` : ''}
      ${x.chapters.length ? `<div class="muted">🧵 Mạch kể: ${x.chapters.map(esc).join(' → ')}</div>` : ''}
      ${x.hot ? `<div class="muted">🔥 ${esc(x.hot)}</div>` : ''}
    </div>
    <div class="yt-idea-btns"><button class="primary" data-i="${i}" data-run="1">▶ Làm video này</button>
      <button class="soft" data-i="${i}">＋ Chỉ tạo</button></div></div>`).join('');
  $$('#ytIdeas button[data-i]').forEach(b => b.onclick = () => ytCreate({idea: YT_IDEAS[+b.dataset.i]}, !!b.dataset.run));
}
$('#ytBtnIdeas').onclick = async () => {
  const b = $('#ytBtnIdeas'); b.disabled = true; const t = b.textContent; b.textContent = '⏳ AI đang tra tin bóng đá (2–5 phút)…';
  try { YT_IDEAS = (await api('/api/yt/ideas', {method: 'POST', json: {count: 6, request: $('#ytReq').value}})).ideas || []; ytDrawIdeas();
    if (!YT_IDEAS.length) alert('AI chưa đưa ra ý tưởng mới – thử lại hoặc gõ yêu cầu riêng.'); }
  finally { b.disabled = false; b.textContent = t; }
};
async function ytCreate(data, run) {
  await ytSaveSettings();
  const p = await api('/api/yt/projects', {method: 'POST', json: {...data, minutes: +$('#ytMinutes').value, run}});
  await loadList();
  ytOpen(await api(`/api/projects/${p.id}`));
}
$('#ytBtnCreate').onclick = () => { if (!$('#ytTitle').value.trim()) return alert('Gõ tiêu đề / chủ đề trước'); ytCreate({title: $('#ytTitle').value, topic: $('#ytTopic').value}, true); };
$('#ytBtnCreateOnly').onclick = () => { if (!$('#ytTitle').value.trim()) return alert('Gõ tiêu đề / chủ đề trước'); ytCreate({title: $('#ytTitle').value, topic: $('#ytTopic').value}, false); };
$('#btnYtHome').onclick = ytHome;
$('#ytBtnReading').onclick = async () => {
  const items = {};
  $('#ytReading').value.split('\n').forEach(l => { const i = l.indexOf('='); if (i > 0) { const k = l.slice(0, i).trim(), v = l.slice(i + 1).trim(); if (k && v) items[k] = v; } });
  const r = await api('/api/yt/reading', {method: 'PUT', json: {items}});
  $('#ytReadingMsg').textContent = `✅ Đã lưu ${Object.keys(r.items).length} tên`;
};
$('#ytBtnBack').onclick = ytHome;

function ytAutoPause(sc, i) {   // giống youtube.pause_after: nghỉ theo dấu câu (chỉ để hiện gợi ý)
  const s = sc[i];
  if (i >= sc.length - 1) return 1.0;
  const t = (s.text || '').trim().replace(/["”’)»]+$/, '').trim(), n = sc[i + 1];
  let d = /(…|\.\.\.)$/.test(t) ? 0.85 : t.endsWith('?') ? 0.7 : t.endsWith('!') ? 0.55 : t.endsWith('.') ? 0.45 : t.endsWith(':') ? 0.4 : /[,;–-]$/.test(t) ? 0.18 : 0.3;
  if (n.chapter !== s.chapter) d += 0.45;
  if (['question', 'choice'].includes((s.visual || {}).type) || ['question', 'choice'].includes((n.visual || {}).type)) d += 0.3;
  return d;
}
function ytStage(p) {
  const sc = p.scenes || [], y = p.yt || {};
  if (!sc.length) return 'write';
  if (!sc.every(s => s.audio && !s.audio_stale)) return 'voice';
  if (sc.some(s => (s.visual || {}).type === 'photo' && !(s.items || []).length && !s.media_error)) return 'media';
  if (!p.output) return 'render';
  if (!y.thumb_file) return 'thumb';
  if (!y.desc) return 'desc';
  return 'done';
}
function ytOpen(p) {
  YT = p; P = null;
  showOnly('#ytPage');
  $('#ytHome').classList.add('hidden'); $('#ytProj').classList.remove('hidden');
  $('#ytPTitle').value = p.title || '';
  const st = ytStage(p), idx = YT_STEPS.findIndex(x => x[0] === st), running = p.job && p.job.status === 'running';
  $('#ytSteps').innerHTML = `<button class="primary" data-s="all" ${running || st === 'done' ? 'disabled' : ''}>▶ Làm hết${st !== 'done' && idx > 0 ? ' (tiếp từ bước ' + (idx + 1) + ')' : ''}</button>`
    + YT_STEPS.map(([k, l], i) => `<button class="${i < idx || st === 'done' ? 'soft done' : i === idx ? 'soft cur' : 'soft'}" data-s="${k}" ${running ? 'disabled' : ''}>${i < idx || st === 'done' ? '✅ ' : ''}${l}</button>`).join('')
    + (p.yt_names_todo && !running ? `<button class="soft yt-names" id="ytBtnNames" title="Thêm cách đọc tên nước ngoài, chỉ đọc lại các câu có tên rồi dựng lại video">🗣️ Sửa tên đọc sai (${p.yt_names_todo} câu)</button>` : '')
    + (running ? '<button class="ghost danger" id="ytBtnStop">⏹ Dừng</button>' : '');
  $$('#ytSteps button[data-s]').forEach(b => b.onclick = async () => {
    if (b.dataset.s === 'write' && (YT.scenes || []).length && !confirm('Viết lại toàn bộ content? Content, giọng đọc và video cũ sẽ bị thay.')) return;
    await api(`/api/yt/${YT.id}/run`, {method: 'POST', json: {step: b.dataset.s}}); ytRefresh();
  });
  if ($('#ytBtnNames')) $('#ytBtnNames').onclick = async () => { await api(`/api/yt/${YT.id}/fix_names`, {method: 'POST'}); ytRefresh(); };
  if ($('#ytBtnStop')) $('#ytBtnStop').onclick = async () => { await api(`/api/yt/${YT.id}/stop`, {method: 'POST'}).catch(() => {}); ytRefresh(); };
  const y = p.yt || {};
  $('#ytVideoBox').innerHTML = p.output ? `<h3>🎬 Video</h3><video src="${ytf(p.output)}" controls preload="metadata"></video>
    <a class="btn soft" href="${ytf(p.output)}" download="${esc(p.title)}.mp4">⬇️ Tải video</a>` : '<h3>🎬 Video</h3><p class="hint">Chưa dựng video.</p>';
  const th = (y.outline || {}).thumb || y.thumb || {};
  $('#ytThumbBox').innerHTML = `<h3>🖼️ Thumbnail</h3>${y.thumb_file ? `<img src="${ytf(y.thumb_file)}" class="yt-thumb">
    <a class="btn soft" href="${ytf(y.thumb_file)}" download="thumbnail.jpg">⬇️ Tải thumbnail</a>` : '<p class="hint">Chưa có thumbnail.</p>'}
    <div class="yt-row"><input id="ytTh1" value="${esc(th.line1 || '')}" placeholder="Dòng 1 (trắng)"><input id="ytTh2" value="${esc(th.line2 || '')}" placeholder="Dòng 2 (vàng)">
    <input id="ytThWho" value="${esc(th.who || '')}" placeholder="Người trên thumbnail"></div>
    ${((y.outline || {}).thumb_options || []).length > 1 ? `<div class="yt-thopts"><span class="muted small">Phương án khác (bấm để chọn):</span>
      ${y.outline.thumb_options.map((o, i) => `<button class="soft small yt-thopt ${o.line1 === th.line1 && o.line2 === th.line2 ? 'on' : ''}" data-i="${i}">
        <b>${esc(o.line1)}</b> <b class="gold">${esc(o.line2)}</b></button>`).join('')}</div>` : ''}
    <div class="yt-row"><label class="chk"><input type="checkbox" id="ytPSubs" ${y.subs ? 'checked' : ''}> Phụ đề trên video</label>
    <label class="chk"><input type="checkbox" id="ytPAb" ${y.ab !== false ? 'checked' : ''}> Hỏi A/B cuối video</label></div>`;
  $('#ytDescBox').innerHTML = y.desc ? `<h3>📄 Mô tả YouTube <button class="soft small" id="ytCopyDesc">📋 Copy</button></h3><pre class="yt-desc">${esc(p.title)}\n\n${esc(y.desc)}</pre>`
    : '<h3>📄 Mô tả YouTube</h3><p class="hint">Có sau khi dựng video.</p>';
  $$('#ytThumbBox .yt-thopt').forEach(b => b.onclick = async () => {
    const o = y.outline.thumb_options[+b.dataset.i];
    await api(`/api/yt/${YT.id}`, {method: 'PUT', json: {thumb: {line1: o.line1, line2: o.line2, who: $('#ytThWho').value}}});
    await api(`/api/yt/${YT.id}/run`, {method: 'POST', json: {step: 'thumb'}}).catch(() => {});   // làm lại thumbnail luôn
    ytRefresh();
  });
  if ($('#ytCopyDesc')) $('#ytCopyDesc').onclick = () => navigator.clipboard.writeText(`${p.title}\n\n${y.desc}`).then(() => alert('Đã copy mô tả'));
  const sc = p.scenes || [];
  const total = sc.reduce((a, s) => a + (s.duration || (s.text || '').length / 15), 0);
  $('#ytSceneMeta').textContent = sc.length ? `${sc.length} cảnh · ≈ ${(total / 60).toFixed(1)} phút` : '';
  $('#ytUpManyBox').innerHTML = sc.length ? `<label class="soft small yt-upbtn ${running ? 'disabled' : ''}" title="Chọn nhiều file giọng cùng lúc: tool xếp file theo tên (1, 2, 3… hoặc s001, s002…) rồi gắn lần lượt vào các câu">📤 Tải nhiều file giọng
      <input type="file" id="ytUpMany" class="hidden" multiple accept="audio/*,.mp3,.wav,.m4a,.aac,.ogg,.opus,.flac,.webm,.mp4" ${running ? 'disabled' : ''}></label>
    bắt đầu từ câu <select id="ytUpFrom">${sc.map(s => `<option>${s.id}</option>`).join('')}</select>
    <span class="muted small">${sc.filter(s => s.audio_src === 'upload').length ? `· 📤 ${sc.filter(s => s.audio_src === 'upload').length} câu dùng giọng tải lên` : ''}</span>` : '';
  $('#ytScenes').innerHTML = sc.length ? sc.map((s, i) => {
    const v = s.visual || {};      // content kể liền 1 mạch: không tiêu đề chương / đoạn
    const img = (s.items || [])[0];
    return `<div class="yt-scene" data-id="${s.id}">
      <div class="yt-sc-side">${img ? `<img src="${ytf(img.file)}">` : `<div class="yt-vis">${YT_VIS[v.type] || v.type || ''}</div>`}
        <div class="muted small">${s.id}${s.duration ? ' · ' + s.duration.toFixed(1) + 's' : ''}${s.audio_stale ? ' · ⚠️ cần đọc lại' : ''}${s.media_error ? ' · ⚠️ ' + esc(s.media_error) : ''}</div>
        <label class="yt-pause" title="Nghỉ bao lâu sau câu này (giây). Để trống = tự động theo dấu câu">⏸ nghỉ sau
          <input class="yt-pause-in" type="number" min="0" max="3" step="0.05" value="${s.pause ?? ''}" placeholder="${ytAutoPause(sc, i).toFixed(2)}"> s</label>
        ${s.audio ? `<audio src="${ytf(s.audio)}${s.audio_src === 'upload' ? '?t=' + (s.duration || 0) : ''}" controls preload="none"></audio>` : ''}
        ${s.audio_src === 'upload' ? `<div class="yt-upmark" title="${esc(s.audio_file || '')}">📤 Giọng tải lên <button class="linkish yt-updrop" title="Bỏ file này, dùng giọng của tool">↩ bỏ</button></div>` : ''}
        <button class="soft small yt-reread" ${running ? 'disabled' : ''} title="Lưu lời thoại này rồi chỉ đọc lại đúng câu này (bằng giọng của tool)">🎙️ Đọc lại câu này</button>
        <label class="soft small yt-upbtn ${running ? 'disabled' : ''}" title="Giọng đọc làm ở nơi khác (ElevenLabs, CapCut, tự thu…): mp3, wav, m4a…">📤 Tải giọng câu này
          <input type="file" class="yt-upfile hidden" accept="audio/*,.mp3,.wav,.m4a,.aac,.ogg,.opus,.flac,.webm,.mp4" ${running ? 'disabled' : ''}></label></div>
      <div class="grow"><textarea class="yt-text" rows="2">${esc(s.text)}</textarea>
        <details><summary>${YT_VIS[v.type] || v.type} · lời máy đọc / dữ liệu hình</summary>
          <textarea class="yt-tts" rows="2" placeholder="Lời máy đọc (số viết thành chữ)">${esc(s.tts || '')}</textarea>
          <textarea class="yt-visual mono" rows="4">${esc(JSON.stringify(v))}</textarea></details></div></div>`;
  }).join('') : '<p class="hint">Chưa có content – bấm ✍️ Viết content (hoặc ▶ Làm hết).</p>';
  $$('#ytScenes .yt-upfile').forEach(inp => inp.onchange = async () => {
    const f = inp.files[0], id = inp.closest('.yt-scene').dataset.id;
    if (!f) return;
    const fd = new FormData(); fd.append('file', f);
    inp.closest('label').firstChild.textContent = '⏳ Đang tải… ';
    try { await api(`/api/yt/${YT.id}/audio/${id}`, {method: 'POST', body: fd}); }
    catch (e) { alert('⚠️ ' + (e.message || e)); }
    ytRefresh();
  });
  $$('#ytScenes .yt-updrop').forEach(b => b.onclick = async () => {
    if (!confirm('Bỏ file giọng tải lên của câu này? Câu này sẽ cần 🎙️ đọc lại bằng giọng của tool.')) return;
    await api(`/api/yt/${YT.id}/audio/${b.closest('.yt-scene').dataset.id}`, {method: 'DELETE'});
    ytRefresh();
  });
  if ($('#ytUpMany')) $('#ytUpMany').onchange = async () => {
    const fs = [...$('#ytUpMany').files].sort((a, b) => a.name.localeCompare(b.name, undefined, {numeric: true}));
    $('#ytUpMany').value = '';
    if (!fs.length) return;
    const start = Math.max(0, sc.findIndex(s => s.id === $('#ytUpFrom').value));
    const pairs = fs.slice(0, sc.length - start).map((f, k) => [sc[start + k], f]);
    if (!confirm(`Gắn ${pairs.length} file vào ${pairs.length} câu liên tiếp, từ câu ${pairs[0][0].id} (xếp file theo tên):\n`
      + pairs.slice(0, 8).map(([s, f]) => `${s.id} ← ${f.name}`).join('\n') + (pairs.length > 8 ? '\n…' : '')
      + (fs.length > pairs.length ? `\n⚠️ Thừa ${fs.length - pairs.length} file (hết câu) → bỏ qua.` : ''))) return;
    let ok = 0;
    const errs = [];
    for (const [i, [s, f]] of pairs.entries()) {
      $('#ytSceneMeta').textContent = `📤 Đang tải ${i + 1}/${pairs.length}: ${s.id} ← ${f.name}`;
      const fd = new FormData(); fd.append('file', f);
      try { await api(`/api/yt/${YT.id}/audio/${s.id}`, {method: 'POST', body: fd}); ok++; }
      catch (e) { errs.push(`${s.id}: ${e.message || e}`); }
    }
    alert(`📤 Đã gắn ${ok}/${pairs.length} file giọng` + (errs.length ? '\n⚠️ ' + errs.slice(0, 5).join('\n') : ''));
    ytRefresh();
  };
  $$('#ytScenes .yt-reread').forEach(b => b.onclick = async () => {
    const e = b.closest('.yt-scene'), id = e.dataset.id;
    const one = {id, text: e.querySelector('.yt-text').value, tts: e.querySelector('.yt-tts').value, pause: e.querySelector('.yt-pause-in').value};
    try { one.visual = JSON.parse(e.querySelector('.yt-visual').value); } catch {}
    b.disabled = true; b.textContent = '⏳ Đang đọc…';
    await api(`/api/yt/${YT.id}`, {method: 'PUT', json: {scenes: [one]}});
    await api(`/api/yt/${YT.id}/tts`, {method: 'POST', json: {only: [id]}});
    ytRefresh();
  });
  ytVoiceUI($('#ytVoiceProj'), p.voice, async v => {
    const had = (YT.scenes || []).some(s => s.audio);
    YT = await api(`/api/yt/${YT.id}`, {method: 'PUT', json: {voice: v}});
    if (had) ytRefresh();         // đổi giọng → các cảnh đánh dấu cần đọc lại, nút 🎙️ Đọc giọng sáng lên
  }, async () => {
    if (!confirm('Trả giọng của video này về mặc định (giọng mẫu trống, "nam, trẻ, cao độ vừa", tốc độ 1.0)?'
      + ((YT.scenes || []).some(s => s.audio) ? '\nCác câu đã đọc sẽ cần 🎙️ Đọc giọng lại.' : ''))) return;
    YT = await api(`/api/yt/${YT.id}`, {method: 'PUT', json: {voice: {}}});
    ytRefresh();
  });
  ytShowJob(p.job);
  clearInterval(ytTimer);
  if (running) ytTimer = setInterval(ytPoll, 2000);
}
function ytShowJob(j) {
  const box = $('#ytJob');
  if (!j || j.status === 'idle') return box.classList.add('hidden');
  box.classList.remove('hidden'); box.classList.toggle('err', j.status === 'error'); box.classList.toggle('done', j.status === 'done');
  $('#ytJobBar').style.width = Math.round((j.progress || 0) * 100) + '%';
  const lines = j.log || [], last = (lines[lines.length - 1] || '').replace(/^\[[\d:]+\]\s*/, '');
  $('#ytJobLast').textContent = j.status === 'error' ? '⚠️ ' + (j.error || last) : last || 'Đang chạy...';
  $('#ytJobLog').textContent = lines.join('\n'); $('#ytJobLog').scrollTop = 1e9;
}
async function ytPoll() {
  if (!YT) return clearInterval(ytTimer);
  const id = YT.id, j = await api(`/api/projects/${id}/job`);
  if (!YT || YT.id !== id) return;
  ytShowJob(j);
  if (j.status !== 'running') { clearInterval(ytTimer); ytRefresh(); loadList(); }
}
async function ytRefresh() { if (YT) ytOpen(await api(`/api/projects/${YT.id}`)); }
$('#ytBtnSave').onclick = async () => {
  if (!YT) return;
  const scenes = $$('#ytScenes .yt-scene').map(e => {
    const o = {id: e.dataset.id, text: e.querySelector('.yt-text').value, tts: e.querySelector('.yt-tts').value, pause: e.querySelector('.yt-pause-in').value};
    try { o.visual = JSON.parse(e.querySelector('.yt-visual').value); } catch { alert(`⚠️ Cảnh ${o.id}: dữ liệu hình không đúng JSON → giữ bản cũ`); }
    return o;
  });
  await api(`/api/yt/${YT.id}`, {method: 'PUT', json: {title: $('#ytPTitle').value, scenes, subs: $('#ytPSubs').checked, ab: $('#ytPAb').checked,
    thumb: {line1: $('#ytTh1').value, line2: $('#ytTh2').value, who: $('#ytThWho').value}}});
  ytRefresh(); loadList();
};


// ---- 🎙️ giọng đọc YouTube: chọn giọng mẫu (nghe thử) / upload giọng mới / mô tả giọng – giống TikTok
let YT_VLIB = null;
async function ytVoiceLib(force) {
  if (!YT_VLIB || force) { YT_VLIB = await api('/api/voices'); VOICE_LIB = YT_VLIB.voices || []; }
  return YT_VLIB;
}
async function ytVoiceUI(box, voice, onSave, onReset) {
  const lib = await ytVoiceLib(), v = voice || {}, mode = v.mode === 'design' ? 'design' : 'clone';
  const cur = (v.instruct || 'male, young adult, moderate pitch').split(',').map(x => x.trim());
  const sel = (k, arr, label) => `<select data-d="${k}">${arr.map(x => `<option value="${esc(x)}" ${cur.includes(x) ? 'selected' : ''}>${esc(x || label)}</option>`).join('')}</select>`;
  const d = lib.design || {};
  box.innerHTML = `<div class="mode-cards">
      <label class="radio mode"><input type="radio" name="${box.id}_m" value="clone" ${mode === 'clone' ? 'checked' : ''}><b>🎤 Giọng mẫu</b><small>Nhân bản từ file bạn upload. Tự nhiên, ổn định nhất.</small></label>
      <label class="radio mode"><input type="radio" name="${box.id}_m" value="design" ${mode === 'design' ? 'checked' : ''}><b>🎛️ Mô tả giọng</b><small>Tự chọn giới tính, tuổi, cao độ.</small></label></div>
    <div class="sub yt-vclone ${mode === 'clone' ? '' : 'hidden'}">
      <select class="yt-vsel"><option value="">— chọn giọng mẫu —</option>${(lib.voices || []).map(x => `<option ${x.name === v.voice ? 'selected' : ''}>${esc(x.name)}</option>`).join('')}</select>
      <audio class="yt-vprev" controls></audio>
      <details class="upload"><summary>＋ Upload giọng mẫu mới</summary>
        <div class="grid2"><div><label>Tên giọng</label><input class="yt-vname" placeholder="VD: nam_mien_bac"></div>
          <div><label>File giọng (3–10 giây, rõ, không nhạc nền)</label><input class="yt-vfile" type="file" accept="audio/*,video/*"></div></div>
        <label>Lời trong file giọng <span class="opt">(để trống thì tool tự nghe)</span></label><input class="yt-vtext">
        <button class="soft yt-vup">⬆ Upload</button></details></div>
    <div class="sub yt-vdesign ${mode === 'design' ? '' : 'hidden'}">${sel('g', d.gender || [], '')}${sel('a', d.age || [], '')}${sel('p', d.pitch || [], '')}</div>
    <p class="hint">⚠️ Giọng mẫu nên là <b>giọng tiếng Việt</b> (đọc rõ, không nhạc nền). Với “Mô tả giọng”, tool tạo giọng ở cảnh đầu rồi dùng đúng giọng đó cho cả video.</p>
    <label class="range-label">Tốc độ đọc: <b class="yt-spv">${(+v.speed || 1).toFixed(2)}</b>x</label>
    <input class="yt-speed" type="range" min="0.8" max="1.3" step="0.05" value="${+v.speed || 1}">
    ${onReset ? '<p><button class="ghost small yt-vreset">↺ Đặt lại giọng về mặc định</button></p>' : ''}`;
  if (onReset) box.querySelector('.yt-vreset').onclick = onReset;
  const q = s => box.querySelector(s);
  const prev = () => { const x = (lib.voices || []).find(x => x.name === q('.yt-vsel').value); q('.yt-vprev').src = x ? `/library/voices/${encodeURIComponent(x.file)}` : ''; };
  const read = () => ({mode: box.querySelector(`input[name=${box.id}_m]:checked`).value, voice: q('.yt-vsel').value,
    instruct: ['g', 'a', 'p'].map(k => q(`[data-d=${k}]`)?.value).filter(Boolean).join(', '), speed: +q('.yt-speed').value});
  const save = () => onSave(read());
  prev();
  box.querySelectorAll(`input[name=${box.id}_m]`).forEach(r => r.onchange = () => {
    const m = read().mode; q('.yt-vclone').classList.toggle('hidden', m !== 'clone'); q('.yt-vdesign').classList.toggle('hidden', m !== 'design');
    save();
  });
  q('.yt-vsel').onchange = () => { prev(); save(); };
  box.querySelectorAll('[data-d]').forEach(s => s.onchange = save);
  q('.yt-speed').oninput = () => { q('.yt-spv').textContent = (+q('.yt-speed').value).toFixed(2); };
  q('.yt-speed').onchange = save;
  q('.yt-vup').onclick = async () => {
    const file = q('.yt-vfile').files[0], name = q('.yt-vname').value.trim();
    if (!file || !name) return alert('Nhập tên và chọn file giọng');
    const fd = new FormData(); fd.append('name', name); fd.append('ref_text', q('.yt-vtext').value); fd.append('file', file);
    const r = await api('/api/voices', {method: 'POST', body: fd});
    await ytVoiceLib(true);
    const nv = {...read(), mode: 'clone', voice: r.name};
    await onSave(nv);
    ytVoiceUI(box, nv, onSave);
  };
}

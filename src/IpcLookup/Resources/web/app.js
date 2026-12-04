/* IPCFind 前端逻辑：数据由宿主程序通过 /versions、/data/<version> 提供 */

const $q = document.getElementById('q');
const $ver = document.getElementById('ver');
const $list = document.getElementById('list');
const $count = document.getElementById('count');
const $detail = document.getElementById('detail');
const $dtlvl = document.getElementById('dtlvl');
const $footer = document.getElementById('footer');
const $verSub = document.getElementById('ver-sub');

let DATA = [];              // [ipc, point, name]
const CACHE = {};           // version -> { rows, version, count }
let filtered = [], sel = -1, selIdxInData = -1;
const PAGE = 300;           // 每次追加的条数，滚到底自动续加
let shown = 0;
const DEMO = 'A01B3/08';    // 空查询时的演示项：3 点组

const ICON_COPY = '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="9" y="9" width="11" height="11" rx="2.2"/><path d="M5 15V6a2 2 0 0 1 2-2h9"/></svg>';
const ICON_OK = '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M4.5 12.5l5 5L19.5 6.5"/></svg>';

const depthOf = p => (p || '').length;
const lvlLabel = d => (d === 0 ? '0 点组' : d + ' 点组');
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const escAttr = s => esc(s).replace(/"/g, '&quot;');
const smallClass = ipc => (ipc || '').split('/')[0].slice(0, 4);

/* ---------- 复制 ---------- */

function btnHtml(text, extraClass)
{
  if (!text) return '';
  return '<button type="button" class="copy ' + (extraClass || '') + '" data-copy="' +
         escAttr(text) + '" title="复制">' + ICON_COPY + '</button>';
}

function legacyCopy(text)
{
  try
  {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.left = '-9999px';
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand('copy');
    ta.remove();
    return ok;
  }
  catch (e) { return false; }
}

async function doCopy(text, btn)
{
  if (!text) return;
  let ok = false;
  try
  {
    if (navigator.clipboard && navigator.clipboard.writeText)
    {
      await navigator.clipboard.writeText(text);
      ok = true;
    }
  }
  catch (e) { ok = false; }
  if (!ok) ok = legacyCopy(text);
  if (!ok) return;

  btn.classList.add('done');
  btn.innerHTML = ICON_OK;
  clearTimeout(btn._t);
  btn._t = setTimeout(() => {
    btn.classList.remove('done');
    btn.innerHTML = ICON_COPY;
  }, 1000);
}

/* 捕获阶段处理，避免点复制时同时选中/跳转该行 */
function onCopyClick(e)
{
  const b = e.target && e.target.closest ? e.target.closest('.copy') : null;
  if (!b) return;
  e.preventDefault();
  e.stopPropagation();
  doCopy(b.dataset.copy || '', b);
}

$list.addEventListener('click', onCopyClick, true);
$detail.addEventListener('click', onCopyClick, true);

/* 点选中行：只改右侧详情，不重建列表 */
$list.addEventListener('click', e =>
{
  const li = e.target && e.target.closest ? e.target.closest('li[data-k]') : null;
  if (!li) return;
  const k = Number(li.dataset.k);
  if (!Number.isNaN(k)) select(k);
});

/* ---------- 数据装载 ---------- */

function applyMeta(m)
{
  if ($verSub) $verSub.textContent = m.version ? m.version + ' 版' : '';
  $footer.textContent = '数据集：IPC ' + m.version + '，共 ' + m.count.toLocaleString() + ' 条（内置离线数据）';
}

async function loadVersion(v)
{
  if (CACHE[v]) { DATA = CACHE[v].rows; applyMeta(CACHE[v]); refresh(); return; }
  $count.textContent = '载入中…';
  const res = await fetch('/data/' + encodeURIComponent(v));
  if (!res.ok) throw new Error('版本 ' + v + ' 的数据不可用');
  const ds = await res.json();
  if (!ds.records || !ds.records.length) throw new Error('版本 ' + v + ' 没有记录');
  DATA = ds.records.map(r => [r.ipc || '', r.point || '', r.name || '']);
  CACHE[v] = { rows: DATA, version: ds.version || v, count: ds.records.length };
  applyMeta(CACHE[v]);
  refresh();
}

async function boot()
{
  try
  {
    const versions = await (await fetch('/versions')).json();
    $ver.innerHTML = '';
    versions.forEach(v => {
      const op = document.createElement('option');
      op.value = v; op.textContent = v + ' 版';
      $ver.appendChild(op);
    });
    await loadVersion(versions[0]);
  }
  catch (e)
  {
    $count.textContent = '载入失败';
    $list.innerHTML = '<li class="empty"><span>' + esc(e.message) + '</span></li>';
    $footer.textContent = '数据集载入失败：' + e.message;
  }
}

/* ---------- 搜索 ---------- */

function match(q)
{
  const s = q.trim().toUpperCase();
  if (!s) return DATA.map((r, i) => i).filter(i => DATA[i][0]);
  const byCode = [], byName = [];
  for (let i = 0; i < DATA.length; i++)
  {
    const ipc = DATA[i][0], name = DATA[i][2];
    if (ipc && ipc.toUpperCase().indexOf(s) >= 0) byCode.push(i);
    else if ((name || '').toUpperCase().indexOf(s) >= 0) byName.push(i);
  }
  return byCode.concat(byName);
}

function makeItem(k, on)
{
  const di = filtered[k];
  const ipc = DATA[di][0], point = DATA[di][1], name = DATA[di][2];
  const li = document.createElement('li');
  li.dataset.k = k;
  if (on) li.className = 'on';
  const d = depthOf(point);
  const codeHtml = ipc
    ? '<span class="codecell"><span class="code">' + esc(ipc) + '</span>' + btnHtml(ipc) + '</span>' +
      '<span class="lvl d' + d + '">' + (d === 0 ? '0' : Array(d).fill('.').join('')) + '</span>'
    : '<span class="codecell"><span class="code ghost">组标题</span></span>';
  li.innerHTML = codeHtml + '<span class="nmcell"><span class="nm">' +
                 esc(name || '（无名称）') + '</span>' + btnHtml(name) + '</span>';
  return li;
}

function updateCount()
{
  $count.textContent = filtered.length > shown
    ? '已显示 ' + shown + ' / ' + filtered.length.toLocaleString()
    : filtered.length.toLocaleString() + ' 条';
}

/* 追加下一批；列表滚动到底部时自动调用 */
function appendMore()
{
  if (shown >= filtered.length) return false;
  const end = Math.min(filtered.length, shown + PAGE);
  const frag = document.createDocumentFragment();
  for (let k = shown; k < end; k++) frag.appendChild(makeItem(k, k === sel));
  $list.appendChild(frag);
  shown = end;
  updateCount();
  return true;
}

/* 确保第 k 条已经渲染出来（键盘跳转或默认演示项在很靠后时需要） */
function ensureVisible(k)
{
  while (shown <= k && shown < filtered.length) appendMore();
}

function resetList()
{
  $list.innerHTML = '';
  $list.scrollTop = 0;
  shown = 0;
}

function render()
{
  resetList();
  if (!filtered.length)
  {
    $list.innerHTML = '<li class="empty"><span>没有匹配的分类号或名称，试试更短的关键词</span></li>';
    $count.textContent = '0 条';
    return;
  }
  appendMore();
}

/* ---------- 上点组链 ---------- */

function ancestors(di)
{
  const ipc = DATA[di][0], point = DATA[di][1];
  const d = depthOf(point), sc = smallClass(ipc);
  const chain = [{ idx: di, d }];
  let want = d - 1;
  for (let i = di - 1; i >= 0 && want >= 0; i--)
  {
    const ip = DATA[i][0], pt = DATA[i][1];
    if (!ip) continue;
    if (smallClass(ip) !== sc) break;      // 越出本小类即停止
    if (ip.indexOf('/') < 0) continue;     // 跳过部/大类/小类标题，只取号码
    if (depthOf(pt) === want) { chain.unshift({ idx: i, d: want }); want--; }
  }
  return chain;
}

function treeHtml(chain)
{
  let html = '<div class="tree">';
  chain.forEach((n, i) => {
    const cur = i === chain.length - 1;
    if (i > 0) html += '<div class="link"></div>';
    const code = DATA[n.idx][0], name = DATA[n.idx][2] || '（无名称）';
    html += '<div class="node' + (cur ? ' cur' : '') + '" data-idx="' + n.idx + '">' +
            '<div class="row1"><span class="tag">' + n.d + ' 点组</span>' +
            '<span class="ncode">' + esc(code) + '</span>' + btnHtml(code) + '</div>' +
            '<div class="nrow"><span class="nname">' + esc(name) + '</span>' + btnHtml(name) + '</div>' +
            '</div>';
  });
  return html + '</div>';
}

function bindNodes()
{
  $detail.querySelectorAll('.node').forEach(el => {
    el.onclick = () => jump(el.dataset.idx);
  });
}

function select(k)
{
  sel = k; selIdxInData = filtered[k];
  ensureVisible(k);
  const items = $list.children;
  for (let i = 0; i < items.length; i++)
    if (items[i].dataset && items[i].dataset.k !== undefined)
      items[i].classList.toggle('on', Number(items[i].dataset.k) === k);

  const ipc = DATA[selIdxInData][0];
  const point = DATA[selIdxInData][1];
  const name = DATA[selIdxInData][2];

  /* 无号码的组标题：显示它下辖首号的归属链 */
  if (!ipc)
  {
    let nx = -1;
    for (let i = selIdxInData + 1; i < DATA.length; i++) { if (DATA[i][0]) { nx = i; break; } }
    $dtlvl.textContent = '组标题';
    let html = '<div class="dt-head"><span class="dt-code" style="font-size:19px">' + esc(name) + '</span>' +
               btnHtml(name, 'show') + '</div>' +
               '<div class="dt-name-row"><span class="dt-name">无号码的组标题（导引标题），本身不是分类号</span></div>';
    if (nx >= 0)
      html += '<div class="dt-meta"><span class="chip">下辖首号 <b>' + esc(DATA[nx][0]) + '</b></span>' +
              '<span class="mtitle">该组的 0 点组归属链</span></div>' + treeHtml(ancestors(nx));
    $detail.innerHTML = html;
    bindNodes();
    return;
  }

  const d = depthOf(point);
  $dtlvl.textContent = lvlLabel(d);
  $detail.innerHTML =
    '<div class="dt-head"><span class="dt-code">' + esc(ipc) + '</span>' + btnHtml(ipc, 'show') + '</div>' +
    '<div class="dt-name-row"><span class="dt-name">' + esc(name || '（无名称）') + '</span>' +
    btnHtml(name, 'show') + '</div>' +
    '<div class="dt-meta"><span class="chip">层级 <b>' + d + '</b> 点组</span>' +
    '<span class="mtitle">' +
      (d === 0 ? '本级为 0 点组（大组），没有上级点组' : '上点组链 · 0 点组 → ' + d + ' 点组') +
    '</span></div>' + treeHtml(ancestors(selIdxInData));
  bindNodes();
}

function jump(dataIdx)
{
  const k = filtered.indexOf(Number(dataIdx));
  if (k >= 0) { sel = k; select(k); scrollToSel(); }
}

function scrollToSel()
{
  const li = $list.children[sel];
  if (li && li.scrollIntoView) li.scrollIntoView({ block: 'nearest' });
}

function refresh()
{
  filtered = match($q.value);
  sel = filtered.length ? 0 : -1;
  if (!filtered.length)
  {
    render();
    $detail.innerHTML = '<div class="empty">没有匹配结果</div>';
    $dtlvl.textContent = '—';
    return;
  }
  if (!$q.value.trim())
  {
    const di = DATA.findIndex(r => r[0] === DEMO);
    const k = filtered.indexOf(di);
    if (k >= 0) sel = k;
  }
  render();
  select(sel);
  scrollToSel();
}

/* ---------- 事件 ---------- */

let timer;
$q.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(refresh, 90); });
$q.addEventListener('keydown', e => {
  if (e.key === 'ArrowDown') {
    e.preventDefault();
    if (sel < filtered.length - 1) { sel++; ensureVisible(sel); select(sel); scrollToSel(); }
  }
  if (e.key === 'ArrowUp') {
    e.preventDefault();
    if (sel > 0) { sel--; select(sel); scrollToSel(); }
  }
  if (e.key === 'Escape') { $q.value = ''; refresh(); }
  if (e.key === 'Enter') e.preventDefault();
});

/* 滚到列表底部自动续加下一批 */
$list.addEventListener('scroll', () => {
  if ($list.scrollTop + $list.clientHeight >= $list.scrollHeight - 60) appendMore();
});

$ver.addEventListener('change', async () => {
  const v = $ver.value;
  if (!v) return;
  try { await loadVersion(v); $q.focus(); }
  catch (e) { $count.textContent = '载入失败'; $footer.textContent = e.message; }
});

/* Ctrl+F / F3 聚焦搜索框 */
window.addEventListener('keydown', e => {
  if ((e.ctrlKey && e.key.toLowerCase() === 'f') || e.key === 'F3') { e.preventDefault(); $q.focus(); $q.select(); }
});

boot().then(() => { $q.value = ''; $q.focus(); });

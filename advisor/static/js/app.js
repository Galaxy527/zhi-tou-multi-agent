(() => {
  const $ = (id) => document.getElementById(id);

  const COLOR = {
    success: { text: 'text-semanticSuccess', border: 'border-semanticSuccess/40', bg: 'bg-semanticSuccess/10', stroke: '#27a644', glow: 'glow-buy' },
    warning: { text: 'text-semanticWarning', border: 'border-semanticWarning/40', bg: 'bg-semanticWarning/10', stroke: '#c9a227', glow: 'glow-hold' },
    danger: { text: 'text-semanticDanger', border: 'border-semanticDanger/40', bg: 'bg-semanticDanger/10', stroke: '#c9372d', glow: 'glow-sell' },
    muted: { text: 'text-inkMuted', border: 'border-hairline', bg: 'bg-surface2', stroke: '#8a8f98', glow: '' },
  };

  const POLL_MS = 1500;
  const STAGE_ORDER = ['data', 'tech', 'fund', 'risk', 'pm'];

  let analyzing = false;
  let lastResult = null;
  let searchTimer = null;
  let pollTimer = null;

  function showToast(msg, isError = true) {
    const el = $('toast');
    if (!el) return;
    el.textContent = msg;
    el.classList.remove('hidden', 'opacity-0');
    el.classList.toggle('bg-semanticDanger/90', isError);
    el.classList.toggle('bg-primary/90', !isError);
    setTimeout(() => el.classList.add('opacity-0'), 3200);
    setTimeout(() => el.classList.add('hidden'), 3600);
  }

  function setAnalyzeProgress(stage, message, progress, stagesDone = []) {
    const stageEl = $('analyze-stage');
    const bar = $('analyze-progress-bar');
    if (stageEl && message) stageEl.textContent = message;
    if (bar) bar.style.width = `${Math.max(0, Math.min(100, progress || 0))}%`;

    document.querySelectorAll('.analyze-step').forEach((node) => {
      const key = node.getAttribute('data-step');
      const dot = node.querySelector('span');
      const active = stage === key || stagesDone.includes(key);
      const done = stagesDone.includes(key);
      node.classList.toggle('text-primary', active);
      node.classList.toggle('text-inkTertiary', !active);
      if (dot) {
        dot.className = `block w-2 h-2 rounded-full mx-auto mb-1 ${
          done ? 'bg-semanticSuccess' : active ? 'bg-primary pulse-soft' : 'bg-surface3'
        }`;
      }
    });
  }

  function resetAnalyzeProgress() {
    setAnalyzeProgress('', 'AI 分析中，请稍候…', 0, []);
  }

  function setLoading(on) {
    analyzing = on;
    const overlay = $('loading-overlay');
    const btnAnalyze = $('btn-analyze');
    const btnReanalyze = $('btn-reanalyze');
    if (overlay) overlay.classList.toggle('hidden', !on);
    if (!on) resetAnalyzeProgress();
    [btnAnalyze, btnReanalyze].forEach((b) => {
      if (!b) return;
      b.disabled = on;
      b.classList.toggle('opacity-50', on);
      b.classList.toggle('cursor-not-allowed', on);
    });
    document.querySelectorAll('[data-agent-card]').forEach((card) => {
      card.classList.toggle('opacity-40', on);
    });
  }

  async function api(path, opts = {}) {
    const res = await fetch(path, {
      headers: { 'Content-Type': 'application/json', ...(opts.headers || {}) },
      ...opts,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || res.statusText);
    return data;
  }

  function renderTables(status) {
    const ready = $('tables-ready');
    const container = $('tables-container');
    const lastSync = $('last-sync');
    const version = $('data-version');
    if (ready) ready.textContent = status.tables_ready || '';
    if (lastSync) lastSync.textContent = status.last_sync_human || '';
    if (version) version.textContent = status.version || '';
    if (!container) return;
    container.innerHTML = (status.tables || [])
      .map(
        (t) => `
      <div class="flex items-center justify-between py-1.5" data-table="${t.name}">
        <div class="flex items-center gap-2.5">
          <div class="w-6 h-6 rounded bg-surface2 border border-hairline flex items-center justify-center">
            <svg class="w-3 h-3 text-semanticSuccess" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M5 13l4 4L19 7"/></svg>
          </div>
          <div>
            <div class="text-xs font-medium text-ink">${t.name}</div>
            <div class="text-[10px] text-inkTertiary">${t.label}</div>
          </div>
        </div>
        <div class="flex items-center gap-2">
          <div class="w-16 h-1.5 bg-surface3 rounded-full overflow-hidden">
            <div class="h-full bg-semanticSuccess rounded-full" style="width: ${t.progress}%"></div>
          </div>
          <span class="text-[10px] font-mono text-inkSubtle">${t.progress}%</span>
        </div>
      </div>`
      )
      .join('');
  }

  function colorFor(c) {
    return COLOR[c] || COLOR.muted;
  }

  function renderStock(stock) {
    $('stock-avatar').textContent = stock.avatar || stock.name?.[0] || '?';
    $('stock-name').textContent = stock.name;
    $('stock-code').textContent = stock.ts_code;
    const demoEl = $('stock-demo-label');
    if (demoEl) {
      if (stock.demo_label) {
        demoEl.textContent = stock.demo_label;
        demoEl.classList.remove('hidden');
        demoEl.classList.toggle('bg-semanticSuccess/15', stock.demo_label.includes('看多'));
        demoEl.classList.toggle('text-semanticSuccess', stock.demo_label.includes('看多'));
        demoEl.classList.toggle('bg-semanticDanger/15', stock.demo_label.includes('看空'));
        demoEl.classList.toggle('text-semanticDanger', stock.demo_label.includes('看空'));
      } else {
        demoEl.classList.add('hidden');
      }
    }
    $('stock-price').textContent = `¥${Number(stock.price).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
    const pct = Number(stock.pct_chg);
    const pctEl = $('stock-pct');
    pctEl.textContent = `${pct >= 0 ? '+' : ''}${pct.toFixed(2)}%`;
    pctEl.className = `text-sm font-medium flex items-center gap-1 ${pct >= 0 ? 'text-semanticSuccess' : 'text-semanticDanger'}`;
    $('stock-time').textContent = stock.updated_at || '';
    $('stock-industry').textContent = `${stock.industry}行业`;
    $('stock-mcap').textContent = `市值 ${stock.market_cap}`;
  }

  function renderDecision(decision) {
    const c = colorFor(decision.color);
    const badge = $('decision-badge');
    const box = $('decision-box');
    badge.textContent = decision.label;
    badge.className = `text-5xl font-black font-display tracking-tighter ${c.text}`;
    box.className = `w-32 h-32 rounded-2xl border-2 flex items-center justify-center ${c.bg} ${c.border} ${c.glow}`;
    const conf = decision.confidence || 0;
    $('confidence-value').textContent = conf;
    $('confidence-subtitle').textContent = decision.subtitle || '';
    const ring = $('confidence-ring');
    const circumference = 2 * Math.PI * 56;
    ring.setAttribute('stroke', c.stroke);
    ring.setAttribute('stroke-dasharray', String(circumference));
    ring.setAttribute('stroke-dashoffset', String(circumference * (1 - conf / 100)));
  }

  function renderAgentCard(key, agent) {
    const card = document.querySelector(`[data-agent-card="${key}"]`);
    if (!card) return;
    const c = colorFor(agent.color);
    const verdict = card.querySelector('[data-field="verdict"]');
    const summary = card.querySelector('[data-field="summary"]');
    if (verdict) {
      verdict.textContent = agent.verdict;
      verdict.className = `text-sm font-bold ${c.text}`;
    }
    if (summary) summary.textContent = agent.summary;
    card.classList.remove('opacity-40');
  }

  function renderPm(pm) {
    const reasons = $('pm-reasons');
    if (reasons) {
      reasons.textContent = pm.reasons_text || (pm.reasons || []).join('，');
    }
    const risk = $('pm-risk');
    if (risk) risk.textContent = pm.risk_warning || '';
  }

  function renderResult(data) {
    lastResult = data;
    renderStock(data.stock);
    renderDecision(data.decision);
    ['tech', 'fund', 'risk', 'data'].forEach((k) => {
      if (data.agents?.[k]) renderAgentCard(k, data.agents[k]);
    });
    renderPm(data.pm);
  }

  async function loadDataStatus() {
    try {
      const status = await api('/api/data/status');
      renderTables(status);
    } catch (e) {
      console.warn('data status', e);
    }
  }

  function stopPolling() {
    if (pollTimer) {
      clearInterval(pollTimer);
      pollTimer = null;
    }
  }

  function pollTask(taskId) {
    return new Promise((resolve, reject) => {
      const tick = async () => {
        try {
          const status = await api(`/api/analyze/${taskId}`);
          setAnalyzeProgress(
            status.stage,
            status.message,
            status.progress,
            status.stages_done || []
          );
          if (status.status === 'completed') {
            stopPolling();
            resolve(status.result);
          } else if (status.status === 'failed') {
            stopPolling();
            reject(new Error(status.error || '分析失败'));
          }
        } catch (e) {
          stopPolling();
          reject(e);
        }
      };
      void tick();
      pollTimer = setInterval(() => void tick(), POLL_MS);
    });
  }

  async function runAnalyze() {
    if (analyzing) return;
    const query = ($('search-input')?.value || '').trim() || '600519';
    setLoading(true);
    resetAnalyzeProgress();
    try {
      const started = await api('/api/analyze', {
        method: 'POST',
        body: JSON.stringify({ query }),
      });
      const data = await pollTask(started.task_id);
      renderResult(data);
    } catch (e) {
      showToast(e.message || '分析失败');
    } finally {
      stopPolling();
      setLoading(false);
    }
  }

  function hideSuggestions() {
    const box = $('search-suggestions');
    if (box) {
      box.classList.add('hidden');
      box.innerHTML = '';
    }
  }

  async function showSuggestions(q) {
    const box = $('search-suggestions');
    if (!box) return;
    if (!q || q.length < 1) {
      hideSuggestions();
      return;
    }
    try {
      const { results } = await api(`/api/stocks/search?q=${encodeURIComponent(q)}`);
      if (!results?.length) {
        hideSuggestions();
        return;
      }
      box.innerHTML = results
        .slice(0, 8)
        .map(
          (r) => `
        <button type="button" class="w-full text-left px-3 py-2 text-sm hover:bg-surface2 flex justify-between gap-2" data-code="${r.ts_code}" data-name="${r.name}">
          <span class="text-ink">${r.name}</span>
          <span class="text-inkTertiary font-mono text-xs">${r.ts_code}</span>
        </button>`
        )
        .join('');
      box.classList.remove('hidden');
      box.querySelectorAll('button').forEach((btn) => {
        btn.addEventListener('click', () => {
          const input = $('search-input');
          if (input) input.value = btn.getAttribute('data-code') || btn.getAttribute('data-name') || '';
          hideSuggestions();
        });
      });
    } catch {
      hideSuggestions();
    }
  }

  async function shareReport() {
    if (!lastResult) {
      showToast('请先完成一次分析');
      return;
    }
    try {
      const data = await api('/api/reports/share', {
        method: 'POST',
        body: JSON.stringify({ report: lastResult }),
      });
      const url = data.url || `${window.location.origin}${data.path}`;
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(url);
        showToast('分享链接已复制到剪贴板', false);
      } else {
        showToast(`分享链接：${url}`, false);
      }
    } catch (e) {
      showToast(e.message || '分享失败');
    }
  }

  async function openSettings() {
    const modal = $('settings-modal');
    const body = $('settings-body');
    if (!modal || !body) return;
    modal.classList.remove('hidden');
    body.textContent = '加载中…';
    try {
      const health = await api('/api/health');
      const h = health.hermes || {};
      body.innerHTML = `
        <div><span class="text-inkSubtle">Hermes Home</span><br>${h.hermes_home || '-'}</div>
        <div><span class="text-inkSubtle">Provider</span><br>${h.provider || '-'}</div>
        <div><span class="text-inkSubtle">Model</span><br>${h.model || '-'}</div>
        <div><span class="text-inkSubtle">API 状态</span><br>${h.ready ? '<span class="text-semanticSuccess">已就绪</span>' : `<span class="text-semanticDanger">${h.error || '未配置'}</span>`}</div>
      `;
    } catch (e) {
      body.textContent = e.message || '加载失败';
    }
  }

  function init() {
    $('btn-analyze')?.addEventListener('click', runAnalyze);
    $('btn-reanalyze')?.addEventListener('click', runAnalyze);
    $('btn-sync')?.addEventListener('click', async () => {
      try {
        const status = await api('/api/data/sync', { method: 'POST' });
        renderTables(status);
        showToast('数据已刷新', false);
      } catch (e) {
        showToast(e.message || '同步失败');
      }
    });
    const searchInput = $('search-input');
    searchInput?.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        hideSuggestions();
        runAnalyze();
      }
      if (e.key === 'Escape') hideSuggestions();
    });
    searchInput?.addEventListener('input', (e) => {
      clearTimeout(searchTimer);
      const q = e.target.value.trim();
      searchTimer = setTimeout(() => void showSuggestions(q), 250);
    });
    document.addEventListener('click', (e) => {
      if (!e.target.closest('#search-input') && !e.target.closest('#search-suggestions')) {
        hideSuggestions();
      }
    });
    $('btn-share')?.addEventListener('click', () => void shareReport());
    $('btn-export')?.addEventListener('click', () => showToast('导出 PDF 功能即将推出', false));
    $('btn-settings')?.addEventListener('click', () => void openSettings());
    $('btn-settings-close')?.addEventListener('click', () => $('settings-modal')?.classList.add('hidden'));
    $('settings-modal')?.addEventListener('click', (e) => {
      if (e.target.id === 'settings-modal') $('settings-modal').classList.add('hidden');
    });

    loadDataStatus();
    if (searchInput) searchInput.value = '600519';
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();

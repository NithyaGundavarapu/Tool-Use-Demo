/* app.js — Frontend logic for Claude Tool-Use Demo */

const API = '';   // same origin — FastAPI serves both API and frontend

// ─────────────────────────────────────────────
// Init
// ─────────────────────────────────────────────

document.addEventListener('DOMContentLoaded', () => {
  checkHealth();
  loadTools();
});

async function checkHealth() {
  const dot   = document.getElementById('status-dot');
  const label = document.getElementById('status-label');
  try {
    const r = await fetch(`${API}/api/health`);
    const d = await r.json();
    if (d.status === 'ok') {
      dot.className   = 'status-dot ok';
      label.textContent = `Connected  ${d.api_key_preview}`;
    } else {
      dot.className   = 'status-dot err';
      label.textContent = 'API error';
    }
  } catch {
    dot.className   = 'status-dot err';
    label.textContent = 'Cannot reach backend';
  }
}

async function loadTools() {
  const list = document.getElementById('tool-list');
  try {
    const r = await fetch(`${API}/api/tools`);
    const d = await r.json();
    list.innerHTML = '';

    const icons = {
      get_weather:          '🌤',
      calculate:            '🧮',
      web_search:           '🔍',
      get_stock_price:      '📈',
      convert_currency:     '💱',
      get_current_datetime: '🕐',
    };

    d.tools.forEach(t => {
      const li = document.createElement('li');
      li.className = 'tool-item';
      li.innerHTML = `
        <span class="tool-dot"></span>
        <div>
          <div class="tool-name">${icons[t.name] || '🔧'} ${t.name}</div>
          <div class="tool-desc">${t.description.split('.')[0]}</div>
        </div>`;
      list.appendChild(li);
    });
  } catch {
    list.innerHTML = '<li class="tool-item" style="color:#ef4444">Failed to load tools</li>';
  }
}

// ─────────────────────────────────────────────
// UI helpers
// ─────────────────────────────────────────────

function setQuery(text) {
  const inp = document.getElementById('user-input');
  inp.value = text;
  autoResize(inp);
  inp.focus();
}

function autoResize(el) {
  el.style.height = 'auto';
  el.style.height = Math.min(el.scrollHeight, 140) + 'px';
}

function handleKey(e) {
  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage(); }
}

function clearChat() {
  const msgs = document.getElementById('messages');
  msgs.innerHTML = `
    <div class="welcome-card">
      <div class="welcome-icon">👋</div>
      <h2>Hello! I'm Claude with Tools</h2>
      <p>I can look up weather, stocks, currencies, run calculations, search the web, and more.<br>
         Try a quick demo from the sidebar or type your own question below.</p>
      <div class="welcome-chips">
        <span onclick="setQuery('Weather in Tokyo?')">🌤 Weather</span>
        <span onclick="setQuery('Stock price of AAPL?')">📈 Stocks</span>
        <span onclick="setQuery('Convert 100 USD to EUR')">💱 Currency</span>
        <span onclick="setQuery('What time is it in Tokyo?')">🕐 Time</span>
      </div>
    </div>`;
}

function setLoading(on) {
  const btn  = document.getElementById('send-btn');
  const bar  = document.getElementById('status-bar');
  const inp  = document.getElementById('user-input');
  btn.disabled = on;
  inp.disabled = on;
  bar.style.display = on ? 'flex' : 'none';
}

function setStatus(text) {
  document.getElementById('status-bar-text').textContent = text;
}

function scrollBottom() {
  const msgs = document.getElementById('messages');
  msgs.scrollTop = msgs.scrollHeight;
}

// ─────────────────────────────────────────────
// Build DOM elements
// ─────────────────────────────────────────────

function createUserBubble(text) {
  const row = document.createElement('div');
  row.className = 'msg-row user';
  row.innerHTML = `
    <div class="msg-avatar">🧑</div>
    <div class="msg-body">
      <div class="msg-bubble">${escHtml(text)}</div>
    </div>`;
  return row;
}

function createAssistantRow() {
  const row = document.createElement('div');
  row.className = 'msg-row assistant';
  row.innerHTML = `
    <div class="msg-avatar">🤖</div>
    <div class="msg-body" id="assistant-body-${Date.now()}"></div>`;
  return row;
}

function createToolCard(name, input) {
  const card = document.createElement('div');
  card.className = 'tool-card';
  card.innerHTML = `
    <div class="tool-card-header" onclick="toggleCard(this)">
      <span class="tool-icon">🔧</span>
      <span class="tool-card-name">${escHtml(name)}</span>
      <span class="tool-card-label">Tool call</span>
      <span class="tool-card-arrow">▶</span>
    </div>
    <div class="tool-card-body">
      <div>
        <div class="tool-section-label">INPUT</div>
        <div class="tool-json">${escHtml(JSON.stringify(input, null, 2))}</div>
      </div>
      <div class="result-col">
        <div class="tool-section-label">RESULT</div>
        <div class="tool-json result-json">Loading...</div>
      </div>
    </div>`;
  return card;
}

function toggleCard(header) {
  const card = header.closest('.tool-card');
  card.classList.toggle('open');
}

function createErrorBubble(text) {
  const div = document.createElement('div');
  div.className = 'error-bubble';
  div.textContent = '⚠ ' + text;
  return div;
}

function escHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

// ─────────────────────────────────────────────
// Core: send message + stream response
// ─────────────────────────────────────────────

async function sendMessage() {
  const input = document.getElementById('user-input');
  const text  = input.value.trim();
  if (!text) return;

  // Show user bubble
  const msgs = document.getElementById('messages');
  // Remove welcome card if present
  const welcome = msgs.querySelector('.welcome-card');
  if (welcome) welcome.remove();

  msgs.appendChild(createUserBubble(text));
  scrollBottom();

  // Reset input
  input.value = '';
  input.style.height = 'auto';

  // Create assistant row with empty body
  const assistantRow  = createAssistantRow();
  const assistantBody = assistantRow.querySelector('[id^="assistant-body"]');
  msgs.appendChild(assistantRow);
  scrollBottom();

  setLoading(true);
  setStatus('Claude is thinking...');

  // Map: tool name -> { card element, resultDiv }
  const toolCards = {};
  let   textBubble = null;

  try {
    const resp = await fetch(`${API}/api/chat`, {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify({ message: text }),
    });

    if (!resp.ok) {
      const err = await resp.json().catch(() => ({ detail: resp.statusText }));
      assistantBody.appendChild(createErrorBubble(err.detail || 'Server error'));
      setLoading(false);
      return;
    }

    const reader  = resp.body.getReader();
    const decoder = new TextDecoder();
    let   buffer  = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop();   // keep last incomplete line

      for (const line of lines) {
        if (!line.startsWith('data: ')) continue;
        let event;
        try { event = JSON.parse(line.slice(6)); } catch { continue; }
        handleEvent(event, assistantBody, toolCards, (tb) => { textBubble = tb; });
        scrollBottom();
      }
    }
  } catch (err) {
    assistantBody.appendChild(createErrorBubble('Network error: ' + err.message));
  }

  setLoading(false);
}

function handleEvent(event, body, toolCards, setTextBubble) {
  switch (event.type) {

    case 'status':
      setStatus(event.text);
      break;

    case 'tool_start': {
      const card = createToolCard(event.name, event.input);
      body.appendChild(card);
      // Store so we can fill result later
      const key = event.name + '_' + JSON.stringify(event.input);
      toolCards[key] = card.querySelector('.result-json');
      break;
    }

    case 'tool_result': {
      const key     = event.name + '_' + JSON.stringify(event.input);
      const resDiv  = toolCards[key];
      if (resDiv) {
        resDiv.textContent = JSON.stringify(event.result, null, 2);
        // Auto-open the card so user sees the result
        const card = resDiv.closest('.tool-card');
        if (card) card.classList.add('open');
      }
      setStatus(`Got result from ${event.name} — processing...`);
      break;
    }

    case 'partial_text': {
      // Intermediate text before more tool calls
      if (!body.querySelector('.msg-bubble')) {
        const bubble = document.createElement('div');
        bubble.className = 'msg-bubble';
        body.insertBefore(bubble, body.firstChild);
        setTextBubble(bubble);
      }
      break;
    }

    case 'text': {
      // Final answer
      let bubble = body.querySelector('.msg-bubble');
      if (!bubble) {
        bubble = document.createElement('div');
        bubble.className = 'msg-bubble';
        body.insertBefore(bubble, body.firstChild);
        setTextBubble(bubble);
      }
      bubble.textContent = event.content;
      setStatus('Done!');
      break;
    }

    case 'error': {
      body.appendChild(createErrorBubble(event.text));
      break;
    }

    case 'done':
      setStatus('Ready');
      break;
  }
}

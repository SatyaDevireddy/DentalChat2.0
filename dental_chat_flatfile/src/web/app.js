async function fetchJSON(url, opts) {
  const res = await fetch(url, opts);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

async function loadMembers() {
  console.time('loadMembers');
  const members = await fetchJSON('/api/members');
  const sel = document.getElementById('memberSelect');
  sel.innerHTML = '';
  for (const m of members) {
    const opt = document.createElement('option');
    opt.value = m.id;
    opt.textContent = `${m.id} - ${m.name}`;
    sel.appendChild(opt);
  }
  console.timeEnd('loadMembers');
}

async function ask() {
  const memberId = document.getElementById('memberSelect').value;
  const query = document.getElementById('query').value;
  const payload = { memberId, query };
  const t0 = performance.now();
  try {
    const rid = (window.crypto && window.crypto.randomUUID) ? window.crypto.randomUUID() : ('rid-' + Math.random().toString(36).slice(2));
    console.log('chat.request.start', { memberId, query, rid });
    const resp = await fetchJSON('/api/chat/query', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Request-ID': rid },
      body: JSON.stringify(payload)
    });
    const dt = Math.round(performance.now() - t0);
    console.log('chat.request.end', { memberId, query, durationMs: dt, rid });
    const div = document.getElementById('response');
    div.innerHTML = '';
    const p = document.createElement('div');
    p.textContent = resp.text || '';
    div.appendChild(p);
    if (resp.fields) {
      const fields = document.createElement('div');
      fields.className = 'fields';
      fields.textContent = 'Fields: ' + JSON.stringify(resp.fields);
      div.appendChild(fields);
    }
    if (resp.sources && resp.sources.length) {
      const s = document.createElement('div');
      s.className = 'sources';
      s.textContent = 'Sources: ';
      for (const sid of resp.sources) {
        const a = document.createElement('a');
        a.href = '#';
        a.textContent = sid;
        a.onclick = async (e) => {
          e.preventDefault();
          const parts = sid.split(':');
          if (parts[0] === 'claim') {
            const fname = parts[1] + '.json';
            window.open('/api/mock-files/' + fname, '_blank');
          }
        };
        s.appendChild(a);
      }
      div.appendChild(s);
    }
    const meta = document.createElement('div');
    meta.textContent = `Model: ${resp.model || 'mock'} | ${dt} ms`;
    div.appendChild(meta);
  } catch (e) {
    console.error('chat.request.error', e);
    alert('Error: ' + e.message);
  }
}

window.addEventListener('load', () => {
  loadMembers();
  document.getElementById('askBtn').addEventListener('click', ask);
});

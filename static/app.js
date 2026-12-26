const el = id => document.getElementById(id);
const show = (id, value) => { el(id).textContent = value; };

async function api(path, data) {
  const options = data === undefined ? {} : {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)
  };
  const res = await fetch(path, options);
  const json = await res.json();
  if (!res.ok) throw new Error(json.error || 'Request failed');
  return json;
}

function link(url, label) {
  const a = document.createElement('a');
  try {
    const parsed = new URL(url);
    if (!['http:', 'https:'].includes(parsed.protocol)) throw new Error();
    a.href = parsed.href;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
  } catch { /* Leave invalid links without a destination. */ }
  a.textContent = label || url;
  return a;
}

function chooseClaim(title) {
  el('claim').value = title;
  el('review-title').value = title;
  el('claim').scrollIntoView({behavior:'smooth', block:'center'});
}

async function loadNews() {
  const data = await api('/api/news');
  el('news').replaceChildren();
  for (const item of data.items) {
    const tr = document.createElement('tr');
    const title = tr.insertCell();
    title.append(link(item.url, item.title));
    tr.insertCell().textContent = item.domain;
    tr.insertCell().textContent = item.seen_at;
    tr.insertCell().textContent = item.prediction;
    const button = document.createElement('button');
    button.textContent = 'Review';
    button.onclick = () => chooseClaim(item.title);
    tr.insertCell().append(button);
    el('news').append(tr);
  }
}

async function refresh() {
  el('refresh').disabled = true;
  show('feed-message', 'Fetching news…');
  try {
    const data = await api('/api/refresh', {});
    show('feed-message', data.message);
    await loadNews();
  } catch (e) { show('feed-message', e.message); }
  finally { el('refresh').disabled = false; }
}
el('refresh').onclick = refresh;
setInterval(() => { if (el('auto').checked) refresh(); }, 300000);

el('assess-form').onsubmit = async event => {
  event.preventDefault();
  try {
    const result = await api('/api/predict', {text:el('claim').value});
    show('prediction', 'Dataset-pattern prediction: ' + result.prediction);
  } catch (e) { show('prediction', e.message); }
};
el('factcheck').onclick = async () => {
  el('evidence').replaceChildren();
  try {
    const result = await api('/api/factchecks', {text:el('claim').value});
    if (!result.claims.length) el('evidence').textContent = 'No matching reviews returned.';
    for (const claim of result.claims) {
      const card = document.createElement('div');
      card.className = 'card';
      const p = document.createElement('p');
      p.textContent = claim.text;
      card.append(p);
      for (const review of claim.claimReview || []) {
        const row = document.createElement('p');
        row.append(link(review.url, (review.publisher?.name || 'Publisher') + ' — ' + (review.textualRating || 'Review')));
        card.append(row);
      }
      el('evidence').append(card);
    }
  } catch (e) { el('evidence').textContent = e.message; }
};

async function loadReviews() {
  const result = await api('/api/reviews');
  el('reviews').replaceChildren();
  for (const review of result.items) {
    const card = document.createElement('div');
    card.className = 'card';
    const p = document.createElement('p');
    p.textContent = review.verdict + ' · ' + review.title;
    const notes = document.createElement('p');
    notes.textContent = review.notes + ' · ' + review.reviewed_at;
    card.append(p, notes);
    if (review.evidence_url) card.append(link(review.evidence_url, 'Evidence'));
    el('reviews').append(card);
  }
}
el('review-form').onsubmit = async event => {
  event.preventDefault();
  try {
    const result = await api('/api/reviews', {title:el('review-title').value,
      verdict:el('verdict').value, evidence_url:el('evidence-url').value, notes:el('notes').value});
    show('review-message', result.message);
    await loadReviews();
  } catch (e) { show('review-message', e.message); }
};
el('posts-form').onsubmit = async event => {
  event.preventDefault();
  show('x-message', 'Searching…');
  el('posts').replaceChildren();
  try {
    const result = await api('/api/posts', {query:el('xquery').value});
    show('x-message', result.items.length + ' posts returned.');
    for (const post of result.items) {
      const card = document.createElement('div');
      card.className = 'card';
      const p = document.createElement('p');
      p.textContent = post.text;
      const button = document.createElement('button');
      button.textContent = 'Review';
      button.onclick = () => chooseClaim(post.text);
      card.append(p, link(post.url, 'Open post'), document.createTextNode(' · ' + post.prediction + ' '), button);
      el('posts').append(card);
    }
  } catch (e) { show('x-message', e.message); }
};

async function init() {
  try {
    const status = await api('/api/status');
    show('status', status.model_ready ? 'Model ready.' : 'Train the model first using the README instructions.');
    el('search-x').disabled = !status.x_enabled || !status.model_ready;
    el('factcheck').disabled = !status.factcheck_enabled;
    el('refresh').disabled = !status.model_ready;
    if (!status.factcheck_enabled) show('evidence', 'Fact-check lookup requires a Google API key.');
    await loadNews();
    await loadReviews();
  } catch (e) { show('status', e.message); }
}
init();

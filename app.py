"""Custom Flask interface and JSON API for the news monitor."""
import os
import threading
import time
from functools import lru_cache
from urllib.parse import urlsplit

import requests
from flask import Flask, jsonify, render_template, request

from core import (MODEL, fetch_news, fetch_posts, load_model, predict, read_articles,
                  read_reviews, related_fact_checks, save_articles, save_review)

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 32 * 1024
poll_lock = threading.Lock()
last_poll = None


@lru_cache(maxsize=1)
def get_model():
    if not MODEL.exists():
        raise FileNotFoundError('Train the model with train.py first.')
    return load_model()


def body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def error(message, status=400):
    return jsonify(error=message), status


@app.get('/')
def home():
    return render_template('index.html')


@app.get('/api/status')
def status():
    return jsonify(model_ready=MODEL.exists(),
                   x_enabled=bool(os.environ.get('X_BEARER_TOKEN')),
                   factcheck_enabled=bool(os.environ.get('GOOGLE_FACTCHECK_API_KEY')))


@app.get('/api/news')
def news():
    return jsonify(items=read_articles())


@app.post('/api/refresh')
def refresh():
    global last_poll
    if not MODEL.exists():
        return error('Train the model with train.py first.', 503)
    with poll_lock:
        if last_poll is not None and time.monotonic() - last_poll < 300:
            return jsonify(message='Feed refreshed recently. Showing saved results.', added=0)
        try:
            articles = fetch_news()
            added = save_articles(articles, get_model())
            last_poll = time.monotonic()
            return jsonify(message=f'Fetched {len(articles)} headlines; added {added}.', added=added)
        except (requests.RequestException, ValueError) as exc:
            return error(f'News feed unavailable: {exc}', 502)


@app.post('/api/predict')
def assess():
    title = body().get('text', '')
    if not isinstance(title, str) or not title.strip() or len(title) > 10000:
        return error('Enter text up to 10,000 characters.')
    try:
        return jsonify(prediction=predict(get_model(), title))
    except FileNotFoundError as exc:
        return error(str(exc), 503)


@app.post('/api/posts')
def posts():
    query = body().get('query', '(Iran OR Iranian) (US OR "United States") lang:en -is:retweet')
    if not isinstance(query, str) or not query.strip() or len(query) > 500:
        return error('Enter a valid X search query.')
    if not os.environ.get('X_BEARER_TOKEN'):
        return error('X API credentials are not configured.', 503)
    try:
        model = get_model()
        items = fetch_posts(query)
        return jsonify(items=[dict(p, prediction=predict(model, p['text']),
                                   url=f"https://x.com/i/web/status/{p['id']}") for p in items])
    except FileNotFoundError as exc:
        return error(str(exc), 503)
    except (requests.RequestException, ValueError):
        return error('X search failed. Check API access and usage limits.', 502)


@app.post('/api/factchecks')
def factchecks():
    text = body().get('text', '')
    if not isinstance(text, str) or not text.strip() or len(text) > 1000:
        return error('Enter a claim up to 1,000 characters.')
    if not os.environ.get('GOOGLE_FACTCHECK_API_KEY'):
        return error('Fact-check API key is not configured.', 503)
    try:
        return jsonify(claims=related_fact_checks(text))
    except requests.RequestException:
        return error('Fact-check lookup failed. Check API access.', 502)


@app.get('/api/reviews')
def reviews():
    return jsonify(items=read_reviews())


@app.post('/api/reviews')
def review():
    data = body()
    title = str(data.get('title', '')).strip()
    verdict = data.get('verdict')
    url = str(data.get('evidence_url', '')).strip()
    notes = str(data.get('notes', '')).strip()
    if not title or len(title) > 10000 or verdict not in ('Supported', 'Refuted', 'Unverified'):
        return error('Provide a claim and a valid review verdict.')
    if url and (urlsplit(url).scheme not in ('http', 'https') or not urlsplit(url).netloc):
        return error('Evidence must be an HTTP or HTTPS URL.')
    if verdict != 'Unverified' and (not url or not notes):
        return error('Supported or Refuted reviews require an evidence URL and notes.')
    save_review(title, verdict, url, notes)
    return jsonify(message='Review saved.')


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=False)

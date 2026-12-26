"""Live news collection, model inference and evidence lookup."""
import hashlib
import html
import os
import sqlite3
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import joblib
import requests

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / 'artifacts' / 'headline_model.joblib'
DB = ROOT / 'artifacts' / 'monitor.sqlite3'
GDELT = 'https://api.gdeltproject.org/api/v2/doc/doc'
FACTCHECK = 'https://factchecktools.googleapis.com/v1alpha1/claims:search'
DEFAULT_QUERY = '(Iran OR Iranian) ("United States" OR "U.S." OR US OR America) sourcelang:english'


def fetch_news(query=DEFAULT_QUERY, limit=50):
    """Fetch indexed headlines. Callers must handle network and service errors."""
    response = requests.get(GDELT, params={
        'query': query, 'mode': 'ArtList', 'format': 'json',
        'maxrecords': min(250, max(1, int(limit))), 'sort': 'DateDesc',
        'timespan': '24h',
    }, timeout=35)
    response.raise_for_status()
    payload = response.json()
    return [dict(a, title=html.unescape(a['title'])) for a in payload.get('articles', [])
            if a.get('title') and a.get('url')]


def fetch_posts(query='(Iran OR Iranian) (US OR "United States") lang:en -is:retweet'):
    """Optional X recent search. Requires an authorized bearer token."""
    token = os.environ.get('X_BEARER_TOKEN')
    if not token:
        raise ValueError('Set X_BEARER_TOKEN to enable X search.')
    response = requests.get('https://api.x.com/2/tweets/search/recent',
        headers={'Authorization': f'Bearer {token}'},
        params={'query': query, 'max_results': 10, 'tweet.fields': 'created_at'}, timeout=30)
    response.raise_for_status()
    return response.json().get('data', [])


def load_model():
    # Only load the artifact created locally by train.py.
    return joblib.load(MODEL)


def predict(model, title):
    if not title.strip():
        raise ValueError('A headline is required.')
    label = int(model.predict([title.strip()])[0])
    return 'Real-like' if label == 1 else 'Fake-like'


def related_fact_checks(claim):
    key = os.environ.get('GOOGLE_FACTCHECK_API_KEY')
    if not key:
        return []
    response = requests.get(FACTCHECK, params={
        'key': key, 'query': claim, 'languageCode': 'en', 'pageSize': 5,
    }, timeout=25)
    response.raise_for_status()
    return response.json().get('claims', [])


def canonical_url(url):
    parts = urlsplit(url)
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path, parts.query, ''))


def save_articles(articles, model):
    DB.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB) as con:
        con.execute('''CREATE TABLE IF NOT EXISTS articles (
            id TEXT PRIMARY KEY, title TEXT, url TEXT, domain TEXT,
            seen_at TEXT, collected_at TEXT, prediction TEXT)''')
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc).isoformat()
        added = 0
        for article in articles:
            url = canonical_url(article['url'])
            if urlsplit(url).scheme not in ('http', 'https'):
                continue
            key = hashlib.sha256(url.encode()).hexdigest()
            cur = con.execute('INSERT OR IGNORE INTO articles VALUES (?,?,?,?,?,?,?)',
                (key, article['title'], url, article.get('domain', ''),
                 article.get('seendate', ''), now, predict(model, article['title'])))
            added += cur.rowcount
    return added


def read_articles():
    if not DB.exists():
        return []
    with sqlite3.connect(DB) as con:
        exists = con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='articles'").fetchone()
        if not exists:
            return []
        con.row_factory = sqlite3.Row
        return [dict(row) for row in con.execute(
            'SELECT * FROM articles ORDER BY collected_at DESC LIMIT 1000')]


def save_review(title, verdict, evidence_url, notes):
    """Store a human review separately from the model prediction."""
    from datetime import datetime, timezone
    DB.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB) as con:
        con.execute('''CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY, title TEXT NOT NULL, verdict TEXT NOT NULL,
            evidence_url TEXT, notes TEXT, reviewed_at TEXT NOT NULL)''')
        con.execute('INSERT INTO reviews (title, verdict, evidence_url, notes, reviewed_at) VALUES (?,?,?,?,?)',
                    (title, verdict, evidence_url, notes, datetime.now(timezone.utc).isoformat()))


def read_reviews():
    if not DB.exists():
        return []
    with sqlite3.connect(DB) as con:
        exists = con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='reviews'").fetchone()
        if not exists:
            return []
        con.row_factory = sqlite3.Row
        return [dict(row) for row in con.execute('SELECT * FROM reviews ORDER BY id DESC LIMIT 200')]

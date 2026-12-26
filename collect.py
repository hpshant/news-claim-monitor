"""Run a periodic, near-real-time GDELT monitor after training."""
import argparse
import time
from datetime import datetime, timezone
import requests
from core import DEFAULT_QUERY, fetch_news, load_model, save_articles


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--query', default=DEFAULT_QUERY)
    parser.add_argument('--interval', type=int, default=300, help='Seconds between polls, minimum 60')
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    if args.interval < 60:
        parser.error('interval must be at least 60 seconds')
    model = load_model()
    while True:
        try:
            articles = fetch_news(args.query)
            added = save_articles(articles, model)
            print(datetime.now(timezone.utc).isoformat(), f'fetched={len(articles)} added={added}', flush=True)
        except (requests.RequestException, ValueError) as exc:
            print(f'Collection failed: {exc}', flush=True)
            if args.once:
                raise SystemExit(1)
        if args.once:
            break
        time.sleep(args.interval)


if __name__ == '__main__':
    main()

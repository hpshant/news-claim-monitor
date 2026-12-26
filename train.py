"""Train a headline-style baseline from the supplied Fake.csv and True.csv."""
import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

ROOT = Path(__file__).resolve().parent


def prepare_data(fake_path, true_path):
    frames = []
    for path, label in [(fake_path, 0), (true_path, 1)]:
        frame = pd.read_csv(path, usecols=['title'])
        frame['label'] = label
        frames.append(frame)
    df = pd.concat(frames, ignore_index=True).dropna(subset=['title'])
    df['title'] = df['title'].astype(str).str.strip()
    df['key'] = df['title'].str.lower().str.replace(r'\s+', ' ', regex=True)
    df = df[df['key'].str.len() > 0]
    # Drop titles whose normalized form occurs in both classes.
    counts = df.groupby('key')['label'].nunique()
    df = df[df['key'].isin(counts[counts == 1].index)].drop_duplicates('key')
    return df[['title', 'label']].reset_index(drop=True)


def train(fake_path, true_path, max_rows=0):
    df = prepare_data(fake_path, true_path)
    if max_rows:
        if max_rows < 10:
            raise ValueError('--max-rows must be 0 or at least 10')
        if len(df) > max_rows:
            df, _ = train_test_split(df, train_size=max_rows, stratify=df['label'], random_state=42)
    X_train, X_test, y_train, y_test = train_test_split(
        df['title'], df['label'], test_size=0.2, stratify=df['label'], random_state=42)
    model = Pipeline([
        ('tfidf', TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=30000,
                                  sublinear_tf=True)),
        ('svm', LinearSVC(class_weight='balanced', random_state=42)),
    ])
    model.fit(X_train, y_train)
    pred = model.predict(X_test)
    report = {
        'task': 'Headline dataset-label prediction; not factual verification',
        'split': 'Stratified random holdout after exact normalized-title deduplication',
        'train_rows': len(X_train), 'test_rows': len(X_test),
        'accuracy': accuracy_score(y_test, pred),
        'classification_report': classification_report(y_test, pred, labels=[0, 1],
            target_names=['Fake-like', 'Real-like'], output_dict=True, zero_division=0),
        'confusion_matrix_labels_0_1': confusion_matrix(y_test, pred, labels=[0, 1]).tolist(),
    }
    out = ROOT / 'artifacts'
    out.mkdir(exist_ok=True)
    joblib.dump(model, out / 'headline_model.joblib')
    (out / 'metrics.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))
    return model, report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--fake', required=True, type=Path)
    parser.add_argument('--true', required=True, type=Path)
    parser.add_argument('--max-rows', type=int, default=0,
                        help='Optional stratified cap for a faster demonstration')
    args = parser.parse_args()
    train(args.fake, args.true, args.max_rows)

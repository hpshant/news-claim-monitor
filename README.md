# US–Iran News Claim Monitor

A custom web application for collecting recent news and optional X posts, predicting dataset labels, and recording evidence-based human reviews. Built with Python, Flask, HTML, CSS, JavaScript, SQLite, Pandas and scikit-learn. No Streamlit is used.

## What the labels mean

**Fake-like** and **Real-like** are predictions of patterns in Fake.csv and True.csv. They cannot establish the truth of a current claim. A human can record Supported, Refuted or Unverified after checking evidence. The original datasets do not contain verified labels for current US–Iran claims.

## Project structure

- app.py — Flask routes and local web server
- core.py — GDELT and X collection, inference, fact-check lookup and SQLite
- train.py — training and evaluation
- collect.py — optional background polling
- templates/index.html, static/ — custom web interface
- Project_Walkthrough.ipynb — explained notebook workflow
- tests/ — offline unit tests

## Setup on Windows

Install Python 3.11 or 3.12 with the Python launcher. Extract the project and open PowerShell in its folder.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Train using the original CSV files. Change the path if needed.

```powershell
$data = 'C:\Users\Prashant\OneDrive\Desktop\Data science internship projects\project 2 -Fake-News-Detection'
.\.venv\Scripts\python.exe train.py --fake "$data\Fake.csv" --true "$data\True.csv"
.\.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:5000 in your browser. For faster training, add `--max-rows 10000` to the training command. Training writes a local model and metrics to artifacts/. Only load model files you trust.

## Use the application

1. Click Fetch latest news to retrieve recent English-language GDELT headlines matching the US–Iran query. GDELT indexing can lag publication and queries can include unrelated results.
2. Enable the five-minute refresh checkbox for polling while the page is open. The server limits successful feed refreshes to once per five minutes.
3. Select Review on a headline, or paste text into Assess a claim. The model produces a dataset-pattern prediction.
4. Open the source and check the exact claim against independent evidence. Save a human verdict with notes and an evidence URL. Supported and Refuted require both.
5. Search recent X posts if an authorized token is configured. Posts are displayed for the current session and are not stored in SQLite.

For continuous collection without a browser, run the following in a separate terminal.

```powershell
.\.venv\Scripts\python.exe collect.py --interval 300
```

Use Ctrl+C to stop. `collect.py --once` performs one poll. Headlines are deduplicated by URL and stored in artifacts/monitor.sqlite3. Restart the server and collector after retraining. Existing stored predictions retain their original values.

## Optional API credentials

Set these in the PowerShell session used to launch the app. Do not commit keys.

```powershell
$env:X_BEARER_TOKEN = 'YOUR_AUTHORIZED_X_BEARER_TOKEN'
$env:GOOGLE_FACTCHECK_API_KEY = 'YOUR_GOOGLE_FACTCHECK_API_KEY'
```

X search requires developer access and may incur usage charges. Search is triggered by clicking Search X. Fact-check search sends the entered claim to Google only when Search fact checks is clicked. A related review needs a human to confirm the claim match. No results do not establish truth or falsity.

## Training and evaluation

The original notebook used 500 rows, truncated article bodies and fitted TF-IDF before the split. This extension trains on titles to match the live feed, removes exact normalized duplicate titles and conflicting labels, then splits into stratified training and test sets. A pipeline fits TF-IDF on training data only and trains a class-balanced Linear SVM. The holdout report includes accuracy, precision, recall, F1 and a confusion matrix.

Random holdout scores can be optimistic because of publisher style, near duplicates and topic differences. Posts differ from headlines, making X predictions especially experimental. Evaluate on independently labeled, later-dated claims and unseen publishers before claiming real-world accuracy. Keep unverified claims separate from factual verdicts. No current conflict ground truth is supplied.

## Notebook and tests

```powershell
.\.venv\Scripts\python.exe -m jupyter notebook Project_Walkthrough.ipynb
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Run the notebook from this folder and adjust its data paths if needed.

## Interview talking points

- TF-IDF represents word and bigram importance in a sparse matrix.
- A pipeline prevents vocabulary leakage and keeps training and inference consistent.
- Precision and recall show different error costs. A confusion matrix exposes both types of mistakes.
- A model can learn source style instead of truth. Evidence review is a separate step.
- Production improvements include time-based evaluation, publisher holdouts, drift monitoring and independent claim labels.

## API documentation

- GDELT — https://gdeltproject.org/data.html
- X recent search — https://docs.x.com/x-api/posts/search-posts-recent
- Google Fact Check — https://developers.google.com/fact-check/tools/api/reference/rest/v1alpha1/claims/search

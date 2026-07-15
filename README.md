# Fake News Identifier

A rule-based (no machine learning) fake news detector with a Flask
backend and a modern, responsive white/blue frontend.

## How it works

The backend scores an article on 8 independent signals:

| Signal                     | Real weight | Fake weight |
|-----------------------------|:-----------:|:-----------:|
| Clickbait phrasing           |     +10 (if absent) |     +20 (if present) |
| Emotional / sensational words|     +10 (if absent) |     +15 (if present) |
| Excessive punctuation (!!!/???) | +5 (if absent) |     +10 (if present) |
| ALL CAPS shouting             |     +5 (if absent) |     +10 (if present) |
| Trusted source                |     +20 (if matched) | +10 (if not matched) |
| Supporting evidence            |     +15 (if found) |     +10 (if absent) |
| Publication date               |     +5 (if found) |     +5 (if absent) |
| Grammar / writing quality      |     +10 (if clean) |     +10 (if issues found) |

Whichever total (Real vs. Fake) is higher decides the verdict, and the
confidence percentage is the winning score's share of the combined total
(clamped between 51% and 98%, since a rule-based system should never
claim full certainty).

## Setup

```bash
cd fake-news-identifier
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Then open **http://127.0.0.1:5000** in your browser.

## Project structure

```
fake-news-identifier/
├── app.py                  # Flask backend + all scoring logic
├── requirements.txt
├── templates/
│   └── index.html          # Page structure
└── static/
    ├── css/style.css       # White/blue theme, animations, responsiveness
    └── js/script.js        # Form handling, progress bar, result rendering
```

## Notes

- This is a **heuristic / educational** tool, not a fact-checking service.
- No external APIs or ML models are used — every decision traces back
  to a specific, commented rule in `app.py`.

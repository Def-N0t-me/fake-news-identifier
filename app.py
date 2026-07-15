"""
Fake News Identifier - Flask Backend
=====================================

This is a RULE-BASED (not machine learning) fake news detector.
It looks at several independent signals in a headline/article and
turns each one into points for a "Real Score" or a "Fake Score".

The two scores are then combined into:
    - a final verdict   ("Likely Real News" / "Likely Fake News")
    - a confidence %    (how lopsided the scores are)
    - a list of reasons (why the program decided what it decided)

Nothing here is random - the same input will always produce the
same output, because every decision is driven by explicit rules.

The file is split into small, single-purpose functions so it stays
readable for beginners:

    clean_text()                -> normalizes text for analysis
    find_clickbait_words()      -> looks for clickbait phrases
    find_emotional_words()      -> looks for sensational/emotional words
    find_excessive_punctuation()-> looks for "!!!", "???", etc.
    check_capitalization()      -> looks for ALL CAPS SHOUTING
    check_trusted_source()      -> checks the source against a known list
    check_evidence_phrases()    -> looks for signs of real evidence
    check_publication_date()    -> looks for a real-looking date
    check_grammar_quality()     -> very simple grammar/style heuristics
    calculate_scores()          -> combines everything using WEIGHTS
"""

import re
from flask import Flask, request, jsonify, render_template

app = Flask(__name__)


# ============================================================
# 1. WEIGHTS
# ------------------------------------------------------------
# Every signal below is worth a different number of points,
# because not all signals are equally trustworthy.
# A trusted source is a much stronger signal than "no excessive
# punctuation", for example. Keeping the weights in one place
# makes the scoring system easy to tune later.
# ============================================================

REAL_WEIGHTS = {
    # A known, reputable outlet is one of the strongest real-news signals.
    "trusted_source": 20,
    # Articles that cite data, studies, or named sources are more credible.
    "evidence_found": 15,
    # Calm, factual wording (i.e. NOT emotionally charged) suggests real news.
    "neutral_language": 10,
    # Clean grammar and sentence structure suggest a professional writer/editor.
    "good_grammar": 10,
    # A headline that isn't clickbait-y suggests real, informative journalism.
    "no_clickbait": 10,
    # Not shouting in ALL CAPS suggests a calmer, more professional tone.
    "no_excessive_caps": 5,
    # Normal punctuation (no "!!!" or "???") suggests a measured tone.
    "no_excessive_punctuation": 5,
    # A real, parsable publication date suggests transparency/traceability.
    "date_found": 5,
}

FAKE_WEIGHTS = {
    # Clickbait phrasing ("You won't believe...") is a classic fake-news tell.
    "clickbait": 20,
    # Heavy emotional/sensational language is used to provoke shares, not inform.
    "emotional_language": 15,
    # "!!!" / "???" spam is a strong marker of sensationalized writing.
    "excessive_punctuation": 10,
    # WORDS IN ALL CAPS mimic shouting and are common in fake/sensational posts.
    "all_caps": 10,
    # No recognizable, reputable source is a red flag (though not proof alone).
    "no_trusted_source": 10,
    # No evidence, data, or named sources makes claims hard to verify.
    "no_evidence": 10,
    # Poor grammar/spelling is common in low-effort or rushed fake content.
    "poor_grammar": 10,
    # No date at all makes an article harder to verify/trace.
    "no_date": 5,
}


# ============================================================
# 2. TEXT CLEANING
# ============================================================

def clean_text(text):
    """
    Normalize text for analysis:
    - Guarantees we always work with a string (never None)
    - Collapses repeated whitespace
    - Strips leading/trailing whitespace

    Returns the cleaned text. The ORIGINAL casing is preserved
    on purpose, because some checks (like ALL CAPS detection)
    need to know the original letter case.
    """
    if not text:
        return ""
    text = str(text)
    text = re.sub(r"\s+", " ", text)  # collapse multiple spaces/newlines
    return text.strip()


# ============================================================
# 3. CLICKBAIT DETECTION
# ============================================================

CLICKBAIT_PHRASES = [
    "you won't believe", "you wont believe", "won't believe what",
    "this is why", "this will make you", "will blow your mind",
    "what happens next", "number 7 will", "shocking truth",
    "the reason will surprise you", "doctors hate", "one weird trick",
    "click here", "must see", "goes viral", "breaks the internet",
    "gone wrong", "gone sexual", "top 10", "you'll never guess",
    "we bet you", "here's why", "the truth about", "secret they don't want",
    "before it's too late", "share before", "outrage as", "slams",
    "destroys", "epic fail", "instantly regret", "changed forever",
]


def find_clickbait_words(headline, article):
    """
    Search the headline (weighted more heavily, since clickbait is
    mostly a headline problem) and the article for known clickbait
    phrases.

    Returns a list of the specific phrases that were found.
    """
    found = []
    headline_lower = headline.lower()
    article_lower = article.lower()

    for phrase in CLICKBAIT_PHRASES:
        if phrase in headline_lower or phrase in article_lower:
            found.append(phrase)

    return found


# ============================================================
# 4. EMOTIONAL / SENSATIONAL LANGUAGE
# ============================================================

EMOTIONAL_WORDS = [
    "outrageous", "terrifying", "devastating", "heartbreaking", "explosive",
    "chaos", "disaster", "miracle", "unbelievable", "horrifying",
    "shocking", "bombshell", "furious", "slammed", "blasted",
    "meltdown", "panic", "nightmare", "catastrophe", "scandal",
    "insane", "crazy", "unreal", "epic", "brutal", "savage",
    "heartless", "evil", "monster", "hero", "villain", "betrayal",
]


def find_emotional_words(text):
    """
    Scan the text word-by-word for known emotionally charged /
    sensational words. Real news tends to favor neutral, factual
    language over words designed to provoke a strong reaction.

    Returns a list of the emotional words found (duplicates removed).
    """
    text_lower = text.lower()
    words_found = []

    for word in EMOTIONAL_WORDS:
        # \b ensures we match whole words only (e.g. not "hero" inside "heroic")
        if re.search(r"\b" + re.escape(word) + r"\b", text_lower):
            words_found.append(word)

    return words_found


# ============================================================
# 5. EXCESSIVE PUNCTUATION
# ============================================================

def find_excessive_punctuation(text):
    """
    Looks for runs of repeated "!" or "?" (e.g. "!!!", "???", "!?!?"),
    which are common in sensational, low-quality writing and rare in
    professionally edited news articles.

    Returns the list of matched punctuation runs.
    """
    matches = re.findall(r"[!?]{2,}", text)
    return matches


# ============================================================
# 6. ALL CAPS / SHOUTING DETECTION
# ============================================================

def check_capitalization(text):
    """
    Finds words that are written in ALL CAPS (3+ letters, so we don't
    flag short acronyms like "US" or "TV" too aggressively... though
    common acronyms are still allowed through a small allow-list).

    Returns the list of ALL CAPS words found.
    """
    allow_list = {"CEO", "USA", "FBI", "CIA", "NASA", "WHO", "UN", "UK", "US", "AI"}
    words = re.findall(r"\b[A-Z]{3,}\b", text)
    shouting_words = [w for w in words if w not in allow_list]
    return shouting_words


# ============================================================
# 7. TRUSTED SOURCE CHECK
# ============================================================

TRUSTED_SOURCES = [
    "bbc", "reuters", "associated press", " ap ", "npr", "the new york times",
    "new york times", "the guardian", "guardian", "the wall street journal",
    "wall street journal", "bloomberg", "cnn", "al jazeera", "the washington post",
    "washington post", "abc news", "cbs news", "nbc news", "pbs", "the economist",
    "financial times", "time magazine", "usa today", "the times", "afp",
]


def check_trusted_source(source):
    """
    Compares the (optional) source field against a list of widely
    recognized, reputable news organizations.

    Returns True if the source matches a known trusted outlet.
    Note: this is a simple allow-list, NOT a judgment that other
    sources are automatically untrustworthy.
    """
    if not source:
        return False

    source_lower = f" {source.lower().strip()} "
    for trusted in TRUSTED_SOURCES:
        if trusted.strip() in source_lower:
            return True
    return False


# ============================================================
# 8. EVIDENCE DETECTION
# ============================================================

EVIDENCE_PHRASES = [
    "according to", "study shows", "study found", "research shows",
    "researchers found", "data shows", "statistics show", "sources say",
    "officials said", "officials say", "confirmed by", "reported by",
    "published in", "peer-reviewed", "survey found", "according to police",
    "according to officials", "the report states", "cited", "documents show",
    "spokesperson said", "in a statement",
]


def check_evidence_phrases(text):
    """
    Looks for phrasing that typically accompanies real, verifiable
    reporting (citing sources, studies, officials, or data).

    Returns the list of evidence phrases found.
    """
    text_lower = text.lower()
    found = [phrase for phrase in EVIDENCE_PHRASES if phrase in text_lower]

    # A percentage figure ("42%") or a number followed by "percent" is
    # also a common sign of data-backed reporting.
    if re.search(r"\d+(\.\d+)?\s*(%|percent)", text_lower):
        found.append("statistical figure (%)")

    return found


# ============================================================
# 9. PUBLICATION DATE DETECTION
# ============================================================

MONTHS = (
    "january|february|march|april|may|june|july|august|"
    "september|october|november|december|"
    "jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec"
)

DATE_PATTERNS = [
    r"\b\d{4}-\d{2}-\d{2}\b",                         # 2026-07-15
    r"\b\d{1,2}/\d{1,2}/\d{2,4}\b",                    # 07/15/2026
    rf"\b(?:{MONTHS})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}\b",  # July 15, 2026
    rf"\b\d{{1,2}}\s+(?:{MONTHS})\.?,?\s+\d{{4}}\b",   # 15 July 2026
]


def check_publication_date(text):
    """
    Tries to find a real-looking publication date in the text using
    a few common date formats. Presence of a genuine date makes a
    story easier to verify and cross-check.

    Returns the matched date string, or None if no date was found.
    """
    text_lower = text.lower()
    for pattern in DATE_PATTERNS:
        match = re.search(pattern, text_lower)
        if match:
            return match.group(0)
    return None


# ============================================================
# 10. GRAMMAR / WRITING QUALITY (simple heuristics only)
# ============================================================

def check_grammar_quality(text):
    """
    A lightweight, rule-based estimate of writing quality. This is
    NOT a real grammar checker - it just looks for a few common
    warning signs seen in low-effort or rushed writing:

        - sentences that don't start with a capital letter
        - stretched-out words ("sooooo", "reallyyyy")
        - very short overall text (too little to judge, but still risky)
        - a near-total absence of punctuation

    Returns a dict: {"is_good": bool, "issues": [list of issue strings]}
    """
    issues = []

    # Split into rough "sentences" using standard sentence-ending punctuation.
    sentences = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]

    if sentences:
        lowercase_starts = [s for s in sentences if s[0].islower()]
        # If more than a third of sentences start with a lowercase letter,
        # that's a sign of rushed / unedited writing.
        if len(lowercase_starts) > len(sentences) / 3:
            issues.append("multiple sentences start with a lowercase letter")

    # Stretched-out words like "soooo" or "greeeeat" (3+ repeated letters).
    if re.search(r"([a-zA-Z])\1{2,}", text):
        issues.append("stretched-out words (e.g. 'sooo', 'greeeeat')")

    # An article with almost no punctuation at all is unusual for real reporting.
    word_count = len(text.split())
    punctuation_count = len(re.findall(r"[.,!?;:]", text))
    if word_count > 40 and punctuation_count < word_count / 40:
        issues.append("very little punctuation for the amount of text")

    is_good = len(issues) == 0
    return {"is_good": is_good, "issues": issues}


# ============================================================
# 11. SCORE CALCULATION
# ============================================================

def calculate_scores(headline, article, source):
    """
    Runs every individual check, then combines the results into:
        - real_score / fake_score (raw weighted points)
        - confidence percentage
        - final verdict ("Real" or "Fake")
        - a list of human-readable reasons for the verdict

    This is the only function that knows about ALL the checks at
    once - each individual check function stays independent and
    easy to test on its own.
    """
    full_text = f"{headline} {article}"

    # --- Run every individual check --------------------------------
    clickbait_hits = find_clickbait_words(headline, article)
    emotional_hits = find_emotional_words(full_text)
    punctuation_hits = find_excessive_punctuation(full_text)
    caps_hits = check_capitalization(full_text)
    is_trusted = check_trusted_source(source)
    evidence_hits = check_evidence_phrases(article)
    date_found = check_publication_date(article)
    grammar = check_grammar_quality(article)

    real_score = 0
    fake_score = 0

    # Each real_reasons / fake_reasons entry is a small dict the
    # frontend can render with an icon + message.
    real_reasons = []
    fake_reasons = []

    # --- Clickbait ---------------------------------------------------
    if clickbait_hits:
        fake_score += FAKE_WEIGHTS["clickbait"]
        fake_reasons.append("Clickbait headline/phrasing detected")
    else:
        real_score += REAL_WEIGHTS["no_clickbait"]
        real_reasons.append("No clickbait phrasing detected")

    # --- Emotional language -------------------------------------------
    if emotional_hits:
        fake_score += FAKE_WEIGHTS["emotional_language"]
        fake_reasons.append("Emotional / sensational language detected")
    else:
        real_score += REAL_WEIGHTS["neutral_language"]
        real_reasons.append("Neutral, factual language")

    # --- Excessive punctuation -----------------------------------------
    if punctuation_hits:
        fake_score += FAKE_WEIGHTS["excessive_punctuation"]
        fake_reasons.append("Excessive punctuation (e.g. '!!!' or '???')")
    else:
        real_score += REAL_WEIGHTS["no_excessive_punctuation"]
        real_reasons.append("Normal, measured punctuation")

    # --- ALL CAPS shouting -----------------------------------------------
    if caps_hits:
        fake_score += FAKE_WEIGHTS["all_caps"]
        fake_reasons.append("ALL CAPS words detected (shouting tone)")
    else:
        real_score += REAL_WEIGHTS["no_excessive_caps"]
        real_reasons.append("No shouting / ALL CAPS words")

    # --- Trusted source ------------------------------------------------
    if is_trusted:
        real_score += REAL_WEIGHTS["trusted_source"]
        real_reasons.append("Trusted, reputable source detected")
    else:
        fake_score += FAKE_WEIGHTS["no_trusted_source"]
        fake_reasons.append("No recognized trusted source provided")

    # --- Evidence --------------------------------------------------------
    if evidence_hits:
        real_score += REAL_WEIGHTS["evidence_found"]
        real_reasons.append("Supporting evidence found (sources, data, studies)")
    else:
        fake_score += FAKE_WEIGHTS["no_evidence"]
        fake_reasons.append("No supporting evidence, sources, or data found")

    # --- Publication date --------------------------------------------------
    if date_found:
        real_score += REAL_WEIGHTS["date_found"]
        real_reasons.append(f"Publication date found ({date_found})")
    else:
        fake_score += FAKE_WEIGHTS["no_date"]
        fake_reasons.append("No publication date found")

    # --- Grammar quality -------------------------------------------------
    if grammar["is_good"]:
        real_score += REAL_WEIGHTS["good_grammar"]
        real_reasons.append("Clean grammar and sentence structure")
    else:
        fake_score += FAKE_WEIGHTS["poor_grammar"]
        fake_reasons.append("Grammar/style issues detected")

    # --- Final verdict -----------------------------------------------------
    total = real_score + fake_score
    if total == 0:
        # Extremely unlikely (would mean literally nothing was detected),
        # but guarded against to avoid a divide-by-zero.
        verdict = "Real"
        confidence = 50
    elif real_score >= fake_score:
        verdict = "Real"
        confidence = round((real_score / total) * 100)
    else:
        verdict = "Fake"
        confidence = round((fake_score / total) * 100)

    # Clamp confidence to a believable range - a rule-based system
    # should never claim 100% certainty.
    confidence = max(51, min(confidence, 98))

    reasons = real_reasons if verdict == "Real" else fake_reasons

    return {
        "verdict": verdict,
        "confidence": confidence,
        "reasons": reasons,
        "real_score": real_score,
        "fake_score": fake_score,
    }


# ============================================================
# 12. FLASK ROUTES
# ============================================================

@app.route("/")
def home():
    """Serves the main frontend page."""
    return render_template("index.html")


@app.route("/analyze", methods=["POST"])
def analyze():
    """
    Receives {headline, article, source} as JSON, runs the rule-based
    analysis, and returns the verdict, confidence, and reasons as JSON.
    """
    data = request.get_json(silent=True) or {}

    headline = clean_text(data.get("headline", ""))
    article = clean_text(data.get("article", ""))
    source = clean_text(data.get("source", ""))

    if not article:
        return jsonify({"error": "Please paste the news article text."}), 400

    result = calculate_scores(headline, article, source)
    return jsonify(result)


if __name__ == "__main__":
    app.run(debug=True)

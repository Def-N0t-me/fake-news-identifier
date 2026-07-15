/* =====================================================================
   FAKE NEWS IDENTIFIER — FRONTEND LOGIC
   Talks to the Flask backend at POST /analyze and renders the result.
   ===================================================================== */

// ---- Grab all the elements we need up front ----
const form = document.getElementById("analyzeForm");
const headlineInput = document.getElementById("headline");
const articleInput = document.getElementById("article");
const sourceInput = document.getElementById("source");

const charCounter = document.getElementById("charCounter");

const analyzeBtn = document.getElementById("analyzeBtn");
const resetBtn = document.getElementById("resetBtn");

const progressWrap = document.getElementById("progressWrap");
const progressFill = document.getElementById("progressFill");
const progressLabel = document.getElementById("progressLabel");

const emptyCard = document.getElementById("emptyCard");
const resultCard = document.getElementById("resultCard");
const gaugeValue = document.getElementById("gaugeValue");
const confidenceValue = document.getElementById("confidenceValue");
const verdictText = document.getElementById("verdictText");
const reasonsList = document.getElementById("reasonsList");

// Circumference of the gauge circle (r = 52), used for the "fill" animation.
const GAUGE_CIRCUMFERENCE = 2 * Math.PI * 52;

// ---- Character counter for the article textarea ----
articleInput.addEventListener("input", () => {
  const count = articleInput.value.length;
  charCounter.textContent = `${count} character${count === 1 ? "" : "s"}`;
});

// ---- Reset button clears the form and returns to the empty state ----
resetBtn.addEventListener("click", () => {
  form.reset();
  charCounter.textContent = "0 characters";
  resultCard.hidden = true;
  resultCard.classList.remove("animate-in", "is-real", "is-fake");
  emptyCard.hidden = false;
  progressWrap.hidden = true;
  progressFill.style.width = "0%";
});

// ---- Small helper: fake "progress" stages while we wait for the backend ----
// This is purely cosmetic (the real analysis happens instantly on the
// backend) but it gives the user reassuring feedback that something
// is actively being checked, step by step.
function runProgressAnimation() {
  const stages = [
    { percent: 20, label: "Reading headline..." },
    { percent: 45, label: "Scanning language & tone..." },
    { percent: 70, label: "Checking sources & evidence..." },
    { percent: 92, label: "Calculating confidence..." },
  ];

  progressWrap.hidden = false;
  progressFill.style.width = "0%";

  return new Promise((resolve) => {
    let i = 0;
    const step = () => {
      if (i < stages.length) {
        progressFill.style.width = `${stages[i].percent}%`;
        progressLabel.textContent = stages[i].label;
        i += 1;
        setTimeout(step, 260);
      } else {
        resolve();
      }
    };
    step();
  });
}

// ---- Render the result card once we have data back from the backend ----
function renderResult(data) {
  const isReal = data.verdict === "Real";

  // Reset classes, then apply the correct color theme.
  resultCard.classList.remove("is-real", "is-fake", "animate-in");
  resultCard.classList.add(isReal ? "is-real" : "is-fake");

  verdictText.textContent = isReal ? "Likely Real News" : "Likely Fake News";
  confidenceValue.textContent = `${data.confidence}%`;

  // Animate the circular gauge to the confidence percentage.
  const offset = GAUGE_CIRCUMFERENCE - (data.confidence / 100) * GAUGE_CIRCUMFERENCE;
  gaugeValue.style.strokeDasharray = `${GAUGE_CIRCUMFERENCE}`;
  gaugeValue.style.strokeDashoffset = `${GAUGE_CIRCUMFERENCE}`; // reset first
  requestAnimationFrame(() => {
    gaugeValue.style.strokeDashoffset = `${offset}`;
  });

  // Build the reasons list, each with a check (✔) or cross (✖) icon
  // depending on the verdict, and a small staggered entrance animation.
  reasonsList.innerHTML = "";
  data.reasons.forEach((reason, index) => {
    const li = document.createElement("li");
    li.style.animationDelay = `${index * 90}ms`;

    const icon = document.createElement("span");
    icon.className = "reason-icon";
    icon.textContent = isReal ? "✔" : "✖";

    const text = document.createElement("span");
    text.textContent = reason;

    li.appendChild(icon);
    li.appendChild(text);
    reasonsList.appendChild(li);
  });

  emptyCard.hidden = true;
  resultCard.hidden = false;
  // Trigger the entrance animation (forces reflow so the class re-applies).
  void resultCard.offsetWidth;
  resultCard.classList.add("animate-in");
}

// ---- Main form submission handler ----
form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const payload = {
    headline: headlineInput.value.trim(),
    article: articleInput.value.trim(),
    source: sourceInput.value.trim(),
  };

  if (!payload.article) {
    articleInput.focus();
    return;
  }

  // Lock the button and show the loading/progress UI.
  analyzeBtn.disabled = true;
  analyzeBtn.querySelector(".btn-label").textContent = "Analyzing...";
  resultCard.hidden = true;

  try {
    // Run the cosmetic progress animation and the real network request
    // together, so the UI never feels "stuck" waiting on the server.
    const [, response] = await Promise.all([
      runProgressAnimation(),
      fetch("/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }),
    ]);

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.error || "Something went wrong while analyzing.");
    }

    const data = await response.json();
    progressFill.style.width = "100%";
    progressLabel.textContent = "Done!";

    setTimeout(() => {
      progressWrap.hidden = true;
      renderResult(data);
    }, 250);
  } catch (err) {
    progressWrap.hidden = true;
    alert(err.message || "Something went wrong. Please try again.");
  } finally {
    analyzeBtn.disabled = false;
    analyzeBtn.querySelector(".btn-label").textContent = "Analyze Article";
  }
});

/* Shortlist Lens — dependency-free client. All dynamic content is built with
   DOM APIs and textContent; no user or server text is interpreted as HTML. */
(() => {
  "use strict";

  const MAX_BYTES = 5 * 1024 * 1024;
  const MAX_JD = 20000;
  const ALLOWED = [".pdf", ".txt"];
  const SVG_NS = "http://www.w3.org/2000/svg";

  const byId = (id) => document.getElementById(id);
  const refs = {
    form: byId("analyze-form"),
    dropzone: byId("dropzone"),
    fileInput: byId("resume-input"),
    dropzoneLead: byId("dropzone-lead"),
    dropzoneHelp: byId("resume-help"),
    fileSelected: byId("file-selected"),
    fileName: byId("file-name"),
    fileSize: byId("file-size"),
    fileBadge: document.querySelector(".file-badge"),
    removeFile: byId("remove-file"),
    resumeError: byId("resume-error"),
    jdInput: byId("jd-input"),
    jdCounter: byId("jd-counter"),
    jdError: byId("jd-error"),
    textareaShell: document.querySelector(".textarea-shell"),
    formAlert: byId("form-alert"),
    analyzeButton: byId("analyze-btn"),
    analyzeLabel: byId("analyze-label"),
    clearButton: byId("clear-form"),
    outputRegion: byId("output-region"),
    emptyState: byId("empty-state"),
    loadingState: byId("loading-state"),
    results: byId("results"),
    dropzoneOr: document.querySelector(".dropzone-or"),
  };

  const state = {
    file: null,
    loading: false,
    token: 0,
    controller: null,
    result: null,
  };

  function make(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function svg(tag, attributes) {
    const node = document.createElementNS(SVG_NS, tag);
    Object.entries(attributes || {}).forEach(([name, value]) => node.setAttribute(name, String(value)));
    return node;
  }

  function delay(ms) {
    return new Promise((resolve) => window.setTimeout(resolve, ms));
  }

  function prefersReducedMotion() {
    return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  function formatBytes(bytes) {
    if (!Number.isFinite(bytes)) return "";
    if (bytes < 1024) return bytes + " B";
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
    return (bytes / (1024 * 1024)).toFixed(2) + " MB";
  }

  function extensionOf(name) {
    const index = String(name || "").lastIndexOf(".");
    return index >= 0 ? String(name).slice(index).toLowerCase() : "";
  }

  function normalisedJd() {
    return refs.jdInput.value.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
  }

  function jdLength() {
    return normalisedJd().trim().length;
  }

  function oneDecimal(value) {
    return Number(value).toFixed(1);
  }

  /* ---------- Form state and validation ---------- */

  function updateCounter() {
    const count = jdLength();
    refs.jdCounter.textContent = count.toLocaleString("en-US") + " / " + MAX_JD.toLocaleString("en-US");
    refs.jdCounter.classList.toggle("is-over", count > MAX_JD);
  }

  function setFieldError(field, message) {
    const node = field === "resume" ? refs.resumeError : refs.jdError;
    const input = field === "resume" ? refs.fileInput : refs.jdInput;
    node.textContent = message;
    node.hidden = false;
    input.setAttribute("aria-invalid", "true");
    if (field === "resume") refs.dropzone.classList.add("is-invalid");
    if (field === "jd") refs.textareaShell.classList.add("is-invalid");
  }

  function clearFieldError(field) {
    const node = field === "resume" ? refs.resumeError : refs.jdError;
    const input = field === "resume" ? refs.fileInput : refs.jdInput;
    node.textContent = "";
    node.hidden = true;
    input.removeAttribute("aria-invalid");
    if (field === "resume") refs.dropzone.classList.remove("is-invalid");
    if (field === "jd") refs.textareaShell.classList.remove("is-invalid");
  }

  function clearFormAlert() {
    refs.formAlert.textContent = "";
    refs.formAlert.hidden = true;
  }

  function clearErrors() {
    clearFieldError("resume");
    clearFieldError("jd");
    clearFormAlert();
  }

  function updateFileUi() {
    const file = state.file;
    if (!file) {
      refs.fileInput.value = "";
      refs.dropzone.classList.remove("has-file");
      refs.fileSelected.hidden = true;
      refs.fileName.textContent = "";
      refs.fileSize.textContent = "";
      refs.dropzoneLead.textContent = "Drop a resume here";
      refs.dropzoneOr.hidden = false;
      refs.dropzoneHelp.textContent = "Text-layer PDF or plain .txt · up to 5 MB";
      return;
    }
    refs.dropzone.classList.add("has-file");
    refs.fileSelected.hidden = false;
    refs.fileName.textContent = file.name;
    refs.fileName.title = file.name;
    refs.fileSize.textContent = formatBytes(file.size) + " · ready to analyse";
    refs.fileBadge.textContent = extensionOf(file.name) === ".pdf" ? "PDF" : "TXT";
    refs.dropzoneLead.textContent = "Resume selected";
    refs.dropzoneOr.hidden = true;
    refs.dropzoneHelp.textContent = "Click above to choose a different file";
  }

  function chooseFile(file) {
    state.file = file || null;
    updateFileUi();
    clearFieldError("resume");
    clearFormAlert();
  }

  function validateForm() {
    clearErrors();
    let firstInvalid = null;
    const file = state.file;
    if (!file) {
      setFieldError("resume", "Choose a resume file (PDF or .txt) before analysing.");
      firstInvalid = "resume";
    } else if (!ALLOWED.includes(extensionOf(file.name))) {
      setFieldError("resume", "That file type isn't supported. Upload a PDF or plain-text (.txt) resume.");
      firstInvalid = "resume";
    } else if (file.size === 0) {
      setFieldError("resume", "This resume file is empty. Choose a file with your experience, skills, or projects.");
      firstInvalid = "resume";
    } else if (file.size > MAX_BYTES) {
      setFieldError("resume", "This resume is larger than 5 MB. Choose a smaller PDF or a plain-text .txt resume.");
      firstInvalid = "resume";
    }

    const count = jdLength();
    if (count === 0) {
      setFieldError("jd", "Paste a job description so there is something to compare against.");
      if (!firstInvalid) firstInvalid = "jd";
    } else if (count > MAX_JD) {
      setFieldError("jd", "This job description is longer than 20,000 characters. Shorten it and try again.");
      if (!firstInvalid) firstInvalid = "jd";
    }

    if (firstInvalid === "resume") refs.fileInput.focus({ preventScroll: false });
    if (firstInvalid === "jd") refs.jdInput.focus({ preventScroll: false });
    return !firstInvalid;
  }

  /* ---------- Request lifecycle ---------- */

  function setLoading(loading) {
    state.loading = loading;
    refs.analyzeButton.disabled = loading;
    refs.analyzeLabel.textContent = loading ? "Analysing…" : "Analyse fit";
    refs.outputRegion.setAttribute("aria-busy", loading ? "true" : "false");
    if (loading) {
      refs.emptyState.hidden = true;
      refs.results.hidden = true;
      refs.loadingState.hidden = false;
    } else {
      refs.loadingState.hidden = true;
    }
  }

  function clearResults() {
    state.result = null;
    refs.results.replaceChildren();
    refs.results.hidden = true;
  }

  function showError(error) {
    clearResults();
    const field = error && error.field;
    const message = (error && error.message) || "Something went wrong while analysing this pair. Please try again.";
    if (field === "resume") {
      setFieldError("resume", message);
      refs.fileInput.focus({ preventScroll: false });
    } else if (field === "jd") {
      setFieldError("jd", message);
      refs.jdInput.focus({ preventScroll: false });
    } else {
      refs.formAlert.textContent = message;
      refs.formAlert.hidden = false;
      refs.formAlert.focus({ preventScroll: false });
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (state.loading) return;
    if (!validateForm()) {
      state.token += 1;
      clearResults();
      return;
    }

    if (state.controller) state.controller.abort();
    const token = ++state.token;
    const controller = new AbortController();
    state.controller = controller;
    clearErrors();
    clearResults();
    setLoading(true);

    const formData = new FormData();
    formData.append("resume", state.file, state.file.name);
    formData.append("jd", refs.jdInput.value);

    try {
      const response = await Promise.all([
        fetch("/api/analyze", { method: "POST", body: formData, signal: controller.signal }),
        delay(420),
      ]).then((results) => results[0]);
      let payload = null;
      try {
        payload = await response.json();
      } catch (_parseError) {
        payload = null;
      }
      if (token !== state.token) return;
      if (!response.ok) {
        const error = payload && payload.error ? payload.error : { message: "The server could not analyse this pair. Please try again." };
        showError(error);
        return;
      }
      if (!payload || !Array.isArray(payload.questions) || !payload.summary || !Array.isArray(payload.summary.lines)) {
        showError({ message: "The server returned an unexpected response. Please try again." });
        return;
      }
      state.result = payload;
      renderResult(payload, state.file.name);
    } catch (error) {
      if (error && error.name === "AbortError") return;
      if (token !== state.token) return;
      showError({
        code: "network_error",
        message: "Could not reach Shortlist Lens. Check that the app is still running, then try again.",
      });
    } finally {
      if (token === state.token) {
        state.controller = null;
        setLoading(false);
        if (state.result) {
          refs.emptyState.hidden = true;
          refs.results.hidden = false;
        } else {
          refs.results.hidden = true;
          refs.emptyState.hidden = false;
        }
      }
    }
  }

  function resetAll() {
    state.token += 1;
    if (state.controller) {
      try { state.controller.abort(); } catch (_error) { /* already finished */ }
    }
    state.controller = null;
    state.file = null;
    state.result = null;
    refs.form.reset();
    updateFileUi();
    updateCounter();
    clearErrors();
    clearResults();
    setLoading(false);
    refs.emptyState.hidden = false;
    refs.results.hidden = true;
    refs.fileInput.focus({ preventScroll: false });
  }

  /* ---------- Result rendering ---------- */

  const BAND_HEADLINES = {
    strong: "Strong evidence on paper.",
    moderate: "A promising, partial match.",
    partial: "Some foundations, clear gaps.",
    low: "Thin evidence for this role.",
  };

  function buildResultHeader(data, filename) {
    const top = make("div", "result-top");
    const title = make("div");
    title.append(make("p", "eyebrow", "Analysis complete"), make("h2", "", "Here’s the evidence."));
    const context = make("div", "result-context");
    const filePill = make("span", "context-pill", "Resume: " + filename);
    filePill.title = filename;
    const total = data.ledger.total_skills;
    context.append(
      filePill,
      make("span", "context-pill mint", String(data.meta.resume_format).toUpperCase() + " · " + total + " JD skills recognised")
    );
    top.append(title, context);
    return top;
  }

  function buildScoreCard(data) {
    const score = Number(data.score);
    const band = data.band || { key: "low", label: "Low fit" };
    const ledger = data.ledger;
    const scoreDisplay = oneDecimal(score);
    const earned = oneDecimal(ledger.earned_weight);
    const available = oneDecimal(ledger.total_weight);
    const card = make("article", "card score-card");
    card.setAttribute("aria-label", "Match score and working");

    const visual = make("div", "score-visual");
    const ring = make("div", "score-ring");
    const radius = 62;
    const circumference = 2 * Math.PI * radius;
    const ringSvg = svg("svg", { viewBox: "0 0 160 160", "aria-hidden": "true", focusable: "false" });
    ringSvg.append(
      svg("circle", { class: "ring-track", cx: 80, cy: 80, r: radius }),
      svg("circle", {
        class: "ring-progress band-" + band.key,
        cx: 80,
        cy: 80,
        r: radius,
        transform: "rotate(-90 80 80)",
        "stroke-dasharray": circumference.toFixed(3),
        "stroke-dashoffset": (circumference * (1 - score / 100)).toFixed(3),
      })
    );
    const ringCenter = make("div", "ring-center");
    ringCenter.append(make("span", "score-value", scoreDisplay), make("span", "score-denom", "/ 100 match"));
    ring.append(ringSvg, ringCenter);
    visual.append(ring, make("span", "band-badge " + band.key, band.label));
    visual.setAttribute("role", "img");
    visual.setAttribute("aria-label", "Match score " + scoreDisplay + " out of 100, " + band.label);

    const copy = make("div", "score-copy");
    copy.append(
      make("p", "card-eyebrow", "Evidence-backed match score"),
      make("h3", "band-title", BAND_HEADLINES[band.key] || band.label)
    );
    const gapWord = ledger.gap_count === 1 ? "gap" : "gaps";
    copy.append(
      make(
        "p",
        "score-sentence",
        ledger.matched_count + " of " + ledger.total_skills + " recognised JD skills are evidenced on this resume; " +
          ledger.gap_count + " " + gapWord + " to probe."
      )
    );

    const pill = make("div", "formula-pill");
    pill.setAttribute("aria-label", "Formula: 100 times " + earned + " earned, divided by " + available + " available, equals " + scoreDisplay);
    pill.append(
      document.createTextNode("100 × "),
      make("strong", "", earned),
      document.createTextNode(" earned ÷ "),
      make("strong", "", available),
      document.createTextNode(" available = "),
      make("strong", "", scoreDisplay)
    );
    copy.append(pill);

    const stats = make("dl", "mini-stats");
    [
      ["Required", ledger.required.matched + "/" + ledger.required.total, " evidenced"],
      ["Preferred", ledger.preferred.matched + "/" + ledger.preferred.total, " evidenced"],
      ["JD skills", String(ledger.total_skills), " recognised"],
    ].forEach(([label, value, hint]) => {
      const wrap = make("div", "mini-stat");
      const dd = make("dd", "", value);
      dd.append(make("small", "", hint));
      wrap.append(make("dt", "", label), dd);
      stats.append(wrap);
    });
    copy.append(stats);

    const toggle = make("button", "ledger-toggle");
    toggle.type = "button";
    toggle.id = "ledger-toggle";
    toggle.setAttribute("aria-expanded", "false");
    toggle.setAttribute("aria-controls", "ledger-panel");
    const toggleText = make("span", "", "How this score is calculated");
    const toggleIcon = make("span", "ledger-toggle-icon", "+");
    toggleIcon.setAttribute("aria-hidden", "true");
    toggle.append(toggleText, toggleIcon);
    copy.append(toggle);

    const panel = make("div", "ledger-panel");
    panel.id = "ledger-panel";
    panel.hidden = true;
    panel.append(
      make("h4", "", "The scoring ledger"),
      make("p", "ledger-subtitle", "Only skills recognised in this JD enter the calculation. Required skills weigh twice as much as preferred skills.")
    );
    const box = make("div", "ledger-box");
    const equation = make("p", "ledger-equation");
    equation.append(
      document.createTextNode("100 × "),
      make("strong", "", earned),
      document.createTextNode(" earned ÷ "),
      make("strong", "", available),
      document.createTextNode(" available = "),
      make("strong", "", scoreDisplay)
    );
    const bar = make("progress", "ledger-progress");
    bar.max = 100;
    bar.value = score;
    bar.setAttribute("aria-label", "Score " + scoreDisplay + " out of 100");
    const scale = make("div", "ledger-scale");
    ["0", "40 · Partial", "60 · Moderate", "80 · Strong", "100"].forEach((label) => scale.append(make("span", "", label)));
    box.append(equation, bar, scale);
    panel.append(box);

    const notes = make("ul", "ledger-list");
    [
      "Required: " + ledger.required.matched + " of " + ledger.required.total + " evidenced, at weight 1.0 each.",
      "Preferred: " + ledger.preferred.matched + " of " + ledger.preferred.total + " evidenced, at weight 0.5 each.",
      "Earned weight " + earned + " out of " + available + " available gives the score.",
      "Rounded half-up to one decimal. Bands: Strong ≥80 · Moderate 60–79.9 · Partial 40–59.9 · Low <40.",
    ].forEach((text) => notes.append(make("li", "", text)));
    panel.append(notes);

    const honesty = make("p", "ledger-honesty");
    honesty.append(
      make("strong", "", "An evidence match, not a hiring prediction."),
      document.createTextNode(
        " The score is computed from this request’s inputs; no number is stored or pre-set. Missing means “not evidenced on this resume”, not that the candidate lacks the skill. Only the curated skill vocabulary is counted."
      )
    );
    panel.append(honesty);

    toggle.addEventListener("click", () => {
      const closing = !panel.hidden;
      panel.hidden = closing;
      toggle.setAttribute("aria-expanded", closing ? "false" : "true");
      toggleText.textContent = closing ? "How this score is calculated" : "Hide scoring details";
      toggleIcon.textContent = closing ? "+" : "−";
    });

    card.append(visual, copy, panel);
    return card;
  }

  function buildEvidenceCard(kind, data) {
    const isMatched = kind === "matched";
    const items = isMatched ? data.matched : data.gaps;
    const card = make("article", "card evidence-card " + (isMatched ? "matched-card" : "gaps-card"));
    card.setAttribute("aria-label", isMatched ? "Matched skills" : "Missing or gap skills");
    const heading = make("div", "panel-heading");
    const icon = make("span", "panel-icon", isMatched ? "✓" : "!");
    icon.setAttribute("aria-hidden", "true");
    const textWrap = make("div");
    const titleRow = make("div", "panel-title-row");
    titleRow.append(
      make("h3", "", isMatched ? "Matched skills" : "Gap skills"),
      make("span", "count-badge", String(items.length))
    );
    textWrap.append(
      titleRow,
      make(
        "p",
        "",
        isMatched
          ? "Evidenced on the resume, in the JD’s own terms."
          : "Not evidenced on this resume — probe these in screening."
      )
    );
    heading.append(icon, textWrap);
    card.append(heading);

    if (!items.length) {
      card.append(
        make(
          "p",
          "empty-list",
          isMatched
            ? "No recognised JD skills were evidenced on this resume yet. Start with the gaps below."
            : "No gaps identified across the recognised JD skills. Still verify the matched evidence and project claims in interview."
        )
      );
      return card;
    }

    const list = make(isMatched ? "ul" : "ul", isMatched ? "evidence-list" : "gap-list");
    items.forEach((item) => {
      const li = make("li", isMatched ? "evidence-item" : "gap-item");
      const line = make("div", "skill-line");
      line.append(
        make("span", "skill-name", item.skill),
        make("span", "req-badge " + item.requirement, item.requirement === "required" ? "Required" : "Preferred")
      );
      if (isMatched) {
        const isExperience = item.evidence && item.evidence.kind === "experience";
        line.append(make("span", "kind-badge " + (isExperience ? "experience" : "mention"), isExperience ? "Experience-backed" : "Mention only"));
        li.append(line, make("p", "evidence-snippet", "“" + item.evidence.snippet + "”"));
      } else {
        const high = item.probing_priority === "high";
        line.append(make("span", "priority-badge " + (high ? "high" : "medium"), high ? "Probe first" : "Probe later"));
        line.append(make("span", "category-note", item.category));
        li.append(line, make("p", "gap-detail", "Not evidenced on the resume. Listed as " + item.requirement + " in this JD."));
      }
      list.append(li);
    });
    card.append(list);
    return card;
  }

  function buildQuestionsCard(data) {
    const card = make("article", "card questions-card");
    card.setAttribute("aria-label", "Tailored screening questions");
    const header = make("div", "questions-header");
    const left = make("div");
    left.append(make("p", "eyebrow", "Screening kit"), make("h3", "", "Three questions worth asking."));
    header.append(
      left,
      make("p", "questions-subtitle", "Each question traces directly to a missing skill on this resume or to a claim the resume makes.")
    );
    card.append(header);

    const list = make("ol", "question-list");
    data.questions.forEach((question) => {
      const li = make("li", "question-item");
      const number = make("span", "question-number", String(question.position).padStart(2, "0"));
      number.setAttribute("aria-hidden", "true");
      const body = make("div", "question-body");
      const meta = make("div", "question-meta");
      let tagClass = "resume-claim";
      let tagLabel = "Resume claim";
      let target = "Target claim: “" + question.anchor + "”";
      if (question.kind === "missing_required") {
        tagClass = "required-gap";
        tagLabel = "Required gap";
        target = "Target skill: " + question.anchor;
      } else if (question.kind === "missing_preferred") {
        tagClass = "preferred-gap";
        tagLabel = "Preferred gap";
        target = "Target skill: " + question.anchor;
      }
      meta.append(make("span", "q-tag " + tagClass, tagLabel), make("span", "q-target", target));
      body.append(meta, make("p", "question-text", question.text), make("p", "question-rationale", question.rationale));
      li.append(number, body);
      list.append(li);
    });
    card.append(list);
    return card;
  }

  function selectNodeText(node) {
    try {
      const range = document.createRange();
      range.selectNodeContents(node);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      node.focus({ preventScroll: false });
    } catch (_error) {
      /* manual copy remains available */
    }
  }

  function buildExportCard(summaryText) {
    const card = make("article", "card export-card");
    card.setAttribute("aria-label", "Recruiter-ready five-line summary");
    const head = make("div", "export-head");
    const left = make("div");
    left.append(
      make("p", "eyebrow", "Share in seconds"),
      make("h3", "", "Recruiter-ready, five lines."),
      make("p", "", "Drop it into an email, a screening note or a hiring-manager update.")
    );
    const actions = make("div", "export-actions");
    const copyButton = make("button", "export-button solid", "Copy summary");
    copyButton.type = "button";
    copyButton.id = "copy-summary";
    const downloadButton = make("button", "export-button outline", "Download .txt");
    downloadButton.type = "button";
    downloadButton.id = "download-summary";
    actions.append(copyButton, downloadButton);
    head.append(left, actions);

    const pre = make("pre", "summary-output", summaryText);
    pre.id = "summary-output";
    pre.tabIndex = 0;
    pre.setAttribute("aria-label", "Five-line recruiter summary");
    const status = make("p", "export-status");
    status.id = "export-status";
    status.setAttribute("role", "status");
    status.setAttribute("aria-live", "polite");

    copyButton.addEventListener("click", async () => {
      try {
        if (!navigator.clipboard || !window.isSecureContext) throw new Error("clipboard_unavailable");
        await navigator.clipboard.writeText(summaryText);
        status.textContent = "Copied — all five lines are on your clipboard.";
        copyButton.textContent = "Copied ✓";
        window.setTimeout(() => {
          if (copyButton.isConnected) copyButton.textContent = "Copy summary";
        }, 2200);
      } catch (_error) {
        selectNodeText(pre);
        status.textContent = "Clipboard access was blocked. The summary is selected — press Ctrl+C (or ⌘C) to copy it.";
      }
    });

    downloadButton.addEventListener("click", () => {
      try {
        const blob = new Blob([summaryText], { type: "text/plain;charset=utf-8" });
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement("a");
        anchor.href = url;
        anchor.download = "shortlist-lens-summary.txt";
        anchor.rel = "noopener";
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
        window.setTimeout(() => URL.revokeObjectURL(url), 1500);
        status.textContent = "Downloaded shortlist-lens-summary.txt — five lines, ready to share.";
      } catch (_error) {
        selectNodeText(pre);
        status.textContent = "The download could not start. The summary is selected — copy it manually with Ctrl+C (or ⌘C).";
      }
    });

    card.append(head, pre, status);
    return card;
  }

  function renderResult(data, filename) {
    const fragment = document.createDocumentFragment();
    fragment.append(buildResultHeader(data, filename), buildScoreCard(data));
    const evidence = make("div", "evidence-grid");
    evidence.append(buildEvidenceCard("matched", data), buildEvidenceCard("gaps", data));
    fragment.append(evidence, buildQuestionsCard(data), buildExportCard(data.summary.text));
    fragment.append(
      make(
        "p",
        "result-disclaimer",
        "Shortlist Lens compares stated evidence using a curated skill vocabulary. It does not infer proficiency, seniority, education quality or eligibility, and it does not make the hiring decision."
      )
    );
    refs.results.replaceChildren(fragment);
    refs.results.hidden = false;
    refs.emptyState.hidden = true;
    refs.results.focus({ preventScroll: true });
    refs.results.scrollIntoView({ behavior: prefersReducedMotion() ? "auto" : "smooth", block: "start" });
  }

  /* ---------- Events ---------- */

  refs.fileInput.addEventListener("change", () => {
    const file = refs.fileInput.files && refs.fileInput.files[0] ? refs.fileInput.files[0] : null;
    chooseFile(file);
  });

  refs.removeFile.addEventListener("click", () => {
    chooseFile(null);
    refs.fileInput.focus({ preventScroll: false });
  });

  ["dragenter", "dragover"].forEach((eventName) => {
    refs.dropzone.addEventListener(eventName, (event) => {
      event.preventDefault();
      if (event.dataTransfer) event.dataTransfer.dropEffect = "copy";
      refs.dropzone.classList.add("is-dragging");
    });
  });
  ["dragleave", "dragend"].forEach((eventName) => {
    refs.dropzone.addEventListener(eventName, () => refs.dropzone.classList.remove("is-dragging"));
  });
  refs.dropzone.addEventListener("drop", (event) => {
    event.preventDefault();
    refs.dropzone.classList.remove("is-dragging");
    const files = event.dataTransfer && event.dataTransfer.files ? event.dataTransfer.files : null;
    if (files && files.length) chooseFile(files[0]);
  });

  refs.jdInput.addEventListener("input", () => {
    updateCounter();
    if (refs.jdError.hidden === false) clearFieldError("jd");
    if (!refs.formAlert.hidden) clearFormAlert();
  });

  refs.form.addEventListener("submit", handleSubmit);
  refs.clearButton.addEventListener("click", resetAll);

  if (window.matchMedia) {
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (motion.addEventListener) {
      motion.addEventListener("change", () => {
        const progress = refs.results.querySelector(".ring-progress");
        if (progress) progress.setAttribute("aria-valuenow", String(state.result ? state.result.score : ""));
      });
    }
  }

  updateCounter();
  updateFileUi();
})();

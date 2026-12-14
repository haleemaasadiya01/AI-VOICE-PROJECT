let sessionId = null;
let recognition = null;
let isRecording = false;
let audioEnabled = false;

const chatBox = document.getElementById("chatBox");
const textInput = document.getElementById("textInput");
const sendBtn = document.getElementById("sendBtn");
const micBtn = document.getElementById("micBtn");
const resetBtn = document.getElementById("resetBtn");
const audioToggleBtn = document.getElementById("audioToggleBtn");
const langSelect = document.getElementById("langSelect");
const summaryCard = document.getElementById("summaryCard");
const quickChips = document.getElementById("quickChips");
const trackerBar = document.getElementById("trackerBar");
const progressFill = document.getElementById("progressFill");
const trackerPct = document.getElementById("trackerPct");
const factPills = document.getElementById("factPills");
const replyAudio = document.getElementById("replyAudio");

const FIELD_CHIPS = {
  application_type: ["Fresh (1st Year)", "Renewal"],
  in_board_top_20_percentile_list: ["Yes, in top 20 percentile", "No", "Not sure"],
  course_mode: ["Regular course", "Distance / Correspondence"],
  course_type: ["Degree course", "Diploma course"],
  took_drop_after_12th: ["No gap year", "Yes, took a drop year"],
  is_first_year_regular_graduation: ["Yes, 1st year", "No"],
  receiving_other_scholarship: ["No other scholarship", "Yes, receiving another"],
  received_csss_previously: ["Yes, selected earlier", "No"],
  course_category: ["B.Tech / BE", "General UG / PG", "Other technical"],
  category: ["General", "OBC", "SC", "ST"],
  is_benchmark_disabled: ["No", "Yes (40% or more)"],
};

audioToggleBtn.addEventListener("click", () => {
  audioEnabled = !audioEnabled;
  audioToggleBtn.textContent = audioEnabled ? "🔊 Audio: On" : "🔇 Audio: Off";
  if (!audioEnabled) {
    replyAudio.pause();
    replyAudio.currentTime = 0;
  }
});

document.querySelectorAll(".starter-card").forEach((card) => {
  card.addEventListener("click", () => {
    const prompt = card.getAttribute("data-prompt");
    sendTextMessage(prompt);
  });
});

function renderQuickChips(field) {
  const options = FIELD_CHIPS[field];
  if (!options) {
    quickChips.classList.add("hidden");
    quickChips.innerHTML = "";
    return;
  }
  quickChips.innerHTML = "";
  options.forEach((label) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "chip-btn";
    btn.textContent = label;
    btn.addEventListener("click", () => sendTextMessage(label));
    quickChips.appendChild(btn);
  });
  quickChips.classList.remove("hidden");
}

function updateTracker(facts, status) {
  const entries = Object.entries(facts || {});
  if (entries.length === 0) return;

  trackerBar.classList.remove("hidden");
  const totalExpected = facts.application_type === "renewal" ? 6 : 9;
  const pct = status ? 100 : Math.min(95, Math.round((entries.length / totalExpected) * 100));
  progressFill.style.width = `${pct}%`;
  trackerPct.textContent = `${pct}%`;

  factPills.innerHTML = "";
  entries.forEach(([k, v]) => {
    const pill = document.createElement("span");
    pill.className = "fact-pill";
    const cleanKey = k.replace(/_/g, " ");
    pill.textContent = `${cleanKey}: ${v}`;
    factPills.appendChild(pill);
  });
}

function appendMessage(role, text, citations = []) {
  const starter = document.getElementById("starterGrid");
  if (starter) starter.remove();

  const div = document.createElement("div");
  div.className = `msg ${role}`;
  div.textContent = text;

  if (citations && citations.length > 0) {
    const tag = document.createElement("div");
    tag.className = "citation-tag";
    tag.textContent = "Source: " + citations.join(" | ");
    div.appendChild(document.createElement("br"));
    div.appendChild(tag);
  }

  chatBox.appendChild(div);
  chatBox.scrollTop = chatBox.scrollHeight;
}

function showTyping() {
  const div = document.createElement("div");
  div.id = "typingIndicator";
  div.className = "msg bot typing-dots";
  div.innerHTML = "<span></span><span></span><span></span>";
  chatBox.appendChild(div);
  chatBox.scrollTop = chatBox.scrollHeight;
}

function hideTyping() {
  const el = document.getElementById("typingIndicator");
  if (el) el.remove();
}

function renderSummary(data) {
  if (data.turn_type !== "final_decision") return;

  quickChips.classList.add("hidden");
  summaryCard.classList.remove("hidden");
  const statusLabel = data.status.replace("_", " ").toUpperCase();

  let html = `
    <div class="summary-header">
      <span class="status-badge status-${data.status}">${statusLabel}</span>
      <button id="copySummaryBtn" class="copy-btn" type="button">📋 Copy Summary</button>
    </div>`;

  if (data.status === "eligible" && data.checklist) {
    html += `<h3>Interactive Document Checklist</h3><ul>`;
    for (const doc of data.checklist.documents || []) {
      html += `<li class="chk-item"><input type="checkbox" /><span><strong>${doc.item}</strong> <em>(${doc.source})</em></span></li>`;
    }
    html += `</ul><h3>Mandatory NSP Prerequisites</h3><ul>`;
    for (const pre of data.prerequisites || []) {
      html += `<li>${pre.check} <em>(${pre.source})</em></li>`;
    }
    html += `</ul>`;
  } else if (data.status === "not_eligible" && data.result?.failed) {
    html += `<h3>Ineligibility Reasons</h3><ul>`;
    for (const f of data.result.failed) {
      html += `<li>${f.fail_reason} <em>(${f.source})</em></li>`;
    }
    html += `</ul>`;
  } else if (data.escalation) {
    html += `<p><strong>Official Escalation:</strong> ${data.escalation.office}<br/>
             Phone: ${data.escalation.phone} | Email: ${data.escalation.email}</p>`;
  }

  summaryCard.innerHTML = html;
  const copyBtn = document.getElementById("copySummaryBtn");
  if (copyBtn) {
    copyBtn.addEventListener("click", () => {
      navigator.clipboard.writeText(summaryCard.innerText);
      copyBtn.textContent = "✅ Copied!";
      setTimeout(() => (copyBtn.textContent = "📋 Copy Summary"), 2000);
    });
  }
}

async function sendTextMessage(overrideText = null, forceAudio = false) {
  const text = (overrideText !== null ? overrideText : textInput.value).trim();
  if (!text) return;

  const wantAudio = forceAudio || audioEnabled;
  appendMessage("user", overrideText !== null ? `🎤 ${text}` : text);
  if (overrideText === null) textInput.value = "";

  showTyping();
  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: sessionId,
        text,
        language: langSelect.value || null,
        include_audio: wantAudio,
      }),
    });

    const data = await res.json();
    hideTyping();

    if (!res.ok) {
      appendMessage("bot", "Error: " + (data.detail || "Request failed"));
      return;
    }

    sessionId = data.session_id;
    appendMessage("bot", data.reply_text, data.citations || []);
    updateTracker(data.facts, data.status);

    if (data.turn_type === "ask_question") {
      renderQuickChips(data.field);
    } else {
      renderQuickChips(null);
    }

    if (wantAudio && data.audio_base64) {
      replyAudio.src = "data:audio/mp3;base64," + data.audio_base64;
      replyAudio.play().catch(() => {});
    }
    renderSummary(data);
  } catch (err) {
    hideTyping();
    appendMessage("bot", "Network error—if Render just woke up, please try sending again.");
  }
}

function toggleRecording() {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    appendMessage("bot", "Browser speech recognition is not supported here. Please use Chrome/Edge or type below.");
    return;
  }

  if (!isRecording) {
    recognition = new SpeechRecognition();
    recognition.lang = langSelect.value === "hi" ? "hi-IN" : "en-IN";
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    recognition.onstart = () => {
      isRecording = true;
      micBtn.querySelector(".mic-text").textContent = "Listening...";
      micBtn.classList.add("recording");
    };

    recognition.onresult = (event) => {
      const spokenText = event.results[0][0].transcript;
      sendTextMessage(spokenText, true);
    };

    recognition.onerror = (event) => {
      appendMessage("bot", "Mic error: " + event.error + ". Try speaking clearly or typing below.");
    };

    recognition.onend = () => {
      isRecording = false;
      micBtn.querySelector(".mic-text").textContent = "Speak";
      micBtn.classList.remove("recording");
    };

    recognition.start();
  } else {
    recognition.stop();
  }
}

sendBtn.addEventListener("click", () => sendTextMessage());
textInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") sendTextMessage();
});
micBtn.addEventListener("click", toggleRecording);

resetBtn.addEventListener("click", async () => {
  if (sessionId) {
    await fetch(`/api/reset?session_id=${encodeURIComponent(sessionId)}`, { method: "POST" });
  }
  sessionId = null;
  replyAudio.pause();
  trackerBar.classList.add("hidden");
  factPills.innerHTML = "";
  progressFill.style.width = "0%";
  quickChips.classList.add("hidden");
  summaryCard.classList.add("hidden");
  summaryCard.innerHTML = "";
  chatBox.innerHTML = `<div class="msg bot"><p>Session reset. Tell me if you are applying for a <strong>fresh (1st year)</strong> PM-USP CSSS scholarship or a <strong>renewal</strong>.</p></div>`;
});
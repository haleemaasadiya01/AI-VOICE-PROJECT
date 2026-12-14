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
const replyAudio = document.getElementById("replyAudio");

audioToggleBtn.addEventListener("click", () => {
  audioEnabled = !audioEnabled;
  audioToggleBtn.textContent = audioEnabled ? "🔊 Audio: On" : "🔇 Audio: Off";
  if (!audioEnabled) {
    replyAudio.pause();
    replyAudio.currentTime = 0;
  }
});

function appendMessage(role, text, citations = []) {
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

function playAudioBase64(b64) {
  if (!audioEnabled || !b64) return;
  replyAudio.src = "data:audio/mp3;base64," + b64;
  replyAudio.play().catch(() => {});
}

function renderSummary(data) {
  if (data.turn_type !== "final_decision") return;

  summaryCard.classList.remove("hidden");
  const statusLabel = data.status.replace("_", " ").toUpperCase();
  let html = `<span class="status-badge status-${data.status}">${statusLabel}</span>`;

  if (data.status === "eligible" && data.checklist) {
    html += `<h3>Required Documents</h3><ul>`;
    for (const doc of data.checklist.documents || []) {
      html += `<li><strong>${doc.item}</strong> <em>(${doc.source})</em></li>`;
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
}

async function sendTextMessage(overrideText = null, forceAudio = false) {
  const text = (overrideText !== null ? overrideText : textInput.value).trim();
  if (!text) return;

  const wantAudio = forceAudio || audioEnabled;
  appendMessage("user", overrideText !== null ? `🎤 ${text}` : text);
  if (overrideText === null) textInput.value = "";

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
  if (!res.ok) {
    appendMessage("bot", "Error: " + (data.detail || "Request failed"));
    return;
  }

  sessionId = data.session_id;
  appendMessage("bot", data.reply_text, data.citations || []);
  if (wantAudio && data.audio_base64) {
    replyAudio.src = "data:audio/mp3;base64," + data.audio_base64;
    replyAudio.play().catch(() => {});
  }
  renderSummary(data);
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
      micBtn.textContent = "⏹ Listening...";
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
      micBtn.textContent = "🎤 Speak";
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
  summaryCard.classList.add("hidden");
  summaryCard.innerHTML = "";
  chatBox.innerHTML = `<div class="msg bot"><p>Session reset. Tell me if you are applying for a <strong>fresh (1st year)</strong> PM-USP CSSS scholarship or a <strong>renewal</strong>.</p></div>`;
});

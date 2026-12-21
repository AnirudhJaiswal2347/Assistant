(() => {
  "use strict";

  const orb = document.getElementById("orb");
  const statusLabel = document.getElementById("status-label");
  const muteBadge = document.getElementById("mute-badge");
  const modelPill = document.getElementById("model-pill");

  const statCpu = document.getElementById("stat-cpu");
  const statRam = document.getElementById("stat-ram");
  const statBatWrap = document.getElementById("stat-bat-wrap");
  const statBatSep = document.getElementById("stat-bat-sep");
  const statBat = document.getElementById("stat-bat");
  const statTime = document.getElementById("stat-time");

  const chatFeed = document.getElementById("chat-feed");
  const chatForm = document.getElementById("chat-form");
  const chatInput = document.getElementById("chat-input");
  const sendBtn = document.getElementById("send-btn");
  const micBtn = document.getElementById("mic-btn");
  const muteBtn = document.getElementById("mute-btn");
  const clearBtn = document.getElementById("clear-btn");
  const iconVolOn = document.getElementById("icon-vol-on");
  const iconVolOff = document.getElementById("icon-vol-off");
  const dockHint = document.getElementById("dock-hint");

  const STATE_LABELS = {
    idle: "STANDBY",
    listening: "LISTENING",
    thinking: "PROCESSING",
    speaking: "SPEAKING",
  };

  let isMuted = false;
  let isBusy = false;
  let isListening = false;
  let currentAudio = null;
  let currentAudioUrl = null;
  let recognition = null;

  function setOrbState(state) {
    orb.dataset.state = state;
    statusLabel.textContent = STATE_LABELS[state] || "STANDBY";
  }

  function formatTimestamp() {
    return new Date().toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hour12: false,
    });
  }

  function updateClock() {
    statTime.textContent = formatTimestamp();
  }

  function appendMessage(role, text, { toolCalls = [], isError = false } = {}) {
    const wrapper = document.createElement("article");
    wrapper.className = `msg msg-${role}${isError ? " msg-error" : ""}`;

    const header = document.createElement("div");
    header.className = "msg-header";

    const roleSpan = document.createElement("span");
    roleSpan.className = "msg-role";
    roleSpan.textContent = role === "assistant" ? "JARVIS" : "YOU";

    const timeSpan = document.createElement("span");
    timeSpan.textContent = formatTimestamp();

    header.append(roleSpan, timeSpan);
    wrapper.appendChild(header);

    if (toolCalls.length > 0) {
      const badges = document.createElement("div");
      badges.className = "tool-badges";
      for (const call of toolCalls) {
        const badge = document.createElement("span");
        badge.className = `tool-badge${call.ok === false ? " tool-fail" : ""}`;
        const label = call.ok === false ? "TOOL FAILED" : "TOOL";
        badge.textContent = `${label} · ${call.name}`;
        badges.appendChild(badge);
      }
      wrapper.appendChild(badges);
    }

    const card = document.createElement("div");
    card.className = "msg-card";
    card.textContent = text;
    wrapper.appendChild(card);

    chatFeed.appendChild(wrapper);
    chatFeed.scrollTop = chatFeed.scrollHeight;
  }

  function setBusy(busy) {
    isBusy = busy;
    sendBtn.disabled = busy;
    clearBtn.disabled = busy;
    chatInput.disabled = busy;
    if (recognition) {
      micBtn.disabled = busy;
    }
  }

  function stopSpeech() {
    if (currentAudio) {
      currentAudio.pause();
      currentAudio.src = "";
      currentAudio = null;
    }
    if (currentAudioUrl) {
      URL.revokeObjectURL(currentAudioUrl);
      currentAudioUrl = null;
    }
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    if (orb.dataset.state === "speaking") {
      setOrbState("idle");
    }
  }

  function applyMuteUI(muted) {
    isMuted = muted;
    muteBtn.setAttribute("aria-pressed", String(muted));
    muteBtn.classList.toggle("is-muted", muted);
    muteBtn.title = muted ? "Unmute voice output" : "Mute voice output";
    iconVolOn.hidden = muted;
    iconVolOff.hidden = !muted;
    muteBadge.hidden = !muted;
    if (muted) {
      stopSpeech();
    }
  }

  function speakBrowserFallback(text) {
    if (isMuted || !("speechSynthesis" in window)) {
      setOrbState("idle");
      return;
    }
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    const voices = window.speechSynthesis.getVoices();
    const british = voices.find((v) => /en[-_]GB/i.test(v.lang));
    if (british) {
      utterance.voice = british;
    }
    utterance.rate = 1.02;
    utterance.onstart = () => setOrbState("speaking");
    utterance.onend = () => setOrbState("idle");
    utterance.onerror = () => setOrbState("idle");
    window.speechSynthesis.speak(utterance);
  }

  async function speakText(text) {
    if (isMuted || !text.trim()) {
      setOrbState("idle");
      return;
    }

    stopSpeech();

    try {
      const response = await fetch("/api/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });

      if (response.status === 204) {
        if (!isMuted) {
          speakBrowserFallback(text);
        }
        return;
      }

      if (!response.ok) {
        speakBrowserFallback(text);
        return;
      }

      const blob = await response.blob();
      if (isMuted || blob.size === 0) {
        setOrbState("idle");
        return;
      }

      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      currentAudio = audio;
      currentAudioUrl = url;

      audio.addEventListener("play", () => setOrbState("speaking"));
      audio.addEventListener("ended", () => {
        if (currentAudio === audio) {
          stopSpeech();
        }
      });
      audio.addEventListener("error", () => {
        if (currentAudio === audio) {
          stopSpeech();
          speakBrowserFallback(text);
        }
      });

      await audio.play();
    } catch {
      speakBrowserFallback(text);
    }
  }

  async function refreshStats() {
    try {
      const res = await fetch("/api/stats");
      if (!res.ok) return;
      const data = await res.json();
      statCpu.textContent = `${Math.round(data.cpu_percent)}%`;
      statRam.textContent = `${Math.round(data.ram_percent)}%`;

      if (data.battery && typeof data.battery.percent === "number") {
        const bolt = data.battery.plugged_in ? "+" : "";
        statBat.textContent = `${Math.round(data.battery.percent)}%${bolt}`;
        statBatWrap.hidden = false;
        statBatSep.hidden = false;
      } else {
        statBatWrap.hidden = true;
        statBatSep.hidden = true;
      }
    } catch {
      // Keep last known telemetry values if polling fails transiently.
    }
  }

  async function sendMessage(rawText) {
    const text = rawText.trim();
    if (!text || isBusy) return;

    stopSpeech();
    appendMessage("user", text);
    chatInput.value = "";
    autoResizeInput();
    setBusy(true);
    setOrbState("thinking");

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text }),
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || `HTTP ${res.status}`);
      }

      const data = await res.json();
      if (data.cleared) {
        chatFeed.innerHTML = "";
      }
      appendMessage("assistant", data.reply, { toolCalls: data.tool_calls || [] });
      setOrbState("idle");
      void refreshStats();
      await speakText(data.reply);
    } catch (err) {
      appendMessage(
        "assistant",
        `I encountered a complication — ${err.message || err}`,
        { isError: true }
      );
      setOrbState("idle");
    } finally {
      setBusy(false);
      chatInput.focus();
    }
  }

  async function clearMemory() {
    if (isBusy) return;
    stopSpeech();
    setBusy(true);
    setOrbState("thinking");

    try {
      const res = await fetch("/api/clear", { method: "POST" });
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      const data = await res.json();
      chatFeed.innerHTML = "";
      appendMessage("assistant", data.reply);
      setOrbState("idle");
      await speakText(data.reply);
    } catch (err) {
      appendMessage(
        "assistant",
        `Unable to clear memory — ${err.message || err}`,
        { isError: true }
      );
      setOrbState("idle");
    } finally {
      setBusy(false);
      chatInput.focus();
    }
  }

  async function toggleMute() {
    try {
      const res = await fetch("/api/voice/mute", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ muted: !isMuted }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      applyMuteUI(Boolean(data.muted));
    } catch {
      applyMuteUI(!isMuted);
    }
  }

  function autoResizeInput() {
    chatInput.style.height = "auto";
    chatInput.style.height = `${Math.min(chatInput.scrollHeight, 120)}px`;
  }

  function setupSpeechRecognition() {
    const SpeechRecognition =
      window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SpeechRecognition) {
      micBtn.disabled = true;
      micBtn.title = "Voice input not supported in this browser (use Chrome or Edge)";
      dockHint.textContent =
        "Browser STT unavailable here (use Chrome/Edge for mic) · tools active";
      return;
    }

    recognition = new SpeechRecognition();
    recognition.lang = "en-GB";
    recognition.interimResults = true;
    recognition.continuous = false;

    let finalTranscript = "";

    recognition.onstart = () => {
      isListening = true;
      finalTranscript = "";
      stopSpeech();
      micBtn.classList.add("is-active");
      micBtn.setAttribute("aria-pressed", "true");
      setOrbState("listening");
    };

    recognition.onresult = (event) => {
      let interim = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const chunk = event.results[i][0].transcript;
        if (event.results[i].isFinal) {
          finalTranscript += chunk;
        } else {
          interim += chunk;
        }
      }
      chatInput.value = (finalTranscript + interim).trim();
      autoResizeInput();
    };

    recognition.onerror = (event) => {
      if (event.error !== "no-speech" && event.error !== "aborted") {
        dockHint.textContent = `Microphone error: ${event.error}`;
      }
    };

    recognition.onend = () => {
      isListening = false;
      micBtn.classList.remove("is-active");
      micBtn.setAttribute("aria-pressed", "false");
      const captured = finalTranscript.trim() || chatInput.value.trim();
      if (captured && !isBusy) {
        void sendMessage(captured);
      } else if (!isBusy) {
        setOrbState("idle");
      }
    };

    micBtn.addEventListener("click", () => {
      if (isBusy) return;
      if (isListening) {
        recognition.stop();
      } else {
        try {
          recognition.start();
        } catch {
          // Ignore duplicate start calls.
        }
      }
    });
  }

  async function bootstrap() {
    updateClock();
    setInterval(updateClock, 1000);
    setupSpeechRecognition();

    try {
      const res = await fetch("/api/health");
      if (res.ok) {
        const data = await res.json();
        modelPill.textContent = data.model || "gemini-3.5-flash-lite";
        applyMuteUI(Boolean(data.muted));
        appendMessage(
          "assistant",
          data.greeting || "Systems online and moderately optimistic. How may I assist you?"
        );
      }
    } catch {
      appendMessage(
        "assistant",
        "Systems online, though telemetry could not reach the backend.",
        { isError: true }
      );
    }

    await refreshStats();
    setInterval(refreshStats, 5000);
    chatInput.focus();
  }

  chatForm.addEventListener("submit", (event) => {
    event.preventDefault();
    void sendMessage(chatInput.value);
  });

  chatInput.addEventListener("input", autoResizeInput);
  chatInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void sendMessage(chatInput.value);
    }
  });

  muteBtn.addEventListener("click", () => void toggleMute());
  clearBtn.addEventListener("click", () => void clearMemory());

  void bootstrap();
})();

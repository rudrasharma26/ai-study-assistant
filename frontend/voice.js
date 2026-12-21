// Browser dictation only. No recording upload, API key or automatic submission.
export default function ({ parentElement, setTriggerValue }) {
  const get = selector => parentElement.querySelector(selector);
  const lang = get("select"), record = get(".record"), status = get("p");
  const draft = get("textarea"), apply = get(".apply");
  const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Speech) {
    record.disabled = lang.disabled = true;
    status.textContent = "This browser doesn’t offer speech recognition. Use keyboard dictation in the topic field.";
    return;
  }

  let active, timeout;
  const errors = {
    "not-allowed": "Microphone access was blocked. Allow it in site settings or use keyboard dictation.",
    "service-not-allowed": "Speech recognition is disabled in this browser. Use keyboard dictation.",
    "no-speech": "No speech detected. Move closer to the microphone and try again.",
    "audio-capture": "No microphone available. Check your input device.",
    "language-not-supported": "Try another language or use keyboard dictation.",
    network: "The browser’s speech service is offline. Try again or use keyboard dictation."
  };
  function finish(message) {
    clearTimeout(timeout);
    const previous = active;
    active = null;
    if (previous) {
      previous.onresult = previous.onerror = previous.onend = null;
      try { previous.abort(); } catch {}
    }
    lang.disabled = false;
    record.classList.remove("live");
    record.textContent = "Start speaking";
    status.textContent = message;
    apply.disabled = !draft.value.trim();
  }
  record.onclick = () => {
    if (active) return finish("Stopped. Start again when ready.");
    try {
      active = new Speech();
      active.lang = lang.value;
      active.continuous = false;
      active.interimResults = true;
      active.onresult = event => {
        const result = event.results[event.resultIndex];
        const words = result[0].transcript.trim();
        if (!result.isFinal) {
          status.textContent = words || "Listening…";
          return;
        }
        if (!words) return finish(errors["no-speech"]);
        draft.value = words.slice(0, 160);
        draft.hidden = apply.hidden = false;
        finish(words.length > 160 ? "Trimmed to 160 characters. Check the topic." : "Review or edit your topic.");
      };
      active.onerror = event => finish(errors[event.error] || "Couldn’t hear that. Try again or type your topic.");
      active.onend = () => finish(errors["no-speech"]);
      record.textContent = "Cancel";
      record.classList.add("live");
      apply.disabled = lang.disabled = true;
      status.textContent = "Listening…";
      timeout = setTimeout(() => finish("Time’s up. Try a shorter topic."), 25000);
      active.start();
    } catch { finish(errors["not-allowed"]); }
  };
  draft.oninput = () => { apply.disabled = !!active || !draft.value.trim(); };
  apply.onclick = () => {
    const text = draft.value.trim();
    if (!active && text) {
      apply.disabled = true;
      status.textContent = "Topic filled in. Close this panel to continue.";
      setTriggerValue("transcript", text);
    }
  };
  const stop = () => { if (active) finish("Dictation stopped."); };
  document.addEventListener("visibilitychange", stop);
  const observer = new IntersectionObserver(entries => {
    if (!entries[0].isIntersecting) stop();
  });
  observer.observe(record);
  return () => {
    observer.disconnect();
    document.removeEventListener("visibilitychange", stop);
    stop();
  };
}

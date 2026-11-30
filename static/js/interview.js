/**
 * Live mock interview workflow:
 * - Webcam permission request when a Live interview begins; microphone permission on demand
 * - Web Speech API transcription with typed/demo fallback
 * - Periodic webcam frame sampling for OpenCV/MediaPipe non-verbal analysis
 */
(() => {
  const bootstrapEl = document.getElementById("interview-bootstrap");
  if (!bootstrapEl) return;

  const config = JSON.parse(bootstrapEl.textContent);
  const questions = config.questions || [];
  const existingAnswers = config.existingAnswers || {};
  const interviewId = config.interviewId;

  let currentMode = config.mode || "Live";
  let currentIndex = 0;

  // Per-question client state
  const draftState = questions.map((q, idx) => {
    const saved = existingAnswers[idx];
    return {
      transcript: saved ? saved.transcript : "",
      durationSeconds: saved ? Number(saved.duration_seconds || 0) : 0,
      frameResults: [],
      saved: Boolean(saved),
    };
  });

  // UI Elements
  const alertEl = document.getElementById("room-alert");
  const attentionWarningEl = document.getElementById("attention-warning");
  const modeBadge = document.getElementById("mode-badge");
  const qProgress = document.getElementById("question-progress");
  const qText = document.getElementById("question-text");
  const qTip = document.getElementById("question-tip");
  const questionAudioBtn = document.getElementById("question-audio-btn");
  const questionAudioStatusEl = document.getElementById("question-audio-status");
  const timerBadge = document.getElementById("answer-timer");
  const transcriptEl = document.getElementById("answer-transcript");
  const speechStatusEl = document.getElementById("speech-status");
  const wordCounterEl = document.getElementById("word-counter");

  const startMicBtn = document.getElementById("start-mic-btn");
  const stopMicBtn = document.getElementById("stop-mic-btn");
  const demoAnswerBtn = document.getElementById("demo-answer-btn");
  const prevBtn = document.getElementById("prev-q-btn");
  const saveNextBtn = document.getElementById("save-next-btn");
  const finishBtn = document.getElementById("finish-interview-btn");

  const simulateDemoBtn = document.getElementById("simulate-demo-btn");
  const enableCameraBtn = document.getElementById("enable-camera-btn");
  const webcamVideo = document.getElementById("webcam-video");
  const webcamPlaceholder = document.getElementById("webcam-placeholder");
  const cameraStatusBadge = document.getElementById("camera-status-badge");

  const nvFaceEl = document.getElementById("nv-face");
  const nvFacingEl = document.getElementById("nv-facing");
  const nvHeadEl = document.getElementById("nv-head");
  const nvPostureEl = document.getElementById("nv-posture");

  // Media & Speech State
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const questionAudioSupported =
    typeof window.speechSynthesis !== "undefined" &&
    typeof window.SpeechSynthesisUtterance === "function";
  let recognition = null;
  let isRecording = false;
  let isSavingAnswer = false;
  let isFinishingInterview = false;
  let timerInterval = null;
  let recordStartedAt = 0;
  let baseDuration = 0;

  let cameraStream = null;
  let frameSampleInterval = null;
  let frameAnalysisInFlight = false;
  let frameAnalysisPending = false;
  const attentionWarningSamples = 3;
  let offCameraSamples = 0;
  const captureCanvas = document.createElement("canvas");
  captureCanvas.width = 480;
  captureCanvas.height = 360;

  function showAlert(message, variant = "info") {
    alertEl.hidden = false;
    alertEl.className = `alert alert-${variant}`;
    alertEl.textContent = message;
  }

  function clearAttentionWarning() {
    offCameraSamples = 0;
    attentionWarningEl.hidden = true;
    attentionWarningEl.textContent = "";
  }

  function updateAttentionWarning(metrics) {
    if (!metrics.analyzed) {
      clearAttentionWarning();
      return;
    }

    if (metrics.face_visible) {
      clearAttentionWarning();
      return;
    }

    offCameraSamples = Math.min(offCameraSamples + 1, attentionWarningSamples);
    if (offCameraSamples >= attentionWarningSamples && attentionWarningEl.hidden) {
      attentionWarningEl.textContent =
        "We can't detect your face right now. Check the lighting and camera view; detection can miss a visible face.";
      attentionWarningEl.hidden = false;
    }
  }

  function speakCurrentQuestion() {
    const question = questions[currentIndex];
    if (!question) return;
    if (!questionAudioSupported) {
      questionAudioStatusEl.textContent = "Question audio is not supported by this browser.";
      return;
    }

    window.speechSynthesis.cancel();
    const utterance = new window.SpeechSynthesisUtterance(question.question);
    utterance.onstart = () => {
      questionAudioStatusEl.textContent = "Reading the question aloud...";
    };
    utterance.onend = () => {
      questionAudioStatusEl.textContent = "Question audio finished.";
    };
    utterance.onerror = () => {
      questionAudioStatusEl.textContent = "Audio could not play. You can read the question or retry.";
    };

    try {
      window.speechSynthesis.speak(utterance);
    } catch (error) {
      console.error("Could not start question audio.", error);
      questionAudioStatusEl.textContent = "Audio could not start. You can read the question or retry.";
    }
  }

  function formatSeconds(totalSecs) {
    const secs = Math.max(0, Math.floor(totalSecs));
    const m = String(Math.floor(secs / 60)).padStart(2, "0");
    const s = String(secs % 60).padStart(2, "0");
    return `${m}:${s}`;
  }

  function updateWordCount() {
    const words = transcriptEl.value.trim().split(/\s+/).filter(Boolean).length;
    wordCounterEl.textContent = `${words} words`;
  }

  function persistCurrentDraft() {
    if (!draftState[currentIndex]) return;
    draftState[currentIndex].transcript = transcriptEl.value;
  }

  function renderQuestion(index) {
    if (!questions.length) return;
    if (questionAudioSupported) window.speechSynthesis.cancel();
    currentIndex = Math.max(0, Math.min(index, questions.length - 1));
    const q = questions[currentIndex];
    const draft = draftState[currentIndex];

    qProgress.textContent = `Question ${currentIndex + 1} of ${questions.length}`;
    qText.textContent = q.question;
    qTip.textContent = q.tip ? `Tip: ${q.tip}` : "";
    transcriptEl.value = draft.transcript || "";
    timerBadge.textContent = `Timer: ${formatSeconds(draft.durationSeconds)}`;
    updateWordCount();

    prevBtn.disabled = currentIndex === 0;
    saveNextBtn.textContent =
      currentIndex === questions.length - 1 ? "Save & Finish Interview" : "Save & Next Question";
    modeBadge.textContent = `Mode: ${currentMode}`;
    if (config.autoSpeakQuestions) speakCurrentQuestion();

    if (currentMode === "Demo") {
      nvFaceEl.textContent = "Simulated (95%)";
      nvFacingEl.textContent = "Simulated (90%)";
      nvHeadEl.textContent = "Well-centered";
      nvPostureEl.textContent = "Upright (Demo)";
      simulateDemoBtn.textContent = "Switch to Live Mode";
    } else {
      simulateDemoBtn.textContent = "Switch to Demo Mode";
      if (!draft.frameResults.length) {
        nvFaceEl.textContent = "Not measured";
        nvFacingEl.textContent = "Not measured";
        nvHeadEl.textContent = "Not measured";
        nvPostureEl.textContent = "Not measured";
      }
    }
    updateInterviewControls();
  }

  function updateInterviewControls() {
    startMicBtn.disabled = isRecording;
    stopMicBtn.disabled = !isRecording;
    prevBtn.disabled = currentIndex === 0;
    saveNextBtn.disabled = isSavingAnswer || isFinishingInterview;
    finishBtn.disabled = isSavingAnswer || isFinishingInterview;
  }

  function stopRecording() {
    if (!isRecording) return;
    isRecording = false;
    clearInterval(timerInterval);
    timerInterval = null;

    const elapsed = (Date.now() - recordStartedAt) / 1000;
    draftState[currentIndex].durationSeconds = Math.max(
      draftState[currentIndex].durationSeconds,
      baseDuration + elapsed
    );
    timerBadge.textContent = `Timer: ${formatSeconds(draftState[currentIndex].durationSeconds)}`;

    if (recognition) {
      try {
        recognition.stop();
      } catch {
        // Ignore if already stopped
      }
    }

    speechStatusEl.textContent = "Recording stopped. You can edit the transcript or save.";
    updateInterviewControls();
  }

  function startRecording() {
    if (isRecording) return;

    if (!SpeechRecognition) {
      showAlert(
        "Web Speech API is not supported in this browser (try Chrome or Edge for live dictation). You can type your answer directly or click 'Fill Demo Answer'.",
        "warning"
      );
      speechStatusEl.textContent = "Speech recognition unavailable — typed fallback active.";
      transcriptEl.focus();
      return;
    }

    const activeRecognition = new SpeechRecognition();
    recognition = activeRecognition;
    activeRecognition.continuous = true;
    activeRecognition.interimResults = true;
    activeRecognition.lang = "en-US";

    let committedText = transcriptEl.value.trim();
    if (committedText) committedText += " ";

    activeRecognition.onstart = () => {
      isRecording = true;
      baseDuration = draftState[currentIndex].durationSeconds || 0;
      recordStartedAt = Date.now();
      updateInterviewControls();
      speechStatusEl.textContent = "Listening... speak clearly into your microphone.";

      timerInterval = setInterval(() => {
        const secs = baseDuration + (Date.now() - recordStartedAt) / 1000;
        timerBadge.textContent = `Timer: ${formatSeconds(secs)}`;
      }, 400);
    };

    activeRecognition.onresult = (event) => {
      if (recognition !== activeRecognition || !isRecording) return;
      let interim = "";
      let finalChunk = "";
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const piece = event.results[i][0].transcript;
        if (event.results[i].isFinal) {
          finalChunk += piece + " ";
        } else {
          interim += piece;
        }
      }
      if (finalChunk) {
        committedText += finalChunk;
      }
      transcriptEl.value = (committedText + interim).trim();
      draftState[currentIndex].transcript = transcriptEl.value;
      updateWordCount();
    };

    activeRecognition.onerror = (event) => {
      if (recognition !== activeRecognition) return;
      if (event.error === "not-allowed" || event.error === "audio-capture") {
        showAlert(
          "Microphone access was denied or no microphone was detected. Please type your answer or use Demo Mode.",
          "warning"
        );
      } else if (event.error !== "aborted") {
        showAlert(`Speech recognition notice (${event.error}). You can continue typing your answer.`, "warning");
      }
      stopRecording();
    };

    activeRecognition.onend = () => {
      if (recognition !== activeRecognition) return;
      if (isRecording) {
        stopRecording();
      }
    };

    try {
      activeRecognition.start();
    } catch {
      showAlert("Could not start microphone transcription. Please type your answer or retry.", "warning");
    }
  }

  async function sampleAndAnalyzeFrame() {
    if (!cameraStream || webcamVideo.readyState < 2) return;
    if (frameAnalysisInFlight) {
      frameAnalysisPending = true;
      return;
    }

    const ctx = captureCanvas.getContext("2d");
    if (!ctx) return;

    const videoWidth = webcamVideo.videoWidth;
    const videoHeight = webcamVideo.videoHeight;
    if (videoWidth > 0 && videoHeight > 0) {
      const scale = Math.min(1, 480 / videoWidth, 360 / videoHeight);
      captureCanvas.width = Math.round(videoWidth * scale);
      captureCanvas.height = Math.round(videoHeight * scale);
    }

    const streamAtCapture = cameraStream;
    frameAnalysisInFlight = true;

    try {
      ctx.drawImage(webcamVideo, 0, 0, captureCanvas.width, captureCanvas.height);
      const dataUrl = captureCanvas.toDataURL("image/jpeg", 0.72);
      const res = await fetch(`/api/interview/${interviewId}/analyze-frame`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ image: dataUrl }),
      });
      if (!res.ok) return;
      const metrics = await res.json();
      if (cameraStream !== streamAtCapture || currentMode !== "Live") return;
      draftState[currentIndex].frameResults.push(metrics);
      updateAttentionWarning(metrics);

      nvFaceEl.textContent = metrics.face_visible ? "Visible" : "Not detected";
      nvFacingEl.textContent = metrics.facing_camera ? "Yes" : "Look at lens";
      nvHeadEl.textContent = metrics.head_centered ? "Centered" : "Adjust framing";
      if (metrics.posture_aligned === true) nvPostureEl.textContent = "Level";
      else if (metrics.posture_aligned === false) nvPostureEl.textContent = "Tilted / Off-center";
      else nvPostureEl.textContent = "Checking...";
    } catch {
      // Ignore transient frame failures without interrupting the user
    } finally {
      frameAnalysisInFlight = false;
      if (frameAnalysisPending) {
        frameAnalysisPending = false;
        if (cameraStream && currentMode === "Live") {
          void sampleAndAnalyzeFrame();
        }
      }
    }
  }

  function stopWebcam() {
    clearInterval(frameSampleInterval);
    frameSampleInterval = null;
    frameAnalysisPending = false;
    clearAttentionWarning();
    if (cameraStream) {
      cameraStream.getTracks().forEach((track) => track.stop());
      cameraStream = null;
    }
    webcamVideo.srcObject = null;
    webcamVideo.hidden = true;
    webcamPlaceholder.hidden = false;
    cameraStatusBadge.textContent = "Camera Off";
    cameraStatusBadge.className = "badge";
    if (enableCameraBtn) {
      enableCameraBtn.disabled = false;
      enableCameraBtn.textContent = "Enable Camera";
    }
  }

  function waitForVideoFrame() {
    if (webcamVideo.readyState >= 2 && webcamVideo.videoWidth > 0) {
      return Promise.resolve();
    }

    return new Promise((resolve, reject) => {
      const timeout = setTimeout(() => finish(new Error("Camera preview timed out.")), 5000);

      function finish(error) {
        clearTimeout(timeout);
        webcamVideo.removeEventListener("loadeddata", onLoadedData);
        webcamVideo.removeEventListener("loadedmetadata", onLoadedData);
        webcamVideo.removeEventListener("canplay", onLoadedData);
        webcamVideo.removeEventListener("playing", onLoadedData);
        webcamVideo.removeEventListener("error", onError);
        if (error) reject(error);
        else resolve();
      }

      function onLoadedData() {
        if (webcamVideo.videoWidth > 0) finish();
        else finish(new Error("Camera returned an empty video frame."));
      }

      function onError() {
        finish(new Error("The browser could not decode the camera stream."));
      }

      webcamVideo.addEventListener("loadeddata", onLoadedData);
      webcamVideo.addEventListener("loadedmetadata", onLoadedData);
      webcamVideo.addEventListener("canplay", onLoadedData);
      webcamVideo.addEventListener("playing", onLoadedData);
      webcamVideo.addEventListener("error", onError);
    });
  }

  async function startWebcam() {
    if (cameraStream) return;
    if (window.isSecureContext === false) {
      showAlert("Camera access requires HTTPS or localhost. Open this app using a secure HTTPS address.", "warning");
      return;
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      showAlert("Webcam capture is not supported in this browser. Continuing with verbal/typed mode.", "warning");
      return;
    }

    try {
      cameraStream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 360 }, facingMode: "user" },
        audio: false,
      });
      if (!cameraStream.getVideoTracks().some((track) => track.readyState === "live")) {
        throw new Error("The selected camera did not provide a live video track.");
      }

      webcamVideo.srcObject = cameraStream;
      webcamVideo.hidden = false;
      webcamPlaceholder.hidden = true;
      await webcamVideo.play();
      await waitForVideoFrame();

      cameraStatusBadge.textContent = "Camera Active";
      cameraStatusBadge.className = "badge badge-success";
      if (enableCameraBtn) {
        enableCameraBtn.disabled = true;
        enableCameraBtn.textContent = "Camera Enabled";
      }

      setTimeout(sampleAndAnalyzeFrame, 800);
      frameSampleInterval = setInterval(sampleAndAnalyzeFrame, 2500);
    } catch (error) {
      const message =
        error.name === "NotAllowedError"
          ? "Camera permission was denied or browser playback was blocked. Allow camera access and try again."
          : error.name === "NotFoundError"
            ? "No camera was found. You can still complete the interview with microphone or typed answers."
            : error.name === "NotReadableError"
              ? "The camera is busy in another app. Close other camera apps and try again."
              : `Camera preview could not start: ${error.message || "unknown camera error"}`;
      showAlert(message, "warning");
      stopWebcam();
    }
  }

  async function submitCurrentAnswer() {
    stopRecording();
    persistCurrentDraft();
    const draft = draftState[currentIndex];
    const cleanText = (draft.transcript || "").trim();

    if (!cleanText) {
      showAlert("Please speak, type an answer, or click 'Fill Demo Answer' before saving.", "warning");
      return false;
    }

    isSavingAnswer = true;
    updateInterviewControls();

    try {
      const res = await fetch(`/api/interview/${interviewId}/submit-answer`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question_index: currentIndex,
          transcript: cleanText,
          duration_seconds: draft.durationSeconds || 0,
          frame_results: draft.frameResults,
          mode: currentMode,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        showAlert(data.error || "Could not save your answer.", "error");
        return false;
      }

      draft.saved = true;
      showAlert(
        `Question ${currentIndex + 1} saved! Verbal score: ${data.verbal.verbal_score}/100.`,
        "success"
      );
      return true;
    } catch {
      showAlert("Network error while saving answer. Please try again.", "error");
      return false;
    } finally {
      isSavingAnswer = false;
      updateInterviewControls();
    }
  }

  async function finishInterview() {
    const anyTyped = (transcriptEl.value || "").trim().length > 0;
    if (anyTyped && !draftState[currentIndex].saved) {
      const ok = await submitCurrentAnswer();
      if (!ok) return;
    }

    const savedCount = draftState.filter((d) => d.saved).length;
    if (savedCount === 0) {
      showAlert("Please answer and save at least one question before finishing.", "warning");
      return;
    }

    isFinishingInterview = true;
    updateInterviewControls();

    try {
      const res = await fetch(`/api/interview/${interviewId}/complete`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode: currentMode }),
      });
      const data = await res.json();
      if (!res.ok) {
        showAlert(data.error || "Could not complete interview.", "error");
        return;
      }
      stopWebcam();
      window.location.href = data.redirect_url || config.reportUrl;
    } catch {
      showAlert("Network error while generating report.", "error");
    } finally {
      isFinishingInterview = false;
      updateInterviewControls();
    }
  }

  // Event Wiring
  transcriptEl.addEventListener("input", () => {
    persistCurrentDraft();
    draftState[currentIndex].saved = false;
    updateWordCount();
  });

  startMicBtn.addEventListener("click", startRecording);
  stopMicBtn.addEventListener("click", stopRecording);

  demoAnswerBtn.addEventListener("click", () => {
    stopRecording();
    const q = questions[currentIndex];
    if (!q) return;
    stopWebcam();
    currentMode = "Demo";
    transcriptEl.value = q.sample_demo_answer || "";
    draftState[currentIndex].transcript = transcriptEl.value;
    draftState[currentIndex].durationSeconds = 26;
    draftState[currentIndex].saved = false;
    timerBadge.textContent = "Timer: 00:26 (Demo)";
    updateWordCount();
    renderQuestion(currentIndex);
    showAlert("Loaded a clearly labeled Demo Mode sample answer and simulated pacing.", "info");
  });

  simulateDemoBtn.addEventListener("click", () => {
    const switchingToDemo = currentMode !== "Demo";
    if (switchingToDemo) {
      stopWebcam();
    }
    currentMode = currentMode === "Demo" ? "Live" : "Demo";
    if (currentMode === "Live") startWebcam();
    simulateDemoBtn.textContent = currentMode === "Demo" ? "Switch to Live Mode" : "Switch to Demo Mode";
    renderQuestion(currentIndex);
    showAlert(
      currentMode === "Demo"
        ? "Demo Mode enabled: non-verbal metrics use simulated framing without requiring a webcam."
        : "Switched back to Live Mode.",
      "info"
    );
  });

  enableCameraBtn?.addEventListener("click", async () => {
    if (currentMode === "Demo") {
      currentMode = "Live";
      renderQuestion(currentIndex);
    }
    await startWebcam();
  });

  prevBtn.addEventListener("click", () => {
    stopRecording();
    persistCurrentDraft();
    if (currentIndex > 0) renderQuestion(currentIndex - 1);
  });

  saveNextBtn.addEventListener("click", async () => {
    const ok = await submitCurrentAnswer();
    if (!ok) return;
    if (currentIndex < questions.length - 1) {
      renderQuestion(currentIndex + 1);
    } else {
      await finishInterview();
    }
  });

  finishBtn.addEventListener("click", finishInterview);
  questionAudioBtn.disabled = !questionAudioSupported;
  questionAudioStatusEl.textContent = questionAudioSupported
    ? config.autoSpeakQuestions
      ? "Questions will be read aloud automatically."
      : "Select Read Question Aloud to hear this question."
    : "Question audio is not supported by this browser.";
  questionAudioBtn.addEventListener("click", speakCurrentQuestion);
  window.addEventListener("beforeunload", () => {
    stopWebcam();
    if (questionAudioSupported) window.speechSynthesis.cancel();
  });

  renderQuestion(0);
  if (currentMode === "Live") startWebcam();
})();

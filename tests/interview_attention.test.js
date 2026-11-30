const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

function createInterviewHarness(frameMetrics, mode = "Live", autoSpeakQuestions = false, fetchImpl) {
  const elements = new Map();
  const timeouts = [];
  const intervals = [];
  const cameraTrack = { readyState: "live", stop() {} };
  const cameraStream = {
    getVideoTracks: () => [cameraTrack],
    getTracks: () => [cameraTrack],
  };
  let cameraRequestCount = 0;
  const recognitions = [];
  const spokenQuestions = [];
  const canvas = {
    getContext: () => ({ drawImage() {} }),
    toDataURL: () => "data:image/jpeg;base64,ZmFrZQ==",
  };

  function getElement(id) {
    if (!elements.has(id)) {
      elements.set(id, {
        addEventListener(eventName, handler) {
          this.handlers = this.handlers || {};
          this.handlers[eventName] = handler;
        },
        disabled: false,
        hidden: false,
        textContent: "",
        value: "",
      });
    }
    return elements.get(id);
  }

  getElement("interview-bootstrap").textContent = JSON.stringify({
    interviewId: 1,
    mode,
    questions: [{ question: "Tell me about your experience." }],
    existingAnswers: {},
    autoSpeakQuestions,
    reportUrl: "/report/1",
  });
  getElement("attention-warning").hidden = true;
  Object.assign(getElement("webcam-video"), {
    readyState: 2,
    videoWidth: 320,
    play: async () => {},
  });

  class MockSpeechRecognition {
    constructor() {
      recognitions.push(this);
    }

    start() {
      this.started = true;
      this.onstart();
    }

    stop() {
      this.stopped = true;
    }
  }

  class MockSpeechSynthesisUtterance {
    constructor(text) {
      this.text = text;
    }
  }

  const script = fs.readFileSync(
    path.join(__dirname, "..", "static", "js", "interview.js"),
    "utf8"
  );
  const context = {
    clearInterval() {},
    clearTimeout() {},
    console: { error() {} },
    document: {
      createElement: () => canvas,
      getElementById: getElement,
    },
    fetch:
      fetchImpl ||
      (async () => ({
        ok: true,
        json: async () => frameMetrics.shift(),
      })),
    navigator: {
      mediaDevices: {
        getUserMedia: async () => {
          cameraRequestCount += 1;
          return cameraStream;
        },
      },
    },
    setInterval(callback, delay) {
      if (delay === 2500) intervals.push(callback);
      return intervals.length;
    },
    setTimeout(callback) {
      timeouts.push(callback);
      return timeouts.length;
    },
    window: {
      SpeechRecognition: MockSpeechRecognition,
      SpeechSynthesisUtterance: MockSpeechSynthesisUtterance,
      speechSynthesis: {
        cancel() {},
        speak(utterance) {
          spokenQuestions.push(utterance.text);
          if (utterance.onstart) utterance.onstart();
        },
      },
      addEventListener() {},
    },
  };
  vm.runInNewContext(script, context);

  return {
    cameraRequestCount: () => cameraRequestCount,
    canvas,
    elements,
    intervals,
    recognitions,
    spokenQuestions,
    timeouts,
  };
}

async function waitForCameraStartup() {
  await new Promise((resolve) => setImmediate(resolve));
}

const facingAway = {
  analyzed: true,
  face_visible: true,
  facing_camera: false,
  head_centered: false,
};
const facingCamera = {
  analyzed: true,
  face_visible: true,
  facing_camera: true,
  head_centered: true,
};

test("does not warn for a visible face that is turned or off-center", async () => {
  const harness = createInterviewHarness([
    facingAway,
    facingAway,
  ]);
  const warning = harness.elements.get("attention-warning");

  await waitForCameraStartup();
  assert.equal(harness.cameraRequestCount(), 1);
  assert.equal(harness.elements.has("toggle-camera-btn"), false);
  harness.elements.get("start-mic-btn").handlers.click();
  assert.equal(harness.recognitions[0].started, true);
  await harness.timeouts[0]();
  assert.equal(warning.hidden, true);

  await harness.intervals[0]();
  assert.equal(warning.hidden, true);
  assert.equal(harness.recognitions[0].stopped, undefined);
  assert.equal(harness.elements.get("answer-transcript").disabled, false);
  assert.equal(harness.elements.get("save-next-btn").disabled, false);
});

test("warns when face is lost and clears immediately when detected again", async () => {
  const harness = createInterviewHarness([
    facingCamera,
    { analyzed: true, face_visible: false },
    { analyzed: true, face_visible: false },
    { analyzed: true, face_visible: false },
    { analyzed: true, face_visible: true, face_fully_visible: false },
    facingCamera,
  ]);
  const warning = harness.elements.get("attention-warning");

  await waitForCameraStartup();
  await harness.timeouts[0]();
  await harness.intervals[0]();
  assert.equal(warning.hidden, true);

  await harness.intervals[0]();
  assert.equal(warning.hidden, true);

  await harness.intervals[0]();
  assert.equal(warning.hidden, false);
  assert.match(warning.textContent, /can't detect your face/i);

  await harness.intervals[0]();
  assert.equal(warning.hidden, true);
  assert.equal(harness.elements.get("answer-transcript").disabled, false);
  assert.equal(harness.elements.get("save-next-btn").disabled, false);
});

test("preserves the webcam image aspect ratio for face detection", async () => {
  const harness = createInterviewHarness([{ analyzed: false }]);
  const video = harness.elements.get("webcam-video");
  video.videoWidth = 640;
  video.videoHeight = 360;

  await waitForCameraStartup();
  await harness.timeouts[0]();

  assert.equal(harness.canvas.width, 480);
  assert.equal(harness.canvas.height, 270);
});

test("serializes frame analysis so stale frames cannot restore a cleared warning", async () => {
  const pendingResponses = [];
  const harness = createInterviewHarness(
    [],
    "Live",
    false,
    () =>
      new Promise((resolve) => {
        pendingResponses.push(resolve);
      })
  );
  const warning = harness.elements.get("attention-warning");
  const response = (metrics) => ({
    ok: true,
    json: async () => metrics,
  });

  await waitForCameraStartup();
  const firstFrame = harness.timeouts[0]();
  await harness.intervals[0]();
  assert.equal(pendingResponses.length, 1);

  pendingResponses[0](response({ analyzed: true, face_visible: false }));
  await firstFrame;
  harness.intervals[0]();
  await harness.intervals[0]();
  assert.equal(pendingResponses.length, 2);

  harness.intervals[0]();
  pendingResponses[1](response({ analyzed: true, face_visible: false }));
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(warning.hidden, true);
  assert.equal(pendingResponses.length, 3);

  harness.intervals[0]();
  pendingResponses[2](response({ analyzed: true, face_visible: false }));
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(warning.hidden, false);
  assert.equal(pendingResponses.length, 4);

  pendingResponses[3](response(facingCamera));
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(warning.hidden, true);
});

test("does not request the webcam when an interview starts in Demo Mode", async () => {
  const harness = createInterviewHarness([], "Demo");

  await waitForCameraStartup();

  assert.equal(harness.cameraRequestCount(), 0);
});

test("speaks the first interview question automatically when enabled", () => {
  const harness = createInterviewHarness([], "Demo", true);

  assert.deepEqual(harness.spokenQuestions, ["Tell me about your experience."]);
  assert.match(
    harness.elements.get("question-audio-status").textContent,
    /reading the question aloud/i
  );
});

test("does not warn when the frame could not be analyzed", async () => {
  const harness = createInterviewHarness([
    { analyzed: false, face_visible: false },
    { analyzed: false, face_visible: false },
  ]);
  const warning = harness.elements.get("attention-warning");

  await waitForCameraStartup();
  assert.equal(harness.cameraRequestCount(), 1);
  await harness.timeouts[0]();
  await harness.intervals[0]();

  assert.equal(warning.hidden, true);
  assert.equal(warning.textContent, "");
});

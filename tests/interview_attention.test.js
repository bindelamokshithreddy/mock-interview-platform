const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

function createInterviewHarness(frameMetrics) {
  const elements = new Map();
  const timeouts = [];
  const intervals = [];
  const cameraTrack = { readyState: "live", stop() {} };
  const cameraStream = {
    getVideoTracks: () => [cameraTrack],
    getTracks: () => [cameraTrack],
  };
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
    mode: "Live",
    questions: [{ question: "Tell me about your experience." }],
    existingAnswers: {},
    autoSpeakQuestions: false,
    reportUrl: "/report/1",
  });
  getElement("attention-warning").hidden = true;
  Object.assign(getElement("webcam-video"), {
    readyState: 2,
    videoWidth: 320,
    play: async () => {},
  });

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
    fetch: async () => ({
      ok: true,
      json: async () => frameMetrics.shift(),
    }),
    navigator: {
      mediaDevices: {
        getUserMedia: async () => cameraStream,
      },
    },
    setInterval(callback) {
      intervals.push(callback);
      return intervals.length;
    },
    setTimeout(callback) {
      timeouts.push(callback);
      return timeouts.length;
    },
    window: { addEventListener() {} },
  };
  vm.runInNewContext(script, context);

  return {
    elements,
    intervals,
    timeouts,
  };
}

const facingAway = {
  analyzed: true,
  face_visible: true,
  facing_camera: false,
};
const facingCamera = {
  analyzed: true,
  face_visible: true,
  facing_camera: true,
};

test("warns after sustained off-camera orientation and clears after looking back", async () => {
  const harness = createInterviewHarness([
    facingAway,
    facingAway,
    facingCamera,
    facingCamera,
  ]);
  const warning = harness.elements.get("attention-warning");
  const startCamera = harness.elements.get("toggle-camera-btn").handlers.click;

  await startCamera();
  await harness.timeouts[0]();
  assert.equal(warning.hidden, true);

  await harness.intervals[0]();
  assert.equal(warning.hidden, false);
  assert.match(warning.textContent, /look toward the screen\/camera/i);

  await harness.intervals[0]();
  assert.equal(warning.hidden, false);
  await harness.intervals[0]();
  assert.equal(warning.hidden, true);
});

test("does not warn when the frame could not be analyzed", async () => {
  const harness = createInterviewHarness([
    { analyzed: false, face_visible: false, facing_camera: false },
    { analyzed: false, face_visible: false, facing_camera: false },
  ]);
  const warning = harness.elements.get("attention-warning");
  const startCamera = harness.elements.get("toggle-camera-btn").handlers.click;

  await startCamera();
  await harness.timeouts[0]();
  await harness.intervals[0]();

  assert.equal(warning.hidden, true);
  assert.equal(warning.textContent, "");
});

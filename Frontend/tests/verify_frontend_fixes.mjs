import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const FRONTEND_SRC = path.resolve(__dirname, '../src');

/**
 * Pure simulation of AssessmentTest countdown & submission invariants matching AssessmentTest.tsx.
 */
function createAssessmentController() {
  let state = {
    loading: true,
    questions: [],
    testSubmitted: false,
    loadError: null,
    timeLeft: 300,
    isSubmitting: false,
    submissions: 0,
    lastScore: null,
    timerActive: false,
  };

  function syncTimerActive() {
    state.timerActive =
      !state.loading &&
      !state.testSubmitted &&
      !state.loadError &&
      state.questions.length === 10;
  }

  function finishLoading(questions, error = null) {
    state.loading = false;
    state.questions = questions;
    state.loadError = error;
    if (!error && questions.length === 10) {
      state.timeLeft = 300;
    }
    syncTimerActive();
  }

  function tick() {
    if (!state.timerActive) return;
    state.timeLeft = state.timeLeft <= 1 ? 0 : state.timeLeft - 1;
    if (state.timeLeft === 0) {
      submit({});
    }
  }

  function submit(answers) {
    if (state.questions.length === 0 || state.isSubmitting || state.testSubmitted) {
      return false;
    }
    state.isSubmitting = true;
    let correct = 0;
    state.questions.forEach((q, idx) => {
      if (answers[idx] === q.correctAnswer) correct++;
    });
    state.lastScore = Math.round((correct / state.questions.length) * 100);
    state.submissions += 1;
    state.testSubmitted = true;
    state.isSubmitting = false;
    syncTimerActive();
    return true;
  }

  return {
    getState: () => ({ ...state }),
    finishLoading,
    tick,
    submit,
  };
}

test('Assessment timer stays at 300 while loading and rejects empty submission', () => {
  const ctrl = createAssessmentController();
  assert.equal(ctrl.getState().timeLeft, 300);
  assert.equal(ctrl.getState().timerActive, false);

  // Ticking during loading must not decrement timer
  ctrl.tick();
  ctrl.tick();
  assert.equal(ctrl.getState().timeLeft, 300);

  // Empty question arrays cannot be submitted (prevents division by zero / NaN)
  assert.equal(ctrl.submit({}), false);
  assert.equal(ctrl.getState().submissions, 0);
  assert.equal(ctrl.getState().lastScore, null);
});

test('Assessment timer starts with full 300s when 10 questions load, handles manual/auto/duplicate submit', () => {
  const tenQs = Array.from({ length: 10 }, (_, i) => ({ question: `Q${i}`, correctAnswer: 0 }));

  // Auto-submit on timeout
  const autoCtrl = createAssessmentController();
  autoCtrl.finishLoading(tenQs);
  assert.equal(autoCtrl.getState().timerActive, true);
  assert.equal(autoCtrl.getState().timeLeft, 300);
  for (let i = 0; i < 300; i++) {
    autoCtrl.tick();
  }
  assert.equal(autoCtrl.getState().timeLeft, 0);
  assert.equal(autoCtrl.getState().submissions, 1);
  assert.equal(autoCtrl.getState().testSubmitted, true);
  assert.equal(autoCtrl.getState().timerActive, false);
  // Duplicate submission blocked
  assert.equal(autoCtrl.submit({ 0: 0 }), false);
  assert.equal(autoCtrl.getState().submissions, 1);

  // Manual submission
  const manCtrl = createAssessmentController();
  manCtrl.finishLoading(tenQs);
  manCtrl.tick();
  assert.equal(manCtrl.getState().timeLeft, 299);
  assert.equal(manCtrl.submit({ 0: 0, 1: 0 }), true);
  assert.equal(manCtrl.getState().submissions, 1);
  assert.equal(manCtrl.getState().lastScore, 20);
  assert.equal(manCtrl.submit({ 0: 0 }), false);
});

test('Failed assessment generation does not start countdown', () => {
  const ctrl = createAssessmentController();
  ctrl.finishLoading([], 'Failed to load assessment questions.');
  assert.equal(ctrl.getState().timerActive, false);
  ctrl.tick();
  assert.equal(ctrl.getState().timeLeft, 300);
  assert.equal(ctrl.submit({}), false);
});

test('Source files contain required guards, polling, and cleanup contracts', () => {
  const assessmentSrc = fs.readFileSync(path.join(FRONTEND_SRC, 'pages/AssessmentTest.tsx'), 'utf8');
  assert.match(assessmentSrc, /ASSESSMENT_DURATION_SECONDS\s*=\s*300/);
  assert.match(assessmentSrc, /questions\.length\s*!==\s*10/);
  assert.match(assessmentSrc, /submittingRef\.current/);
  assert.match(assessmentSrc, /clearInterval/);
  assert.match(assessmentSrc, /activeLoadKeyRef/);

  const coursesSrc = fs.readFileSync(path.join(FRONTEND_SRC, 'pages/Courses.tsx'), 'utf8');
  assert.match(coursesSrc, /Your personalized course is being generated\./);
  assert.match(coursesSrc, /You can continue using the application\./);
  assert.match(coursesSrc, /getCourseStatus/);
  assert.match(coursesSrc, /pollingInFlightRef/);
  assert.match(coursesSrc, /clearTimeout/);
  assert.match(coursesSrc, /Retry Course Generation/);

  const apiSrc = fs.readFileSync(path.join(FRONTEND_SRC, 'services/api.ts'), 'utf8');
  assert.match(apiSrc, /\/course\/status/);
  assert.match(apiSrc, /force_retry/);

  const appCtxSrc = fs.readFileSync(path.join(FRONTEND_SRC, 'context/AppContext.tsx'), 'utf8');
  assert.match(appCtxSrc, /courseStartRes\?\.status\s*===\s*'completed'/);
  assert.match(appCtxSrc, /syncInFlightRef/);
  assert.match(appCtxSrc, /getTokenEmail/);
  assert.match(appCtxSrc, /isTokenUsable/);
  assert.match(appCtxSrc, /clearAccountSessionKeys/);
  assert.match(appCtxSrc, /prevEmail\s*!==\s*resolvedEmail/);
  assert.match(appCtxSrc, /localStorage\.getItem\('ai_access_token'\)\s*===\s*requestToken/);
  assert.doesNotMatch(appCtxSrc, /console\.log\(\s*localStorage\.getItem\(\s*["']ai_access_token["']/);
  assert.doesNotMatch(appCtxSrc, /console\.log\(\s*["']USER EMAIL =["']/);

  const dashSrc = fs.readFileSync(path.join(FRONTEND_SRC, 'pages/Dashboard.tsx'), 'utf8');
  assert.match(dashSrc, /!isAuthenticated\s*\|\|\s*loadingUserData/);
  assert.match(dashSrc, /cancelled\s*=\s*true/);
});

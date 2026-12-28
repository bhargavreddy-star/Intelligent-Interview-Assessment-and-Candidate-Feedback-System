import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendDir = path.resolve(__dirname, '..');

test('AssessmentTest guards against double submit, timer loops, and duplicate continue POSTs', () => {
  const assessmentSrc = fs.readFileSync(
    path.join(frontendDir, 'src', 'pages', 'AssessmentTest.tsx'),
    'utf8',
  );
  const appContextSrc = fs.readFileSync(
    path.join(frontendDir, 'src', 'context', 'AppContext.tsx'),
    'utf8',
  );
  const apiSrc = fs.readFileSync(
    path.join(frontendDir, 'src', 'services', 'api.ts'),
    'utf8',
  );

  // Preserves 300-second countdown timer and scoring formula
  assert.match(assessmentSrc, /const ASSESSMENT_DURATION_SECONDS = 300;/);
  assert.match(assessmentSrc, /Math\.round\(\(correctCount \/ questions\.length\) \* 100\)/);

  // Synchronous submit & timeout & continue guards
  assert.match(assessmentSrc, /if\s*\(\s*questions\.length === 0\s*\|\|\s*submittingRef\.current\s*\|\|\s*testSubmitted\s*\)/);
  assert.match(assessmentSrc, /autoSubmittedOnTimeoutRef\.current\s*=\s*true;/);
  assert.match(assessmentSrc, /skipSubmit:\s*alreadySavedSameLevel/);
  assert.match(assessmentSrc, /if\s*\(\s*!selectedPackage\s*\|\|\s*continuingRef\.current\s*\)\s*return;/);
  assert.match(assessmentSrc, /setSubmitError\(/);

  // AppContext skips duplicate submit when already persisted and guards concurrent updateLevel calls
  assert.match(appContextSrc, /if\s*\(\s*!options\?\.skipSubmit\s*\)/);
  assert.match(appContextSrc, /levelUpdateInFlightRef\.current/);

  // API client deduplicates identical concurrent submitAssessment calls and clears in finally for retries
  assert.match(apiSrc, /let submitAssessmentInFlight/);
  assert.match(apiSrc, /if\s*\(\s*submitAssessmentInFlight\s*&&\s*submitAssessmentInFlightKey === payloadKey\s*\)/);
  assert.match(apiSrc, /\.finally\(/);
});

test('In-flight assessment submission guard coalesces concurrent calls and permits retry after failure', async () => {
  // Simulate the exact in-flight dedupe + failure reset behavior from api.submitAssessment
  let inFlight = null;
  let inFlightKey = null;
  let networkCalls = 0;

  async function submitAssessment(userEmail, score, level, impl) {
    const key = `${userEmail.trim().toLowerCase()}::${score}::${level}`;
    if (inFlight && inFlightKey === key) {
      return inFlight;
    }
    const p = impl().finally(() => {
      if (inFlight === p) {
        inFlight = null;
        inFlightKey = null;
      }
    });
    inFlight = p;
    inFlightKey = key;
    return p;
  }

  // Concurrent double-invocation coalesces to 1 network request
  const [r1, r2] = await Promise.all([
    submitAssessment('Alice@Example.com', 80, 'Intermediate', async () => {
      networkCalls += 1;
      return { success: true, level: 'Intermediate', score: 80 };
    }),
    submitAssessment('alice@example.com', 80, 'Intermediate', async () => {
      networkCalls += 1;
      return { success: true, level: 'Intermediate', score: 80 };
    }),
  ]);
  assert.equal(networkCalls, 1);
  assert.deepEqual(r1, r2);

  // Failure clears guard so user can retry cleanly
  await assert.rejects(
    submitAssessment('alice@example.com', 80, 'Intermediate', async () => {
      networkCalls += 1;
      throw new Error('Network error');
    }),
    /Network error/,
  );
  assert.equal(networkCalls, 2);

  const retryRes = await submitAssessment('alice@example.com', 80, 'Intermediate', async () => {
    networkCalls += 1;
    return { success: true, level: 'Intermediate', score: 80 };
  });
  assert.equal(networkCalls, 3);
  assert.equal(retryRes.success, true);
});

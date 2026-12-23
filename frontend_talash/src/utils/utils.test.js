import assert from 'node:assert/strict';
import { test } from 'node:test';

import { formatResult, formatScore, formatYears, parseJson, toPercent } from './format.js';
import { formatGrade, gradeClass } from './grades.js';
import { rankCandidates, summarizeScores } from './ranking.js';
import { averageScore, createEntries, describeFailures, updateEntries } from './uploadEntries.js';
import { wait } from './wait.js';

test('parseJson falls back on missing, damaged or unexpected values', () => {
  assert.deepEqual(parseJson('["a"]', []), ['a']);
  for (const text of [null, undefined, '', '{broken', 'null', '{"a":1}', '5']) {
    assert.deepEqual(parseJson(text, []), []);
  }
  assert.deepEqual(parseJson('[]', {}), {});
});

test('scores are formatted and limited to their bar', () => {
  assert.equal(formatScore(0), '0.0');
  assert.equal(formatScore(null), '--');
  assert.equal(formatScore(71.26), '71.3');
  assert.deepEqual([toPercent(20, 40), toPercent(110, 100), toPercent(null, 10), toPercent(5, 0)], [50, 100, 0, 0]);
});

test('education details are read from the fields the API sends', () => {
  assert.equal(formatYears(2004, 2008), '2004 - 2008');
  assert.equal(formatYears(null, 2008), 'Until 2008');
  assert.equal(formatYears(null, null), 'Dates not given');
  assert.equal(formatResult({ cgpa: 3.5, cgpa_scale: 4, percentage: null }), 'CGPA: 3.5/4');
  assert.equal(formatResult({ cgpa: null, cgpa_scale: null, percentage: 81 }), 'Marks: 81%');
  assert.equal(formatResult({}), 'Result not given');
});

test('every grade word the API uses has a color', () => {
  const neutral = gradeClass(null);
  const words = ['EXCEPTIONAL', 'EXCELLENT', 'STRONG', 'GOOD', 'SATISFACTORY', 'AVERAGE', 'FAIR', 'DEVELOPING', 'WEAK'];
  for (const word of words) assert.notEqual(gradeClass(word), neutral, word);
  assert.notEqual(gradeClass('EXCELLENT'), gradeClass('WEAK'));
  assert.equal(gradeClass('excellent'), gradeClass('EXCELLENT'));
  assert.equal(formatGrade(null), 'N/A');
});

const scored = (id, overall, research = null) => ({
  id, candidate_id: `cv_${id}`, name: `Person ${id}`, cv_summary: { overall_score: overall, research_score: research },
});

test('ranking skips candidates without the chosen score', () => {
  const candidates = [scored(1, 60, 90), scored(2, 80), { id: 3, cv_summary: null }, scored(4, 0, 10)];
  assert.deepEqual(rankCandidates(candidates, 'total').map((c) => [c.rank, c.id]), [[1, 2], [2, 1], [3, 4]]);
  assert.deepEqual(rankCandidates(candidates, 'research').map((c) => c.id), [1, 4]);
});

test('score summary counts each candidate once', () => {
  const summary = summarizeScores([scored(1, 90), scored(2, 89.95), scored(3, 70), scored(4, 20), { id: 5, cv_summary: null }]);
  assert.deepEqual(summary.distribution.map((band) => band.count), [1, 1, 1, 1]);
  assert.equal(summary.highest, 90);
  assert.equal(summary.total, 5);
  assert.equal(summarizeScores([]), null);
});

const progress = (completed, failedIds = []) => ({
  completed_count: completed, failed_count: failedIds.length, failed_cv_ids: failedIds,
});

test('an earlier score is not shown before this upload has processed the CV', () => {
  const entries = createEntries([{ cv_id: 'cv_1' }, { cv_id: 'cv_2' }], 'cvs.pdf');
  const candidates = [scored(1, 71), scored(2, 55)];

  assert.deepEqual(updateEntries(entries, progress(0), candidates).map((e) => [e.status, e.score]),
    [['processing', null], ['processing', null]]);
  assert.deepEqual(updateEntries(entries, progress(1), candidates).map((e) => [e.status, e.score]),
    [['verified', 71], ['processing', null]]);
  assert.deepEqual(updateEntries(entries, progress(1, ['cv_1']), candidates).map((e) => [e.status, e.score]),
    [['error', null], ['verified', 55]]);
});

test('upload results are summarized', () => {
  const entries = [{ status: 'verified', score: 60 }, { status: 'verified', score: 80 }, { status: 'error', score: null }];
  assert.equal(averageScore(entries), 70);
  assert.equal(averageScore([]), null);
  assert.match(describeFailures(entries), /^1 of 3 CVs/);
  assert.match(describeFailures([{ status: 'error' }]), /^This CV/);
  assert.equal(describeFailures([{ status: 'verified' }]), '');
});

test('wait stops when it is aborted', async () => {
  const controller = new AbortController();
  const waiting = wait(60_000, controller.signal);
  controller.abort(new Error('left the page'));
  await assert.rejects(waiting, /left the page/);
  await assert.rejects(wait(1, controller.signal), /left the page/);
  await wait(1, new AbortController().signal);
});

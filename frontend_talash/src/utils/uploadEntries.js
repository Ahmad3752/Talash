/** One entry per CV in the PDF, in the order the server processes them. */
export const createEntries = (cvs, filename) => cvs.map((cv) => ({
  cvId: cv.cv_id,
  filename,
  preview: cv.preview,
  status: 'processing',
  name: null,
  score: null,
}));

/**
 * Combine the server's upload progress with the candidate list. The score is only
 * taken once this upload has processed the CV, because a CV that was uploaded
 * before still shows its old score until then.
 */
export const updateEntries = (entries, progress, candidates) => {
  const processed = progress.completed_count + progress.failed_count;
  const failed = new Set(progress.failed_cv_ids);

  return entries.map((entry, index) => {
    if (failed.has(entry.cvId)) return { ...entry, status: 'error' };
    if (index >= processed) return entry;

    const candidate = candidates.find((item) => item.candidate_id === entry.cvId);
    return {
      ...entry,
      status: 'verified',
      name: candidate?.name ?? entry.name,
      score: candidate?.cv_summary?.overall_score ?? null,
    };
  });
};

export const averageScore = (entries) => {
  const scores = entries.map((entry) => entry.score).filter(Number.isFinite);
  return scores.length > 0 ? scores.reduce((sum, score) => sum + score, 0) / scores.length : null;
};

export const describeFailures = (entries) => {
  const failed = entries.filter((entry) => entry.status === 'error').length;
  if (failed === 0) return '';
  const subject = entries.length === 1 ? 'This CV' : `${failed} of ${entries.length} CVs`;
  return `${subject} could not be processed. Upload the PDF again to retry.`;
};

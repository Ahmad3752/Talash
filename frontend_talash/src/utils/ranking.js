const SCORE_FIELDS = {
  total: 'overall_score',
  education: 'education_score',
  experience: 'experience_score',
  research: 'research_score',
};

export const getScore = (candidate, basis) => candidate?.cv_summary?.[SCORE_FIELDS[basis]] ?? null;

export const rankCandidates = (candidates, basis) => candidates
  .map((candidate) => ({ ...candidate, score: getScore(candidate, basis) }))
  .filter((candidate) => candidate.score !== null)
  .sort((a, b) => b.score - a.score)
  .map((candidate, index) => ({ ...candidate, rank: index + 1 }));

/** Statistics on the total score, or null when nobody has been scored yet. */
export const summarizeScores = (candidates) => {
  const scores = candidates.map((c) => getScore(c, 'total')).filter((score) => score !== null);
  if (scores.length === 0) return null;

  const countBetween = (low, high) => scores.filter((score) => score >= low && score < high).length;
  return {
    highest: Math.max(...scores),
    average: scores.reduce((sum, score) => sum + score, 0) / scores.length,
    total: candidates.length,
    distribution: [
      { label: '90+', count: countBetween(90, Infinity) },
      { label: '80–89', count: countBetween(80, 90) },
      { label: '70–79', count: countBetween(70, 80) },
      { label: 'Below 70', count: countBetween(-Infinity, 70) },
    ],
  };
};

import { usePolledResource } from './usePolledResource';

const REFRESH_MS = 10000;
const NO_CANDIDATES = [];

const isWaitingForScores = (candidates) => (
  candidates.length === 0 || candidates.some((candidate) => !candidate.cv_summary)
);

export function useCandidates() {
  const { data, loading, error, retry } = usePolledResource('/candidates', isWaitingForScores, REFRESH_MS);
  return { candidates: data ?? NO_CANDIDATES, loading, error: data ? '' : error, retry };
}

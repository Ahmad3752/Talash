import { usePolledResource } from './usePolledResource';

const REFRESH_MS = 5000;

const isBeingScored = (candidate) => !candidate.cv_summary;

export function useCandidate(id) {
  const { data, ...rest } = usePolledResource(`/candidates/${encodeURIComponent(id)}`, isBeingScored, REFRESH_MS);
  return { candidate: data, ...rest };
}

/** Parse JSON stored as text. Returns `fallback` if it is missing, damaged or another kind of value. */
export const parseJson = (text, fallback) => {
  try {
    const value = JSON.parse(text);
    const sameKind = value !== null
      && typeof value === typeof fallback
      && Array.isArray(value) === Array.isArray(fallback);
    return sameKind ? value : fallback;
  } catch {
    return fallback;
  }
};

export const formatScore = (score, placeholder = '--') => (
  Number.isFinite(score) ? score.toFixed(1) : placeholder
);

export const toPercent = (score, max) => (
  max > 0 && Number.isFinite(score) ? Math.min(Math.max((score / max) * 100, 0), 100) : 0
);

export const formatYears = (start, end) => {
  if (!start && !end) return 'Dates not given';
  if (!start) return `Until ${end}`;
  return `${start} - ${end || 'Present'}`;
};

export const formatResult = ({ cgpa, cgpa_scale: scale, percentage }) => {
  if (cgpa != null) return `CGPA: ${cgpa}${scale ? `/${scale}` : ''}`;
  if (percentage != null) return `Marks: ${percentage}%`;
  return 'Result not given';
};

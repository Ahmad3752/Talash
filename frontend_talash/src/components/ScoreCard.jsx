import { toPercent } from '../utils/format';

const barColor = (percent) => {
  if (percent >= 70) return 'bg-brand-green';
  if (percent >= 40) return 'bg-brand-amber';
  return 'bg-brand-rose';
};

const ScoreCard = ({ label, score, max, reason }) => {
  const percent = toPercent(score, max);

  return (
    <div className="glass-card p-4 mb-4 hover:bg-white/[0.05] transition-colors">
      <div className="flex items-start justify-between mb-2">
        <span className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>{label}</span>
        <span className="text-sm font-mono font-bold text-brand-teal">{score ?? '--'}/{max}</span>
      </div>
      <div className="h-2 bg-white/10 rounded-full overflow-hidden mb-2">
        <div
          className={`h-full transition-all duration-500 ease-out ${barColor(percent)}`}
          style={{ width: `${percent}%` }}
        />
      </div>
      {reason && (
        <p className="text-xs italic leading-tight" style={{ color: 'var(--text-muted)' }}>{reason}</p>
      )}
    </div>
  );
};

export default ScoreCard;

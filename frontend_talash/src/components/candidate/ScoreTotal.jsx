import GradeBadge from '../GradeBadge';

const ScoreTotal = ({ score, max, grade }) => (
  <div className="mb-6 p-4 glass-card bg-brand-teal/5 border border-brand-teal/20 rounded-lg">
    <div className="flex items-center justify-between">
      <span className="text-sm font-bold" style={{ color: 'var(--text-secondary)' }}>Raw Score</span>
      <div className="flex items-center gap-2">
        <span className="text-2xl font-black font-mono text-brand-teal">{score ?? '--'}</span>
        <span className="text-sm" style={{ color: 'var(--text-muted)' }}>/{max}</span>
        <GradeBadge grade={grade} />
      </div>
    </div>
  </div>
);

export default ScoreTotal;

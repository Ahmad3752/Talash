import { ArrowUpRight, Medal } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import ErrorMessage from '../ErrorMessage';
import GradeBadge from '../GradeBadge';
import { formatScore } from '../../utils/format';

const MEDALS = {
  1: { color: '#FFD700', bg: 'rgba(255,215,0,0.12)', border: 'rgba(255,215,0,0.35)' },
  2: { color: '#C0C0C0', bg: 'rgba(192,192,192,0.12)', border: 'rgba(192,192,192,0.35)' },
  3: { color: '#CD7F32', bg: 'rgba(205,127,50,0.12)', border: 'rgba(205,127,50,0.35)' },
};

const NO_MEDAL = {
  color: 'var(--accent)',
  bg: 'color-mix(in srgb, var(--accent) 10%, transparent)',
  border: 'color-mix(in srgb, var(--accent) 25%, transparent)',
};

const COLUMNS = ['Rank', 'Candidate', 'Score', 'Overall grade'];

const scoreColor = (score) => {
  if (score >= 90) return '#22c55e';
  if (score >= 75) return '#00e5cc';
  if (score >= 60) return '#f59e0b';
  return '#ef4444';
};

const ScorePill = ({ score }) => {
  const color = scoreColor(score);
  return (
    <span
      className="font-mono font-bold text-sm px-3 py-1 rounded-full"
      style={{
        background: `color-mix(in srgb, ${color} 12%, transparent)`,
        color,
        border: `1px solid color-mix(in srgb, ${color} 30%, transparent)`,
      }}
    >
      {formatScore(score)}
    </span>
  );
};

const LoadingRow = () => (
  <tr>
    {['2rem', '10rem', '4rem', '5rem'].map((width) => (
      <td key={width} className="px-6 py-4">
        <div className="h-5 rounded-lg animate-pulse" style={{ background: 'var(--bg-border)', width }} />
      </td>
    ))}
  </tr>
);

const RankedRow = ({ candidate }) => {
  const navigate = useNavigate();
  const path = `/candidates/${candidate.id}`;
  const medal = MEDALS[candidate.rank];
  const style = medal || NO_MEDAL;

  return (
    <tr
      onClick={() => navigate(path)}
      className={`cursor-pointer group transition-all duration-200 ${medal ? '' : 'hover:bg-white/5'}`}
      style={{ background: medal?.bg, borderBottom: '1px solid var(--bg-border)' }}
    >
      <td className="px-6 py-4">
        <div
          className="w-9 h-9 rounded-full flex items-center justify-center text-sm font-bold font-mono"
          style={{ background: style.bg, border: `1.5px solid ${style.border}`, color: style.color }}
        >
          {candidate.rank}
        </div>
      </td>
      <td className="px-6 py-4">
        <div className="flex items-center gap-3">
          <div
            aria-hidden="true"
            className="w-9 h-9 rounded-xl flex items-center justify-center text-sm font-bold uppercase flex-shrink-0"
            style={{ background: style.bg, color: style.color, border: `1px solid ${style.border}` }}
          >
            {candidate.name?.charAt(0) || '?'}
          </div>
          <div>
            {/* The link makes the row reachable by keyboard. */}
            <Link
              to={path}
              onClick={(event) => event.stopPropagation()}
              className="font-semibold text-sm"
              style={{ color: 'var(--text-primary)' }}
            >
              {candidate.name || 'Name not found'}
            </Link>
            <div className="text-xs" style={{ color: 'var(--text-secondary)' }}>{candidate.email}</div>
          </div>
        </div>
      </td>
      <td className="px-6 py-4"><ScorePill score={candidate.score} /></td>
      <td className="px-6 py-4">
        <div className="flex items-center gap-2">
          <GradeBadge grade={candidate.cv_summary.overall_grade} />
          <ArrowUpRight
            aria-hidden="true"
            className="w-4 h-4 opacity-0 group-hover:opacity-100 transition-opacity ml-1"
            style={{ color: 'var(--accent)' }}
          />
        </div>
      </td>
    </tr>
  );
};

const Leaderboard = ({ ranked, topN, basisLabel, loading, error, onRetry }) => {
  const visible = ranked.slice(0, topN);

  const renderRows = () => {
    if (loading) return Array.from({ length: 5 }, (_, index) => <LoadingRow key={index} />);
    if (visible.length > 0) return visible.map((candidate) => <RankedRow key={candidate.id} candidate={candidate} />);
    return (
      <tr>
        <td colSpan={COLUMNS.length} className="px-6 py-16 text-center" style={{ color: 'var(--text-secondary)' }}>
          {error
            ? <ErrorMessage message={error} onRetry={onRetry} />
            : 'No ranked candidates yet. Upload and process CVs first.'}
        </td>
      </tr>
    );
  };

  return (
    <div className="rounded-2xl overflow-hidden" style={{ background: 'var(--bg-surface)', border: '1px solid var(--bg-border)' }}>
      <div className="px-6 py-4 flex items-center gap-2 border-b" style={{ borderColor: 'var(--bg-border)' }}>
        <Medal className="w-4 h-4" style={{ color: 'var(--accent)' }} aria-hidden="true" />
        <span className="font-semibold" style={{ color: 'var(--text-primary)' }}>Leaderboard</span>
        <span
          className="ml-auto text-xs font-mono px-2 py-0.5 rounded-full"
          style={{ background: NO_MEDAL.bg, color: NO_MEDAL.color, border: `1px solid ${NO_MEDAL.border}` }}
        >
          {basisLabel}
        </span>
      </div>

      <table className="w-full text-left border-collapse">
        <thead>
          <tr style={{ background: 'color-mix(in srgb, var(--bg-border) 40%, transparent)' }}>
            {COLUMNS.map((column) => (
              <th
                key={column}
                className="px-6 py-3 text-[10px] font-mono uppercase tracking-widest"
                style={{ color: 'var(--text-secondary)' }}
              >
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>{renderRows()}</tbody>
      </table>

      {visible.length > 0 && (
        <div
          className="px-6 py-3 text-xs flex items-center justify-between"
          style={{ borderTop: '1px solid var(--bg-border)', color: 'var(--text-secondary)' }}
        >
          <span>Showing {visible.length} of {ranked.length} scored candidates</span>
          <span className="font-mono">Sorted by · {basisLabel}</span>
        </div>
      )}
    </div>
  );
};

export default Leaderboard;

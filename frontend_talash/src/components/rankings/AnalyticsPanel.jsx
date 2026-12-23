import { BarChart3, Star, TrendingUp, Users } from 'lucide-react';
import { formatScore, toPercent } from '../../utils/format';

const Panel = ({ icon: Icon, title, children }) => (
  <div className="rounded-2xl p-5" style={{ background: 'var(--bg-surface)', border: '1px solid var(--bg-border)' }}>
    <div className="flex items-center gap-2 mb-4">
      <Icon className="w-4 h-4" style={{ color: 'var(--accent)' }} aria-hidden="true" />
      <span className="font-semibold text-sm" style={{ color: 'var(--text-primary)' }}>{title}</span>
    </div>
    {children}
  </div>
);

const Placeholders = ({ count, className }) => (
  Array.from({ length: count }, (_, index) => (
    <div key={index} className={`animate-pulse ${className}`} style={{ background: 'var(--bg-border)' }} />
  ))
);

const StatSummaryCard = ({ label, value, icon: Icon }) => (
  <div
    className="flex items-center gap-4 p-4 rounded-xl"
    style={{ background: 'color-mix(in srgb, var(--accent) 7%, var(--bg-surface))', border: '1px solid var(--bg-border)' }}
  >
    <div
      className="w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0"
      style={{ background: 'color-mix(in srgb, var(--accent) 15%, transparent)' }}
    >
      <Icon className="w-5 h-5" style={{ color: 'var(--accent)' }} aria-hidden="true" />
    </div>
    <div>
      <div className="text-xs" style={{ color: 'var(--text-secondary)' }}>{label}</div>
      <div className="text-xl font-bold font-mono" style={{ color: 'var(--text-primary)' }}>{value}</div>
    </div>
  </div>
);

const DistributionBar = ({ label, count, max }) => (
  <div className="flex items-center gap-3">
    <span className="text-xs font-mono w-16 flex-shrink-0 text-right" style={{ color: 'var(--text-secondary)' }}>{label}</span>
    <div className="flex-1 rounded-full h-2 overflow-hidden" style={{ background: 'var(--bg-border)' }}>
      <div
        className="h-full rounded-full transition-all duration-700"
        style={{
          width: `${toPercent(count, max)}%`,
          background: 'linear-gradient(90deg, var(--accent), color-mix(in srgb, var(--accent) 60%, #7c3aed))',
        }}
      />
    </div>
    <span className="text-xs font-bold w-6 text-right" style={{ color: 'var(--text-primary)' }}>{count}</span>
  </div>
);

const Distribution = ({ stats }) => {
  if (!stats) return <p className="text-sm text-center py-6" style={{ color: 'var(--text-secondary)' }}>No data yet</p>;

  const max = Math.max(...stats.distribution.map((band) => band.count));
  return (
    <>
      <div className="flex flex-col gap-4">
        {stats.distribution.map((band) => <DistributionBar key={band.label} {...band} max={max} />)}
      </div>
      <div
        className="mt-5 pt-4 text-xs flex items-center justify-between"
        style={{ borderTop: '1px solid var(--bg-border)', color: 'var(--text-secondary)' }}
      >
        <span>Based on Total Score</span>
        <span className="font-mono">{stats.total} candidates</span>
      </div>
    </>
  );
};

const AnalyticsPanel = ({ stats, loading }) => (
  <div className="flex flex-col gap-4">
    <Panel icon={TrendingUp} title="Summary Stats">
      <div className="flex flex-col gap-3">
        {loading ? <Placeholders count={3} className="h-16 rounded-xl" /> : (
          <>
            <StatSummaryCard label="Highest Score" value={formatScore(stats?.highest, '—')} icon={Star} />
            <StatSummaryCard label="Average Score" value={formatScore(stats?.average, '—')} icon={TrendingUp} />
            <StatSummaryCard label="Total Candidates" value={stats?.total ?? '—'} icon={Users} />
          </>
        )}
      </div>
    </Panel>

    <Panel icon={BarChart3} title="Score Distribution">
      {loading
        ? <div className="flex flex-col gap-4"><Placeholders count={4} className="h-3 rounded" /></div>
        : <Distribution stats={stats} />}
    </Panel>
  </div>
);

export default AnalyticsPanel;

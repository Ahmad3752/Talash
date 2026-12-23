const BasisCard = ({ icon: Icon, title, active, onClick }) => (
  <button
    type="button"
    aria-pressed={active}
    onClick={onClick}
    className="flex flex-col gap-1.5 px-5 py-4 rounded-2xl text-left transition-all duration-300 flex-1 min-w-[120px]"
    style={{
      background: active
        ? 'color-mix(in srgb, var(--accent) 12%, var(--bg-surface))'
        : 'var(--bg-surface)',
      border: `1.5px solid ${active ? 'var(--accent)' : 'var(--bg-border)'}`,
      boxShadow: active ? '0 0 20px color-mix(in srgb, var(--accent) 18%, transparent)' : 'none',
      color: active ? 'var(--accent)' : 'var(--text-secondary)',
    }}
  >
    <Icon
      className="w-5 h-5"
      style={{ color: active ? 'var(--accent)' : 'var(--text-secondary)' }}
    />
    <div className="font-semibold text-sm" style={{ color: active ? 'var(--accent)' : 'var(--text-primary)' }}>
      {title}
    </div>
    <div className="text-[11px]" style={{ color: 'var(--text-secondary)' }}>
      Rank by metric
    </div>
  </button>
);

const TOP_N_OPTIONS = [5, 10, 20, 50];

const TopNSelector = ({ value, onChange }) => (
  <div
    className="flex gap-1 p-1 rounded-xl"
    style={{ background: 'var(--bg-surface)', border: '1px solid var(--bg-border)' }}
  >
    {TOP_N_OPTIONS.map((n) => (
      <button
        key={n}
        type="button"
        aria-pressed={value === n}
        onClick={() => onChange(n)}
        className="px-4 py-1.5 rounded-lg text-sm font-semibold transition-all duration-200"
        style={{
          background: value === n ? 'var(--accent)' : 'transparent',
          color: value === n ? 'var(--bg-base)' : 'var(--text-secondary)',
        }}
      >
        Top {n}
      </button>
    ))}
  </div>
);

const RankingControls = ({ options, basis, onBasisChange, topN, onTopNChange }) => (
  <div
    className="p-5 rounded-2xl"
    style={{
      background: 'var(--bg-surface)',
      border: '1px solid var(--bg-border)',
    }}
  >
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div>
        <p className="text-xs font-mono uppercase tracking-widest mb-3" style={{ color: 'var(--text-secondary)' }}>
          Ranking Basis
        </p>
        <div className="flex flex-wrap gap-3">
          {options.map((opt) => (
            <BasisCard
              key={opt.key}
              icon={opt.icon}
              title={opt.label}
              active={basis === opt.key}
              onClick={() => onBasisChange(opt.key)}
            />
          ))}
        </div>
      </div>

      <div className="flex flex-col gap-2">
        <p className="text-xs font-mono uppercase tracking-widest" style={{ color: 'var(--text-secondary)' }}>
          Display
        </p>
        <TopNSelector value={topN} onChange={onTopNChange} />
      </div>
    </div>
  </div>
);

export default RankingControls;

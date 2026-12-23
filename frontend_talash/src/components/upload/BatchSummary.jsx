import { AlertCircle, ArrowRight, CheckCircle, XCircle } from 'lucide-react';
import { Link } from 'react-router-dom';
import { formatScore } from '../../utils/format';

const STATUSES = {
  processing: { label: 'PROCESSING', className: 'border-brand-amber/40 bg-brand-amber/10 text-brand-amber' },
  verified: { label: 'VERIFIED', icon: CheckCircle, className: 'border-brand-green/40 bg-brand-green/10 text-brand-green' },
  error: { label: 'FAILED', icon: XCircle, className: 'border-brand-rose/40 bg-brand-rose/10 text-brand-rose' },
};

const Count = ({ label, value, className }) => (
  <div className="flex justify-between items-end border-b border-white/5 pb-4">
    <span className="text-xs font-mono uppercase" style={{ color: 'var(--text-muted)' }}>{label}</span>
    <span className={`text-2xl font-mono font-bold ${className}`}>{value}</span>
  </div>
);

const Entry = ({ entry }) => {
  const { label, icon: Icon, className } = STATUSES[entry.status];
  return (
    <div className="rounded-lg border border-white/10 bg-white/[0.03] p-3">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="text-sm font-bold truncate" style={{ color: 'var(--text-primary)' }}>{entry.filename}</div>
          <div className="text-xs truncate" style={{ color: 'var(--text-muted)' }}>{entry.name || entry.preview || entry.cvId}</div>
        </div>
        <div className={`shrink-0 inline-flex items-center gap-1.5 rounded-full border px-2 py-1 text-[10px] font-mono font-bold uppercase ${className}`}>
          {Icon ? <Icon className="w-3 h-3" aria-hidden="true" /> : <span className="cv-status-spinner" aria-hidden="true" />}
          {label}
        </div>
      </div>
      {entry.status === 'verified' && (
        <div className="mt-3 flex items-center justify-between border-t border-white/5 pt-3">
          <span className="text-xs font-mono uppercase" style={{ color: 'var(--text-muted)' }}>Score</span>
          <span className="font-mono font-bold text-brand-green">{formatScore(entry.score)}</span>
        </div>
      )}
    </div>
  );
};

const BatchSummary = ({ summary, entries }) => (
  <div className="glass-card p-6 h-full">
    <h3 className="text-lg mb-6 flex items-center gap-2" style={{ color: 'var(--text-primary)' }}>
      <CheckCircle className="w-5 h-5 text-brand-teal" aria-hidden="true" />
      Batch Summary
    </h3>

    {!summary ? (
      <div className="text-center py-10">
        <AlertCircle className="w-12 h-12 mx-auto mb-4" style={{ color: 'var(--bg-border)' }} aria-hidden="true" />
        <p className="text-sm italic" style={{ color: 'var(--text-muted)' }}>No recent uploads in this session.</p>
      </div>
    ) : (
      <div className="space-y-6">
        <Count label="Candidates" value={summary.candidates_count} className="text-brand-teal" />
        <Count label="New Profiles" value={summary.new_count} className="text-brand-green" />
        <Count label="Already Stored" value={summary.existing_count} className="text-brand-amber" />

        <div className="space-y-3">
          <div className="text-xs font-mono uppercase tracking-widest" style={{ color: 'var(--text-muted)' }}>CVs</div>
          {entries.map((entry) => <Entry key={entry.cvId} entry={entry} />)}
        </div>

        <Link
          to="/candidates"
          className="w-full mt-6 py-4 rounded-xl border border-brand-teal/30 text-brand-teal flex items-center justify-center gap-2 font-bold hover:bg-brand-teal/5 transition-all"
        >
          View Candidates <ArrowRight className="w-4 h-4" aria-hidden="true" />
        </Link>
      </div>
    )}
  </div>
);

export default BatchSummary;

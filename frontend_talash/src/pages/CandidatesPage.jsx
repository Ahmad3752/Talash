import { useState } from 'react';
import { ArrowUpRight, Loader2, Search, Users } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import ErrorMessage from '../components/ErrorMessage';
import GradeBadge from '../components/GradeBadge';
import SkeletonLoader from '../components/SkeletonLoader';
import StatChip from '../components/StatChip';
import { useCandidates } from '../hooks/useCandidates';
import { formatScore } from '../utils/format';

const LoadingRow = () => (
  <tr>
    <td className="px-6 py-4"><SkeletonLoader className="h-10 w-48" /></td>
    <td className="px-6 py-4"><SkeletonLoader className="h-6 w-24" /></td>
    <td className="px-6 py-4 text-right"><SkeletonLoader className="h-6 w-12 ml-auto" /></td>
    <td className="px-6 py-4 text-center"><SkeletonLoader className="h-6 w-12 mx-auto" /></td>
    <td className="px-6 py-4"></td>
  </tr>
);

const CandidateRow = ({ candidate }) => {
  const navigate = useNavigate();
  const path = `/candidates/${candidate.id}`;
  const summary = candidate.cv_summary;

  return (
    <tr onClick={() => navigate(path)} className="hover:bg-white/5 cursor-pointer transition-colors group">
      <td className="px-6 py-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg bg-brand-teal/10 flex items-center justify-center text-brand-teal font-bold uppercase" aria-hidden="true">
            {candidate.name?.charAt(0) || '?'}
          </div>
          <div>
            {/* The link makes the row reachable by keyboard. */}
            <Link to={path} onClick={(event) => event.stopPropagation()} className="font-bold" style={{ color: 'var(--text-primary)' }}>
              {candidate.name || 'Name not found'}
            </Link>
            <div className="text-xs" style={{ color: 'var(--text-muted)' }}>{candidate.email}</div>
          </div>
        </div>
      </td>
      <td className="px-6 py-4">
        <div className={`flex items-center gap-2 text-xs font-mono uppercase ${summary ? 'text-brand-green' : 'text-brand-amber'}`}>
          <div className="w-1.5 h-1.5 rounded-full bg-current animate-pulse" />
          {summary ? summary.overall_status || 'VERIFIED' : 'PROCESSING'}
        </div>
      </td>
      <td className="px-6 py-4 text-right font-mono font-bold" style={{ color: 'var(--text-secondary)' }}>
        {formatScore(summary?.overall_score)}
      </td>
      <td className="px-6 py-4 text-center">
        <GradeBadge grade={summary?.overall_grade} />
      </td>
      <td className="px-6 py-4 text-right">
        <ArrowUpRight className="w-5 h-5 inline text-[var(--text-muted)] group-hover:text-[var(--accent)]" aria-hidden="true" />
      </td>
    </tr>
  );
};

const CandidatesPage = () => {
  const { candidates, loading, error, retry } = useCandidates();
  const [search, setSearch] = useState('');

  const query = search.trim().toLowerCase();
  const matches = candidates.filter((candidate) => (
    !query || [candidate.name, candidate.email].some((text) => text?.toLowerCase().includes(query))
  ));

  const renderRows = () => {
    if (loading) return Array.from({ length: 5 }, (_, index) => <LoadingRow key={index} />);
    if (matches.length > 0) return matches.map((candidate) => <CandidateRow key={candidate.id} candidate={candidate} />);
    return (
      <tr>
        <td colSpan="5" className="px-6 py-10 text-center italic" style={{ color: 'var(--text-muted)' }}>
          {error ? <ErrorMessage message={error} onRetry={retry} /> : 'No candidates found.'}
        </td>
      </tr>
    );
  };

  return (
    <div className="max-w-7xl mx-auto py-10 px-6">
      <div className="flex justify-between items-end mb-10">
        <div>
          <h1 className="text-4xl mb-2" style={{ color: 'var(--text-primary)' }}>Candidate Database</h1>
          <p style={{ color: 'var(--text-secondary)' }}>Manage and rank your talent pool with AI-driven insights.</p>
        </div>
        <div className="relative w-80">
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4" style={{ color: 'var(--text-muted)' }} aria-hidden="true" />
          <input
            type="search"
            aria-label="Search candidates by name or email"
            placeholder="Search candidates..."
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            className="w-full pl-12 pr-4 py-3 bg-white/5 border border-white/10 rounded-xl focus:outline-none focus:border-brand-teal/50 transition-all font-inter"
            style={{ color: 'var(--text-primary)' }}
          />
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-10">
        <StatChip label="Total Candidates" value={candidates.length} icon={Users} />
        <StatChip label="Processing" value={candidates.filter((candidate) => !candidate.cv_summary).length} icon={Loader2} />
      </div>

      <div className="glass-card">
        <table className="w-full text-left border-collapse">
          <thead className="bg-white/5 text-[10px] uppercase font-mono tracking-widest" style={{ color: 'var(--text-muted)' }}>
            <tr>
              <th className="px-6 py-4 font-bold">Candidate</th>
              <th className="px-6 py-4 font-bold">Status</th>
              <th className="px-6 py-4 font-bold text-right">Score</th>
              <th className="px-6 py-4 font-bold text-center">Grade</th>
              <th className="px-6 py-4"><span className="sr-only">Open</span></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/5">{renderRows()}</tbody>
        </table>
      </div>
    </div>
  );
};

export default CandidatesPage;

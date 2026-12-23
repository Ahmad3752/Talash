import { useMemo, useState } from 'react';
import { Briefcase, FlaskConical, GraduationCap, Trophy } from 'lucide-react';
import AnalyticsPanel from '../components/rankings/AnalyticsPanel';
import Leaderboard from '../components/rankings/Leaderboard';
import RankingControls from '../components/rankings/RankingControls';
import { useCandidates } from '../hooks/useCandidates';
import { rankCandidates, summarizeScores } from '../utils/ranking';

const BASIS_OPTIONS = [
  { key: 'total', label: 'Total Score', icon: Trophy },
  { key: 'education', label: 'Education', icon: GraduationCap },
  { key: 'experience', label: 'Experience', icon: Briefcase },
  { key: 'research', label: 'Research', icon: FlaskConical },
];

const RankingsPage = () => {
  const { candidates, loading, error, retry } = useCandidates();
  const [basis, setBasis] = useState('total');
  const [topN, setTopN] = useState(10);

  const ranked = useMemo(() => rankCandidates(candidates, basis), [candidates, basis]);
  const stats = useMemo(() => summarizeScores(candidates), [candidates]);

  return (
    <div className="max-w-7xl mx-auto py-10 px-6">
      <div className="mb-10">
        <h1 className="text-4xl mb-2 flex items-center gap-3" style={{ color: 'var(--text-primary)' }}>
          <span
            className="w-10 h-10 rounded-xl flex items-center justify-center"
            style={{ background: 'color-mix(in srgb, var(--accent) 15%, transparent)' }}
          >
            <Trophy className="w-5 h-5" style={{ color: 'var(--accent)' }} aria-hidden="true" />
          </span>
          Candidate Rankings
        </h1>
        <p style={{ color: 'var(--text-secondary)' }}>
          Compare and rank candidates across multiple evaluation dimensions
        </p>
      </div>

      <section className="mb-8">
        <RankingControls
          options={BASIS_OPTIONS}
          basis={basis}
          onBasisChange={setBasis}
          topN={topN}
          onTopNChange={setTopN}
        />
      </section>

      <div className="grid grid-cols-1 xl:grid-cols-[1fr_320px] gap-6">
        <Leaderboard
          ranked={ranked}
          topN={topN}
          basisLabel={BASIS_OPTIONS.find((option) => option.key === basis).label}
          loading={loading}
          error={error}
          onRetry={retry}
        />
        <AnalyticsPanel stats={stats} loading={loading} />
      </div>
    </div>
  );
};

export default RankingsPage;

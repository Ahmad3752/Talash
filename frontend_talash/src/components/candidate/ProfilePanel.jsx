import { Clock, Mail, Phone } from 'lucide-react';
import { PolarAngleAxis, PolarGrid, PolarRadiusAxis, Radar, RadarChart, ResponsiveContainer } from 'recharts';
import GradeBadge from '../GradeBadge';
import { formatScore, toPercent } from '../../utils/format';

const ProfileCard = ({ candidate, summary }) => {
  const status = summary ? summary.overall_status || 'VERIFIED' : 'PROCESSING';

  return (
    <div className="glass-card p-8 text-center relative overflow-hidden">
      <div className="absolute top-0 right-0 w-32 h-32 bg-brand-teal/5 rounded-bl-full -mr-10 -mt-10" />

      <div className="w-24 h-24 bg-brand-teal/10 border-2 border-brand-teal/20 rounded-2xl flex items-center justify-center text-3xl font-black text-brand-teal mx-auto mb-6 shadow-[0_0_30px_rgba(0,229,204,0.1)]">
        {candidate.name?.charAt(0) || '?'}
      </div>

      <h1 className="text-3xl mb-1" style={{ color: 'var(--text-primary)' }}>{candidate.name || 'Name not found'}</h1>
      <div className="flex items-center justify-center gap-2 text-sm mb-6" style={{ color: 'var(--text-muted)' }}>
        <span className="bg-white/5 px-2 py-0.5 rounded font-mono text-[10px]">ID: {candidate.candidate_id}</span>
      </div>

      <div className="flex flex-col gap-3 text-left mb-8">
        <div className="flex items-center gap-3 text-sm" style={{ color: 'var(--text-secondary)' }}>
          <Mail className="w-4 h-4" aria-hidden="true" /> {candidate.email || 'No email'}
        </div>
        <div className="flex items-center gap-3 text-sm" style={{ color: 'var(--text-secondary)' }}>
          <Phone className="w-4 h-4" aria-hidden="true" /> {candidate.phone || 'No phone'}
        </div>
      </div>

      <div className="pt-6 border-t border-white/5 flex items-center justify-between">
        <div className="text-left">
          <div className="text-[10px] font-mono uppercase tracking-widest mb-1" style={{ color: 'var(--text-muted)' }}>Overall Status</div>
          <div className={`flex items-center gap-2 font-bold text-sm uppercase ${summary ? 'text-brand-green' : 'text-brand-amber'}`}>
            <div className="w-2 h-2 rounded-full bg-current animate-pulse" /> {status}
          </div>
        </div>
        <GradeBadge grade={summary?.overall_grade} />
      </div>
    </div>
  );
};

const ScoreVector = ({ summary }) => {
  const data = [
    { subject: 'Education', score: toPercent(summary?.education_score, 100) },
    { subject: 'Research', score: toPercent(summary?.research_score, 100) },
    { subject: 'Experience', score: toPercent(summary?.experience_score, 100) },
    { subject: 'TVS', score: toPercent(summary?.tvs_score, 100) },
  ];

  return (
    <div className="glass-card p-6">
      <h3 className="text-sm font-mono uppercase tracking-widest mb-8 text-center" style={{ color: 'var(--text-muted)' }}>Score Vector</h3>
      {summary ? (
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <RadarChart cx="50%" cy="50%" outerRadius="80%" data={data}>
              <PolarGrid stroke="var(--bg-border)" />
              <PolarAngleAxis dataKey="subject" tick={{ fill: 'var(--text-muted)', fontSize: 10 }} />
              {/* Without a fixed range the largest score always touches the edge. */}
              <PolarRadiusAxis domain={[0, 100]} tick={false} axisLine={false} />
              <Radar name="Score" dataKey="score" stroke="#00e5cc" fill="#00e5cc" fillOpacity={0.3} />
            </RadarChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <div className="text-center py-10">
          <Clock className="w-10 h-10 text-brand-amber mx-auto mb-3" aria-hidden="true" />
          <p className="text-brand-amber font-mono text-xs">SCORING IN PROGRESS...</p>
        </div>
      )}
      <div className="mt-4 text-center">
        <div className="text-4xl font-black font-mono text-brand-teal">{formatScore(summary?.overall_score)}</div>
        <div className="text-[10px] font-mono uppercase tracking-tighter" style={{ color: 'var(--text-muted)' }}>Weighted Aggregate</div>
      </div>
    </div>
  );
};

const ProfilePanel = ({ candidate }) => (
  <div className="lg:col-span-4 space-y-6">
    <ProfileCard candidate={candidate} summary={candidate.cv_summary} />
    <ScoreVector summary={candidate.cv_summary} />
  </div>
);

export default ProfilePanel;

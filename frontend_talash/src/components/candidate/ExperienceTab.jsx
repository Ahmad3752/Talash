import BadgeFlag from '../BadgeFlag';
import ScoreCard from '../ScoreCard';
import SectionTitle from '../SectionTitle';
import StatChip from '../StatChip';
import { formatYears, parseJson } from '../../utils/format';
import ScoreTotal from './ScoreTotal';

const Flags = ({ flags }) => (
  <div className="mt-6 pt-4 border-t border-white/5">
    <h5 className="text-xs font-bold text-brand-rose uppercase mb-3">🚩 Flags</h5>
    <div className="space-y-2">
      {flags.map((flag) => <BadgeFlag key={flag} type="warning" text={flag} />)}
    </div>
  </div>
);

const Gaps = ({ gaps }) => (
  <div className="mt-6 pt-4 border-t border-white/5">
    <h5 className="text-xs font-bold text-brand-amber uppercase mb-3">Employment Gaps</h5>
    <div className="space-y-3">
      {gaps.map((gap) => (
        <div key={gap.period} className="glass-card p-3 bg-amber-500/5 border border-amber-500/20">
          <div className="flex justify-between items-start mb-1">
            <span className="text-sm font-mono" style={{ color: 'var(--text-secondary)' }}>{gap.period}</span>
            <span className="text-xs text-amber-400 font-bold">{gap.months} months</span>
          </div>
          <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
            {gap.justified ? '✓ Justified' : '✗ Not Justified'}
          </p>
        </div>
      ))}
    </div>
  </div>
);

const ExperienceTab = ({ candidate }) => {
  const scores = candidate.professional_experience_scores?.[0];
  const gaps = parseJson(scores?.gaps, []);
  const flags = parseJson(scores?.flags, []);

  return (
    <div className="space-y-8">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
        <StatChip label="Avg Tenure" value={`${scores?.avg_tenure_months || 0}m`} />
        <StatChip label="Total Experience" value={`${scores?.total_experience_months || 0}m`} />
        <StatChip label="Seniority Trend" value={scores?.seniority_trend || 'N/A'} />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
        <div>
          <SectionTitle>Work Experience</SectionTitle>
          {candidate.experience?.length > 0 ? (
            <div className="space-y-4">
              {candidate.experience.map((job) => (
                <div key={job.id} className="glass-card p-4">
                  <div className="font-bold" style={{ color: 'var(--text-primary)' }}>{job.role || 'Role not given'}</div>
                  <div className="text-sm text-brand-teal">{job.company}</div>
                  <div className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>{formatYears(job.start_date, job.end_date)}</div>
                </div>
              ))}
            </div>
          ) : <p className="italic" style={{ color: 'var(--text-muted)' }}>No experience records found.</p>}
        </div>

        <div>
          <SectionTitle>Professional Scoring</SectionTitle>
          {scores && (
            <>
              <ScoreTotal score={scores.raw_score} max={60} grade={scores.grade} />
              <ScoreCard label="Gap Detection" score={scores.gap_detection_score} max={8} />
              <ScoreCard label="Overlap Analysis" score={scores.overlap_analysis_score} max={6} />
              <ScoreCard label="Gap Justification" score={scores.gap_justification_score} max={6} />
              <ScoreCard label="Role Seniority" score={scores.role_seniority_score} max={10} />
              <ScoreCard label="Tenure Consistency" score={scores.tenure_consistency_score} max={8} />
              <ScoreCard label="Domain Continuity" score={scores.domain_continuity_score} max={7} />
              <ScoreCard label="Data Quality Bonus" score={scores.data_quality_bonus} max={15} />
              {flags.length > 0 && <Flags flags={flags} />}
              {gaps.length > 0 && <Gaps gaps={gaps} />}
            </>
          )}
        </div>
      </div>
    </div>
  );
};

export default ExperienceTab;

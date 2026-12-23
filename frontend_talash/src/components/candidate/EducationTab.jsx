import ScoreCard from '../ScoreCard';
import SectionTitle from '../SectionTitle';
import { formatResult, formatYears, parseJson } from '../../utils/format';
import ScoreTotal from './ScoreTotal';

const EducationTab = ({ candidate }) => {
  const scores = candidate.education_scores?.[0];
  const reasons = parseJson(scores?.reasons, {});

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
      <div>
        <SectionTitle>Educational History</SectionTitle>
        {candidate.education?.length > 0 ? (
          <div className="space-y-4">
            {candidate.education.map((edu) => (
              <div key={edu.id} className="glass-card p-4">
                <div className="font-bold" style={{ color: 'var(--text-primary)' }}>{edu.degree || 'Degree not given'}</div>
                <div className="text-sm text-brand-teal">{edu.institution}</div>
                <div className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>
                  {formatYears(edu.start_year, edu.end_year)} • {formatResult(edu)}
                </div>
              </div>
            ))}
          </div>
        ) : <p className="italic" style={{ color: 'var(--text-muted)' }}>No education records found.</p>}
      </div>

      <div>
        <SectionTitle>Academic Scoring Breakdown</SectionTitle>
        {scores && (
          <>
            <ScoreTotal score={scores.raw_score} max={100} grade={scores.grade} />
            <ScoreCard label="Degree Level" score={scores.degree_level_score} max={25} reason={reasons.degree_level_reason} />
            <ScoreCard label="Overall GPA" score={scores.overall_gpa_score} max={30} reason={reasons.overall_gpa_reason} />
            <ScoreCard label="Institution Quality" score={scores.institution_quality_score} max={20} reason={reasons.institution_quality_reason} />
            <ScoreCard label="Academic Consistency" score={scores.consistency_score} max={10} reason={reasons.consistency_reason} />
            <ScoreCard label="Educational Continuity" score={scores.continuity_score} max={10} reason={reasons.continuity_reason} />
            <ScoreCard label="Data Completeness (Bonus)" score={scores.data_completeness_bonus} max={5} reason={reasons.data_completeness_reason} />
          </>
        )}
      </div>
    </div>
  );
};

export default EducationTab;

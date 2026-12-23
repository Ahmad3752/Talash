import { Info } from 'lucide-react';
import GradeBadge from './GradeBadge';
import { parseJson, toPercent } from '../utils/format';

const MAX_SCORE = 40;

const STRENGTHS = [
  { key: 'strong', label: 'Strong', bar: 'bg-brand-green', text: 'text-brand-green', tag: 'border-brand-green text-brand-green' },
  { key: 'partial', label: 'Partial', bar: 'bg-brand-amber', text: 'text-brand-amber', tag: 'border-brand-amber text-brand-amber' },
  { key: 'weak', label: 'Weak', bar: 'bg-brand-rose', text: 'text-brand-rose', tag: 'border-brand-rose text-brand-rose' },
  { key: 'unsupported', label: 'Unsupported', bar: 'bg-slate-500', text: 'text-slate-500', tag: 'border-slate-500 text-slate-500' },
];

const NOT_EVALUATED = { label: 'Not evaluated', tag: 'border-brand-teal text-brand-teal' };

const SUB_SCORES = [
  { field: 'skill_experience_score', label: 'Experience Alignment', max: 18, help: 'How well listed skills match job roles' },
  { field: 'skill_publication_score', label: 'Publication Alignment', max: 12, help: 'Skills appearing in research output' },
  { field: 'skill_consistency_score', label: 'Consistency', max: 10, help: 'Same skills across experience & publications' },
];

const barColor = (percent) => {
  if (percent >= 75) return 'bg-brand-green';
  if (percent >= 50) return 'bg-brand-amber';
  return 'bg-brand-rose';
};

const NotApplicable = ({ reason }) => (
  <div className="flex items-center justify-center py-16">
    <div className="glass-card p-8 bg-white/5 border border-white/10 rounded-lg max-w-md text-center">
      <p className="text-sm font-bold text-brand-amber">⚠️ Not Applicable</p>
      <p className="text-xs mt-2" style={{ color: 'var(--text-muted)' }}>
        {reason || 'Skill alignment scoring not applicable for this candidate.'}
      </p>
    </div>
  </div>
);

const ScoreHeader = ({ score, grade }) => {
  const percent = toPercent(score, MAX_SCORE);
  return (
    <div className="glass-card p-6 bg-gradient-to-r from-brand-teal/10 to-white/5 border border-brand-teal/20">
      <div className="flex items-center justify-between mb-4">
        <span className="text-xs font-mono uppercase tracking-widest" style={{ color: 'var(--text-muted)' }}>Skill Assessment</span>
        <div className="flex items-center gap-3">
          <div className="text-3xl font-black font-mono text-brand-teal">
            {score ?? '--'}
            <span className="text-lg ml-1" style={{ color: 'var(--text-muted)' }}>/{MAX_SCORE}</span>
          </div>
          <GradeBadge grade={grade} />
        </div>
      </div>
      <div className="h-2 bg-white/10 rounded-full overflow-hidden">
        <div className={`h-full transition-all duration-500 ease-out ${barColor(percent)}`} style={{ width: `${percent}%` }} />
      </div>
    </div>
  );
};

const Distribution = ({ counts, total }) => (
  <div className="space-y-4">
    <div className="h-7 bg-white/5 rounded-lg overflow-hidden flex border border-white/10">
      {STRENGTHS.filter(({ key }) => counts[key] > 0).map(({ key, label, bar }) => {
        const percent = toPercent(counts[key], total);
        return (
          <div
            key={key}
            className={`${bar} hover:opacity-80 transition-all`}
            style={{ width: `${percent}%` }}
            title={`${label}: ${counts[key]} (${Math.round(percent)}%)`}
          />
        );
      })}
    </div>

    <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
      {STRENGTHS.map(({ key, label, text }) => (
        <div key={key} className="glass-card p-4 border border-white/10 text-center">
          <div className="text-xs font-mono uppercase mb-2" style={{ color: 'var(--text-muted)' }}>{label}</div>
          <div className={`text-2xl font-black ${text}`}>{counts[key]}</div>
        </div>
      ))}
    </div>
  </div>
);

const SubScore = ({ label, score, max, help }) => {
  const percent = toPercent(score, max);
  return (
    <div className="glass-card p-4 border border-white/10 hover:bg-white/[0.03] transition-colors">
      <div className="flex items-center justify-between mb-3">
        <span className="text-xs font-mono uppercase" style={{ color: 'var(--text-muted)' }}>{label}</span>
        <button type="button" className="relative group cursor-help" aria-label={`${label}: ${help}`}>
          <Info className="w-4 h-4 text-brand-teal/50 group-hover:text-brand-teal transition-colors" />
          <span className="hidden group-hover:block group-focus:block absolute bottom-full right-0 mb-2 px-3 py-2 bg-black/90 text-white text-xs rounded whitespace-nowrap z-10">
            {help}
          </span>
        </button>
      </div>
      <div className="text-2xl font-black font-mono text-brand-teal mb-2">
        {score ?? '--'}
        <span className="text-xs ml-1" style={{ color: 'var(--text-muted)' }}>/{max}</span>
      </div>
      <div className="h-1 bg-white/10 rounded-full overflow-hidden">
        <div className={`h-full transition-all duration-500 ${barColor(percent)}`} style={{ width: `${percent}%` }} />
      </div>
    </div>
  );
};

const SkillTags = ({ skills, details }) => {
  const strengthBySkill = new Map(
    details.map((detail) => [detail.skill?.toLowerCase(), detail.evidence_strength?.toLowerCase()])
  );

  return (
    <div className="flex flex-wrap gap-2">
      {skills.filter((skill) => skill.skill_name).map((skill) => {
        const strength = STRENGTHS.find(({ key }) => key === strengthBySkill.get(skill.skill_name.toLowerCase())) || NOT_EVALUATED;
        return (
          <span
            key={skill.id}
            className={`px-3 py-1.5 rounded-full text-xs font-bold border bg-white/5 transition-all hover:bg-white/10 ${strength.tag}`}
            title={`Evidence: ${strength.label}`}
          >
            {skill.skill_name}
          </span>
        );
      })}
    </div>
  );
};

const SkillsTab = ({ candidate }) => {
  const scores = candidate.skill_alignment_scores?.[0];
  if (!scores?.applicable) return <NotApplicable reason={scores?.applicability_reason} />;

  const counts = Object.fromEntries(STRENGTHS.map(({ key }) => [key, scores[`${key}_count`] || 0]));
  const total = Object.values(counts).reduce((sum, count) => sum + count, 0);

  return (
    <div className="space-y-8">
      <ScoreHeader score={scores.raw_score} grade={scores.grade} />
      {total > 0 && <Distribution counts={counts} total={total} />}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {SUB_SCORES.map(({ field, ...rest }) => <SubScore key={field} score={scores[field]} {...rest} />)}
      </div>

      <div>
        <h4 className="text-xs font-mono uppercase tracking-widest mb-4" style={{ color: 'var(--text-muted)' }}>Skills Listed</h4>
        {candidate.skills?.length > 0
          ? <SkillTags skills={candidate.skills} details={parseJson(scores.skill_details, [])} />
          : <p className="text-xs italic" style={{ color: 'var(--text-muted)' }}>No skills listed in the CV.</p>}
      </div>
    </div>
  );
};

export default SkillsTab;

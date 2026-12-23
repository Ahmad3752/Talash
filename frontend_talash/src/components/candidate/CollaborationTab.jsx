import BadgeFlag from '../BadgeFlag';
import ScoreCard from '../ScoreCard';
import SectionTitle from '../SectionTitle';
import { formatScore, parseJson } from '../../utils/format';

const Fact = ({ label, children, className = 'text-sm' }) => (
  <div className="glass-card p-3 bg-white/5">
    <div className="text-xs uppercase mb-1" style={{ color: 'var(--text-muted)' }}>{label}</div>
    <div className={`font-bold text-brand-teal ${className}`}>{children}</div>
  </div>
);

const Interpretation = ({ title, text }) => (
  <div className="mt-4 p-4 glass-card bg-brand-teal/5 border border-brand-teal/20">
    <h5 className="text-xs font-bold uppercase mb-2" style={{ color: 'var(--text-muted)' }}>{title}</h5>
    <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>{text}</p>
  </div>
);

const TopicVariability = ({ scores }) => (
  <div className="space-y-4">
    <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
      <Fact label="Dominant Theme" className="text-sm truncate">{scores.dominant_theme}</Fact>
      <Fact label="Focus Type">{scores.focus_type}</Fact>
      <Fact label="Topic Trend">{scores.topic_trend}</Fact>
      <Fact label="Themes Identified">{scores.themes_identified}</Fact>
    </div>
    <ScoreCard label="Research Diversity Score" score={scores.diversity_score} max={10} />
    <Interpretation title="Overall Interpretation" text={scores.overall_interpretation} />
  </div>
);

const CoauthorAnalysis = ({ scores }) => {
  const topCollaborators = parseJson(scores.top_collaborators, []).slice(0, 5);

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <Fact label="Unique Co-authors" className="text-lg">{scores.unique_coauthors}</Fact>
        <Fact label="Total Collaborations" className="text-lg">{scores.total_collaborations}</Fact>
        <Fact label="Solo Papers" className="text-lg">{scores.solo_papers}</Fact>
        <Fact label="Avg Authors/Paper" className="text-lg">{formatScore(scores.avg_authors_per_paper)}</Fact>
      </div>

      <div className="grid grid-cols-2 gap-4 mb-6">
        <Fact label="Collaboration Style">{scores.collaboration_style}</Fact>
        <Fact label="International">
          <BadgeFlag type={scores.international_flag ? 'success' : 'info'} text={scores.international_flag ? 'Yes' : 'No'} />
        </Fact>
      </div>

      <ScoreCard label="Network Diversity Score" score={scores.network_diversity_score} max={10} />
      <Interpretation title="Collaboration Interpretation" text={scores.interpretation} />

      {topCollaborators.length > 0 && (
        <div className="mt-4 pt-4 border-t border-white/5">
          <h5 className="text-xs font-bold uppercase mb-3" style={{ color: 'var(--text-muted)' }}>Top Collaborators</h5>
          <div className="space-y-2">
            {topCollaborators.map((person) => (
              <div key={person.name} className="glass-card p-3 bg-white/5 flex justify-between items-center">
                <span className="text-sm" style={{ color: 'var(--text-secondary)' }}>{person.name}</span>
                <span className="text-xs font-mono bg-brand-teal/10 text-brand-teal px-2 py-1 rounded">{person.count} papers</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

const CollaborationTab = ({ candidate }) => {
  const topicScores = candidate.topic_variability_scores?.[0];
  const coauthorScores = candidate.coauthor_analysis_scores?.[0];

  return (
    <div className="space-y-8">
      <div className="glass-card p-6">
        <SectionTitle className="mb-6">📊 Topic Variability</SectionTitle>
        {topicScores
          ? <TopicVariability scores={topicScores} />
          : <p className="italic" style={{ color: 'var(--text-muted)' }}>Topic variability data not available.</p>}
      </div>

      <div className="glass-card p-6">
        <SectionTitle className="mb-6">🤝 Co-Author Analysis</SectionTitle>
        {coauthorScores
          ? <CoauthorAnalysis scores={coauthorScores} />
          : <p className="italic" style={{ color: 'var(--text-muted)' }}>Co-author analysis data not available.</p>}
      </div>
    </div>
  );
};

export default CollaborationTab;

import BadgeFlag from '../BadgeFlag';
import PublicationCard from '../PublicationCard';
import ScoreCard from '../ScoreCard';
import SectionTitle from '../SectionTitle';
import StatChip from '../StatChip';
import { parseJson } from '../../utils/format';
import ScoreTotal from './ScoreTotal';

const ResearchTab = ({ candidate }) => {
  const scores = candidate.research_scores?.[0];
  const warnings = parseJson(scores?.warnings, []);
  const recommendations = parseJson(scores?.recommendations, []);
  const journals = scores?.total_journal_papers || 0;
  const conferences = scores?.total_conference_papers || 0;

  return (
    <div className="space-y-8">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
        <StatChip label="Publications" value={journals + conferences} />
        <StatChip label="Journals" value={journals} />
        <StatChip label="Conference" value={conferences} />
        <StatChip label="Patents" value={scores?.total_patents || 0} />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
        <div>
          <SectionTitle>Key Publications</SectionTitle>
          {candidate.publications?.length > 0 ? (
            <div className="max-h-[500px] overflow-y-auto pr-2">
              {candidate.publications.map((pub) => <PublicationCard key={pub.id} pub={pub} />)}
            </div>
          ) : <p className="italic" style={{ color: 'var(--text-muted)' }}>No publications found.</p>}
        </div>

        <div>
          <SectionTitle>Research Scoring</SectionTitle>
          {scores && (
            <>
              <ScoreTotal score={scores.raw_score} max={100} grade={scores.grade} />
              <ScoreCard label="Publication Quality" score={scores.publication_quality_score} max={35} />
              <ScoreCard label="Authorship Strength" score={scores.authorship_strength_score} max={20} />
              <ScoreCard label="Research Collaboration" score={scores.research_collaboration_score} max={15} />
              <ScoreCard label="Conference Maturity" score={scores.conference_maturity_score} max={12} />
              <ScoreCard label="Patents & Books" score={scores.patents_books_score} max={10} />
              <ScoreCard label="Supervision Record" score={scores.supervision_record_score} max={8} />

              {warnings.length > 0 && (
                <div className="mt-6 pt-4 border-t border-white/5">
                  <h5 className="text-xs font-bold text-brand-amber uppercase mb-3">⚠️ Warnings</h5>
                  <div className="space-y-2">
                    {warnings.map((warning, index) => <BadgeFlag key={index} type="amber" text={warning} />)}
                  </div>
                </div>
              )}

              {recommendations.length > 0 && (
                <div className="mt-6 pt-4 border-t border-white/5">
                  <h5 className="text-xs font-bold text-brand-teal uppercase mb-3">💡 Recommendations</h5>
                  <ul className="space-y-2 text-xs" style={{ color: 'var(--text-muted)' }}>
                    {recommendations.map((text, index) => (
                      <li key={index} className="flex gap-2">
                        <span className="text-brand-teal">→</span> {text}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
};

export default ResearchTab;

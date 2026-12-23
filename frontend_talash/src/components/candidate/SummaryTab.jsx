import { AlertCircle, CheckCircle } from 'lucide-react';
import GradeBadge from '../GradeBadge';
import SectionTitle from '../SectionTitle';
import { formatScore, parseJson, toPercent } from '../../utils/format';
import EmailButton from './EmailButton';

const progressColor = (percent) => {
  if (percent >= 75) return 'bg-green-500';
  if (percent >= 50) return 'bg-amber-500';
  return 'bg-red-500';
};

const TONES = {
  positive: { icon: CheckCircle, text: 'text-green-400', panel: 'bg-green-500/5 border border-green-500/20' },
  negative: { icon: AlertCircle, text: 'text-red-400', panel: 'bg-red-500/5 border border-red-500/20' },
};

const PointList = ({ items, tone, small = false }) => {
  const { icon: Icon, text } = TONES[tone];
  return (
    <ul className={small ? 'space-y-1' : 'space-y-3'}>
      {items.map((item, index) => (
        <li
          key={index}
          className={`flex items-start ${small ? 'gap-2 text-xs' : 'gap-3 text-sm'}`}
          style={{ color: 'var(--text-secondary)' }}
        >
          <Icon className={`${small ? 'w-3 h-3' : 'w-4 h-4'} ${text} mt-0.5 flex-shrink-0`} aria-hidden="true" />
          <span>{item}</span>
        </li>
      ))}
    </ul>
  );
};

const PointPanel = ({ title, items, tone }) => (
  <div className={`glass-card p-6 ${TONES[tone].panel}`}>
    <h4 className={`text-sm font-mono uppercase tracking-widest mb-4 ${TONES[tone].text}`}>{title}</h4>
    <PointList items={items} tone={tone} />
  </div>
);

const OverallStat = ({ label, children }) => (
  <div className="glass-card p-4 bg-white/5 text-center">
    {children}
    <div className="text-xs mt-2" style={{ color: 'var(--text-muted)' }}>{label}</div>
  </div>
);

const ModuleRow = ({ module }) => {
  const percent = toPercent(module.score, module.max);
  return (
    <div className="glass-card p-4 bg-white/5 hover:bg-white/10 transition-colors">
      <div className="flex items-center justify-between mb-3">
        <div>
          <h5 className="font-bold" style={{ color: 'var(--text-primary)' }}>{module.name}</h5>
          <p className="text-xs" style={{ color: 'var(--text-muted)' }}>Weight: {module.weight}</p>
        </div>
        <div className="flex items-center gap-3">
          <GradeBadge grade={module.grade} />
          <span className="text-lg font-mono font-bold text-brand-teal">{formatScore(module.score, '0')}/{module.max}</span>
        </div>
      </div>
      <div className="h-2 bg-white/10 rounded-full overflow-hidden">
        <div className={`h-full transition-all duration-500 ${progressColor(percent)}`} style={{ width: `${percent}%` }} />
      </div>
    </div>
  );
};

const ModuleDetail = ({ report }) => (
  <div className="glass-card p-6 bg-white/5 border border-white/10">
    <div className="flex items-center gap-3 mb-4">
      <h5 className="font-bold" style={{ color: 'var(--text-primary)' }}>{report.module}</h5>
      <GradeBadge grade={report.grade} />
    </div>

    {report.interpretation && (
      <p className="text-sm mb-4" style={{ color: 'var(--text-secondary)' }}>{report.interpretation}</p>
    )}
    {report.strengths?.length > 0 && (
      <div className="mb-4">
        <h6 className="text-xs font-bold text-green-400 uppercase mb-2">Strengths</h6>
        <PointList items={report.strengths} tone="positive" small />
      </div>
    )}
    {report.weaknesses?.length > 0 && (
      <div className="mb-4">
        <h6 className="text-xs font-bold text-red-400 uppercase mb-2">Weaknesses</h6>
        <PointList items={report.weaknesses} tone="negative" small />
      </div>
    )}
    {report.recommendations?.length > 0 && (
      <div>
        <h6 className="text-xs font-bold text-brand-teal uppercase mb-2">Recommendations</h6>
        <ul className="space-y-1">
          {report.recommendations.map((text, index) => (
            <li key={index} className="flex gap-2 items-start text-xs" style={{ color: 'var(--text-secondary)' }}>
              <span className="text-brand-teal">→</span>
              <span>{text}</span>
            </li>
          ))}
        </ul>
      </div>
    )}
  </div>
);

const SummaryTab = ({ candidate }) => {
  const summary = candidate.cv_summary;
  const {
    summary_interpretation: interpretation = '',
    module_summary: modules = [],
    detailed_breakdown: reports = {},
    top_strengths: strengths = [],
    top_weaknesses: weaknesses = [],
    recommendations = [],
  } = parseJson(summary?.summary_data, {});
  const moduleReports = Object.entries(reports);

  return (
    <div className="space-y-8">
      <EmailButton candidate={candidate} />

      <div className="glass-card p-8 bg-gradient-to-br from-brand-teal/10 to-brand-teal/5 border border-brand-teal/30">
        <h3 className="text-lg font-bold text-brand-teal mb-2">Overall CV Assessment</h3>
        <p className="text-sm mb-8" style={{ color: 'var(--text-secondary)' }}>{interpretation || 'CV assessment in progress...'}</p>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <OverallStat label="Overall Score">
            <div className="text-3xl font-black font-mono text-brand-teal">{formatScore(summary?.overall_score)}</div>
          </OverallStat>
          <OverallStat label="Overall Grade">
            <GradeBadge grade={summary?.overall_grade} />
          </OverallStat>
          <OverallStat label="Status">
            <div className="text-xl font-bold text-brand-teal">{summary?.overall_status || 'VERIFIED'}</div>
          </OverallStat>
          <OverallStat label="Modules">
            <div className="text-2xl font-bold text-brand-teal">{modules.length}</div>
          </OverallStat>
        </div>
      </div>

      {modules.length > 0 && (
        <div className="glass-card p-6">
          <SectionTitle className="mb-6">Module Performance Breakdown</SectionTitle>
          <div className="space-y-4">
            {modules.map((module) => <ModuleRow key={module.name} module={module} />)}
          </div>
        </div>
      )}

      {moduleReports.length > 0 && (
        <div className="glass-card p-6">
          <SectionTitle className="mb-6">Detailed Module Assessment</SectionTitle>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {moduleReports.map(([key, report]) => <ModuleDetail key={key} report={report} />)}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {strengths.length > 0 && <PointPanel title="Top Strengths" items={strengths} tone="positive" />}
        {weaknesses.length > 0 && <PointPanel title="Top Weaknesses" items={weaknesses} tone="negative" />}
      </div>

      {recommendations.length > 0 && (
        <div className="glass-card p-6 bg-blue-500/5 border border-blue-500/20">
          <h4 className="text-sm font-mono text-blue-400 uppercase tracking-widest mb-6">Recommendations</h4>
          <ol className="space-y-3">
            {recommendations.map((text, index) => (
              <li key={index} className="flex gap-4 items-start text-sm" style={{ color: 'var(--text-secondary)' }}>
                <span className="flex items-center justify-center w-6 h-6 rounded-full bg-blue-400/20 text-blue-400 font-bold text-xs flex-shrink-0">
                  {index + 1}
                </span>
                <span className="pt-0.5">{text}</span>
              </li>
            ))}
          </ol>
        </div>
      )}

      {interpretation && (
        <div className="glass-card p-6 border-l-4 border-brand-teal bg-brand-teal/5">
          <SectionTitle>Summary Interpretation</SectionTitle>
          <p className="text-sm italic leading-relaxed" style={{ color: 'var(--text-secondary)' }}>{interpretation}</p>
        </div>
      )}
    </div>
  );
};

export default SummaryTab;

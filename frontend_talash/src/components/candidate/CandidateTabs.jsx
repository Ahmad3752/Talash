import { useRef, useState } from 'react';
import { Award, BarChart3, Briefcase, FileText, GraduationCap, Loader2 } from 'lucide-react';
import SkillsTab from '../SkillsTab';
import CollaborationTab from './CollaborationTab';
import EducationTab from './EducationTab';
import ExperienceTab from './ExperienceTab';
import ResearchTab from './ResearchTab';
import SummaryTab from './SummaryTab';

const TABS = [
  { id: 'education', label: 'Education', icon: GraduationCap, content: EducationTab },
  { id: 'experience', label: 'Experience', icon: Briefcase, content: ExperienceTab },
  { id: 'research', label: 'Research', icon: Award, content: ResearchTab },
  { id: 'skills', label: 'Skills', icon: FileText, content: SkillsTab },
  { id: 'tvs_ccs', label: 'TVS/CCS', icon: BarChart3, content: CollaborationTab },
  { id: 'summary', label: 'Summary', icon: FileText, content: SummaryTab },
];

const STEP_BY_KEY = { ArrowRight: 1, ArrowLeft: -1 };

const CandidateTabs = ({ candidate }) => {
  const [activeId, setActiveId] = useState(TABS[0].id);
  const tabRefs = useRef({});
  const activeIndex = TABS.findIndex((tab) => tab.id === activeId);
  const Content = TABS[activeIndex].content;

  const handleKeyDown = (event) => {
    const step = STEP_BY_KEY[event.key];
    if (!step) return;
    event.preventDefault();
    const next = TABS[(activeIndex + step + TABS.length) % TABS.length];
    setActiveId(next.id);
    tabRefs.current[next.id]?.focus();
  };

  return (
    <div className="lg:col-span-8 min-w-0">
      <div className="glass-card min-h-[700px]">
        <div role="tablist" aria-label="Candidate details" className="flex overflow-x-auto border-b border-white/5 bg-white/[0.02]" onKeyDown={handleKeyDown}>
          {TABS.map((tab) => {
            const isActive = tab.id === activeId;
            return (
              <button
                key={tab.id}
                ref={(element) => { tabRefs.current[tab.id] = element; }}
                type="button"
                role="tab"
                id={`tab-${tab.id}`}
                aria-selected={isActive}
                aria-controls="candidate-tab-panel"
                aria-label={tab.label}
                tabIndex={isActive ? 0 : -1}
                onClick={() => setActiveId(tab.id)}
                className={`flex-1 flex items-center justify-center gap-2 px-2 py-5 text-sm font-bold transition-all ${
                  isActive
                    ? 'text-brand-teal bg-brand-teal/5 border-b-2 border-brand-teal'
                    : 'text-[var(--text-muted)] hover:text-[var(--text-secondary)] hover:bg-white/5'
                }`}
              >
                <tab.icon className="w-4 h-4" aria-hidden="true" />
                <span className="hidden md:inline">{tab.label}</span>
              </button>
            );
          })}
        </div>

        <div role="tabpanel" id="candidate-tab-panel" aria-labelledby={`tab-${activeId}`} className="p-8">
          {candidate.cv_summary ? <Content candidate={candidate} /> : (
            <div className="flex flex-col items-center justify-center py-40">
              <Loader2 className="w-12 h-12 text-brand-teal animate-spin mb-4" aria-hidden="true" />
              <h3 className="text-xl font-syne mb-2" style={{ color: 'var(--text-primary)' }}>Analyzing Profile...</h3>
              <p className="text-center max-w-xs" style={{ color: 'var(--text-muted)' }}>
                Our AI engines are extracting and scoring structural data. This page updates by itself.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default CandidateTabs;

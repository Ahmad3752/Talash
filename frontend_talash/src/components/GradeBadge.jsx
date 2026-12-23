import { formatGrade, gradeClass } from '../utils/grades';

const GradeBadge = ({ grade }) => (
  <span className={`inline-flex items-center justify-center px-2 py-0.5 rounded-full border text-xs font-bold font-mono ${gradeClass(grade)}`}>
    {formatGrade(grade)}
  </span>
);

export default GradeBadge;

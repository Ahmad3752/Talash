const GREEN = 'bg-green-500/20 text-green-400 border-green-500/30';
const TEAL = 'bg-teal-500/20 text-teal-400 border-teal-500/30';
const AMBER = 'bg-amber-500/20 text-amber-400 border-amber-500/30';
const RED = 'bg-red-500/20 text-red-400 border-red-500/30';
const NEUTRAL = 'bg-slate-500/20 text-slate-500 border-slate-500/30';

// Each scoring module has its own set of grade words.
const GRADE_CLASSES = {
  EXCEPTIONAL: GREEN,
  EXCELLENT: GREEN,
  STRONG: GREEN,
  GOOD: TEAL,
  SATISFACTORY: AMBER,
  AVERAGE: AMBER,
  FAIR: AMBER,
  DEVELOPING: AMBER,
  WEAK: RED,
};

export const formatGrade = (grade) => (grade || 'N/A').toUpperCase();

export const gradeClass = (grade) => GRADE_CLASSES[formatGrade(grade)] || NEUTRAL;

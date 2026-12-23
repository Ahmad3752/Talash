import { AlertCircle, CheckCircle, Loader2, Send } from 'lucide-react';
import { useRecommendationEmail } from '../../hooks/useRecommendationEmail';

const APPEARANCE = {
  idle: {
    label: 'Email Candidate',
    icon: Send,
    className: 'bg-brand-teal/20 text-brand-teal border-brand-teal/30 hover:bg-brand-teal/30 hover:scale-105',
  },
  sending: { label: 'Sending…', icon: Loader2, className: 'bg-brand-teal/20 text-brand-teal border-brand-teal/30' },
  sent: { label: 'Email Sent!', icon: CheckCircle, className: 'bg-green-500/20 text-green-400 border-green-500/30' },
  no_email: { label: 'No Email Available', icon: AlertCircle, className: 'bg-red-500/20 text-red-400 border-red-500/30 opacity-50' },
  error: { label: 'Error', icon: AlertCircle, className: 'bg-red-500/20 text-red-400 border-red-500/30' },
};

const EmailButton = ({ candidate }) => {
  const { status, send } = useRecommendationEmail(candidate);
  const { label, icon: Icon, className } = APPEARANCE[status];

  return (
    <button
      type="button"
      onClick={send}
      disabled={status !== 'idle'}
      className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg border transition-colors cursor-pointer disabled:cursor-not-allowed ${className}`}
    >
      <Icon className={`w-4 h-4 ${status === 'sending' ? 'animate-spin' : ''}`} aria-hidden="true" />
      <span className="text-sm font-semibold" aria-live="polite">{label}</span>
    </button>
  );
};

export default EmailButton;

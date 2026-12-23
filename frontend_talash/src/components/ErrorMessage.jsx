import { AlertCircle } from 'lucide-react';

const ErrorMessage = ({ message, onRetry }) => (
  <div role="alert" className="flex flex-col items-center gap-3 text-center" style={{ color: 'var(--text-secondary)' }}>
    <AlertCircle className="w-8 h-8 text-brand-rose" aria-hidden="true" />
    <p className="text-sm">{message}</p>
    <button
      type="button"
      onClick={onRetry}
      className="px-4 py-2 rounded-lg border border-brand-teal/30 text-brand-teal text-sm font-bold hover:bg-brand-teal/5 transition-colors"
    >
      Try again
    </button>
  </div>
);

export default ErrorMessage;

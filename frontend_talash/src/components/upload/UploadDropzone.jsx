import { useRef, useState } from 'react';
import { CheckCircle, RefreshCw, Upload, XCircle } from 'lucide-react';
import toast from 'react-hot-toast';

// Some systems report no type for a PDF, so the extension counts too.
const isPdf = (file) => file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf');

const TONES = {
  error: 'border-brand-rose/50 bg-brand-rose/5',
  complete: 'border-brand-green/50 bg-brand-green/5',
  uploading: 'border-brand-teal/60 bg-brand-teal/5',
  processing: 'border-brand-teal/60 bg-brand-teal/5',
  idle: 'border-white/10',
};

const ICONS = {
  idle: { icon: Upload, className: 'bg-brand-teal/10 text-brand-teal' },
  complete: { icon: CheckCircle, className: 'bg-brand-green/10 text-brand-green' },
  error: { icon: XCircle, className: 'bg-brand-rose/10 text-brand-rose' },
};

const PhaseIcon = ({ phase }) => {
  if (phase === 'uploading' || phase === 'processing') {
    return (
      <div className="cv-processing-pulse w-24 h-24 bg-brand-teal/10 text-brand-teal rounded-full flex items-center justify-center mb-6">
        <div className="cv-processing-spinner" aria-hidden="true" />
      </div>
    );
  }
  const { icon: Icon, className } = ICONS[phase];
  return (
    <div className={`w-24 h-24 rounded-full flex items-center justify-center mb-6 ${className}`}>
      <Icon className="w-12 h-12" aria-hidden="true" />
    </div>
  );
};

const UploadDropzone = ({ phase, title, detail, onSelect, onRetry }) => {
  const [isDragActive, setIsDragActive] = useState(false);
  const inputRef = useRef(null);
  const isLocked = phase !== 'idle' && phase !== 'error';

  const select = (file) => {
    if (!file || isLocked) return;
    if (isPdf(file)) onSelect(file);
    else toast.error('Please select a PDF file');
  };

  const handleInput = (event) => {
    select(event.target.files[0]);
    event.target.value = ''; // so that choosing the same file again is noticed
  };

  const handleDrop = (event) => {
    event.preventDefault();
    setIsDragActive(false);
    select(event.dataTransfer.files[0]);
  };

  const handleRetry = () => {
    onRetry();
    inputRef.current?.click();
  };

  return (
    <div
      onDragOver={(event) => {
        event.preventDefault();
        if (!isLocked) setIsDragActive(true);
      }}
      onDragLeave={() => setIsDragActive(false)}
      onDrop={handleDrop}
      className={`glass-card min-h-[430px] p-16 flex flex-col items-center justify-center border-dashed border-2 transition-all ${
        isDragActive ? 'border-brand-teal bg-brand-teal/5 scale-[1.02]' : TONES[phase]
      }`}
    >
      <PhaseIcon phase={phase} />
      <div role="status" className="text-center mb-8 max-w-md">
        <h2 className="text-xl mb-2" style={{ color: 'var(--text-primary)' }}>{title}</h2>
        <p className="text-sm" style={{ color: 'var(--text-muted)' }}>{detail}</p>
      </div>

      <input
        type="file"
        className="sr-only peer"
        id="cv-upload"
        accept=".pdf,application/pdf"
        ref={inputRef}
        disabled={isLocked}
        onChange={handleInput}
        tabIndex={phase === 'error' ? -1 : 0}
      />
      {phase === 'error' ? (
        <button
          type="button"
          onClick={handleRetry}
          className="bg-brand-teal text-brand-bg px-8 py-3 rounded-xl font-bold flex items-center gap-2 hover:bg-brand-teal/90 transition-colors"
        >
          <RefreshCw className="w-4 h-4" aria-hidden="true" />
          Retry Upload
        </button>
      ) : (
        <label
          htmlFor="cv-upload"
          className={`bg-brand-teal text-brand-bg px-8 py-3 rounded-xl font-bold transition-colors peer-focus-visible:outline-2 peer-focus-visible:outline-offset-4 peer-focus-visible:outline-brand-teal ${
            isLocked ? 'cursor-not-allowed opacity-50' : 'cursor-pointer hover:bg-brand-teal/90'
          }`}
        >
          Select File
        </label>
      )}
    </div>
  );
};

export default UploadDropzone;

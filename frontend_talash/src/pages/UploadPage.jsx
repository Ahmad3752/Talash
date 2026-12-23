import { useState } from 'react';
import { File } from 'lucide-react';
import BatchSummary from '../components/upload/BatchSummary';
import UploadDropzone from '../components/upload/UploadDropzone';
import { useCvUpload } from '../hooks/useCvUpload';
import { formatScore } from '../utils/format';
import { averageScore } from '../utils/uploadEntries';

const describePhase = ({ phase, filename, progress, entries, error }) => {
  switch (phase) {
    case 'uploading':
      return ['Uploading CV...', filename];
    case 'processing':
      if (progress?.status === 'queued') return ['Waiting to start...', 'Another upload is being processed first.'];
      return [
        'Processing CV...',
        entries.length > 1 ? `${filename}: CV ${progress?.current_cv || 1} of ${entries.length}` : filename,
      ];
    case 'complete':
      return [
        'Analysis Complete!',
        `${entries.length > 1 ? `${entries.length} candidates analyzed` : entries[0]?.name || filename}. Score: ${formatScore(averageScore(entries))}`,
      ];
    case 'error':
      return ['Processing Failed', error];
    default:
      return ['Drag & Drop PDF CV', 'or click to browse from your device'];
  }
};

const SelectedFile = ({ file, onUpload }) => (
  <div className="mt-6 glass-card p-4 flex items-center justify-between">
    <div className="flex items-center gap-4">
      <div className="p-3 bg-white/5 rounded-lg" style={{ color: 'var(--text-muted)' }}>
        <File className="w-6 h-6" aria-hidden="true" />
      </div>
      <div>
        <div className="font-bold" style={{ color: 'var(--text-primary)' }}>{file.name}</div>
        <div className="text-xs font-mono" style={{ color: 'var(--text-muted)' }}>{(file.size / 1024).toFixed(1)} KB</div>
      </div>
    </div>
    <button type="button" onClick={onUpload} className="bg-brand-teal text-brand-bg px-6 py-2 rounded-lg font-bold">
      Upload & Process
    </button>
  </div>
);

const UploadPage = () => {
  const [file, setFile] = useState(null);
  const cvUpload = useCvUpload();
  const [title, detail] = describePhase(cvUpload);

  const handleSelect = (selected) => {
    cvUpload.dismissError();
    setFile(selected);
  };

  const handleUpload = () => {
    setFile(null);
    cvUpload.upload(file);
  };

  return (
    <div className="max-w-5xl mx-auto py-10 px-6">
      <div className="mb-10">
        <h1 className="text-4xl mb-2" style={{ color: 'var(--text-primary)' }}>Ingest Data</h1>
        <p style={{ color: 'var(--text-secondary)' }}>Upload candidate CVs for deep structural analysis and scoring.</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        <div className="lg:col-span-2">
          <UploadDropzone
            phase={cvUpload.phase}
            title={title}
            detail={detail}
            onSelect={handleSelect}
            onRetry={cvUpload.dismissError}
          />
          {file && cvUpload.phase === 'idle' && <SelectedFile file={file} onUpload={handleUpload} />}
        </div>
        <BatchSummary summary={cvUpload.summary} entries={cvUpload.entries} />
      </div>
    </div>
  );
};

export default UploadPage;

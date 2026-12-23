import { Link, useParams } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import CandidateTabs from '../components/candidate/CandidateTabs';
import ProfilePanel from '../components/candidate/ProfilePanel';
import ErrorMessage from '../components/ErrorMessage';
import SkeletonLoader from '../components/SkeletonLoader';
import { useCandidate } from '../hooks/useCandidate';

const LoadingState = () => (
  <div className="p-10 space-y-6">
    <SkeletonLoader className="h-10 w-1/4" />
    <div className="grid grid-cols-3 gap-6">
      <SkeletonLoader className="h-96 col-span-1" />
      <SkeletonLoader className="h-96 col-span-2" />
    </div>
  </div>
);

const CandidateDetailPage = () => {
  const { id } = useParams();
  const { candidate, loading, notFound, error, retry } = useCandidate(id);

  if (loading) return <LoadingState />;
  if (notFound) return <div className="p-10 text-center">Candidate not found</div>;
  if (!candidate) return <div className="p-10"><ErrorMessage message={error} onRetry={retry} /></div>;

  return (
    <div className="max-w-7xl mx-auto py-10 px-6">
      <Link
        to="/candidates"
        className="inline-flex items-center gap-2 mb-8 transition-colors text-[var(--text-muted)] hover:text-[var(--accent)]"
      >
        <ArrowLeft className="w-4 h-4" aria-hidden="true" /> Back to Database
      </Link>

      {/* The key resets the open tab and email button when moving to another candidate. */}
      <div key={candidate.id} className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        <ProfilePanel candidate={candidate} />
        <CandidateTabs candidate={candidate} />
      </div>
    </div>
  );
};

export default CandidateDetailPage;

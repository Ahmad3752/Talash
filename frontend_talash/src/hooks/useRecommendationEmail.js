import { useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import client, { getErrorMessage } from '../api/client';

const MESSAGE_MS = 4000;

/** Status is idle, sending, sent, no_email or error. The last three return to idle. */
export function useRecommendationEmail(candidate) {
  const [status, setStatus] = useState('idle');

  useEffect(() => {
    if (status === 'idle' || status === 'sending') return undefined;
    const timer = setTimeout(() => setStatus('idle'), MESSAGE_MS);
    return () => clearTimeout(timer);
  }, [status]);

  const send = async () => {
    if (!candidate.email?.trim()) {
      setStatus('no_email');
      toast.error('No email address available for this candidate.');
      return;
    }

    setStatus('sending');
    try {
      const { data } = await client.post(`/candidates/${candidate.id}/send-recommendation-email`);
      if (data.success) {
        setStatus('sent');
        toast.success('Recommendation email sent successfully!');
      } else {
        setStatus('error');
        toast.error(data.error || 'Failed to send email. Please try again.');
      }
    } catch (error) {
      setStatus('error');
      toast.error(getErrorMessage(error, 'Email request timed out or failed.'));
    }
  };

  return { status, send };
}

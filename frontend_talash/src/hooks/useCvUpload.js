import { useEffect, useRef, useState } from 'react';
import toast from 'react-hot-toast';
import client, { UPLOAD_TIMEOUT_MS, getErrorMessage } from '../api/client';
import { formatScore } from '../utils/format';
import { averageScore, createEntries, describeFailures, updateEntries } from '../utils/uploadEntries';
import { wait } from '../utils/wait';

const POLL_MS = 3000;
const SHOW_RESULT_MS = 2500;
const MAX_FAILED_POLLS = 5;

const INITIAL = {
  phase: 'idle', // idle, uploading, processing, complete or error
  filename: '',
  progress: null,
  summary: null,
  entries: [],
  error: '',
};

/** Ask the server for the progress of an upload. A few failed requests in a row are tolerated. */
async function* pollProgress(uploadId, signal) {
  let failures = 0;
  while (true) {
    try {
      const { data: progress } = await client.get('/live-updates', { params: { upload_id: uploadId }, signal });
      const { data: candidates } = await client.get('/candidates', { signal });
      failures = 0;
      yield { progress, candidates };
      if (progress.status === 'completed') return;
    } catch (error) {
      if (signal.aborted) throw error;
      if (error.response?.status === 404) {
        throw new Error('The server restarted before this upload was finished. Please upload the PDF again.', { cause: error });
      }
      failures += 1;
      if (failures >= MAX_FAILED_POLLS) {
        throw new Error('The server stopped answering. Your CVs may still be processed: check the Candidates page.', { cause: error });
      }
    }
    await wait(POLL_MS, signal);
  }
}

export function useCvUpload() {
  const [state, setState] = useState(INITIAL);
  const controllerRef = useRef(null);
  const update = (changes) => setState((previous) => ({ ...previous, ...changes }));

  useEffect(() => () => controllerRef.current?.abort(), []);

  const track = async (uploadId, startingEntries, signal) => {
    let entries = startingEntries;
    for await (const { progress, candidates } of pollProgress(uploadId, signal)) {
      entries = updateEntries(startingEntries, progress, candidates);
      update({ progress, entries });
    }

    const failures = describeFailures(entries);
    if (failures) {
      update({ phase: 'error', error: failures });
      toast.error(failures);
      return;
    }

    update({ phase: 'complete' });
    toast.success(`CV processed successfully. Score: ${formatScore(averageScore(entries))}`);
    await wait(SHOW_RESULT_MS, signal);
    update({ phase: 'idle' });
  };

  const upload = async (file) => {
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    const { signal } = controller;

    update({ ...INITIAL, phase: 'uploading', filename: file.name });
    const form = new FormData();
    form.append('file', file);

    let response;
    try {
      response = await client.post('/upload', form, { signal, timeout: UPLOAD_TIMEOUT_MS });
    } catch (error) {
      if (signal.aborted) return;
      const message = getErrorMessage(error, 'Upload failed. Check your connection and the size of the file, then try again.');
      update({ phase: 'error', error: message });
      toast.error(message);
      return;
    }

    const entries = createEntries(response.data.candidates, file.name);
    update({ phase: 'processing', summary: response.data, entries });
    toast.success('CV uploaded. Processing started.');

    try {
      await track(response.data.upload_id, entries, signal);
    } catch (error) {
      if (signal.aborted) return;
      update({ phase: 'error', error: error.message });
      toast.error(error.message);
    }
  };

  const dismissError = () => update({ phase: 'idle', error: '' });

  return { ...state, upload, dismissError };
}

import { useCallback, useEffect, useState } from 'react';
import client, { getErrorMessage } from '../api/client';

const EMPTY = { data: null, loading: true, notFound: false, error: '' };

/**
 * Load `url`, and load it again every `intervalMs` while `shouldRefresh(data)` is
 * true or the last request failed. A failed refresh keeps the data already shown.
 * `shouldRefresh` must be defined outside the component.
 */
export function usePolledResource(url, shouldRefresh, intervalMs) {
  const [state, setState] = useState({ url, ...EMPTY });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let timer;

    const load = async () => {
      let refresh;
      try {
        const { data } = await client.get(url, { signal: controller.signal });
        setState({ url, ...EMPTY, data, loading: false });
        refresh = shouldRefresh(data);
      } catch (error) {
        if (controller.signal.aborted) return;
        // 422 means the id in the address is not a number, so it cannot exist either.
        const notFound = [404, 422].includes(error.response?.status);
        setState((previous) => ({
          ...EMPTY,
          url,
          data: previous.url === url ? previous.data : null,
          loading: false,
          notFound,
          error: getErrorMessage(error, 'The server could not be reached.'),
        }));
        refresh = !notFound;
      }
      if (refresh) timer = setTimeout(load, intervalMs);
    };

    load();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [url, shouldRefresh, intervalMs, attempt]);

  const retry = useCallback(() => setAttempt((count) => count + 1), []);

  // Until the new URL has answered, `state` still describes the previous one.
  const current = state.url === url ? state : EMPTY;
  return { ...current, retry };
}

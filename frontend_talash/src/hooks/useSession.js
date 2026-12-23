import { useMemo, useSyncExternalStore } from 'react';
import { getStoredText, parseSession, subscribe } from '../auth/session';

/** The current session, or null when nobody is signed in. */
export function useSession() {
  const text = useSyncExternalStore(subscribe, getStoredText);
  return useMemo(() => parseSession(text), [text]);
}

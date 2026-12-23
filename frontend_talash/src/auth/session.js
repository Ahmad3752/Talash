import { parseJson } from '../utils/format.js';

const STORAGE_KEY = 'talash-session';
const listeners = new Set();

const notify = () => listeners.forEach((listener) => listener());

/** The stored text, which stays identical until the session changes. */
export const getStoredText = () => localStorage.getItem(STORAGE_KEY);

/** The session in `text`, or null when it is missing, damaged or expired. */
export const parseSession = (text, now = Date.now()) => {
  const session = parseJson(text, {});
  return session.token && session.expiresAt > now ? session : null;
};

export const getSession = () => parseSession(getStoredText());

export const startSession = (username, { access_token: token, expires_in: seconds }) => {
  localStorage.setItem(STORAGE_KEY, JSON.stringify({ username, token, expiresAt: Date.now() + seconds * 1000 }));
  notify();
};

export const endSession = () => {
  localStorage.removeItem(STORAGE_KEY);
  notify();
};

/** Calls `listener` when the session changes here or in another tab. */
export const subscribe = (listener) => {
  listeners.add(listener);
  window.addEventListener('storage', listener);
  return () => {
    listeners.delete(listener);
    window.removeEventListener('storage', listener);
  };
};

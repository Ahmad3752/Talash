import axios from 'axios';
import toast from 'react-hot-toast';
import { endSession, getSession } from '../auth/session';

const client = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8000',
  timeout: 30000,
});

const bearer = (session) => `Bearer ${session.token}`;

client.interceptors.request.use((config) => {
  const session = getSession();
  if (session) config.headers.Authorization = bearer(session);
  return config;
});

client.interceptors.response.use(undefined, (error) => {
  // Only the session this request used has ended. A late answer must not end a newer one.
  const session = getSession();
  if (error.response?.status === 401 && session && error.config.headers.Authorization === bearer(session)) {
    endSession();
    toast('Your session has ended. Please sign in again.');
  }
  return Promise.reject(error);
});

export const UPLOAD_TIMEOUT_MS = 5 * 60 * 1000;

/** The API's own message, or `fallback` for network errors and validation error lists. */
export const getErrorMessage = (error, fallback) => {
  const detail = error?.response?.data?.detail;
  return typeof detail === 'string' && detail ? detail : fallback;
};

export default client;

import axios from 'axios';

const client = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8000',
  timeout: 30000,
});

export const UPLOAD_TIMEOUT_MS = 5 * 60 * 1000;

/** The API's own message, or `fallback` for network errors and validation error lists. */
export const getErrorMessage = (error, fallback) => {
  const detail = error?.response?.data?.detail;
  return typeof detail === 'string' && detail ? detail : fallback;
};

export default client;

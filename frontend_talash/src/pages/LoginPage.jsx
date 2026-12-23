import { useState } from 'react';
import client, { getErrorMessage } from '../api/client';
import { startSession } from '../auth/session';
import { ThemeToggle } from '../components/ThemeToggle';

// A sleeping server needs up to a minute to answer its first request.
const LOGIN_TIMEOUT_MS = 90 * 1000;

const Field = ({ label, ...input }) => (
  <label className="block text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>
    {label}
    <input
      {...input}
      required
      maxLength={200}
      className="mt-2 w-full px-4 py-3 rounded-lg border text-base focus:outline-2 focus:outline-offset-2"
      style={{
        backgroundColor: 'var(--bg-base)',
        borderColor: 'var(--bg-border)',
        color: 'var(--text-primary)',
        outlineColor: 'var(--accent)',
      }}
    />
  </label>
);

const LoginPage = () => {
  const [error, setError] = useState('');
  const [sending, setSending] = useState(false);

  const signIn = async (event) => {
    event.preventDefault();
    const { username, password } = Object.fromEntries(new FormData(event.currentTarget));
    setSending(true);
    setError('');
    try {
      const { data } = await client.post('/auth/login', { username, password }, { timeout: LOGIN_TIMEOUT_MS });
      startSession(username, data);
    } catch (failure) {
      setError(getErrorMessage(failure, 'The server could not be reached. Try again in a minute.'));
      setSending(false);
    }
  };

  return (
    <main className="relative min-h-screen flex items-center justify-center p-6" style={{ backgroundColor: 'var(--bg-base)' }}>
      <div className="absolute top-4 right-4"><ThemeToggle /></div>
      <form
        onSubmit={signIn}
        className="w-full max-w-sm p-8 rounded-2xl border space-y-5"
        style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--bg-border)' }}
      >
        <div className="flex items-center gap-3">
          <img src="/logo.svg" alt="" className="w-8 h-8 rounded-lg" />
          <h1 className="text-xl font-syne tracking-tight" style={{ color: 'var(--text-primary)' }}>Sign in to TALASH</h1>
        </div>
        <Field label="Username" name="username" autoComplete="username" autoFocus />
        <Field label="Password" name="password" type="password" autoComplete="current-password" />
        <p role="alert" className="text-sm empty:hidden" style={{ color: 'var(--error)' }}>{error}</p>
        <button
          type="submit"
          disabled={sending}
          className="w-full px-4 py-3 rounded-lg font-bold disabled:opacity-60"
          style={{ backgroundColor: 'var(--accent)', color: 'var(--bg-base)' }}
        >
          {sending ? 'Signing in…' : 'Sign in'}
        </button>
      </form>
    </main>
  );
};

export default LoginPage;

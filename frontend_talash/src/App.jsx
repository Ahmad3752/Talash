import { Suspense, lazy } from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import { Toaster } from 'react-hot-toast';
import AppSidebar from './components/AppSidebar';
import { ThemeToggle } from './components/ThemeToggle';
import { useSession } from './hooks/useSession';
import LoginPage from './pages/LoginPage';
import UploadPage from './pages/UploadPage';
import CandidatesPage from './pages/CandidatesPage';
import RankingsPage from './pages/RankingsPage';

// Loaded on demand because it is the only page that needs the chart library.
const CandidateDetailPage = lazy(() => import('./pages/CandidateDetailPage'));

function Workspace({ username }) {
  return (
    <Router>
      <div className="flex min-h-screen" style={{ backgroundColor: 'var(--bg-base)' }}>
        <AppSidebar username={username} />
        <main className="flex-1 ml-64 min-h-screen">
          {/* Header with Theme Toggle */}
          <div 
            className="sticky top-0 right-0 p-4 flex justify-end border-b z-40"
            style={{
              borderColor: 'var(--bg-border)',
              backgroundColor: 'var(--bg-base)',
            }}
          >
            <ThemeToggle />
          </div>
          
          <Suspense fallback={null}>
            <Routes>
              <Route path="/" element={<UploadPage />} />
              <Route path="/candidates" element={<CandidatesPage />} />
              <Route path="/candidates/:id" element={<CandidateDetailPage />} />
              <Route path="/rankings" element={<RankingsPage />} />
              <Route path="*" element={<div className="p-20 text-center">Page Not Found</div>} />
            </Routes>
          </Suspense>
        </main>
      </div>
    </Router>
  );
}

function App() {
  const session = useSession();

  return (
    <>
      {session ? <Workspace username={session.username} /> : <LoginPage />}
      <Toaster
        position="bottom-right"
        toastOptions={{
          style: {
            background: '#1a1f2f',
            color: '#fff',
            border: '1px solid rgba(255,255,255,0.1)',
            backdropFilter: 'blur(10px)',
          },
        }}
      />
    </>
  );
}

export default App;

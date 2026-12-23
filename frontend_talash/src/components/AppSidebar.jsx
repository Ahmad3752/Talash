import { NavLink } from 'react-router-dom';
import { LogOut, Users, Upload, Trophy } from 'lucide-react';
import { endSession } from '../auth/session';

const AppSidebar = ({ username }) => {
  const navItems = [
    { icon: Upload,  label: 'Ingest Data', path: '/' },
    { icon: Users,   label: 'Candidates', path: '/candidates' },
    { icon: Trophy,  label: 'Rankings',   path: '/rankings' },
  ];

  return (
    <aside 
      className="w-64 h-screen flex flex-col fixed left-0 top-0 z-50"
      style={{
        borderRight: '1px solid var(--bg-border)',
        backgroundColor: 'var(--bg-surface)',
      }}
    >
      <div className="p-6 flex items-center gap-3">
        <img
          src="/logo.svg"
          alt="Talash logo"
          className="w-8 h-8 rounded-lg"
        />
        <h1 className="text-xl font-syne tracking-tight" style={{ color: 'var(--text-primary)' }}>TALASH</h1>
      </div>

      <nav className="flex-1 px-4 py-4 space-y-2">
        {navItems.map((item) => (
          <NavLink
            key={item.path}
            to={item.path}
            className={({ isActive }) => `
              flex items-center gap-3 px-4 py-3 rounded-xl transition-all duration-300
              ${isActive 
                ? 'border-l-4' 
                : 'hover:bg-opacity-50'}
            `}
            style={({ isActive }) => ({
              backgroundColor: isActive ? `var(--accent-hover)` : 'transparent',
              color: isActive ? 'var(--accent)' : 'var(--text-secondary)',
              borderColor: isActive ? 'var(--accent)' : 'transparent',
            })}
          >
            <item.icon className="w-5 h-5" />
            <span className="font-medium">{item.label}</span>
          </NavLink>
        ))}
      </nav>

      <div 
        className="p-6 border-t"
        style={{
          borderColor: 'var(--bg-border)',
        }}
      >
        <div 
          className="flex items-center gap-3 p-3 rounded-lg"
          style={{
            backgroundColor: `color-mix(in srgb, var(--accent) 10%, transparent)`,
            border: '1px solid var(--bg-border)',
          }}
        >
          <div className="flex-1 truncate text-sm font-bold" style={{ color: 'var(--text-primary)' }} title={username}>
            {username}
          </div>
          <button
            type="button"
            onClick={endSession}
            aria-label="Sign out"
            title="Sign out"
            className="p-2 rounded-lg"
            style={{ color: 'var(--accent)' }}
          >
            <LogOut className="w-5 h-5" aria-hidden="true" />
          </button>
        </div>
      </div>
    </aside>
  );
};

export default AppSidebar;

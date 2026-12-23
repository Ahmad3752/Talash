const SectionTitle = ({ children, className = 'mb-4' }) => (
  <h4 className={`text-sm font-mono uppercase tracking-widest ${className}`} style={{ color: 'var(--text-muted)' }}>
    {children}
  </h4>
);

export default SectionTitle;

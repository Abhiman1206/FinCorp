export default function GlassCard({ children, className = "", title, subtitle }) {
  return (
    <section className={`glass-card ${className}`.trim()}>
      {(title || subtitle) && (
        <header className="glass-card-header">
          {title && <h3>{title}</h3>}
          {subtitle && <p>{subtitle}</p>}
        </header>
      )}
      {children}
    </section>
  );
}

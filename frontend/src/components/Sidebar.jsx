import Icon from './Icon.jsx'
import ThemeSwitch from './ThemeSwitch.jsx'

export default function Sidebar({ pages, current }) {
  return (
    <aside className="sidebar">
      <div className="brand">
        <span className="brand-mark">
          <Icon name="investments" size={16} />
        </span>
        Budget Dashboard
      </div>
      <nav aria-label="Pages">
        {pages.map(({ id, label, badge }) => (
          <a key={id} href={`#${id}`} aria-current={current === id ? 'page' : undefined}>
            <Icon name={id} />
            <span>{label}</span>
            {badge > 0 && (
              <span className="nav-badge" title={`${badge} to review`}>
                {badge}
              </span>
            )}
          </a>
        ))}
      </nav>
      <ThemeSwitch />
      <p className="sidebar-note">Your statements stay on this computer.</p>
    </aside>
  )
}

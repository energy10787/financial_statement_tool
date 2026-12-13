import { useState } from 'react'
import { setTheme } from '../api.js'
import Icon from './Icon.jsx'

const THEMES = [
  { id: 'light', label: 'Light' },
  { id: 'dark', label: 'Dark' },
  { id: 'auto', label: 'Same as this computer' },
]

export default function ThemeSwitch() {
  // Set by /api/theme.js, which index.html loads first.
  const [theme, setChosen] = useState(document.documentElement.dataset.theme ?? 'auto')

  function choose(id) {
    document.documentElement.dataset.theme = id
    setChosen(id)
    // If saving fails, the theme still applies until the page is reloaded.
    setTheme(id).catch(() => {})
  }

  return (
    <div className="segments theme-switch" role="group" aria-label="Theme">
      {THEMES.map(({ id, label }) => (
        <button
          key={id}
          aria-pressed={theme === id}
          aria-label={label}
          title={label}
          onClick={() => choose(id)}
        >
          <Icon name={id} size={16} />
        </button>
      ))}
    </div>
  )
}

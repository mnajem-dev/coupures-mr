import { useEffect, useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { clearSession, hasSession, me, setApiLang, type Lang, type User } from './api'
import { dicts, LangContext } from './i18n'
import IncidentDetail from './pages/IncidentDetail'
import Incidents from './pages/Incidents'
import Login from './pages/Login'

type Theme = 'light' | 'dark'

export default function App() {
  const [lang, setLang] = useState<Lang>(() => (localStorage.getItem('lang') as Lang) ?? 'fr')
  const [theme, setTheme] = useState<Theme>(() => (localStorage.getItem('theme') as Theme) ?? 'light')
  const [user, setUser] = useState<User | null>(null)
  const [checking, setChecking] = useState(hasSession)
  const t = dicts[lang]

  useEffect(() => {
    const html = document.documentElement
    html.lang = lang
    html.dir = lang === 'ar' ? 'rtl' : 'ltr'
    html.dataset.theme = theme
    setApiLang(lang)
    localStorage.setItem('lang', lang)
    localStorage.setItem('theme', theme)
  }, [lang, theme])

  // Route 4 : une session enregistrée est vérifiée au démarrage.
  useEffect(() => {
    if (!hasSession()) return
    me()
      .then(setUser)
      .catch(clearSession)
      .finally(() => setChecking(false))
  }, [])

  const signOut = () => {
    clearSession()
    setUser(null)
  }

  const toggles = (
    <div className="toggles">
      <button type="button" className="btn btn-ghost text-body-strong" onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}>
        {theme === 'dark' ? t.light : t.dark}
      </button>
      <button type="button" className="btn btn-ghost text-body-strong" onClick={() => setLang(lang === 'ar' ? 'fr' : 'ar')}>
        {t.otherLang}
      </button>
    </div>
  )

  if (checking) return <p className="text-body page-center">{t.loading}</p>

  return (
    <LangContext.Provider value={{ lang, t }}>
      <BrowserRouter>
        {user ? (
          <div className="shell">
            <header className="topbar">
              <span className="text-heading">{t.appName}</span>
              <span className="text-small topbar-user">{user.full_name}</span>
              {toggles}
              <button type="button" className="btn btn-ghost text-body-strong" onClick={signOut}>
                {t.signOut}
              </button>
            </header>
            <main className="content">
              <Routes>
                <Route path="/incidents" element={<Incidents />}>
                  <Route path=":id" element={<IncidentDetail />} />
                </Route>
                <Route path="*" element={<Navigate to="/incidents" replace />} />
              </Routes>
            </main>
          </div>
        ) : (
          <Routes>
            <Route path="*" element={<Login onLogin={setUser} toggles={toggles} />} />
          </Routes>
        )}
      </BrowserRouter>
    </LangContext.Provider>
  )
}

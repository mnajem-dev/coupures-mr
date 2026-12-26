import { useEffect, useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { clearSession, hasSession, me, type User } from './api'
import { t } from './i18n'
import IncidentDetail from './pages/IncidentDetail'
import Incidents from './pages/Incidents'
import Login from './pages/Login'

export default function App() {
  const [user, setUser] = useState<User | null>(null)
  const [checking, setChecking] = useState(hasSession)

  // Route 4 : une session enregistrée est vérifiée au démarrage.
  useEffect(() => {
    if (!hasSession()) return
    me()
      .then(setUser)
      .catch(clearSession)
      .finally(() => setChecking(false))
  }, [])

  if (checking) return <p className="text-body page-center">{t.loading}</p>

  return (
    <BrowserRouter>
      {user ? (
        <div className="shell">
          <header className="topbar">
            <span className="text-heading">{t.appName}</span>
            <span className="text-small topbar-user">{user.full_name}</span>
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
          <Route path="*" element={<Login onLogin={setUser} />} />
        </Routes>
      )}
    </BrowserRouter>
  )
}

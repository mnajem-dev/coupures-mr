import { useEffect, useState } from 'react'
import { BrowserRouter, Navigate, NavLink, Route, Routes } from 'react-router-dom'
import { canPublishOutages } from './actions'
import { clearSession, hasSession, me, type User } from './api'
import { t } from './i18n'
import IncidentDetail from './pages/IncidentDetail'
import Incidents from './pages/Incidents'
import IncidentMap from './pages/IncidentMap'
import Login from './pages/Login'
import Moderation from './pages/Moderation'
import ScheduledOutageDrawer from './pages/ScheduledOutageDrawer'
import ScheduledOutages from './pages/ScheduledOutages'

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

  const moderates = user?.role === 'moderator' || user?.role === 'admin'

  if (checking) return <p className="text-body page-center">{t.loading}</p>

  return (
    <BrowserRouter>
      {user ? (
        <div className="shell">
          <header className="topbar">
            <span className="text-heading">{t.appName}</span>
            <nav className="nav text-body-strong">
              <NavLink to="/incidents">{t.incidents}</NavLink>
              <NavLink to="/map">{t.map}</NavLink>
              <NavLink to="/scheduled-outages">{t.outages}</NavLink>
              {moderates && <NavLink to="/moderation">{t.moderation}</NavLink>}
            </nav>
            <span className="text-small topbar-user">{user.full_name}</span>
          </header>
          <main className="content">
            <Routes>
              <Route path="/incidents" element={<Incidents />}>
                <Route path=":id" element={<IncidentDetail user={user} />} />
              </Route>
              <Route path="/map" element={<IncidentMap />} />
              <Route path="/scheduled-outages" element={<ScheduledOutages user={user} />}>
                <Route
                  path="new"
                  element={canPublishOutages(user) ? <ScheduledOutageDrawer user={user} /> : <Navigate to="/scheduled-outages" replace />}
                />
                <Route path=":id" element={<ScheduledOutageDrawer user={user} />} />
              </Route>
              {moderates && <Route path="/moderation" element={<Moderation />} />}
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

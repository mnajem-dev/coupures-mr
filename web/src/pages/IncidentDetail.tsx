import { useEffect, useState } from 'react'
import { Link, useLocation, useOutletContext, useParams } from 'react-router-dom'
import { allowedActions, type Action } from '../actions'
import { getIncident, setIncidentStatus, type Incident, type User } from '../api'
import { formatTime, t } from '../i18n'
import { ErrorMessage, StatusBadge, TypeLabel } from '../ui'

// Route 24 : fiche d'un incident, en panneau latéral au-dessus de la liste.
export default function IncidentDetail({ user }: { user: User }) {
  const onListChange = useOutletContext<(incident: Incident) => void>()
  const { id } = useParams()
  const { search } = useLocation()
  // Résultat rangé avec sa clé : un autre id repasse en « Chargement… ».
  const key = id ?? ''
  const [loaded, setLoaded] = useState<{ key: string; incident?: Incident; error?: unknown } | null>(null)
  const incident = loaded?.key === key ? (loaded.incident ?? null) : null
  const error = loaded?.key === key && 'error' in loaded ? loaded.error : null

  useEffect(() => {
    let current = true
    getIncident(Number(id)).then(
      (result) => current && setLoaded({ key, incident: result }),
      (e) => current && setLoaded({ key, error: e }),
    )
    return () => {
      current = false
    }
  }, [id, key])

  const back = `/incidents${search}`
  const rows: [string, string | number][] = incident
    ? [
        [t.neighborhood, incident.neighborhood.name],
        [t.severity, t[`severity_${incident.severity}`]],
        [t.reports, incident.reports_count],
        [t.stillOut, incident.still_out_count],
        [t.restored, incident.restored_count],
        [t.agent, incident.assigned_agent_id ? `#${incident.assigned_agent_id}` : t.unassigned],
        [t.startedAt, formatTime(incident.started_at) ?? t.none],
        [t.estimatedEnd, formatTime(incident.estimated_end_at) ?? t.none],
        [t.resolvedAt, formatTime(incident.resolved_at) ?? t.none],
      ]
    : []

  return (
    <>
      <Link to={back} className="scrim" aria-label={t.close} />
      <aside className="drawer" aria-labelledby="incident-title">
        <div className="drawer-head">
          <h2 id="incident-title" className="text-title">
            #{id}
          </h2>
          <Link to={back} className="btn btn-ghost text-body-strong">
            {t.close}
          </Link>
        </div>
        {error !== null && <ErrorMessage error={error} />}
        {incident === null && error === null && <p className="text-body muted">{t.loading}</p>}
        {incident && (
          <>
            <div className="drawer-tags">
              <TypeLabel type={incident.type} />
              <StatusBadge status={incident.status} />
            </div>
            <dl className="facts">
              {rows.map(([label, value]) => (
                <div key={label}>
                  <dt className="text-small muted">{label}</dt>
                  <dd className="text-body-strong">{value}</dd>
                </div>
              ))}
            </dl>
            <IncidentActions
              key={`${incident.id}-${incident.status}`}
              user={user}
              incident={incident}
              onDone={(updated) => {
                setLoaded({ key, incident: updated })
                onListChange(updated)
              }}
            />
          </>
        )}
      </aside>
    </>
  )
}

// Route 27 : prendre en charge, résoudre ou rejeter, avec une note facultative pour l'historique.
function IncidentActions({ user, incident, onDone }: { user: User; incident: Incident; onDone: (incident: Incident) => void }) {
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const actions = allowedActions(user, incident)
  if (actions.length === 0) return null

  const run = async (action: Action) => {
    setBusy(true)
    setError(null)
    try {
      onDone(await setIncidentStatus(incident.id, action, note.trim()))
    } catch (e) {
      setError(e)
      setBusy(false)
    }
  }

  return (
    <div className="actions">
      <label className="field">
        <span className="text-small">{t.note}</span>
        <textarea className="text-body" rows={2} maxLength={280} value={note} onChange={(e) => setNote(e.target.value)} />
      </label>
      {error !== null && <ErrorMessage error={error} />}
      <div className="filters">
        {actions.map((action) => (
          <button
            key={action}
            type="button"
            className={`btn text-body-strong ${action === 'rejected' ? 'btn-danger' : 'btn-primary'}`}
            disabled={busy}
            onClick={() => run(action)}
          >
            {t[`action_${action}`]}
          </button>
        ))}
      </div>
    </div>
  )
}

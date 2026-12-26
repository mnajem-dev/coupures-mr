import { useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { getIncident, type Incident } from '../api'
import { formatTime, useT } from '../i18n'
import { ErrorMessage, StatusBadge, TypeLabel } from '../ui'

// Route 24 : fiche d'un incident, en panneau latéral au-dessus de la liste.
export default function IncidentDetail() {
  const { lang, t } = useT()
  const { id } = useParams()
  const { search } = useLocation()
  // Résultat rangé avec sa clé : un autre id ou une autre langue repasse en « Chargement… ».
  const key = `${id}-${lang}`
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
        [t.startedAt, formatTime(incident.started_at, lang) ?? t.none],
        [t.estimatedEnd, formatTime(incident.estimated_end_at, lang) ?? t.none],
        [t.resolvedAt, formatTime(incident.resolved_at, lang) ?? t.none],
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
          </>
        )}
      </aside>
    </>
  )
}

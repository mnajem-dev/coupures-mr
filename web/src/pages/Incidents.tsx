import { useEffect, useState } from 'react'
import { Link, Outlet } from 'react-router-dom'
import { listIncidents, listNeighborhoods, type Incident, type Neighborhood, type Page } from '../api'
import { useFilters } from '../filters'
import { formatTime, t } from '../i18n'
import { ErrorMessage, Pager, StatusBadge, TypeLabel } from '../ui'

const STATUSES = ['reported', 'confirmed', 'in_progress', 'resolved', 'rejected'] as const
const TYPES = ['power', 'water'] as const

// Route 23 : liste filtrée.
export default function Incidents() {
  const [params, setFilter] = useFilters()
  const [neighborhoods, setNeighborhoods] = useState<Neighborhood[]>([])
  const [neighborhoodsError, setNeighborhoodsError] = useState<unknown>(null)

  const status = params.get('status') ?? ''
  const type = params.get('type') ?? ''
  const neighborhood = params.get('neighborhood') ?? ''
  const page = Number(params.get('page') ?? 1)

  useEffect(() => {
    listNeighborhoods().then(setNeighborhoods, setNeighborhoodsError)
  }, [])

  // Résultat rangé avec sa clé : de nouveaux filtres repassent en « Chargement… ».
  const key = params.toString()
  const [loaded, setLoaded] = useState<{ key: string; data?: Page<Incident>; error?: unknown } | null>(null)
  const data = loaded?.key === key ? (loaded.data ?? null) : null
  const error = loaded?.key === key && 'error' in loaded ? loaded.error : neighborhoodsError

  useEffect(() => {
    let current = true
    listIncidents({ status, type, neighborhood, page }).then(
      (result) => current && setLoaded({ key, data: result }),
      (e) => current && setLoaded({ key, error: e }),
    )
    return () => {
      current = false
    }
  }, [status, type, neighborhood, page, key])

  // Après une action dans la fiche (route 27), la ligne de la liste suit sans recharger.
  const onChange = (incident: Incident) =>
    setLoaded(
      (l) => l?.data ? { ...l, data: { ...l.data, results: l.data.results.map((i) => (i.id === incident.id ? incident : i)) } } : l,
    )

  return (
    <>
      <h1 className="text-title">{t.incidents}</h1>

      <div className="filters">
        <select className="text-body" aria-label={t.status} value={status} onChange={(e) => setFilter('status', e.target.value)}>
          <option value="">{t.allStatuses}</option>
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {t[`status_${s}`]}
            </option>
          ))}
        </select>
        <select className="text-body" aria-label={t.type} value={type} onChange={(e) => setFilter('type', e.target.value)}>
          <option value="">{t.allTypes}</option>
          {TYPES.map((ty) => (
            <option key={ty} value={ty}>
              {t[`type_${ty}`]}
            </option>
          ))}
        </select>
        <select
          className="text-body"
          aria-label={t.neighborhood}
          value={neighborhood}
          onChange={(e) => setFilter('neighborhood', e.target.value)}
        >
          <option value="">{t.allNeighborhoods}</option>
          {neighborhoods.map((n) => (
            <option key={n.id} value={n.id}>
              {n.name}
            </option>
          ))}
        </select>
      </div>

      {error !== null && <ErrorMessage error={error} />}
      {data === null && error === null && <p className="text-body muted">{t.loading}</p>}
      {data && data.results.length === 0 && <p className="text-body muted">{t.empty}</p>}

      {data && data.results.length > 0 && (
        <div className="card table-wrap">
          <table className="text-body">
            <thead className="text-small">
              <tr>
                <th>#</th>
                <th>{t.type}</th>
                <th>{t.neighborhood}</th>
                <th>{t.status}</th>
                <th>{t.severity}</th>
                <th>{t.reports}</th>
                <th>{t.startedAt}</th>
              </tr>
            </thead>
            <tbody>
              {data.results.map((incident) => (
                <tr key={incident.id}>
                  <td>
                    <Link className="text-body-strong" to={`/incidents/${incident.id}?${params}`}>
                      #{incident.id}
                    </Link>
                  </td>
                  <td>
                    <TypeLabel type={incident.type} />
                  </td>
                  <td>{incident.neighborhood.name}</td>
                  <td>
                    <StatusBadge status={incident.status} />
                  </td>
                  <td>{t[`severity_${incident.severity}`]}</td>
                  <td>{incident.reports_count}</td>
                  <td className="nowrap">{formatTime(incident.started_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <Pager total={t.total(data.count)} page={page} data={data} goTo={(p) => setFilter('page', String(p))} />
        </div>
      )}

      <Outlet context={onChange} />
    </>
  )
}

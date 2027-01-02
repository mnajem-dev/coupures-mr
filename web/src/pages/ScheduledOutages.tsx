import { useEffect, useState } from 'react'
import { Link, Outlet } from 'react-router-dom'
import { canPublishOutages } from '../actions'
import { listNeighborhoods, listScheduledOutages, type Neighborhood, type Page, type ScheduledOutage, type User } from '../api'
import { useFilters } from '../filters'
import { formatTime, t } from '../i18n'
import { ErrorMessage, OutageBadge, Pager, TypeLabel } from '../ui'

export interface OutagesContext {
  neighborhoods: Neighborhood[]
  reload: () => void
}

// Route 28 : liste filtrée des coupures programmées.
export default function ScheduledOutages({ user }: { user: User }) {
  const [params, setFilter] = useFilters()
  const [neighborhoods, setNeighborhoods] = useState<Neighborhood[]>([])
  const [neighborhoodsError, setNeighborhoodsError] = useState<unknown>(null)
  const [version, setVersion] = useState(0)

  const from = params.get('from') ?? ''
  const to = params.get('to') ?? ''
  const type = params.get('type') ?? ''
  const neighborhood = params.get('neighborhood') ?? ''
  const page = Number(params.get('page') ?? 1)

  useEffect(() => {
    listNeighborhoods().then(setNeighborhoods, setNeighborhoodsError)
  }, [])

  const key = `${params}|${version}`
  const [loaded, setLoaded] = useState<{ key: string; data?: Page<ScheduledOutage>; error?: unknown } | null>(null)
  const data = loaded?.key === key ? (loaded.data ?? null) : null
  const error = loaded?.key === key && 'error' in loaded ? loaded.error : neighborhoodsError

  useEffect(() => {
    let current = true
    listScheduledOutages({ from, to, type, neighborhood, page }).then(
      (result) => current && setLoaded({ key, data: result }),
      (e) => current && setLoaded({ key, error: e }),
    )
    return () => {
      current = false
    }
  }, [from, to, type, neighborhood, page, key])

  const context: OutagesContext = { neighborhoods, reload: () => setVersion((v) => v + 1) }

  return (
    <>
      <div className="page-head">
        <h1 className="text-title">{t.outages}</h1>
        {canPublishOutages(user) && (
          <Link className="btn btn-primary text-body-strong" to={`/scheduled-outages/new?${params}`}>
            {t.newOutage}
          </Link>
        )}
      </div>

      <div className="filters">
        <label className="field">
          <span className="text-small">{t.from}</span>
          <input className="text-body" type="date" value={from} onChange={(e) => setFilter('from', e.target.value)} />
        </label>
        <label className="field">
          <span className="text-small">{t.to}</span>
          <input className="text-body" type="date" value={to} onChange={(e) => setFilter('to', e.target.value)} />
        </label>
        <label className="field">
          <span className="text-small">{t.type}</span>
          <select className="text-body" value={type} onChange={(e) => setFilter('type', e.target.value)}>
            <option value="">{t.allTypes}</option>
            <option value="power">{t.type_power}</option>
            <option value="water">{t.type_water}</option>
          </select>
        </label>
        <label className="field">
          <span className="text-small">{t.neighborhood}</span>
          <select className="text-body" value={neighborhood} onChange={(e) => setFilter('neighborhood', e.target.value)}>
            <option value="">{t.allNeighborhoods}</option>
            {neighborhoods.map((n) => (
              <option key={n.id} value={n.id}>
                {n.name}
              </option>
            ))}
          </select>
        </label>
      </div>

      {error !== null && <ErrorMessage error={error} />}
      {data === null && error === null && <p className="text-body muted">{t.loading}</p>}
      {data && data.results.length === 0 && <p className="text-body muted">{t.noOutages}</p>}

      {data && data.results.length > 0 && (
        <div className="card table-wrap">
          <table className="text-body">
            <thead className="text-small">
              <tr>
                <th>#</th>
                <th>{t.type}</th>
                <th>{t.outageTitle}</th>
                <th>{t.neighborhoods}</th>
                <th>{t.startedAt}</th>
                <th>{t.end}</th>
                <th>{t.status}</th>
              </tr>
            </thead>
            <tbody>
              {data.results.map((outage) => (
                <tr key={outage.id}>
                  <td>
                    <Link className="text-body-strong" to={`/scheduled-outages/${outage.id}?${params}`}>
                      #{outage.id}
                    </Link>
                  </td>
                  <td>
                    <TypeLabel type={outage.type} />
                  </td>
                  <td>{outage.title}</td>
                  <td>{outage.neighborhoods.map((n) => n.name).join(', ')}</td>
                  <td className="nowrap">{formatTime(outage.start_at)}</td>
                  <td className="nowrap">{formatTime(outage.end_at)}</td>
                  <td>
                    <OutageBadge outage={outage} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <Pager total={t.totalOutages(data.count)} page={page} data={data} goTo={(p) => setFilter('page', String(p))} />
        </div>
      )}

      <Outlet context={context} />
    </>
  )
}

import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { blockUser, listReports, rejectReport, type Author, type Page, type Report } from '../api'
import { useFilters } from '../filters'
import { formatTime, t } from '../i18n'
import { ErrorMessage, Pager, StatusBadge, TypeLabel } from '../ui'

const STATUSES = ['pending', 'attached', 'rejected'] as const

function Reliability({ author }: { author: Author }) {
  return (
    <span className={author.reliability < 0.5 ? 'text-body-strong low-reliability' : 'text-body-strong'}>
      {author.reliability.toLocaleString('fr-FR', { minimumFractionDigits: 2 })}
    </span>
  )
}

// Route 33 : signalements à modérer. Le signalement ouvert est aussi dans l'URL (?report=).
export default function Moderation() {
  const [params, setFilter] = useFilters()
  const status = params.get('status') ?? ''
  const suspect = params.get('suspect') ?? ''
  const page = Number(params.get('page') ?? 1)

  const key = `${status}|${suspect}|${page}`
  const [loaded, setLoaded] = useState<{ key: string; data?: Page<Report>; error?: unknown } | null>(null)
  const data = loaded?.key === key ? (loaded.data ?? null) : null
  const error = loaded?.key === key && 'error' in loaded ? loaded.error : null

  useEffect(() => {
    let current = true
    listReports({ status, suspect, page }).then(
      (result) => current && setLoaded({ key, data: result }),
      (e) => current && setLoaded({ key, error: e }),
    )
    return () => {
      current = false
    }
  }, [status, suspect, page, key])

  const update = (change: (report: Report) => Report) =>
    setLoaded((l) => (l?.data ? { ...l, data: { ...l.data, results: l.data.results.map(change) } } : l))
  // La fiabilité et le blocage valent pour tous les signalements du même auteur.
  const updateAuthor = (author: Author) =>
    update((r) => (r.author.id === author.id ? { ...r, author: { ...r.author, ...author } } : r))

  const linkTo = (report?: number) => {
    const next = new URLSearchParams(params)
    if (report) next.set('report', String(report))
    else next.delete('report')
    return `/moderation?${next}`
  }
  const selected = data?.results.find((r) => String(r.id) === params.get('report'))

  return (
    <>
      <div>
        <h1 className="text-title">{t.moderation}</h1>
        <p className="text-body muted">{t.moderationLead}</p>
      </div>

      <div className="filters">
        <select className="text-body" aria-label={t.status} value={status} onChange={(e) => setFilter('status', e.target.value)}>
          <option value="">{t.allStatuses}</option>
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {t[`status_${s}`]}
            </option>
          ))}
        </select>
        <label className="check text-body">
          <input type="checkbox" checked={suspect === 'true'} onChange={(e) => setFilter('suspect', e.target.checked ? 'true' : '')} />
          {t.suspectOnly}
        </label>
      </div>

      {error !== null && <ErrorMessage error={error} />}
      {data === null && error === null && <p className="text-body muted">{t.loading}</p>}
      {data && data.results.length === 0 && <p className="text-body muted">{t.noReports}</p>}

      {data && data.results.length > 0 && (
        <div className="card table-wrap">
          <table className="text-body">
            <thead className="text-small">
              <tr>
                <th>#</th>
                <th>{t.type}</th>
                <th>{t.neighborhood}</th>
                <th>{t.author}</th>
                <th>{t.reliability}</th>
                <th>{t.comment}</th>
                <th>{t.status}</th>
                <th>{t.reportedAt}</th>
              </tr>
            </thead>
            <tbody>
              {data.results.map((report) => (
                <tr key={report.id}>
                  <td>
                    <Link className="text-body-strong" to={linkTo(report.id)}>
                      #{report.id}
                    </Link>
                  </td>
                  <td>
                    <TypeLabel type={report.type} />
                  </td>
                  <td>{report.neighborhood.name}</td>
                  <td>{report.author.full_name}</td>
                  <td>
                    <Reliability author={report.author} />
                  </td>
                  <td className="muted">{report.comment || t.none}</td>
                  <td>
                    <StatusBadge status={report.status} />
                  </td>
                  <td className="nowrap">{formatTime(report.reported_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <Pager total={t.totalReports(data.count)} page={page} data={data} goTo={(p) => setFilter('page', String(p))} />
        </div>
      )}

      {selected && (
        <ReportDrawer
          key={selected.id}
          report={selected}
          back={linkTo()}
          onReject={(report) => {
            update((r) => (r.id === report.id ? report : r))
            updateAuthor(report.author)
          }}
          onBlock={updateAuthor}
        />
      )}
    </>
  )
}

interface DrawerProps {
  report: Report
  back: string
  onReject: (report: Report) => void
  onBlock: (author: Author) => void
}

// Routes 34 et 35 : le motif est obligatoire pour rejeter comme pour bloquer.
function ReportDrawer({ report, back, onReject, onBlock }: DrawerProps) {
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const { author } = report
  const rejected = report.status === 'rejected'

  const run = async (action: () => Promise<void>) => {
    setBusy(true)
    setError(null)
    try {
      await action()
      setReason('')
    } catch (e) {
      setError(e)
    } finally {
      setBusy(false)
    }
  }
  const disabled = busy || !reason.trim()

  return (
    <>
      <Link to={back} className="scrim" aria-label={t.close} />
      <aside className="drawer" aria-labelledby="report-title">
        <div className="drawer-head">
          <h2 id="report-title" className="text-title">
            {t.report} #{report.id}
          </h2>
          <Link to={back} className="btn btn-ghost text-body-strong">
            {t.close}
          </Link>
        </div>
        <div className="drawer-tags">
          <TypeLabel type={report.type} />
          <StatusBadge status={report.status} />
        </div>
        {report.photo ? <img className="photo" src={report.photo} alt={t.photo} /> : <p className="text-body muted">{t.noPhoto}</p>}
        <dl className="facts">
          <div>
            <dt className="text-small muted">{t.comment}</dt>
            <dd className="text-body-strong">{report.comment || t.none}</dd>
          </div>
          <div>
            <dt className="text-small muted">{t.author}</dt>
            <dd className="text-body-strong">
              {author.full_name}
              {author.is_blocked && ` (${t.blocked.toLowerCase()})`}
            </dd>
          </div>
          <div>
            <dt className="text-small muted">{t.reliability}</dt>
            <dd>
              <Reliability author={author} />
            </dd>
          </div>
          {report.incident_id && (
            <div>
              <dt className="text-small muted">{t.incident}</dt>
              <dd className="text-body-strong">
                <Link to={`/incidents/${report.incident_id}`}>#{report.incident_id}</Link>
              </dd>
            </div>
          )}
          {report.rejection_reason && (
            <div>
              <dt className="text-small muted">{t.rejectedFor}</dt>
              <dd className="text-body-strong">{report.rejection_reason}</dd>
            </div>
          )}
        </dl>
        {!(rejected && author.is_blocked) && (
          <div className="actions">
            <label className="field">
              <span className="text-small">{t.reason}</span>
              <input
                className="text-body"
                list="reasons"
                maxLength={280}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              />
              <datalist id="reasons">
                {t.reasons.map((r) => (
                  <option key={r} value={r} />
                ))}
              </datalist>
            </label>
            {error !== null && <ErrorMessage error={error} />}
            <div className="filters">
              {!rejected && (
                <button
                  type="button"
                  className="btn btn-danger text-body-strong"
                  disabled={disabled}
                  onClick={() => run(async () => onReject(await rejectReport(report.id, reason.trim())))}
                >
                  {t.rejectReport}
                </button>
              )}
              {!author.is_blocked && (
                <button
                  type="button"
                  className="btn btn-ghost text-body-strong"
                  disabled={disabled}
                  onClick={() => run(async () => onBlock(await blockUser(author.id, reason.trim())))}
                >
                  {t.blockAuthor}
                </button>
              )}
            </div>
          </div>
        )}
      </aside>
    </>
  )
}

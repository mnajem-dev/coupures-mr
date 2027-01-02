import { useEffect, useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate, useOutletContext, useParams } from 'react-router-dom'
import { canEditOutage, OPERATORS } from '../actions'
import {
  ApiError,
  cancelScheduledOutage,
  createScheduledOutage,
  getScheduledOutage,
  updateScheduledOutage,
  type OutageType,
  type ScheduledOutage,
  type User,
} from '../api'
import { formatTime, t } from '../i18n'
import { ErrorMessage, OutageBadge, TypeLabel } from '../ui'
import type { OutagesContext } from './ScheduledOutages'

// Panneau latéral : création sans :id (route 30), sinon fiche (29), modification (31) et annulation (32).
export default function ScheduledOutageDrawer({ user }: { user: User }) {
  const { id } = useParams()
  const { search } = useLocation()
  const key = id ?? ''
  const [loaded, setLoaded] = useState<{ key: string; outage?: ScheduledOutage; error?: unknown } | null>(null)
  const outage = loaded?.key === key ? (loaded.outage ?? null) : null
  const error = loaded?.key === key && 'error' in loaded ? loaded.error : null

  useEffect(() => {
    if (!id) return
    let current = true
    getScheduledOutage(Number(id)).then(
      (result) => current && setLoaded({ key, outage: result }),
      (e) => current && setLoaded({ key, error: e }),
    )
    return () => {
      current = false
    }
  }, [id, key])

  const back = `/scheduled-outages${search}`
  const editable = !id || (outage !== null && canEditOutage(user, outage))

  return (
    <>
      <Link to={back} className="scrim" aria-label={t.close} />
      <aside className="drawer" aria-labelledby="outage-title">
        <div className="drawer-head">
          <h2 id="outage-title" className="text-title">
            {id ? `#${id}` : t.newOutage}
          </h2>
          <Link to={back} className="btn btn-ghost text-body-strong">
            {t.close}
          </Link>
        </div>
        {error !== null && <ErrorMessage error={error} />}
        {id && outage === null && error === null && <p className="text-body muted">{t.loading}</p>}
        {outage && (
          <div className="drawer-tags">
            <TypeLabel type={outage.type} />
            <OutageBadge outage={outage} />
          </div>
        )}
        {editable && <OutageForm key={key} user={user} outage={outage} back={back} />}
        {outage && !editable && <OutageFacts outage={outage} />}
      </aside>
    </>
  )
}

function OutageFacts({ outage }: { outage: ScheduledOutage }) {
  const rows = [
    [t.outageTitle, outage.title],
    [t.description, outage.description || t.none],
    [t.neighborhoods, outage.neighborhoods.map((n) => n.name).join(', ')],
    [t.startedAt, formatTime(outage.start_at)],
    [t.end, formatTime(outage.end_at)],
  ]
  return (
    <dl className="facts">
      {rows.map(([label, value]) => (
        <div key={label}>
          <dt className="text-small muted">{label}</dt>
          <dd className="text-body-strong">{value}</dd>
        </div>
      ))}
    </dl>
  )
}

function OutageForm({ user, outage, back }: { user: User; outage: ScheduledOutage | null; back: string }) {
  const { neighborhoods, reload } = useOutletContext<OutagesContext>()
  const navigate = useNavigate()
  const isAdmin = user.role === 'admin'
  const [type, setType] = useState<OutageType>(outage?.type ?? (user.operator === OPERATORS.water ? 'water' : 'power'))
  const [title, setTitle] = useState(outage?.title ?? '')
  const [description, setDescription] = useState(outage?.description ?? '')
  const [ids, setIds] = useState<number[]>(outage?.neighborhoods.map((n) => n.id) ?? [])
  // L'heure saisie est celle de Nouakchott, donc UTC (voir formatTime).
  const [start, setStart] = useState(outage?.start_at.slice(0, 16) ?? '')
  const [end, setEnd] = useState(outage?.end_at.slice(0, 16) ?? '')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)

  const run = async (action: () => Promise<unknown>) => {
    setBusy(true)
    setError(null)
    try {
      await action()
      reload()
      navigate(back)
    } catch (e) {
      setError(e)
      setBusy(false)
    }
  }

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (ids.length === 0) return setError(new ApiError('validation_error', t.neighborhoodRequired))
    if (end <= start) return setError(new ApiError('validation_error', t.endBeforeStart))
    const input = {
      type,
      title: title.trim(),
      description: description.trim(),
      neighborhood_ids: ids,
      start_at: `${start}:00Z`,
      end_at: `${end}:00Z`,
      // Contrat : seul un admin envoie operator, celui d'un agent vient de son compte.
      ...(isAdmin && { operator: OPERATORS[type] }),
    }
    void run(() => (outage ? updateScheduledOutage(outage.id, input) : createScheduledOutage(input)))
  }

  return (
    <form className="actions" onSubmit={submit}>
      {isAdmin && (
        <label className="field">
          <span className="text-small">{t.type}</span>
          <select className="text-body" value={type} onChange={(e) => setType(e.target.value as OutageType)}>
            <option value="power">{t.type_power} (SOMELEC)</option>
            <option value="water">{t.type_water} (SNDE)</option>
          </select>
        </label>
      )}
      {!isAdmin && !outage && <TypeLabel type={type} />}
      <label className="field">
        <span className="text-small">{t.outageTitle}</span>
        <input className="text-body" required pattern=".*\S.*" maxLength={150} value={title} onChange={(e) => setTitle(e.target.value)} />
      </label>
      <label className="field">
        <span className="text-small">{t.description}</span>
        <textarea className="text-body" rows={2} value={description} onChange={(e) => setDescription(e.target.value)} />
      </label>
      <fieldset className="checks">
        <legend className="text-small">{t.neighborhoods}</legend>
        {neighborhoods.map((n) => (
          <label key={n.id} className="check text-body">
            <input
              type="checkbox"
              checked={ids.includes(n.id)}
              onChange={(e) => setIds(e.target.checked ? [...ids, n.id] : ids.filter((i) => i !== n.id))}
            />
            {n.name}
          </label>
        ))}
      </fieldset>
      <label className="field">
        <span className="text-small">{t.startedAt}</span>
        <input className="text-body" type="datetime-local" required value={start} onChange={(e) => setStart(e.target.value)} />
      </label>
      <label className="field">
        <span className="text-small">{t.end}</span>
        <input className="text-body" type="datetime-local" required value={end} onChange={(e) => setEnd(e.target.value)} />
      </label>
      {error !== null && <ErrorMessage error={error} />}
      <div className="filters">
        <button type="submit" className="btn btn-primary text-body-strong" disabled={busy}>
          {outage ? t.save : t.publish}
        </button>
        {outage && (
          <button
            type="button"
            className="btn btn-danger text-body-strong"
            disabled={busy}
            onClick={() => window.confirm(t.confirmCancel) && run(() => cancelScheduledOutage(outage.id))}
          >
            {t.cancelOutage}
          </button>
        )}
      </div>
    </form>
  )
}

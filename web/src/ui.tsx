import { outageState } from './actions'
import type { ApiError, OutageType, ReportStatus, ScheduledOutage, Status } from './api'
import { t } from './i18n'
import { ICON_PATHS } from './icons'

// design/README.md : électricité et eau = toujours l'icône ET le mot.
export function TypeLabel({ type }: { type: OutageType }) {
  return (
    <span className={`type type-${type}`}>
      <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
        <path d={ICON_PATHS[type]} fill="currentColor" />
      </svg>
      {t[`type_${type}`]}
    </span>
  )
}

export function StatusBadge({ status }: { status: Status | ReportStatus }) {
  return <span className={`badge text-label status-${status}`}>{t[`status_${status}`]}</span>
}

const OUTAGE_COLORS = { cancelled: 'rejected', finished: 'reported', ongoing: 'in_progress', upcoming: 'resolved' }

export function OutageBadge({ outage }: { outage: ScheduledOutage }) {
  const state = outageState(outage)
  return <span className={`badge text-label status-${OUTAGE_COLORS[state]}`}>{t[`outage_${state}`]}</span>
}

interface PagerProps {
  total: string
  page: number
  data: { previous: string | null; next: string | null }
  goTo: (page: number) => void
}

export function Pager({ total, page, data, goTo }: PagerProps) {
  return (
    <div className="pager text-small">
      <span>{total}</span>
      <button type="button" className="btn btn-ghost text-body-strong" disabled={!data.previous} onClick={() => goTo(page - 1)}>
        {t.previous}
      </button>
      <button type="button" className="btn btn-ghost text-body-strong" disabled={!data.next} onClick={() => goTo(page + 1)}>
        {t.next}
      </button>
    </div>
  )
}

// Un seul composant pour toutes les erreurs du contrat : le serveur envoie déjà le message traduit.
const errorText = (error: unknown) => {
  const e = error as ApiError
  if (e?.code === 'network') return t.networkError
  return e?.message || t.unknownError
}

export function ErrorMessage({ error }: { error: unknown }) {
  return (
    <p role="alert" className="error text-body">
      {errorText(error)}
    </p>
  )
}

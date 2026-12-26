import type { ApiError, OutageType, Status } from './api'
import { useT, type Dict } from './i18n'

// design/README.md : électricité et eau = toujours l'icône ET le mot.
export function TypeLabel({ type }: { type: OutageType }) {
  const { t } = useT()
  return (
    <span className={`type type-${type}`}>
      <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
        {type === 'power' ? (
          <path d="M13 2 4 14h7l-1 8 9-12h-7z" fill="currentColor" />
        ) : (
          <path d="M12 2s7 8 7 13a7 7 0 0 1-14 0c0-5 7-13 7-13z" fill="currentColor" />
        )}
      </svg>
      {t[`type_${type}`]}
    </span>
  )
}

export function StatusBadge({ status }: { status: Status }) {
  const { t } = useT()
  return <span className={`badge text-label status-${status}`}>{t[`status_${status}`]}</span>
}

// Un seul composant pour toutes les erreurs du contrat : le serveur envoie déjà le message traduit.
const errorText = (error: unknown, t: Dict) => {
  const e = error as ApiError
  if (e?.code === 'network') return t.networkError
  return e?.message || t.unknownError
}

export function ErrorMessage({ error }: { error: unknown }) {
  const { t } = useT()
  return (
    <p role="alert" className="error text-body">
      {errorText(error, t)}
    </p>
  )
}

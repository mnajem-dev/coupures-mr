import { useSearchParams } from 'react-router-dom'

// Les filtres vivent dans l'URL, donc un lien filtré se partage. Changer un filtre revient à la page 1.
export function useFilters() {
  const [params, setParams] = useSearchParams()
  const setFilter = (key: string, value: string) => {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    if (key !== 'page') next.delete('page')
    setParams(next)
  }
  return [params, setFilter] as const
}

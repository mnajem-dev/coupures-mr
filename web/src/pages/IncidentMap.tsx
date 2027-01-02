import { divIcon } from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { useEffect, useState } from 'react'
import { MapContainer, Marker, TileLayer } from 'react-leaflet'
import { Link } from 'react-router-dom'
import { listMapIncidents, type MapFeature } from '../api'
import { useFilters } from '../filters'
import { formatTime, t } from '../i18n'
import { ICON_PATHS } from '../icons'
import { ErrorMessage, StatusBadge, TypeLabel } from '../ui'

const NOUAKCHOTT: [number, number] = [18.08, -15.965]
const SIZES = { low: 28, medium: 34, high: 42 }

const markerIcon = ({ type, severity }: MapFeature['properties'], selected: boolean) =>
  divIcon({
    className: `marker marker-${type}${selected ? ' marker-selected' : ''}`,
    iconSize: [SIZES[severity], SIZES[severity]],
    html: `<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="${ICON_PATHS[type]}" fill="currentColor"/></svg>`,
  })

// Route 19 : incidents actifs sur un fond OpenStreetMap.
export default function IncidentMap() {
  const [params, setFilter] = useFilters()
  const type = params.get('type') ?? ''
  const [features, setFeatures] = useState<MapFeature[]>([])
  const [error, setError] = useState<unknown>(null)
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const selected = features.find((f) => f.properties.id === selectedId)?.properties

  useEffect(() => {
    let current = true
    listMapIncidents(type).then(
      (result) => {
        if (!current) return
        setFeatures(result)
        setError(null)
      },
      (e) => current && setError(e),
    )
    return () => {
      current = false
    }
  }, [type])

  return (
    <>
      <div>
        <h1 className="text-title">{t.mapTitle}</h1>
        <p className="text-body muted">{t.mapLead}</p>
      </div>

      <div className="filters">
        <select className="text-body" aria-label={t.type} value={type} onChange={(e) => setFilter('type', e.target.value)}>
          <option value="">{t.allTypes}</option>
          <option value="power">{t.type_power}</option>
          <option value="water">{t.type_water}</option>
        </select>
      </div>

      {error !== null && <ErrorMessage error={error} />}

      <div className="map-layout">
        <MapContainer className="map" center={NOUAKCHOTT} zoom={12}>
          <TileLayer
            url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          />
          {features.map(({ geometry, properties: p }) => (
            <Marker
              key={p.id}
              position={[geometry.coordinates[1], geometry.coordinates[0]]}
              icon={markerIcon(p, p.id === selectedId)}
              title={`#${p.id}, ${t[`type_${p.type}`]}, ${t[`status_${p.status}`]}`}
              eventHandlers={{
                click: () => setSelectedId(p.id),
                // Leaflet n'envoie pas de clic quand on appuie sur Entrée.
                keypress: (e) => e.originalEvent.key === 'Enter' && setSelectedId(p.id),
              }}
            />
          ))}
        </MapContainer>

        <aside className="card map-side" aria-live="polite">
          {selected ? (
            <>
              <h2 className="text-title">#{selected.id}</h2>
              <div className="drawer-tags">
                <TypeLabel type={selected.type} />
                <StatusBadge status={selected.status} />
              </div>
              <p className="text-body muted">
                {t.severity} : {t[`severity_${selected.severity}`]}
                <br />
                {t.reports} : {selected.reports_count}
                <br />
                {t.startedAt} : {formatTime(selected.started_at)}
              </p>
              <Link className="btn btn-primary text-body-strong" to={`/incidents/${selected.id}`}>
                {t.openIncident}
              </Link>
            </>
          ) : (
            <p className="text-body muted">{t.pickPoint}</p>
          )}
        </aside>
      </div>
    </>
  )
}

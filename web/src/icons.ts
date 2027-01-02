import type { OutageType } from './api'

// Partagées entre TypeLabel (React) et les points de la carte (HTML de Leaflet).
export const ICON_PATHS: Record<OutageType, string> = {
  power: 'M13 2 4 14h7l-1 8 9-12h-7z',
  water: 'M12 2s7 8 7 13a7 7 0 0 1-14 0c0-5 7-13 7-13z',
}

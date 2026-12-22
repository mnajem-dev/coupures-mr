// Généré par design/build_tokens.py à partir de design/tokens.json. Ne pas modifier à la main.

export const lightColors = {
  surface: '#f7f8fa',
  surfaceRaised: '#ffffff',
  border: '#d5dae3',
  ink: '#14213d',
  inkMuted: '#5b6270',
  brand: '#14213d',
  onBrand: '#ffffff',
  power: '#b07b00',
  powerText: '#8a5a00',
  powerTint: '#fdf1cc',
  water: '#1b8a8f',
  waterText: '#126266',
  waterTint: '#d7f0f1',
  statusReported: '#4a505c',
  statusReportedBg: '#eceef2',
  statusConfirmed: '#9a4408',
  statusConfirmedBg: '#fdebd3',
  statusInProgress: '#1d4ed8',
  statusInProgressBg: '#dee7fd',
  statusResolved: '#1a6b44',
  statusResolvedBg: '#d9f2e5',
  statusRejected: '#b42318',
  statusRejectedBg: '#fbe1de',
  focus: '#2f6feb',
} as const;

export const darkColors = {
  surface: '#0f1524',
  surfaceRaised: '#182036',
  border: '#2b3550',
  ink: '#eef1f7',
  inkMuted: '#a3acbd',
  brand: '#8fa8e0',
  onBrand: '#0f1524',
  power: '#f5b92e',
  powerText: '#f5b92e',
  powerTint: '#3a2e0c',
  water: '#3fb8bd',
  waterText: '#5cc8cc',
  waterTint: '#0e3436',
  statusReported: '#c2c9d6',
  statusReportedBg: '#262e44',
  statusConfirmed: '#f8b15a',
  statusConfirmedBg: '#3d2610',
  statusInProgress: '#9db8fa',
  statusInProgressBg: '#1b2a55',
  statusResolved: '#6fd3a2',
  statusResolvedBg: '#113526',
  statusRejected: '#f7958b',
  statusRejectedBg: '#45191a',
  focus: '#7aa2f7',
} as const;

export const spacing = {
  space1: 4,
  space2: 8,
  space3: 12,
  space4: 16,
  space6: 24,
  space8: 32,
  tapMin: 48,
} as const;

export const radius = {
  radiusSm: 6,
  radiusMd: 12,
  radiusLg: 20,
  radiusPill: 999,
} as const;

// Police : @expo-google-fonts/ibm-plex-sans-arabic (400, 600, 700)
export const typography = {
  display: { fontSize: 32, lineHeight: 40, fontWeight: '700' },
  title: { fontSize: 22, lineHeight: 30, fontWeight: '600' },
  heading: { fontSize: 18, lineHeight: 26, fontWeight: '600' },
  body: { fontSize: 16, lineHeight: 24, fontWeight: '400' },
  bodyStrong: { fontSize: 16, lineHeight: 24, fontWeight: '600' },
  small: { fontSize: 14, lineHeight: 20, fontWeight: '400' },
  label: { fontSize: 13, lineHeight: 16, fontWeight: '600' },
} as const;

export type ColorName = keyof typeof lightColors;

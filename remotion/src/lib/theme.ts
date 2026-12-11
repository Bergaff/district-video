export const palette = {
  night: '#070B16',
  night2: '#0C1226',
  panel: 'rgba(17, 24, 43, 0.82)',
  panelSolid: '#121A30',
  stroke: 'rgba(255, 255, 255, 0.10)',
  ink: '#F5F7FF',
  inkMuted: 'rgba(233, 238, 255, 0.66)',
  lime: '#B8FF4A',
  limeSoft: '#E6FFB2',
  sky: '#6EC6FF',
  violet: '#A896FF',
  coral: '#FF7A7A',
  gold: '#FFD166',
  emoji: ['#1D2742', '#26314F', '#1A2338', '#2A3555'],
};

export const fontStack = {
  display: 'Unbounded, system-ui, sans-serif',
  text: 'Manrope, system-ui, sans-serif',
};

/** Сетка кадра 1080×1920. */
export const frame = {
  width: 1080,
  height: 1920,
  margin: 72,
  top: 220,
  mapTop: 370,
  mapHeight: 700,
  cardsTop: 1235,
  ctaTop: 1745,
};

/** Тайминг сцены в кадрах (30 fps, 240 кадров = 8 секунд). */
export const timeline = {
  header: 0,
  mapIn: 8,
  mapInDuration: 24,
  outline: 16,
  outlineDuration: 84,
  fill: 82,
  fillDuration: 22,
  cards: 112,
  cardsStep: 10,
  cardsDuration: 20,
  review: 146,
  reviewDuration: 22,
  aiHook: 168,
  cta: 190,
  ctaDuration: 24,
  fadeOut: 222,
};

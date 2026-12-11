/**
 * Тайминги и сетка горизонтального формата (1920×1080, 30 fps, 300 кадров = 10 с).
 *
 * Сценарий:
 *  0–26    телефон выезжает из-за левого края и тормозит в центре
 * 12–46    внутри телефона появляется карта Москвы (city view)
 * 40–96    камера наезжает на район (city → district), параллельно обводка
 * 96–126   заливка района, точки категорий
 *104–150   правый блок: название, округ, площадь
 *128–206   карточки категорий, отзыв, ИИ-строка
 *206–240   CTA
 *240–300   финальный «hold» для монтажа
 */
export const horiz = {
  width: 1920,
  height: 1080,
  fps: 30,
  durationInFrames: 300,
} as const;

export const phone = {
  /**
   * Телефон центрируется в свободной левой зоне (0…1320), а не в кадре:
   * справа остаётся колонка ~600px под информацию.
   */
  x: 470,
  y: 552,
  width: 470,
  height: 950,
  radius: 56,
  bezel: 12,
  /** Откуда выезжает: целиком за левым краем кадра */
  fromX: -560,
} as const;

export const info = {
  left: 1352,
  right: 1920 - 80,
  top: 96,
} as const;

export const hTimeline = {
  phoneIn: 0,
  phoneInDuration: 30,
  cityIn: 12,
  cityInDuration: 34,
  zoom: 40,
  zoomDuration: 56,
  outline: 46,
  outlineDuration: 62,
  fill: 96,
  fillDuration: 26,
  title: 104,
  cards: 128,
  cardsStep: 8,
  review: 158,
  reviewDuration: 24,
  aiHook: 184,
  cta: 206,
  ctaDuration: 26,
  hold: 240,
} as const;

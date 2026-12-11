/**
 * Проекция «lon/lat → экран»: Web Mercator + fit в прямоугольник с отступами.
 * Считается на стороне Remotion (в данных полигон хранится в [lon, lat]).
 */
import type {LngLat} from './types';

const EARTH_RADIUS = 6378137;
const MAX_LAT = 85.05112878;

export const mercator = (point: LngLat): {x: number; y: number} => {
  const lon = point[0];
  const lat = Math.max(Math.min(point[1], MAX_LAT), -MAX_LAT);
  const x = (lon * Math.PI * EARTH_RADIUS) / 180;
  const y = Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360)) * EARTH_RADIUS;
  return {x, y};
};

export type Projector = {
  project: (point: LngLat) => [number, number];
  scale: number;
  bounds: {minX: number; maxX: number; minY: number; maxY: number};
  centerPx: [number, number];
};

export type FitBox = {
  width: number;
  height: number;
  paddingX: number;
  paddingY: number;
  paddingTop?: number;
  paddingBottom?: number;
  /** Отдельная зона под карту, если нужна (по умолчанию — весь кадр) */
  offsetX?: number;
  offsetY?: number;
};

/**
 * Строит проектор: полигон вписывается в box с учётом отступов.
 * paddingTop/paddingBottom нужны, чтобы карта не залезала под заголовок/CTA.
 */
export const createProjector = (polygon: LngLat[], box: FitBox): Projector => {
  const projected = polygon.map(mercator);
  const xs = projected.map((p) => p.x);
  const ys = projected.map((p) => p.y);
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  const minY = Math.min(...ys);
  const maxY = Math.max(...ys);

  const innerWidth = box.width - box.paddingX * 2;
  const innerHeight = box.height - box.paddingY * 2 - (box.paddingTop ?? 0) - (box.paddingBottom ?? 0);

  const spanX = Math.max(maxX - minX, 1);
  const spanY = Math.max(maxY - minY, 1);
  const scale = Math.min(innerWidth / spanX, innerHeight / spanY);

  const offsetX = box.offsetX ?? 0;
  const offsetY = (box.offsetY ?? 0) + (box.paddingTop ?? 0) + box.paddingY;
  const contentWidth = spanX * scale;
  const contentHeight = spanY * scale;
  const startX = (box.width - contentWidth) / 2 - minX * scale + offsetX;
  const startY = offsetY + Math.max(0, (innerHeight - contentHeight) / 2) - minY * scale;

  return {
    project: (point: LngLat): [number, number] => {
      const {x, y} = mercator(point);
      return [x * scale + startX, y * scale + startY];
    },
    scale,
    bounds: {minX, maxX, minY, maxY},
    centerPx: [
      ((minX + maxX) / 2) * scale + startX,
      ((minY + maxY) / 2) * scale + startY,
    ],
  };
};

/** Длина всех сегментов контура в пикселях (для анимации «рисования»). */
export const polylineLengths = (points: [number, number][]): number[] => {
  const lengths: number[] = [];
  for (let i = 1; i < points.length; i += 1) {
    const dx = points[i][0] - points[i - 1][0];
    const dy = points[i][1] - points[i - 1][1];
    lengths.push(Math.sqrt(dx * dx + dy * dy));
  }
  return lengths;
};

/**
 * Контур, «прорисованный» на долю progress (0..1): возвращает polyline
 * с частично отрисованным последним сегментом.
 */
export const partialPolyline = (
  points: [number, number][],
  progress: number,
): {polyline: [number, number][]; head: [number, number]} => {
  if (points.length === 0) {
    return {polyline: [], head: [0, 0]};
  }
  if (progress >= 1) {
    return {polyline: points, head: points[points.length - 1]};
  }
  const lengths = polylineLengths(points);
  const total = lengths.reduce((acc, value) => acc + value, 0);
  let remaining = total * Math.max(progress, 0);
  const result: [number, number][] = [points[0]];
  for (let i = 0; i < lengths.length; i += 1) {
    if (remaining >= lengths[i]) {
      result.push(points[i + 1]);
      remaining -= lengths[i];
    } else {
      const t = lengths[i] === 0 ? 0 : remaining / lengths[i];
      const [x0, y0] = points[i];
      const [x1, y1] = points[i + 1];
      const head: [number, number] = [x0 + (x1 - x0) * t, y0 + (y1 - y0) * t];
      result.push(head);
      return {polyline: result, head};
    }
  }
  return {polyline: result, head: result[result.length - 1]};
};

/** Точка «посередине» пути — для позиционирования подписи. */
export const midpointOf = (points: [number, number][]): [number, number] => {
  if (points.length === 0) {
    return [0, 0];
  }
  if (points.length === 1) {
    return points[0];
  }
  const half = points.length / 2;
  const index = Math.floor(half);
  const a = points[index];
  const b = points[Math.min(index + 1, points.length - 1)];
  return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
};

/** Преобразует массив колец GeoJSON в SVG path. */
export const ringToPath = (ring: [number, number][]): string =>
  ring.map((p, index) => `${index === 0 ? 'M' : 'L'}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(' ') +
  (ring.length > 0 ? ' Z' : '');

/* ------------------------------------------------------------------------- *
 * Камера на район: используется горизонтальным форматом.
 *
 * Мы держим на экране центр района и подбираем такой масштаб, при котором
 * контур занимает нужный процент окна. Это даёт «наезд камеры» между двумя
 * состояниями (city → district) без пересчёта проектора на каждом кадре.
 * ------------------------------------------------------------------------- */

export type CameraFrame = {
  /** точка экрана, в которую помещается центр района */
  cx: number;
  cy: number;
  /** центр района в пикселях Меркатора */
  centerX: number;
  centerY: number;
  /** сколько пикселей окна приходится на единицу Web Mercator */
  scale: number;
};

/** Центр района в пикселях Меркатора. */
export const districtCenterMercator = (polygon: LngLat[]): {x: number; y: number} => {
  const points = polygon.map(mercator);
  const xs = points.map((p) => p.x);
  const ys = points.map((p) => p.y);
  return {
    x: (Math.min(...xs) + Math.max(...xs)) / 2,
    y: (Math.min(...ys) + Math.max(...ys)) / 2,
  };
};

/** Габариты района в пикселях Меркатора. */
export const districtSpanMercator = (polygon: LngLat[]): {width: number; height: number} => {
  const points = polygon.map(mercator);
  const xs = points.map((p) => p.x);
  const ys = points.map((p) => p.y);
  return {
    width: Math.max(...xs) - Math.min(...xs),
    height: Math.max(...ys) - Math.min(...ys),
  };
};

/**
 * Масштаб, при котором район занимает `fill` долю окна (по большей стороне).
 */
export const scaleToFit = (
  polygon: LngLat[],
  viewport: {width: number; height: number},
  fill: number,
): number => {
  const span = districtSpanMercator(polygon);
  const usableWidth = viewport.width * fill;
  const usableHeight = viewport.height * fill;
  return Math.min(usableWidth / Math.max(span.width, 1), usableHeight / Math.max(span.height, 1));
};

/**
 * Проекция «камера»: пиксели Меркатора → координаты окна телефона.
 * Позволяет плавно интерполировать масштаб и центр между кадрами.
 */
export const cameraProjector = (camera: CameraFrame): ((point: LngLat) => [number, number]) => {
  return (point: LngLat): [number, number] => {
    const {x, y} = mercator(point);
    return [camera.cx + (x - camera.centerX) * camera.scale, camera.cy + (y - camera.centerY) * camera.scale];
  };
};

/** Камера с «промежуточным» положением между двумя состояниями — для наезда. */
export const lerpCamera = (from: CameraFrame, to: CameraFrame, t: number): CameraFrame => ({
  cx: from.cx + (to.cx - from.cx) * t,
  cy: from.cy + (to.cy - from.cy) * t,
  centerX: from.centerX + (to.centerX - from.centerX) * t,
  centerY: from.centerY + (to.centerY - from.centerY) * t,
  // экспоненциальная интерполяция масштаба: зум воспринимается равномерно
  scale: from.scale * Math.pow(to.scale / from.scale, t),
});

/** Камера, смотрящая на центр района с заданным масштабом. */
export const makeCamera = (
  polygon: LngLat[],
  viewport: {width: number; height: number},
  scale: number,
): CameraFrame => {
  const center = districtCenterMercator(polygon);
  return {
    cx: viewport.width / 2,
    cy: viewport.height / 2,
    scale,
    centerX: center.x,
    centerY: center.y,
  };
};

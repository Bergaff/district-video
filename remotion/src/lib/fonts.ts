/**
 * Регистрация шрифтов через FontFace API (без CSS-файлов и сети).
 * Шрифты лежат в src/assets/fonts.ts в base64 — это делает рендер
 * детерминированным и офлайн-надёжным (CI/Windows/Docker).
 */
import {UnboundedWoff2Cyr, UnboundedWoff2Lat, Manrope400Woff2Cyr, Manrope400Woff2Lat, Manrope600Woff2Cyr, Manrope600Woff2Lat, Manrope800Woff2Cyr, Manrope800Woff2Lat} from '../assets/fonts';

const FACES: Array<{family: string; weight: string; source: string}> = [
  {family: 'Unbounded', weight: '700', source: UnboundedWoff2Cyr},
  {family: 'Unbounded', weight: '700', source: UnboundedWoff2Lat},
  {family: 'Manrope', weight: '400', source: Manrope400Woff2Cyr},
  {family: 'Manrope', weight: '400', source: Manrope400Woff2Lat},
  {family: 'Manrope', weight: '600', source: Manrope600Woff2Cyr},
  {family: 'Manrope', weight: '600', source: Manrope600Woff2Lat},
  {family: 'Manrope', weight: '800', source: Manrope800Woff2Cyr},
  {family: 'Manrope', weight: '800', source: Manrope800Woff2Lat},
];

let started = false;

export const loadFonts = (): Promise<void> => {
  if (started) {
    return Promise.resolve();
  }
  started = true;
  if (typeof document === 'undefined' || !('fonts' in document)) {
    return Promise.resolve();
  }
  const jobs = FACES.map(async (face) => {
    try {
      const fontFace = new FontFace(face.family, `url(${face.source}) format('woff2')`, {
        weight: face.weight,
        style: 'normal',
        display: 'block',
      });
      await fontFace.load();
      (document.fonts as unknown as {add: (face: FontFace) => void}).add(fontFace);
    } catch (error) {
      // Не падаем: рендер продолжит с system-ui
      console.warn('font load failed', face.family, face.weight, error);
    }
  });
  return Promise.all(jobs).then(() => undefined);
};

/** Ожидание полной загрузки document.fonts (некоторые браузеры отдают лениво). */
export const waitForFonts = async (): Promise<void> => {
  await loadFonts();
  if (typeof document !== 'undefined' && 'fonts' in document) {
    try {
      await document.fonts.ready;
    } catch {
      // ignore
    }
  }
};

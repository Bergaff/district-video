import {interpolate, spring} from 'remotion';

/** Плавная «камера»: промежуточные ключи дают ease-in-out без резких стопов. */
export const ease = (frame: number, from: number, to: number, output: [number, number] = [0, 1]): number => {
  return interpolate(frame, [from, to], output, {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: (t: number) => (t < 0.5 ? 2 * t * t : -1 + (4 - 2 * t) * t),
  });
};

export const springIn = (frame: number, fps: number, delay = 0, config?: {damping?: number; stiffness?: number; mass?: number}) =>
  spring({
    frame: frame - delay,
    fps,
    config: {damping: 18, stiffness: 120, mass: 0.9, ...config},
  });

export const withAlpha = (hex: string, alpha: number): string => {
  const clean = hex.replace('#', '');
  const bigint = parseInt(clean.length === 3 ? clean.split('').map((c) => c + c).join('') : clean, 16);
  const r = (bigint >> 16) & 255;
  const g = (bigint >> 8) & 255;
  const b = bigint & 255;
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
};

/** Детерминированный псевдослучайный (для звёзд/точек — рендер должен повторяться). */
export const seededRandom = (seed: number): (() => number) => {
  let state = seed % 2147483647;
  if (state <= 0) {
    state += 2147483646;
  }
  return () => {
    state = (state * 16807) % 2147483647;
    return (state - 1) / 2147483646;
  };
};

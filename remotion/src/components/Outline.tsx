import React from 'react';
import {interpolate, useCurrentFrame} from 'remotion';
import type {LngLat} from '../lib/types';
import {createProjector, partialPolyline, ringToPath} from '../lib/projection';

/**
 * Проекция панели: фитим по контуру района (с отступами), а граница Москвы
 * рисуется в той же проекции и обрезается по панели — даёт контекст города,
 * не «сжимая» район до точки.
 */
export const fitDistrict = (
  polygon: LngLat[],
  viewport: {width: number; height: number},
  padding: number,
) => {
  return createProjector(polygon, {
    width: viewport.width,
    height: viewport.height,
    paddingX: padding,
    paddingY: padding,
  });
};

/** Контур района: рисуется «по точкам» + подсветка/заливка после. */
export const DistrictShape: React.FC<{
  polygon: LngLat[];
  project: (p: LngLat) => [number, number];
  outlineStart: number;
  outlineDuration: number;
  fillStart: number;
  fillDuration: number;
}> = ({polygon, project, outlineStart, outlineDuration, fillStart, fillDuration}) => {
  const frame = useCurrentFrame();
  const projected = polygon.map(project);
  const progress = interpolate(frame, [outlineStart, outlineStart + outlineDuration], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const fill = interpolate(frame, [fillStart, fillStart + fillDuration], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const {polyline: partial, head} = partialPolyline(projected, progress);
  const fullPath = ringToPath([...projected, projected[0]]);

  return (
    <g>
      <defs>
        <linearGradient id="districtFill" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="rgba(110,198,255,0.34)" />
          <stop offset="60%" stopColor="rgba(168,150,255,0.28)" />
          <stop offset="100%" stopColor="rgba(184,255,74,0.22)" />
        </linearGradient>
        <linearGradient id="districtStroke" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#E6FFB2" />
          <stop offset="55%" stopColor="#B8FF4A" />
          <stop offset="100%" stopColor="#6EC6FF" />
        </linearGradient>
        <filter id="outlineGlow" x="-40%" y="-40%" width="180%" height="180%">
          <feGaussianBlur stdDeviation="8" result="blur" />
          <feMerge>
            <feMergeNode in="blur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
      </defs>

      <path d={fullPath} fill="url(#districtFill)" opacity={fill * 0.95} />
      <path d={fullPath} fill="none" stroke="rgba(184,255,74,0.55)" strokeWidth={14} opacity={fill * 0.35} filter="url(#outlineGlow)" />

      {partial.length > 1 ? (
        <polyline
          points={partial.map((p) => `${p[0]},${p[1]}`).join(' ')}
          fill="none"
          stroke="url(#districtStroke)"
          strokeWidth={7}
          strokeLinecap="round"
          strokeLinejoin="round"
          filter="url(#outlineGlow)"
        />
      ) : null}

      {progress > 0 && progress < 1 ? (
        <>
          <circle cx={head[0]} cy={head[1]} r={20} fill="rgba(184,255,74,0.22)" />
          <circle cx={head[0]} cy={head[1]} r={8} fill="#F5FFE0" />
        </>
      ) : null}


    </g>
  );
};

/** Упрощённая граница Москвы — ориентир на фоне карты. */
export const MoscowOutline: React.FC<{
  rings: LngLat[][];
  project: (p: LngLat) => [number, number];
  start: number;
  duration: number;
}> = ({rings, project, start, duration}) => {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [start, start + duration], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  if (opacity <= 0) {
    return null;
  }
  return (
    <g opacity={opacity * 0.55}>
      {rings.map((ring, index) => (
        <path
          key={index}
          d={ringToPath([...ring.map(project), project(ring[0])])}
          fill="none"
          stroke="rgba(210,222,255,0.34)"
          strokeWidth={2}
          strokeDasharray="6 6"
        />
      ))}
    </g>
  );
};


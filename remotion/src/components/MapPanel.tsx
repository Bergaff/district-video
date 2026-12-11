import React from 'react';
import {interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import boundary from '../assets/moscowBoundary.json';
import {springIn, withAlpha} from '../lib/anim';
import {palette, timeline} from '../lib/theme';
import type {Category, LngLat} from '../lib/types';
import {createProjector} from '../lib/projection';
import {DistrictShape, MoscowOutline} from './Outline';

type MapPanelProps = {
  polygon: LngLat[];
  categories: Category[];
  center?: number[];
};

const MOSCOW_RINGS = (boundary as {rings: LngLat[][]}).rings;

/**
 * «Вылет карты»: панель появляется из перспективы (scale + rotateX + blur),
 * затем рисуется граница Москвы, контур района, заливка, точки категорий.
 */
export const MapPanel: React.FC<MapPanelProps> = ({polygon, categories, center}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  const appear = springIn(frame, fps, timeline.mapIn, {damping: 22, stiffness: 90});
  const scale = interpolate(appear, [0, 1], [0.72, 1]);
  const opacity = interpolate(frame, [timeline.mapIn, timeline.mapIn + 16], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const rotateX = interpolate(appear, [0, 1], [26, 0]);
  const blur = interpolate(appear, [0, 1], [10, 0]);
  // Карта висит ниже, пока рисуется контур, и поднимается, когда выезжают карточки.
  const panelTravel = interpolate(frame, [timeline.cards - 8, timeline.cards + 20], [178, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: (t: number) => (t < 0.5 ? 2 * t * t : -1 + (4 - 2 * t) * t),
  });

  const width = 944;
  const height = 700;
  const projector = createProjector(polygon, {
    width,
    height,
    paddingX: 96,
    paddingY: 72,
  });
  const project = projector.project;

  // Точки категорий: ставим детерминированно внутри bbox района
  const xs = polygon.map((p) => project(p)[0]);
  const ys = polygon.map((p) => project(p)[1]);
  const box = {x: Math.min(...xs), y: Math.min(...ys), w: Math.max(...xs) - Math.min(...xs), h: Math.max(...ys) - Math.min(...ys)};
  const dotPositions = categories.map((_, index) => {
    const angle = (index / Math.max(categories.length, 1)) * Math.PI * 2 + 0.6;
    return {
      x: box.x + box.w * (0.5 + 0.28 * Math.cos(angle)),
      y: box.y + box.h * (0.5 + 0.28 * Math.sin(angle)),
    };
  });
  const dotsOpacity = interpolate(frame, [timeline.fill + 6, timeline.fill + 30], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  const centerPoint = center ? project([center[0], center[1]]) : null;

  return (
    <div
      style={{
        position: 'absolute',
        left: (1080 - width) / 2,
        top: 370,
        width,
        height,
        opacity,
        transform: `translateY(${panelTravel}px) perspective(1400px) rotateX(${rotateX}deg) scale(${scale})`,
        filter: `blur(${blur}px)`,
        borderRadius: 44,
        background: `linear-gradient(160deg, ${withAlpha('#141C34', 0.96)} 0%, ${withAlpha('#0B1122', 0.96)} 100%)`,
        border: `2px solid ${palette.stroke}`,
        boxShadow: '0 40px 120px rgba(0,0,0,0.55), inset 0 1px 0 rgba(255,255,255,0.06)',
        overflow: 'hidden',
      }}
    >
      <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} style={{display: 'block'}}>
        <defs>
          <pattern id="dots" width="42" height="42" patternUnits="userSpaceOnUse">
            <circle cx="2" cy="2" r="1.4" fill="rgba(255,255,255,0.08)" />
          </pattern>
          <clipPath id="panelClip">
            <rect width={width} height={height} rx={44} />
          </clipPath>
          <radialGradient id="panelGlow" cx="50%" cy="35%" r="70%">
            <stop offset="0%" stopColor="rgba(110,198,255,0.12)" />
            <stop offset="100%" stopColor="rgba(110,198,255,0)" />
          </radialGradient>
        </defs>
        <rect width={width} height={height} fill="url(#dots)" />
        <rect width={width} height={height} fill="url(#panelGlow)" />

        <g clipPath="url(#panelClip)">
          <MoscowOutline rings={MOSCOW_RINGS} project={project} start={timeline.mapIn + 6} duration={30} />
        </g>

        <DistrictShape
          polygon={polygon}
          project={project}
          outlineStart={timeline.outline}
          outlineDuration={timeline.outlineDuration}
          fillStart={timeline.fill}
          fillDuration={timeline.fillDuration}
        />

        {centerPoint ? (
          <>
            <circle cx={centerPoint[0]} cy={centerPoint[1]} r={5} fill="#F5F7FF" opacity={dotsOpacity} />
          </>
        ) : null}

        {dotPositions.map((dot, index) => (
          <g key={index} opacity={dotsOpacity * 0.9}>
            <circle cx={dot.x} cy={dot.y} r={4} fill={palette.lime} />
            <circle cx={dot.x} cy={dot.y} r={12} fill="rgba(184,255,74,0.16)" />
          </g>
        ))}
      </svg>

      <div
        style={{
          position: 'absolute',
          left: 0,
          right: 0,
          bottom: 0,
          height: 240,
          background: 'linear-gradient(180deg, rgba(9,13,26,0) 0%, rgba(9,13,26,0.86) 58%, rgba(9,13,26,0.96) 100%)',
          pointerEvents: 'none',
        }}
      />
      <div
        style={{
          position: 'absolute',
          left: 28,
          bottom: 22,
          display: 'flex',
          alignItems: 'center',
          gap: 12,
          fontFamily: 'Manrope, system-ui, sans-serif',
          fontSize: 24,
          fontWeight: 700,
          color: palette.inkMuted,
          letterSpacing: 2,
        }}
      >
        <span style={{width: 12, height: 12, borderRadius: 4, background: palette.lime, display: 'inline-block'}} />
        OSM · ГРАНИЦЫ РАЙОНА
      </div>
    </div>
  );
};

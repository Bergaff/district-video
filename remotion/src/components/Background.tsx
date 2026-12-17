import React from 'react';
import {AbsoluteFill, useCurrentFrame} from 'remotion';
import {ease} from '../lib/anim';
import {palette, timeline} from '../lib/theme';
import type {DistrictProps} from '../lib/types';

/** Точечная сетка «карты» на фоне. */
const GridDots: React.FC = () => {
  const dots: React.ReactNode[] = [];
  const step = 60;
  for (let x = 30; x < 1080; x += step) {
    for (let y = 30; y < 1920; y += step) {
      dots.push(
        <circle key={`${x}-${y}`} cx={x} cy={y} r={1.6} fill="rgba(255,255,255,0.055)" />,
      );
    }
  }
  return (
    <svg width={1080} height={1920} style={{position: 'absolute', inset: 0}}>
      {dots}
    </svg>
  );
};

const Glow: React.FC<{x: number; y: number; radius: number; color: string; opacity: number}> = ({
  x,
  y,
  radius,
  color,
  opacity,
}) => (
  <div
    style={{
      position: 'absolute',
      left: x - radius,
      top: y - radius,
      width: radius * 2,
      height: radius * 2,
      borderRadius: '50%',
      background: `radial-gradient(circle, ${color} 0%, rgba(0,0,0,0) 70%)`,
      opacity,
      filter: 'blur(6px)',
    }}
  />
);

export const Background: React.FC = () => {
  const frame = useCurrentFrame();
  const drift = ease(frame, 0, 240, [0, 60]);
  return (
    <AbsoluteFill style={{backgroundColor: palette.night, overflow: 'hidden'}}>
      <div
        style={{
          position: 'absolute',
          inset: -200,
          background: `radial-gradient(1200px 900px at 20% ${10 + drift / 6}%, #16224A 0%, rgba(7,11,22,0) 60%),
             radial-gradient(900px 700px at 85% ${80 - drift / 8}%, #1B1640 0%, rgba(7,11,22,0) 65%)`,
        }}
      />
      <GridDots />
      <Glow x={880} y={260} radius={420} color="rgba(110,198,255,0.20)" opacity={0.45} />
      <Glow x={140} y={1480} radius={480} color="rgba(168,150,255,0.16)" opacity={0.4} />
      <Glow x={520} y={980} radius={360} color="rgba(184,255,74,0.06)" opacity={0.5} />
    </AbsoluteFill>
  );
};

/** Заголовок: район / округ, появляется в начале. */
export const Header: React.FC<{district: DistrictProps['district']}> = ({district}) => {
  const frame = useCurrentFrame();
  const opacity = ease(frame, timeline.header, timeline.header + 16);
  const translateY = ease(frame, timeline.header, timeline.header + 18, [26, 0]);
  const badgeOpacity = ease(frame, timeline.header + 6, timeline.header + 24);

  return (
    <div
      style={{
        position: 'absolute',
        left: 72,
        right: 72,
        top: 108,
        opacity,
        transform: `translateY(${translateY}px)`,
        fontFamily: 'Manrope, system-ui, sans-serif',
      }}
    >
      <div style={{display: 'flex', alignItems: 'center', gap: 18, marginBottom: 18}}>
        <div style={{width: 54, height: 54, borderRadius: 16, background: palette.lime, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
          <svg width={30} height={30} viewBox="0 0 24 24" fill="none">
            <path d="M12 2C8.1 2 5 5.1 5 9c0 5.2 7 13 7 13s7-7.8 7-13c0-3.9-3.1-7-7-7Z" fill="#0B1222" />
            <circle cx="12" cy="9" r="2.6" fill={palette.lime} />
          </svg>
        </div>
        <div style={{fontSize: 30, letterSpacing: 6, textTransform: 'uppercase', color: palette.inkMuted, fontWeight: 700}}>
          City Portrait
        </div>
      </div>
      <div
        style={{
          fontFamily: 'Unbounded, system-ui, sans-serif',
          fontSize: Math.min(112, 1150 / district.name.length),
          lineHeight: 1.02,
          fontWeight: 700,
          color: palette.ink,
          letterSpacing: -1,
        }}
      >
        {district.name}
      </div>
      <div style={{marginTop: 16, fontSize: 36, color: palette.inkMuted, fontWeight: 600, opacity: badgeOpacity}}>
        {district.okrug ? `${district.okrug} District` : 'Moscow'}
        {district.areaKm2 ? ` · ${district.areaKm2.toFixed(1)} km²` : ''}
      </div>
    </div>
  );
};


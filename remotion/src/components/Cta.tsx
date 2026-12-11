import React from 'react';
import {interpolate, useCurrentFrame} from 'remotion';
import {springIn, withAlpha} from '../lib/anim';
import {palette, timeline} from '../lib/theme';
import type {DistrictProps} from '../lib/types';

/** CTA-плашка внизу: заголовок, подпись и «кнопка». */
export const Cta: React.FC<{cta: DistrictProps['cta']; start?: number}> = ({cta, start = timeline.cta}) => {
  const frame = useCurrentFrame();
  const progress = springIn(frame, 30, start, {damping: 20, stiffness: 120});
  const translateY = interpolate(progress, [0, 1], [80, 0]);
  const opacity = interpolate(progress, [0, 0.5], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const pulse = 1 + Math.sin((frame - start) / 7) * 0.012;

  const title = cta?.title ?? 'Смотреть район на карте';
  const subtitle = cta?.subtitle ?? 'Отзывы, инфраструктура и цены — в одном месте';
  const button = cta?.button ?? 'Открыть карту';

  return (
    <div
      style={{
        position: 'absolute',
        left: 72,
        right: 72,
        bottom: 56,
        opacity,
        transform: `translateY(${translateY}px)`,
        fontFamily: 'Manrope, system-ui, sans-serif',
      }}
    >
      <div
        style={{
          borderRadius: 36,
          padding: '20px 26px',
          background: `linear-gradient(150deg, ${withAlpha('#1B2342', 0.96)}, ${withAlpha('#0E1526', 0.96)})`,
          border: '2px solid rgba(184,255,74,0.24)',
          boxShadow: '0 30px 80px rgba(0,0,0,0.5)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 20,
        }}
      >
        <div style={{display: 'flex', flexDirection: 'column', gap: 6, maxWidth: 600}}>
          <div style={{fontFamily: 'Unbounded, system-ui, sans-serif', fontSize: 30, fontWeight: 700, color: palette.ink, lineHeight: 1.15}}>
            {title}
          </div>
          <div style={{fontSize: 23, color: palette.inkMuted, fontWeight: 600}}>{subtitle}</div>
        </div>
        <div
          style={{
            transform: `scale(${pulse})`,
            padding: '18px 24px',
            borderRadius: 24,
            background: palette.lime,
            color: '#0B1222',
            fontSize: 25,
            fontWeight: 800,
            whiteSpace: 'nowrap',
            boxShadow: '0 14px 34px rgba(184,255,74,0.35)',
          }}
        >
          {button}
        </div>
      </div>
    </div>
  );
};

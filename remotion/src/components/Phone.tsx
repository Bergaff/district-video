import React from 'react';
import {interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {springIn, withAlpha} from '../lib/anim';
import {hTimeline, phone} from '../lib/horizontal';
import {palette} from '../lib/theme';
import type {LngLat} from '../lib/types';
import {PhoneMap} from './PhoneMap';

type PhoneProps = {
  polygon: LngLat[];
  center?: number[];
};

/**
 * Телефон: выезжает из-за левого края, тормозит по центру и мягко «дышит»
 * перспективой. Внутри — карта (PhoneMap), вырез сверху и кнопка снизу.
 */
export const Phone: React.FC<PhoneProps> = ({polygon, center}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  // Въезд: пружина от левого края к центру
  // Две фазы: вылет из-за края и мягкое торможение в центральной зоне.
  const drive = springIn(frame, fps, hTimeline.phoneIn, {damping: 19, stiffness: 52, mass: 1.25});
  // phone.x — левый край корпуса в свободной зоне; fromX — за кадром слева
  const left = interpolate(drive, [0, 1], [phone.fromX, phone.x]);
  const tilt = interpolate(drive, [0, 1], [-9, 0]);
  const scale = interpolate(drive, [0, 1], [0.9, 1]);

  // Лёгкое «дыхание» перспективы после остановки — оживляет кадр
  const breathe = Math.sin(frame / 34) * 1.1;
  const rotateY = tilt + breathe;
  const rotateX = Math.sin(frame / 46) * 0.8;

  return (
    <div
      style={{
        position: 'absolute',
        left,
        top: phone.y - phone.height / 2,
        width: phone.width,
        height: phone.height,
        transform: `perspective(1800px) rotateY(${rotateY}deg) rotateX(${rotateX}deg) scale(${scale})`,
        transformOrigin: 'center center',
        willChange: 'transform',
      }}
    >
      {/* Тень под телефоном */}
      <div
        style={{
          position: 'absolute',
          left: 26,
          right: 26,
          bottom: -46,
          height: 70,
          borderRadius: '50%',
          background: 'radial-gradient(ellipse at center, rgba(0,0,0,0.62) 0%, rgba(0,0,0,0) 72%)',
          filter: 'blur(12px)',
        }}
      />

      {/* Корпус */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          borderRadius: phone.radius,
          background: 'linear-gradient(155deg, #39405A 0%, #171C2C 38%, #0C1120 72%, #262E45 100%)',
          boxShadow: [
            '0 60px 140px rgba(0,0,0,0.72)',
            '0 0 0 2px rgba(255,255,255,0.10)',
            'inset 0 1px 0 rgba(255,255,255,0.22)',
            'inset 0 -2px 6px rgba(0,0,0,0.55)',
          ].join(', '),
          overflow: 'hidden',
        }}
      >
        {/* Экран */}
        <div
          style={{
            position: 'absolute',
            left: phone.bezel,
            top: phone.bezel,
            width: phone.width - phone.bezel * 2,
            height: phone.height - phone.bezel * 2,
            borderRadius: phone.radius - phone.bezel,
            background: palette.night,
            overflow: 'hidden',
          }}
        >
          <PhoneMap polygon={polygon} center={center} />

          {/* Вырез камеры */}
          <div
            style={{
              position: 'absolute',
              top: 10,
              left: '50%',
              marginLeft: -44,
              width: 88,
              height: 26,
              borderRadius: 14,
              background: '#05070E',
              border: `1px solid ${withAlpha('#FFFFFF', 0.08)}`,
            }}
          />

          {/* Затемнение под нижнюю подпись карты */}
          <div
            style={{
              position: 'absolute',
              left: 0,
              right: 0,
              bottom: 0,
              height: 110,
              background: 'linear-gradient(180deg, rgba(7,11,22,0) 0%, rgba(7,11,22,0.85) 72%)',
              pointerEvents: 'none',
            }}
          />
        </div>

        {/* Блик по стеклу */}
        <div
          style={{
            position: 'absolute',
            inset: 0,
            borderRadius: phone.radius,
            background:
              'linear-gradient(122deg, rgba(255,255,255,0.16) 0%, rgba(255,255,255,0.04) 26%, rgba(255,255,255,0) 46%)',
            pointerEvents: 'none',
          }}
        />

        {/* Боковая кнопка */}
        <div
          style={{
            position: 'absolute',
            right: -3,
            top: 210,
            width: 4,
            height: 96,
            borderRadius: 3,
            background: 'linear-gradient(180deg, #4A5470, #242B3D)',
          }}
        />
      </div>
    </div>
  );
};

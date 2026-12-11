import React from 'react';
import {interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import boundary from '../assets/moscowBoundary.json';
import {ease, springIn, withAlpha} from '../lib/anim';
import {hTimeline, phone} from '../lib/horizontal';
import {
  cameraProjector,
  districtCenterMercator,
  lerpCamera,
  makeCamera,
  mercator,
  ringToPath,
  scaleToFit,
} from '../lib/projection';
import type {LngLat} from '../lib/types';
import {DistrictShape} from './Outline';

const MOSCOW_RINGS = (boundary as {rings: LngLat[][]}).rings;

type PhoneMapProps = {
  polygon: LngLat[];
  center?: number[];
};

/**
 * Карта внутри телефона.
 *
 * Два состояния камеры:
 *  city     — вся Москва в окне телефона (старт, «карта города»);
 *  district — район крупно, по центру.
 * Между ними плавный наезд; контур района обводится уже после начала зума,
 * когда район стал читаемым.
 */
export const PhoneMap: React.FC<PhoneMapProps> = ({polygon}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  const innerWidth = phone.width - phone.bezel * 2;
  const innerHeight = phone.height - phone.bezel * 2;
  const viewport = {width: innerWidth, height: innerHeight};

  // --- камера -------------------------------------------------------------
  const polyCenter = districtCenterMercator(polygon);

  // «Город»: вписываем всю границу Москвы, центр — центр рамки Москвы.
  const cityHub = {x: 0, y: 0};
  const cityPoints = MOSCOW_RINGS.flat().map(mercator);
  const cityXs = cityPoints.map((p) => p.x);
  const cityYs = cityPoints.map((p) => p.y);
  const cityCenter = {
    x: (Math.min(...cityXs) + Math.max(...cityXs)) / 2,
    y: (Math.min(...cityYs) + Math.max(...cityYs)) / 2,
  };
  const citySpanX = Math.max(...cityXs) - Math.min(...cityXs);
  const citySpanY = Math.max(...cityYs) - Math.min(...cityYs);
  const cityScale = Math.min(viewport.width / citySpanX, viewport.height / citySpanY) * 0.92;
  cityHub.x = cityCenter.x;
  cityHub.y = cityCenter.y;

  const cityCamera = {
    cx: viewport.width / 2,
    cy: viewport.height / 2,
    centerX: cityCenter.x,
    centerY: cityCenter.y,
    scale: cityScale,
  };

  // «Район»: контур занимает 62% окна.
  const districtScale = scaleToFit(polygon, viewport, 0.62);
  const districtCamera = makeCamera(polygon, viewport, districtScale);

  const zoom = ease(frame, hTimeline.zoom, hTimeline.zoom + hTimeline.zoomDuration);
  // первая половина наезда — плавный «разгон», вторая — мягкое торможение
  const zoomEased = zoom;
  const camera = lerpCamera(cityCamera, districtCamera, zoomEased);
  const project = cameraProjector(camera);

  // В момент наезда контур района «прицел»: пульсирующая точка в городе
  const appear = springIn(frame, fps, hTimeline.cityIn, {damping: 20, stiffness: 90});
  const mapOpacity = interpolate(frame, [hTimeline.cityIn, hTimeline.cityIn + 18], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  // Точка-маркер района, пока камера далеко
  const districtDot = project([polyCenter.x, polyCenter.y]);
  const dotOpacity =
    interpolate(frame, [hTimeline.cityIn + 6, hTimeline.cityIn + 24], [0, 1], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    }) *
    interpolate(frame, [hTimeline.zoom + 18, hTimeline.zoom + 40], [1, 0], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    });
  const pulse = 1 + Math.sin(frame / 8) * 0.18;

  return (
    <svg
      width={innerWidth}
      height={innerHeight}
      viewBox={`0 0 ${innerWidth} ${innerHeight}`}
      style={{position: 'absolute', left: phone.bezel, top: phone.bezel, opacity: mapOpacity * appear}}
    >
      <defs>
        <pattern id="phoneDots" width="26" height="26" patternUnits="userSpaceOnUse">
          <circle cx="1.5" cy="1.5" r="1.1" fill="rgba(255,255,255,0.10)" />
        </pattern>
        <radialGradient id="phoneGlow" cx="50%" cy="35%" r="72%">
          <stop offset="0%" stopColor="rgba(110,198,255,0.16)" />
          <stop offset="100%" stopColor="rgba(110,198,255,0)" />
        </radialGradient>
        <clipPath id="phoneClip">
          <rect width={innerWidth} height={innerHeight} rx={phone.radius - phone.bezel} />
        </clipPath>
      </defs>

      <g clipPath="url(#phoneClip)">
        <rect width={innerWidth} height={innerHeight} fill="#0A1020" />
        <rect width={innerWidth} height={innerHeight} fill="url(#phoneDots)" />
        <rect width={innerWidth} height={innerHeight} fill="url(#phoneGlow)" />

        {/* Граница Москвы — «карта города», по которой едет камера */}
        <g opacity={0.85}>
          {MOSCOW_RINGS.map((ring, index) => (
            <path
              key={index}
              d={ringToPath([...ring.map(project), project(ring[0])])}
              fill={index === 0 ? 'rgba(110,198,255,0.05)' : 'none'}
              stroke="rgba(200,214,255,0.40)"
              strokeWidth={1.6}
              strokeDasharray={zoom > 0.35 ? '0' : '5 5'}
            />
          ))}
        </g>

        {/* Контур района */}
        <DistrictShape
          polygon={polygon}
          project={project}
          outlineStart={hTimeline.outline}
          outlineDuration={hTimeline.outlineDuration}
          fillStart={hTimeline.fill}
          fillDuration={hTimeline.fillDuration}
        />

        {/* Маркер района, пока камера в «городском» режиме */}
        {dotOpacity > 0.01 ? (
          <g opacity={dotOpacity}>
            <circle cx={districtDot[0]} cy={districtDot[1]} r={16 * pulse} fill="rgba(184,255,74,0.22)" />
            <circle cx={districtDot[0]} cy={districtDot[1]} r={6} fill="#B8FF4A" />
          </g>
        ) : null}
      </g>

      {/* Верхняя «строка состояния» телефона */}
      <text x={18} y={26} fill="rgba(233,238,255,0.55)" fontSize={13} fontFamily="Manrope, sans-serif" fontWeight={700}>
        МОСКВА
      </text>
      <text x={innerWidth - 18} y={26} textAnchor="end" fill="rgba(233,238,255,0.45)" fontSize={13} fontFamily="Manrope, sans-serif">
        OSM
      </text>

      {/* Нижняя подпись внутри карты */}
      <rect
        x={16}
        y={innerHeight - 96}
        width={innerWidth - 32}
        height={28}
        rx={14}
        fill={withAlpha('#0B1222', 0.72)}
      />
      <text
        x={innerWidth / 2}
        y={innerHeight - 77}
        textAnchor="middle"
        fill="rgba(233,238,255,0.72)"
        fontSize={12}
        letterSpacing={1.6}
        fontFamily="Manrope, sans-serif"
        fontWeight={700}
      >
        ГРАНИЦЫ РАЙОНА · OSM
      </text>
    </svg>
  );
};

import {englishAd} from './lib/english';
import React, {useEffect, useState} from 'react';
import {AbsoluteFill, cancelRender, continueRender, delayRender, interpolate, useCurrentFrame} from 'remotion';
import {Background} from './components/Background';
import {InfoColumn} from './components/InfoColumn';
import {Phone} from './components/Phone';
import {waitForFonts} from './lib/fonts';
import {horiz, hTimeline} from './lib/horizontal';
import {palette} from './lib/theme';
import type {DistrictProps} from './lib/types';

/**
 * DistrictPhone — горизонтальный формат 1920×1080, 300 кадров (10 с).
 *
 * Телефон выезжает из-за левого края в центр, внутри — карта Москвы,
 * камера наезжает на район и обводит его контур. Справа остаётся
 * свободная колонка под название, категории, отзыв и CTA.
 */
export const DistrictPhone: React.FC<DistrictProps> = (props) => {
  const frame = useCurrentFrame();
  const {district, categories, review, reviewAuthor, aiHook, cta} = englishAd(props);

  const [handle] = useState(() => delayRender('Загрузка шрифтов DistrictPhone'));
  const [fontsReady, setFontsReady] = useState(false);
  useEffect(() => {
    waitForFonts()
      .then(() => {
        setFontsReady(true);
        continueRender(handle);
      })
      .catch((error) => cancelRender(error));
  }, [handle]);

  if (!district || !Array.isArray(district.polygon) || district.polygon.length < 4) {
    return (
      <AbsoluteFill style={{backgroundColor: palette.night, color: palette.ink, fontFamily: 'Manrope, sans-serif', padding: 80}}>
        <h1 style={{fontSize: 64}}>District boundary unavailable</h1>
        <p style={{fontSize: 32, opacity: 0.7}}>Missing polygon for {district?.id ?? 'unknown'}.</p>
      </AbsoluteFill>
    );
  }

  if (!fontsReady) {
    return <AbsoluteFill style={{backgroundColor: palette.night}} />;
  }

  const fadeOut = interpolate(frame, [hTimeline.hold + 30, horiz.durationInFrames], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  return (
    <AbsoluteFill style={{backgroundColor: palette.night}}>
      <Background />

      {/* Лёгкое затемнение левой части — телефон читается как объект в свете */}
      <AbsoluteFill
        style={{
          background:
            'radial-gradient(760px 700px at 42% 50%, rgba(184,255,74,0.07) 0%, rgba(7,11,22,0) 68%)',
          pointerEvents: 'none',
        }}
      />

      <Phone polygon={district.polygon} center={district.center} />
      <InfoColumn
        district={district}
        categories={categories}
        review={review}
        reviewAuthor={reviewAuthor}
        aiHook={aiHook}
        cta={cta}
      />

      {/* Подпись-футер, мелкая, в левом нижнем углу */}
      <div
        style={{
          position: 'absolute',
          left: 64,
          bottom: 34,
          fontFamily: 'Manrope, system-ui, sans-serif',
          fontSize: 15,
          letterSpacing: 3,
          textTransform: 'uppercase',
          color: 'rgba(233,238,255,0.34)',
          fontWeight: 800,
        }}
      >
        City Portrait
      </div>

      <AbsoluteFill style={{backgroundColor: '#000', opacity: fadeOut * 0.75, pointerEvents: 'none'}} />
    </AbsoluteFill>
  );
};

import React, {useEffect, useState} from 'react';
import {AbsoluteFill, cancelRender, continueRender, delayRender, interpolate, useCurrentFrame} from 'remotion';
import {AiHookLine, ReviewBubble} from './components/ReviewBubble';
import {Background, Header} from './components/Background';
import {CategoryCards} from './components/CategoryCard';
import {Cta} from './components/Cta';
import {MapPanel} from './components/MapPanel';
import {waitForFonts} from './lib/fonts';
import {palette, timeline} from './lib/theme';
import type {DistrictProps} from './lib/types';

/**
 * DistrictAd — 1080×1920, 30 fps, 240 кадров (8 секунд).
 *
 * Сцена:
 *  0–16    заголовок района
 *  8–32    вылет карты (перспектива)
 *  16–100  отрисовка контура «по точкам»
 *  82–104  заливка/подсветка
 *  112–190 карточки категорий (stagger)
 *  146–190 отзыв + ИИ-строка
 *  190–214 CTA
 *  222–240 финальное затемнение
 *
 * Все тайминги — через useCurrentFrame(); никакого setTimeout.
 */
export const DistrictAd: React.FC<DistrictProps & {mapOnly?: boolean}> = (props) => {
  const frame = useCurrentFrame();
  const {district, categories, review, reviewAuthor, aiHook, cta} = props;

  // Ждём шрифты, чтобы не рендерить первые кадры с system-ui.
  const [handle] = useState(() => delayRender('Загрузка шрифтов DistrictAd'));
  const [fontsReady, setFontsReady] = useState(false);
  useEffect(() => {
    waitForFonts()
      .then(() => {
        setFontsReady(true);
        continueRender(handle);
      })
      .catch((error) => cancelRender(error));
  }, [handle]);

  if (district?.kind === 'point') {
    const opacity = interpolate(frame, [0, 20, 220, 239], [0, 1, 1, 0], {
      extrapolateLeft: 'clamp', extrapolateRight: 'clamp',
    });
    return (
      <AbsoluteFill style={{backgroundColor: palette.night}}>
        <Background />
        <AbsoluteFill style={{justifyContent: 'center', textAlign: 'center', opacity,
          color: palette.ink, fontFamily: 'Manrope', padding: 72, fontWeight: 800}}>
          <div style={{fontSize: 44, color: palette.lime}}>МОСКВА</div>
          <div style={{fontSize: 96, marginTop: 32}}>{district.name}</div>
          <div style={{fontSize: 32, marginTop: 48}}>© OpenStreetMap contributors</div>
        </AbsoluteFill>
      </AbsoluteFill>
    );
  }

  if (!district || !Array.isArray(district.polygon) || district.polygon.length < 4) {
    return (
      <AbsoluteFill style={{backgroundColor: palette.night, color: palette.ink, fontFamily: 'Manrope, sans-serif', padding: 80}}>
        <h1 style={{fontSize: 64}}>Нет полигона района</h1>
        <p style={{fontSize: 36, opacity: 0.7}}>
          Объект {district?.id ?? 'unknown'}: в props нет district.polygon. Проверьте 03_validate_geometry и 04_prepare_props.
        </p>
      </AbsoluteFill>
    );
  }

  if (!fontsReady) {
    return <AbsoluteFill style={{backgroundColor: palette.night}} />;
  }

  const fadeOut = interpolate(frame, [timeline.fadeOut, 240], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  return (
    <AbsoluteFill style={{backgroundColor: palette.night}}>
      <Background />
      <Header district={district} />
      <MapPanel polygon={district.polygon} categories={props.mapOnly ? [] : categories} center={district.center} />
      {props.mapOnly ? (
        <div style={{position: "absolute", top: 1390, left: 72, right: 72, fontFamily: "Manrope", color: palette.ink, fontWeight: 800, fontSize: 64, lineHeight: 1.15, opacity: interpolate(frame, [90, 112], [0, 1], {extrapolateLeft: "clamp", extrapolateRight: "clamp"})}}>
          Какое место здесь<br/>вы бы <span style={{color: palette.lime}}>посоветовали?</span>
          <div style={{marginTop: 55, fontSize: 28, color: palette.inkMuted}}>© OpenStreetMap contributors · openstreetmap.org/copyright</div>
        </div>
      ) : <>
      <AiHookLine text={aiHook} />
      <ReviewBubble review={review} author={reviewAuthor} />
      <CategoryCards categories={categories} start={timeline.cards} step={timeline.cardsStep} />
      <Cta cta={cta} />
      </>}

      <AbsoluteFill style={{backgroundColor: '#000', opacity: fadeOut * 0.7, pointerEvents: 'none'}} />
    </AbsoluteFill>
  );
};

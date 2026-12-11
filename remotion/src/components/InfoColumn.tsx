import React from 'react';
import {interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {springIn, withAlpha} from '../lib/anim';
import {hTimeline, info} from '../lib/horizontal';
import {palette} from '../lib/theme';
import type {Category, DistrictProps} from '../lib/types';
import {EmojiIcon, emojiToCode} from './EmojiIcon';

const ACCENTS = [palette.lime, palette.sky, palette.violet, palette.gold];

const rise = (frame: number, fps: number, delay: number, distance = 40) => {
  const progress = springIn(frame, fps, delay, {damping: 18, stiffness: 110});
  return {
    opacity: interpolate(progress, [0, 0.6], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}),
    transform: `translateY(${interpolate(progress, [0, 1], [distance, 0])}px)`,
  };
};

/** Заголовок: название района, округ, площадь. */
const Title: React.FC<{district: DistrictProps['district']}> = ({district}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const style = rise(frame, fps, hTimeline.title, 30);
  const badge = rise(frame, fps, hTimeline.title + 8, 18);
  const fontSize = district.name.length > 13 ? 56 : district.name.length > 10 ? 62 : 70;

  return (
    <div style={style}>
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 12,
          marginBottom: 14,
          fontFamily: 'Manrope, system-ui, sans-serif',
          fontSize: 17,
          letterSpacing: 3.4,
          textTransform: 'uppercase',
          color: palette.inkMuted,
          fontWeight: 800,
        }}
      >
        <span
          style={{
            width: 26,
            height: 26,
            borderRadius: 8,
            background: palette.lime,
            display: 'inline-flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}
        >
          <svg width={15} height={15} viewBox="0 0 24 24" fill="none">
            <path d="M12 2C8.1 2 5 5.1 5 9c0 5.2 7 13 7 13s7-7.8 7-13c0-3.9-3.1-7-7-7Z" fill="#0B1222" />
          </svg>
        </span>
        Портрет района
      </div>

      <div
        style={{
          fontFamily: 'Unbounded, system-ui, sans-serif',
          fontSize,
          lineHeight: 1.04,
          fontWeight: 700,
          color: palette.ink,
          letterSpacing: -1.4,
        }}
      >
        {district.name}
      </div>

      <div
        style={{
          ...badge,
          marginTop: 16,
          display: 'flex',
          alignItems: 'center',
          gap: 14,
          fontFamily: 'Manrope, system-ui, sans-serif',
          fontSize: 22,
          fontWeight: 700,
          color: palette.inkMuted,
        }}
      >
        {district.okrug ? <span>{district.okrug} АО</span> : null}
        {district.okrug && district.areaKm2 ? (
          <span style={{width: 5, height: 5, borderRadius: '50%', background: palette.lime, opacity: 0.8}} />
        ) : null}
        {district.areaKm2 ? <span>{district.areaKm2.toFixed(1)} км²</span> : null}
      </div>
    </div>
  );
};

/** Прилавок категорий: компактные строки, счётчик «набегает». */
const Categories: React.FC<{categories: Category[]}> = ({categories}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  return (
    <div style={{display: 'flex', flexDirection: 'column', gap: 9, marginTop: 26}}>
      {categories.map((category, index) => {
        const delay = hTimeline.cards + index * hTimeline.cardsStep;
        const style = rise(frame, fps, delay, 26);
        const accent = ACCENTS[index % ACCENTS.length];
        const count = Math.round(
          interpolate(frame, [delay, delay + 20], [0, category.count], {
            extrapolateLeft: 'clamp',
            extrapolateRight: 'clamp',
          }),
        );
        const bar = interpolate(frame, [delay + 6, delay + 30], [0, 1], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        });

        return (
          <div
            key={category.name}
            style={{
              ...style,
              display: 'flex',
              alignItems: 'center',
              gap: 14,
              padding: '10px 15px',
              borderRadius: 18,
              background: `linear-gradient(140deg, ${withAlpha('#1A2340', 0.9)}, ${withAlpha('#101830', 0.9)})`,
              border: `1.5px solid ${withAlpha(accent, 0.20)}`,
              fontFamily: 'Manrope, system-ui, sans-serif',
              position: 'relative',
              overflow: 'hidden',
            }}
          >
            <div
              style={{
                width: 40,
                height: 40,
                borderRadius: 13,
                background: '#0C1222',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                flexShrink: 0,
              }}
            >
              <EmojiIcon code={emojiToCode(category.emoji)} size={26} fallback={category.emoji} />
            </div>
            <div style={{flex: 1, fontSize: 21, fontWeight: 700, color: palette.ink}}>{category.name}</div>
            <div
              style={{
                fontFamily: 'Unbounded, system-ui, sans-serif',
                fontSize: 26,
                fontWeight: 700,
                color: accent,
                fontVariantNumeric: 'tabular-nums',
              }}
            >
              {count}
            </div>
            <div
              style={{
                position: 'absolute',
                left: 0,
                bottom: 0,
                height: 3,
                width: `${bar * 100}%`,
                background: accent,
                opacity: 0.85,
              }}
            />
          </div>
        );
      })}
    </div>
  );
};

/** Отзыв + строка «ИИ-анализ». */
const Social: React.FC<{review: string; author?: string; aiHook: string}> = ({review, author, aiHook}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const reviewStyle = rise(frame, fps, hTimeline.review, 24);
  const aiStyle = rise(frame, fps, hTimeline.aiHook, 20);

  if (!review) {
    return null;
  }

  const visible = Math.round(
    interpolate(frame, [hTimeline.review + 6, hTimeline.review + hTimeline.reviewDuration], [0, review.length], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    }),
  );

  return (
    <div style={{marginTop: 22}}>
      <div
        style={{
          ...reviewStyle,
          padding: '18px 20px',
          borderRadius: 24,
          background: `linear-gradient(150deg, ${withAlpha('#161E36', 0.92)}, ${withAlpha('#0D1424', 0.92)})`,
          border: '1.5px solid rgba(255,255,255,0.08)',
          fontFamily: 'Manrope, system-ui, sans-serif',
        }}
      >
        <div style={{display: 'flex', gap: 4, marginBottom: 8}}>
          {Array.from({length: 5}).map((_, index) => (
            <span key={index} style={{color: palette.gold, fontSize: 15, lineHeight: 1}}>
              ★
            </span>
          ))}
        </div>
        <div style={{fontSize: 19, lineHeight: 1.42, color: palette.ink, fontWeight: 600}}>
          {review.slice(0, visible)}
          {visible < review.length ? <span style={{opacity: 0.4}}>▌</span> : null}
        </div>
        {author ? (
          <div style={{marginTop: 8, fontSize: 15, color: palette.inkMuted, fontWeight: 700}}>— {author}</div>
        ) : null}
      </div>

      {aiHook ? (
        <div
          style={{
            ...aiStyle,
            marginTop: 12,
            display: 'flex',
            alignItems: 'flex-start',
            gap: 10,
            padding: '12px 16px',
            borderRadius: 18,
            background: withAlpha('#B8FF4A', 0.09),
            border: `1.5px solid ${withAlpha('#B8FF4A', 0.24)}`,
            fontFamily: 'Manrope, system-ui, sans-serif',
            fontSize: 16,
            lineHeight: 1.35,
            color: palette.limeSoft,
            fontWeight: 600,
          }}
        >
          <span
            style={{
              flexShrink: 0,
              padding: '3px 8px',
              borderRadius: 9,
              background: palette.lime,
              color: '#0B1222',
              fontSize: 11,
              fontWeight: 800,
              letterSpacing: 0.8,
              marginTop: 1,
            }}
          >
            ИИ
          </span>
          {aiHook}
        </div>
      ) : null}
    </div>
  );
};

/** Финальный призыв под колонкой. */
const CtaBox: React.FC<{cta: DistrictProps['cta']}> = ({cta}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const style = rise(frame, fps, hTimeline.cta, 30);
  const pulse = 1 + Math.sin((frame - hTimeline.cta) / 8) * 0.015;

  return (
    <div
      style={{
        ...style,
        marginTop: 22,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: 16,
        padding: '16px 18px',
        borderRadius: 24,
        background: `linear-gradient(150deg, ${withAlpha('#1B2342', 0.94)}, ${withAlpha('#0E1526', 0.94)})`,
        border: `1.5px solid ${withAlpha('#B8FF4A', 0.26)}`,
        fontFamily: 'Manrope, system-ui, sans-serif',
      }}
    >
      <div>
        <div style={{fontSize: 20, fontWeight: 800, color: palette.ink, lineHeight: 1.2}}>
          {cta?.title ?? 'Смотреть район на карте'}
        </div>
        <div style={{fontSize: 15, color: palette.inkMuted, fontWeight: 600, marginTop: 4}}>
          {cta?.subtitle ?? 'Отзывы, инфраструктура и цены — в одном месте'}
        </div>
      </div>
      <div
        style={{
          transform: `scale(${pulse})`,
          padding: '13px 18px',
          borderRadius: 18,
          background: palette.lime,
          color: '#0B1222',
          fontSize: 17,
          fontWeight: 800,
          whiteSpace: 'nowrap',
          boxShadow: '0 12px 30px rgba(184,255,74,0.32)',
        }}
      >
        {cta?.button ?? 'Открыть карту'}
      </div>
    </div>
  );
};

/** Правая колонка: всё, что не влезло в телефон. */
export const InfoColumn: React.FC<{
  district: DistrictProps['district'];
  categories: Category[];
  review: string;
  reviewAuthor?: string;
  aiHook: string;
  cta: DistrictProps['cta'];
}> = ({district, categories, review, reviewAuthor, aiHook, cta}) => {
  return (
    <div
      style={{
        position: 'absolute',
        left: info.left,
        width: info.right - info.left,
        top: info.top,
        bottom: 70,
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'center',
      }}
    >
      <Title district={district} />
      <Categories categories={categories} />
      <Social review={review} author={reviewAuthor} aiHook={aiHook} />
      <CtaBox cta={cta} />
    </div>
  );
};

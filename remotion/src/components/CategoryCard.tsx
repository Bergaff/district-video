import React from 'react';
import {interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {springIn, withAlpha} from '../lib/anim';
import {palette} from '../lib/theme';
import type {Category} from '../lib/types';
import {EmojiIcon, emojiToCode} from './EmojiIcon';

const ACCENTS = [palette.lime, palette.sky, palette.violet, palette.gold];

type CardProps = {
  category: Category;
  index: number;
  delay: number;
};

/** Карточка категории: эмодзи + название + счётчик, выезжает со stagger. */
export const CategoryCard: React.FC<CardProps> = ({category, index, delay}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const progress = springIn(frame, fps, delay, {damping: 16, stiffness: 140, mass: 0.8});
  const translateY = interpolate(progress, [0, 1], [60, 0]);
  const opacity = interpolate(progress, [0, 0.55], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const accent = ACCENTS[index % ACCENTS.length];
  const count = Math.round(
    interpolate(frame, [delay, delay + 22], [0, category.count], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    }),
  );

  return (
    <div
      style={{
        transform: `translateY(${translateY}px)`,
        opacity,
        borderRadius: 30,
        padding: '16px 20px',
        background: `linear-gradient(155deg, ${withAlpha('#1A2340', 0.95)}, ${withAlpha('#101830', 0.95)})`,
        border: `2px solid ${withAlpha(accent, 0.22)}`,
        boxShadow: `0 18px 40px rgba(0,0,0,0.35), inset 0 1px 0 rgba(255,255,255,0.05)`,
        display: 'flex',
        flexDirection: 'column',
        gap: 8,
        fontFamily: 'Manrope, system-ui, sans-serif',
        overflow: 'hidden',
        position: 'relative',
      }}
    >
      <div style={{display: 'flex', alignItems: 'center', justifyContent: 'space-between'}}>
        <div
          style={{
            width: 60,
            height: 60,
            borderRadius: 22,
            background: withAlpha(accent, 0.14),
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}
        >
          <EmojiIcon code={emojiToCode(category.emoji)} fallback={category.emoji} size={40} />
        </div>
        <div
          style={{
            fontFamily: 'Unbounded, system-ui, sans-serif',
            fontSize: 42,
            fontWeight: 700,
            color: accent,
            lineHeight: 1,
          }}
        >
          {count}
        </div>
      </div>
      <div style={{fontSize: 24, fontWeight: 700, color: palette.ink, letterSpacing: 0.2}}>{category.name}</div>
      <div style={{height: 4, borderRadius: 2, background: withAlpha(accent, 0.18), overflow: 'hidden'}}>
        <div
          style={{
            height: '100%',
            width: `${Math.min(100, count * 4)}%`,
            background: accent,
            borderRadius: 3,
          }}
        />
      </div>
    </div>
  );
};

export const CategoryCards: React.FC<{categories: Category[]; start: number; step: number}> = ({categories, start, step}) => {
  const visible = categories.slice(0, 4);
  return (
    <div
      style={{
        position: 'absolute',
        left: 72,
        right: 72,
        top: 1336,
        display: 'grid',
        gridTemplateColumns: '1fr 1fr',
        gap: 20,
      }}
    >
      {visible.map((category, index) => (
        <CategoryCard key={category.name} category={category} index={index} delay={start + index * step} />
      ))}
    </div>
  );
};

import React from 'react';
import {interpolate, useCurrentFrame} from 'remotion';
import {ease, springIn, withAlpha} from '../lib/anim';
import {palette, timeline} from '../lib/theme';
import type {DistrictProps} from '../lib/types';

/** Пузырь отзыва: появляется репликой «из карты», с автором. */
export const ReviewBubble: React.FC<{review: string; author?: string; start?: number}> = ({
  review,
  author,
  start = timeline.review,
}) => {
  const frame = useCurrentFrame();
  const progress = springIn(frame, 30, start, {damping: 18, stiffness: 110});
  const translateY = interpolate(progress, [0, 1], [40, 0]);
  const opacity = interpolate(progress, [0, 0.6], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const chars = Math.round(
    interpolate(frame, [start + 6, start + timeline.reviewDuration], [0, review.length], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    }),
  );

  if (!review) {
    return null;
  }

  return (
    <div
      style={{
        position: 'absolute',
        left: 72,
        right: 120,
        top: 1092,
        transform: `translateY(${translateY}px)`,
        opacity,
        fontFamily: 'Manrope, system-ui, sans-serif',
      }}
    >
      <div
        style={{
          position: 'relative',
          borderRadius: '34px 34px 34px 10px',
          padding: '22px 28px',
          background: withAlpha('#F7F9FF', 0.08),
          border: '2px solid rgba(255,255,255,0.12)',
          backdropFilter: 'blur(6px)',
          boxShadow: '0 22px 60px rgba(0,0,0,0.4)',
        }}
      >
        <div style={{display: 'flex', alignItems: 'center', gap: 10, marginBottom: 10}}>
          {[0, 1, 2, 3, 4].map((star) => (
            <span key={star} style={{fontSize: 26, color: palette.gold}}>
              ★
            </span>
          ))}
        </div>
        <div style={{fontSize: 30, lineHeight: 1.3, color: palette.ink, fontWeight: 600}}>
          {review.slice(0, chars)}
          {chars < review.length ? <span style={{opacity: 0.5}}>▍</span> : null}
        </div>
        {author ? (
          <div style={{marginTop: 12, fontSize: 26, color: palette.inkMuted, fontWeight: 700}}>— {author}</div>
        ) : null}
      </div>
    </div>
  );
};

/** «ИИ-строка»: короткий вывод под отзывом. */
export const AiHookLine: React.FC<{text: string; start?: number}> = ({text, start = timeline.aiHook}) => {
  const frame = useCurrentFrame();
  const opacity = ease(frame, start, start + 18);
  const translateX = ease(frame, start, start + 22, [-24, 0]);
  if (!text) {
    return null;
  }
  return (
    <div
      style={{
        position: 'absolute',
        left: 92,
        right: 92,
        top: 928,
        opacity,
        transform: `translateX(${translateX}px)`,
        display: 'flex',
        alignItems: 'center',
        gap: 14,
        fontFamily: 'Manrope, system-ui, sans-serif',
      }}
    >
      <div
        style={{
          padding: '10px 18px',
          borderRadius: 999,
          background: withAlpha(palette.violet, 0.16),
          border: `2px solid ${withAlpha(palette.violet, 0.4)}`,
          color: palette.limeSoft,
          fontSize: 21,
          fontWeight: 800,
          letterSpacing: 2,
          whiteSpace: 'nowrap',
        }}
      >
        AI INSIGHTS
      </div>
      <div style={{fontSize: 25, color: 'rgba(233,238,255,0.82)', fontWeight: 600, lineHeight: 1.3, maxWidth: 700}}>{text}</div>
    </div>
  );
};

export const buildReviewProps = (props: DistrictProps) => ({
  review: props.review,
  author: props.reviewAuthor,
});

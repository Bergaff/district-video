import React from 'react';
import {useCurrentFrame, useVideoConfig} from 'remotion';
import {EMOJI_SVG} from '../assets/emoji';

/**
 * Эмодзи из Twemoji SVG (инлайн). Код — hex-представление (U+1F355 → "1f355").
 * Если кода нет в бандле — рендерим текстовый эмодзи (новые иконки из данных).
 */
export const EmojiIcon: React.FC<{code: string; size?: number; fallback?: string}> = ({code, size = 64, fallback}) => {
  const svg = EMOJI_SVG[code];
  if (!svg) {
    return <span style={{fontSize: size * 0.8, lineHeight: 1}}>{fallback ?? '📍'}</span>;
  }
  return (
    <div
      style={{width: size, height: size, display: 'flex', alignItems: 'center', justifyContent: 'center'}}
      dangerouslySetInnerHTML={{__html: svg.replace('<svg', '<svg width="100%" height="100%"')}}
    />
  );
};

/** Переводит emoji-строку из props («🍕») в hex-код Twemoji («1f355»). */
export const emojiToCode = (emoji: string): string => {
  const codepoints: string[] = [];
  for (const symbol of Array.from(emoji)) {
    const code = symbol.codePointAt(0) ?? 0;
    if (code === 0xfe0f || code === 0x200d) {
      continue;
    }
    codepoints.push(code.toString(16));
  }
  return codepoints.join('-');
};

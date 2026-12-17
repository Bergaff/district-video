import {Social} from './Social';
import React from 'react';
import {Composition} from 'remotion';
import {DistrictAd} from './DistrictAd';
import {DistrictPhone} from './DistrictPhone';
import {horiz} from './lib/horizontal';
import type {DistrictProps} from './lib/types';

const FALLBACK_PROPS: DistrictProps = {
  district: {
    id: 'demo',
    name: 'Демо-район',
    okrug: 'Центральный',
    polygon: [
      [37.57, 55.75],
      [37.62, 55.74],
      [37.64, 55.78],
      [37.61, 55.8],
      [37.57, 55.79],
      [37.57, 55.75],
    ],
    center: [37.6, 55.77],
    bbox: [37.57, 55.74, 37.64, 55.8],
    areaKm2: 4.2,
  },
  categories: [
    {name: 'Еда', count: 23, emoji: '🍕'},
    {name: 'Одежда', count: 7, emoji: '👕'},
    {name: 'Спорт', count: 5, emoji: '🏋️'},
    {name: 'Красота', count: 9, emoji: '💅'},
  ],
  review: '«Демо-отзыв: район удобный, до метро пять минут пешком»',
  reviewAuthor: 'Гость',
  aiHook: 'ИИ-анализ: высокая плотность сервисов и зелёные дворы',
  cta: {
    title: 'Смотреть район на карте',
    subtitle: 'Отзывы, инфраструктура и цены — в одном месте',
    button: 'Открыть карту',
  },
};

/**
 * Три способа подать данные:
 * 1) npx remotion render … --props=../data/props/rel_1257786.json  (основной);
 * 2) defaultProps ниже — чтобы Studio открывалась без props;
 * 3) --props=./public/props.json — если нужно передать файл в public/.
 */
const DistrictMap: React.FC<DistrictProps> = props => <DistrictAd {...props} mapOnly />;

export const Root: React.FC = () => {
  return (
    <>
      <Composition id="Social" component={Social} durationInFrames={300} fps={30} width={1080} height={1920} defaultProps={{district:FALLBACK_PROPS.district}} />
      <Composition id="DistrictMap" component={DistrictMap} durationInFrames={240} fps={30} width={1080} height={1920} defaultProps={FALLBACK_PROPS} />
      {/* Вертикальный формат: 1080×1920, 8 секунд — как раньше */}
      <Composition
        id="DistrictAd"
        component={DistrictAd}
        durationInFrames={240}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={FALLBACK_PROPS}
      />

      {/* Горизонтальный формат: телефон выезжает слева, справа — информация */}
      <Composition
        id="DistrictPhone"
        component={DistrictPhone}
        durationInFrames={horiz.durationInFrames}
        fps={horiz.fps}
        width={horiz.width}
        height={horiz.height}
        defaultProps={FALLBACK_PROPS}
      />
    </>
  );
};

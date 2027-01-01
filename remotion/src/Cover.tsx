import React from 'react';
import {AbsoluteFill} from 'remotion';
import {createProjector} from './lib/projection';
import {fontStack, palette} from './lib/theme';
import type {LngLat} from './lib/types';

// Keep both elements inside the central square for profile-grid crops.
export const Cover: React.FC<{
  rings: LngLat[][];
  name: string;
  base: string;
  accent: string;
  opacity: number;
}> = ({rings,name,base,accent,opacity}) => {
  const shape = rings.filter(r=>r.length>=3);
  const projection = shape.length ? createProjector(shape.flat(), {
    width: 900, height: 670, paddingX: 36, paddingY: 22,
  }) : null;
  const path = shape.map(r=>'M'+r.map(p=>projection!.project(p).join(',')).join('L')+'Z').join(' ');
  const breaks = Array.from(name.matchAll(/[ -]/g), m=>(m.index??0)+1);
  const split = breaks.sort((a,b)=>Math.abs(a-name.length/2)-Math.abs(b-name.length/2))[0];
  const lines = name.length>14 && split ? [name.slice(0,split).trim(),name.slice(split).trim()] : [name];
  const size = Math.min(134, Math.floor(1210/Math.max(...lines.map(line=>line.length))));
  return <AbsoluteFill style={{background:base,opacity,alignItems:'center',justifyContent:'center',gap:62}}>
    {path && <svg width={900} height={670}>
      <path d={path} fill={accent} fillOpacity={0.075} fillRule="evenodd"
        stroke={accent} strokeWidth={10} strokeLinejoin="round"/>
    </svg>}
    <div style={{fontFamily:fontStack.display,fontWeight:700,fontSize:size,lineHeight:1.14,
      color:palette.ink,textAlign:'center',letterSpacing:'-0.035em',width:920,overflowWrap:'anywhere'}}>
      {lines.map((line,i)=><div key={i}>{line}</div>)}
    </div>
  </AbsoluteFill>;
};

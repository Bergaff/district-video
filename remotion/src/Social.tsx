import {english} from './lib/english';
import React, {useEffect, useState} from 'react';
import {AbsoluteFill, continueRender, delayRender, interpolate, useCurrentFrame} from 'remotion';
import {Background} from './components/Background';
import {waitForFonts} from './lib/fonts';
import {createProjector} from './lib/projection';
import {palette, fontStack} from './lib/theme';
import type {DistrictProps} from './lib/types';

type Props = {
  district: DistrictProps['district'] & {city?: string; parentName?: string; level?: string; rings?: DistrictProps['district']['polygon'][]};
  profileName?: string;
  index?: number;
  cards?: [string, number][];
  transport?: string;
  load?: string;
  rating?: number;
  ratingCount?: number;
  summary?: string;
  reviewCount?: number;
};

export const Social: React.FC<Props> = ({district: d, profileName, index, cards=[], transport, load, rating, ratingCount, summary, reviewCount}) => {
  const f = useCurrentFrame();
  const [handle] = useState(() => delayRender('Fonts'));
  useEffect(() => {waitForFonts().then(() => continueRender(handle));}, [handle]);
  const appear = (start:number, length=12) => interpolate(f,[start,start+length],[0,1],{
    extrapolateLeft:'clamp', extrapolateRight:'clamp',
  });
  const rings = d.rings || (d.polygon.length ? [d.polygon] : []);
  const projector = rings.length ? createProjector(rings.flat(),{width:860,height:520,paddingX:36,paddingY:30}) : null;
  const path = rings.map(r => 'M'+r.map(p=>projector!.project(p).join(',')).join('L')+'Z').join(' ');
  const card = {background:'#141f35',border:'2px solid #293751',borderRadius:28,padding:'20px 24px'};
  const small = {fontSize:32,color:'#bccae1',fontWeight:600};
  const lime = palette.lime;
  const end = appear(235,9);
  return <AbsoluteFill style={{background:palette.night,fontFamily:fontStack.text,color:palette.ink,fontWeight:800}}>
    <Background/>
    <div style={{position:'absolute',top:172,left:78,width:860,opacity:1-end}}>
      <div style={{...small,letterSpacing:2,textTransform:'uppercase',color:lime}}>{english(d.city || 'Moscow')} · {english(d.level || 'District')} · {d.areaKm2 ? d.areaKm2.toFixed(1)+' km²' : 'On the map'}</div>
      <div style={{fontFamily:fontStack.display,fontSize:Math.min(86,1000/english(d.name).length),lineHeight:1.15,marginTop:20}}>{english(d.name)}</div>
      <div style={{display:'flex',alignItems:'center',justifyContent:'space-between',height:78,opacity:appear(5)}}>
        <span style={{...small,color:palette.sky,fontSize:34}}>{english(profileName)}</span>
        {typeof index === 'number' && <span style={{...small}}>Infrastructure　<b style={{fontSize:43,color:lime}}>{index}</b> / 100</span>}
      </div>
      <div style={{height:450,marginTop:12,background:'radial-gradient(#ffffff25 1px, transparent 2px) 0 0/32px 32px',transform:'scale('+(0.82+0.18*appear(0,32))+')'}}>
        <svg width={860} height={450} viewBox="0 0 860 520">
          {path ? <path d={path} pathLength={1} stroke={lime} strokeWidth={6} strokeLinejoin="round" fillRule="evenodd"
            strokeDasharray="1" strokeDashoffset={1-appear(2,75)} fill={lime} fillOpacity={0.19*appear(58,20)}/> :
            <circle cx="430" cy="260" r={25+5*Math.sin(f/8)} fill={lime}/>}
        </svg>
      </div>
      <div style={{display:'grid',gridTemplateColumns:'repeat(2,1fr)',gap:14,marginTop:16}}>
        {cards.map(([label,value],i)=><div key={label} style={{...card,display:'flex',justifyContent:'space-between',alignItems:'center',opacity:appear(52+i*5),transform:'translateY('+20*(1-appear(52+i*5))+'px)'}}>
          <span style={{...small,fontSize:english(label).length > 13 ? 27 : 32}}>{english(label)}</span><span style={{fontSize:46,color:lime}}>{value}</span>
        </div>)}
      </div>
      {(transport || load) && <div style={{...card,marginTop:16,opacity:appear(85),fontSize:34,color:palette.sky}}>
        {transport}{load && <div style={{fontSize:31,color:palette.ink}}>Transit load · {load}</div>}
      </div>}
      {(summary || rating) && <div style={{marginTop:26,opacity:appear(105)}}>
        <div style={{...small,display:'flex',alignItems:'center',gap:20}}>
          {rating && <span style={{color:palette.gold,fontSize:40}}>★ {rating.toFixed(1)} / 5</span>}
          {rating ? 'Ratings: '+ratingCount : ''}　Reviews: {reviewCount}
        </div>
        <div style={{fontSize:37,lineHeight:1.2,marginTop:10,overflowWrap:'anywhere'}}>{summary}</div>
      </div>}
    </div>
    <div style={{position:'absolute',left:85,top:555,width:840,opacity:end,transform:'translateY('+30*(1-end)+'px)'}}>
      <div style={{...small,color:lime,letterSpacing:4}}>{english(d.city || 'Moscow').toUpperCase()}</div>
      <div style={{fontFamily:fontStack.display,fontSize:78,lineHeight:1.16,marginTop:35}}>Which district<br/>should we<br/>explore next?</div>
      <div style={{fontSize:54,color:lime,marginTop:45}}>Tell us in the comments!</div>
      <div style={{marginTop:62,borderTop:'2px solid #47546b',paddingTop:30,fontFamily:fontStack.display,fontSize:44}}>cityportrait.app</div>
    </div>
  </AbsoluteFill>;
};

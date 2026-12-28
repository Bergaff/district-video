import {english} from './lib/english';
import React, {useEffect, useState} from 'react';
import {Audio, staticFile, AbsoluteFill, continueRender, delayRender, interpolate, useCurrentFrame} from 'remotion';

import {waitForFonts} from './lib/fonts';
import {createProjector} from './lib/projection';
import {palette, fontStack} from './lib/theme';
import type {DistrictProps} from './lib/types';

type Props = {
  district: DistrictProps['district'] & {city?: string; parentName?: string; level?: string; rings?: DistrictProps['district']['polygon'][]};
  music?: boolean;
  track?: string;
  slides?: {title:string;count:number;score:number;points:[number,number][]}[];
  average?:number;
  dotLimit?:number;
  dotSize?:number;
  theme?:string;
  pattern?:string;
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

export const Social: React.FC<Props> = ({district: d,music=true,track="city-pulse",slides=[],average,dotLimit=65,dotSize=5,theme="navy",pattern="dots",profileName, index, cards=[], transport, load, rating, ratingCount, summary, reviewCount}) => {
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
  const [base,lime] = ({navy:['#091731','#baff54'],plum:['#291335','#ffd185'],forest:['#072a28','#68f8cf'],ember:['#371621','#ffac8b']} as Record<string,string[]>)[theme];
  const texture=({dots:'radial-gradient(#ffffff25 2px,transparent 2.5px)',grid:'linear-gradient(#ffffff12 1px,transparent 1px),linear-gradient(90deg,#ffffff12 1px,transparent 1px)',diagonal:'linear-gradient(45deg,transparent 48%,#ffffff12 49%,transparent 51%)',rings:'radial-gradient(transparent 8px,#ffffff15 9px,transparent 11px)'} as Record<string,string>)[pattern];
  const step = 82;
  const totalStart = 75 + 5 * step;
  const active=Math.floor((f-75)/step);
  const slide=slides[active];
  const last=f>=totalStart && slides.length===5;
  const opacity=appear(slides.length ? totalStart : 80);

  const end = appear(565,9);
  return <AbsoluteFill style={{background:base,fontFamily:fontStack.text,color:palette.ink,fontWeight:800}}>
    {music && <Audio src={staticFile(track+".mp3")} volume={0.82}/>}
    <AbsoluteFill style={{backgroundImage:texture,backgroundSize:'48px 48px',backgroundPosition:(f*.05)+'px 0'}}/>
    <div style={{position:'absolute',top:172,left:78,width:860,opacity:1-end}}>
      <div style={{...small,letterSpacing:2,textTransform:'uppercase',color:lime}}>{english(d.city || 'Moscow')} · {d.city==='Париж' ? 'District' : english(d.level || 'District')} · {d.areaKm2 ? d.areaKm2.toFixed(1)+' km²' : 'On the map'}</div>
      <div style={{fontFamily:fontStack.display,fontSize:Math.min(86,1000/english(d.name).length),lineHeight:1.15,marginTop:20}}>{english(d.name)}</div>
      <div style={{height:450,marginTop:12,transform:'scale('+(0.82+0.18*appear(0,32))+')'}}>
        <svg width={860} height={450} viewBox="0 0 860 520">
          {path ? <path d={path} pathLength={1} stroke={lime} strokeWidth={6} strokeLinejoin="round" fillRule="evenodd"
            strokeDasharray="1" strokeDashoffset={1-appear(2,75)} fill={lime} fillOpacity={0.19*appear(58,20)}/> :
            <circle cx="430" cy="260" r={25+5*Math.sin(f/8)} fill={lime}/>}
          {path && slide && projector && <g>
            <defs><clipPath id="district"><path d={path} clipRule="evenodd"/></clipPath></defs>
            <g clipPath="url(#district)">{slide.points.slice(0,dotLimit).map((pt,i)=>{
              const [x,y]=projector.project(pt);
              return <circle key={i} cx={x} cy={y} r={dotSize*appear(75+active*step+i*.13,7)} fill={lime} stroke={base} strokeWidth={1}/>;
            })}</g>
          </g>}
        </svg>
      </div>
      <div style={{display:'flex',alignItems:'center',justifyContent:'space-between',height:78,opacity:appear(76)}}>
        <span style={{...small,color:palette.sky,fontSize:34}}>{english(profileName)}</span>
        {typeof index === 'number' && <span style={{...small}}>Infrastructure　<b style={{fontSize:43,color:lime}}>{index}</b> / 100</span>}
      </div>
      {slides.length>0 && !last && <div style={{position:'relative',height:150,overflow:'hidden'}}>
        {slides.map((row,i)=>{
          const start=75+i*step;
          return <div key={row.title} style={{...card,position:'absolute',inset:0,transform:'translateX('+100*(appear(start,9)+appear(start+step,9)-1)+'%)'}}>
            <div style={{display:'flex',justifyContent:'space-between',fontSize:43}}>{row.title}<span style={{color:lime}}>{row.score} / 100</span></div>
            <div style={{...small,marginTop:8}}>{row.count} mapped places · Density score</div>
          </div>
        })}
      </div>}
      {last && <div style={{textAlign:'center',opacity,transform:'scale('+(0.88+opacity*.12)+')'}}>
        <div style={{fontFamily:fontStack.display,fontSize:86,letterSpacing:3,marginTop:22}}>TOTAL SCORE</div>
        <div style={{fontFamily:fontStack.display,fontSize:180,lineHeight:1.04,color:lime}}>{average}<span style={{fontSize:66,color:palette.ink}}> / 100</span></div>
        <div style={small}>Average across 5 categories</div>
      </div>}
      {(!slides.length||last)&&<div style={{display:'grid',gridTemplateColumns:'repeat(2,1fr)',gap:14,marginTop:16,opacity}}>
        {cards.map(([label,value],i)=><div key={label} style={{...card,display:'flex',justifyContent:'space-between',alignItems:'center',opacity:appear(52+i*5),transform:'translateY('+20*(1-appear(52+i*5))+'px)'}}>
          <span style={{...small,fontSize:english(label).length > 13 ? 27 : 32}}>{english(label)}</span><span style={{fontSize:46,color:lime}}>{value}</span>
        </div>)}
      </div>}
      {!last && (transport || load) && <div style={{...card,marginTop:16,opacity:appear(90),fontSize:34,color:palette.sky}}>
        {transport}{load && <div style={{fontSize:31,color:palette.ink}}>Transit load · {load}</div>}
      </div>}
      {(!last || !slides.length) && (summary || rating) && <div style={{marginTop:26,opacity:appear(100)}}>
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

  // The Bracer: FrameWork's button on one controller, pressed by touching it with the other
  // controller (or its laser) while its face is turned toward you. Where things are is set by
  // moving them by hand (Lock Position off), so only sizes and behaviour are set here.
  function cuffShape(wrist) { return {radius:wrist.bracerRadius||.065,length:wrist.bracerLength||.36,scale:wrist.bracerScale||1,flare:wrist.bracerFlare||0}; }
  function cuffSlots(wrist){return Math.max(1,Math.floor(cuffShape(wrist).length/Math.max(wrist.railStep||.04,Math.max(wrist.size||.045,wrist.railSize||.045)*1.08)+1e-6));}
  function cuffAlong(wrist,slot){return (Math.max(0,Math.min(cuffSlots(wrist)-1,slot))+.5)*cuffShape(wrist).length/cuffSlots(wrist);}
  function cuffClamp(spot,wrist,size) {
    const s=cuffShape(wrist);
    return {face:Math.max(0,Math.min(7,Math.round(spot.face))),
      along:cuffAlong(wrist,Math.floor(spot.along/s.length*cuffSlots(wrist))),across:0};
  }
  function cuffSpot(wrist,key) {
    const size=key==='framework'?(wrist.size||.045):(wrist.railSize||.045),s=cuffShape(wrist);
    if(wrist.placements?.[key])return cuffClamp(wrist.placements[key],wrist,size);
    // No place of its own (as the helper's WristSettings::defaultSpot): the FrameWork button first
    // on the Top rail, the rail's buttons after it, then on round the rails in RAIL_SEQUENCE.
    const capacity=cuffSlots(wrist),index=key==='framework'?0:Math.max(0,(wrist.rail||[]).indexOf(key))+1;
    return {face:cuffRailFace(wrist,RAIL_SEQUENCE[Math.floor(index/capacity)%8]),along:cuffAlong(wrist,index%capacity),across:0};
  }
  function cuffKeys(wrist) { return [...(wrist.frameworkButton!==false?['framework']:[]),...(wrist.rail||[]).filter(bracerKnown)]; }
  function cuffPoint(spot,wrist) {
    const s=cuffShape(wrist),t=spot.face*Math.PI/4,r=s.radius+s.flare*spot.along/s.length;
    return [(Math.sin(t)*r+Math.cos(t)*spot.across)*s.scale,spot.along*s.scale,
      (Math.cos(t)*r-Math.sin(t)*spot.across)*s.scale];
  }
  const cuffMath={
    add:(a,b)=>a.map((v,i)=>v+b[i]),sub:(a,b)=>a.map((v,i)=>v-b[i]),mul:(a,n)=>a.map(v=>v*n),
    dot:(a,b)=>a.reduce((n,v,i)=>n+v*b[i],0),
    cross:(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],
    unit:a=>{const n=Math.max(1e-9,Math.hypot(...a));return a.map(v=>v/n);},
    turn:(a,b,degrees)=>{const r=degrees*Math.PI/180,c=Math.cos(r),d=Math.sin(r);
      return [a.map((v,i)=>v*c+b[i]*d),b.map((v,i)=>v*c-a[i]*d)];}
  };
  function cuffBasis(wrist){
    const {add,mul,cross,unit,turn}=cuffMath,mirror=wrist.hand==='right'?-1:1;
    let x=[1,0,0],y=[0,0,-1],face=[0,1,0];
    [y,face]=turn(y,face,wrist.tilt||0);[face,x]=turn(face,x,(wrist.roll??65)*mirror);[x,y]=turn(x,y,(wrist.spin??60)*mirror);
    let down=unit(add(mul(x,-Math.sin(Math.PI/3)*mirror),mul(y,-Math.cos(Math.PI/3))));
    const r=(wrist.railTurn||0)*mirror*Math.PI/180;down=unit(add(mul(down,Math.cos(r)),mul(cross(face,down),Math.sin(r))));
    if(down[2]<-1e-6||(Math.abs(down[2])<=1e-6&&down[1]<0))down=mul(down,-1);
    const shape=cuffShape(wrist),circum=unit(cross(face,down));
    const root=add([(wrist.side??-.035)*mirror,wrist.lift??.055,wrist.along??.19],
      add(mul(face,-shape.radius*shape.scale),mul(down,-(wrist.size||.045)*shape.scale/2)));
    return {root,circum,down,face};
  }
  function cuffBodyPoint(point,wrist,basis=cuffBasis(wrist)){
    const {add,mul}=cuffMath;return add(basis.root,add(mul(basis.circum,point[0]),add(mul(basis.down,point[1]),mul(basis.face,point[2]))));
  }
  // Every button's artwork is turned half a turn more than its rotation settings say, as the
  // helper does (kButtonUpright): 0 stands it upright on the arm. A Frame from before then
  // (no rotationKnown) still turns it by its settings alone.
  const BUTTON_UPRIGHT=180;
  function cuffButtonFrame(spot,wrist,key,basis=cuffBasis(wrist)){
    const {add,mul,cross,unit,turn}=cuffMath,t=spot.face*Math.PI/4,slope=(wrist.bracerFlare||0)/(wrist.bracerLength||.36);
    const radial=unit(add(mul(basis.circum,Math.sin(t)),mul(basis.face,Math.cos(t))));
    const face=unit(add(radial,mul(basis.down,-slope))),down=unit(add(basis.down,mul(radial,slope)));
    let up=unit(cross(face,down)),across=cross(up,face);
    [across,up]=turn(across,up,(wrist.rotationKnown?BUTTON_UPRIGHT:0)+(wrist.buttonRotation||0)+(wrist.buttonRotations?.[key]||0));
    return {origin:cuffBodyPoint(cuffPoint(spot,wrist),wrist,basis),face,down,up,across};
  }
  function cuffFree(spot,key,wrist) {
    const a=cuffPoint(spot,wrist),size=key==='framework'?(wrist.size||.045):(wrist.railSize||.045);
    return cuffKeys(wrist).filter(k=>k!==key).every(k=>{
      const b=cuffPoint(cuffSpot(wrist,k),wrist),other=k==='framework'?(wrist.size||.045):(wrist.railSize||.045);
      return Math.hypot(...a.map((v,i)=>v-b[i]))>=(size+other)*cuffShape(wrist).scale*.51;
    });
  }
  // Rails are named for where they face on the forearm, worked out from this Bracer's own fit:
  // Top is the thumb side, Outer the back of the hand, Bottom the little-finger side and Inner the
  // palm side. One entry per rail: {face, order (0 = Top, then toward Outer), name, hint}.
  const RAIL_NAMES=['Top','Top Outer','Outer','Bottom Outer','Bottom','Bottom Inner','Inner','Top Inner'];
  // The rails as the layout lists them unless rearranged (config.BRACER_RAIL_ORDER): Top, then round by the inside.
  const RAIL_SEQUENCE=[0,7,6,5,4,3,2,1];
  function cuffRailFace(wrist,order){return cuffRails(wrist).find(rail=>rail.order===order).face;}
  // The layout's rail order: the user's (Settings, with the Bracer unlocked), or RAIL_SEQUENCE.
  function bracerRailOrder(){
    const saved=snapshot?.config?.modules?.dock_folders?.bracer_rail_order;
    return Array.isArray(saved)&&saved.length===8&&[...saved].sort().join()==='0,1,2,3,4,5,6,7'?saved:RAIL_SEQUENCE;
  }
  const RAIL_HINTS={0:'thumb side',2:'back of the hand',4:'little-finger side',6:'palm side'};
  function cuffRails(wrist){
    const {dot,sub,mul,unit,add,cross}=cuffMath,basis=cuffBasis(wrist),away=wrist.hand==='right'?[1,0,0]:[-1,0,0];
    const flat=v=>sub(v,mul(basis.down,dot(v,basis.down)));
    let up=flat([0,1,0]);if(Math.hypot(...up)<.2)up=flat([0,0,-1]);up=unit(up);
    // Across the arm, on the side away from the body; when the arm points straight across (no such
    // side), always the same one, as the overlay picks it (WristSettings::railFace).
    const side=unit(cross(up,basis.down)),outer=dot(side,away)<-1e-4?mul(side,-1):side;
    const angle=face=>{const t=face*Math.PI/4,radial=add(mul(basis.circum,Math.sin(t)),mul(basis.face,Math.cos(t)));
      return Math.atan2(dot(radial,outer),dot(radial,up));};
    const turn=Math.sin(angle(1)-angle(0))<0?-1:1,first=Math.round(angle(0)/(Math.PI/4));
    return Array.from({length:8},(_,face)=>{const order=((first+turn*face)%8+8)%8;
      return {face,order,name:RAIL_NAMES[order],hint:RAIL_HINTS[order]||''};});
  }
  // The four-arrow handle's rail: as chosen, or (-1, the default) Bottom Inner for this fit, as the
  // overlay works it out (WristSettings::handleRail).
  function cuffHandleFace(wrist){
    return Number.isInteger(wrist.handleFace)&&wrist.handleFace>=0&&wrist.handleFace<8?wrist.handleFace:cuffRails(wrist).find(rail=>rail.order===5).face;
  }
  // A rail drawn as one side of the octagon seen end-on, the outside of the arm on the outside.
  function railGlyph(order,hand){
    const svg=svgNode('svg',{viewBox:'-12 -12 24 24',class:'fw-rail-glyph','aria-hidden':'true'}),side=hand==='right'?1:-1;
    const corners=Array.from({length:8},(_,i)=>{const a=(i-.5)*Math.PI/4;return [(side*Math.sin(a)*10).toFixed(2),(-Math.cos(a)*10).toFixed(2)];});
    svg.appendChild(svgNode('polygon',{points:corners.map(p=>p.join(',')).join(' '),fill:'none',stroke:'currentColor','stroke-opacity':.4,'stroke-width':1.5}));
    const a=corners[order],b=corners[(order+1)%8];
    svg.appendChild(svgNode('line',{x1:a[0],y1:a[1],x2:b[0],y2:b[1],stroke:'var(--fw-accent)','stroke-width':4,'stroke-linecap':'round'}));
    return svg;
  }
  function cuffSize(wrist,key){return key==='framework'?(wrist.size||.045):(wrist.railSize||.045);}
  function cuffSlotOf(wrist,spot){const n=cuffSlots(wrist);return Math.max(0,Math.min(n-1,Math.floor(spot.along/cuffShape(wrist).length*n)));}
  function cuffLabel(key){return key==='framework'?'FrameWork button':bracerName(key);}
  function cuffWhere(wrist,spot,rails=cuffRails(wrist)){return `${rails[spot.face].name} rail, slot ${cuffSlotOf(wrist,spot)+1} from the wrist`;}
  // Where everything goes if `key` is put on a rail's slot: an empty slot takes it, a button there
  // swaps places with it, and a button not yet on this Bracer is added. Every button's place is
  // written out, so nothing else moves. {change} or {error}.
  function cuffPlan(wrist,key,face,slot){
    const keys=cuffKeys(wrist),adding=!keys.includes(key);
    const placements=Object.fromEntries(keys.map(k=>[k,cuffSpot(wrist,k)]));
    const other=keys.find(k=>k!==key&&placements[k].face===face&&cuffSlotOf(wrist,placements[k])===slot);
    if(other&&adding)return {error:'That slot is taken. Choose an empty slot.'};
    if(other)placements[other]=placements[key];
    placements[key]={face,along:cuffAlong(wrist,slot),across:0};
    const rail=adding?[...(wrist.rail||[]),key]:wrist.rail,probe={...wrist,rail,placements};
    if(![key,...(other?[other]:[])].every(k=>cuffFree(placements[k],k,probe)))
      return {error:other?'Those two buttons do not fit in each other’s places at their sizes.':'There is no room there for this button at its size.'};
    return {change:adding?{rail,placements}:{placements},swap:other||''};
  }
  function cuffMove(native,wrist,key,face,slot){
    const plan=cuffPlan(wrist,key,face,slot);
    if(plan.error){setError(plan.error);return false;}
    native.wrist(plan.change);return true;
  }
  function cuffRemove(native,wrist,key){
    if(key==='framework'){native.wrist({frameworkButton:false});return;}
    const placements=Object.fromEntries(cuffKeys(wrist).filter(k=>k!==key).map(k=>[k,cuffSpot(wrist,k)]));
    native.wrist({rail:(wrist.rail||[]).filter(k=>k!==key),placements});
  }
  function fitCuff(native,wrist,key,value) {
    const next={...wrist,[key]:value,placements:{...(wrist.placements||{})}};
    const placed={};
    for(const id of cuffKeys(next)){
      const size=cuffSize(next,id),wanted=cuffSpot(next,id);
      const free=spot=>Object.keys(placed).every(other=>{
        const a=cuffPoint(spot,next),b=cuffPoint(placed[other],next);
        return Math.hypot(...a.map((v,i)=>v-b[i]))>=(size+cuffSize(next,other))*cuffShape(next).scale*.51-1e-9;
      });
      let best=wanted;
      if(!free(best)){
        const candidates=[];for(let face=0;face<8;face++)for(let slot=0;slot<cuffSlots(next);slot++){
          const spot={face,along:cuffAlong(next,slot),across:0};if(free(spot))candidates.push(spot);
        }
        const distance=spot=>{const a=cuffPoint(spot,next),b=cuffPoint(wanted,next);return Math.hypot(...a.map((v,i)=>v-b[i]));};
        candidates.sort((a,b)=>Math.round(distance(a)*1e9)-Math.round(distance(b)*1e9));best=candidates[0];
        if(!best){setError('No free slots at this size. Make the Bracer longer or wider, or remove a button.');return;}
      }
      placed[id]=best;
    }
    native.wrist({[key]:value,placements:{...next.placements,...placed}});
  }
  // Which way a button's artwork points in the layout, in degrees clockwise from up: its top on
  // the Bracer (cuffButtonFrame, with every rotation applied) seen from outside the arm, with the
  // wrist end where the layout puts it. The layout lists the rails Top first, which is the arm's
  // surface mirrored top to bottom, so each icon is turned as it looks on the arm itself.
  function cuffArtAngle(wrist,key){
    const {sub,dot,unit}=cuffMath,basis=cuffBasis(wrist),rails=cuffRails(wrist),spot=cuffSpot(wrist,key);
    const at=s=>cuffBodyPoint(cuffPoint(s,wrist),wrist,basis),{up}=cuffButtonFrame(spot,wrist,key,basis);
    const step=cuffShape(wrist).length/cuffSlots(wrist)/2,order=rails[spot.face].order;
    const rail=o=>rails.find(r=>r.order===((o%8)+8)%8).face;
    let right=unit(sub(at({...spot,along:spot.along+step}),at(spot)));
    if(wrist.hand!=='right')right=right.map(v=>-v);
    const top=unit(sub(at({...spot,face:rail(order+1)}),at({...spot,face:rail(order-1)})));
    const angle=Math.atan2(dot(up,right),dot(up,top))*180/Math.PI;
    return Math.abs(angle)<.5?0:Math.round(angle*10)/10;
  }
  function buttonArt(wrist,key){
    const art=key==='framework'?frameworkGlyph():glyph(bracerGlyph(key)),angle=cuffArtAngle(wrist,key);
    if(angle)art.style.transform=`rotate(${angle}deg)`;
    return art;
  }

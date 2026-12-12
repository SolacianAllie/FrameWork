  // What the PC Desktop capture is doing, in a few words.
  function pcDesktopState(status) {
    if (status.paired === false) return {kind:'off', text:'PC companion not installed'};
    if (status.error && !status.status) return {kind:'bad', text:'PC companion unreachable'};
    const pc = status.status, capture = pc.capture || {}, repair = pc.repair || {};
    if (repair.state === 'restarting') return {kind:'warn', text:'Restarting Steam on the PC… ' + (repair.message || '')};
    if (capture.state === 'stuck') return {kind:'bad', text:'PC Desktop capture is stuck'};
    if (repair.state === 'failed') return {kind:'bad', text:'Restart failed'};
    if (!pc.steam?.running) return {kind:'off', text:'Steam is not running on the PC'};
    return {kind:'good', text:capture.state === 'streaming' ? 'PC Desktop capture is running' :
      capture.state === 'starting' ? 'PC Desktop capture is starting' : 'PC Desktop capture is ready'};
  }
  function renderPcDesktop(status) {
    if (status.paired === false) {
      group('PC Companion', () => block(node('p', 'Steam on a Linux PC can leave the PC Desktop black after quickly ' +
        'restarting its desktop capture. The FrameWork PC companion watches for this and can fix it, and ' +
        'enables the PC streaming settings.'),
        node('p', 'On the streaming PC, run this from the FrameWork folder:', 'fw-muted'),
        node('p', 'bash pc/install-pc.sh steamos@frame', 'fw-code')));
      return;
    }
    if (!status.status) {
      group('PC Companion', () => {
        setting('Connection', node('span', 'Unreachable', 'fw-set-value'), String(status.error||'The PC companion has not reported its status yet.').replace(/^PC companion unreachable:\s*/, ''));
        if (!status.desktop) block(node('p', 'Make sure the PC is streaming to the Frame and its firewall allows TCP 47621.', 'fw-muted'));
      });
      return;
    }
    const pc = status.status, capture = pc.capture || {}, repair = pc.repair || {};
    if (pc.platform === 'windows') return;   // the capture that gets stuck is Linux's
    const stuck = capture.state === 'stuck';
    const restarting = repair.state === 'restarting';
    // One group: prevention first, then what the capture is doing and the way back from a hang.
    group('Desktop Capture', () => {
      switchSetting('Capture Protection', !!pc.prevention?.installed, enabled => tweakAction('set_desktop_fix', {enabled}),
        {aria:'Keep SteamVR Status from taking focus', hint:'Keeps SteamVR Status from taking focus, which hangs the capture.'});
      const state = pcDesktopState(status);
      setting('Capture', node('span', state.text.replace(/^PC Desktop capture is /, '').replace(/^./, c => c.toUpperCase()),
        'fw-pill fw-' + state.kind), state.text);
      if (repair.state === 'failed') block(node('p', 'Restart failed: ' + (repair.message || ''), 'fw-error'));
      if (stuck && !restarting) {
        block(node('p', (capture.reason || 'Steam stopped capturing the desktop') +
          '. Steam has to restart to recover: this closes Steam and SteamVR on the PC, starts them again, ' +
          'and briefly drops the VR Link connection.', 'fw-muted'));
        if (repairConfirm) actions(action('Cancel', () => { repairConfirm = false; render(); }),
          action('Restart Steam', () => { repairConfirm = false; tweakAction('repair_pc_desktop', {confirm:true}); }, 'fw-danger'));
        else actions(action('Restart Steam on PC', () => { repairConfirm = true; render(); }, 'fw-primary'));
      }
      const hangs = capture.hangs_detected || 0;
      setting('Stuck Captures', node('span', String(hangs), 'fw-set-value'), hangs ? 'In Steam\'s current log, last on ' +
        new Date(capture.last_hang * 1000).toLocaleString() : "None in Steam's current log.");
    });
  }
  // ---- Controls: the aux button, knocks and headset taps (framework/controls.py) ----
  const CONTROL_SLOTS = {
    aux:[['press_1', 'Press once'], ['press_2', 'Press twice'], ['press_3', 'Press three times'],
      ['press_4', 'Press four times'], ['press_5', 'Press five times'], ['long_press', 'Hold']],
    knocks:[['double', 'Knock twice'], ['triple', 'Knock three times']],
    taps:[['double', 'Tap twice'], ['triple', 'Tap three times']]};
  const KNOCK_KINDS = [['together', 'Controllers together', 'Knock the two controllers against each other'],
    ['surface', 'On a surface', 'Knock a controller on a desk, a wall or your leg'],
    ['headset', 'On the headset', 'Knock a controller lightly on the headset']];
  async function refreshScreens() {
    if(screensLoading || screensBusy || !visible || page!=='screens' || !screensEnabled())return;
    screensLoading=true;const reply=await call('screens_status');screensLoading=false;
    if(!visible || page!=='screens')return;
    screensStatus=reply.ok?reply.value:{error:reply.error||'Monitors unavailable'};
    const live=screensStatus.status||{};
    if(replyChanged('screens',[screensStatus.error,screensStatus.settings,screensStatus.closed,live.connected,live.steamvr_running,live.platform,live.phase,live.error,live.features,live.virtual_sessions,
      screensStatus.dock,screensStatus.dock_status,live.input?.desktop_control,
      (live.screens||[]).map(s=>[s.id,s.kind,s.visible,s.locked,s.mount,s.carried,s.width_m,s.curvature,s.pitch,s.roll,s.phase,s.error,s.resolution_current,s.resolution_modes,s.vertical_linked,s.vertical_bend])]))renderSoon();
  }
  async function screenAction(action,extra={}) {
    if(screensBusy)return;screensBusy=true;
    const reply=await call('screens_action',{action,...extra});screensBusy=false;
    if(!reply.ok){setError(reply.error||'Monitor control failed');return;}
    screensStatus={...screensStatus,...reply.value};error='';render();
  }
  async function desktopKeyboard(){const r=await call('desktop_keyboard',{on:true});if(!r.ok)setError(r.error);return r.ok;}
  function renderAccessibility() {
    block(node('p','Desktop tools stay on this wrist rail. Turn your wrist back to return to your modules.','fw-muted'));
    actions(action('Show Desktop Keyboard',desktopKeyboard),
      action('Hide Keyboard',()=>call('desktop_keyboard',{on:false})));
    group('Desktop keys',()=>{
      actions(...[['Backspace','Backspace'],['Enter','Enter'],['Tab','Tab'],['Escape','Escape'],['←','Left'],['↑','Up'],['↓','Down'],['→','Right']].map(([label,key])=>action(label,()=>call('desktop_key',{key}))));
    });
  }
  // The PC app's Monitors setup: this PC's capture service, SteamVR startup and default frame rate.
  // FrameBridge answers these on the PC (companion.py monitor_setup), so they work with the Frame away.
  let pcMonitors=null,pcMonitorsBusy=false,pcMonitorsAt=0;
  async function refreshPcMonitors(){
    if(pcMonitorsBusy)return;pcMonitorsBusy=true;pcMonitorsAt=Date.now();
    const reply=await call('pc_monitors_status');pcMonitorsBusy=false;
    pcMonitors=reply.ok?reply.value:{error:reply.error||'The PC companion is unavailable'};
    if(visible&&page==='screens'&&replyChanged('pcMonitors',pcMonitors))render();
  }
  async function changePcMonitors(change){
    if(pcMonitorsBusy)return;pcMonitorsBusy=true;render();
    const reply=await call('pc_monitors_set',change);pcMonitorsBusy=false;pcMonitorsAt=Date.now();
    if(reply.ok){pcMonitors=reply.value;error='';render();}
    else setError(reply.error||'The monitor setting could not be changed');
  }
  // Monitors is one switch: the Frame's module and this PC's capture service go on and off together
  // (off also stops its start with SteamVR), so nothing of Monitors runs while it is off. The switch
  // reads on while either part runs. Should the two ever disagree (an older setup, or a change that
  // failed), one row says which and puts it right.
  function monitorsSwitch(on, service, busy, apply, retry) {
    const known = typeof service?.enabled === 'boolean', running = on || service?.enabled === true;
    const needsPc = !running && !pcPaired();
    switchSetting('Monitors', running, apply, {aria:'Enable Monitors module', disabled:needsPc,
      hint:needsPc ? PC_APP_NEEDED : 'Your PC’s monitors in the headset: docking, controller input and tracking.'});
    if (!running) return false;
    if (known && service.enabled !== on) setting('PC Capture Service',
      action(on ? 'Start' : 'Stop', () => apply(on), '', busy), on ? 'Off, so Monitors cannot show this PC.' : 'Still on.');
    else if (!known) setting('PC Capture Service', action(busy ? 'Checking…' : 'Check PC', retry, '', busy),
      service?.error || 'Connect the paired PC to start its capture service.');
    return on;
  }
  async function setMonitorsOn(enabled){
    if(screensEnabled()!==enabled)await request('set_module_enabled',{module_id:'screens',enabled});
    if (typeof pcMonitors?.service?.enabled === 'boolean')
      await changePcMonitors({service:enabled});
  }
  function renderMonitorSetup(){
    if(!pcMonitorsBusy&&Date.now()-pcMonitorsAt>5000)refreshPcMonitors();
    leadGroup('Setup',()=>{
      const service=pcMonitors?.service&&!pcMonitors.service.error?pcMonitors.service:
        {error:pcMonitors?.service?.error||pcMonitors?.error||(pcMonitors?'':'Reading this PC’s capture service…')};
      if(!monitorsSwitch(screensEnabled(),service,pcMonitorsBusy,setMonitorsOn,refreshPcMonitors))return;
      // Monitors on means it starts with SteamVR (the PC keeps the two together); a line says so only
      // while that waits for SteamVR to close, or could not be set.
      const start=pcMonitors?.autostart;
      if(start&&(start.pending||start.error||start.available===false))setting('Start with SteamVR',
        node('span',start.error?'Not set':start.pending?'Waiting':'Unavailable','fw-set-value'),start.note||'');
      if(typeof pcMonitors?.default_fps==='number')setting('Default Frame Rate',segmented('Default monitor frame rate',
        [15,30,45,60,72,90,120,144].map(fps=>[fps,String(fps),fps+' FPS']),pcMonitors.default_fps,
        default_fps=>changePcMonitors({default_fps}),pcMonitorsBusy,true),
        'For monitors set to Auto. The headset and Steam streaming can lower it.',{stack:true});
    });
  }
  // ---- The PC's display arrangement (pc/desktop_layout.py), as KDE's and Windows' display settings
  // arrange it: drag a display beside another; it snaps to their edges and middles, and where it is
  // let go it lands touching one (never over one), as the outline shows while dragging. FrameBridge
  // answers on the PC, so it works with the Frame away. It is Monitors' preview, beside the
  // settings pane (`page` 'arrangement'); the two share FrameWork's monitor names and the chosen
  // monitor through frameworkShareMonitors (FrameBridge.shareMonitors). ----
  let desktopLayout=null,desktopLayoutBusy=false,desktopLayoutAt=0,desktopUndo=null,desktopSelected='',desktopDrag=null;
  let desktopNames=[],desktopShared='';
  const desktopPoll=setInterval(()=>{if(visible&&page==='arrangement'&&!desktopDrag&&Date.now()-desktopLayoutAt>4500)refreshDesktopLayout();},5000);
  // The settings pane's names for the monitors it shows, [[x, y], id, name], with where they are on the desktop.
  function desktopNamesFromStatus(){
    const live=screensStatus?.status?.screens||[],conf=screensStatus?.settings?.screens||[],names=[];
    // With SteamVR closed, a saved display of the PC's sits where KDE has it (screensStatus.closed).
    const closed=screensStatus?.status?.connected?null:screensStatus?.closed;
    const virtualOf=saved=>String(saved.source_id||'').startsWith('managed-virtual:');
    for(const kind of ['physical','virtual']){
      let n=0;
      for(const saved of conf){
        const item=closed?null:live.find(s=>s.id===saved.id);
        if(closed?virtualOf(saved)!==(kind==='virtual'):!item||(item.kind==='virtual')!==(kind==='virtual'))continue;
        n++;
        const at=closed?closed.displays?.find(d=>d.source&&d.source===saved.source_id)?.position:item.desktop_position;
        if(Array.isArray(at))names.push([at.slice(0,2),saved.id,(kind==='virtual'?'Virtual Monitor ':'Monitor ')+n]);
      }
    }
    return names;
  }
  function shareMonitors(){
    if(!desktopControls)return;
    const message=JSON.stringify({names:desktopNamesFromStatus(),selected:screensSelected||''});
    if(message===desktopShared)return;
    desktopShared=message;window.frameworkShareMonitors?.(message);
  }
  // From the other view: the names and choice (to the preview), or a display chosen on the map (to the settings).
  function receiveMonitors(raw){
    let value;try{value=JSON.parse(raw);}catch(_){return;}
    if(!value||typeof value!=='object')return;
    if(desktopPreview){
      if(Array.isArray(value.names))desktopNames=value.names.filter(n=>Array.isArray(n)&&Array.isArray(n[0])&&typeof n[1]==='string'&&typeof n[2]==='string');
      if(typeof value.selected==='string'&&value.selected!==screensSelected){
        screensSelected=value.selected;
        const at=desktopNames.find(n=>n[1]===value.selected)?.[0];
        const d=at&&desktopLayout?.displays?.find(e=>e.x===at[0]&&e.y===at[1]);if(d)desktopSelected=d.id;
      }
      if(visible&&page==='arrangement'&&!desktopDrag)render();
    }else if(desktopControls&&value.ask){desktopShared='';shareMonitors();
    }else if(desktopControls&&typeof value.selected==='string'&&value.selected&&value.selected!==screensSelected){
      screensSelected=value.selected;screensPickerOpen=false;screensResolutionOpen=false;
      if(visible&&page==='screens')render();
    }
  }
  async function refreshDesktopLayout(){
    if(desktopLayoutBusy)return;desktopLayoutBusy=true;desktopLayoutAt=Date.now();
    const reply=await call('pc_desktop_layout',{},10000);desktopLayoutBusy=false;
    desktopLayout=reply.ok?reply.value:{available:false,note:reply.error||'This PC’s displays could not be read',displays:[]};
    if(visible&&page==='arrangement'&&!desktopDrag&&replyChanged('desktop',desktopLayout))render();
  }
  async function arrangeDesktop(positions,undo){
    desktopLayoutBusy=true;
    // Shown where it was put at once; the reply is the arrangement as the system made it.
    for(const d of desktopLayout.displays){const p=positions.find(q=>q.id===d.id);if(p){d.x=p.x;d.y=p.y;}}
    render();
    const reply=await call('pc_desktop_arrange',{displays:positions},20000);
    desktopLayoutBusy=false;desktopLayoutAt=Date.now();
    if(reply.ok){desktopLayout=reply.value;desktopUndo=undo;error='';render();}
    else{setError(reply.error||'The displays could not be arranged');desktopLayoutAt=0;refreshDesktopLayout();}
  }
  // Rectangles [x0, y0, x1, y1]: over one another, or sharing part of an edge.
  const deskOverlap=(a,b)=>Math.min(a[2],b[2])>Math.max(a[0],b[0])&&Math.min(a[3],b[3])>Math.max(a[1],b[1]);
  const deskTouch=(a,b)=>((a[2]===b[0]||b[2]===a[0])&&Math.min(a[3],b[3])>Math.max(a[1],b[1]))||
    ((a[3]===b[1]||b[3]===a[1])&&Math.min(a[2],b[2])>Math.max(a[0],b[0]));
  function deskValid(rects){
    for(let i=0;i<rects.length;i++)for(let j=i+1;j<rects.length;j++)if(deskOverlap(rects[i],rects[j]))return false;
    const joined=new Set([0]),todo=[0];
    while(todo.length){const a=todo.pop();rects.forEach((r,b)=>{if(!joined.has(b)&&deskTouch(rects[a],r)){joined.add(b);todo.push(b);}});}
    return joined.size===rects.length;
  }
  // Where a display dragged to (x, y) lands: there, snapped to the others' edges and middles within
  // `snap`; and if that is over another or touches none, the nearest place touching one that is not.
  function deskPlace(displays,id,x,y,snap){
    const self=displays.find(d=>d.id===id),w=self.width,h=self.height,others=displays.filter(d=>d.id!==id);
    const rect=(d,px=d.x,py=d.y)=>[px,py,px+d.width,py+d.height];
    const snapTo=(value,targets)=>{let best=value,gap=snap;for(const t of targets){const g=Math.abs(t-value);if(g<gap){gap=g;best=t;}}return best;};
    const xs=others.flatMap(o=>[o.x+o.width,o.x-w,o.x,o.x+o.width-w,Math.round(o.x+o.width/2-w/2)]);
    const ys=others.flatMap(o=>[o.y+o.height,o.y-h,o.y,o.y+o.height-h,Math.round(o.y+o.height/2-h/2)]);
    const fits=(px,py)=>deskValid([rect(self,px,py),...others.map(o=>rect(o))]);
    const sx=Math.round(snapTo(x,xs)),sy=Math.round(snapTo(y,ys));
    const free=[sx,sy];
    if(fits(...free))return {at:free,free};
    let best=null,bestGap=Infinity;
    const clamp=(v,lo,hi)=>Math.max(lo,Math.min(hi,v));
    for(const o of others){
      const ay=Math.round(clamp(snapTo(y,ys),o.y-h+1,o.y+o.height-1)),ax=Math.round(clamp(snapTo(x,xs),o.x-w+1,o.x+o.width-1));
      for(const [px,py] of [[o.x+o.width,ay],[o.x-w,ay],[ax,o.y+o.height],[ax,o.y-h]]){
        const gap=Math.hypot(px-x,py-y);
        if(gap<bestGap&&fits(px,py)){best=[px,py];bestGap=gap;}
      }
    }
    return {at:best||[self.x,self.y],free};
  }
  function renderArrangement(){
    if(!desktopLayoutBusy&&!desktopDrag&&Date.now()-desktopLayoutAt>5000)refreshDesktopLayout();
    leadGroup('Arrangement',()=>{
      if(!desktopLayout){block(node('p','Reading this PC’s displays…','fw-muted'));return;}
      if(!desktopLayout.available||!desktopLayout.displays?.length){block(node('p',desktopLayout.note||'No displays found.','fw-muted'));return;}
      const displays=desktopLayout.displays.map(d=>({...d}));
      // FrameWork's names for the displays it shows (matched by where they are on the desktop).
      const named=new Map(desktopNames.map(([at,id,name])=>[at.join(','),{id,name}]));
      const known=d=>named.get(d.x+','+d.y);
      // Virtual displays FrameWork has not named (SteamVR off): numbered left to right.
      const virtuals=displays.filter(d=>d.kind==='virtual').sort((a,b)=>a.x-b.x||a.y-b.y).map(d=>d.id);
      const fallback=d=>d.kind==='virtual'?'Virtual display'+(virtuals.length>1?' '+(virtuals.indexOf(d.id)+1):''):d.name;
      if(!displays.some(d=>d.id===desktopSelected))desktopSelected=(displays.find(d=>known(d)?.id===screensSelected)||displays.find(d=>d.primary)||displays[0]).id;
      // The view: every display and room round them to drag into, as tall as the pane leaves room
      // for under the line below it.
      let x0=Math.min(...displays.map(d=>d.x)),y0=Math.min(...displays.map(d=>d.y));
      let x1=Math.max(...displays.map(d=>d.x+d.width)),y1=Math.max(...displays.map(d=>d.y+d.height));
      const widest=Math.max(...displays.map(d=>d.width)),tallest=Math.max(...displays.map(d=>d.height));
      x0-=widest*0.2;x1+=widest*0.2;y0-=tallest*0.3;y1+=tallest*0.3;
      // (The pane never scrolls: its padding and the line under the map come off its height.)
      const room=(content?.clientHeight||window.innerHeight||0)-120,across=(content?.clientWidth||window.innerWidth||0)-40;
      const shape=room>0&&across>0?Math.max(0.3,Math.min(1.1,room/across)):0.45;
      if((y1-y0)<(x1-x0)*shape){const grow=((x1-x0)*shape-(y1-y0))/2;y0-=grow;y1+=grow;}
      if((y1-y0)>(x1-x0)*shape){const grow=((y1-y0)/shape-(x1-x0))/2;x0-=grow;x1+=grow;}
      const vw=x1-x0,vh=y1-y0,u=vw/640;   // u: about a pixel of the drawing
      const svg=svgNode('svg',{viewBox:`${x0} ${y0} ${vw} ${vh}`,class:'fw-desk-map',role:'group',
        'aria-label':'Display arrangement: drag a display to move it'});
      svg.dataset.fwTouchDrag='';
      append(svg,svgNode('rect',{x:x0,y:y0,width:vw,height:vh,rx:10*u,fill:'var(--fw-surface-raised)'}));
      const ghost=svgNode('rect',{fill:'none',stroke:'var(--fw-accent)','stroke-width':2*u,'stroke-dasharray':`${6*u} ${4*u}`,rx:5*u,visibility:'hidden'});
      ghost.dataset.fwDeskGhost='';
      const pointerAt=event=>{const r=svg.getBoundingClientRect(),w=r.right-r.left,h=r.bottom-r.top;
        return w>0&&h>0?[x0+(event.clientX-r.left)/w*vw,y0+(event.clientY-r.top)/h*vh]:null;};
      const shapes=new Map();
      for(const d of displays){
        const label=known(d)?.name||fallback(d),selected=d.id===desktopSelected;
        const g=svgNode('g',{class:'fw-desk-display'+(selected?' fw-on':''),tabindex:'0',role:'button',
          'aria-label':`${label}, ${d.pixels[0]} × ${d.pixels[1]}`+(d.primary?', primary':'')+(selected?', selected':'')});
        g.dataset.fwDeskDisplay=d.id;g.style.cursor=desktopUnlocked&&desktopLayout.displays.length>1?'grab':'pointer';
        const box=svgNode('rect',{x:d.x+2*u,y:d.y+2*u,width:d.width-4*u,height:d.height-4*u,rx:6*u,
          fill:d.kind==='virtual'?'var(--fw-accent-soft)':'var(--fw-control)',
          stroke:selected?'var(--fw-accent)':'var(--fw-border)','stroke-width':(selected?2.5:1.2)*u});
        const size=Math.min(15*u,d.height*0.16,d.width/Math.max(6,label.length*0.62));
        const text=(dy,value,attributes)=>{const t=svgNode('text',{x:d.x+d.width/2,y:d.y+d.height/2+dy,'text-anchor':'middle',
          'dominant-baseline':'central',fill:'var(--fw-text)',...attributes});t.textContent=value;return t;};
        append(g,box,text(-size*0.55,label,{'font-size':size,'font-weight':700}),
          text(size*0.75,`${d.pixels[0]} × ${d.pixels[1]}`+(d.kind==='physical'&&known(d)?' · '+d.name:''),{'font-size':size*0.72,fill:'var(--fw-inactive)'}));
        if(d.primary)g.appendChild(text(d.height/2-size*0.95,'Primary',{'font-size':size*0.66,fill:'var(--fw-accent)','font-weight':700}));
        const choose=()=>{desktopSelected=d.id;const id=known(d)?.id;
          if(id&&id!==screensSelected){screensSelected=id;window.frameworkShareMonitors?.(JSON.stringify({selected:id}));}render();};
        g.addEventListener('keydown',event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault?.();choose();}});
        g.addEventListener('pointerdown',event=>{
          const at=pointerAt(event);if(event.button!==0||!at||desktopDrag||desktopLayoutBusy)return;
          desktopDrag={id:event.pointerId,display:d.id,x:event.clientX,y:event.clientY,from:at,moved:false,g,choose};
          svg.setPointerCapture?.(event.pointerId);event.stopPropagation?.();
        });
        shapes.set(d.id,g);svg.appendChild(g);
      }
      svg.appendChild(ghost);
      svg.addEventListener('pointermove',event=>{
        const drag=desktopDrag;if(!drag||event.pointerId!==drag.id)return;
        if(!drag.moved){if(Math.hypot(event.clientX-drag.x,event.clientY-drag.y)<4||displays.length<2||!desktopUnlocked)return;drag.moved=true;holdRender();drag.g.style.cursor='grabbing';}
        const at=pointerAt(event);if(!at)return;
        const d=displays.find(e=>e.id===drag.display),r=svg.getBoundingClientRect(),perPx=vw/Math.max(1,r.right-r.left);
        const place=deskPlace(displays,d.id,d.x+at[0]-drag.from[0],d.y+at[1]-drag.from[1],14*perPx);
        drag.to=place.at;
        drag.g.setAttribute('transform',`translate(${place.free[0]-d.x} ${place.free[1]-d.y})`);
        const landed=place.at[0]===place.free[0]&&place.at[1]===place.free[1];
        for(const [key,value] of Object.entries({x:place.at[0]+u,y:place.at[1]+u,width:d.width-2*u,height:d.height-2*u}))ghost.setAttribute(key,String(value));
        ghost.setAttribute('visibility',landed?'hidden':'visible');
      });
      const finish=(event,cancel)=>{
        const drag=desktopDrag;if(!drag||(event.pointerId!=null&&event.pointerId!==drag.id))return;
        desktopDrag=null;svg.releasePointerCapture?.(drag.id);
        if(!drag.moved){if(!cancel)drag.choose();return;}
        const d=displays.find(e=>e.id===drag.display);desktopSelected=d.id;
        if(!cancel&&drag.to&&(drag.to[0]!==d.x||drag.to[1]!==d.y)){
          const undo=displays.map(e=>({id:e.id,x:e.x,y:e.y}));
          const next=displays.map(e=>({id:e.id,x:e.id===d.id?drag.to[0]:e.x,y:e.id===d.id?drag.to[1]:e.y}));
          renderPending=false;releaseRender();arrangeDesktop(next,undo);return;
        }
        renderPending=true;releaseRender();
      };
      svg.addEventListener('pointerup',event=>finish(event,false));
      svg.addEventListener('pointercancel',event=>finish(event,true));
      svg.addEventListener('lostpointercapture',event=>finish(event,true));
      block(svg);
      const chosen=displays.find(d=>d.id===desktopSelected);
      const line=chosen?[known(chosen)?.name||fallback(chosen),chosen.kind==='virtual'?'virtual':'',`${chosen.pixels[0]} × ${chosen.pixels[1]}`,
        chosen.primary?'primary':'',`at ${chosen.x}, ${chosen.y}`].filter(Boolean).join(' · '):'';
      const undo=desktopUndo&&action('Undo',()=>{const back=desktopUndo;arrangeDesktop(back,null);},'',desktopLayoutBusy);
      setting(line,undo,desktopLayoutBusy?'Arranging…':displays.length<2?'Add a virtual monitor to arrange it beside this one.':
        !desktopUnlocked?'Unlock to drag a display beside another.':'Drag a display beside another: the pointer crosses where they meet.',{cls:'fw-desk-info'});
    });
  }
  // The headset's Monitors setup (once in Settings → General): the Frame's side, and the paired PC's
  // capture service through the Frame. Turned off here, the module (and this page) goes from the rail;
  // Settings → Panel → Modules turns it on again.
  function renderFrameMonitorSetup() {
    if (!monitorService && !monitorServiceBusy) refreshMonitorService();
    group('Setup', () => {
      monitorsSwitch(screensEnabled(), monitorService, monitorServiceBusy, async enabled => {
        if (screensEnabled() !== enabled) await request('set_module_enabled', {module_id:'screens', enabled});
        if (typeof monitorService?.enabled === 'boolean' && monitorService.enabled !== enabled) await setMonitorService(enabled);
      }, refreshMonitorService);
    });
  }
  // A display mode as KDE names it (3440x1440@120), as people read it: 3440 × 1440 · 120 Hz.
  function modeText(label){
    const m=/^(\d+)\s*[x×]\s*(\d+)(?:\s*@\s*(\d+(?:\.\d+)?))?/.exec(String(label||''));
    return m?`${m[1]} × ${m[2]}`+(m[3]?` · ${Math.round(Number(m[3]))} Hz`:''):String(label||'');
  }
  // Monitors' list: one line for each monitor FrameWork shows, or makes when SteamVR next starts,
  // with its size, refresh and frame rate, a star for the primary and a trash can to remove it.
  // Choosing a line opens that monitor's settings under the list.
  function monitorRow({name,detail,selected=false,select=null,controls=[]}){
    const text=append(node('span',null,'fw-set-text'),node('span',name,'fw-set-label'));
    if(detail)text.appendChild(node('span',detail,'fw-set-hint'));
    let pick=text;
    if(select){pick=action(null,select,'fw-monitor-pick');pick.appendChild(text);
      pick.setAttribute('aria-pressed',String(selected));pick.setAttribute('aria-label',name+(detail?', '+detail:''));}
    const row=append(node('div',null,'fw-set fw-monitor-row'+(selected?' fw-on':'')),pick);
    const list=controls.filter(Boolean);
    if(list.length)row.appendChild(append(node('span',null,'fw-set-control'),...list));
    return content.appendChild(row);
  }
  // A remove button that asks for a second tap; `key` names what it removes.
  function removeButton(key,label,run,disabled=false){
    const armed=screensRemoveArmed===key;
    return trashButton(label,()=>{
      clearTimeout(screensRemoveTimer);
      if(armed){screensRemoveArmed=null;run();return;}
      screensRemoveArmed=key;screensRemoveTimer=setTimeout(()=>{screensRemoveArmed=null;renderSoon();},4000);render();
    },disabled,armed);
  }
  function renderScreens() {
    const live=screensStatus?.status||{},connected=!!live.connected,closed=!connected;
    if (screensStatus && !screensStatus.error && closed && (!desktopControls || screensEnabled())) {
      if (live.steamvr_running) {
        const startup = pcMonitors?.autostart;
        const hint = startup?.note && (startup.pending || startup.error) ? startup.note :
          startup?.enabled === false ? 'Quit SteamVR normally, then start it again: Monitors starts with it.' :
          'Restart SteamVR normally so it can launch the FrameWork Monitors helper.';
        statusBanner('warn', 'SteamVR is running on the PC · waiting for Monitors', hint);
      } else {
        statusBanner('off', 'SteamVR is closed', 'Changes here apply when SteamVR next starts.');
      }
    }
    if (desktopControls) {
      renderMonitorSetup();
      shareMonitors();
      if (!screensEnabled()) return;
    } else renderFrameMonitorSetup();
    if(!screensStatus){block(node('p','Reading PC monitors…','fw-muted'));return;}
    if(screensStatus.error){block(node('p',screensStatus.error,'fw-error'));return;}
    const conf=screensStatus.settings||{},features=live.features||{};
    const streaming=conf.enabled&&live.streaming!==false;
    const windows=live.platform==='windows';   // the helper's own system: Windows capture asks no approval
    const current=new Map((live.screens||[]).map(s=>[s.id,s]));
    // With SteamVR closed, the saved monitors: changed here, they take effect when it next starts
    // (screensctl.configure saves them), all but what needs the monitors in view. The PC's service
    // adds what the list shows then (screensctl.closed_workspace): the PC's own displays, the ones
    // left out, and the virtual monitors still to be made.
    const away=closed?screensStatus.closed||{}:{};
    const kindOf=s=>current.get(s.id)?.kind||(String(s.source_id||'').startsWith('managed-virtual:')?'virtual':'physical');
    const monitors=(conf.screens||[]).filter(s=>closed||current.has(s.id));
    const savedLinks=screensStatus.links||[];
    if(!monitors.some(s=>s.id===screensSelected))screensSelected=monitors[0]?.id||null;
    shareMonitors();
    const name=id=>{
      const saved=monitors.find(s=>s.id===id),kind=saved&&kindOf(saved),same=monitors.filter(s=>kindOf(s)===kind);
      return saved?(kind==='virtual'?'Virtual Monitor ':'Monitor ')+(same.findIndex(s=>s.id===id)+1):'Unavailable monitor';
    };
    const sharingStopped=String(live.error||'').includes('permission revoked');
    if(connected || live.error)statusBanner(connected&&streaming&&!live.error?'good':'off',live.error?'Sharing stopped':!streaming?'Desktop sharing stopped':
      monitors.length+' '+(monitors.length===1?'monitor':'monitors'),
      sharingStopped?(windows?'Restart SteamVR on your PC to share your monitors again.':'Restart SteamVR on your PC, then approve screen sharing and mouse control.'):
        live.error||(!streaming?'Capture and monitor uploads are paused. Resume to return to your workspace.':''));
    const saved=monitors.find(s=>s.id===screensSelected),item=current.get(screensSelected)||{};
    const pending=(live.virtual_sessions||[]).some(s=>['starting','selecting-virtual-monitor','creating-virtual-monitor'].includes(s.phase));
    const savedVirtual=monitors.filter(s=>kindOf(s)==='virtual').length;
    const waiting=closed?Math.max(0,away.virtual_waiting??((conf.virtual_count||0)-savedVirtual)):0;   // made when SteamVR starts
    const virtuals=savedVirtual+waiting;
    const displays=away.displays||[],removedSources=away.removed||[];
    const primaryId=conf.primary_screen||monitors[0]?.id;
    const canRemove=closed||features.monitor_remove,canPrimary=closed||features.monitor_budget;
    const rate=s=>s.fps?s.fps+' FPS in VR':'Auto, '+(conf.fps||30)+' FPS in VR';
    // A saved monitor's size (and a display's refresh): as the helper shows it, or with SteamVR
    // closed, the size its virtual monitor is made at or the PC's display mode.
    const displayOf=s=>displays.find(d=>d.source&&d.source===s.source_id);
    const sizeOf=s=>{
      if(connected){const live=current.get(s.id)||{};
        return modeText(live.resolution_modes?.find(m=>m.id===live.resolution_current)?.label)||(live.width?`${live.width} × ${live.height}`:'');}
      if(kindOf(s)==='virtual'){const size=away.virtual_sizes?.[s.id]||[1920,1080];return `${size[0]} × ${size[1]}`;}
      const d=displayOf(s);
      return d?modeText(d.modes.find(m=>m.id===d.mode)?.label)||`${d.pixels[0]} × ${d.pixels[1]}`:'';
    };
    group('All Monitors',()=>{
      for(const s of monitors){
        const label=name(s.id),physical=kindOf(s)!=='virtual',d=physical&&displayOf(s);
        const detail=[sizeOf(s),rate(s),d?d.name:'',
          closed&&physical&&s.source_id&&displays.length&&!d&&!windows?'not connected':'',(connected?current.get(s.id)?.visible:s.visible)===false?'hidden':''].filter(Boolean).join(' · ');
        monitorRow({name:label,detail,selected:s.id===screensSelected,
          select:()=>{if(screensSelected!==s.id){screensSelected=s.id;screensResolutionOpen=false;render();}},
          controls:[canPrimary&&primaryStar(s.id===primaryId,label,'monitor',()=>screenAction('primary',{screen:s.id}),screensBusy),
            canRemove&&removeButton(s.id,'Remove '+label,()=>screenAction('remove',{screen:s.id,value:true}),screensBusy)]});
      }
      // Virtual monitors asked for while SteamVR was closed: made when it starts.
      for(let n=0;n<waiting;n++)monitorRow({name:'Virtual Monitor '+(savedVirtual+n+1),detail:'1920 × 1080 · Auto, '+(conf.fps||30)+' FPS in VR · made when SteamVR starts',
        controls:[removeButton('waiting-'+n,'Remove the new virtual monitor',()=>screenAction('virtual_cancel'),screensBusy)]});
      // The PC's displays FrameWork does not show yet, or that were removed (SteamVR closed).
      // Windows names its capture sources by device, so there only a first start's displays show.
      const shown=new Set(monitors.map(s=>s.source_id).filter(Boolean));
      const others=displays.filter(d=>d.source?!shown.has(d.source):windows&&!monitors.some(s=>kindOf(s)!=='virtual'));
      for(const d of others){
        const removed=!!d.source&&removedSources.includes(d.source);
        const note=removed?'Removed':!d.source?'Shown in VR when SteamVR starts':away.selection_pending?'Choose it in the sharing dialog when SteamVR starts':'Not shown in VR: use Choose Monitors';
        monitorRow({name:d.name,detail:[modeText(d.modes?.find(m=>m.id===d.mode)?.label)||`${d.pixels[0]} × ${d.pixels[1]}`,note].join(' · '),
          controls:[removed?action('Restore',()=>screenAction('restore',{value:d.source}),'fw-compact-action',screensBusy):
            d.source&&primaryStar(false,d.name,'monitor',()=>screenAction('primary',{value:d.source}),screensBusy)]});
      }
      const add = iconAction('add','Add Virtual Monitor',()=>screenAction('virtual_add'));
      add.disabled = screensBusy||pending||connected&&(!features.multiple_virtual||!streaming)||
        virtuals>=8||virtuals+monitors.filter(s=>kindOf(s)!=='virtual').length>=8;
      const choose = action(windows?'Restore Removed Monitors':'Choose Monitors…',()=>screenAction('select'),'',screensBusy);
      if(!monitors.length&&!waiting&&!others.length)setting('No Monitors Yet.',[add,choose]);
      else actions(node('span',null,'fw-spacer'),add,choose);
      if(windows&&live.selection_pending)block(node('p','Removed monitors return next time SteamVR starts.','fw-muted'));
    },'',false);
    if(pending)statusBanner('warn',windows?'Adding the new monitor':'Approve the new monitor',
      windows?'Windows is adding a virtual monitor to your desktop.':'Confirm the sharing dialog on your PC.');
    for(const session of live.virtual_sessions||[])if(session.error)block(node('p',session.error,'fw-error'));
    const linkedNow=item.linked_left||item.linked_right||item.linked_above||item.linked_below;
    const linked=!!(connected?linkedNow:saved&&savedLinks.some(edge=>edge.includes(saved.id)));
    if(saved)group(name(saved.id),()=>{
      switchSetting('Visible',!!saved.visible,on=>screenAction(on?'show':'hide',{screen:saved.id}),{disabled:screensBusy});
      if(features.workspace_visibility||closed){
        switchSetting('Keep Visible in Games',saved.pinned??conf.pinned??true,
          pinned=>screenAction('set',{screen:saved.id,settings:{pinned}}),
          {disabled:screensBusy,hint:'Keep this monitor floating when the Steam Dashboard closes.'});
        // Passthrough with monitors: Opaque Pass-Through (it shows streamed content), and SteamVR's
        // camera at the room's edge off: it is drawn over anything past the play area's edge, so a
        // monitor placed there vanished. Read from SteamVR, so the switch shows what is set.
        const room=appearance?.values;
        if(!appearance)refreshAppearance();
        const inPassthrough=!!room && room.passthrough_style===4 && room.passthrough_room_edge===false;
        switchSetting('Monitors in Passthrough',inPassthrough,async on=>{
          const reply=await call('set_appearance',{changes:on?{passthrough_style:4,passthrough_room_edge:false}:{passthrough_room_edge:true}});
          if(!reply.ok){setError(reply.error||'SteamVR refused the setting');refreshAppearance();return;}
          appearance=reply.value;
          if(on)await screenAction('set',{screen:saved.id,settings:{pinned:true}});
          else render();
        },{disabled:screensBusy||!room,hint:room?'Monitors stay in view past the play area’s edge. Turn passthrough on as usual.':
          appearance?'SteamVR settings are unavailable.':'Reading SteamVR settings…'});
      }
      if(item.input_error)block(node('p',item.input_error,'fw-error'));
      // Sizes: while SteamVR runs, the monitor's own; closed, a virtual monitor's size for when it is
      // made, or (KDE) the PC display's own modes.
      const display=closed&&kindOf(saved)!=='virtual'&&displayOf(saved);
      const modes=connected?(features.resolution?item.resolution_modes||[]:[]):kindOf(saved)==='virtual'?away.virtual_modes||[]:display?display.modes:[];
      const chosen=connected?item.resolution_current:kindOf(saved)==='virtual'?(away.virtual_sizes?.[saved.id]||[1920,1080]).join('x'):display?.mode;
      // A virtual monitor stands either way: its sizes for the way it stands now, and the other way
      // round (the same size turned, else the nearest the driver offers) where any are offered.
      const tall=mode=>Array.isArray(mode?.size)&&mode.size[1]>mode.size[0];
      const current=modes.find(mode=>mode.id===chosen);
      if(kindOf(saved)==='virtual'&&current&&modes.some(mode=>tall(mode)!==tall(current))){
        const turn=portrait=>{if(portrait===tall(current))return;
          const [w,h]=current.size,same=modes.find(mode=>mode.size[0]===h&&mode.size[1]===w);
          const other=same||modes.filter(mode=>tall(mode)===portrait).sort((a,b)=>Math.abs(a.size[0]*a.size[1]-w*h)-Math.abs(b.size[0]*b.size[1]-w*h))[0];
          if(other)screenAction('resolution',{screen:saved.id,value:other.id});};
        setting('Orientation',segmented('Monitor orientation',[[false,'Landscape'],[true,'Portrait']],tall(current),turn,screensBusy),'',{stack:true});
      }
      const shownModes=kindOf(saved)==='virtual'&&current?modes.filter(mode=>tall(mode)===tall(current)):modes;
      if(shownModes.length)dropdownSetting('Resolution','Screen resolution',
        modeText(modes.find(mode=>mode.id===chosen)?.label)||sizeOf(saved)||'—',screensResolutionOpen,
        ()=>{screensResolutionOpen=!screensResolutionOpen;render();},options=>{
          for(const mode of shownModes){const button=action(modeText(mode.label),()=>{screensResolutionOpen=false;screenAction('resolution',{screen:saved.id,value:mode.id});},mode.id===chosen?'fw-on':'',screensBusy);
            button.setAttribute('role','option');button.setAttribute('aria-selected',String(mode.id===chosen));options.appendChild(button);}
        });
      else if(closed)setting('Resolution',node('span','While SteamVR runs','fw-set-value'),'This display’s own sizes show once SteamVR finds it.');
      if(features.per_monitor_fps||closed) {
        // Stacked: nine choices across the card, and the live rates as one line under the label.
        const options=[[0,'Auto','Default ('+(conf.fps||30)+' FPS)'],[15,'15'],[30,'30'],[45,'45'],[60,'60'],[72,'72'],[90,'90'],[120,'120'],[144,'144']];
        const selected=Number(saved.fps||0);
        const rates=[`Cap ${item.fps_cap||Math.min(selected||conf.fps||30,live.headset_refresh_cap||144)} FPS`,
          item.source_fps?`source ${item.source_fps}`:'',
          typeof item.observed_upload_fps==='number'?`sending ${item.observed_upload_fps.toFixed(1)}`:''].filter(Boolean).join(' · ');
        const note=closed?'Applies when SteamVR starts.':rates+'. The headset and Steam streaming can lower it.';
        setting('Frame Rate',segmented('Monitor frame rate',options,selected,
          fps=>screenAction('set',{screen:saved.id,settings:{fps}}),screensBusy,true),
          note,{stack:true});
      }
      // Settings acknowledge the user's choice before the helper's next poll.
      // An older live sample must not immediately flip the switch back.
      const locked=!conf.arrange||!!saved.locked;
      // Size and shape, as the handles in VR set them.
      // Narrowest a monitor goes: what the running helper allows (older ones, 30 cm).
      const narrowest=connected?Number(features.min_width||0.3):0.15;
      setting('Size',slideControl('Monitor width',narrowest,8,0.05,Number(saved.width||2),v=>v.toFixed(2)+' m wide',
        value=>screenAction('set',{screen:saved.id,settings:{width:value}}),screensBusy),linked?'Linked monitors scale together.':'',{stack:true});
      setting('Curvature',slideControl('Monitor curvature',0,35,1,Math.round((saved.curvature||0)*100),v=>v+'%',
        value=>screenAction('set',{screen:saved.id,settings:{curvature:value/100}}),screensBusy||connected&&!features.curvature),'',{stack:true});
      const mount=saved.mount||'';
      if(!mount)setting('Tilt',slideControl('Monitor tilt',-90,90,1,Number(saved.pitch||0),v=>Math.round(v)+'°',
        pitch=>screenAction('set',{screen:saved.id,settings:{pitch}}),screensBusy||connected&&!features.orientation),'',{stack:true});
      setting('Opacity',slideControl('Monitor opacity',10,100,5,Math.round(Number(saved.opacity??1)*100),v=>v+'%',
        value=>screenAction('set',{screen:saved.id,settings:{opacity:value/100}}),screensBusy),'',{stack:true});
      // Seen only from in front: within this angle of straight ahead (as the Bracer's button is).
      if(features.view_angle||closed)setting('Viewing Angle',slideControl('Monitor viewing angle',10,90,5,Number(saved.view_angle??90),
        v=>v>=90?'Anywhere in front':'Within '+Math.round(v)+'°',view_angle=>screenAction('set',{screen:saved.id,settings:{view_angle}}),
        screensBusy),'Hidden from behind, and when you look at it from further to the side.',{stack:true});
      // Its lock: in the button row, or just inside a corner (locked, the lock is all that shows).
      if(features.lock_place||closed)setting('Lock Position',segmented('Monitor lock position',
        [['row','Button Row'],['top-left','Top Left'],['top-right','Top Right'],['bottom-left','Bottom Left'],['bottom-right','Bottom Right']],
        saved.lock_place||'row',lock_place=>screenAction('set',{screen:saved.id,settings:{lock_place}}),screensBusy,true),
        linked?'Linked monitors share it.':'',{stack:true});
      // Docked: carried on the Visor (it moves with your head) or a Bracer's hand (with that arm),
      // rather than standing in the room. In VR, while it's held, outlines on the Bracers show where
      // it can dock: let go on one. Undock beside its lock puts it back where it last stood in the room.
      if(features.mounting||closed){
        setting('Dock',segmented('Dock this monitor',[['','None'],['visor','Visor'],['left','Left Bracer'],['right','Right Bracer']],mount,
          value=>screenAction('set',{screen:saved.id,settings:{mount:value}}),screensBusy||linked&&!mount,true),
          linked?'Unlink it to dock it.':mount==='visor'?'Moves with your head.':mount?'Moves with that arm.':'',{stack:true});
        if(mount&&saved.mount_at){
          const at={x:0,y:0,z:0,yaw:0,pitch:0,roll:0,...saved.mount_at};
          const cmText=v=>Math.round(v*100)+' cm',deg=v=>Math.round(v)+'°';
          const place=(key,next,low,high)=>screenAction('set',{screen:saved.id,
            settings:{mount_at:{...at,[key]:Math.round(Math.max(low,Math.min(high,next))*1000)/1000}}});
          // Distance is how far out in front (the device looks along its −Z).
          for(const [label,key,step,low,high,shown,sign] of [['Across','x',.02,-3,3,cmText,1],['Up','y',.02,-3,3,cmText,1],
            ['Distance','z',.02,-3,3,cmText,-1],['Turn','yaw',5,-180,180,deg,1],['Tilt','pitch',5,-90,90,deg,1],['Roll','roll',5,-180,180,deg,1]])
            setting(label,stepControl(label,shown(at[key]*sign),()=>place(key,at[key]-step*sign,low,high),()=>place(key,at[key]+step*sign,low,high),
              {canLess:sign>0?at[key]>low+1e-6:at[key]<high-1e-6,canMore:sign>0?at[key]<high-1e-6:at[key]>low+1e-6,
               lessLabel:'less',moreLabel:'more'}));
        }else if(mount)block(node('p','It takes its place there when SteamVR next shows it.','fw-muted'));
      }
      if(features.monitor_linking||closed){
        setting('Link',action(linked?'Unlink Monitor':'Link Nearby Edges',()=>screenAction(linked?'unlink':'link',{screen:saved.id}),'',
          screensBusy||!linked&&(closed||!item.link_candidate)),
          linked?'Linked monitors move, scale and bend together.':closed?'Link monitors while SteamVR runs: their edges must meet.':
            item.link_candidate?'Joins this monitor to the one whose edge it touches.':'Move a monitor’s edge against another’s in VR to link them.');
      }
      if(connected){
        switchSetting('Lock placement',!!locked,on=>screenAction('lock',{screen:saved.id,value:on}),
          {disabled:screensBusy,hint:locked?'Unlock to move, resize or bend it in VR.':'Grab the top to move, a corner to resize, or a side to bend.'});
        if(!locked)block(node('p','Trigger + the grip in the button row below: move. Hold Grip to rotate or tilt. Stick: push/pull; Grip + stick sideways: turn. The eye hides '+(linkedNow?'this linked group.':'this monitor.')+' Click × twice to remove a monitor.','fw-muted'));
        block(node('p','Resize with the corner; nearby monitors snap to matching height. Pull past the snap to keep resizing. Pull a side grip toward you to bend, push to flatten.','fw-muted'));
      }
      if(connected && features.vertical_linking && item.vertical_linked)setting('Vertical bend',slideControl('Linked row inward bend',0,60,1,Number(item.vertical_bend||0),v=>Math.round(v)+'°',
        value=>screenAction('vertical_curve',{screen:saved.id,value}),screensBusy||locked),'Brings the outer top and bottom edges inward around the center of the stack.',{stack:true});
      if(item.error)block(node('p',item.error,'fw-error'));
      if(connected)block(node('p',live.input?.desktop_control?'Trigger to click · joystick to scroll.':windows?'Desktop control starts with the monitor’s capture.':
        'Approve pointer access in the PC sharing dialog to control desktop windows.','fw-muted'));
    });
    group('Workspace',()=>{
      switchSetting('Show all monitors',conf.visible!==false,on=>screenAction(on?'show':'hide'),{disabled:screensBusy||!conf.enabled});
      if(canPrimary&&monitors.length>1){
        setting('Secondary Limit',segmented('Secondary monitor FPS limit',[[15,'15'],[30,'30'],[60,'60'],...(!connected||features.secondary_fps_max>=144?[[90,'90'],[120,'120']]:[])],conf.secondary_fps||30,
          secondary_fps=>screenAction('budget',{settings:{secondary_fps}}),screensBusy),'The primary monitor (the star) gets the first share of the capture budget; the others are capped here.');
        const budget=live.rate_budget||{},transport=budget.transport||{};
        if(connected)block(node('p',`${budget.pixel_budget_mpps||1600} MP/s shared capture budget. Secondary cap: ${budget.secondary_fps_cap||conf.secondary_fps||30} FPS. `+
          (transport.measured?`Measured stream capacity: ${transport.measured_mbps} Mbit/s; safe ceiling: ${budget.stream_limit_mbps||transport.usable_mbps} Mbit/s. `:transport.note||'Awaiting measured connection capacity. ')+
          'Multi-Link does not automatically multiply this budget.','fw-muted'));
      }
      if(connected)actions(action(streaming?'Stop Desktop Sharing':'Resume Desktop Sharing',()=>screenAction(streaming?'pause':'resume'),streaming?'':'fw-on',screensBusy||!features.stream_pause),
        // Monitors keep their place in the playspace; after a new playspace or a reset they come
        // into view on their own, and this brings them there on demand.
        action('Bring In Front of Me',()=>screenAction('center_view'),'',screensBusy||!features.center_view||!monitors.length),
        action('Lock All',()=>screenAction('lock',{value:true}),'',screensBusy));
    });
  }

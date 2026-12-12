// The Bracer: layout, fit, the PC preview and its camera. Split from test_main_ui.mjs (roadmap I-4).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import vm from 'node:vm';
import { Element, descendants, find, flush, openTab, source } from './helpers/main_ui_dom.mjs';

test('PC Bracer view: a live preview laid out as on the arm, mirrored in the headset', async () => {
  const head = new Element('head'); const body = new Element('body');
  const document = {head, body, createElement: tag => new Element(tag), createElementNS: (_, tag) => new Element(tag),
    addEventListener() {}, removeEventListener() {}, documentElement:new Element('html'), currentScript:{src:'file:///fw/main_ui.js'}};
  const wrist = {on:true, hand:'left', place:'inner', size:0.045, rail:['home', 'cooling', 'diagnostics', 'customization', 'manage'],
    railSize:0.03, railStep:0.04, panelWidth:0.22, panelHeight:0.16, panelZoom:1, locked:true,
    bracerRadius:0.065, bracerLength:0.36, bracerScale:1, placements:{}};
  const state = {config:{modules:{control_strip:{enabled:true},dock_folders:{enabled:true,
    hide_grouped_icons:false,ignored_apps:[],root_members:[],folders:[],dock_gap:3,bar_gap:3}}},
    themes:[], candidates:[], recovered:false, panel_attachment:{available:true, attached:false},
    panel_state:{available:true, attached:false, stripDetached:false, stripDock:-1, stripSized:false, zoom:0.81, wrist,
      bracer:{on:true, tracked:true, shown:false, open:false, module:'', panel:false}}};
  const calls = [];
  const window = {FrameWorkDesktop:true, frameworkCall(payload) {
    const req = JSON.parse(payload);
    calls.push([req.action, req.arg]);
    const bracer = state.panel_state.bracer;
    if (req.action === 'panel_action' && req.arg.action === 'wristTest') {
      if ('open' in req.arg) Object.assign(bracer, {open:req.arg.open, module:req.arg.open ? bracer.module : ''});
      if ('page' in req.arg) Object.assign(bracer, {open:bracer.open || !!req.arg.page, module:req.arg.page});
      state.panel_state = {...state.panel_state, bracer:{...bracer}};
    }
    if (req.action === 'panel_action' && req.arg.action === 'wrist') {
      const {action, ...change} = req.arg;
      state.panel_state = {...state.panel_state, wrist:{...state.panel_state.wrist, ...change}};
    }
    queueMicrotask(() => window.FrameWorkUI?.receive(req.id, {ok:true, value:req.action === 'strip_status' ? {} : state}));
  }};
  // Short timers (the preview's slides) run when asked; long ones (request timeouts) never do.
  // The page's clock moves on with them, so waits measured with Date.now() end.
  const timers = new Map(); let timerId = 0, clock = Date.now();
  class FakeDate extends Date { static now() { return clock; } }
  const runTimers = async () => {
    for (let round = 0; round < 20 && timers.size; round++) {
      const due = [...timers.values()]; timers.clear();
      clock += Math.max(...due.map(timer => timer.ms));
      due.forEach(timer => timer.fn()); await flush();
    }
  };
  vm.runInNewContext(source, {window, document, setInterval:() => 1, clearInterval:() => {},
    setTimeout:(fn, ms = 0) => { const id = ++timerId; if (ms <= 1000) timers.set(id, {fn, ms}); return id; },
    clearTimeout:id => timers.delete(id), Date:FakeDate, Math, Promise, JSON});
  await flush();
  const panel = body.children.find(child => child.id === 'framework-main');
  window.FrameWorkUI.toggleMenu(); await flush(); await flush();
  const byLabel = label => find(panel, el => el.attributes.get('aria-label') === label);
  const lastTest = () => calls.findLast(call => call[0] === 'panel_action')?.[1];
  // The arm, in the preview (the Panel's own rail is still in the page, hidden).
  const stage = () => find(panel, el => el.className.split(' ').includes('fw-bracer-stage'));
  const arm = label => find(stage(), el => el.attributes.get('aria-label') === label);
  // The Panel's Settings has its Bracer tab on the PC too, as in the headset.
  byLabel('FrameWork settings').fire('click'); await flush();
  assert.ok(find(panel, el => el.dataset?.fwTab === 'manage:systems'));
  openTab(panel, 'manage:systems'); await flush();
  assert.ok(find(panel, el => el.dataset?.fwTab === 'systems:bracers'));
  window.FrameWorkUI.setView('bracer'); await flush(); await flush();
  assert.match(panel.className, /fw-bracer-view/);
  assert.match(panel.textContent, /On your left wrist/);
  // Retracted, as in the headset, but the whole layout still shows: the arm's buttons faintly, not pressable.
  assert.match(arm('Cooling').className, /fw-retracted/);
  const beforeRetracted = calls.length;
  arm('Cooling').fire('click'); await flush();
  assert.equal(calls.length, beforeRetracted, 'a retracted button does nothing');
  // Each rail is named on the model.
  const railNames = descendants(stage()).filter(el => el.tag === 'text').map(el => el.textContent);
  for (const name of ['Top', 'Outer', 'Bottom', 'Inner']) assert.ok(railNames.includes(name), name);
  assert.match(panel.textContent, /Facing: Top rail/, 'it opens facing the FrameWork button');
  const frameworkButton = () => find(panel, el => /^FrameWork button/.test(el.attributes.get('aria-label') || ''));
  frameworkButton().fire('click'); await flush(); await flush(); await flush();
  assert.deepEqual(lastTest(), {action:'wristTest', open:true});
  assert.doesNotMatch(arm('Cooling').className, /fw-retracted/);
  // The preview's panel is a live copy of the Bracer's page, which talks through this page.
  const frame = find(panel, el => el.tag === 'iframe');
  assert.match(frame.srcdoc, /fw-wrist-view/);
  const shown = [], received = [], childHead = new Element('head');
  const child = {FrameWorkUI:{wristShow:target => shown.push(target), receiveState() {}, heartbeat() {},
    receive:(id, reply) => received.push([id, reply])}};
  frame.contentWindow = child; frame.contentDocument = {head:childHead, createElement:tag => new Element(tag)};
  frame.fire('load');
  assert.equal(childHead.children[0].src, 'file:///fw/main_ui.js');
  assert.equal(child.frameworkPanel.wristView, true);
  assert.equal(child.frameworkPanel.wristSettings.hand, 'left');
  const menuCalls = calls.filter(call => call[0] === 'menu_state').length;
  child.frameworkCall(JSON.stringify({id:7, action:'menu_state', arg:{open:true}}));
  child.frameworkCall(JSON.stringify({id:8, action:'get_state', arg:{}}));
  await flush(); await flush();
  assert.deepEqual(received.map(([id]) => id), [7, 8]);
  assert.equal(calls.filter(call => call[0] === 'menu_state').length, menuCalls, "the Bracer's page does not open the Panel's menu");
  // An arm button opens its module in the preview and in the headset: the panel slides up out of
  // the arm once its page is drawn, at the Bracer's own Animation speed.
  const screen = () => find(panel, el => el.className.split(' ').includes('fw-bracer-screen'));
  assert.ok(!screen().classList.contains('fw-up'), 'closed: down in its slot');
  assert.equal(stage().style['--fw-bracer-anim'], '220ms');
  arm('Cooling').fire('click'); await flush(); await flush(); await flush();
  assert.ok(!screen().classList.contains('fw-up'), 'not up before its page is shown');
  await runTimers();
  assert.ok(screen().classList.contains('fw-up'));
  assert.deepEqual(lastTest(), {action:'wristTest', page:'cooling'});
  assert.equal(shown.at(-1), 'cooling');
  assert.equal(arm('Cooling').attributes.get('aria-pressed'), 'true');
  assert.match(panel.textContent, /Cooling is open; turn your wrist toward you/);
  assert.equal(find(panel, el => el.tag === 'iframe'), frame, 'the live panel is kept across renders');
  // Closed from the preview's own page (its module's close button).
  child.frameworkPanel.wristClose(); await flush(); await flush(); await flush();
  assert.deepEqual(lastTest(), {action:'wristTest', page:''});
  assert.ok(!screen().classList.contains('fw-up'));
  assert.equal(shown.at(-1), 'cooling', 'the page stays while the panel goes down');
  await runTimers();
  assert.equal(shown.at(-1), '');
  // Opened in the headset: the preview follows.
  state.panel_state = {...state.panel_state, bracer:{...state.panel_state.bracer, open:true, module:'diagnostics', panel:true}};
  window.FrameWorkUI.receiveState(state, true); await flush(); await runTimers();
  assert.equal(shown.at(-1), 'diagnostics');
  assert.ok(screen().classList.contains('fw-up'));
  assert.match(panel.textContent, /Diagnostics is open on its panel/);
  // Not mirrored: the preview alone (Behavior → On the PC).
  openTab(panel, 'bracer-primary:behavior'); await flush();
  const mirror = byLabel('Mirror in the Headset'); mirror.checked = false; mirror.fire('change'); await flush();
  const before = calls.length;
  arm('Apps').fire('click'); await flush(); await flush();
  assert.equal(calls.slice(before).filter(call => call[0] === 'panel_action').length, 0);
  // A change of module: down with the old page, up with the new one.
  assert.ok(!screen().classList.contains('fw-up'));
  assert.equal(shown.at(-1), 'diagnostics');
  await runTimers();
  assert.equal(shown.at(-1), 'home');
  assert.ok(screen().classList.contains('fw-up'));
  // Turning to the next rail by name.
  find(panel, el => el.attributes.get('aria-label') === 'Turn to the next rail').fire('click'); await flush();
  assert.match(panel.textContent, /Facing: Top Inner rail/);
  assert.equal(find(panel, el => el.tag === 'iframe'), frame);
  assert.ok(find(panel, el => el.dataset?.fwGroup === 'Module Panel'), 'its settings are the headset’s own');
  // SteamVR closed on the Frame: the preview still works, the buzz waits.
  state.panel_state = {...state.panel_state, bracer:null};
  window.FrameWorkUI.receiveState(state, true); await flush();
  assert.match(panel.textContent, /SteamVR is not running on the Frame/);
  assert.equal(find(panel, el => el.tag === 'button' && el.textContent === 'Buzz').disabled, true);
  // Back to the panel.
  window.FrameWorkUI.setView('panel'); await flush(); await flush();
  assert.doesNotMatch(panel.className, /fw-bracer-view/);
  assert.ok(!find(panel, el => el.tag === 'iframe'));
});

for (const role of ['controls', 'preview']) test(`PC ${role} separates Bracer settings and VR representation`, async () => {
  const head = new Element('head'), body = new Element('body');
  const document = {head, body, createElement: tag => new Element(tag), createElementNS: (_, tag) => new Element(tag),
    addEventListener() {}, removeEventListener() {}, documentElement:new Element('html')};
  const state = {config:{modules:{dock_folders:{enabled:true,root_members:[],folders:[]}, control_strip:{enabled:true},
    screens:{enabled:false}}}, themes:[], candidates:[], panel_attachment:{available:true,attached:false},
    panel_state:{available:true,attached:false,zoom:0.81,stripDetached:false,
      wrist:{on:true,hand:'left',rail:['home','cooling','manage'],bracerRadius:.065},
      bracer:{on:true,tracked:true,shown:true,open:true,module:'',panel:false}}};
  const calls = [], shared = [];
  const locks = [];
  // This PC's Monitors setup, as the companion keeps it: an older setup left the capture service on.
  const pcSetup = {service:true,autostart:false,pending:false,default_fps:30};
  const window = {FrameWorkDesktop:true,FrameWorkDesktopRole:role,frameworkShareMonitors:m=>shared.push(JSON.parse(m)),frameworkEditLock:m=>locks.push(JSON.parse(m)),frameworkCall(raw) {
    const req=JSON.parse(raw);calls.push(req);
    let value=state;
    if(req.action==='screens_service_status')value={enabled:true,running:true,note:'Enabled'};
    if(req.action==='license_text')value={text:req.arg.which==='license'?'GNU GENERAL PUBLIC LICENSE\nVersion 3':'# Third-party notices'};
    if(req.action==='screens_service_enabled')value={enabled:req.arg.enabled,running:true,note:'Quit SteamVR normally'};
    // As companion.py's monitor_setup: one change at a time.
    if(req.action==='pc_monitors_set'&&Object.keys(req.arg||{}).length!==1){
      queueMicrotask(()=>window.FrameWorkUI.receive(req.id,{ok:false,error:'Invalid monitor setup change'}));return;}
    if(req.action==='pc_monitors_set'){
      Object.assign(pcSetup,req.arg);
      if(typeof req.arg.service==='boolean')pcSetup.autostart=req.arg.service;
    }
    if(req.action==='set_module_enabled')state.config.modules[req.arg.module_id].enabled=req.arg.enabled;
    if(req.action==='pc_monitors_status'||req.action==='pc_monitors_set')value={
      service:{enabled:pcSetup.service,running:null,note:'Enabled for the next SteamVR session.'},
      autostart:{available:true,enabled:pcSetup.autostart,pending:pcSetup.pending,
        note:pcSetup.pending?'Quit SteamVR normally to apply this startup change, then start it again.':''},
      default_fps:pcSetup.default_fps};
    // This PC's displays: a wide monitor, and a virtual one to its right.
    const displays=[{id:'1',name:'DP-3',kind:'physical',x:0,y:0,width:3440,height:1440,pixels:[3440,1440],primary:true},
      {id:'2',name:'Virtual-FrameWork',kind:'virtual',x:3440,y:0,width:1920,height:1080,pixels:[1920,1080],primary:false}];
    if(req.action==='pc_desktop_layout')value={available:true,system:'kde',note:'',displays};
    if(req.action==='pc_desktop_arrange')value={available:true,system:'kde',note:'',
      displays:displays.map(d=>({...d,...req.arg.displays.find(p=>p.id===d.id)}))};
    queueMicrotask(()=>window.FrameWorkUI.receive(req.id,{ok:true,value}));
  }};
  // Its timers are run by hand, on a clock the test can move on.
  const intervals=[];let later=0;const Clock=class extends Date{static now(){return Date.now()+later;}};
  vm.runInNewContext(source,{window,document,setInterval:fn=>{intervals.push(fn);return 1;},clearInterval(){},setTimeout:()=>1,clearTimeout(){},Date:Clock,Math,Promise,JSON});
  await flush();window.FrameWorkUI.toggleMenu();await flush();
  const panel=body.children.find(child=>child.id==='framework-main');
  window.FrameWorkUI.setView('bracer');await flush();await flush();
  const stage=find(panel,el=>el.className.split(' ').includes('fw-bracer-stage'));
  const settings=find(panel,el=>el.attributes.get('aria-label')==='Enable the Left Bracer');
  assert.equal(!!stage,role==='preview');
  assert.equal(!!settings,role==='controls');
  window.FrameWorkUI.setView('panel');await flush();
  if(role==='preview'){
    // The Panel's preview is the headset's panel: its Settings → Bracers has the arm tiles, as the headset's does.
    window.FrameWorkUI.openPage('manage');await flush();await flush();
    openTab(panel,'manage:bracers');await flush();
    assert.equal(find(panel,el=>el.attributes.get('aria-label')==='Enable the Left Bracer')?.attributes.get('role'),'switch');
    assert.equal(find(panel,el=>el.attributes.get('aria-label')==='Edit the Left Bracer')?.attributes.get('aria-pressed'),'true');
    assert.ok(find(panel,el=>el.attributes.get('aria-label')==='Edit the Right Bracer'),'both arms');
    window.FrameWorkUI.setView('panel');await flush();
  }
  if(role==='controls') {
    // Buttons, Fit and Behavior, as the Bracers' are.
    assert.ok(find(panel,el=>el.dataset?.fwTab==='panel:buttons'));
    assert.ok(find(panel,el=>el.dataset?.fwGroup==='Icons'));
    assert.ok(!find(panel,el=>el.dataset.fwTab==='manage:general'),'Panel controls focus on panel settings');
    window.FrameWorkUI.openPage('manage');await flush();await flush();
    // The PC's Settings tab is one pane, with no tabs: it leaves out what Systems, PC App and
    // Updates already show.
    assert.ok(!find(panel,el=>el.dataset.fwTab?.startsWith('manage:')),'one pane');
    assert.ok(find(panel,el=>el.dataset?.fwGroup==='Interface'),'Interface is in the pane');
    for(const name of ['Modules','Monitors','About'])assert.ok(!find(panel,el=>el.dataset?.fwGroup===name),name+' is elsewhere');
    assert.ok(!find(panel,el=>el.className==='fw-head-title'),'no Settings title: the tab names it');
    // The modules are switched under Systems → Panel.
    window.FrameWorkUI.setView('panel');await flush();
    assert.ok(find(panel,el=>el.dataset?.fwGroup==='Modules'));
    assert.ok(find(panel,el=>el.attributes.get('aria-label')==='Enable Controls module'));
    window.FrameWorkUI.openPage('tweaks');await flush();
    assert.ok(!find(panel,el=>el.className==='fw-head-title'),'no Tweaks title');
    window.FrameWorkUI.openPage('manage');await flush();await flush();
    assert.doesNotMatch(panel.textContent,/set up in Systems/,'no note about where things are');
    // Monitors is one page: its setup group holds the Frame switch and this PC's own settings,
    // which the PC answers (pc_monitors_*), never the Frame (screens_service_*).
    window.FrameWorkUI.setView('screens');await flush();await flush();await flush();
    assert.ok(find(panel,el=>el.dataset?.fwGroup==='Setup'));
    assert.ok(find(panel,el=>el.attributes.get('aria-label')==='Enable Monitors module'));
    // One switch for Monitors: the module and this PC's capture service together. The module is off
    // but the service still runs (an older setup), so it reads on, and one row puts it right.
    const label=name=>find(panel,el=>el.attributes.get('aria-label')===name);
    const button=text=>find(panel,el=>el.tag==='button'&&el.textContent===text);
    assert.equal(label('Enable Monitors module').checked,true,'something of Monitors runs');
    assert.match(panel.textContent,/PC Capture ServiceStill on\./);
    assert.ok(!label('Start Monitors with SteamVR')&&!label('Default monitor frame rate'),'the module is off: no settings');
    button('Stop').fire('click');await flush();await flush();await flush();
    assert.deepEqual(calls.findLast(req=>req.action==='pc_monitors_set').arg,{service:false});
    assert.equal(label('Enable Monitors module').checked,false);
    assert.ok(!find(panel,el=>/PC Capture Service/.test(el.textContent)&&el.className==='fw-set-label'),'off: the switch alone');
    // On: the module and the service both; then its settings show, and no second switch.
    let switchMonitors=label('Enable Monitors module');switchMonitors.checked=true;switchMonitors.fire('change');
    for(let i=0;i<6;i++)await flush();
    assert.equal(state.config.modules.screens.enabled,true);assert.equal(pcSetup.service,true);
    window.FrameWorkUI.receiveState(state);await flush();await flush();
    assert.doesNotMatch(panel.textContent,/PC Capture Service/,'one switch');
    // Its start with SteamVR follows the switch (the PC keeps them together): no switch of its own,
    // and a line only while the change waits for SteamVR to close.
    assert.equal(pcSetup.autostart,true,'turning on the master switch also enables startup');
    assert.ok(!label('Start Monitors with SteamVR'),'no separate startup switch');
    assert.doesNotMatch(panel.textContent,/Start with SteamVR/);
    assert.ok(label('Default monitor frame rate'));
    // Waiting for SteamVR to close: the page's poll reads this PC's setup again after five seconds.
    pcSetup.pending=true;later+=6000;intervals.forEach(fn=>fn());for(let i=0;i<6;i++)await flush();
    assert.match(panel.textContent,/Start with SteamVRQuit SteamVR normally.*Waiting/);
    pcSetup.pending=false;
    // The companion changes capture and its SteamVR startup together.
    const before=calls.length;
    switchMonitors=label('Enable Monitors module');switchMonitors.checked=false;switchMonitors.fire('change');
    for(let i=0;i<8;i++)await flush();
    assert.deepEqual(calls.slice(before).filter(req=>req.action==='pc_monitors_set').map(req=>req.arg),[{service:false}]);
    assert.deepEqual(pcSetup,{service:false,autostart:false,pending:false,default_fps:30},'nothing left running');
    assert.equal(state.config.modules.screens.enabled,false);
    assert.doesNotMatch(panel.textContent,/Invalid monitor setup change/,'no change was refused');
    assert.ok(!calls.some(req=>req.action.startsWith('screens_service_')),'the PC app asks its own companion');
    // The arrangement is beside it, in the preview; the names it shows come from here.
    assert.ok(!find(panel,el=>el.dataset?.fwGroup==='Arrangement'),'the arrangement is the preview');
    assert.deepEqual(shared.at(-1),{names:[],selected:''});
    window.FrameWorkUI.shareMonitors(JSON.stringify({ask:true}));
    assert.deepEqual(shared.at(-1),{names:[],selected:''},'asked again, it says again');
  } else {
    assert.ok(find(panel,el=>el.attributes.get('aria-label')==='Apps'),'the preview returns to the full Panel');
    // As in the headset: its tabs, About its own; the modules under Panel, Monitors among them.
    window.FrameWorkUI.openPage('manage');await flush();await flush();
    for(const tab of ['general','systems','updates','about'])assert.ok(find(panel,el=>el.dataset.fwTab==='manage:'+tab));
    openTab(panel,'manage:systems');await flush();
    assert.deepEqual(descendants(panel).filter(el=>el.dataset?.fwTab?.startsWith('systems:')).map(el=>el.textContent),
      ['Panel','Bar','Bracers','Visor','Monitors']);
    assert.ok(!find(panel,el=>el.dataset.fwTab==='manage:system'),'System is part of General');
    assert.ok(find(panel,el=>el.className==='fw-head-title'),'the headset keeps its Settings title');
    openTab(panel,'manage:general');await flush();await flush();
    assert.ok(!find(panel,el=>el.attributes.get('aria-label')==='PC Capture Service'),'Monitors setup is in Monitors');
    openTab(panel,'manage:about');await flush();
    assert.ok(find(panel,el=>el.tag==='button'&&el.textContent==='Exit FrameWork'),'About: the version and Exit');
    // As the PC's About: the licence and notices, read from the installed copies, one at a time.
    assert.match(panel.textContent,/GNU General Public License, version 3 or later\. Copyright © 2026 ZoliSoft/);
    assert.match(panel.textContent,/github\.com\/ZoliSoft\/FrameWork/);
    find(panel,el=>el.tag==='button'&&el.textContent==='License').fire('click');await flush();await flush();
    assert.deepEqual(calls.findLast(req=>req.action==='license_text').arg,{which:'license'});
    assert.equal(find(panel,el=>el.className==='fw-notes fw-legal').children[0].textContent,'GNU GENERAL PUBLIC LICENSE Version 3','one flowing paragraph');
    find(panel,el=>el.tag==='button'&&el.textContent==='Third-Party Notices').fire('click');await flush();await flush();
    assert.equal(find(panel,el=>el.className==='fw-notes fw-legal').children[0].tag,'h4','a heading, its # dropped');
    assert.equal(find(panel,el=>el.className==='fw-notes fw-legal').textContent,'Third-party notices');
    find(panel,el=>el.tag==='button'&&el.textContent==='Third-Party Notices').fire('click');await flush();
    assert.ok(!find(panel,el=>el.className==='fw-notes fw-legal'),'a second click closes it');
    openTab(panel,'manage:panel');await flush();
    const monitorsModule=find(panel,el=>el.attributes.get('aria-label')==='Enable Monitors module');
    assert.ok(monitorsModule&&!monitorsModule.checked,'Monitors is switched on under Panel → Modules');
    assert.ok(!monitorsModule.disabled,'an older service that does not say whether a PC is paired: allowed');
    // No PC App paired with this Frame: Monitors can't work, so its switch is greyed out and says why.
    state.pc_desktop={stuck:false,paired:false};window.FrameWorkUI.receiveState(state);await flush();await flush();
    assert.ok(find(panel,el=>el.attributes.get('aria-label')==='Enable Monitors module').disabled);
    assert.match(panel.textContent,/Requires the FrameWork PC App on your streaming PC/);
    state.pc_desktop={stuck:false,paired:true};window.FrameWorkUI.receiveState(state);await flush();await flush();
    assert.ok(!find(panel,el=>el.attributes.get('aria-label')==='Enable Monitors module').disabled);
    assert.doesNotMatch(panel.textContent,/Requires the FrameWork PC App/);
    // The Monitors module holds its setup: the Frame's side and the PC's capture service.
    state.config.modules.screens.enabled=true;window.FrameWorkUI.receiveState(state);await flush();
    window.FrameWorkUI.openPage('screens');await flush();await flush();await flush();
    assert.ok(find(panel,el=>el.dataset?.fwGroup==='Setup'));
    assert.ok(calls.some(req=>req.action==='screens_service_status'),'the PC is asked through the Frame');
    // One switch: off turns the module and the PC's capture service off together.
    assert.doesNotMatch(panel.textContent,/PC Capture Service/,'no second switch');
    const master=find(panel,el=>el.attributes.get('aria-label')==='Enable Monitors module');
    assert.ok(master&&master.checked,'Monitors is on');
    master.checked=false;master.fire('change');for(let i=0;i<6;i++)await flush();
    assert.equal(calls.findLast(req=>req.action==='set_module_enabled').arg.enabled,false);
    assert.equal(calls.findLast(req=>req.action==='screens_service_enabled').arg.enabled,false);
    // Monitors' preview: this PC's displays where the desktop has them, dragged beside one another,
    // with the Frame away too and no rail; it asks the settings pane for FrameWork's names.
    window.FrameWorkUI.setView('screens');await flush();await flush();await flush();
    assert.match(panel.className,/fw-arrangement-view/);
    assert.deepEqual(shared.at(-1),{ask:true});
    window.FrameWorkUI.shareMonitors(JSON.stringify({names:[[[3440,0],'virtual-1','Virtual Monitor 1']],selected:''}));await flush();
    assert.ok(find(panel,el=>el.dataset?.fwGroup==='Arrangement'));
    let map=find(panel,el=>el.attributes.get('class')==='fw-desk-map');
    assert.ok(map,'the arrangement is drawn');
    const [vx,vy,vw,vh]=map.attributes.get('viewBox').split(' ').map(Number);
    map.getBoundingClientRect=()=>({left:0,top:0,right:vw,bottom:vh});   // a unit a pixel
    const px=(x,y)=>({clientX:x-vx,clientY:y-vy,pointerId:3});
    let virtual=find(map,el=>el.dataset?.fwDeskDisplay==='2');
    assert.match(virtual.attributes.get('aria-label'),/1920 × 1080/);
    assert.match(find(map,el=>el.dataset?.fwDeskDisplay==='1').textContent,/Primary/);
    // Locked to begin with (the PC app shows the lock in the preview's header): a drag moves nothing.
    assert.deepEqual(locks.at(-1),{view:'screens',unlocked:false,label:'the display arrangement'});
    const before=calls.filter(req=>req.action==='pc_desktop_arrange').length;
    virtual.fire('pointerdown',px(4400,540));map.fire('pointermove',px(-1000,700));map.fire('pointerup',{pointerId:3});await flush();
    assert.equal(calls.filter(req=>req.action==='pc_desktop_arrange').length,before,'locked: nothing moves');
    window.FrameWorkUI.toggleEditLock();await flush();
    assert.deepEqual(locks.at(-1),{view:'screens',unlocked:true,label:'the display arrangement'});
    map=find(panel,el=>el.attributes.get('class')==='fw-desk-map');
    map.getBoundingClientRect=()=>({left:0,top:0,right:vw,bottom:vh});
    virtual=find(map,el=>el.dataset?.fwDeskDisplay==='2');
    // To the wide monitor's left, a little off: it snaps to its edge and its middle.
    virtual.fire('pointerdown',px(4400,540));
    map.fire('pointermove',px(4400-5355,540+183));
    map.fire('pointerup',{pointerId:3});await flush();await flush();
    assert.deepEqual(calls.findLast(req=>req.action==='pc_desktop_arrange').arg,
      {displays:[{id:'1',x:0,y:0},{id:'2',x:-1920,y:180}]});
    // Let go over the monitor, it lands beside it (the nearest place that touches and overlaps none).
    map=find(panel,el=>el.attributes.get('class')==='fw-desk-map');
    map.getBoundingClientRect=()=>({left:0,top:0,right:vw,bottom:vh});
    const moved=find(map,el=>el.dataset?.fwDeskDisplay==='2');
    moved.fire('pointerdown',px(-960,720));
    map.fire('pointermove',px(400,720));
    map.fire('pointerup',{pointerId:3});await flush();await flush();
    const landed=calls.findLast(req=>req.action==='pc_desktop_arrange').arg.displays[1];
    assert.ok(landed.x===-1920||landed.x===3440||landed.y===1440||landed.y===-1080,JSON.stringify(landed));
    // Undo puts it back as it was before that.
    find(panel,el=>el.tag==='button'&&el.textContent==='Undo').fire('click');await flush();await flush();
    assert.deepEqual(calls.findLast(req=>req.action==='pc_desktop_arrange').arg,
      {displays:[{id:'1',x:0,y:0},{id:'2',x:-1920,y:180}]});
    // A click chooses a display, and says where it is.
    map=find(panel,el=>el.attributes.get('class')==='fw-desk-map');
    map.getBoundingClientRect=()=>({left:0,top:0,right:100,bottom:50});
    const count=calls.filter(req=>req.action==='pc_desktop_arrange').length;
    find(map,el=>el.dataset?.fwDeskDisplay==='1').fire('pointerdown',{clientX:60,clientY:25,pointerId:3});
    map.fire('pointerup',{pointerId:3});await flush();
    assert.equal(calls.filter(req=>req.action==='pc_desktop_arrange').length,count,'a click moves nothing');
    assert.match(panel.textContent,/DP-3 · 3440 × 1440 · primary · at 0, 0/);
    // Chosen on the map, a monitor FrameWork shows is chosen in the settings too.
    map=find(panel,el=>el.attributes.get('class')==='fw-desk-map');
    map.getBoundingClientRect=()=>({left:0,top:0,right:100,bottom:50});
    window.FrameWorkUI.shareMonitors(JSON.stringify({names:[[[-1920,180],'virtual-1','Virtual Monitor 1']],selected:''}));await flush();
    map=find(panel,el=>el.attributes.get('class')==='fw-desk-map');
    map.getBoundingClientRect=()=>({left:0,top:0,right:100,bottom:50});
    const named=find(map,el=>el.dataset?.fwDeskDisplay==='2');
    assert.match(named.textContent,/Virtual Monitor 1/);
    named.fire('pointerdown',{clientX:10,clientY:25,pointerId:4});map.fire('pointerup',{pointerId:4});await flush();
    assert.deepEqual(shared.at(-1),{selected:'virtual-1'});
    assert.match(panel.textContent,/Virtual Monitor 1 · virtual · 1920 × 1080 · at -1920, 180/);
    // Chosen in the settings, it is chosen on the map.
    window.FrameWorkUI.shareMonitors(JSON.stringify({names:[[[-1920,180],'virtual-1','Virtual Monitor 1'],[[0,0],'monitor-0','Monitor 1']],selected:'monitor-0'}));await flush();
    assert.match(panel.textContent,/Monitor 1 · 3440 × 1440 · primary/);
    // The Panel's preview: its lock (the same place) opens the rail to reordering.
    window.FrameWorkUI.setView('panel');await flush();await flush();
    assert.deepEqual(locks.at(-1),{view:'panel',unlocked:false,label:'module order'});
    window.FrameWorkUI.toggleEditLock();await flush();
    assert.deepEqual(locks.at(-1),{view:'panel',unlocked:true,label:'module order'});
    assert.ok(find(panel,el=>el.dataset?.fwPanelModule&&String(el.className).includes('fw-module-unlocked')),'rail modules can be dragged');
    window.FrameWorkUI.toggleEditLock();await flush();
    assert.deepEqual(locks.at(-1),{view:'panel',unlocked:false,label:'module order'});
  }
  window.FrameWorkUI.dispose();
});

test('PC Bracer preview orbits and rolls freely without changing the headset layout', async () => {
  const head=new Element('head'),body=new Element('body');
  const document={head,body,documentElement:new Element('html'),createElement:tag=>{const e=new Element(tag);e.clientWidth=600;return e;},
    createElementNS:(_,tag)=>new Element(tag),addEventListener(){},removeEventListener(){}};
  const wrist={on:true,hand:'left',rail:['home','manage'],size:.045,railSize:.03,
    bracerRadius:.065,bracerLength:.36,bracerScale:1,placements:{},locked:false,frameworkButton:true};
  const state={config:{modules:{dock_folders:{enabled:true,root_members:[],folders:[]},control_strip:{enabled:false}}},themes:[],candidates:[],
    panel_state:{available:true,wrist,wristSecondary:{...wrist,hand:'right'},
      bracer:{on:true,tracked:true,open:true,module:''},bracerSecondary:{on:true,tracked:true,open:true,module:''}}};
  const calls=[],window={FrameWorkDesktop:true,FrameWorkDesktopRole:'preview',frameworkCall(raw){
    const req=JSON.parse(raw);calls.push(req);queueMicrotask(()=>window.FrameWorkUI.receive(req.id,{ok:true,value:state}));
  }};
  vm.runInNewContext(source,{window,document,setInterval:()=>1,clearInterval(){},setTimeout:()=>1,clearTimeout(){},Date,Math,Promise,JSON});
  await flush();window.FrameWorkUI.toggleMenu();window.FrameWorkUI.setView('bracer');await flush();await flush();
  const panel=body.children.find(e=>e.id==='framework-main'),stage=()=>find(panel,e=>e.attributes.get('aria-label')==='Rotate Bracer preview');
  const geometry=()=>descendants(stage()).filter(e=>e.tag==='polygon').map(e=>e.getAttribute('points')).join('|');
  const original=geometry(),saved=JSON.stringify(state.panel_state.wrist),before=calls.filter(r=>r.action==='panel_action').length;
  assert.ok(original);stage().fire('pointerdown',{pointerId:22,clientX:100,clientY:100});
  stage().fire('pointermove',{pointerId:22,clientX:240,clientY:170});
  const rotated=geometry();assert.notEqual(rotated,original);
  const polygons=descendants(stage()).filter(e=>e.tag==='polygon'),artwork=descendants(stage()).filter(e=>e.tag==='button').map(e=>e.children[0]);
  for(let step=0;step<100;step++)stage().fire('pointermove',{pointerId:22,clientX:240+step,clientY:170+step});
  assert.deepEqual(new Set(descendants(stage()).filter(e=>e.tag==='polygon')),new Set(polygons),'rotation reuses all geometry');
  assert.deepEqual(descendants(stage()).filter(e=>e.tag==='button').map(e=>e.children[0]),artwork,'rotation never rebuilds glyphs or their gradients');
  for(const button of descendants(stage()).filter(e=>e.dataset.fwFacing==='false')){
    assert.equal(button.style.pointerEvents,'none');assert.equal(button.disabled,true);
  }
  stage().fire('pointerup',{pointerId:22});
  stage().fire('pointerdown',{pointerId:23,clientX:100,clientY:100});
  stage().fire('pointermove',{pointerId:23,clientX:160,clientY:100,shiftKey:true});
  assert.notEqual(geometry(),rotated);stage().fire('pointercancel',{pointerId:23});
  const rolled=geometry();stage().fire('keydown',{key:'ArrowLeft'});assert.notEqual(geometry(),rolled);
  find(panel,e=>e.tag==='button'&&e.textContent==='Reset View').fire('click');assert.equal(geometry(),original);
  // Turned half over, the Bottom rail faces you: it is the one marked and named, and the Top rail
  // it was aimed at sits behind, dashed, never outlined where the near rail is (user report, beta.5).
  const facingText=()=>find(panel,e=>e.className==='fw-cuff-facing').textContent;
  assert.equal(facingText(),'Facing: Top rail');
  for(let i=0;i<30;i++)stage().fire('keydown',{key:'ArrowDown'});
  assert.equal(facingText(),'Facing: Bottom rail');
  const marked=descendants(stage()).filter(e=>e.tag==='polygon'&&e.getAttribute('stroke-opacity')==='.8');
  assert.equal(marked.length,1);assert.equal(marked[0].getAttribute('stroke-dasharray'),'','the marked rail is on the near side');
  assert.deepEqual(descendants(stage()).filter(e=>e.tag==='text'&&e.getAttribute('fill')==='var(--fw-accent)').map(e=>e.textContent),['Bottom']);
  assert.ok(descendants(stage()).some(e=>e.tag==='polygon'&&e.getAttribute('stroke-dasharray')==='3 4'),'the far side is dashed');
  find(panel,e=>e.tag==='button'&&e.textContent==='Reset View').fire('click');assert.equal(geometry(),original);
  assert.equal(JSON.stringify(state.panel_state.wrist),saved);
  assert.equal(calls.filter(r=>r.action==='panel_action').length,before,'camera gestures issue no headset commands');
  window.FrameWorkUI.dispose();
});

test('headset Bracer opens fit and editing controls without a nested live preview', async () => {
  const head=new Element('head'),body=new Element('body');
  const document={head,body,documentElement:new Element('html'),createElement:tag=>new Element(tag),
    createElementNS:(_,tag)=>new Element(tag),addEventListener(){},removeEventListener(){}};
  const calls=[],wrist={on:true,hand:'left',rail:['home'],bracerRadius:.065,bracerLength:.36,bracerScale:1,locked:true};
  const state={config:{modules:{dock_folders:{enabled:true,root_members:[],folders:[]},control_strip:{enabled:false}}},themes:[],candidates:[]};
  const window={frameworkPanel:{wristSettings:wrist,wrist:change=>calls.push(change)},frameworkCall(raw){
    const r=JSON.parse(raw);queueMicrotask(()=>window.FrameWorkUI.receive(r.id,{ok:true,value:state}));
  }};
  vm.runInNewContext(source,{window,document,setInterval:()=>1,clearInterval(){},setTimeout:()=>1,clearTimeout(){},Date,Math,Promise,JSON});
  await flush();window.FrameWorkUI.toggleMenu();window.FrameWorkUI.openPage('manage');await flush();await flush();
  const panel=body.children.find(e=>e.id==='framework-main'),byLabel=name=>find(panel,e=>e.attributes.get('aria-label')===name);
  openTab(panel,'manage:bracers');await flush();
  assert.ok(byLabel('Bracer layout'),'the layout comes first');
  openTab(panel,'bracer-primary:fit');await flush();
  assert.ok(byLabel('Overall Scale'));assert.ok(byLabel('Along the Arm'));
  assert.ok(!find(panel,e=>e.className.split(' ').includes('fw-bracer-stage')));
  assert.ok(!find(panel,e=>e.tag==='iframe'),'the headset does not render an extra preview page');
  // Keyboard settings live together in Customization.
  assert.ok(!byLabel('Across')&&!find(panel,e=>e.tag==='button'&&e.textContent==='Reset Keyboard Place'),'no keyboard in Bracer Fit');
  openTab(panel,'manage:systems');await flush();
  assert.ok(!find(panel,e=>e.dataset?.fwTab==='systems:keyboard'),'no Systems → Keyboard');
  // Use FrameWork Keyboard first: off, the rest is hidden.
  window.FrameWorkUI.openPage('customization');await flush();await flush();openTab(panel,'customization:keyboard');await flush();
  assert.ok(byLabel('Use FrameWork Keyboard'),'which keyboard comes first');
  assert.ok(!byLabel('Across')&&!byLabel('Keep Keyboard Open'),'off: nothing else');
  state.config.modules.customization={enabled:false,keyboard:{takeover:true,layout:'75',bracer_layout:''}};
  window.FrameWorkUI.receive(0,{ok:true,value:state});window.FrameWorkUI.openPage('customization');await flush();await flush();
  // Steam places every keyboard (its own handle moves it): no Bracer places and no Move; a size.
  assert.ok(!byLabel('Across')&&!find(panel,e=>e.textContent==='In the Room'),'no Bracer keyboard places');
  assert.ok(!find(panel,e=>e.tag==='button'&&e.textContent==='Move Keyboard'),'no Move');
  assert.equal(Number(byLabel('Keyboard size').value),100);
  byLabel('Keep Keyboard Open').checked=true;byLabel('Keep Keyboard Open').fire('change');
  assert.equal(JSON.stringify(calls.at(-1)),'{"keyboardKeep":true,"bracer":"primary"}');
  const sizeCalls=[];const frameworkCall=window.frameworkCall;
  window.frameworkCall=raw=>{const r=JSON.parse(raw);if(r.action==='set_keyboard_theme')sizeCalls.push(r.arg);return frameworkCall(raw);};
  byLabel('Keyboard size').value='150';byLabel('Keyboard size').fire('change');await flush();
  window.frameworkCall=frameworkCall;
  assert.deepEqual(sizeCalls.at(-1),{changes:{size:150}});
  window.FrameWorkUI.openPage('manage');await flush();await flush();
  openTab(panel,'manage:bracers');await flush();
  openTab(panel,'bracer-primary:behavior');await flush();
  assert.ok(!find(panel,e=>e.dataset?.fwGroup==='On the PC')&&!byLabel('Mirror in the Headset'),'On the PC is the PC App’s alone');
  // Editing by hand is the lock: closed, then opened.
  const editing=byLabel('Unlock the Bracer');assert.equal(editing.getAttribute('aria-pressed'),'true');editing.fire('click');
  assert.equal(calls.at(-1).locked,false);
  window.FrameWorkUI.dispose();
});

test('Bracer layout: named rails, choose then place, drag to swap, add and remove, and an independent second arm', async () => {
  const head=new Element('head'),body=new Element('body');
  const document={head,body,documentElement:new Element('html'),createElement:tag=>{const e=new Element(tag);e.clientWidth=600;return e;},
    createElementNS:(_,tag)=>new Element(tag),addEventListener(){},removeEventListener(){}};
  const primary={on:true,hand:'left',rail:['home','manage'],size:.045,railSize:.03,railStep:.04,
    bracerRadius:.065,bracerLength:.36,bracerScale:1,placements:{},locked:false,frameworkButton:true};
  const state={config:{modules:{dock_folders:{enabled:true,root_members:[],folders:[]},control_strip:{enabled:false}}},themes:[],candidates:[],
    panel_state:{available:true,wrist:primary,wristSecondary:{...primary,on:false,hand:'right',frameworkButton:false,placements:{}},
      bracer:{on:true,tracked:true,open:true,module:''},bracerSecondary:{on:false,tracked:true,open:true,module:''}}};
  const calls=[];
  const window={FrameWorkDesktop:true,FrameWorkDesktopRole:'controls',frameworkCall(raw){
    const r=JSON.parse(raw);calls.push(r);
    if(r.action==='panel_action'&&r.arg.action==='wrist'){
      const {action,bracer,...change}=r.arg,key=bracer==='secondary'?'wristSecondary':'wrist';state.panel_state[key]={...state.panel_state[key],...change};
    }
    if(r.action==='set_bracer_rail_order')state.config.modules.dock_folders.bracer_rail_order=r.arg.order;
    if(r.action==='set_primary_bracer')state.config.modules.dock_folders.primary_bracer=r.arg.hand;
    // FrameWork's icon, as the service reads native/framework.svg (framework/app_icon.py).
    const icon=['svg',{viewBox:'0 0 64 64'},[['path',{d:'M8 8H56V56H8Z',fill:'#30b9ff'},[]]]];
    queueMicrotask(()=>window.FrameWorkUI.receive(r.id,{ok:true,value:r.action==='framework_icon'?icon:state}));
  }};
  vm.runInNewContext(source,{window,document,setInterval:()=>1,clearInterval(){},setTimeout:()=>1,clearTimeout(){},Date,Math,Promise,JSON});
  await flush();window.FrameWorkUI.toggleMenu();window.FrameWorkUI.setView('bracer');await flush();await flush();
  const panel=body.children.find(e=>e.id==='framework-main'),byLabel=name=>find(panel,e=>e.attributes.get('aria-label')===name);
  const cell=prefix=>find(panel,e=>e.className.split(' ').includes('fw-cuff-cell')&&e.getAttribute('aria-label').startsWith(prefix));
  const wristCalls=()=>calls.filter(r=>r.action==='panel_action'&&r.arg.action==='wrist').length;
  // Rails are named for where they face; Apps starts beside the FrameWork button.
  assert.equal(cell('Apps: ').getAttribute('aria-label'),'Apps: Top rail, slot 2 from the wrist');
  assert.equal(cell('FrameWork button: ').getAttribute('aria-label'),'FrameWork button: Top rail, slot 1 from the wrist');
  // Its mark is FrameWork's icon file, asked for once and drawn when it comes.
  await flush();await flush();
  assert.equal(calls.filter(r=>r.action==='framework_icon').length,1);
  const mark=find(cell('FrameWork button: '),e=>e.tag==='svg');
  assert.match(mark.getAttribute('class'),/fw-framework-icon/);
  assert.equal(mark.children[0].getAttribute('d'),'M8 8H56V56H8Z');
  assert.equal(mark.children[0].getAttribute('fill'),'var(--fw-icon-blue,#30b9ff)');
  // Choose Apps (its options open under its rail, with no 'Selected:' row), then an empty slot:
  // it moves there and every other button keeps its place.
  cell('Apps: ').fire('click');await flush();
  assert.equal(cell('Apps: ').getAttribute('aria-pressed'),'true');
  assert.ok(byLabel('Apps rotation'));assert.doesNotMatch(panel.textContent,/Selected:|is selected/);
  cell('Move Apps to Bottom rail, slot 5 from the wrist').fire('click');await flush();await flush();
  let placements=state.panel_state.wrist.placements;
  assert.equal(placements.home.face,3);assert.ok(Math.abs(placements.home.along-4.5*.36/7)<1e-5);assert.equal(placements.home.across,0);
  assert.equal(placements.framework.face,7);assert.equal(placements.manage.face,7);
  assert.equal(cell('Apps: ').getAttribute('aria-label'),'Apps: Bottom rail, slot 5 from the wrist');
  // Dragging Apps onto Settings swaps the two.
  const board=byLabel('Bracer layout'),cells=descendants(board).filter(e=>e.className.split(' ').includes('fw-cuff-cell'));
  cells.forEach((c,i)=>c.getBoundingClientRect=()=>({left:(i%7)*40,top:Math.floor(i/7)*40,width:40,height:40}));
  const centre=c=>{const r=c.getBoundingClientRect();return {clientX:r.left+20,clientY:r.top+20};};
  const apps=cell('Apps: '),settings=cell('Settings: ');
  board.fire('pointerdown',{pointerId:7,target:apps,...centre(apps)});
  board.fire('pointermove',{pointerId:7,...centre(settings)});
  assert.match(settings.className,/fw-swap/,'a button under the pointer is marked for a swap');
  board.fire('pointerup',{pointerId:7,...centre(settings)});await flush();await flush();
  placements=state.panel_state.wrist.placements;
  assert.equal(placements.home.face,7);assert.equal(placements.manage.face,3);
  // Where a button has no room (large buttons beside the FrameWork button), nothing is written.
  byLabel('Large module buttons').fire('click');await flush();await flush();
  assert.equal(state.panel_state.wrist.railSize,.06);
  cell('Settings: ').fire('click');await flush();
  const count=wristCalls();
  cell('Move Settings to Top Inner rail, slot 1 from the wrist').fire('click');await flush();
  assert.equal(wristCalls(),count,'no room: nothing is written');
  assert.match(panel.textContent,/no room there/);
  // Artwork rotation, for all buttons and the selected one, leaves places alone.
  byLabel('All Button Rotation').value='90';byLabel('All Button Rotation').fire('change');await flush();await flush();
  byLabel('Settings rotation').value='45';byLabel('Settings rotation').fire('change');await flush();await flush();
  assert.equal(state.panel_state.wrist.buttonRotation,90);assert.equal(state.panel_state.wrist.buttonRotations.manage,45);
  assert.equal(state.panel_state.wrist.placements.manage.face,3,'artwork rotation leaves placement alone');
  byLabel('Large Framework button').fire('click');await flush();await flush();
  assert.equal(state.panel_state.wrist.size,.06,'Large launcher sizing applies with a safe slot layout');
  // Adding: with nothing chosen, an empty slot offers what is not on the Bracer yet (each with what
  // it does), and puts the one pressed there; the trash can takes it off again.
  cell('Settings: ').fire('click');await flush();
  assert.ok(!find(panel,e=>e.className==='fw-cuff-drawer'),'pressed again, it is put down');
  const empty=find(panel,e=>e.className.split(' ').includes('fw-cuff-cell')&&e.getAttribute('aria-label').startsWith('Add a button: '));
  const slot=empty.getAttribute('aria-label').replace('Add a button: ','');
  empty.fire('click');await flush();
  assert.equal(cell('Add a button: '+slot).getAttribute('aria-expanded'),'true');
  assert.ok(!byLabel('Add Apps'),'only what is not on the Bracer is offered');
  const lock=find(panel,e=>e.attributes.get('aria-label')?.startsWith('Add Edit / Lock Bracer: Toggle editing'));
  assert.match(lock.title,/Toggle editing/,'a tooltip says what it does');
  assert.ok(find(panel,e=>e.attributes.get('aria-label')?.startsWith('Add Screenshot: ')),'Controls actions are offered too');
  assert.ok(find(panel,e=>e.attributes.get('aria-label')?.startsWith('Add PC Keyboard: ')),'PC Keyboard to Frame is offered');
  assert.ok(!find(panel,e=>e.attributes.get('aria-label')?.startsWith('Add Type on PC')),'Type on PC is the keyboard’s own key now');
  lock.fire('click');await flush();await flush();
  assert.ok(state.panel_state.wrist.rail.includes('bracer_lock'));
  assert.equal(cell('Edit / Lock Bracer: ').getAttribute('aria-label'),'Edit / Lock Bracer: '+slot,'it goes where it was asked for');
  cell('Edit / Lock Bracer: ').fire('click');await flush();
  byLabel('Remove Edit / Lock Bracer').fire('click');await flush();await flush();
  assert.ok(!state.panel_state.wrist.rail.includes('bracer_lock'));
  // Fit: body, position, handle and saved position on one page.
  openTab(panel,'bracer-primary:fit');byLabel('Overall Scale').value='1.5';byLabel('Overall Scale').fire('change');await flush();await flush();
  assert.equal(state.panel_state.wrist.bracerScale,1.5);
  byLabel('Elbow Flare').value='.055';byLabel('Elbow Flare').fire('change');await flush();await flush();
  assert.equal(state.panel_state.wrist.bracerFlare,.055);assert.equal(state.panel_state.wrist.bracerRadius,.065);
  byLabel('Handle Along Arm').value='.75';byLabel('Handle Along Arm').fire('change');await flush();await flush();
  assert.equal(state.panel_state.wrist.handleAlong,.75);
  // The handle's rail: the page's own list (a <select> cannot open in the headset), Bottom Inner by default.
  assert.ok(!descendants(panel).some(el=>el.tag==='select'),'no native select popups');
  const railPicker=()=>byLabel('Handle Rail: choose a rail');
  assert.match(railPicker().textContent,/^Bottom Inner \(default\)/);
  railPicker().fire('click');await flush();
  find(panel,e=>e.attributes.get('role')==='option'&&e.textContent==='Outer').fire('click');await flush();await flush();
  assert.equal(state.panel_state.wrist.handleFace,5);
  assert.match(railPicker().textContent,/^Outer/);assert.ok(!find(panel,e=>e.attributes.get('role')==='option'),'the list closes');
  railPicker().fire('click');await flush();
  find(panel,e=>e.attributes.get('role')==='option'&&e.textContent==='Bottom Inner (default)').fire('click');await flush();await flush();
  assert.equal(state.panel_state.wrist.handleFace,-1,'the default follows the fit');
  // The second Bracer keeps its own everything.
  assert.equal(byLabel('Enable the Right Bracer').checked,false);
  byLabel('Edit the Right Bracer').fire('click');await flush();
  assert.match(panel.textContent,/The Right Bracer is off/);
  const enable=byLabel('Enable the Right Bracer');enable.checked=true;enable.fire('change');await flush();await flush();
  const launcher=byLabel('FrameWork Button');assert.equal(launcher.checked,false);launcher.checked=true;launcher.fire('change');await flush();await flush();
  assert.equal(calls.findLast(r=>r.arg?.action==='wrist').arg.bracer,'secondary');
  assert.equal(state.panel_state.wristSecondary.frameworkButton,true);assert.equal(state.panel_state.wristSecondary.bracerScale,1);
  openTab(panel,'bracer-secondary:buttons');await flush();
  assert.match(byLabel('Bracer layout').textContent,/◂ Wrist.*Elbow ▸/,'on the right arm the wrist end is on the left');
  cell('Apps: ').fire('click');await flush();
  cell('Move Apps to Bottom rail, slot 3 from the wrist').fire('click');await flush();await flush();
  assert.equal(state.panel_state.wristSecondary.placements.home.face,5,'the right arm names its own rails');
  assert.equal(state.panel_state.wrist.placements.home.face,7,'right-arm editing does not overwrite the left');
  const beforeKeyboard=calls.filter(r=>r.action==='panel_action').length;
  await window.FrameWorkUI.desktopKeyboard();await flush();
  assert.equal(calls.at(-1).action,'desktop_keyboard');assert.equal(calls.at(-1).arg.on,true);
  assert.equal(calls.filter(r=>r.action==='panel_action').length,beforeKeyboard,'direct keyboard adds no menu or Bracer module');
  // Easy Setup: the secondary Bracer as the primary's mirror image.
  state.panel_state.wrist.handleFace=2;state.panel_state.wrist.side=-.06;state.panel_state.wrist.roll=40;
  window.FrameWorkUI.receiveState(state);byLabel('Edit the Left Bracer').fire('click');await flush();
  openTab(panel,'bracer-primary:fit');await flush();
  find(panel,e=>e.tag==='button'&&e.textContent==='Copy Primary to Secondary').fire('click');await flush();await flush();
  const mirrored=calls.findLast(call=>call.action==='panel_action').arg;
  assert.equal(mirrored.bracer,'secondary');assert.equal(mirrored.side,-.06);assert.equal(mirrored.roll,40);
  assert.equal(mirrored.handleFace,6,'rail 2 on one arm is rail 6 on the other');
  assert.ok(!('rail' in mirrored)&&!('placements' in mirrored),'buttons stay as they are');
  assert.equal(byLabel('Left Bracer is the primary bracer').getAttribute('aria-pressed'),'true');
  const star=byLabel('Make Right Bracer the primary bracer');
  assert.equal(star.parentNode.children[2],byLabel('Enable the Right Bracer'),'the star sits before its switch');
  star.fire('click');await flush();await flush();
  assert.equal(byLabel('Right Bracer is the primary bracer').getAttribute('aria-pressed'),'true');
  assert.equal(byLabel('Edit the Left Bracer').getAttribute('aria-pressed'),'true','the star changes the mirror source');
  state.panel_state.wristSecondary.side=-.1;
  window.FrameWorkUI.receiveState(state,true);
  find(panel,e=>e.tag==='button'&&e.textContent==='Copy Primary to Secondary').fire('click');await flush();await flush();
  const reverse=calls.findLast(call=>call.action==='panel_action').arg;
  assert.equal(reverse.bracer,'primary');assert.equal(reverse.side,-.1);assert.equal(reverse.handleFace,2);
  // Rail order: Top first, then round by the inside; with the Bracer unlocked a rail's name moves.
  openTab(panel,'bracer-primary:buttons');await flush();
  const railRows=()=>descendants(byLabel('Bracer layout')).filter(e=>e.className.split(' ').includes('fw-cuff-rail'));
  const railNames=()=>railRows().map(e=>find(e,c=>c.className==='fw-cuff-rail-name').textContent);
  assert.deepEqual(railNames(),['Top','Top Inner','Inner','Bottom Inner','Bottom','Bottom Outer','Outer','Top Outer']);
  assert.ok(railRows().every(e=>e.className.includes('fw-rail-movable')),'unlocked: the rails move');
  railRows()[2].fire('keydown',{altKey:true,key:'ArrowUp'});await flush();await flush();
  assert.deepEqual(calls.findLast(r=>r.action==='set_bracer_rail_order').arg.order,[0,6,7,5,4,3,2,1]);
  assert.deepEqual(railNames().slice(0,3),['Top','Inner','Top Inner'],'drawn in the saved order');
  // Dragged by its name: Bottom to the top of the list.
  railRows().forEach((e,i)=>e.getBoundingClientRect=()=>({left:0,top:i*40,width:80,height:40}));
  const bottom=railRows()[4];
  bottom.fire('pointerdown',{pointerId:3,clientY:180});bottom.fire('pointermove',{pointerId:3,clientY:5});
  assert.ok(railRows()[0].className.includes('fw-rail-before'),'marked where it goes');
  bottom.fire('pointerup',{pointerId:3,clientY:5});await flush();await flush();
  assert.deepEqual(calls.findLast(r=>r.action==='set_bracer_rail_order').arg.order,[4,0,6,7,5,3,2,1]);
  // Locked, the rails stay put.
  state.panel_state.wrist={...state.panel_state.wrist,locked:true};window.FrameWorkUI.receiveState(state);await flush();
  assert.ok(railRows().every(e=>!e.className.includes('fw-rail-movable')),'locked: they do not');
  const sent=calls.filter(r=>r.action==='set_bracer_rail_order').length;
  railRows()[1].fire('keydown',{altKey:true,key:'ArrowUp'});await flush();
  assert.equal(calls.filter(r=>r.action==='set_bracer_rail_order').length,sent);
  window.FrameWorkUI.setView('panel');window.FrameWorkUI.setView('bracer');await flush();
  assert.equal(byLabel('Edit the Left Bracer').getAttribute('aria-pressed'),'true','the enabled left arm opens first');
  state.panel_state.wristSecondary.on=false;
  window.FrameWorkUI.receiveState(state,true);await flush();
  assert.equal(byLabel('Left Bracer is the primary bracer').getAttribute('aria-pressed'),'true','the enabled left arm is primary while right is off');
  state.panel_state.wristSecondary.on=true;
  state.panel_state.wrist.on=false;
  window.FrameWorkUI.receiveState(state);
  window.FrameWorkUI.setView('panel');window.FrameWorkUI.setView('bracer');await flush();
  assert.equal(byLabel('Edit the Right Bracer').getAttribute('aria-pressed'),'true','the enabled right arm opens when left is off');
  window.FrameWorkUI.dispose();
});

test('PC Bracer preview keeps facing the Bracer when its fit, arm or FrameWork rail changes', async () => {
  // The camera is aimed at the FrameWork button's rail. When the Bracer's data changes under it (a
  // refit in the headset, the other arm, the button on another rail), it turns with the Bracer:
  // aimed once and kept, it looked from the old side and the buttons sat behind the shell.
  const fit={bracerRadius:.07,bracerLength:.3,bracerScale:.75,bracerFlare:.04,size:.045,railSize:.045,on:true,locked:false,frameworkButton:true};
  const first={...fit,hand:'left',roll:65,tilt:0,railTurn:0,along:.19,lift:.055,side:-.035,spin:60,railStep:.035,buttonRotation:0,
    rail:['home','manage'],placements:{framework:{face:0,along:.025,across:0},home:{face:0,along:.075,across:0},manage:{face:1,along:.125,across:0}}};
  const refit={...first,roll:116.6159,tilt:-21.8706,railTurn:29.1947,spin:9.5216,
    placements:{framework:{face:5,along:.025,across:0},home:{face:5,along:.075,across:0},manage:{face:4,along:.125,across:0}}};
  const head=new Element('head'),body=new Element('body');
  const document={head,body,documentElement:new Element('html'),createElement:tag=>{const e=new Element(tag);e.clientWidth=600;return e;},
    createElementNS:(_,tag)=>new Element(tag),addEventListener(){},removeEventListener(){}};
  const state={config:{modules:{dock_folders:{enabled:true,root_members:[],folders:[]},control_strip:{enabled:false}}},themes:[],candidates:[],
    panel_state:{available:true,wrist:first,wristSecondary:{...first,hand:'right'},
      bracer:{on:true,tracked:true,open:true,module:''},bracerSecondary:{on:true,tracked:true,open:true,module:''}}};
  const window={FrameWorkDesktop:true,FrameWorkDesktopRole:'preview',frameworkCall(raw){
    const r=JSON.parse(raw);queueMicrotask(()=>window.FrameWorkUI.receive(r.id,{ok:true,value:state}));
  }};
  vm.runInNewContext(source,{window,document,setInterval:()=>1,clearInterval(){},setTimeout:()=>1,clearTimeout(){},Date,Math,Promise,JSON});
  await flush();window.FrameWorkUI.toggleMenu();window.FrameWorkUI.setView('bracer');await flush();await flush();
  const panel=body.children.find(e=>e.id==='framework-main');
  const stage=()=>find(panel,e=>e.attributes.get('aria-label')==='Rotate Bracer preview');
  const geometry=()=>descendants(stage()).filter(e=>e.tag==='polygon').map(e=>e.getAttribute('points')).join('|');
  const facing=()=>descendants(stage()).filter(e=>e.tag==='button'&&/^FrameWork button/.test(e.attributes.get('aria-label')||''))
    .map(e=>e.dataset.fwFacing).join();
  assert.equal(facing(),'true');
  for(const wrist of [refit,{...refit,hand:'right'}]){
    state.panel_state.wrist=wrist;window.FrameWorkUI.receiveState({...state,pushed:1});await flush();await flush();
    assert.equal(facing(),'true','the FrameWork button still faces the camera');
    const updated=geometry();
    // The same as a fresh look at this Bracer (Reset View aims the camera anew).
    find(panel,e=>e.tag==='button'&&e.textContent==='Reset View').fire('click');
    assert.equal(geometry(),updated);
  }
  window.FrameWorkUI.dispose();
});

test('Bracer layout: icons point as they do on each arm, whatever rotation that arm needs', async () => {
  // A left and a right Bracer as fitted on a Frame (2026-11-20): the left needs All Button Rotation
  // -180° for its icons to stand upright on the arm, the right none. Both read upright in the layout.
  const fit={bracerRadius:.07,bracerLength:.3,bracerScale:.75,bracerFlare:.04,size:.045,railSize:.045,on:true,locked:false,frameworkButton:true};
  const primary={...fit,hand:'left',roll:116.6159,tilt:-21.8706,railTurn:29.1947,along:.1583,lift:.0461,side:.0441,spin:9.5216,railStep:.035,
    buttonRotation:-180,buttonRotations:{},rail:['home','cooling','manage'],
    placements:{framework:{face:5,along:.025,across:0},home:{face:5,along:.075,across:0},cooling:{face:5,along:.175,across:0},manage:{face:4,along:.275,across:0}}};
  const secondary={...fit,hand:'right',roll:62.9937,tilt:-80.9519,railTurn:0,along:.1387,lift:.0738,side:.0313,spin:78.2163,railStep:.04,
    buttonRotation:0,buttonRotations:{},rail:['manage','bracer_lock'],
    placements:{framework:{face:1,along:.025,across:0},manage:{face:2,along:.075,across:0},bracer_lock:{face:2,along:.275,across:0}}};
  const head=new Element('head'),body=new Element('body');
  const document={head,body,documentElement:new Element('html'),createElement:tag=>{const e=new Element(tag);e.clientWidth=600;return e;},
    createElementNS:(_,tag)=>new Element(tag),addEventListener(){},removeEventListener(){}};
  const state={config:{modules:{dock_folders:{enabled:true,root_members:[],folders:[]},control_strip:{enabled:false}}},themes:[],candidates:[],
    panel_state:{available:true,wrist:primary,wristSecondary:secondary,
      bracer:{on:true,tracked:true,open:true,module:''},bracerSecondary:{on:true,tracked:true,open:true,module:''}}};
  const window={FrameWorkDesktop:true,FrameWorkDesktopRole:'controls',frameworkCall(raw){
    const r=JSON.parse(raw);
    if(r.action==='panel_action'&&r.arg.action==='wrist'){
      const {action,bracer,...change}=r.arg,key=bracer==='secondary'?'wristSecondary':'wrist';state.panel_state[key]={...state.panel_state[key],...change};
    }
    queueMicrotask(()=>window.FrameWorkUI.receive(r.id,{ok:true,value:state}));
  }};
  vm.runInNewContext(source,{window,document,setInterval:()=>1,clearInterval(){},setTimeout:()=>1,clearTimeout(){},Date,Math,Promise,JSON});
  await flush();window.FrameWorkUI.toggleMenu();window.FrameWorkUI.setView('bracer');await flush();await flush();
  const panel=body.children.find(e=>e.id==='framework-main');
  const turns=()=>descendants(find(panel,e=>e.attributes.get('aria-label')==='Bracer layout'))
    .filter(e=>e.className.split(' ').includes('fw-filled')).map(cell=>cell.children[0].style.transform||'');
  assert.equal(JSON.stringify([...new Set(turns())]),'[""]');
  assert.equal(turns().length,4);
  // Turning every button a quarter turn turns the layout's icons with them.
  state.panel_state.wrist={...primary,buttonRotation:-90};window.FrameWorkUI.receiveState({...state,pushed:1});await flush();await flush();
  assert.equal(JSON.stringify([...new Set(turns())]),'["rotate(-90deg)"]');
  // The second Bracer: upright with no rotation at all.
  window.FrameWorkUI.selectBracer('secondary');await flush();await flush();
  assert.equal(turns().length,3);
  assert.equal(JSON.stringify([...new Set(turns())]),'[""]');
});

test('PC Bracer preview: a button drag whose release is lost still ends, so the button keeps following the camera', async () => {
  // A drag the button never hears the end of (its pointer capture lost) left the button out of the
  // camera's repaints: as the model turned it stayed put, seemingly on the far rails' inside, until
  // the other Bracer was picked and back. The release anywhere, or the next render, now ends it.
  const fit={bracerRadius:.07,bracerLength:.3,bracerScale:.75,bracerFlare:.04,size:.045,railSize:.045,on:true,locked:true,frameworkButton:true};
  const wrist={...fit,hand:'left',roll:116.6,tilt:-21.8,railTurn:29.2,along:.158,lift:.046,side:.044,spin:9.5,railStep:.035,buttonRotation:0,
    rail:['home','manage'],placements:{framework:{face:5,along:.025,across:0},home:{face:5,along:.075,across:0},manage:{face:6,along:.275,across:0}}};
  const listeners=new Map(),fireWindow=(name,event)=>[...(listeners.get(name)||[])].forEach(h=>h({type:name,...event}));
  const on=(name,handler)=>{if(!listeners.has(name))listeners.set(name,new Set());listeners.get(name).add(handler);};
  const off=(name,handler)=>listeners.get(name)?.delete(handler);
  const head=new Element('head'),body=new Element('body');
  const document={head,body,documentElement:new Element('html'),createElement:tag=>{const e=new Element(tag);e.clientWidth=600;return e;},
    createElementNS:(_,tag)=>new Element(tag),addEventListener:on,removeEventListener:off};
  const state={config:{modules:{dock_folders:{enabled:true,root_members:[],folders:[]},control_strip:{enabled:false}}},themes:[],candidates:[],
    panel_state:{available:true,wrist,wristSecondary:{...wrist,hand:'right'},
      bracer:{on:true,tracked:true,open:true,module:''},bracerSecondary:{on:true,tracked:true,open:true,module:''}}};
  const window={FrameWorkDesktop:true,FrameWorkDesktopRole:'preview',addEventListener:on,removeEventListener:off,frameworkCall(raw){
    const r=JSON.parse(raw);queueMicrotask(()=>window.FrameWorkUI.receive(r.id,{ok:true,value:state}));
  }};
  vm.runInNewContext(source,{window,document,setInterval:()=>1,clearInterval(){},setTimeout:()=>1,clearTimeout(){},Date,Math,Promise,JSON});
  await flush();window.FrameWorkUI.toggleMenu();window.FrameWorkUI.setView('bracer');await flush();await flush();
  const panel=body.children.find(e=>e.id==='framework-main');
  const stage=()=>find(panel,e=>e.attributes.get('aria-label')==='Rotate Bracer preview');
  const button=()=>find(stage(),e=>e.tag==='button'&&/^FrameWork button/.test(e.attributes.get('aria-label')||''));
  const at=()=>[button().style.left,button().style.top,button().style.transform].join(' ');
  const fresh=async()=>{window.FrameWorkUI.selectBracer('secondary');await flush();await flush();
    window.FrameWorkUI.selectBracer('primary');await flush();await flush();return at();};
  for(const lose of ['window','render']){
    const start=at();
    button().fire('pointerdown',{pointerId:1,button:0});button().fire('pointermove',{pointerId:1,clientX:30,clientY:10});
    assert.notEqual(at(),start,'the button follows the pointer while dragged');
    // Its release never reaches it: only the window hears it, or nothing does and the page redraws.
    if(lose==='window')fireWindow('pointerup',{pointerId:1,clientX:30,clientY:10});
    else{fireWindow('pointerup',{pointerId:7});window.FrameWorkUI.receiveState({...state,pushed:1});await flush();await flush();}
    for(let i=0;i<5;i++)stage().fire('keydown',{key:'ArrowLeft'});
    assert.equal(at(),await fresh(),`after a release lost (${lose}), the button turns with the model`);
  }
  window.FrameWorkUI.dispose();
});

test('headset Bracer: the Record button turns into a red stop while recording', async () => {
  const head=new Element('head'),body=new Element('body');
  const document={head,body,documentElement:new Element('html'),createElement:tag=>new Element(tag),
    createElementNS:(_,tag)=>new Element(tag),addEventListener(){},removeEventListener(){}};
  const wrist={on:true,hand:'left',rail:['home','run:record_toggle'],bracerRadius:.065,bracerLength:.36,bracerScale:1,locked:true};
  const state={config:{modules:{dock_folders:{enabled:true,root_members:[],folders:[]},control_strip:{enabled:false},
    capture:{enabled:true}}},themes:[],candidates:[],capture:{recording:false}};
  const window={frameworkPanel:{wristSettings:wrist,wrist(){}},frameworkCall(raw){
    const r=JSON.parse(raw);queueMicrotask(()=>window.FrameWorkUI.receive(r.id,{ok:true,value:state}));
  }};
  // The overlay gets each icon as SVG text: drawn outside the page, so no stylesheet reaches it.
  class XMLSerializer{serializeToString(node){return node.outerHTML;}}
  vm.runInNewContext(source,{window,document,setInterval:()=>1,clearInterval(){},setTimeout:()=>1,clearTimeout(){},
    getComputedStyle:()=>({getPropertyValue:()=>''}),XMLSerializer,Date,Math,Promise,JSON});
  await flush();
  const record=()=>JSON.parse(window.FrameWorkUI.wristRail(wrist.rail)).find(item=>item.page==='run:record_toggle').svg;
  assert.ok(!record().includes('#ff5a5f'),'idle: the theme colours');
  state.capture={recording:true,since:Date.now()/1000};
  window.FrameWorkUI.receive(0,{ok:true,value:state});await flush();
  assert.ok(record().includes('M27 27h10v10H27z'),'recording: the stop square');
  assert.ok(record().includes('"stroke","#ff5a5f"'),'recording: drawn red, like the Command Bar');
  state.capture={recording:false};
  window.FrameWorkUI.receive(0,{ok:true,value:state});await flush();
  assert.ok(!record().includes('#ff5a5f'),'stopped: back to the theme colours');
  window.FrameWorkUI.dispose();
});

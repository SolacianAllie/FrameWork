// Frame Controls in the PC app: settings that arrive late or change. Split from test_main_ui.mjs (roadmap I-4).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import vm from 'node:vm';
import { Element, descendants, find, flush, openTab, source } from './helpers/main_ui_dom.mjs';

test('PC Frame Controls tolerate delayed settings and recover after a failed initial request', async () => {
  const head=new Element('head'),body=new Element('body');
  const listeners={};
  const document={head,body,documentElement:new Element('html'),createElement:tag=>new Element(tag),visibilityState:'visible',
    createElementNS:(_,tag)=>new Element(tag),addEventListener(name,handler){listeners[name]=handler;},removeEventListener(){}};
  const calls=[],intervals=[];let clock=Date.now();
  class Clock extends Date{static now(){return clock;}}
  const window={FrameWorkDesktop:true,FrameWorkDesktopRole:'controls',frameworkCall(raw){calls.push(JSON.parse(raw));}};
  vm.runInNewContext(source,{window,document,setInterval:(fn,ms)=>{intervals.push([fn,ms]);return 1;},clearInterval(){},setTimeout:()=>1,clearTimeout(){},Date:Clock,Math,Promise,JSON});
  window.FrameWorkUI.toggleMenu();window.FrameWorkUI.setView('panel');
  const panel=body.children.find(e=>e.id==='framework-main');
  assert.match(panel.textContent,/Connecting to FrameWork/);
  window.FrameWorkUI.setView('bracer');assert.match(panel.textContent,/Connecting to FrameWork/);
  const initial=calls.find(r=>r.action==='get_state');
  window.FrameWorkUI.receive(initial.id,{ok:false,error:'Frame unavailable'});await flush();
  window.FrameWorkUI.connection(false);
  const wrist={on:true,hand:'left',size:.045,rail:[],railSize:.03,bracerRadius:.065,bracerLength:.36,bracerScale:1,placements:{},locked:true};
  const state={config:{modules:{dock_folders:{enabled:true,root_members:[],folders:[]},control_strip:{enabled:false}}},themes:[],candidates:[],
    panel_state:{available:true,wrist,bracer:{on:true,tracked:true,open:false,module:''}}};
  window.FrameWorkUI.connection(true);window.FrameWorkUI.receiveState(state);await flush();
  assert.ok(find(panel,e=>e.attributes.get('aria-label')==='Bracer layout'),'late state restores Bracer controls');
  window.FrameWorkUI.setView('panel');await flush();
  // The Panel's settings, in the Bracers' three tabs: Buttons, Fit and Behavior.
  assert.ok(find(panel,e=>e.dataset?.fwGroup==='Icons'),'Panel settings recover too');
  openTab(panel,'panel:fit');await flush();
  assert.ok(find(panel,e=>e.dataset?.fwGroup==='Docking'),'Docking is under Fit');
  openTab(panel,'panel:behavior');await flush();
  assert.ok(find(panel,e=>e.dataset?.fwGroup==='Apps'),'Apps is under Behavior');
  assert.ok(!find(panel,e=>e.dataset?.fwTab?.startsWith('manage-panel')),'no old Panel section tabs');
  openTab(panel,'panel:fit');await flush();
  assert.doesNotMatch(panel.textContent,/NavBar Side/);
  // Systems tabs start with their first card: no title (the tab names it), and the first group's
  // title, which repeated it, left off; the groups after it keep theirs.
  const titles=()=>descendants(panel).filter(e=>e.className==='fw-group-title').map(e=>e.textContent);
  assert.ok(!find(panel,e=>e.className==='fw-head-title'),'no Settings title');
  assert.ok(titles().includes('Docking'));
  window.FrameWorkUI.setView('bracer');await flush();
  assert.ok(!find(panel,e=>e.className==='fw-head-title'),'no Bracers title');
  window.FrameWorkUI.setView('panel');await flush();
  // Frame Controls → Command Bar: the bar's own settings, with no Settings tabs around them.
  window.FrameWorkUI.setView('bar');await flush();
  assert.ok(!find(panel,e=>e.dataset?.fwTab?.startsWith('manage')));
  assert.ok(find(panel,e=>e.attributes.get('aria-label')==='Enable Command Bar module'));
  assert.ok(!titles().includes('Command Bar'),'no Command Bar subheader');
  window.FrameWorkUI.setView('panel');await flush();
  assert.ok(find(panel,e=>e.dataset?.fwGroup==='Docking'),'the Panel opens on the tab it was left on');
  assert.doesNotMatch(panel.textContent,/Waiting for Frame settings/);
  // Chromium reports the page hidden while the PC window is minimized or the screen sleeps. The
  // window decides when it shows; the page stays drawn (it went blank for good before).
  document.visibilityState='hidden';listeners.visibilitychange();await flush();
  document.visibilityState='visible';listeners.visibilitychange();await flush();
  assert.equal(panel.style.display,'flex','still shown after being reported hidden');
  // Hidden for minutes, Chromium runs the page's timers about once a minute: the lease looks old.
  // The page still stays (it closed itself for good before).
  clock+=70000;for(const [fn,ms] of intervals)if(ms===4000)fn();await flush();
  assert.ok(window.FrameWorkUI,'not closed by its watchdog');
  assert.equal(panel.style.display,'flex');
  assert.ok(find(panel,e=>e.dataset?.fwGroup==='Docking'));
  window.FrameWorkUI.dispose();
});

test('offline preview renders the configured Command Bar without any live readings', async () => {
  const document = {head:new Element('head'), body:new Element('body'), documentElement:new Element('html'),
    createElement:tag=>new Element(tag), createElementNS:(_,tag)=>new Element(tag), addEventListener(){}, removeEventListener(){}};
  const state = {config:{modules:{dock_folders:{},control_strip:{items:{room_view:false}},customization:{theme:'classic'}}},
    themes:[{name:'Classic',id:'classic',colors:{}},{name:'HEV',id:'hev',colors:{accent:'#ff8c32'}}],bar_defaults:true};
  const changes = [];
  const window = {FrameWorkDesktop:true, FrameWorkDesktopRole:'preview', frameworkCall(raw) {
    const req = JSON.parse(raw);
    if (req.action === 'set_theme') {
      changes.push(req.arg.theme);
      if (req.arg.theme === 'classic') {
        queueMicrotask(()=>window.FrameWorkUI.receive(req.id, {ok:false,error:'Could not save theme'}));
        return;
      }
      state.config.modules.customization.theme = req.arg.theme;
    }
    queueMicrotask(()=>window.FrameWorkUI.receive(req.id, ['get_state','set_theme'].includes(req.action)?{ok:true,value:state}:{ok:false}));
  }};
  vm.runInNewContext(source,{window,document,setInterval:()=>1,clearInterval(){},setTimeout:()=>1,clearTimeout(){},Date,Math});
  await flush(); window.FrameWorkUI.toggleMenu(); window.FrameWorkUI.connection(false); await flush();
  const bar = () => find(document.body,e=>e.dataset?.fwComponent==='framework.control_strip');
  const has = label => find(bar(),e=>e.attributes.get('aria-label')===label);
  assert.ok(has('Audio controls') && has('Frame battery') && has('Playspace'));
  assert.ok(!has('Room View'));
  assert.ok(has('Wi-Fi').disabled);
  state.config.modules.control_strip.items = {wifi:false, room_view:true};
  window.FrameWorkUI.receiveState(state); await flush();
  assert.ok(!has('Wi-Fi') && has('Room View'));
  window.FrameWorkUI.openPage('customization'); await flush();
  const theme = () => find(document.body,e=>e.attributes.get('aria-label')==='Apply HEV theme');
  theme().fire('click'); await flush();
  assert.deepEqual(changes, ['hev']);
  window.FrameWorkUI.receiveState(state); await flush();
  assert.equal(theme().attributes.get('aria-pressed'), 'true');
  assert.ok(!find(document.body,e=>e.attributes.get('aria-label')==='Save theme choice'));
  find(document.body,e=>e.attributes.get('aria-label')==='Apply Classic theme').fire('click'); await flush();
  assert.match(document.body.textContent, /Could not save theme/);
  assert.equal(theme().attributes.get('aria-pressed'), 'true', 'failed save restores the active theme');
  window.FrameWorkUI.dispose();
});

test('PC Frame Controls show the headset panel settings and only re-render on changes', async () => {
  const head = new Element('head'); const body = new Element('body');
  const document = {head, body, createElement: tag => new Element(tag), createElementNS: (_, tag) => new Element(tag),
    addEventListener() {}, removeEventListener() {}, documentElement:new Element('html')};
  const state = {config:{modules:{control_strip:{enabled:true},devices:{enabled:true},dock_folders:{enabled:true,
    hide_grouped_icons:false,ignored_apps:[],root_members:[],folders:[],dock_gap:3,bar_gap:3}}},
    themes:[], candidates:[], recovered:false,
    panel_attachment:{available:true, attached:false},
    panel_state:{available:true, attached:false, stripDetached:true, stripDock:3, stripSized:false, zoom:0.81}};
  const calls = []; let deviceReads = 0;
  const devices = {available:true, enabled:true, paired:[], scanning:false};
  const window = {FrameWorkDesktop:true, frameworkCall(payload) {
    const req = JSON.parse(payload);
    calls.push([req.action, req.arg]);
    if (req.action === 'devices_status') deviceReads++;
    if (req.action === 'panel_action' && req.arg.action === 'zoomTo') state.panel_state = {...state.panel_state, zoom:req.arg.value};
    if (req.action === 'panel_action' && req.arg.action === 'strip') state.panel_state = {...state.panel_state, stripDetached:req.arg.on};
    const value = req.action === 'devices_status' ? devices : req.action === 'strip_status' ?
      {clock:{hour24:true, zone:'Asia/Tokyo'}} : state;
    queueMicrotask(() => window.FrameWorkUI?.receive(req.id, {ok:true, value}));
  }};
  let devicesTick = null;
  vm.runInNewContext(source, {window, document, setInterval:(fn, ms) => { if (ms === 2000 && !devicesTick) devicesTick = fn; return 1; },
    clearInterval:() => {}, setTimeout:() => 1, clearTimeout:() => {}, Date, Math, Promise});
  await flush();
  const panel = body.children.find(child => child.id === 'framework-main');
  window.FrameWorkUI.toggleMenu(); await flush(); await flush();
  const byLabel = label => find(panel, el => el.attributes.get('aria-label') === label);
  byLabel('FrameWork settings').fire('click'); await flush(); openTab(panel, 'manage:panel'); openTab(panel, 'panel:fit'); await flush();
  // The headset's own settings, not a PC-only imitation.
  assert.equal(byLabel('Medium text').attributes.get('aria-pressed'), 'true');
  byLabel('Large text').fire('click'); await flush(); await flush();
  assert.deepEqual(calls.findLast(call => call[0] === 'panel_action'), ['panel_action', {action:'zoomTo', value:0.96}]);
  assert.equal(byLabel('Large text').attributes.get('aria-pressed'), 'true', 'the reply shows the new size');
  assert.ok(byLabel('Panel Gap: larger'), 'docking is in the same pane');
  assert.ok(find(panel, el => el.tag === 'button' && el.textContent === 'Reset Panel'));
  // Settings → Command Bar: on or off, its items, and its own docking.
  openTab(panel, 'manage:bar'); openTab(panel, 'bar:buttons'); await flush();
  assert.ok(byLabel('Enable Command Bar module') && byLabel('Show Clock on the Command Bar'));
  openTab(panel, 'bar:fit'); await flush();
  assert.equal(byLabel('Command Bar across the top of the window').attributes.get('aria-pressed'), 'true');
  assert.ok(byLabel('Command Bar Gap: larger') && !byLabel('Panel Gap: larger'));
  const resetBar=find(panel, el => el.tag === 'button' && el.textContent === 'Reset Bar Position');
  assert.equal(resetBar.parentNode.children[0].className,'fw-spacer');
  resetBar.fire('click'); await flush(); await flush();
  assert.deepEqual(calls.findLast(call => call[0] === 'panel_action'), ['panel_action', {action:'strip', on:false}]);
  assert.ok(byLabel('Detach the Command Bar in the headset'), 'the bar button follows the headset');
  openTab(panel, 'manage-system:about');
  const remoteExit = find(panel, el => el.tag === 'button' && el.textContent === 'Exit FrameWork');
  assert.ok(remoteExit, 'desktop Settings includes the Frame exit action');
  const beforeExit = calls.filter(call => call[0] === 'exit_framework').length;
  remoteExit.fire('click'); await flush();
  assert.equal(calls.filter(call => call[0] === 'exit_framework').length, beforeExit);
  find(panel, el => el.tag === 'button' && el.textContent === 'Cancel').fire('click'); await flush();
  // The Frame's time, in its own time zone.
  const clock = find(panel, el => el.className === 'fw-clock-time');
  assert.equal(clock.textContent, new Date().toLocaleTimeString([], {hour:'numeric', minute:'2-digit', hour12:false, timeZone:'Asia/Tokyo'}));
  // A poll that brings nothing new leaves the page as it is.
  byLabel('Devices').fire('click'); await flush(); await flush(); await flush();
  const before = panel.children[1];
  devicesTick(); await flush(); await flush(); await flush();
  assert.ok(deviceReads >= 2);
  assert.equal(panel.children[1], before, 'an unchanged devices reading does not rebuild the panel');
  window.FrameWorkUI.connection(false);
  assert.match(panel.textContent, /last known settings/);
  window.FrameWorkUI.connection(true);
  assert.doesNotMatch(panel.textContent, /last known settings/);
});

test('PC app: streaming and eye tracking settings are set at any time', async () => {
  const head = new Element('head'); const body = new Element('body');
  const document = {head, body, createElement: tag => new Element(tag), createElementNS: (_, tag) => new Element(tag),
    addEventListener() {}, removeEventListener() {}, documentElement:new Element('html')};
  const state = {config:{modules:{dock_folders:{enabled:true,root_members:[],folders:[]}}}, themes:[], candidates:[]};
  const pc = {multilink:true, foveated_angle:0, encode_sharpening:true, encode_sharpening_strength:.45,
    share_eye_tracking:false, osc:false, osc_face:false, floor_reflections:true};
  // As the PC app's bridge puts it together, not streaming.
  const tweaks = {paired:true, status:{vr:{values:pc, held:[]}, audio_mirror:{on:false, active:false, speakers:'FiiO K5 Pro',
    reason:'', device:'', devices:[{name:'alsa_output.fiio', label:'FiiO K5 Pro'}, {name:'alsa_output.spdif', label:'S/PDIF'}]}},
    desktop:true, frame_away:false,
    streaming:{active:false, links:0}, frame_vr:{values:{foveated_sharpening:true, highlight_foveated:0, eye_tracking:true,
      dominant_eye:1, dominant_eye_only:false}}};
  const calls = [];
  const window = {FrameWorkDesktop:true, FrameWorkDesktopRole:'controls', frameworkCall(payload) {
    const req = JSON.parse(payload); calls.push([req.action, req.arg]);
    queueMicrotask(() => window.FrameWorkUI?.receive(req.id, {ok:true, value:
      ['settings_status','tweaks_status','set_vr_setting','set_pc_audio_mirror'].includes(req.action) ? {...tweaks} : state}));
  }};
  vm.runInNewContext(source, {window, document, setInterval:() => 1, clearInterval() {}, setTimeout:() => 1, clearTimeout() {}, Date, Math, JSON, Promise});
  await flush();
  const panel = body.children.find(child => child.id === 'framework-main');
  const byLabel = label => find(panel, el => el.attributes.get('aria-label') === label);
  const show = async () => { window.FrameWorkUI.openPage('diagnostics'); await flush();
    window.FrameWorkUI.openPage('manage'); await flush(); await flush(); };
  window.FrameWorkUI.toggleMenu(); window.FrameWorkUI.receiveState(state); await flush();
  await show();
  const SWITCHES = ['Multi-Link streaming', 'Foveated sharpening', 'Sharpen before encoding', 'Eye tracking',
    'Track dominant eye only', 'Share with PC apps'];
  for (const label of SWITCHES) assert.equal(byLabel(label).disabled, false, label);
  assert.equal(byLabel('Foveated area: More area').disabled, false);
  assert.match(panel.textContent, /Applies to the next stream/);
  assert.doesNotMatch(panel.textContent, /Start streaming|unreachable/);
  const multi = byLabel('Multi-Link streaming'); multi.checked = false; multi.fire('change'); await flush();
  assert.deepEqual(calls.findLast(c => c[0] === 'set_vr_setting')[1], {name:'multilink', value:false});
  // Mirror Audio: the Audio card's switch and Mirror Device, in a group of their own.
  assert.ok(find(panel, el => el.dataset?.fwGroup === 'Mirror Audio'));
  const mirror = byLabel('Mirror Audio'); mirror.checked = true; mirror.fire('change'); await flush();
  assert.deepEqual(calls.at(-1), ['set_pc_audio_mirror', {enabled:true}]);
  assert.match(byLabel('Choose the Mirror Device').textContent, /Automatic \(FiiO K5 Pro\)/);
  byLabel('Choose the Mirror Device').fire('click'); await flush();
  find(panel, el => el.tag === 'button' && el.textContent === 'S/PDIF').fire('click'); await flush();
  assert.deepEqual(calls.at(-1), ['set_pc_audio_mirror', {device:'alsa_output.spdif'}]);
  // The Frame away: still set here.
  tweaks.frame_away = true; window.FrameWorkUI.connection(false); await show();
  for (const label of SWITCHES) assert.equal(byLabel(label).disabled, false, label + ' while the Frame is away');
  assert.match(panel.textContent, /Sent when the Frame answers/);
  // This PC's service stopped: said so, and only its own settings wait for it.
  delete tweaks.status; tweaks.error = 'The PC companion service is not running on this PC'; await show();
  assert.match(panel.textContent, /The PC companion service is not running on this PC\./);
  assert.ok(byLabel('Multi-Link streaming').disabled && !byLabel('Eye tracking').disabled);
  window.FrameWorkUI.dispose();
});

test('PC Frame Controls → Visor: its settings beside a map of the view', async () => {
  const visor = {enabled:true, distance:1, armed:false, gaze:'waiting', unlocked:false, bar_size:null,
    edges:{side:45, top:25, bottom:15}, look:{dwell_ms:300, linger_ms:1500},
    items:{bar:{on:false, place:'top', show:'always', opacity:100}, panel:{on:true, place:'right', show:'armed', opacity:100},
      clock:{on:true, place:'top-left', show:'look', opacity:90, zone:{left:6, right:6, up:6, down:6}},
      battery:{on:true, place:'top-left', show:'always', opacity:90}},
    chord:{buttons:['left.grip', 'right.grip'], hold_ms:2000}, idle_seconds:20,
    buttons:{left:['grip', 'thumbstick'], right:['grip', 'thumbstick']}};
  const state = {config:{modules:{dock_folders:{enabled:true, root_members:[], folders:[]}, control_strip:{enabled:false}}},
    themes:[], candidates:[], visor, panel_state:{available:true}};
  const calls = [];
  const lastSet = () => calls.findLast(([name]) => name === 'set_visor')?.[1].changes.items;
  const open = role => {
    const head = new Element('head'), body = new Element('body');
    const document = {head, body, documentElement:new Element('html'), createElement:tag => new Element(tag),
      createElementNS:(_, tag) => new Element(tag), addEventListener() {}, removeEventListener() {}};
    const window = {FrameWorkDesktop:true, FrameWorkDesktopRole:role, frameworkCall(raw) {
      const req = JSON.parse(raw);
      calls.push([req.action, req.arg]);
      queueMicrotask(() => window.FrameWorkUI?.receive(req.id, {ok:true, value:state}));
    }};
    vm.runInNewContext(source, {window, document, setInterval:() => 1, clearInterval() {}, setTimeout:() => 1, clearTimeout() {},
      Date, Math, Promise, JSON});
    window.FrameWorkUI.toggleMenu();
    return [window, body.children.find(e => e.id === 'framework-main')];
  };
  const T = d => Math.tan(d * Math.PI / 180), D = v => Math.atan(v) * 180 / Math.PI, round = v => Math.round(v * 10) / 10;
  // The settings pane: the Visor's own settings, no Settings tabs round them.
  const [controls, pane] = open('controls');
  controls.FrameWorkUI.setView('visor'); await flush();
  assert.ok(!find(pane, e => e.dataset?.fwTab?.startsWith('manage')));
  // Its three tabs: Modules, Fit and Behavior.
  for (const [tab, names] of [['fit', ['Visor', 'Visor Edges']], ['modules', ['Visor', 'Modules']], ['behavior', ['Visor', 'Look', 'Button Chord']]]) {
    openTab(pane, 'visor:' + tab); await flush();
    for (const name of names) assert.ok(find(pane, e => e.dataset?.fwGroup === name), name + ' settings under ' + tab);
  }
  // Move Modules is the headset's: on the PC the lock sits in the VR Preview's header.
  assert.doesNotMatch(pane.textContent, /Move Modules/);
  // Eye tracking calibration: started in the headset; while it runs, Cancel and its progress.
  assert.match(pane.textContent, /Not calibrated/);
  find(pane, e => e.attributes?.get('aria-label') === 'Calibrate eye tracking').click(); await flush();
  assert.deepEqual(calls.findLast(([name]) => name === 'visor_calibrate'), ['visor_calibrate', {on:true}]);
  controls.FrameWorkUI.receiveState({...state, visor:{...visor, calibration:{state:'running', step:3, of:25}}}); await flush();
  assert.match(pane.textContent, /Calibration4 of 25/, 'its state beside the title');
  assert.match(pane.textContent, /Look at each target until it moves\./);
  find(pane, e => e.attributes?.get('aria-label') === 'Cancel the eye tracking calibration').click(); await flush();
  assert.deepEqual(calls.findLast(([name]) => name === 'visor_calibrate'), ['visor_calibrate', {on:false}]);
  // The quick check: five targets for how the headset sits now.
  find(pane, e => e.attributes?.get('aria-label') === 'Quick check of the eye tracking').click(); await flush();
  assert.deepEqual(calls.findLast(([name]) => name === 'visor_calibrate'), ['visor_calibrate', {on:true, quick:true}]);
  controls.FrameWorkUI.receiveState({...state, visor:{...visor, calibration:{state:'running', step:1, of:5, check:true}}}); await flush();
  assert.match(pane.textContent, /Calibration2 of 5/);
  const checked = {yaw:[1, 0, 0], pitch:[0, 1, 0], drift:{x:1.5, y:-2, roll:-6.9}};
  controls.FrameWorkUI.receiveState({...state, visor:{...visor, look:{...visor.look, calibration:checked},
    calibration:{state:'done', step:5, of:5, points:5, before:4.2, after:0.6, check:true}}}); await flush();
  assert.match(pane.textContent, /Checked: looks were off by 4\.2° on average, now 0\.6°/);
  controls.FrameWorkUI.receiveState({...state, visor:{...visor, look:{...visor.look, calibration:checked}, calibration:null}}); await flush();
  assert.match(pane.textContent, /CalibrationCalibrated/);
  assert.match(pane.textContent, /Checked: turned -6\.9°, moved 1\.5° and -2°\./);
  const fit = {yaw:[1.23, 0, 5.7], pitch:[0, 1.26, 0.3]};
  controls.FrameWorkUI.receiveState({...state, visor:{...visor, look:{...visor.look, calibration:fit},
    calibration:{state:'done', step:13, of:13, points:13, before:6.4, after:1.1}}}); await flush();
  assert.match(pane.textContent, /Looks were off by 6\.4° on average, now 1\.1° \(on targets left out of the fit\)/);
  controls.FrameWorkUI.receiveState({...state, visor:{...visor, look:{...visor.look, calibration:fit},
    calibration:{state:'done', step:13, of:13, points:13, before:6.4, after:0.8, curved:true}}}); await flush();
  assert.match(pane.textContent, /Fitted to every target: looks were off by 6\.4° on average, now 0\.8°/);
  // The two helpers, each on its own line.
  assert.ok(find(pane, e => e.className === 'fw-set-hint' && e.textContent === 'Calibrate: 25 targets, about 45 s.'));
  assert.ok(find(pane, e => e.className === 'fw-set-hint' && e.textContent === 'Quick Check: 5 targets, after putting the headset on.'));
  // Reset asks first: a second, red press resets.
  const setsBefore = calls.filter(([name]) => name === 'set_visor').length;
  find(pane, e => e.attributes?.get('aria-label') === 'Reset the eye tracking calibration').click(); await flush();
  assert.equal(calls.filter(([name]) => name === 'set_visor').length, setsBefore, 'one press does not reset');
  const confirmReset = find(pane, e => e.attributes?.get('aria-label') === 'Confirm: reset the eye tracking calibration');
  assert.match(confirmReset.className, /fw-danger/);
  confirmReset.click(); await flush();
  assert.deepEqual(calls.findLast(([name]) => name === 'set_visor')[1].changes, {look:{calibration:null}});
  controls.FrameWorkUI.receiveState(state); await flush();
  openTab(pane, 'visor:modules'); await flush();
  // Modules start folded; opened, they stay open (remembered on this device).
  assert.equal(find(pane, e => e.attributes?.get('aria-label') === 'Clock options').getAttribute('aria-expanded'), 'false');
  find(pane, e => e.attributes?.get('aria-label') === 'Clock options').click(); await flush();
  find(pane, e => e.attributes?.get('aria-label') === 'Battery options').click(); await flush();
  openTab(pane, 'visor:fit'); await flush(); openTab(pane, 'visor:modules'); await flush();
  assert.equal(find(pane, e => e.attributes?.get('aria-label') === 'Clock options').getAttribute('aria-expanded'), 'true');
  // A Look module's zone: one slider for every side.
  const zoneSlider = find(pane, e => e.attributes?.get('aria-label') === 'Clock look zone');
  assert.ok(zoneSlider, 'the clock is on a look: its zone');
  assert.ok(!find(pane, e => e.attributes?.get('aria-label') === 'Battery look zone'), 'the battery is not');
  // Free, in the middle of a card's places: it stays where it is now.
  const freeButtons = descendants(pane).filter(e => e.attributes?.get('aria-label') === 'Free: where you put it');
  assert.equal(freeButtons.length, 2, 'clock and battery (an older Frame has no other cards)');
  freeButtons[0].click(); await flush();
  const clockAt = lastSet().clock.at;
  assert.equal(lastSet().clock.place, 'free');
  assert.ok(clockAt.x < -38 && clockAt.x > -45 && clockAt.y > 20 && clockAt.y < 25, 'top left, inside the edges');
  // The Command Bar's and the Panel's slots have Free too.
  assert.ok(!find(pane, e => e.attributes?.get('aria-label') === 'Panel where you put it'), 'folded at first');
  find(pane, e => e.attributes?.get('aria-label') === 'Panel options').click(); await flush();
  assert.ok(find(pane, e => e.attributes?.get('aria-label') === 'Panel where you put it'));
  find(pane, e => e.attributes?.get('aria-label') === 'Panel options').click(); await flush();
  assert.ok(!find(pane, e => e.attributes?.get('aria-label') === 'Panel where you put it'), 'folded away');
  // The PC's Settings → General no longer has a Visor tab: it is here.
  controls.FrameWorkUI.openPage('manage'); await flush();
  assert.deepEqual(descendants(pane).filter(e => e.dataset.fwTab?.startsWith('manage:')).map(e => e.textContent), []);
  assert.doesNotMatch(pane.textContent, /set up in Systems/, 'no note about where things are');
  controls.FrameWorkUI.dispose();

  // The VR Preview: the map, on the Visor's plane a metre out (100 units a metre), as the headset places things.
  const [preview, view] = open('preview');
  // The VR Preview's panel is the headset's: it opens as the rail alone; a tab slides a module out.
  const collapsed = () => !!find(view, e => e.classList?.contains('fw-module-closed'));
  await flush();
  assert.ok(collapsed(), 'the rail alone, as the puzzle piece opens it');
  find(view, e => e.attributes?.get('aria-label') === 'Cooling').fire('click'); await flush();
  assert.ok(!collapsed());
  assert.equal(find(view, e => e.className === 'fw-head-title')?.textContent, 'Cooling');
  preview.FrameWorkUI.setView('visor'); await flush();
  assert.match(view.className, /fw-visor-view/, 'no rail');
  // Locked until the header's lock opens it: the map shows, nothing moves.
  assert.match(find(view, e => /^fw-visor-map/.test(e.attributes?.get('class') || '')).attributes.get('class'), /fw-map-locked/);
  preview.FrameWorkUI.toggleEditLock(); await flush();
  assert.deepEqual(calls.findLast(([name]) => name === 'visor_unlock'), ['visor_unlock', {on:true}]);
  let map = find(view, e => /^fw-visor-map/.test(e.attributes?.get('class') || ''));
  assert.ok(map, 'the map is drawn');
  assert.match(map.attributes.get('aria-label'), /45° to the sides, 25° up, 15° down/);
  const at = (e, key) => Number(e.attributes.get(key));
  const near = (a, b, within = 0.01) => Math.abs(a - b) < within;
  // The edges: the flat frame the headset shows.
  const frame = descendants(map).find(e => e.tag === 'rect' && e.attributes.get('stroke-dasharray') === '6 4');
  assert.ok(near(at(frame, 'x'), -100) && near(at(frame, 'width'), 200));
  assert.ok(near(at(frame, 'y'), -T(25) * 100) && near(at(frame, 'height'), (T(25) + T(15)) * 100));
  const shapes = () => Object.fromEntries(descendants(find(view, e => /^fw-visor-map/.test(e.attributes?.get('class') || '')))
    .filter(e => e.dataset?.fwVisorItem).map(e => [e.dataset.fwVisorItem,
      e.attributes.get('points').split(' ').map(p => p.split(',').map(Number)).map(([x, y]) => [x / 100, -y / 100])]));
  const extent = (points, i, f) => f(...points.map(p => p[i]));
  let s = shapes();
  assert.deepEqual(Object.keys(s).sort(), ['battery', 'clock', 'panel'], 'Command Bar off: clock and battery are cards');
  // The Panel's button: its outer edge exactly on the right edge (level with the middle, as the headset works it out).
  assert.ok(near(extent(s.panel, 0, Math.max), 1, 1e-4));
  // The top-left row: the clock outermost, its top on the top edge; the battery beside it, inward.
  // As the eye sees them: corners on the edges, not just middles.
  assert.ok(near(D(extent(s.clock, 0, Math.min)), -45, 0.02) && near(D(extent(s.clock, 1, Math.max)), 25, 0.02));
  assert.ok(near(D(extent(s.battery, 1, Math.max)), 25, 0.02));
  assert.ok(extent(s.battery, 0, Math.min) > extent(s.clock, 0, Math.max));
  const dash = item => descendants(map).find(e => e.dataset?.fwVisorItem === item).attributes.get('stroke-dasharray');
  assert.equal(dash('panel'), '3.5 2', 'interacting: dashed');
  assert.equal(dash('clock'), '1.2 1.2', 'look: dotted');
  // The Panel's button on the right, level with the middle: it opens left and down (Auto).
  const opens = () => descendants(find(view, e => /^fw-visor-map/.test(e.attributes?.get('class') || '')))
    .find(e => e.dataset?.fwVisorOpens)?.dataset.fwVisorOpens;
  assert.equal(opens(), 'left down');
  // The map is the edges and a little round them.
  const [vx, vy, vw, vh] = map.attributes.get('viewBox').split(' ').map(Number);
  assert.ok(near(vx, -114) && near(vw, 228) && near(vy, -(T(25) + 0.14) * 100) && near(vh, (T(25) + T(15) + 0.28) * 100));
  // The clock's look zone: 6 degrees round it, kept within the edges (at the left and top it is the edge).
  const zone = descendants(map).find(e => e.dataset?.fwVisorZone === 'clock');
  assert.ok(near(at(zone, 'x'), -100) && near(at(zone, 'y'), -T(25) * 100));
  assert.ok(near(D((at(zone, 'x') + at(zone, 'width')) / 100), D(extent(s.clock, 0, Math.max)) + 6, 0.02));
  assert.ok(near(D(-(at(zone, 'y') + at(zone, 'height')) / 100), D(extent(s.clock, 1, Math.min)) - 6, 0.02));
  assert.ok(!descendants(map).some(e => e.dataset?.fwVisorZone === 'battery'), 'no zone unless on a look');
  assert.match(view.textContent, /Clock · Battery/);
  // Under the map nothing more: what each module shows is its own picture on the map, as the headset draws it.
  assert.doesNotMatch(view.textContent, /In View|How It Behaves|Drag a module/);
  assert.ok(!find(view, e => e.className === 'fw-head-title'), 'no title: the preview is named by its tab');
  const faces = Object.fromEntries(descendants(map).filter(e => e.dataset?.fwVisorFace).map(e => [e.dataset.fwVisorFace, e]));
  assert.deepEqual(Object.keys(faces).sort(), ['battery', 'clock', 'panel']);
  // The clock card shows the time; its picture lies on the clock's surface (its top left corner on the outline's).
  assert.match(faces.clock.textContent, /^\d{1,2}:\d{2}$/);
  const matrix = faces.clock.attributes.get('transform').match(/-?[\d.]+/g).map(Number);
  assert.ok(near(matrix[4] / 100, s.clock[3][0], 1e-3) && near(-matrix[5] / 100, s.clock[3][1], 1e-3), String(matrix));
  assert.equal(faces.clock.attributes.get('opacity'), '0.9');
  // Pointer at a plane point (1 px a unit).
  map.getBoundingClientRect = () => ({left:0, top:0, right:vw, bottom:vh});
  const px = (x, y) => ({clientX:x * 100 - vx, clientY:-y * 100 - vy, pointerId:7});
  // Dragging the zone's right side 10 degrees out from the clock sets every side alike (zones are even).
  const right = descendants(map).find(e => e.dataset?.fwZoneHandle === 'clock:right');
  const edgeX = extent(s.clock, 0, Math.max), midY = (extent(s.clock, 1, Math.min) + extent(s.clock, 1, Math.max)) / 2;
  right.fire('pointerdown', px(T(D(edgeX) + 6), midY));
  map.fire('pointermove', px(T(D(edgeX) + 10), midY));
  map.fire('pointerup', {pointerId:7}); await flush();
  assert.deepEqual(lastSet(), {clock:{zone:{left:10, up:10, right:10, down:10}}});
  // Dragging the clock 10 degrees right and 5 down places it freely there.
  map = find(view, e => /^fw-visor-map/.test(e.attributes?.get('class') || ''));
  map.getBoundingClientRect = () => ({left:0, top:0, right:vw, bottom:vh});
  const clockShape = descendants(map).find(e => e.dataset?.fwVisorItem === 'clock');
  const from = [T(clockAt.x), T(clockAt.y)];
  clockShape.fire('pointerdown', px(...from));
  map.fire('pointermove', px(T(clockAt.x + 10), T(clockAt.y - 5)));
  map.fire('pointerup', {pointerId:7}); await flush();
  const moved = lastSet().clock;
  assert.equal(moved.place, 'free');
  assert.ok(near(moved.at.x, clockAt.x + 10, 0.11) && near(moved.at.y, clockAt.y - 5, 0.11), JSON.stringify(moved));
  // Dragged past the edge, it stops at it.
  clockShape.fire('pointerdown', px(...from));
  map.fire('pointermove', px(from[0], T(clockAt.y + 20)));
  map.fire('pointerup', {pointerId:7}); await flush();
  assert.ok(lastSet().clock.at.y <= 25 - D(0.024) + 0.05);
  // A click without moving changes nothing.
  const sets = calls.filter(([name]) => name === 'set_visor').length;
  clockShape.fire('pointerdown', px(...from)); map.fire('pointerup', {pointerId:7}); await flush();
  assert.equal(calls.filter(([name]) => name === 'set_visor').length, sets);
  // A free module stands at its `at`; its zone goes round it.
  preview.FrameWorkUI.receiveState({...state, visor:{...visor, items:{...visor.items,
    clock:{...visor.items.clock, place:'free', at:{x:-10.000000381469727, y:5}}}}}); await flush();
  s = shapes();
  const mid = (points, i) => (extent(points, i, Math.min) + extent(points, i, Math.max)) / 2;
  assert.ok(near(mid(s.clock, 0), T(-10), 0.003) && near(mid(s.clock, 1), T(5), 0.003));
  const freeZone = descendants(find(view, e => /^fw-visor-map/.test(e.attributes?.get('class') || ''))).find(e => e.dataset?.fwVisorZone === 'clock');
  assert.ok(at(freeZone, 'x') / 100 < extent(s.clock, 0, Math.min) && (at(freeZone, 'x') + at(freeZone, 'width')) / 100 > extent(s.clock, 0, Math.max));
  // Set to open right and up, the map shows it so.
  preview.FrameWorkUI.receiveState({...state, visor:{...visor, items:{...visor.items,
    panel:{...visor.items.panel, expand:{x:'right', y:'up'}}}}}); await flush();
  assert.equal(opens(), 'right up');
  // The Command Bar at its size in the headset; with it on, the clock and battery ride in it.
  preview.FrameWorkUI.receiveState({...state, visor:{...visor, bar_size:[0.5, 0.06], items:{...visor.items, bar:{...visor.items.bar, on:true}}}});
  await flush();
  s = shapes();
  assert.deepEqual(Object.keys(s).sort(), ['bar', 'panel']);
  assert.ok(near(extent(s.bar, 0, Math.max) - extent(s.bar, 0, Math.min), 0.5 / Math.cos(Math.atan(T(25))) ** 0, 0.03));
  assert.ok(near(D(extent(s.bar, 1, Math.max)), 25, 0.02), 'its top on the top edge, corners included');
  // The Diagnostics card, on at the top left, stands there on the map at the headset's size (and
  // stays when the Command Bar is on: only the clock and battery ride in it).
  const card = {on:true, place:'top-left', show:'always', opacity:90, zone:{left:6, right:6, up:6, down:6}};
  preview.FrameWorkUI.receiveState({...state, visor:{...visor, bar_size:[0.5, 0.06], items:{...visor.items,
    bar:{...visor.items.bar, on:true}, diagnostics:card}}});
  await flush();
  s = shapes();
  assert.deepEqual(Object.keys(s).sort(), ['bar', 'diagnostics', 'panel']);
  assert.ok(extent(s.diagnostics, 0, Math.max) < 0 && extent(s.diagnostics, 1, Math.min) > 0, 'top left');
  // (Turned to face the eye, it covers more of the flat map than its 0.22 out toward the corner.)
  const diagWidth = extent(s.diagnostics, 0, Math.max) - extent(s.diagnostics, 0, Math.min);
  assert.ok(diagWidth > 0.22 && diagWidth < 0.4, String(diagWidth));
  // Back to the panel: shown as the headset opens it, the rail alone; its tab opens the module.
  preview.FrameWorkUI.setView('panel'); await flush();
  assert.doesNotMatch(view.className, /fw-visor-view/);
  assert.ok(collapsed());
  find(view, e => e.attributes?.get('aria-label') === 'Cooling').fire('click'); await flush();
  assert.equal(find(view, e => e.className === 'fw-head-title')?.textContent, 'Cooling');
  preview.FrameWorkUI.dispose();
});

test('PC window: a slider or switch just used shows its change; a field being typed in waits', async () => {
  const head = new Element('head'); const body = new Element('body');
  const document = {head, body, activeElement:null, createElement: tag => new Element(tag),
    createElementNS: (_, tag) => new Element(tag), addEventListener() {}, removeEventListener() {},
    documentElement:new Element('html')};
  const state = {config:{modules:{customization:{enabled:true, theme:'classic'},
    dock_folders:{enabled:true, hide_grouped_icons:false, ignored_apps:[], root_members:[], folders:[]}}},
    themes:[], candidates:[]};
  const window = {FrameWorkDesktop:true, frameworkCall(payload) {
    const req = JSON.parse(payload);
    if (req.action === 'set_keyboard_theme') {
      const keyboard = state.config.modules.customization.keyboard ||= {};
      Object.assign(keyboard, req.arg.changes);
    }
    const value = req.action === 'customization_status' ? {movies:[], importable:[], keyboard_theme:{}} : state;
    queueMicrotask(() => window.FrameWorkUI?.receive(req.id, {ok:true, value:JSON.parse(JSON.stringify(value))}));
  }};
  vm.runInNewContext(source, {window, document, setInterval:() => 1, clearInterval() {}, setTimeout:() => 1,
    clearTimeout() {}, Date, Math, Promise});
  await flush();
  const panel = body.children.find(child => child.id === 'framework-main');
  window.FrameWorkUI.toggleMenu(); await flush(); await flush();
  window.FrameWorkUI.openPage('customization'); await flush(); await flush();
  openTab(panel, 'customization:keyboard'); await flush();
  const byLabel = label => find(panel, el => el.attributes.get('aria-label') === label);
  const preview = () => byLabel('Keyboard preview');
  // While a slider moves, the preview follows it (nothing is saved yet).
  let roundness = byLabel('Key roundness');
  roundness.fire('pointerdown'); roundness.value = 12; roundness.fire('input');
  assert.equal(preview().style['--kb-radius'], '12px', 'the preview follows the slider');
  assert.equal(state.config.modules.customization.keyboard, undefined, 'not saved while it moves');
  // Let go: saved, and drawn although the slider keeps the focus (the PC window's case).
  document.activeElement = roundness;
  roundness.fire('change'); await flush(); await flush();
  assert.equal(state.config.modules.customization.keyboard.roundness, 12);
  assert.equal(byLabel('Key roundness').value, 12);
  assert.match(panel.textContent, /12 px/);
  // The switch, focused after a click, likewise.
  const toggle = byLabel('Theme the Keyboard');
  document.activeElement = toggle;
  toggle.checked = true; toggle.fire('change'); await flush(); await flush();
  assert.equal(byLabel('Theme the Keyboard').checked, true, 'the switch shows on at once');
  assert.ok(!/switch one on/.test(panel.textContent), 'the preview no longer says it is only a preview');
  // A field being typed in is not rebuilt under the typing: the change waits for it to lose focus.
  const typing = new Element('input'); typing.type = 'text';
  panel.appendChild(typing); document.activeElement = typing;
  const before = byLabel('Key roundness');
  state.config.modules.customization.keyboard.roundness = 3;
  window.FrameWorkUI.receiveState(JSON.parse(JSON.stringify(state))); await flush();
  assert.equal(byLabel('Key roundness'), before, 'not redrawn while typing');
  window.FrameWorkUI.dispose();
});

test('idle polls never rebuild a page that does not show what changed', async () => {
  // The Command Bar's status changes every few seconds (its clock, battery and levels). A page that
  // does not draw the bar (the PC's settings pane, the Bracer, Visor and Monitors previews) used to
  // rebuild on each poll, replacing whatever was under the pointer.
  const open = (role, page) => {
    const head = new Element('head'), body = new Element('body');
    const document = {head, body, documentElement:new Element('html'), createElement:tag => new Element(tag),
      createElementNS:(_, tag) => new Element(tag), addEventListener() {}, removeEventListener() {}};
    const calls = [], polls = [];
    let tick = 0;
    const state = {config:{modules:{dock_folders:{enabled:true,root_members:[],folders:[]},control_strip:{enabled:true}}},
      themes:[], candidates:[], visor:{enabled:true, items:{clock:{on:true,place:'top-right',show:'always',opacity:90}}}};
    const window = {FrameWorkDesktop:true, FrameWorkDesktopRole:role, frameworkCall(raw) {
      const req = JSON.parse(raw); calls.push(req.action);
      // The bar's status: different on every read, as the live one is; the battery only now and then.
      const value = req.action === 'strip_status' ? {battery:{percent:tick < 2 ? 80 : 79}, clock:{hour24:true}, audio:{volume:++tick}} : state;
      queueMicrotask(() => window.FrameWorkUI?.receive(req.id, {ok:true, value}));
    }};
    vm.runInNewContext(source, {window, document, setInterval:(fn, ms) => { polls.push([fn, ms]); return 1; }, clearInterval() {},
      setTimeout:() => 1, clearTimeout() {}, Date, Math, Promise, JSON});
    window.FrameWorkUI.toggleMenu();
    const panel = body.children.find(e => e.id === 'framework-main');
    return {window, panel, calls, poll:async () => { for (const [fn, ms] of polls) if (ms === 5000) fn(); for (let i = 0; i < 4; i++) await flush(); }};
  };
  const content = panel => find(panel, e => e.className?.split?.(' ').includes('fw-content'));
  // The PC's settings pane never shows the bar: it does not even ask for its status.
  const controls = open('controls');
  controls.window.FrameWorkUI.setView('visor'); await flush(); await flush();
  const before = content(controls.panel);
  for (let i = 0; i < 3; i++) await controls.poll();
  assert.equal(controls.calls.filter(a => a === 'strip_status').length, 0, 'no bar, no bar status');
  assert.equal(content(controls.panel), before, 'the page stays as drawn');
  assert.ok(!controls.calls.includes('settings_status'), 'Systems does not poll General settings');
  controls.window.FrameWorkUI.openPage('customization'); await flush();
  const themePage = content(controls.panel);
  for (let i = 0; i < 3; i++) await controls.poll();
  assert.equal(content(controls.panel), themePage);
  assert.ok(!controls.calls.includes('splash_status'), 'the Theme tab does not scan startup folders');
  openTab(controls.panel, 'customization:startup'); await flush();
  openTab(controls.panel, 'customization:theme'); await flush();
  openTab(controls.panel, 'customization:startup'); await flush();
  for (const action of ['splash_status', 'customization_status'])
    assert.equal(controls.calls.filter(name => name === action).length, 2, action + ' fetched on each visit');
  // The Bracer's preview: no bar there either.
  const bracer = open('preview');
  bracer.window.FrameWorkUI.setView('bracer'); await flush(); await flush();
  await bracer.poll();
  assert.equal(bracer.calls.filter(a => a === 'strip_status').length, 0);
  // The Visor's map shows the bar's clock and battery: a new reading of anything else leaves it be;
  // the battery changing redraws it.
  const visor = open('preview');
  visor.window.FrameWorkUI.setView('visor'); await flush(); await flush();
  await visor.poll();
  const drawn = content(visor.panel);
  assert.ok(drawn && visor.calls.includes('strip_status'));
  await visor.poll();
  assert.equal(content(visor.panel), drawn, 'only the levels changed: kept');
  await visor.poll();
  assert.notEqual(content(visor.panel), drawn, 'the battery changed: redrawn');
  for (const view of [controls, bracer, visor]) view.window.FrameWorkUI.dispose();
});

test('PC app Modules tab: each module with its own switch, kept open while it is off', async () => {
  const head=new Element('head'),body=new Element('body');
  const document={head,body,documentElement:new Element('html'),createElement:tag=>new Element(tag),visibilityState:'visible',
    createElementNS:(_,tag)=>new Element(tag),addEventListener(){},removeEventListener(){}};
  const state={config:{modules:{dock_folders:{enabled:true,root_members:[],folders:[]},control_strip:{enabled:false},
    controls:{enabled:true},cooling:{enabled:false,profile:'stock'},capture:{enabled:true,screenshots:false}}},
    themes:[{id:'classic',colors:{accent:'#ffae70'}}],candidates:[]};
  const calls=[],polls=new Map();
  let coolingReading={stock_control:true,rpm_estimate:3300,hottest:null,pwm:35,fan_alarm:0};
  const window={FrameWorkDesktop:true,FrameWorkDesktopRole:'controls',frameworkCall(raw){
    const req=JSON.parse(raw);calls.push(req);
    if(req.action==='set_module_enabled')state.config.modules[req.arg.module_id].enabled=req.arg.enabled;
    if(req.action==='set_capture_parts')Object.assign(state.config.modules.capture,req.arg.parts);
    const value=req.action==='cooling_status'?coolingReading:
      req.action==='controls_status'?{settings:{aux:{enabled:false},screenshots:{folder:'',to_steam:true,to_pc:false}},
        status:{available:true,running:true,aux:{head_pointer:true}}}:state;
    queueMicrotask(()=>window.FrameWorkUI.receive(req.id,{ok:true,value}));
  }};
  vm.runInNewContext(source,{window,document,setInterval:(fn,ms)=>{polls.set(ms,fn);return ms;},clearInterval(){},
    setTimeout:()=>1,clearTimeout(){},Date,Math,Promise,JSON});
  window.FrameWorkUI.toggleMenu();window.FrameWorkUI.receiveState(state);await flush();
  const panel=body.children.find(e=>e.id==='framework-main'),byLabel=label=>find(panel,e=>e.getAttribute('aria-label')===label);
  const moduleTitle=(aria,name,on)=>{
    const toggle=byLabel(aria), text=toggle.parentNode.parentNode.children[0], [title]=text.children;
    assert.equal(title.textContent,name);
    assert.equal(toggle.checked,on);
    assert.ok(title.children[0].classList.contains('fw-module-dot'));
    assert.equal(title.children[0].classList.contains('fw-on'),on);
    return text;
  };
  for(const [page,name] of [['home','Apps'],['diagnostics','Diagnostics'],['devices','Devices'],
    ['customization','Customization'],['controls','Controls']]){
    window.FrameWorkUI.openPage(page);await flush();await flush();
    const title=moduleTitle('Enable '+name+' module',name,true);
    if(page==='home'){
      const card=title.parentNode.parentNode.parentNode, tools=byLabel('Add app or folder').parentNode;
      assert.equal(tools,byLabel('Unlock layout').parentNode);
      assert.deepEqual(card.parentNode.children.slice(0,2),[card,tools]);
      assert.equal(card.parentNode.children[2].textContent,'Quick Access');
    }
    if(page==='controls') assert.equal(title.children[1].textContent,
      "No controllers: the aux button is SteamVR's head pointer for now.");
  }
  assert.equal(panel.style['--fw-theme-accent'],'#ffae70');
  assert.ok(!find(panel,e=>e.classList.contains('fw-status-good')),'the themed switch dot indicates Controls is enabled');
  window.FrameWorkUI.openPage('cooling');await flush();await flush();
  // Off: its page stays, with its switch alone (the headset's rail would have no Cooling to open).
  assert.equal(moduleTitle('Enable Cooling module','Cooling',false).children[1].textContent,'Steam Defaults Active');
  assert.ok(!byLabel('Choose Cooling profile'));
  assert.ok(!find(panel,e=>e.className==='fw-head-title'),'the Modules tab names the page');
  byLabel('Enable Cooling module').checked=true;byLabel('Enable Cooling module').fire('change');await flush();await flush();
  assert.deepEqual(calls.findLast(c=>c.action==='set_module_enabled').arg,{module_id:'cooling',enabled:true});
  assert.ok(byLabel('Choose Cooling profile'),'on: the rest of Cooling');
  const cooling=moduleTitle('Enable Cooling module','Cooling',true);
  assert.equal(cooling.children[1].textContent,'Stock cooling is active');
  assert.ok(!find(panel,e=>e.classList.contains('fw-cooling-status')));
  coolingReading={...coolingReading,fan_alarm:1};
  polls.get(3000)();await flush();
  assert.equal(moduleTitle('Enable Cooling module','Cooling',true),cooling,'readings update without rebuilding the switch');
  assert.equal(cooling.children[1].textContent,'Check the fan controller');
  // Capture: its two parts' switches; with one on, its tab is open without a click.
  window.FrameWorkUI.openPage('capture');await flush();await flush();
  moduleTitle('Enable Recording Capture','Recording',true);
  moduleTitle('Enable Screenshot Capture','Screenshots',false);
  assert.ok(!byLabel('Enable Capture module'));
  const tabs=descendants(panel).filter(e=>e.dataset?.fwTab?.startsWith('capture:'));
  assert.deepEqual(tabs.map(e=>[e.textContent,e.getAttribute('aria-selected')]),[['Recording','true']],'one part on: its tab, open');
  assert.ok(byLabel('Recording folder'));
  byLabel('Enable Screenshot Capture').checked=true;byLabel('Enable Screenshot Capture').fire('change');
  await flush();await flush();
  moduleTitle('Enable Recording Capture','Recording',true);
  moduleTitle('Enable Screenshot Capture','Screenshots',true);
  window.FrameWorkUI.dispose();
});

test('a page is not rebuilt for what changes while FrameWork is simply in use', async () => {
  // Recording seconds, copy progress, where the eyes are and the Bracers' tracking change every
  // second or so while recording or wearing the headset. They rebuilt the open page each time,
  // swapping what the pointer was over (the stutter reported after v1.1.3-beta.5).
  const head = new Element('head'), body = new Element('body');
  const document = {head, body, documentElement:new Element('html'), createElement:tag => new Element(tag), visibilityState:'visible',
    createElementNS:(_, tag) => new Element(tag), addEventListener() {}, removeEventListener() {}};
  const base = () => ({config:{modules:{dock_folders:{enabled:true,root_members:[],folders:[]},control_strip:{enabled:false},
      capture:{enabled:true,recording:{to_pc:true}}}},
    themes:[], candidates:[], visor:{enabled:true, gaze:'tracking', items:{clock:{on:true,place:'top-right',show:'look',opacity:90}}},
    capture:{recording:true, since:1000, seconds:5, copy:{sending:'a.mp4', progress:.1, error:''}},
    panel_state:{available:true, bracer:{on:true,tracked:true,open:false,module:''}}});
  const window = {FrameWorkDesktop:true, FrameWorkDesktopRole:'controls', frameworkCall(raw) {
    const req = JSON.parse(raw);
    const value = req.action === 'controls_status' ? {settings:{screenshots:{folder:'',to_steam:true,to_pc:false}},status:{}} : base();
    queueMicrotask(() => window.FrameWorkUI.receive(req.id, {ok:true, value}));
  }};
  vm.runInNewContext(source, {window, document, setInterval:() => 1, clearInterval() {}, setTimeout:() => 1, clearTimeout() {}, Date, Math, Promise, JSON});
  window.FrameWorkUI.toggleMenu(); window.FrameWorkUI.receiveState(base()); await flush();
  const panel = body.children.find(e => e.id === 'framework-main');
  const content = () => find(panel, e => e.className?.split?.(' ').includes('fw-content'));
  window.FrameWorkUI.openPage('capture'); await flush(); await flush();
  const drawn = content();
  assert.match(panel.textContent, /Copying a\.mp4 to the PC… 10%/);
  for (let i = 0; i < 4; i++) {
    const next = base();
    next.capture.seconds = 6 + i; next.capture.copy.progress = .2 + i * .2;
    next.visor.gaze = i % 2 ? 'tracking' : 'waiting'; next.panel_state.bracer.tracked = i % 2 === 1;
    window.FrameWorkUI.receiveState(next); await flush();
  }
  assert.equal(content(), drawn, 'the Capture page stays as drawn');
  assert.match(panel.textContent, /Copying a\.mp4 to the PC… 80%/, 'its copy progress kept up to date in place');
  // A real change still redraws: the recording stops.
  const stopped = base(); stopped.capture.recording = false;
  window.FrameWorkUI.receiveState(stopped); await flush();
  assert.notEqual(content(), drawn);
  // The Visor's Look line follows the eyes in place.
  window.FrameWorkUI.setView('visor'); await flush(); await flush();
  openTab(panel, 'visor:behavior'); await flush();
  const look = content(), line = () => find(panel, e => e.tag === 'p' && e.dataset?.fwLooks === 'true');
  assert.ok(line(), 'the Look line');
  const waiting = base(); waiting.capture.recording = false; waiting.visor.gaze = 'waiting';
  window.FrameWorkUI.receiveState({...waiting, visor:{...waiting.visor, gaze:'tracking'}}); await flush();
  const tracking = line().textContent;
  window.FrameWorkUI.receiveState(waiting); await flush();
  assert.equal(content(), look, 'the Visor page stays as drawn');
  assert.notEqual(line().textContent, tracking, 'its Look line follows the eyes');
  window.FrameWorkUI.dispose();
});

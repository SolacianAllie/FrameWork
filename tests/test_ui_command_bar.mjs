// The Command Bar: its items, status marks and streaming pips. Split from test_main_ui.mjs (roadmap I-4).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import vm from 'node:vm';
import { Element, descendants, find, flush, openTab, source } from './helpers/main_ui_dom.mjs';

test('Command Bar items, Wi-Fi strength, volume, power marks, and panel sides', async () => {
  const head = new Element('head'); const body = new Element('body');
  const document = {head, body, createElement: tag => new Element(tag), createElementNS: (_,tag) => new Element(tag),
    addEventListener() {}, removeEventListener() {}};
  const state = {config:{modules:{control_strip:{enabled:true,hide_tray:true},
    customization:{enabled:true,theme:'classic',profiles:[]},
    dock_folders:{enabled:true,hide_grouped_icons:false,sound_enabled:false,root_members:[],folders:[]}}}, recovered:false};
  const strip = {battery:{percent:64,state:'Charging',charging:true,plugged:true}, radios:{wifi:true,airplane:false},
    wifi_signal:-70, audio:{available:true,volume:40,muted:false}, stream_links:0, tray:{}};
  const calls = [];
  const layouts = [];
  const native = {attached:false, stripDetached:false, attach() {}, zoom() {}, reset() {}, strip() {},
    layout: (...values) => layouts.push(values)};
  const window = {frameworkPanel:native, devicePixelRatio:1, handlers:{}, addEventListener(name, fn) { this.handlers[name] = fn; }, removeEventListener() {},
    frameworkCall(payload) {
      const req = JSON.parse(payload);
      calls.push([req.action, req.arg]);
      if (req.action === 'set_strip_item') (state.config.modules.control_strip.items ||= {})[req.arg.item] = req.arg.enabled;
      if (req.action === 'set_panel_sides') Object.assign(state.config.modules.dock_folders, req.arg);
      if(req.action==='set_module_order')state.config.modules.dock_folders.module_order=req.arg.order;
      if (req.action === 'set_strip_order') state.config.modules.control_strip[req.arg.kind === 'cards' ? 'card_order' : 'button_order'] = req.arg.order;
      if (req.action === 'set_clock_size') state.config.modules.control_strip.clock_size = req.arg.size;
      if (req.action === 'set_battery_size') state.config.modules.control_strip.battery_size = req.arg.size;
      if (req.action === 'strip_action' && req.arg.name === 'volume') strip.audio.volume = req.arg.value;
      if (req.action === 'strip_action' && req.arg.name === 'mute') strip.audio.muted = req.arg.enabled;
      if (req.action === 'strip_action' && req.arg.name === 'pc_audio_mirror') Object.assign(strip.pc_audio_mirror, {on:req.arg.enabled, active:req.arg.enabled});
      if (req.action === 'strip_action' && req.arg.name === 'pc_audio_mirror_device') strip.pc_audio_mirror.device = req.arg.device;
      queueMicrotask(() => window.FrameWorkUI?.receive(req.id,
        {ok:true,value:['strip_status', 'strip_action'].includes(req.action) ? strip : state}));
    }};
  vm.runInNewContext(source, {window,document,setInterval:() => 1,clearInterval:() => {},
    setTimeout:() => 1,clearTimeout:() => {},Date,Math});
  await flush();
  const panel = body.children.find(child => child.id === 'framework-main');
  window.FrameWorkUI.toggleMenu(); await flush(); await flush();
  const byLabel = label => find(panel, el => el.attributes.get('aria-label') === label);
  const bar = () => find(panel, el => el.dataset?.fwComponent === 'framework.control_strip');

  // Wi-Fi: -70 dBm lights the dot and the first arc only.
  const wifi = byLabel('Wi-Fi on · fair signal (-70 dBm)');
  assert.equal(wifi.dataset.fwSignal, '1');
  const arcs = descendants(wifi).filter(el => el.tag === 'path' && el.attributes.has('stroke-opacity'));
  assert.deepEqual(arcs.map(el => el.attributes.get('stroke-opacity')), ['1', '1', '0.3', '0.3']);
  // Battery: plug with a bolt while charging.
  assert.ok(find(bar(), el => el.attributes.get('aria-label') === 'Plugged in, charging'));
  strip.battery = {percent:100, state:'Plugged in · not charging (full)', charging:false, plugged:true};
  // Volume: the speaker opens a slider row inside the bar; releasing the slider sets the volume.
  assert.ok(!find(bar(), el => el.className === 'fw-strip-row'));
  // The speaker shows the level: a dot up to 25%, then one more (larger) wave per quarter.
  const waves = () => descendants(byLabel(`Volume ${strip.audio.volume}%${strip.audio.muted ? ', muted' : ''}`))
    .filter(el => el.attributes?.has?.('data-fw-wave')).length;
  assert.equal(byLabel('Volume 40%').dataset.fwVolumeLevel, '2');
  assert.equal(waves(), 2, 'dot and one wave at 26-50%');
  const levels = [];
  // Opening and closing the slider redraws the bar from the (shared) status object.
  const redraw = () => { const b = find(bar(), el => /^Volume \d+%/.test(el.attributes?.get?.('aria-label') || '')); b.fire('click'); b.fire('click'); };
  for (const volume of [0, 1, 25, 26, 50, 51, 75, 76, 100]) {
    strip.audio.volume = volume; redraw();
    levels.push(waves());
  }
  assert.deepEqual(levels, [0, 1, 1, 2, 2, 3, 3, 4, 4], 'dot then waves; marks counted as dot + waves');
  strip.audio.volume = 40; redraw();
  byLabel('Volume 40%').fire('click');
  const slider = find(bar(), el => el.tag === 'input' && el.attributes.get('aria-label') === 'Volume');
  assert.equal(slider.value, 40);
  slider.fire('pointerdown'); slider.value = 65; slider.fire('input');
  assert.equal(find(bar(), el => el.className === 'fw-volume-value').textContent, '65%');
  // The volume follows the slider while it moves, and so do the speaker icons.
  assert.deepEqual(calls.at(-1), ['strip_action', {name:'volume', value:65, live:true}]);
  assert.equal(find(bar(), el => /^Volume 40%/.test(el.attributes?.get?.('aria-label') || '')).dataset.fwVolumeLevel, '3');
  slider.value = 70; slider.fire('input'); slider.value = 72; slider.fire('input');
  await flush(); await flush();
  assert.deepEqual(calls.filter(c => c[1]?.live).map(c => c[1].value), [65, 72], 'one request at a time, the latest value next');
  slider.value = 65; slider.fire('change'); await flush(); await flush();
  assert.deepEqual(calls.at(-1), ['strip_action', {name:'volume', value:65}]);
  assert.ok(find(bar(), el => el.attributes.get('aria-label') === 'Plugged in, not charging'), 'plug with a check mark');
  byLabel('Mute').fire('click'); await flush(); await flush();
  assert.deepEqual(calls.at(-1), ['strip_action', {name:'mute', enabled:true}]);
  assert.ok(byLabel('Volume 65%, muted'));
  assert.equal(byLabel('Volume 65%, muted').dataset.fwVolumeLevel, 'muted', 'muted: the speaker with a slash');
  assert.equal(waves(), 0);
  byLabel('Unmute').fire('click'); await flush(); await flush();
  // Mirror Audio (a paired PC): a switch at the bottom of the volume card naming the PC's device, and
  // the Mirror Device chosen under it from the PC's outputs.
  strip.pc_audio_mirror = {on:false, active:false, speakers:'FiiO K5 Pro', reason:'', device:'',
    devices:[{name:'alsa_output.fiio', label:'FiiO K5 Pro'}, {name:'alsa_output.spdif', label:'Digital Stereo (IEC958)'}]};
  strip.microphone = {available:true, volume:80, muted:false};
  byLabel('Mute').fire('click'); await flush(); await flush();   // any action rereads the bar
  const mirror = () => find(bar(), el => el.attributes?.get?.('aria-label') === 'Mirror Audio to the headset and the Mirror Device');
  assert.equal(mirror().checked, false);
  const rows = bar().children.filter(el => /fw-strip-row/.test(el.className)).map(el => el.className);
  assert.deepEqual(rows.slice(-3), ['fw-strip-row', 'fw-strip-row fw-mirror-row', 'fw-strip-row fw-mirror-device'],
    'the microphone, then Mirror Audio and its device last');
  assert.match(find(bar(), el => el.className === 'fw-strip-row fw-mirror-row').textContent, /Mirror Audio.*Headset \+ FiiO K5 Pro/);
  mirror().checked = true; mirror().fire('change'); await flush(); await flush();
  assert.deepEqual(calls.at(-1), ['strip_action', {name:'pc_audio_mirror', enabled:true}]);
  assert.equal(mirror().checked, true);
  const deviceToggle = () => byLabel('Choose the Mirror Device');
  assert.equal(deviceToggle().textContent, 'Mirror Device: Automatic (FiiO K5 Pro)');
  deviceToggle().fire('click'); await flush();
  find(bar(), el => el.dataset?.fwChoice === 'alsa_output.spdif').fire('click'); await flush(); await flush();
  assert.deepEqual(calls.at(-1), ['strip_action', {name:'pc_audio_mirror_device', device:'alsa_output.spdif'}]);
  assert.equal(deviceToggle().textContent, 'Mirror Device: Digital Stereo (IEC958)');
  assert.ok(!find(bar(), el => el.className === 'fw-picker-list'), 'closed once chosen');
  // Not playing while on: the PC's reason (a chosen device switched off is never swapped for another).
  Object.assign(strip.pc_audio_mirror, {active:false, reason:'Digital Stereo (IEC958) is not connected'});
  delete strip.microphone;
  byLabel('Unmute').fire('click'); await flush(); await flush();
  assert.match(find(bar(), el => el.className === 'fw-strip-row fw-mirror-row').textContent, /is not connected/);
  // One card at a time: the volume card is opened again where the test uses its mute button.
  const openVolume = () => { if (!byLabel('Mute') && !byLabel('Unmute'))
    find(bar(), el => /^Volume \d+%/.test(el.attributes?.get?.('aria-label') || '')).fire('click'); };

  // Streaming card: a card per link above the general state; Stop Streaming needs a second tap.
  strip.tray = {streaming:{present:true, label:'Streaming from Veratus-PC'}}; strip.stream_links = 2;
  strip.stream = {host:'Veratus-PC', links:[
    {name:'Wireless Adapter', connected:true, quality:'Excellent', packet_loss_percent:0, ping_ms:2},
    {name:'Wi-Fi Connection', connected:true, quality:'Good', packet_loss_percent:0.5, ping_ms:2.2}]};
  byLabel('Mute').fire('click'); await flush(); await flush();   // any action rereads the bar
  byLabel('Streaming from Veratus-PC · Multi-Link').fire('click');
  const streamCard = find(bar(), el => el.className === 'fw-stream-panel');
  assert.deepEqual(streamCard.children.map(el => el.className), ['fw-stream-link', 'fw-stream-link', 'fw-stream-general']);
  assert.match(streamCard.children[2].textContent, /^Veratus-PC · Multi-Link Streaming/);
  const hostPaths = descendants(streamCard.children[2]).filter(el => el.tag === 'path');
  assert.ok(hostPaths.length && hostPaths.every(el => /^url\(#fw-glyph-/.test(el.attributes.get('fill'))),
    'the computer icon uses the theme gradient');
  const lit = name => descendants(find(bar(), el => el.dataset?.fwLink === name))
    .filter(el => el.attributes.has('data-fw-arc') && el.attributes.get('fill-opacity') === '1').length;
  assert.deepEqual([lit('Wireless Adapter'), lit('Wi-Fi Connection')], [3, 2], "Steam's signal arcs show each link's quality");
  assert.ok(!bar().textContent.includes('Ping'), 'link details start collapsed');
  byLabel('Wi-Fi Connection: active').fire('click');
  assert.match(find(bar(), el => el.dataset?.fwLink === 'Wi-Fi Connection').textContent, /QualityGoodPacket loss0.5%Ping2.2 ms/);
  const stopButton = () => find(bar(), el => el.tag === 'button' && /Stop Streaming|Tap again to stop/.test(el.textContent));
  stopButton().fire('click');
  assert.notEqual(calls.at(-1)[1]?.name, 'stop_streaming', 'the first tap only arms it');
  assert.equal(stopButton().textContent, 'Tap again to stop');
  stopButton().fire('click'); await flush(); await flush();
  assert.deepEqual(calls.at(-1), ['strip_action', {name:'stop_streaming', confirm:true}]);
  // Not streaming: the card lists PCs to start a VR stream from instead of Stop Streaming.
  strip.stream_links = 0;
  strip.stream = {host:'', active:false, links:[], hosts:[{name:'Veratus-PC', id:'57', online:true}, {name:'Laptop', id:'12', online:false}]};
  openVolume(); byLabel('Unmute').fire('click'); await flush(); await flush();
  if (!find(bar(), el => el.className === 'fw-stream-panel')) byLabel('Streaming from Veratus-PC').fire('click');
  assert.ok(!stopButton(), 'nothing to stop without a stream');
  const startButton = id => find(find(bar(), el => el.dataset?.fwHost === id), el => el.tag === 'button');
  assert.equal(startButton('12').disabled, true, 'an offline PC cannot be started');
  startButton('57').fire('click'); await flush(); await flush();
  assert.deepEqual(calls.at(-1), ['strip_action', {name:'start_streaming', host:'57'}]);
  strip.tray = {}; strip.stream = {links:[], hosts:[]};
  openVolume(); byLabel('Mute').fire('click'); await flush(); await flush();

  // Microphone: its own row under the volume, with mute and a slider that follows live.
  strip.microphone = {available:true, volume:80, muted:false};
  const volumeButton = () => find(bar(), el => /^Volume \d+%/.test(el.attributes?.get?.('aria-label') || ''));
  volumeButton().fire('click');
  if (!find(bar(), el => el.attributes?.get?.('aria-label') === 'Microphone')) volumeButton().fire('click');
  const micSlider = find(bar(), el => el.tag === 'input' && el.attributes.get('aria-label') === 'Microphone');
  assert.equal(micSlider.value, 80);
  micSlider.fire('pointerdown'); micSlider.value = 30; micSlider.fire('input');
  assert.deepEqual(calls.at(-1), ['strip_action', {name:'mic_volume', value:30, live:true}]);
  micSlider.fire('change'); await flush(); await flush();
  assert.deepEqual(calls.at(-1), ['strip_action', {name:'mic_volume', value:30}]);
  byLabel('Mute microphone').fire('click'); await flush(); await flush();
  assert.deepEqual(calls.at(-1), ['strip_action', {name:'mic_mute', enabled:true}]);

  // Notifications: a bell just left of the battery with an unread badge; its card in the bar.
  strip.notifications = {available:true, unread:2, unviewed:1,
    items:[{id:'11', kind:'sale', title:'Wishlist sale', detail:'1 game from your wishlist is on sale', timestamp:Math.floor(Date.now() / 1000) - 7200, read:false, count:1},
           {id:'12', kind:'friend', title:'Friend request', detail:'Someone sent you a friend request', timestamp:1, read:true, count:1}]};
  byLabel('Mute microphone')?.fire('click'); await flush(); await flush();
  const toolbar = bar().children;
  const bellAt = toolbar.findIndex(el => el.attributes?.get?.('aria-label') === 'Notifications: 2 unread');
  assert.ok(bellAt > 0, 'the bell is on the bar');
  assert.equal(toolbar[bellAt + 1].className, 'fw-strip-spacer', 'the last of the buttons, in their default order');
  assert.equal(find(toolbar[bellAt], el => el.className === 'fw-note-badge').textContent, '2');
  toolbar[bellAt].fire('click'); await flush(); await flush();
  assert.deepEqual(calls.at(-1), ['strip_action', {name:'notification', do:'viewed'}], 'opening it is seeing it, as in Steam');
  const notesCard = () => find(bar(), el => el.className === 'fw-note-panel');
  assert.ok(notesCard());
  assert.ok(!find(bar(), el => el.attributes?.get?.('aria-label') === 'Microphone'), 'one card at a time: the volume card closed');
  assert.match(find(notesCard(), el => el.dataset?.fwNote === '11').textContent, /Wishlist sale2 h1 game from your wishlist is on sale/);
  assert.ok(find(notesCard(), el => el.dataset?.fwNote === '11').className.includes('fw-unread'));
  const inNote = (id, label) => find(find(notesCard(), el => el.dataset?.fwNote === id), el => el.attributes?.get?.('aria-label') === label);
  for (const id of ['11', '12']) {
    const buttons = find(notesCard(), el => el.dataset?.fwNote === id).children.filter(el => el.tag === 'button');
    assert.deepEqual(buttons.map(el => el.attributes.get('aria-label')), ['View', 'Dismiss'], 'every notification: view and dismiss');
    assert.ok(buttons.every(el => el.className.includes('fw-strip-btn')), "sized and highlighted like the bar's buttons");
  }
  inNote('11', 'View').fire('click'); await flush(); await flush();
  assert.deepEqual(calls.at(-1), ['strip_action', {name:'notification', do:'view', id:'11'}]);
  inNote('12', 'Dismiss').fire('click');
  assert.notEqual(calls.at(-1)[1]?.do, 'dismiss', 'dismissing asks for a second tap');
  inNote('12', 'Tap again to dismiss').fire('click'); await flush(); await flush();
  assert.deepEqual(calls.at(-1), ['strip_action', {name:'notification', do:'dismiss', id:'12'}]);
  find(notesCard(), el => el.tag === 'button' && el.textContent === 'Mark All Read').fire('click'); await flush(); await flush();
  assert.deepEqual(calls.at(-1), ['strip_action', {name:'notification', do:'read_all'}]);
  strip.notifications = {available:true, unread:0, unviewed:0, items:[]};
  byLabel('Notifications: 2 unread')?.fire('click'); await flush();
  if (!notesCard()) byLabel('Notifications').fire('click');
  assert.match(notesCard().textContent, /No new notifications/);
  byLabel('Notifications').fire('click'); await flush();
  assert.ok(!notesCard(), 'the bell closes it again');
  byLabel('Notifications').fire('click'); await flush();
  volumeButton().fire('click'); await flush();
  assert.ok(!notesCard() && find(bar(), el => el.attributes?.get?.('aria-label') === 'Microphone'),
    'opening another card closes the open one');
  volumeButton().fire('click'); await flush();

  // Settings: a switch per Command Bar item beside the modules, and the two side choices.
  byLabel('FrameWork settings').fire('click'); await flush(); openTab(panel, 'manage:bar');
  const items = descendants(panel).filter(el => el.dataset?.fwStripItem).map(el => el.dataset.fwStripItem);
  // Cards (the tabs on the bar's top edge) first, then its buttons, each with its icon.
  assert.deepEqual(items, ['clock', 'battery', 'wifi', 'bluetooth', 'airplane', 'audio', 'room_view', 'playspace', 'streaming',
    'record', 'notifications']);
  const barItems = find(panel, el => el.dataset?.fwGroup === 'Command Bar Items');
  assert.deepEqual(descendants(barItems).filter(el => el.className === 'fw-subhead').map(el => el.textContent), ['Cards', 'Buttons']);
  assert.ok(descendants(barItems).filter(el => el.className?.includes?.('fw-set-iconic')).length === 11, 'every item has its icon');
  // The lock in line with the title puts each list in order; the bar follows.
  assert.ok(!find(barItems, el => el.dataset?.fwArrange), 'locked: nothing moves');
  find(barItems, el => el.attributes?.get?.('aria-label') === 'Unlock Command Bar order').fire('click'); await flush();
  const arranged = id => find(find(panel, el => el.dataset?.fwGroup === 'Command Bar Items'), el => el.dataset?.fwArrange === id);
  arranged('battery').fire('keydown', {altKey:true, key:'ArrowLeft'}); await flush(); await flush();
  assert.deepEqual(calls.at(-1), ['set_strip_order', {kind:'cards', order:['battery', 'clock']}]);
  assert.ok(find(bar(), el => el.className?.includes?.('fw-battery-chip')).className.includes('fw-tab-left'), 'the battery on the left corner');
  assert.ok(find(bar(), el => el.className?.includes?.('fw-clock-tab')).className.includes('fw-tab-right'));
  arranged('notifications').fire('keydown', {altKey:true, key:'ArrowUp'}); await flush(); await flush();
  assert.deepEqual(calls.at(-1)[1].order.slice(-3), ['streaming', 'notifications', 'record']);
  const labelsNow = bar().children.map(el => el.attributes?.get?.('aria-label') || el.className);
  assert.equal(labelsNow[labelsNow.indexOf('Notifications') + 1], 'Record what you see', 'the bar shows them in that order');
  find(panel, el => el.attributes?.get?.('aria-label') === 'Lock Command Bar order').fire('click'); await flush();
  delete state.config.modules.control_strip.card_order; delete state.config.modules.control_strip.button_order;
  window.FrameWorkUI.receiveState(state); await flush();
  // Its sizes and docking are under Fit (Buttons, Fit and Behavior, as the Bracers' are).
  openTab(panel, 'bar:fit');
  // Clock Size: three steps; the chosen one is pressed.
  const clockChoice = size => find(panel, el => el.tag === 'button' && el.dataset?.fwClockSize === size);
  assert.equal(clockChoice('small').attributes.get('aria-pressed'), 'true');
  clockChoice('large').fire('click'); await flush(); await flush();
  assert.deepEqual(calls.at(-1), ['set_clock_size', {size:'large'}]);
  assert.equal(find(bar(), el => el.className?.includes?.('fw-clock-tab')).dataset.fwClockSize, 'large', 'the clock grows');
  assert.equal(clockChoice('large').attributes.get('aria-pressed'), 'true');
  assert.equal(clockChoice('large').textContent, 'L', 'sizes are S/M/L buttons');
  // Battery Size: the same three steps; the tab scales and the bar leaves room above it.
  const batteryChoice = size => find(panel, el => el.tag === 'button' && el.dataset?.fwBatterySize === size);
  assert.equal(batteryChoice('small').attributes.get('aria-pressed'), 'true');
  batteryChoice('medium').fire('click'); await flush(); await flush();
  assert.deepEqual(calls.at(-1), ['set_battery_size', {size:'medium'}]);
  assert.equal(find(bar(), el => el.tag === 'span' && el.dataset?.fwBatterySize).dataset.fwBatterySize, 'medium');
  assert.equal(bar().fwVars['--fw-battery-scale'], String(34 / 28));
  assert.equal(batteryChoice('medium').attributes.get('aria-pressed'), 'true');
  // The bar's items are listed in two columns of switches under Buttons.
  openTab(panel, 'bar:buttons');
  const itemGroup = find(panel, el => el.dataset?.fwGroup === 'Command Bar Items');
  assert.ok(find(itemGroup, el => el.className === 'fw-set-grid' && find(el, item => item.dataset?.fwStripItem === 'audio')));
  const audioSwitch = byLabel('Show Audio on the Command Bar');
  audioSwitch.checked = false; audioSwitch.fire('change'); await flush(); await flush();
  assert.deepEqual(state.config.modules.control_strip.items, {audio:false});
  assert.ok(!byLabel('Volume 65%, muted') && !byLabel('Volume 65%'), 'a switched-off item leaves the bar');
  assert.ok(!find(bar(), el => el.className === 'fw-strip-row'));
  const batterySwitch = byLabel('Show Battery on the Command Bar');
  batterySwitch.checked = false; batterySwitch.fire('change'); await flush(); await flush();
  assert.ok(!find(bar(), el => el.className?.includes?.('fw-battery-meter')));

  assert.ok(!panel.className.includes('fw-nav-left'));
  openTab(panel, 'manage:panel');
  // Modules in the rail's order, with a lock at the title's right that puts them in a new one; Icons holds the size.
  assert.ok(find(panel, el => el.dataset?.fwGroup === 'Icons') && !find(panel, el => el.dataset?.fwGroup === 'Icons and Order'));
  const modulesGroup = () => find(panel, el => el.dataset?.fwGroup === 'Modules');
  find(modulesGroup(), el => el.attributes?.get?.('aria-label') === 'Unlock module order').fire('click'); await flush();
  find(modulesGroup(), el => el.dataset?.fwArrange === 'home').fire('keydown', {altKey:true, key:'ArrowRight'}); await flush(); await flush();
  assert.deepEqual(calls.at(-1)[0], 'set_module_order');
  assert.deepEqual(calls.at(-1)[1].order.slice(0, 2), ['cooling', 'home']);
  assert.equal(find(modulesGroup(), el => el.dataset?.fwArrange)?.dataset.fwArrange, 'cooling', 'the list follows the new order');
  find(modulesGroup(), el => el.attributes?.get?.('aria-label') === 'Lock module order').fire('click'); await flush();
  delete state.config.modules.dock_folders.module_order; window.FrameWorkUI.receiveState(state); await flush();
  // NavBar Side left Settings; a side saved before still applies.
  assert.ok(!find(panel, el => el.dataset?.fwSide), 'no panel side choices in Settings');
  assert.doesNotMatch(panel.textContent, /NavBar Side/);
  state.config.modules.dock_folders.nav_side = 'left'; window.FrameWorkUI.receiveState(state); await flush();
  assert.ok(panel.className.includes('fw-nav-left'), 'a saved left navigation bar still shows on the left');
  state.config.modules.dock_folders.nav_side = 'right';
  // Gaps beside and above the window, and where the Command Bar sits.
  native.stripPlace = place => { calls.push(['stripPlace', place]); native.stripDetached = true; native.stripDock = place; };
  native.stripDock = -1;
  window.FrameWorkUI.receiveState(state); await flush();
  openTab(panel, 'manage:panel'); openTab(panel, 'panel:fit');
  byLabel('Panel Gap: larger').fire('click'); await flush(); await flush();
  assert.deepEqual(calls.at(-1), ['set_panel_gaps', {dock_gap:3.5}]);
  assert.ok(!byLabel('Command Bar Gap: smaller'), 'the Command Bar docks from its own settings');
  assert.doesNotMatch(panel.textContent, /dropping the panel beside the window/, 'no docking how-to');
  // Settings → Command Bar → Fit: its own gap and width.
  openTab(panel, 'manage:bar'); openTab(panel, 'bar:fit');
  byLabel('Command Bar Gap: smaller').fire('click'); await flush(); await flush();
  assert.deepEqual(calls.at(-1), ['set_panel_gaps', {bar_gap:2.5}]);
  assert.ok(!find(panel, el => el.dataset?.fwBarPlace), 'no Command Bar position buttons');
  // Command Bar width: as wide as the panel, or across the whole top of the window.
  assert.equal(byLabel('Command Bar as wide as the panel').attributes.get('aria-pressed'), 'true');
  byLabel('Command Bar across the top of the window').fire('click'); await flush();
  assert.deepEqual(calls.at(-1), ['stripPlace', 3]);
  // Settings → Bracers: this Bracer at the top, then Buttons, Fit and Behavior tabs.
  native.wristSettings = {on:true, hand:'left', size:0.045, railSize:0.045, railStep:0.04, angle:45, bracerRadius:0.065,
    bracerLength:0.36, bracerScale:1, bracerFlare:0, buttonRotation:0, handleAlong:0.5, buttonSizingKnown:true,
    rail:['home', 'cooling', 'diagnostics', 'manage'], placements:{}, locked:true};
  native.wrist = change => calls.push(['wrist', change]);
  window.FrameWorkUI.receiveState(state); await flush(); openTab(panel, 'manage:bracers');
  const wristGroup = label => find(panel, el => el.attributes.get('role') === 'group' && el.attributes.get('aria-label') === label);
  const pressed = group => find(group, el => el.tag === 'button' && el.attributes.get('aria-pressed') === 'true').textContent;
  const lastWrist = () => calls.findLast(call => call[0] === 'wrist')[1];
  // Enable Bracers: a tile for each arm, its switch, and which one is being edited.
  assert.equal(byLabel('Enable the Left Bracer').attributes.get('role'), 'switch');
  assert.equal(byLabel('Edit the Left Bracer').attributes.get('aria-pressed'), 'true');
  assert.equal(byLabel('Edit the Right Bracer').disabled, true, 'no second Bracer on this runtime');
  assert.ok(!wristGroup('Arm'), 'the arm is chosen by its tile');
  assert.ok(!find(panel, el => el.dataset?.fwTab === 'bracer-fit-primary:handle'), 'no third level of tabs');
  // Buttons: the layout names each rail for where it faces, the wrist end where it is when you look at the arm.
  const layout = byLabel('Bracer layout');
  // Top first, then round by the inside (the user can rearrange them, with the Bracer unlocked).
  assert.deepEqual(descendants(layout).filter(el => el.className === 'fw-cuff-rail-name').map(el => el.textContent),
    ['Top', 'Top Inner', 'Inner', 'Bottom Inner', 'Bottom', 'Bottom Outer', 'Outer', 'Top Outer']);
  assert.match(layout.textContent, /palm side/);
  assert.match(layout.textContent, /◂ Elbow.*Wrist ▸/, 'on the left arm the wrist end is on the right');
  assert.ok(!/Rail \d/.test(panel.textContent), 'no rail numbers');
  // Sizes in the usual S/M/L frames; the slots make room for them.
  assert.equal(byLabel('Medium Framework button').attributes.get('aria-pressed'), 'true');
  assert.equal(byLabel('Medium Framework button').className, 'fw-icon-size');
  byLabel('Large Framework button').fire('click');
  assert.equal(lastWrist().size, 0.06); assert.ok(lastWrist().placements.framework);
  byLabel('Small module buttons').fire('click');
  assert.equal(lastWrist().railSize, 0.035);
  // Adding: an empty slot offers what is not on the Bracer, and puts the one pressed there.
  find(layout, el => el.attributes.get('aria-label')?.startsWith('Add a button: ')).fire('click');
  assert.ok(find(panel, el => el.attributes.get('aria-label')?.startsWith('Add Edit / Lock Bracer')), 'quick actions are added the same way');
  byLabel('Add Devices').fire('click');
  assert.equal(JSON.stringify(lastWrist().rail), JSON.stringify(['home', 'cooling', 'diagnostics', 'manage', 'devices']));
  assert.equal(Object.keys(lastWrist().placements).length, 6, 'every button keeps its place');
  // Dragging a button onto a slot moves it there and leaves it unchosen (its options stay shut).
  const cells = () => descendants(byLabel('Bracer layout')).filter(el => el.className?.includes?.('fw-cuff-cell'));
  const cellFor = text => cells().find(el => el.attributes.get('aria-label')?.startsWith(text));
  const empty = cellFor('Add a button: ');
  for (const cell of cells()) cell.getBoundingClientRect = () => cell === empty ? {left:100, top:100, width:40, height:40} : {left:-99, top:-99, width:1, height:1};
  const layoutBoard = byLabel('Bracer layout');
  layoutBoard.fire('pointerdown', {target:cellFor('Cooling: '), pointerId:7, clientX:0, clientY:0});
  layoutBoard.fire('pointermove', {pointerId:7, clientX:120, clientY:120});
  layoutBoard.fire('pointerup', {pointerId:7, clientX:120, clientY:120}); await flush();
  assert.ok(lastWrist().placements.cooling, 'moved');
  assert.ok(!find(panel, el => el.className === 'fw-cuff-drawer'), 'a drop does not open the button');
  // Right-click: a button's Options or Remove; an empty slot, adding one there.
  const menuItems = () => descendants(find(panel, el => el.className === 'fw-context-menu') || panel)
    .filter(el => el.className?.includes?.('fw-context-item')).map(el => el.textContent);
  byLabel('Bracer layout').fire('contextmenu', {target:cellFor('Cooling: ')});
  assert.deepEqual(menuItems(), ['Options', 'Remove']);
  find(panel, el => el.className?.includes?.('fw-context-item') && el.textContent === 'Remove').fire('click');
  assert.equal(JSON.stringify(lastWrist().rail), JSON.stringify(['home', 'diagnostics', 'manage']));
  assert.ok(!find(panel, el => el.className === 'fw-context-menu'), 'a choice closes the menu');
  byLabel('Bracer layout').fire('contextmenu', {target:cellFor('Add a button: ')});
  assert.deepEqual(menuItems(), ['Add a Button Here']);
  find(panel, el => el.className?.includes?.('fw-context-item') && el.textContent === 'Add a Button Here').fire('click'); await flush();
  assert.ok(byLabel('Add Devices'), 'the slot offers what can go there');
  // Behavior: how it responds.
  openTab(panel, 'bracer-primary:behavior');
  byLabel('Viewing Angle: more').fire('click');
  assert.equal(JSON.stringify(calls.at(-1)), JSON.stringify(['wrist', {angle:50}]));
  byLabel('Touch Distance: more').fire('click');
  assert.equal(JSON.stringify(calls.at(-1)), JSON.stringify(['wrist', {touch:0.02}]));
  assert.match(panel.textContent, /How far a button can turn away from you/);
  byLabel('Width: more').fire('click');
  assert.equal(JSON.stringify(calls.at(-1)), JSON.stringify(['wrist', {panelWidth:0.23}]));
  assert.equal(pressed(wristGroup('Panel Input')), 'Both', 'touch and laser by default');
  find(wristGroup('Panel Input'), el => el.tag === 'button' && el.textContent === 'Laser').fire('click');
  assert.equal(JSON.stringify(calls.at(-1)), JSON.stringify(['wrist', {panelInput:'laser'}]));
  assert.ok(!byLabel('Window Width: more'), 'Settings opens on the arm panel, not in a window');
  assert.deepEqual(descendants(wristGroup('Animation')).filter(el => el.tag === 'button').map(el => el.textContent),
    ['Off', 'Slow', 'Normal', 'Fast']);
  find(wristGroup('Animation'), el => el.tag === 'button' && el.textContent === 'Off').fire('click');
  assert.equal(JSON.stringify(calls.at(-1)), JSON.stringify(['wrist', {anim:0}]));
  assert.equal(pressed(wristGroup('Retract After')), 'Never');
  find(wristGroup('Retract After'), el => el.tag === 'button' && el.textContent === '30 s').fire('click');
  assert.equal(JSON.stringify(calls.at(-1)), JSON.stringify(['wrist', {retractAfter:30}]));
  const away = byLabel('Retract When Out of View');
  assert.equal(away.checked, false); away.checked = true; away.fire('change');
  assert.equal(JSON.stringify(calls.at(-1)), JSON.stringify(['wrist', {retractAway:true}]));
  assert.equal(pressed(wristGroup('Button Input')), 'Touch');
  find(wristGroup('Button Input'), el => el.tag === 'button' && el.textContent === 'Both').fire('click');
  assert.equal(JSON.stringify(calls.at(-1)), JSON.stringify(['wrist', {buttonInput:'both'}]));
  // Edit Bracer: arranging by hand in the headset, locked by default.
  assert.equal(byLabel('Unlock the Bracer').attributes.get('aria-pressed'), 'true');
  byLabel('Unlock the Bracer').click();
  assert.equal(JSON.stringify(calls.at(-1)), JSON.stringify(['wrist', {locked:false}]));
  native.wristSettings = {...native.wristSettings, locked:false};
  window.handlers['fw-panel-state'](); await flush();
  assert.equal(byLabel('Lock the Bracer').attributes.get('aria-pressed'), 'false');
  assert.match(panel.textContent, /reorder the layout’s rails/);
  // Fit: the body, its place, the handle and the saved position on one page.
  openTab(panel, 'bracer-primary:fit');
  for (const label of ['Overall Scale', 'Along the Arm', 'Handle Rail: choose a rail', 'Handle Along Arm']) assert.ok(byLabel(label), label);
  // Default Location saves the current fit with the shared save button.
  const button = text => find(panel, el => el.tag === 'button' && el.textContent === text);
  native.wristSettings = {...native.wristSettings, roll:70, panelY:0.03};
  window.handlers['fw-panel-state'](); await flush();
  assert.equal(button('Return to Default Location'), undefined);
  byLabel('Save Default Location').fire('click');
  let change = calls.at(-1)[1];
  assert.equal(change.homes.inner.roll, 70);
  native.wristSettings = {...native.wristSettings, homes:change.homes};
  window.handlers['fw-panel-state'](); await flush();
  assert.ok(byLabel('Save Default Location').disabled);
  assert.match(panel.textContent, /Everything is at its Default Location/);
  native.wristSettings = {...native.wristSettings, roll:10, panelY:0.2};
  window.handlers['fw-panel-state'](); await flush();
  assert.equal(byLabel('Save Default Location').disabled, false);
  assert.equal(byLabel('Handle Rail: choose a rail').parentNode.children[0].textContent, 'Reset Handle');
  // Reset Bracer asks first, then restores the starting place and sizes.
  const sent = calls.length;
  button('Reset Bracer').fire('click'); await flush();
  assert.equal(calls.length, sent, 'nothing changes before confirming');
  find(wristGroup('Reset Bracer?'), el => el.tag === 'button' && el.textContent === 'Cancel').fire('click'); await flush();
  assert.ok(!wristGroup('Reset Bracer?'));
  button('Reset Bracer').fire('click'); await flush();
  find(wristGroup('Reset Bracer?'), el => el.tag === 'button' && el.textContent === 'Reset').fire('click'); await flush();
  change = calls.at(-1)[1];
  assert.equal(change.roll, 65, 'the inner wrist resets to its own start');
  assert.equal(change.size, 0.045); assert.equal(change.panelY, 0.01); assert.equal(JSON.stringify(change.placements), '{}');
  for (const kept of ['hand', 'place', 'rail', 'panelInput', 'anim', 'on', 'homes']) assert.ok(!(kept in change), kept + ' stays');
  native.wristSettings = {...native.wristSettings, on:false};
  window.handlers['fw-panel-state'](); await flush();
  assert.ok(!find(panel, el => el.dataset?.fwTab?.startsWith('bracer-')), 'switched off, only the switches show');
  assert.equal(byLabel('Enable the Left Bracer').checked, false);
  assert.match(panel.textContent, /The Left Bracer is off/);
  window.FrameWorkUI.receiveState(state); await flush();
  openTab(panel, 'manage:bar'); openTab(panel, 'bar:fit');
  assert.equal(byLabel('Command Bar across the top of the window').attributes.get('aria-pressed'), 'true');
  byLabel('Command Bar as wide as the panel').fire('click'); await flush();
  assert.deepEqual(calls.at(-1), ['stripPlace', 1]);
  // After the native panel resizes the page it waits for a fresh layout report, so one is always sent.
  const before = layouts.length;
  window.FrameWorkUI.relayout();
  assert.equal(layouts.length, before + 1, 'relayout reports even when nothing changed');
  state.config.modules.screens={enabled:true};state.config.modules.controls={enabled:true};
  window.FrameWorkUI.receiveState(state);await flush();
  assert.ok(!find(panel,el=>el.dataset.fwTab==='manage:buttons'),'ordering lives directly on the Panel');
  byLabel('Apps').fire('click');
  byLabel('Unlock layout').fire('click');
  byLabel('Monitors').fire('keydown',{key:'ArrowUp',altKey:true});await flush();await flush();
  const reordered=['home','cooling','diagnostics','devices','screens','controls','customization','capture','playspaces'];
  assert.deepEqual(calls.findLast(c=>c[0]==='set_module_order'),['set_module_order',{order:reordered}]);
  const rail=find(panel,el=>el.className==='fw-rail');
  const labels=rail.children.map(el=>el.attributes.get('aria-label'));
  assert.ok(labels.indexOf('Monitors')<labels.indexOf('Controls'));
  byLabel('Monitors').fire('keydown',{key:'ArrowDown',altKey:true});await flush();await flush();
  assert.equal(calls.findLast(c=>c[0]==='set_module_order')[1].order[5],'screens');
  byLabel('Lock layout').fire('click');
  const savedCount=calls.filter(c=>c[0]==='set_module_order').length;
  byLabel('Monitors').fire('keydown',{key:'ArrowUp',altKey:true});await flush();
  assert.equal(calls.filter(c=>c[0]==='set_module_order').length,savedCount,'locking prevents reordering');
  byLabel('Unlock layout').fire('click');
  const dragged=byLabel('Monitors'),target=byLabel('Apps');
  target.getBoundingClientRect=()=>({top:0,height:50});document.elementFromPoint=()=>target;
  dragged.fire('pointerdown',{pointerId:91,clientX:10,clientY:300});
  dragged.fire('pointermove',{pointerId:91,clientX:10,clientY:10});
  assert.ok(target.classList.contains('fw-module-before'),'a landing line previews the new position');
  dragged.fire('pointerup',{pointerId:91,clientX:10,clientY:10});await flush();await flush();
  assert.equal(calls.findLast(c=>c[0]==='set_module_order')[1].order[0],'screens');
  assert.equal(find(panel,el=>el.className==='fw-rail').children.at(-1).getAttribute('aria-label'),'FrameWork settings');
  dragged.fire('click');assert.equal(find(panel,el=>el.className==='fw-head-title').textContent,'Apps','dropping does not open the moved module');
  window.FrameWorkUI.dispose();
});

test('streaming link pips take their colors from the theme', () => {
  const rules = source.split('\n').filter(line => /fw-stream-(pip|single|multi)\b/.test(line) && /\{/.test(line));
  assert.ok(rules.length >= 3);
  const css = rules.join('\n') + source.split('\n').filter((line, index, all) => /fw-stream-pip\{/.test(all[index - 1] || '')).join('\n');
  assert.ok(!/#[0-9a-f]{3,8}\b|rgb\(/i.test(css), 'no fixed colors in the pip styles');
  assert.match(css, /--fw-pip:var\(--fw-accent-blue\)/, 'one link: the theme blue');
  assert.match(css, /--fw-pip:var\(--fw-accent\)/, 'Multi-Link: the theme accent');
});

test('a headset panel the helper finds open but undrawn opens its menu again to match', async () => {
  const head = new Element('head'); const body = new Element('body');
  const document = {head, body, createElement: tag => new Element(tag), createElementNS: (_,tag) => new Element(tag),
    addEventListener() {}, removeEventListener() {}};
  const state = {config:{modules:{dock_folders:{enabled:true,hide_grouped_icons:false,sound_enabled:false,root_members:[],folders:[]}}}, recovered:false};
  const calls = [];
  const native = {attached:true, stripDetached:false, attach() {}, zoom() {}, reset() {}, strip() {}, layout() {}};
  const window = {frameworkPanel:native, devicePixelRatio:1, addEventListener() {}, removeEventListener() {},
    frameworkCall(payload) {
      const req = JSON.parse(payload); calls.push([req.action, req.arg]);
      queueMicrotask(() => window.FrameWorkUI?.receive(req.id, {ok:true, value:state}));
    }};
  vm.runInNewContext(source, {window,document,setInterval:() => 1,clearInterval:() => {},
    setTimeout:() => 1,clearTimeout:() => {},Date,Math,requestAnimationFrame:fn => fn()});
  await flush();
  // Closed in the page while the helper still has it open: ensureOpen opens it (the rail).
  assert.equal(window.FrameWorkUI.ensureOpen(), true);
  await flush();
  assert.deepEqual(calls.filter(([action]) => action === 'menu_state'), [['menu_state', {open:true}]]);
  // Already open: it stays open (only its layout is reported again).
  assert.equal(window.FrameWorkUI.ensureOpen(), true);
  assert.equal(calls.filter(([action]) => action === 'menu_state').length, 1);
});

// The Bracer's Display Brightness and Audio pages: one small card, chosen by the button
// that opened it (the page button or the Audio quick action).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import vm from 'node:vm';
import { Element, find, flush, source } from './helpers/main_ui_dom.mjs';

test('Bracer Display Brightness and Audio share a compact page and its live controls', async () => {
  const head = new Element('head'), body = new Element('body');
  body.className = 'fw-wrist-view';
  const document = {head, body, documentElement:new Element('html'), createElement:tag => new Element(tag),
    createElementNS:(_, tag) => new Element(tag), addEventListener() {}, removeEventListener() {}};
  const state = {config:{modules:{dock_folders:{enabled:true, root_members:[], folders:[]},
    control_strip:{enabled:false}, controls:{enabled:true}}}, themes:[], candidates:[]};
  const vr = {frame_vr:{values:{display_brightness:1.2}}};
  const strip = {audio:{available:true, backend:'steam_vr', volume:70, muted:false},
    microphone:{available:true, volume:88, muted:false}};
  let mode = 'brightness';
  const calls = [];
  const window = {frameworkPanel:{wristView:true}, frameworkCall(payload) {
    const req = JSON.parse(payload); calls.push([req.action, req.arg]);
    if (req.action === 'set_vr_setting') vr.frame_vr.values[req.arg.name] = req.arg.value;
    if (req.action === 'strip_action') {
      if (req.arg.name === 'volume') strip.audio.volume = req.arg.value;
      if (req.arg.name === 'mute') strip.audio.muted = req.arg.enabled;
      if (req.arg.name === 'mic_volume') strip.microphone.volume = req.arg.value;
      if (req.arg.name === 'mic_mute') strip.microphone.muted = req.arg.enabled;
    }
    const value = req.action === 'get_state' ? state :
      ['settings_status', 'tweaks_status', 'set_vr_setting'].includes(req.action) ? vr :
      req.action === 'strip_status' || req.action === 'strip_action' ? strip :
      req.action === 'controls_bracer_page_open' || req.action === 'controls_bracer_page_mode' ? {mode} : state;
    queueMicrotask(() => window.FrameWorkUI?.receive(req.id, {ok:true, value}));
  }};
  vm.runInNewContext(source, {window, document, setInterval:() => 1, clearInterval() {},
    setTimeout:() => 1, clearTimeout() {}, Date, Math, Promise, JSON});
  await flush();

  window.FrameWorkUI.wristShow('tweaks'); await flush(); await flush();
  const panel = body.children.find(child => child.id === 'framework-main');
  const title = () => find(panel, el => el.className === 'fw-head-title')?.textContent;
  const control = label => find(panel, el => el.attributes?.get?.('aria-label') === label);
  assert.equal(title(), 'Display Brightness');
  assert.ok(panel.className.split(' ').includes('fw-bracer-compact'), 'the compact card is on');
  const brightness = control('Display brightness');
  assert.equal(brightness.value, 120);
  brightness.value = 80; brightness.fire('change'); await flush(); await flush();
  assert.deepEqual(calls.findLast(call => call[0] === 'set_vr_setting'),
    ['set_vr_setting', {name:'display_brightness', value:0.8}]);
  assert.equal(control('Display brightness').value, 80);

  // A press of the Audio button while the page is open switches the same page in place.
  mode = 'audio';
  window.FrameWorkUI.wristShow('tweaks'); await flush(); await flush();
  assert.equal(title(), 'Audio');
  assert.ok(panel.className.split(' ').includes('fw-bracer-compact'));
  assert.ok(control('Headset Volume'), 'the headset volume row');
  assert.ok(control('Microphone'), 'the microphone volume row');
  const mic = find(panel, el => el.tag === 'input' && el.attributes?.get?.('aria-label') === 'Microphone');
  assert.equal(mic.value, 88);
  mic.value = 55; mic.fire('change'); await flush(); await flush();
  assert.deepEqual(calls.findLast(call => call[0] === 'strip_action'), ['strip_action', {name:'mic_volume', value:55}]);
  control('Mute microphone').fire('click'); await flush(); await flush();
  assert.deepEqual(calls.findLast(call => call[0] === 'strip_action'), ['strip_action', {name:'mic_mute', enabled:true}]);

  // A fresh opening goes back to Brightness, and another page is not compact.
  mode = 'brightness';
  window.FrameWorkUI.wristShow(''); await flush();
  window.FrameWorkUI.wristShow('tweaks'); await flush(); await flush();
  assert.equal(title(), 'Display Brightness');
  window.FrameWorkUI.wristShow('home'); await flush();
  assert.ok(!panel.className.split(' ').includes('fw-bracer-compact'));
});

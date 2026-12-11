// Playspaces: the page (named rooms and seated playspaces, tap to use, save, rename, This Room, remove)
// and its tools.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import vm from 'node:vm';
import { Element, find, flush, source } from './helpers/main_ui_dom.mjs';

const item = (id, name, kind, universe, travel = false) => ({id, name, kind, travel, universe});

test('Playspaces page: use, save, rename, remove, and the tools', async () => {
  const head = new Element('head'); const body = new Element('body');
  const document = {head, body, createElement: tag => new Element(tag), createElementNS: (_, tag) => new Element(tag),
    addEventListener() {}, removeEventListener() {}, documentElement:new Element('html'), currentScript:{src:'file:///fw/main_ui.js'}};
  const playspaces = {enabled:true, active:{'42':'livingroom01'}, items:[
    item('livingroom01', 'Living Room', 'room', '42'), item('carseat00001', 'Car', 'seated', '42', true),
    item('office000001', 'Office', 'room', '77')]};
  const state = {config:{modules:{control_strip:{enabled:false}, playspaces, dock_folders:{enabled:true,
    hide_grouped_icons:false, ignored_apps:[], root_members:[], folders:[]}}}, themes:[], candidates:[], recovered:false};
  const live = {universe:'42', awake:true, worn:true, tracking:true, walls:4};
  const room = () => playspaces.items.find(x => x.kind === 'room' && x.universe === live.universe)?.id || '';
  const status = () => ({settings:playspaces, live, travel:false, room:room(),
    active:playspaces.active[live.universe] || room(), error:''});
  const calls = [];
  const window = {frameworkCall(payload) {
    const req = JSON.parse(payload);
    calls.push([req.action, req.arg]);
    if (req.action === 'playspace_use') playspaces.active[live.universe] = req.arg.id;
    if (req.action === 'playspace_save') {
      playspaces.items.push(item('newroom00001', req.arg.kind === 'room' ? 'Room 1' : 'Seated 1', req.arg.kind, live.universe));
      playspaces.active[live.universe] = 'newroom00001';
    }
    if (req.action === 'playspace_room') playspaces.items.find(x => x.id === req.arg.id).universe = live.universe;
    if (req.action === 'playspace_edit') Object.assign(playspaces.items.find(x => x.id === req.arg.id), req.arg.changes);
    if (req.action === 'playspace_remove') playspaces.items = playspaces.items.filter(x => x.id !== req.arg.id);
    if (req.action === 'playspace_reorder') playspaces.items = req.arg.ids.map(id => playspaces.items.find(x => x.id === id));
    const value = req.action.startsWith('playspace_') ? status() : state;
    queueMicrotask(() => {
      window.FrameWorkUI.receive(req.id, {ok:true, value});
      // The service publishes its state after each change.
      if (req.action.startsWith('playspace_') && req.action !== 'playspace_status') window.FrameWorkUI.receiveState(state);
    });
  }};
  vm.runInNewContext(source, {window, document, setInterval:() => 1, clearInterval() {}, setTimeout:() => 1,
    clearTimeout() {}, Date, Math, Promise, JSON});
  await flush();
  const panel = body.children.find(child => child.id === 'framework-main');
  window.FrameWorkUI.toggleMenu(); await flush();
  window.FrameWorkUI.openPage('playspaces'); await flush(); await flush(); await flush();
  const byLabel = label => find(panel, el => el.attributes.get('aria-label') === label);
  const click = async label => { byLabel(label).fire('click'); await flush(); await flush(); await flush(); };

  assert.ok(byLabel('Playspaces'), 'a rail tab of its own');
  assert.equal(find(panel, el => el.className === 'fw-playspace-summary').textContent, 'Living Room · Room-scale');
  assert.equal(byLabel('In use: Living Room').attributes.get('aria-pressed'), 'true');
  assert.ok(!byLabel('Use Car').disabled, 'a Seated playspace works anywhere');
  assert.ok(byLabel('Use Office').disabled, 'a Room-scale one only in its own room');
  assert.match(find(panel, el => el.dataset?.fwPlayspace === 'office000001').className, /fw-elsewhere/);

  await click('Use Car');
  assert.ok(calls.some(([a, arg]) => a === 'playspace_use' && arg.id === 'carseat00001'));
  assert.equal(byLabel('In use: Car').attributes.get('aria-pressed'), 'true');
  const uses = calls.filter(([a]) => a === 'playspace_use').length;
  await click('In use: Car');
  assert.equal(calls.filter(([a]) => a === 'playspace_use').length, uses + 1,
    'tapped again: its Travel Mode back and recentered');

  // The tools: octagon buttons, each with its validated action.
  await click('Recenter (Home here)');
  assert.ok(calls.some(([a]) => a === 'playspace_recenter'));
  await click('Travel Mode: off');
  assert.ok(calls.some(([a, arg]) => a === 'playspace_travel' && arg.enabled === true));
  assert.ok(byLabel('Hide the boundary while seated'), 'the Seated boundary switch');
  await click('Floor height (SteamVR)');
  assert.ok(calls.some(([a, arg]) => a === 'playspace_setup' && arg.step === 'floor'));

  // This room is saved already, so the floppy disk saves a Seated playspace and opens it to be named.
  assert.ok(!byLabel('Save this room'));
  await click('Save a Seated playspace');
  assert.ok(calls.some(([a, arg]) => a === 'playspace_save' && arg.kind === 'seated'));
  const name = byLabel('Playspace name');
  assert.equal(name.value, 'Seated 1');
  name.value = 'Desk'; name.fire('input');
  await click('Save name');
  assert.ok(calls.some(([a, arg]) => a === 'playspace_edit' && arg.changes.name === 'Desk'));
  assert.ok(byLabel('In use: Desk'));

  // The pencil opens a playspace's editor. This Room ties it to the room the Frame is in now.
  await click('Edit Office');
  assert.ok(byLabel('This is the room I’m in').disabled, 'this room is Living Room already');
  await click('Stop editing');
  // The trash removes on a second tap.
  await click('Edit Living Room');
  await click('Remove Living Room');
  assert.ok(!calls.some(([a]) => a === 'playspace_remove'), 'the first tap only arms it');
  await click('Tap again to confirm: Remove Living Room');
  assert.ok(calls.some(([a, arg]) => a === 'playspace_remove' && arg.id === 'livingroom01'));
  assert.ok(!byLabel('Use Living Room'));
  // With its own playspace gone, this is a new room: the floppy saves it as Room-scale, and Office can
  // be tied to it instead.
  await click('Edit Office');
  await click('This is the room I’m in');
  assert.ok(calls.some(([a, arg]) => a === 'playspace_room' && arg.id === 'office000001'));
  assert.ok(byLabel('Use Office') && !byLabel('Use Office').disabled, 'Office is this room now');
  assert.equal(find(panel, el => el.className === 'fw-playspace-summary').textContent, 'Desk · Seated · in Office');
  assert.ok(calls.filter(([a]) => a === 'playspace_status').length <= 3, 'status is not read in a loop: ' +
    calls.filter(([a]) => a === 'playspace_status').length);

  // The lock beside Saved Playspaces puts them in order (Next Playspace and the Command Bar follow it).
  // Unlocked, a tap never puts one in use, and Alt+arrow keys move a row.
  const order = () => playspaces.items.map(x => x.id);
  assert.deepEqual(order(), ['carseat00001', 'office000001', 'newroom00001']);
  await click('Unlock playspace order');
  const usesBefore = calls.filter(([a]) => a === 'playspace_use').length;
  await click('Use Office');
  assert.equal(calls.filter(([a]) => a === 'playspace_use').length, usesBefore, 'arranging, a tap does nothing');
  assert.ok(!byLabel('Edit Office'), 'no pencils while arranging');
  const row = id => find(panel, el => el.dataset?.fwArrange === id);
  row('newroom00001').fire('keydown', {altKey:true, key:'ArrowUp'}); await flush(); await flush(); await flush();
  assert.deepEqual(calls.findLast(([a]) => a === 'playspace_reorder')[1], {ids:['carseat00001', 'newroom00001', 'office000001']});
  assert.deepEqual(order(), ['carseat00001', 'newroom00001', 'office000001']);
  await click('Lock playspace order');
  assert.ok(byLabel('Edit Office'), 'locked again: the pencils are back');
  assert.ok(!row('carseat00001'), 'and the rows no longer drag');
});

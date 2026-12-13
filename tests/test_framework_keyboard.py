"""FrameWork Keyboard: its settings, layouts, the watcher, and the script in a stand-in for Steam's
keyboard page (typing through Steam's keyboard manager, desktop keys, falling back to Steam's)."""
import asyncio
import json
import subprocess
import unittest
from pathlib import Path

from framework.customization import theme_colors
from framework.desktop_keys import decode, split_unfinished, strokes
from framework.framework_keyboard import (KEYBOARD_LAYOUTS, LAYOUT_IDS, FrameworkKeyboard, KeyboardHandle, layout_catalog,
                                          takeover_config)
from framework.keyboard_theme import change_keyboard, keyboard_config, validate_keyboard
from framework.pc_keys import FrameTyping

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'modules/customization/framework_keyboard.js'

HARNESS = r'''
const fs = require('fs');
const source = fs.readFileSync(process.argv[1], 'utf8');
const steps = JSON.parse(process.argv[2]);
class Node {}
class El extends Node {
  constructor(tag) {
    super(); this.tag = tag; this.children = []; this.parent = null; this.dataset = {}; this.style = {};
    this.handlers = {}; this.attrs = {}; this.cls = new Set(); this.text = '';
    this.classList = {add: n => this.cls.add(n), remove: n => this.cls.delete(n), contains: n => this.cls.has(n),
      toggle: (n, on) => { (on ?? !this.cls.has(n)) ? this.cls.add(n) : this.cls.delete(n); return this.cls.has(n); }};
  }
  set className(v) { this.cls = new Set(String(v).split(' ').filter(Boolean)); }
  get className() { return [...this.cls].join(' '); }
  get isConnected() { let e = this; while (e.parent) e = e.parent; return e === doc.documentElement; }
  get textContent() { return this.text + this.children.map(c => c.textContent).join(''); }
  set textContent(v) { this.text = String(v); this.children = []; }
  appendChild(c) { c.remove?.(); c.parent = this; this.children.push(c); return c; }
  replaceChildren(...cs) { this.children = []; this.text = ''; cs.forEach(c => this.appendChild(c)); }
  remove() { if (this.parent) this.parent.children.splice(this.parent.children.indexOf(this), 1); this.parent = null; }
  setAttribute(n, v) { this.attrs[n] = String(v); }
  addEventListener(t, f) { (this.handlers[t] ||= []).push(f); }
  removeEventListener(t, f) { this.handlers[t] = (this.handlers[t] || []).filter(g => g !== f); }
  closest(sel) { for (let e = this; e; e = e.parent) if (sel === '#' + e.id || sel === '#framework-keyboard .k' && e.cls.has('k') && e.closest('#framework-keyboard')) return e; return null; }
  all() { return this.children.flatMap(c => c instanceof El ? [c, ...c.all()] : []); }
}
const typed = [];
const manager = {HandleVirtualKeyDown: k => { if (manager.broken) throw new Error('gone'); typed.push(k); },
                 SetVirtualKeyboardHidden() {}, GetEnterKeyLabel: () => 'Search'};
const doc = {documentElement: new El('html')};
doc.head = doc.documentElement.appendChild(new El('head'));
doc.body = doc.documentElement.appendChild(new El('body'));
const steam = doc.body.appendChild(new El('div')); steam.id = 'popup_target';
const steamKey = steam.appendChild(new El('div'));
// Steam's keys: the manager sits a few fibers up, in props, as in Steam's keyboard.
let fiber = {memoizedProps: {}, return: null};
const top = {memoizedProps: {2: {props: {VirtualKeyboardManager: manager}}}, return: null};
fiber.return = {memoizedProps: {className: 'x'}, return: top};
const docHandlers = {};
Object.assign(doc, {
  getElementById: id => doc.documentElement.all().find(e => e.id === id) || null,
  querySelectorAll: sel => sel === 'body *' ? doc.body.all() : sel.includes('KeyTheme_') ? doc.steamKeys || [] : [],
  createElement: tag => new El(tag), createTextNode: t => { const e = new El('#text'); e.text = t; return e; },
  addEventListener: (t, f) => { (docHandlers[t] ||= []).push(f); }, removeEventListener() {},
});
global.Node = Node; global.document = doc;
global.window = {addEventListener() {}, removeEventListener() {}};
let cursorMove, underCursor;
window.SteamClient = {OpenVR:{VROverlay:{RegisterForCursorMovement(fn) {
  cursorMove = fn; return {unregister() { cursorMove = undefined; }};
}}}};
doc.elementFromPoint = () => underCursor;
global.innerWidth = 854; global.innerHeight = 280;
global.MutationObserver = class { constructor(f) { this.f = f; } observe() {} disconnect() {} };
const posted = [];  // what the page told other Steam pages (its Type on key in a field's keyboard)
global.BroadcastChannel = class { constructor(name) { this.name = name; } postMessage(data) { posted.push([this.name, data]); } close() {} };
const run = config => eval('(' + source + ')')(config);
const key = id => doc.documentElement.all().find(e => e.dataset.key === id);
const out = [];
for (const step of steps) {
  if (step.config !== undefined) {
    if (step.steamless) { steamKey.remove(); }
    else if (!steamKey.parent) steam.appendChild(steamKey);
    steamKey['__reactFiber$abc'] = fiber;
    if (step.forget) window.__frameworkKeyboard.manager = null;
    out.push({result: run(step.config), root: !!doc.getElementById('framework-keyboard'),
              keys: doc.documentElement.all().filter(e => e.dataset.key).length});
  } else if (step.aim) {
    const [cursor, id] = step.aim;
    underCursor = key(id);
    cursorMove?.(cursor, !!underCursor, 100, 50);
    out.push({aimed:doc.documentElement.all().filter(e => e.cls.has('aimed')).map(e => e.dataset.key),
              subscribed:!!cursorMove, typed:typed.splice(0)});
  } else if (step.press) {
    for (const id of step.press) {
      const k = key(id);
      if (!k) { out.push({missing: id}); continue; }
      (k.handlers.pointerdown || []).forEach(f => f({preventDefault() {}}));
      (k.handlers.pointerup || []).forEach(f => f({}));
    }
    out.push(posted.length ? {typed: typed.splice(0), posted: posted.splice(0)} : {typed: typed.splice(0)});
  } else if (step.look) {
    const k = key(step.look);
    out.push({label: k && k.textContent, off: k && k.cls.has('off'), on: k && k.cls.has('on')});
  } else if (step.steam_box) {
    const [left, top, right, bottom] = step.steam_box;
    doc.steamKeys = [{closest: () => null, getBoundingClientRect: () => ({left, top, right, bottom, width: right - left, height: bottom - top})}];
  } else if (step.bounds) {
    const boxes = doc.documentElement.all().filter(e => e.dataset.key).map(e => {
      const [l, t, w, h] = ['left', 'top', 'width', 'height'].map(n => parseFloat(e.style[n]));
      return [l, t, l + w, t + h];
    });
    out.push({left: Math.min(...boxes.map(b => b[0])), top: Math.min(...boxes.map(b => b[1])),
              right: Math.max(...boxes.map(b => b[2])), bottom: Math.max(...boxes.map(b => b[3]))});
  } else if (step.break) manager.broken = true;
  else if (step.field) {
    // A Steam text field the keyboard is open for (or, open:false, a game's keyboard).
    const f = step.field, commands = [];
    const input = {tagName: f.tag || 'INPUT', value: f.value, selectionStart: f.start, selectionEnd: f.end ?? f.start,
      selectionDirection: 'forward', isContentEditable: false,
      setSelectionRange(s, e, d) { this.selectionStart = s; this.selectionEnd = e; this.selectionDirection = d || 'forward'; },
      select() { this.setSelectionRange(0, this.value.length); }};
    const exec = command => {
      commands.push(command);
      const s = input.selectionStart, e = input.selectionEnd;
      if (command === 'delete') { const from = s === e ? Math.max(0, s - 1) : s; input.value = input.value.slice(0, from) + input.value.slice(e); input.setSelectionRange(from, from); }
      if (command === 'forwardDelete') { const to = s === e ? Math.min(input.value.length, e + 1) : e; input.value = input.value.slice(0, s) + input.value.slice(to); input.setSelectionRange(s, s); }
      return true;
    };
    manager.m_bVRKeyboardOpenForThisInstance = {Value: f.open !== false};
    manager.m_ownerWindow = {document: {activeElement: input, execCommand: exec}};
    manager.field = {input, commands};
  } else if (step.read_field) {
    const {input, commands} = manager.field;
    out.push({value: input.value, start: input.selectionStart, end: input.selectionEnd, commands: commands.splice(0)});
  }
}
console.log(JSON.stringify(out));
'''


def run_page(steps):
    out = subprocess.run(['node', '-e', HARNESS, str(SOURCE), json.dumps(steps)], capture_output=True, text=True)
    if out.returncode:
        raise AssertionError(out.stderr)
    return json.loads(out.stdout)


def config_for(layout='60', mode='text', target=None, **settings):
    conf = {'theme': 'ember', 'keyboard': {'takeover': True, 'layout': layout, **settings}}
    return takeover_config(conf, theme_colors(conf), True, mode, target=target)


class SettingsTest(unittest.TestCase):
    def test_off_by_default_and_on_with_its_own_switch(self):
        conf = {'theme': 'ember'}
        self.assertIsNone(takeover_config(conf, theme_colors(conf)))
        change_keyboard(conf, {'takeover': True, 'layout': 'tkl'})
        config = takeover_config(conf, theme_colors(conf))
        self.assertEqual((config['layout_id'], config['mode']), ('tkl', 'text'))
        self.assertEqual(config['layout'], KEYBOARD_LAYOUTS['layouts']['tkl'])
        self.assertIsNone(keyboard_config(conf, theme_colors(conf)), 'the keyboard theme keeps its own switch')
        self.assertIsNone(takeover_config(conf, theme_colors(conf), enabled=False), 'Customization off')
        self.assertNotEqual(takeover_config(conf, theme_colors(conf), mode='desktop')['hash'], config['hash'])
        # The keyboard theme's look, even with the theme switch off.
        change_keyboard(conf, {'style': 'outline', 'colors': {'highlight': '#ff0000'}})
        look = takeover_config(conf, theme_colors(conf))['look']
        self.assertEqual((look['style'], look['colors']['highlight'], look['colors']['hover']), ('outline', '#ff0000', '#ff0000'))

    def test_validation(self):
        validate_keyboard({'takeover': True, 'layout': '100'})
        for bad in ({'takeover': 'yes'}, {'layout': '65'}, {'layout': 75}):
            with self.assertRaises(ValueError):
                validate_keyboard(bad)
        self.assertEqual(LAYOUT_IDS, ('40', '60', '75', 'tkl', '1800', '100'))

    def test_every_layout_is_a_clean_grid(self):
        """Every row of a layout ends at the same width (allowing for keys two rows tall), every key
        the script can draw has a label or is a character, and each layout has the keys it should."""
        labels = KEYBOARD_LAYOUTS['labels']
        must = {'40': {'Escape', 'Fn', 'Hide'}, '60': {'1', 'Fn'}, '75': {'F12', 'Home', 'Up'},
                'tkl': {'F12', 'Insert', 'PageDown', 'Up', 'Menu'}, '1800': {'F12', 'KP_Enter', 'NumLock', 'Up'},
                '100': {'F12', 'Insert', 'KP_Enter', 'NumLock', 'ScrollLock', 'Pause'}}
        for layout_id, layout in KEYBOARD_LAYOUTS['layouts'].items():
            widths, carried, ids, xs = [], [0.0] * 10, set(), {}
            for index, row in enumerate(layout['rows']):
                items = row['keys'] if isinstance(row, dict) else row
                width = 0.0
                for item in items:
                    if isinstance(item, dict):
                        width += item['gap']
                        continue
                    key, w, h = (item + [1, 1])[:3] if isinstance(item, list) else (item, 1, 1)
                    ids.add(key)
                    xs[key] = width
                    width += w
                    if h == 2:
                        carried[index + 1] += w
                    self.assertTrue(len(key) == 1 or key in labels or key.startswith('F'), (layout_id, key))
                widths.append(width + carried[index])  # a key two rows tall ends the row above
            self.assertEqual(widths[-1], max(widths), (layout_id, widths))
            self.assertEqual(xs.get('Up'), xs.get('Down'), (layout_id, 'Up sits over Down'))
            self.assertLessEqual(must[layout_id], ids, layout_id)
            self.assertIn('Hide', ids, 'every layout can close the keyboard')
            for key, mapped in layout.get('fn', {}).items():
                self.assertIn(key, ids, (layout_id, key))
        self.assertEqual(set(layout_catalog()['layouts']), set(LAYOUT_IDS))


class PageTest(unittest.TestCase):
    def test_types_through_steams_keyboard(self):
        config = config_for('60')
        out = run_page([{'config': config}, {'press': ['h', 'ShiftL', 'i', 'Space', 'Backspace', 'Enter', 'Hide']},
                        {'look': 'Enter'}, {'look': 'AltL'},
                        {'press': ['CtrlL', 'v', 'CtrlL', 'a']}, {'config': config}, {'config': None}])
        corner = out[0]['result'].pop('corner')
        self.assertTrue(.5 < corner[0] <= 1 and 0 <= corner[1] < .5)
        self.assertEqual(out[0], {'result': {'active': True, 'layout': '60', 'mode': 'text'}, 'root': True, 'keys': 61})
        self.assertEqual(out[1]['typed'], ['h', 'I', ' ', 'Backspace', 'Enter', 'VKClose'])
        self.assertEqual(out[2]['label'], 'Search', "Enter says what Steam's field calls it")
        self.assertFalse(out[3]['off'], 'Alt works in a text field too')
        self.assertEqual(out[4]['typed'], ['VKPaste'], "Ctrl+V is Steam's paste; Ctrl+A never types junk")
        self.assertEqual(out[5]['result'], {'active': True, 'unchanged': True, 'corner': corner})
        self.assertEqual(out[6], {'result': {'active': False, 'restored': True}, 'root': False, 'keys': 0})

    def test_steam_laser_highlights_follow_both_hands_without_typing(self):
        out = run_page([{'config': config_for('60')}, {'aim': [0, 'a']}, {'aim': [1, 'a']},
                        {'aim': [0, 's']}, {'aim': [1, None]}, {'aim': [0, None]},
                        {'config': None}, {'aim': [0, 'a']}])
        self.assertEqual([step['aimed'] for step in out[1:6]], [['a'], ['a'], ['a', 's'], ['s'], []])
        self.assertTrue(all(not step['typed'] for step in out[1:6]))
        self.assertFalse(out[-1]['subscribed'])

    def test_shift_lock_caps_and_fn(self):
        out = run_page([{'config': config_for('40')},
                        {'press': ['ShiftL', 'ShiftL', 'a', 'b', 'ShiftL', 'c', 'Fn', 'q', 'q', 'Fn', 'h']},
                        {'look': 'F1'}])
        # Shift twice locks it; Fn lasts one key (q types 1 then q); Fn+h is Left.
        self.assertEqual(out[1]['typed'], ['A', 'B', 'c', '1', 'q', 'ArrowLeft'])

    def test_text_mode_types_only_what_steam_can_carry(self):
        # Steam's text channel takes characters, Backspace, Enter, Tab and the arrows (a lone ESC is
        # Escape and closes the keyboard). The other keys never type junk into a game's text box.
        out = run_page([{'config': config_for('100')}, {'field': {'value': 'abc', 'start': 1, 'open': False}},
                        {'press': ['F5', 'Home', 'Delete', 'PageDown', 'KP_7', 'KP_Add', 'KP_Enter', 'Up', 'ShiftL', 'Space',
                                   'AltL', 'x', 'ShiftL', 'Left', 'Escape']},
                        {'look': 'F5'}, {'look': 'SuperL'}, {'look': 'PrintScreen'}, {'look': 'NumLock'}, {'read_field': True}])
        self.assertEqual(out[1]['typed'], ['7', '+', 'Enter', 'ArrowUp', ' ', '\x1b'])
        self.assertFalse(any(look['off'] for look in out[2:6]), 'nothing is greyed out')
        self.assertTrue(out[5]['on'], 'NumLock starts on')
        self.assertEqual(out[6], {'value': 'abc', 'start': 1, 'end': 1, 'commands': []}, "a game's field is left alone")

    def test_steams_own_field_gets_real_editing_keys(self):
        steps = [{'config': config_for('100')}, {'field': {'value': 'hello big world', 'start': 5}}]
        for keys in (['Delete'], ['End'], ['ShiftL', 'Home'], ['Home', 'CtrlL', 'Right'], ['CtrlL', 'Delete'],
                     ['CtrlL', 'a'], ['End', 'CtrlL', 'Backspace'], ['NumLock', 'KP_7', 'KP_4', 'NumLock', 'KP_4'],
                     ['CtrlL', 'z'], ['F5', 'Insert']):
            steps += [{'press': keys}, {'read_field': True}]
        out = run_page(steps)
        fields = out[2::2]
        self.assertEqual(fields[0], {'value': 'hellobig world', 'start': 5, 'end': 5, 'commands': ['forwardDelete']})
        self.assertEqual(fields[1]['start'], 14, 'End')
        self.assertEqual((fields[2]['start'], fields[2]['end']), (0, 14), 'Shift+Home selects back to the start')
        self.assertEqual(fields[3]['start'], 8, 'Ctrl+Right jumps a word')
        self.assertEqual(fields[4]['value'], 'hellobig', 'Ctrl+Delete removes the next word')
        self.assertEqual((fields[5]['start'], fields[5]['end']), (0, 8), 'Ctrl+A selects all')
        self.assertEqual(fields[6]['value'], '', 'Ctrl+Backspace removes the word before')
        self.assertEqual(out[15]['typed'], ['ArrowLeft', '4'], 'NumLock off: 7 is Home, 4 is Left; on again: 4')
        self.assertEqual(fields[8]['commands'], ['undo'])
        self.assertEqual(out[19]['typed'], [], 'F-keys and Insert do nothing in a text box')

    def test_desktop_keys_round_trip_through_the_frames_decoder(self):
        out = run_page([{'config': config_for('100', 'desktop')},
                        {'press': ['F5', 'F1', 'Home', 'Delete', 'KP_7', 'KP_Enter', 'Escape', 'a', 'Tab']},
                        {'press': ['CtrlL', 'ShiftL', 't', 'AltL', 'F4', 'ShiftL', 'Tab', 'SuperL', 'SuperL',
                                   'CtrlL', 'Left', 'Space', 'Hide']}])
        first = out[1]['typed']
        self.assertEqual(first[:4], ['\x1b[15~', '\x1bOP', '\x1b[H', '\x1b[3~'])
        self.assertEqual([r for k in first for r in decode(k)],
                         [{'key': 'F5'}, {'key': 'F1'}, {'key': 'Home'}, {'key': 'Delete'}, {'key': 'KP_7'},
                          {'key': 'KP_Enter'}, {'key': 'Escape'}, {'text': 'a'}, {'key': 'Tab'}])
        chords = out[2]['typed']
        self.assertEqual(chords[-1], 'VKClose')
        self.assertEqual([r for k in chords[:-1] for r in decode(k)],
                         [{'key': 't', 'mods': ['shift', 'ctrl']}, {'key': 'F4', 'mods': ['alt']},
                          {'key': 'Tab', 'mods': ['shift']}, {'key': '', 'mods': ['super']},
                          {'key': 'Left', 'mods': ['ctrl']}, {'text': ' '}])

    def test_the_type_on_key_shows_where_keys_go_and_switches(self):
        # Typing on the PC while streaming: lit, and pressed it sends FrameWork's switch code.
        out = run_page([{'config': config_for('60', 'desktop', {'to': 'pc', 'switchable': True})},
                        {'look': 'Target'}, {'press': ['Target', 'Target']}])
        self.assertEqual(out[1], {'label': 'Type onPC', 'off': False, 'on': True})
        self.assertEqual([r for k in out[2]['typed'] for r in decode(k)], [{'switch': 'target'}] * 2)
        # On the Frame with no PC to switch to: dimmed, and pressing it does nothing.
        out = run_page([{'config': config_for('60', 'desktop', {'to': 'frame', 'switchable': False})},
                        {'look': 'Target'}, {'press': ['Target']}])
        self.assertEqual(out[1], {'label': 'Type onFrame', 'off': True, 'on': False})
        self.assertEqual(out[2]['typed'], [])
        # A Steam field's keyboard (text mode) types on the Frame; while streaming its key types nothing
        # into the field and asks the Panel's page for Type on PC instead.
        out = run_page([{'config': config_for('60', 'text', {'to': 'frame', 'switchable': True})},
                        {'look': 'Target'}, {'press': ['Target']}])
        self.assertEqual(out[1], {'label': 'Type onFrame', 'off': False, 'on': False})
        self.assertEqual(out[2], {'typed': [], 'posted': [['framework-keyboard', {'type': 'type_on_pc'}]]})
        out = run_page([{'config': config_for('60', 'text', {'to': 'frame', 'switchable': False})},
                        {'look': 'Target'}, {'press': ['Target']}])
        self.assertEqual((out[1]['off'], out[2]), (True, {'typed': []}), 'no PC: dimmed')

    def test_keys_stay_clear_of_the_grab_handle(self):
        # Inside the area Steam's own keys take (SteamVR's grab handle is on the strip below them).
        out = run_page([{'steam_box': [5, 6, 848, 238]}, {'config': config_for('75')}, {'bounds': True}])
        box = out[1]
        self.assertGreaterEqual(box['left'], 5)
        self.assertGreaterEqual(box['top'], 6)
        self.assertLessEqual(box['right'], 848.01)
        self.assertLessEqual(box['bottom'], 238.01)
        self.assertGreater(box['bottom'], 220, 'and uses it')
        # Without Steam's keys to measure, the same strip is left free.
        out = run_page([{'config': config_for('tkl')}, {'bounds': True}])
        self.assertLessEqual(out[1]['bottom'], 238.01)

    def test_falls_back_to_steams_keyboard(self):
        config = config_for('75')
        out = run_page([{'config': config, 'steamless': True}, {'config': config},
                        {'break': True}, {'press': ['a']}, {'config': config, 'forget': True}])
        self.assertEqual(out[0], {'result': {'active': False, 'error': 'Steam keyboard not found'}, 'root': False, 'keys': 0},
                         'never hides Steam\'s keyboard without a way to type')
        self.assertTrue(out[1]['result']['active'], 'takes over once Steam\'s keyboard is there')
        self.assertEqual(out[2]['typed'], [])
        self.assertTrue(out[3]['result']['active'], 'heals on the next check')


class DesktopChunksTest(unittest.TestCase):
    def test_sequences_split_by_steamvr_join_up(self):
        self.assertEqual(split_unfinished('ab\x1b[574'), ('ab', '\x1b[574'))
        self.assertEqual(split_unfinished('\x1b'), ('', '\x1b'))
        self.assertEqual(split_unfinished('\x1bO'), ('', '\x1bO'))
        self.assertEqual(split_unfinished('a\x1b[A'), ('a\x1b[A', ''))
        whole = '\x1b[57399;5u'
        done, rest = split_unfinished(whole[:8])
        self.assertEqual((done, decode(rest + whole[8:])), ('', [{'key': 'KP_0', 'mods': ['ctrl']}]))


class TargetTest(unittest.TestCase):
    def test_the_type_on_key_takes_its_width_from_space(self):
        for layout_id in LAYOUT_IDS:
            plain = config_for(layout_id, 'desktop')['layout']['rows']
            keyed = config_for(layout_id, 'desktop', {'to': 'frame'})['layout']['rows']
            width = lambda rows: [sum(item[1] if isinstance(item, list) and len(item) > 1 else
                                      item.get('gap', 0) if isinstance(item, dict) else 1
                                      for item in (row if isinstance(row, list) else row['keys'])) for row in rows]
            self.assertEqual(width(plain), width(keyed), layout_id)
            self.assertIn(['Target', 1.25], keyed[-1], layout_id)
        self.assertNotIn('target', config_for('60', 'text'), 'no target given: no key')

    def test_opens_on_the_pc_while_streaming_otherwise_on_the_frame(self):
        streaming, targets, now = [False], [], [0.0]
        keyboard = FrameworkKeyboard(list_pages=None, pc_streaming=lambda: streaming[0], on_target=targets.append,
                                     clock=lambda: now[0])
        conf = {'theme': 'ember', 'keyboard': {'takeover': True}}
        keyboard.configure(conf, theme_colors(conf))
        keyboard.set_mode('desktop')
        self.assertEqual((keyboard.target, keyboard.wanted['target']), ('frame', {'to': 'frame', 'switchable': False}))
        self.assertEqual(keyboard.switch_target(), 'frame')   # no PC to switch to
        keyboard.set_mode('text')
        streaming[0] = True
        keyboard.set_mode('desktop')
        self.assertTrue(keyboard.typing_on_pc)
        self.assertEqual(keyboard.switch_target(), 'frame')
        self.assertEqual(keyboard.wanted['labels']['Target'], 'Frame')
        self.assertEqual(keyboard.switch_target(), 'pc')
        keyboard.set_mode('text')
        self.assertEqual(targets, ['frame', None, 'pc', 'frame', 'pc', None])
        # Type on PC asks before it opens; a request the keyboard never opened for runs out.
        streaming[0] = False
        keyboard.want_target('pc')
        keyboard.set_mode('desktop')
        self.assertEqual(keyboard.target, 'pc')
        keyboard.set_mode('text')
        keyboard.want_target('pc')
        now[0] += 6
        keyboard.set_mode('desktop')
        self.assertEqual(keyboard.target, 'frame')
        # Open: asked for the PC, it switches at once.
        keyboard.want_target('pc')
        self.assertTrue(keyboard.typing_on_pc)

    def test_streaming_starting_makes_the_key_usable(self):
        streaming = [False]
        keyboard = FrameworkKeyboard(list_pages=lambda port: asyncio.sleep(0, []), pc_streaming=lambda: streaming[0])
        conf = {'theme': 'ember', 'keyboard': {'takeover': True}}
        keyboard.configure(conf, theme_colors(conf))
        keyboard.set_mode('desktop')
        streaming[0] = True
        asyncio.run(keyboard.sync(0))
        self.assertEqual(keyboard.wanted['target'], {'to': 'frame', 'switchable': True})

    def test_a_steam_fields_keyboard_has_the_key_on_the_frame(self):
        # It types into that field (the Frame); usable only while streaming, to hand typing to the PC.
        streaming = [False]
        keyboard = FrameworkKeyboard(list_pages=lambda port: asyncio.sleep(0, []), pc_streaming=lambda: streaming[0])
        conf = {'theme': 'ember', 'keyboard': {'takeover': True}}
        keyboard.configure(conf, theme_colors(conf))
        self.assertEqual((keyboard.wanted['mode'], keyboard.wanted['target']), ('text', {'to': 'frame', 'switchable': False}))
        self.assertEqual(keyboard.wanted['labels']['Target'], 'Frame')
        streaming[0] = True
        asyncio.run(keyboard.sync(0))
        self.assertEqual(keyboard.wanted['target'], {'to': 'frame', 'switchable': True})
        self.assertIsNone(keyboard.switch_target(), 'the switch itself is the Panel page\'s Type on PC')


class FrameTypingTest(unittest.TestCase):
    def test_keys_type_on_a_keyboard_of_its_own_while_on_the_frame(self):
        events = []

        class Board:
            fd = None

            def open(self):  # as VirtualKeyboard: once
                if self.fd is None:
                    self.fd = 1
                    events.append('open')

            def key(self, code, down):
                events.append((code, down))

            def close(self):
                self.fd = None
                events.append('close')
        typing = FrameTyping(Board())
        typing.target('frame')
        typing.type({'text': 'A1'})
        typing.type({'key': 'z', 'mods': ['ctrl']})
        typing.type({'text': '\u00e9'})                 # no US key for it: nothing
        typing.target(None)
        self.assertEqual(events, ['open', (42, True), (30, True), (30, False), (42, False), (2, True), (2, False),
                                  (29, True), (44, True), (44, False), (29, False), 'close'])

    def test_strokes(self):
        self.assertEqual(strokes({'key': 'F11'}), [(87, True), (87, False)])
        self.assertEqual(strokes({'key': '', 'mods': ['super']}), [(125, True), (125, False)])
        self.assertEqual(strokes({'key': '?', 'mods': ['ctrl']}), [(42, True), (29, True), (53, True), (53, False),
                                                                   (29, False), (42, False)])
        self.assertEqual(strokes({'text': '"|~\n'})[::4], [(42, True), (42, True), (42, True), (28, True)])
        self.assertEqual(strokes({'key': 'Nope'}), [])


class WatcherTest(unittest.TestCase):
    def test_handle_follows_steamvr_settings_navigation(self):
        url = 'http://127.0.0.1:27062/dashboard/systemui.html'
        pages = [{'title': 'systemui', 'url': location, 'webSocketDebuggerUrl': 'ws://local'}
                 for location in (url, url + '#video_settings', url + '?lang=en#home', url + '.old')]
        self.assertEqual(KeyboardHandle().targets(pages, 8087), pages[:3])

    def test_mode_follows_the_desktop_keyboard_and_status_reports_failures(self):
        keyboard = FrameworkKeyboard(list_pages=None)
        conf = {'theme': 'ember', 'keyboard': {'takeover': True}}
        keyboard.configure(conf, theme_colors(conf))
        self.assertEqual(keyboard.wanted['mode'], 'text')
        keyboard.set_mode('desktop')
        self.assertEqual(keyboard.wanted['mode'], 'desktop')
        keyboard.results = {('p', 'k'): {'active': False, 'error': 'Steam keyboard not found'}}
        self.assertEqual(keyboard.status(), {'wanted': True, 'active': False, 'error': 'Steam keyboard not found',
                                             'mode': 'desktop', 'docked': False, 'target': 'frame'})
        keyboard.results = {('p', 'k'): {'active': True}}
        self.assertEqual(keyboard.status()['active'], True)

    def test_docked_on_a_bracer_it_uses_the_bracer_layout(self):
        keyboard = FrameworkKeyboard(list_pages=None)
        conf = {'theme': 'ember', 'keyboard': {'takeover': True, 'layout': '1800', 'bracer_layout': '60'}}
        keyboard.configure(conf, theme_colors(conf))
        self.assertEqual(keyboard.wanted['layout_id'], '1800')
        keyboard.set_docked(True)
        self.assertEqual(keyboard.wanted['layout_id'], '60')
        keyboard.set_docked(False)
        self.assertEqual(keyboard.wanted['layout_id'], '1800')
        same = {'theme': 'ember', 'keyboard': {'takeover': True, 'layout': '1800'}}
        keyboard.configure(same, theme_colors(same))
        keyboard.set_docked(True)
        self.assertEqual(keyboard.wanted['layout_id'], '1800', 'Same: the base layout on the arm too')

    def test_a_page_that_did_not_take_is_tried_again(self):
        tab = {'type': 'page', 'id': 'kb', 'webSocketDebuggerUrl': 'ws://x/devtools/page/kb',
               'url': 'about:blank?vrOverlayKey=valve.steam.gamepadui.keyboard'}

        async def list_pages(port):
            return [tab]
        keyboard = FrameworkKeyboard(list_pages=list_pages)
        conf = {'keyboard': {'takeover': True}}
        keyboard.configure(conf, theme_colors(conf))
        answers = [{'active': False, 'error': 'Steam keyboard not found'}, {'active': True}]

        async def fake(self_, tab_, port, config):
            return answers.pop(0)
        from framework.system_theme import SystemTheme
        original = SystemTheme.evaluate
        SystemTheme.evaluate = fake
        try:
            asyncio.run(keyboard.sync(0, force=True))
            self.assertEqual(keyboard.applied, {})
            self.assertFalse(keyboard.status()['active'])
            asyncio.run(keyboard.sync(1))
            self.assertTrue(keyboard.status()['active'])
            self.assertEqual(len(keyboard.applied), 1)
        finally:
            SystemTheme.evaluate = original


if __name__ == '__main__':
    unittest.main()

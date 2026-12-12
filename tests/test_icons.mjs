// The icon registry (modules/dock_folders/ui/02-icons.js): every button names its icon there, and
// each feature has a drawing of its own.
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { test } from 'node:test';
import vm from 'node:vm';

const PARTS = new URL('../modules/dock_folders/ui/', import.meta.url);
const read = name => readFileSync(new URL(name, PARTS), 'utf8');
const built = readFileSync(new URL('../modules/dock_folders/main_ui.js', import.meta.url), 'utf8');
// The modules' artwork, as the build puts it into main_ui.js.
const ARTWORK = new Set([...built.matchAll(/^ {4}"(module:[a-z_]+)": \[/gm)].map(match => match[1]));
const {ICONS, DRAWINGS, iconDrawing} = vm.runInNewContext(
  read('02-icons.js') + ';({ICONS, DRAWINGS, iconDrawing})', {MODULE_ARTWORK:{}});
const drawn = name => name in DRAWINGS || ARTWORK.has(name) || name === 'gear';  // glyph() draws gear itself
// Pictures of a kind of thing in a list, which may repeat a feature's drawing.
const KINDS = /^(device|note|playspace):/;

test('every entry ends at a drawing glyph() has', () => {
  assert.ok(ARTWORK.size >= 10, 'the module artwork is found in main_ui.js');
  for (const name of Object.keys(ICONS)) assert.ok(drawn(iconDrawing(name)), `${name} ends at ${iconDrawing(name)}`);
  assert.equal(iconDrawing('no_such_feature'), '');
});

test('each feature has its own drawing; the same feature elsewhere names its entry', () => {
  const owner = new Map();
  for (const [name, value] of Object.entries(ICONS)) {
    if (KINDS.test(name) || (value !== name && value in ICONS)) continue;  // a kind, or the same feature's entry
    assert.ok(!owner.has(value), `${name} and ${owner.get(value)} both draw ${value}: give one its own drawing,` +
      ' or name the other entry if they are the same feature');
    owner.set(value, name);
  }
});

test('the keyboard buttons look different from each other', () => {
  const keyboards = ['module:accessibility', 'keyboard_settings', 'pc_keyboard', 'frame_keyboard'].map(iconDrawing);
  assert.equal(new Set(keyboards).size, keyboards.length, keyboards.join(', '));
});

test('every Bracer quick action has an icon', () => {
  const bracer = read('18-bracer-editor.js');
  const run = bracer.slice(bracer.indexOf('const BRACER_RUN={'), bracer.indexOf('const BRACER_RUN_KEY'));
  const ids = [...run.matchAll(/^ {4}([a-z_]+):\[/gm)].map(match => match[1]);
  assert.ok(ids.length >= 20 && ids.includes('pc_keyboard') && ids.includes('frame_keyboard'), ids.join(', '));
  const quick = bracer.slice(bracer.indexOf('const BRACER_QUICK={'), bracer.indexOf('const BRACER_NAMES'));
  ids.push(...[...quick.matchAll(/([a-z_]+):'/g)].map(match => match[1]), 'command', 'record_stop');
  for (const id of ids) assert.ok(id in ICONS, `${id} has no ICONS entry`);
});

// The first argument of each call to `name` in `text`, up to its comma or closing parenthesis.
function firstArguments(text, name) {
  const found = [];
  for (const match of text.matchAll(new RegExp(`(?<![\\w.])${name}\\(`, 'g'))) {
    if (/function\s+$/.test(text.slice(Math.max(0, match.index - 12), match.index))) continue;
    let depth = 0, quote = '', end = match.index + match[0].length;
    for (; end < text.length; end++) {
      const ch = text[end];
      if (quote) { if (ch === '\\') end++; else if (ch === quote) quote = ''; continue; }
      if (ch === "'" || ch === '"' || ch === '`') quote = ch;
      else if ('([{'.includes(ch)) depth++;
      else if (')]}'.includes(ch)) { if (!depth--) break; }
      else if (ch === ',' && !depth) break;
    }
    found.push(text.slice(match.index + match[0].length, end));
  }
  return found;
}

test('every icon a part names is an ICONS entry', () => {
  const names = [];
  for (const file of readdirSync(PARTS).filter(name => name.endsWith('.js') && name !== '02-icons.js')) {
    const text = read(file);
    const args = ['glyph', 'iconAction', 'stripButton', 'chip', 'tool'].flatMap(name => firstArguments(text, name));
    // setting()'s `icon` option.
    args.push(...[...text.matchAll(/[{,]\s*icon\s*:\s*([^,}\n]+)/g)].map(match => match[1]));
    for (const arg of args) for (const [, literal] of arg.matchAll(/'([^'\n]*)'/g)) {
      if (literal && !literal.endsWith(':')) names.push([file, literal]);  // 'module:' + id names its entry by prefix
    }
  }
  assert.ok(names.length > 40, `found ${names.length} icon names`);
  for (const [file, name] of names) assert.ok(name in ICONS, `${file} asks for '${name}', which ICONS does not have`);
});

// FrameWork Keyboard: FrameWork's own keyboard in place of Steam's headset keyboard.
// Evaluated by frameworkd (framework/framework_keyboard.py) as `(source)(config)` in Steam's keyboard
// page (valve.steam.gamepadui.keyboard). config is {hash, layout_id, layout:{rows, fn}, labels,
// shifted, mode:'text'|'desktop', target?:{to:'pc'|'frame', switchable}, look:{style, roundness, key_opacity,
// background_opacity, colors}},
// or null to give Steam its own keyboard back.
//
// It types through Steam's keyboard manager, the object every Steam keyboard key calls
// (HandleVirtualKeyDown), so text goes wherever Steam's keyboard would have sent it. The manager is
// found by what it does, never by Steam's scrambled names. Until it is found, or as soon as it is
// lost, this keyboard removes itself and Steam's keyboard is back: nothing of Steam's is changed
// apart from hiding its keys while FrameWork's are shown. Returns {active, error?}.
(config => {
  const KEY = '__frameworkKeyboard';
  const ROOT_ID = 'framework-keyboard', STYLE_ID = 'framework-keyboard-style';
  const state = window[KEY] ||= {hash:null, active:false, manager:null};

  function teardown() {
    clearTimeout(state.repeatDelay); clearInterval(state.repeatTimer);
    state.observer?.disconnect(); state.observer = null;
    state.cursorSubscription?.unregister(); state.cursorSubscription = null;
    for (const [target, type, listener] of state.listeners || []) target.removeEventListener(type, listener, true);
    state.listeners = [];
    document.getElementById(ROOT_ID)?.remove();
    document.getElementById(STYLE_ID)?.remove();
    state.active = false; state.hash = null;
  }
  if (!config) {
    const had = state.active;
    teardown();
    return {active:false, restored:had};
  }

  // Steam's keyboard manager, from the React tree of Steam's own keys.
  const isManager = object => {
    try { return !!object && typeof object.HandleVirtualKeyDown === 'function' && typeof object.SetVirtualKeyboardHidden === 'function'; }
    catch (_) { return false; }
  };
  function findManager() {
    if (isManager(state.manager)) return state.manager;
    state.manager = null;
    const seen = new Set();
    const look = (object, depth) => {
      if (!object || typeof object !== 'object' || depth > 3 || seen.has(object) || object instanceof Node) return null;
      seen.add(object);
      if (isManager(object)) return object;
      let names;
      try { names = Object.keys(object).slice(0, 80); } catch (_) { return null; }
      for (const name of names) {
        if (name === 'children' || name === 'return' || name === '_owner' || name.startsWith('__react')) continue;
        let value;
        try { value = object[name]; } catch (_) { continue; }
        const hit = look(value, depth + 1);
        if (hit) return hit;
      }
      return null;
    };
    let tried = 0;
    for (const element of document.querySelectorAll('body *')) {
      if (element.closest('#' + ROOT_ID)) continue;
      const fiberKey = Object.keys(element).find(name => name.startsWith('__reactFiber'));
      if (!fiberKey) continue;
      let fiber = element[fiberKey];
      for (let depth = 0; fiber && depth < 60; depth++, fiber = fiber.return) {
        const stateNode = fiber.stateNode instanceof Node ? null : fiber.stateNode;
        const hit = look(fiber.memoizedProps, 0) || look(stateNode, 0);
        if (hit) return state.manager = hit;
      }
      if (++tried >= 4) break;  // the first elements' ancestors are the whole keyboard
    }
    return null;
  }

  const colors = config.look?.colors || {};
  const HEX = /^#[0-9a-fA-F]{6}$/;
  if (!config.layout?.rows || !['background', 'key', 'label', 'special', 'highlight', 'active', 'hover', 'pressed']
      .every(role => HEX.test(colors[role] || ''))) {
    teardown();
    return {active:false, error:'config'};
  }
  if (!findManager()) {
    teardown();
    return {active:false, error:'Steam keyboard not found'};
  }
  if (state.hash === config.hash && document.getElementById(ROOT_ID) && document.getElementById(STYLE_ID))
    return {active:true, unchanged:true, corner:state.corner};
  teardown();
  state.listeners = [];

  const desktop = config.mode === 'desktop';
  const labels = config.labels || {}, shifted = config.shifted || {}, fnMap = config.layout.fn || {};
  const MODIFIERS = {ShiftL:'shift', ShiftR:'shift', CtrlL:'ctrl', CtrlR:'ctrl', AltL:'alt', AltR:'alt', SuperL:'super'};
  const BITS = {shift:1, alt:2, ctrl:4, super:8};
  const KEYPAD = {KP_Divide:'/', KP_Multiply:'*', KP_Subtract:'-', KP_Add:'+', KP_Decimal:'.'};
  for (let n = 0; n < 10; n++) KEYPAD['KP_' + n] = String(n);
  // Steam's own names for the keys its text channel carries (Enter's label and Done, Backspace and the
  // arrows, which it sends on as \b and xterm's ESC [ D…). Nothing else gets through it: a lone ESC
  // reads as Escape (the keyboard closes) and the rest as typed text. So the other keys (Delete, Home,
  // End, the page keys, selection and Ctrl shortcuts) edit Steam's own focused field directly
  // (editField), and do nothing in a game's or an app's text box rather than type junk there.
  const EDIT = '\u0000edit:';
  // NumLock off (text mode): the keypad's second meanings.
  const NAV = {KP_7:'Home', KP_8:'Up', KP_9:'PageUp', KP_4:'Left', KP_5:'Clear', KP_6:'Right', KP_1:'End',
    KP_2:'Down', KP_3:'PageDown', KP_0:'Insert', KP_Decimal:'Delete'};
  const TEXT_KEYS = {Backspace:'Backspace', Enter:'Enter', KP_Enter:'Enter', Tab:'Tab', Space:' ',
    Left:'ArrowLeft', Right:'ArrowRight', Up:'ArrowUp', Down:'ArrowDown'};
  // The desktop keyboard's keys as xterm/kitty terminal sequences (framework/desktop_keys.py).
  const CSI = '\x1b[';
  const LETTER = {Up:'A', Down:'B', Right:'C', Left:'D', Home:'H', End:'F'};
  const SS3 = {F1:'P', F2:'Q', F3:'R', F4:'S'};
  const TILDE = {Insert:2, Delete:3, PageUp:5, PageDown:6, F5:15, F6:17, F7:18, F8:19, F9:20, F10:21, F11:23, F12:24};
  const KITTY = {CapsLock:57358, ScrollLock:57359, NumLock:57360, PrintScreen:57361, Pause:57362, Menu:57363,
    KP_Decimal:57409, KP_Divide:57410, KP_Multiply:57411, KP_Subtract:57412, KP_Add:57413, KP_Enter:57414,
    Enter:13, Tab:9, Escape:27, Backspace:127, Space:32};
  for (let n = 0; n < 10; n++) KITTY['KP_' + n] = 57399 + n;
  // The Type on key (FrameWork's own keyboard): where the keys go, the PC or the Frame. Pressed, it
  // sends FrameWork's own code (framework/desktop_keys.py SWITCH_TARGET) and the service switches it.
  const TARGET = 'Target', SWITCH_TARGET = `${CSI}57600u`;
  // A Steam field's keyboard (text mode) cannot send FrameWork a key: its key tells the Panel's page
  // (modules/dock_folders/ui/21-host.js), which asks for Type on PC.
  const HAND_TO_PC = 'FrameWork:type_on_pc', KEYBOARD_CHANNEL = 'framework-keyboard';
  const typingOnPc = config.target?.to === 'pc';
  const NO_REPEAT = new Set([TARGET, 'Enter', 'KP_Enter', 'Escape', 'Hide', 'Tab', 'CapsLock', 'NumLock', 'ScrollLock', 'Pause',
    'PrintScreen', 'Menu', 'Fn', 'Insert', 'F1', 'F2', 'F3', 'F4', 'F5', 'F6', 'F7', 'F8', 'F9', 'F10', 'F11', 'F12']);

  // Latches: Shift is one key (tap) or locked (tap twice); Ctrl, Alt, Super and Fn last one key.
  const latch = {shift:0, ctrl:0, alt:0, super:0, fn:0, caps:false, num:true};
  const isChar = id => [...id].length === 1;
  const target = id => (latch.fn && fnMap[id]) || id;
  const bits = () => Object.entries(BITS).reduce((sum, [name, bit]) => sum + (latch[name] ? bit : 0), 0);
  const charFor = id => {
    if (/^[a-z]$/.test(id)) return (!!latch.shift !== latch.caps) ? id.toUpperCase() : id;
    return latch.shift ? shifted[id] || id : id;
  };
  // What the key does now: a string for Steam's keyboard manager, or null when it does nothing here.
  function meaning(id) {
    let key = target(id);
    const mods = bits();
    if (key === 'Hide') return 'VKClose';
    // To the Frame always; to the PC only while streaming from it.
    if (key === TARGET) {
      if (!desktop) return config.target?.switchable ? HAND_TO_PC : null;
      return typingOnPc || config.target?.switchable ? SWITCH_TARGET : null;
    }
    if (!desktop) {
      if (key === 'NumLock') return null;   // a switch here (press)
      if (!latch.num && NAV[key]) key = NAV[key];
      if (mods === BITS.ctrl && key === 'v') return 'VKPaste';  // Steam's paste
      if (!(mods & ~BITS.shift) && (isChar(key) || KEYPAD[key])) return KEYPAD[key] || charFor(key);
      if (!mods && TEXT_KEYS[key]) return TEXT_KEYS[key];
      if (mods === BITS.shift && ['Space', 'Enter', 'KP_Enter', 'Backspace'].includes(key)) return TEXT_KEYS[key];
      if (!mods && key === 'Escape') return '\x1b';  // Steam's Escape: the keyboard closes
      return EDIT + key + ':' + mods;
    }
    const param = 1 + mods;
    if (isChar(key) || key === 'Space') {
      const base = key === 'Space' ? ' ' : key;
      if (mods & ~BITS.shift) return `${CSI}${base.codePointAt(0)};${param}u`;
      return key === 'Space' ? ' ' : charFor(base);
    }
    if (LETTER[key]) return mods ? `${CSI}1;${param}${LETTER[key]}` : CSI + LETTER[key];
    if (SS3[key]) return mods ? `${CSI}1;${param}${SS3[key]}` : '\x1bO' + SS3[key];
    if (TILDE[key]) return mods ? `${CSI}${TILDE[key]};${param}~` : `${CSI}${TILDE[key]}~`;
    if (key === 'Tab' && mods === BITS.shift) return CSI + 'Z';
    if (!mods && key === 'Tab') return '\t';
    if (!mods && key === 'Enter') return '\n';
    if (!mods && key === 'Backspace') return '\b';
    if (KITTY[key]) return mods ? `${CSI}${KITTY[key]};${param}u` : `${CSI}${KITTY[key]}u`;
    return null;
  }

  function fallBack(reason) {
    teardown();
    state.error = reason;
    return false;
  }
  // ---- Editing Steam's own field: the window Steam's keyboard types into, while it is open for one
  // of Steam's fields (never a game's or an app's: Steam's flag for that is off then). ----
  function steamField() {
    try {
      const manager = findManager();
      if (manager?.m_bVRKeyboardOpenForThisInstance?.Value !== true) return null;
      const win = manager.m_ownerWindow, element = win?.document?.activeElement;
      if (!element) return null;
      if (element.isContentEditable) return {win, element, rich:true};
      if (element.tagName === 'TEXTAREA' || element.tagName === 'INPUT' && typeof element.selectionStart === 'number')
        return {win, element, rich:false};
    } catch (_) {}
    return null;
  }
  const WORD = /[\p{L}\p{N}_]/u;
  const wordEnd = (text, at) => { while (at < text.length && !WORD.test(text[at])) at++; while (at < text.length && WORD.test(text[at])) at++; return at; };
  const wordStart = (text, at) => { while (at > 0 && !WORD.test(text[at - 1])) at--; while (at > 0 && WORD.test(text[at - 1])) at--; return at; };
  const lineStart = (text, at) => text.lastIndexOf('\n', at - 1) + 1;
  const lineEnd = (text, at) => { const end = text.indexOf('\n', at); return end < 0 ? text.length : end; };
  function editField(key, mods) {
    const field = steamField();
    if (!field) return;   // a game's or an app's text box: only Steam's text channel reaches it
    const {win, element, rich} = field, doc = win.document;
    const shift = !!(mods & BITS.shift), ctrl = !!(mods & BITS.ctrl);
    if (mods & (BITS.alt | BITS.super)) return;
    const exec = command => { try { doc.execCommand(command, false); } catch (_) {} };
    if (ctrl && !shift && ({a:1, z:1, y:1, c:1, x:1})[key]) {
      if (key === 'a') rich ? exec('selectAll') : element.select();
      else exec({z:'undo', y:'redo', c:'copy', x:'cut'}[key]);
      return;
    }
    if (ctrl && shift && key === 'z') return exec('redo');
    if (rich) {
      const selection = win.getSelection();
      if (!selection) return;
      if (key === 'Delete' || key === 'Backspace') {
        if (ctrl && selection.isCollapsed) selection.modify('extend', key === 'Delete' ? 'forward' : 'backward', 'word');
        return exec(selection.isCollapsed ? (key === 'Delete' ? 'forwardDelete' : 'delete') : 'delete');
      }
      const move = {Home:['backward', ctrl ? 'documentboundary' : 'lineboundary'], End:['forward', ctrl ? 'documentboundary' : 'lineboundary'],
        Left:['backward', ctrl ? 'word' : 'character'], Right:['forward', ctrl ? 'word' : 'character'], Up:['backward', 'line'],
        Down:['forward', 'line'], PageUp:['backward', 'documentboundary'], PageDown:['forward', 'documentboundary']}[key];
      if (move) selection.modify(shift ? 'extend' : 'move', ...move);
      return;
    }
    const text = element.value || '', start = element.selectionStart, end = element.selectionEnd;
    if (start === null || end === null) return;
    const backward = element.selectionDirection === 'backward';
    const anchor = backward ? end : start, focus = backward ? start : end;
    const multi = element.tagName === 'TEXTAREA';
    if (key === 'Delete' || key === 'Backspace') {
      if (start === end && ctrl) {
        if (key === 'Delete') element.setSelectionRange(start, wordEnd(text, start));
        else element.setSelectionRange(wordStart(text, start), start);
      }
      return exec(element.selectionStart === element.selectionEnd && key === 'Delete' ? 'forwardDelete' : 'delete');
    }
    let to = null;
    if (key === 'Left') to = ctrl ? wordStart(text, focus) : shift ? Math.max(0, focus - 1) : Math.min(start, end);
    else if (key === 'Right') to = ctrl ? wordEnd(text, focus) : shift ? Math.min(text.length, focus + 1) : Math.max(start, end);
    else if (key === 'Home') to = ctrl || !multi ? 0 : lineStart(text, focus);
    else if (key === 'End') to = ctrl || !multi ? text.length : lineEnd(text, focus);
    else if (key === 'PageUp') to = 0;
    else if (key === 'PageDown') to = text.length;
    else if (key === 'Up' || key === 'Down') {
      if (!multi) to = key === 'Up' ? 0 : text.length;
      else {
        const column = focus - lineStart(text, focus);
        if (key === 'Up') { const here = lineStart(text, focus); to = here ? Math.min(lineStart(text, here - 1) + column, here - 1) : 0; }
        else { const next = lineEnd(text, focus); to = next < text.length ? Math.min(next + 1 + column, lineEnd(text, next + 1)) : text.length; }
      }
    }
    if (to === null) return;   // F-keys, Insert, Print Screen…: nothing in a text box
    if (shift) element.setSelectionRange(Math.min(anchor, to), Math.max(anchor, to), to < anchor ? 'backward' : 'forward');
    else element.setSelectionRange(to, to);
  }

  function type(text) {
    if (text.startsWith(EDIT)) {
      const [key, mods] = text.slice(EDIT.length).split(':');
      try { editField(key, Number(mods) || 0); } catch (_) {}
      return true;
    }
    const manager = findManager();
    if (!manager) return fallBack('Steam keyboard lost');
    try { manager.HandleVirtualKeyDown(text); } catch (_) { return fallBack('Steam keyboard refused a key'); }
    return true;
  }

  // ---- Drawing ----
  const look = config.look;
  const rgb = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
  const rgba = (hex, alpha) => `rgba(${rgb(hex).join(',')},${Math.max(0, Math.min(1, alpha)).toFixed(3)})`;
  const light = hex => { const [r, g, b] = rgb(hex).map(v => v / 255); return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.55; };
  const alpha = look.key_opacity / 100 * (look.style === 'outline' ? 0.3 : 1);
  const hover = colors.hover, pressed = colors.pressed, hi = colors.highlight, label = colors.label;
  const lit = c => ({glow:`0 0 10px ${rgba(c, .85)}, inset 0 0 8px ${rgba(c, .5)}`, flat:`inset 0 0 0 2px ${c}`,
    outline:`inset 0 0 0 2px ${c}, 0 0 8px ${rgba(c, .5)}`, raised:`inset 0 0 0 2px ${c}, 0 2px 0 rgba(0,0,0,.5)`}[look.style] ||
    `inset 0 0 0 2px ${c}`);
  const rest = {glow:`0 0 0 1px ${rgba(hi, .35)}, inset 0 0 6px ${rgba(hi, .18)}`, outline:`inset 0 0 0 1.5px ${rgba(label, .45)}`,
    raised:'inset 0 1px 0 rgba(255,255,255,.14), 0 2px 0 rgba(0,0,0,.5)'}[look.style] || 'none';
  const glow = look.style === 'glow';
  const R = '#' + ROOT_ID;
  const style = document.createElement('style');
  style.id = STYLE_ID; style.dataset.framework = 'framework-keyboard';  // the system theme leaves it alone
  style.textContent =
    `body>:not(${R}):not(style):not(script){visibility:hidden!important}` +
    `${R}{position:fixed;inset:0;z-index:2147483647;background:transparent;pointer-events:none;` +
      `font:600 12px/1 "Motiva Sans","Noto Sans",Arial,sans-serif;color:${label};user-select:none;overflow:hidden;touch-action:none}` +
    // The background is a panel just around the keys (Background Opacity); the rest stays clear.
    `${R} .panel{position:absolute;box-sizing:border-box;border-radius:${look.roundness + 4}px;` +
      `background:${rgba(colors.background, look.background_opacity / 100)};pointer-events:none}` +
    `${R} .k{position:absolute;pointer-events:auto;box-sizing:border-box;display:flex;align-items:center;justify-content:center;flex-direction:column;` +
      `border-radius:${look.roundness}px;background:${rgba(colors.key, alpha)};box-shadow:${rest};color:${label};` +
      `white-space:nowrap;overflow:hidden;cursor:default;transition:background .06s,box-shadow .06s}` +
    `${R} .k.s{background:${rgba(colors.special, alpha)}}` +
    `${R} .k small{font-size:.72em;opacity:.7;margin-bottom:2px}` +
    `${R} .k.on{background:${rgba(colors.active, Math.max(alpha, .85))};color:${label}}` +
    `${R} .k.locked{box-shadow:inset 0 0 0 2px ${hi}}` +
    `${R} .k.fn{color:${hi}}` +
    `${R} .k.off{opacity:.3}` +
    `${R} .k:is(:hover,.aimed):not(.off){background:${hover};color:${light(hover) ? '#000' : '#fff'};box-shadow:${lit(hover)};` +
      `text-shadow:${glow ? `0 0 4px ${rgba(hover, .6)}` : 'none'}}` +
    `${R} .k.down:not(.off){background:${pressed};color:${light(pressed) ? '#000' : '#fff'};box-shadow:${lit(pressed)}}`;
  const root = document.createElement('div');
  root.id = ROOT_ID;
  root.setAttribute('role', 'group');
  root.setAttribute('aria-label', 'FrameWork Keyboard');
  const keys = [];   // [element, id, x, y, w, h] in key units
  const panel = document.createElement('div');
  panel.className = 'panel';
  root.appendChild(panel);

  // Rows of [id, width, height] and {gap}; "gap_after" adds space below a row.
  let y = 0, widest = 0;
  for (const row of config.layout.rows) {
    const items = Array.isArray(row) ? row : row.keys || [];
    let x = 0;
    for (const item of items) {
      if (item && typeof item === 'object' && !Array.isArray(item)) { x += Number(item.gap) || 0; continue; }
      const [id, w = 1, h = 1] = Array.isArray(item) ? item : [item];
      const element = document.createElement('div');
      element.className = 'k' + (isChar(id) || KEYPAD[id] || id === 'Space' ? '' : ' s');
      element.dataset.key = String(id);
      keys.push([element, String(id), x, y, w, h]);
      root.appendChild(element);
      x += w;
    }
    widest = Math.max(widest, x);
    y += 1 + (Array.isArray(row) ? 0 : Number(row.gap_after) || 0);
  }
  const tall = y;
  // Where Steam's own keys are (hidden, still laid out): SteamVR's grab handle sits on the strip below
  // them, so FrameWork's keys stay out of it. Without them, the strip Steam leaves (15%).
  function area() {
    let l = Infinity, t = Infinity, r = -Infinity, b = -Infinity;
    for (const element of document.querySelectorAll('[class*="KeyTheme_"]')) {
      if (element.closest('#' + ROOT_ID)) continue;
      const box = element.getBoundingClientRect();
      if (!box.width || !box.height) continue;
      l = Math.min(l, box.left); t = Math.min(t, box.top); r = Math.max(r, box.right); b = Math.max(b, box.bottom);
    }
    if (!(r - l > innerWidth * 0.5 && b - t > innerHeight * 0.4 && b <= innerHeight))
      return {l:5, t:6, r:innerWidth - 6, b:Math.round(innerHeight * 0.85)};
    return {l, t, r, b};
  }
  function place() {
    const gap = 0.08, box = area(), width = box.r - box.l, height = box.b - box.t;
    const unit = Math.max(8, Math.min(width / widest, height / tall));
    const left = box.l + (width - widest * unit) / 2, top = box.t + (height - tall * unit) / 2;
    root.style.fontSize = Math.round(unit * 0.34) + 'px';
    const pad = Math.max(3, unit * 0.12);
    Object.assign(panel.style, {left:left - pad + 'px', top:top - pad + 'px', width:widest * unit + 2 * pad + 'px',
      height:tall * unit + 2 * pad + 'px'});
    // OpenVR's page coordinates start at the lower left. Keep the target on the visible panel
    // even when a compact layout leaves empty space on either side of the viewport.
    state.corner = [Math.min(1, (left + widest * unit + pad) / innerWidth),
      Math.max(0, 1 - (top + tall * unit + pad) / innerHeight)];
    for (const [element, , x, y, w, h] of keys) {
      Object.assign(element.style, {left:left + (x + gap / 2) * unit + 'px', top:top + (y + gap / 2) * unit + 'px',
        width:(w - gap) * unit + 'px', height:(h - gap) * unit + 'px'});
    }
  }
  function enterLabel() {
    try { return !desktop && findManager()?.GetEnterKeyLabel?.() || labels.Enter || 'Enter'; } catch (_) { return 'Enter'; }
  }
  function paint() {
    for (const [element, id] of keys) {
      const shown = target(id), modifier = MODIFIERS[shown];
      let text = shown === 'Enter' ? enterLabel() : labels[shown] ?? shown;
      let small = '';
      if (isChar(shown)) {
        text = charFor(shown);
        if (!latch.shift && shifted[shown]) small = shifted[shown];
      } else if (KEYPAD[shown]) text = KEYPAD[shown];
      else if (shown === TARGET) small = 'Type on';
      element.replaceChildren(...(small ? [Object.assign(document.createElement('small'), {textContent:small})] : []),
        document.createTextNode(text));
      if (text.length > 4) element.style.fontSize = '.78em'; else element.style.fontSize = '';
      const lockedNow = modifier === 'shift' ? latch.shift === 2 : id === 'CapsLock' && latch.caps;
      const numLock = !desktop && shown === 'NumLock';
      const on = modifier ? !!latch[modifier] : id === 'Fn' ? !!latch.fn : numLock ? latch.num :
        id === TARGET ? typingOnPc : id === 'CapsLock' && latch.caps;
      const works = !!modifier || id === 'Fn' || id === 'CapsLock' || numLock || meaning(id) !== null;
      element.classList.toggle('on', on);
      element.classList.toggle('locked', lockedNow);
      element.classList.toggle('fn', !!latch.fn && !!fnMap[id]);
      element.classList.toggle('off', !works);
      element.setAttribute('aria-label', shown === TARGET ? 'Typing on ' + text + ': switch' : labels[shown] ?? text);
    }
  }
  const clearOneShots = () => {
    for (const name of ['ctrl', 'alt', 'super', 'fn']) latch[name] = 0;
    if (latch.shift === 1) latch.shift = 0;
  };
  function press(id) {
    const modifier = MODIFIERS[target(id)];
    if (modifier) {
      if (modifier === 'shift') latch.shift = (latch.shift + 1) % 3;
      else if (latch[modifier]) {
        // A modifier tapped again with nothing between: the modifiers alone (Super opens the start menu).
        if (desktop) type(`${CSI}0;${1 + bits()}u`);
        clearOneShots();
      } else latch[modifier] = 1;
      paint();
      return;
    }
    if (id === 'Fn') { latch.fn = latch.fn ? 0 : 1; paint(); return; }
    if (id === 'CapsLock') { latch.caps = !latch.caps; paint(); return; }
    if (!desktop && target(id) === 'NumLock') { latch.num = !latch.num; paint(); return; }
    const text = meaning(id);
    if (text === null) return;
    if (text === HAND_TO_PC) {
      try {
        const channel = new BroadcastChannel(KEYBOARD_CHANNEL);
        channel.postMessage({type:'type_on_pc'});
        channel.close();
      } catch (_) {}
      return;
    }
    if (type(text) === false) return;
    clearOneShots();
    paint();
  }
  function repeatable(id) {
    const key = target(id);
    return !MODIFIERS[key] && !NO_REPEAT.has(key);
  }
  const stopRepeat = () => {
    clearTimeout(state.repeatDelay); clearInterval(state.repeatTimer);
    for (const [element] of keys) element.classList.remove('down');
  };
  for (const [element, id] of keys) {
    element.addEventListener('pointerdown', event => {
      event.preventDefault();
      stopRepeat();
      if (element.classList.contains('off')) return;
      element.classList.add('down');
      const again = repeatable(id) && meaning(id);
      press(id);
      if (again && state.active) {
        let count = 0;
        state.repeatDelay = setTimeout(() => {
          state.repeatTimer = setInterval(() => {
            if (++count > 200 || !state.active || type(again) === false) stopRepeat();
          }, 50);
        }, 420);
      }
    });
    for (const kind of ['pointerup', 'pointerleave', 'pointercancel']) element.addEventListener(kind, stopRepeat);
  }
  // Steam's VR cursors can move over the keyboard without producing browser :hover.
  // Its cursor callback reports viewport coordinates for each hand independently.
  const aimed = new Map();
  function aim(cursor, next) {
    const previous = aimed.get(cursor);
    if (previous === next) return;
    if (next) aimed.set(cursor, next); else aimed.delete(cursor);
    if (previous && ![...aimed.values()].includes(previous)) previous.classList.remove('aimed');
    next?.classList.add('aimed');
  }
  function clearAim() {
    for (const element of aimed.values()) element.classList.remove('aimed');
    aimed.clear();
  }
  const cursorApi = window.SteamClient?.OpenVR?.VROverlay;
  if (cursorApi?.RegisterForCursorMovement) {
    state.cursorSubscription = cursorApi.RegisterForCursorMovement((cursor, active, x, y) => {
      const hit = active && Number.isFinite(x) && Number.isFinite(y) ? document.elementFromPoint(x, y) : null;
      aim(cursor, hit?.closest('#' + ROOT_ID + ' .k'));
    });
  }
  // Shown again: latches start released, and Enter shows what the field calls it.
  const listen = (where, kind, listener) => { where.addEventListener(kind, listener, true); state.listeners.push([where, kind, listener]); };
  listen(document, 'visibilitychange', () => {
    stopRepeat(); clearAim();
    Object.assign(latch, {shift:0, ctrl:0, alt:0, super:0, fn:0});
    paint();
  });
  listen(window, 'resize', place);
  listen(window, 'blur', () => { stopRepeat(); clearAim(); });

  (document.head || document.documentElement).appendChild(style);
  document.body.appendChild(root);
  place(); paint();
  // Steam re-rendering its page must not drop FrameWork's keyboard.
  state.observer = new MutationObserver(() => {
    if (!state.active) return;
    if (!style.isConnected) (document.head || document.documentElement).appendChild(style);
    if (!root.isConnected) document.body.appendChild(root);
  });
  for (const parent of new Set([document.body, style.parentNode])) state.observer.observe(parent, {childList:true});
  state.active = true; state.hash = config.hash; state.error = '';
  return {active:true, layout:config.layout_id, mode:config.mode, corner:state.corner};
})

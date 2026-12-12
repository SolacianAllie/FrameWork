  // Building blocks every page draws with: elements, icons and glyphs, buttons, switches, settings
  // rows, groups, menus, and the redraw that keeps unchanged elements in place (morphChildren).
  function node(tag, text, cls) {
    const el = document.createElement(tag);
    if (text !== undefined && text !== null) el.textContent = String(text);
    if (cls) el.className = cls;
    return el;
  }
  function append(parent, ...children) { for (const child of children) parent.appendChild(child); return parent; }
  function line(...children) { return append(node('div', null, 'fw-row'), ...children); }
  // A dropdown's or disclosure's chevron: down while closed, turned up while open.
  // One item chosen from a list opened in the page (a native <select> pops up a window the headset's
  // panel cannot show or click). `open` and `setOpen` keep it open across redraws; setOpen redraws.
  function listPicker({label, toggleLabel = label, items, value, open, setOpen, onChange, placeholder = '', prefix = '',
    disabled = false}) {
    const chosen = items.find(item => item.id === value);
    const wrap = node('div', null, 'fw-picker');
    wrap.setAttribute('aria-label', label);
    const toggle = action(null, () => setOpen(!open), 'fw-picker-toggle', disabled);
    toggle.setAttribute('aria-label', toggleLabel);
    toggle.setAttribute('aria-expanded', String(open && !disabled));
    append(toggle, node('span', prefix + (chosen?.name || placeholder), 'fw-picker-name'), chevron(open && !disabled));
    wrap.appendChild(toggle);
    if (open && !disabled) {
      const list = node('div', null, 'fw-picker-list');
      list.setAttribute('role', 'listbox');
      for (const item of items) {
        const option = action(item.name, () => { setOpen(false); onChange(item.id); }, 'fw-picker-option');
        option.dataset.fwChoice = item.id;
        option.setAttribute('role', 'option');
        option.setAttribute('aria-selected', String(item.id === value));
        list.appendChild(option);
      }
      wrap.appendChild(list);
    }
    return wrap;
  }
  function chevron(open, cls = '') {
    const mark = node('span', null, 'fw-chevron' + (open ? ' fw-open' : '') + (cls ? ' ' + cls : ''));
    mark.setAttribute('aria-hidden', 'true');
    return mark;
  }
  // The headset draws this page in software: anything rebuilt is laid out and repainted again
  // even when it looks the same, and a window-wide Command Bar is wide. A fresh build of the
  // bar or the rail is compared with what is showing; elements that match stay in place and
  // take the fresh build's click actions, so only what changed is drawn again. Subtrees with
  // form fields or media are always replaced (their state is not in the markup).
  const LIVE_PARTS = 'input,select,textarea,video,canvas,iframe';
  function markup(el) {
    if (el.matches?.(LIVE_PARTS) || el.querySelector?.(LIVE_PARTS)) return null;
    const html = el.outerHTML;
    return typeof html === 'string' ? html.replace(/fw-glyph-\d+/g, 'fw-glyph').replace(/-fwi\d+/g, '-fwi') : null;
  }
  function adopt(kept, fresh, moved) {
    if (fresh.fwClick) kept.fwClick = fresh.fwClick;
    moved.set(fresh, kept);
    for (let i = 0; i < fresh.children.length; i++) adopt(kept.children[i], fresh.children[i], moved);
  }
  // Brings `target`'s element children in line with `fresh`, keeping matching ones where they
  // are. `moved` maps fresh elements to the kept ones that stand in for them.
  function morphChildren(target, fresh, moved = new Map()) {
    const old = Array.from(target.children), oldMarks = old.map(markup);
    let cursor = 0;
    for (const next of fresh) {
      const mark = markup(next);
      let hit = -1;
      if (mark !== null) for (let i = cursor; i < old.length; i++) if (oldMarks[i] === mark) { hit = i; break; }
      if (hit >= 0) {
        for (let i = cursor; i < hit; i++) old[i].remove();
        adopt(old[hit], next, moved);
        cursor = hit + 1;
      } else if (cursor < old.length) target.insertBefore(next, old[cursor]);
      else target.appendChild(next);
    }
    for (let i = cursor; i < old.length; i++) old[i].remove();
    return moved;
  }
  // Inline custom properties are set only when they change: a change on the page root restyles
  // every element.
  function setVar(target, name, value) {
    if (!target?.style) return;
    if (value) { if (target.style.getPropertyValue?.(name) !== value) target.style.setProperty?.(name, value); }
    else if (target.style.getPropertyValue?.(name) !== '') target.style.removeProperty?.(name);
  }
  function playSound(kind = 'tap') {
    if (snapshot?.config?.modules?.dock_folders?.sound_enabled === false) return;
    const Audio = window.AudioContext || window.webkitAudioContext;
    if (!Audio) return;
    try {
      if (!audioContext) audioContext = new Audio();
      audioContext.resume?.().catch?.(() => {});
      const notes = kind === 'close' ? [560, 390] : kind === 'tab' ? [520, 700] : [620];
      const start = audioContext.currentTime;
      notes.forEach((frequency, index) => {
        const oscillator = audioContext.createOscillator();
        const gain = audioContext.createGain();
        const at = start + index * 0.055;
        oscillator.type = 'sine'; oscillator.frequency.value = frequency;
        gain.gain.setValueAtTime(0.0001, at);
        gain.gain.exponentialRampToValueAtTime(0.028, at + 0.012);
        gain.gain.exponentialRampToValueAtTime(0.0001, at + 0.095);
        oscillator.connect(gain); gain.connect(audioContext.destination);
        oscillator.start(at); oscillator.stop(at + 0.1);
      });
      // A running context keeps an audio output stream (and its thread) busy while idle;
      // suspend it once the cue has played. The next cue resumes it.
      clearTimeout(audioIdleTimer);
      audioIdleTimer = setTimeout(() => { audioContext?.suspend?.()?.catch?.(() => {}); }, 1500);
    } catch (_) { /* Audio is optional when the web renderer cannot play it. */ }
  }
  function action(text, click, cls, disabled = false, soundKind = 'tap') {
    const btn = node('button', text, cls || ''); btn.type = 'button'; btn.disabled = disabled;
    // The action lives on the button, so a button kept by morphChildren runs its fresh build's action.
    btn.fwClick = click;
    btn.addEventListener('click', event => { try {
      if(btn.dataset.fwPanelModule && (panelModuleDrag || Date.now()<panelModuleClickAfter))return;
      if (!btn.disabled) playSound(soundKind); btn.fwClick(event); }
      catch (e) { setError(String(e)); } });
    return btn;
  }
  function svgNode(tag, attributes = {}) {
    const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [key, value] of Object.entries(attributes)) el.setAttribute(key, String(value));
    return el;
  }
  // FrameWork's icon (native/framework.svg) from the checked tree framework/app_icon.py makes:
  // drawn into `svg` with its role colours as CSS variables so each place themes it,
  // and its ids made unique to this copy. (Kept the same in
  // bar.js and ui/03-widgets.js: tests/test_bar_button.mjs compares them.)
  let iconCopies = 0;
  function drawIcon(svg, tree) {
    const roles = {'#17283b':'face', '#30b9ff':'blue', '#9d66ff':'accent', '#dfcaff':'edge', '#101c2b':'background'};
    const suffix = '-fwi' + (++iconCopies);
    const value = (name, text) => name === 'id' || name === 'href' ? text + suffix :
      roles[text] ? 'var(--fw-icon-' + roles[text] + ',' + text + ')' :
      text.replace(/url\(\s*#([\w.-]+)\s*\)/g, (_, id) => 'url(#' + id + suffix + ')');
    const add = (parent, [tag, attributes, children]) => {
      const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
      for (const [name, text] of Object.entries(attributes)) el.setAttribute(name, value(name, String(text)));
      for (const child of children) add(el, child);
      parent.appendChild(el);
    };
    for (const [name, text] of Object.entries(tree[1])) if (name !== 'viewBox') svg.setAttribute(name, value(name, String(text)));
    for (const child of tree[2]) add(svg, child);
    return svg;
  }
  // Small icons drawn without the octagon frame, for Control Strip chips.
  const PLAIN_GLYPHS = new Set(['plug', 'plug_bolt', 'plug_check', 'battery', 'chevron_up', 'chevron_down', 'alert']);
  // `shapes` draws SteamVR's own 36x36 icon (filled paths) inside the octagon frame instead of
  // a FrameWork drawing; `fill` is its colour, FrameWork's gradient by default.
  function glyph(kind, shapes = null, fill = '') {
    const id = 'fw-glyph-' + ++glyphSequence;
    const svg = svgNode('svg', {viewBox:'0 0 64 64',class:'fw-symbol','aria-hidden':'true'});
    const gradient = svgNode('linearGradient', {id,x1:'0%',y1:'0%',x2:'100%',y2:'100%'});
    append(gradient, svgNode('stop', {offset:'0%','stop-color':'var(--fw-accent-blue)'}),
      svgNode('stop', {offset:'100%','stop-color':'var(--fw-accent)'}));
    svg.appendChild(append(svgNode('defs'), gradient));
    if (kind !== 'trash' && !PLAIN_GLYPHS.has(kind)) svg.appendChild(svgNode('path',
      {d:'M20 3H44L61 20V44L44 61H20L3 44V20Z',fill:'var(--fw-surface)',
        stroke:`url(#${id})`,'stroke-width':'3'}));
    const artwork = MODULE_ARTWORK[kind];
    if (artwork) {
      svg.appendChild(drawIcon(svgNode('g'), artwork));
      return svg;
    }
    const target = kind === 'apps'
      ? svg.appendChild(svgNode('g', {transform:'translate(7.7 7.7) scale(0.76)'})) : svg;
    const paths = {
      lock:'M24 29V24a8 8 0 0 1 16 0v5 M22 29h20v17H22z M32 36v5',
      unlock:'M24 29V24a8 8 0 0 1 15-4 M22 29h20v17H22z M32 36v5',
      move:'M32 16v32 M16 32h32 M26 22l6-6 6 6 M26 42l6 6 6-6 M22 26l-6 6 6 6 M42 26l6 6-6 6',
      reset:'M20 28a14 14 0 1 1 0 12 M20 18v10h10',
      plus:'M32 20v24 M20 32h24',
      refresh:'M45 26a14 14 0 1 0 1 10 M46 15v11H35',
      close:'M23 23l18 18 M41 23L23 41',
      attach:'M20 20v24 M45 32H26 M33 25l-7 7 7 7',
      clock:'M32 14a18 18 0 1 1 0 36a18 18 0 1 1 0-36 M32 22v10l7 5',
      battery_card:'M17 24h27v16H17z M44 29h4v6h-4 M21 28h11v8H21z',
      // The Panel's dock (an arrow into a side) turned to point down: the Command Bar onto the Panel.
      dock_bar:'M20 44h24 M32 19v19 M25 31l7 7 7-7',
      back:'M39 21L27 32l12 11',
      trash:'M20 20h24 M25 20l2 31h10l2-31 M28 16h8 M30 26v18 M34 26v18',
      apps:'M17 17h12v12H17z M35 17h12v12H35z M17 35h12v12H17z M35 35h12v12H35z',
      pencil:'M18 46l3-11 19-19 8 8-19 19z M37 19l8 8 M21 35l8 8',
      bluetooth:'M22 23l20 18-10 9V14l10 9-20 18',
      keyboard:'M14 22h36v20H14z M20 28h2 M27 28h2 M34 28h2 M41 28h2 M22 36h20',
      mouse:'M22 26a10 10 0 0 1 20 0v12a10 10 0 0 1-20 0z M32 16v10',
      gamepad:'M18 26h28l5 15a4 4 0 0 1-7 3l-5-6H25l-5 6a4 4 0 0 1-7-3z M24 30v6 M21 33h6 M40 31h1 M44 34h1',
      headphones:'M18 40v-6a14 14 0 0 1 28 0v6 M16 38h6v10h-6z M42 38h6v10h-6z',
      speaker:'M18 27h7l10-8v26l-10-8h-7z M41 25a10 10 0 0 1 0 14',
      phone:'M24 14h16v36H24z M30 45h4',
      computer:'M15 18h34v22H15z M26 46h12 M32 40v6',
      search:'M39 28a11 11 0 1 1-22 0a11 11 0 1 1 22 0z M36 36l11 11',
      wifi:'M14 29a26 26 0 0 1 36 0 M20 36a17 17 0 0 1 24 0 M26 43a8 8 0 0 1 12 0 M32 49v.5',
      airplane:'M32 13c2 0 3 2 3 5v9l14 8v4l-14-4v8l5 4v3l-8-2-8 2v-3l5-4v-8l-14 4v-4l14-8v-9c0-3 1-5 3-5z',
      room_view:'M15 22v-6h8 M41 16h8v6 M49 42v6h-8 M23 48h-8v-6 M19 32s5-8 13-8 13 8 13 8-5 8-13 8-13-8-13-8z M32 29.5a2.5 2.5 0 1 1 0 5a2.5 2.5 0 1 1 0-5z',
      playspace:'M11 47l9-13h24l9 13z M32 17a4 4 0 1 1 0 8a4 4 0 1 1 0-8z M32 25v13 M26 31h12',
      pin:'M32 51s-13-13-13-23a13 13 0 0 1 26 0c0 10-13 23-13 23z M32 24a4 4 0 1 1 0 8a4 4 0 1 1 0-8z',
      stream_pc:'M16 19h32v21H16z M26 46h12 M32 40v6 M25 31a10 10 0 0 1 14 0 M29 35a4 4 0 0 1 6 0',
      plug:'M26 12v11 M38 12v11 M21 23h22v8a11 11 0 0 1-22 0z M32 42v10',
      plug_bolt:'M12 14v10 M24 14v10 M8 24h20v7a10 10 0 0 1-20 0z M18 41v11 M50 12L38 33h10l-5 19 14-24H46z',
      plug_check:'M12 14v10 M24 14v10 M8 24h20v7a10 10 0 0 1-20 0z M18 41v11 M36 34l7 8 14-18',
      remove:'M22 24h20 M25 24l1.6 23h10.8l1.6-23 M29 19h6 M30 30v11 M34 30v11',
      save:'M18 17h22l7 7v23H18z M25 17v9h13v-9 M25 47V37h14v10',
      eye:'M12 32s8-12 20-12 20 12 20 12-8 12-20 12-20-12-20-12z M32 26.5a5.5 5.5 0 1 1 0 11a5.5 5.5 0 1 1 0-11z',
      speaker_off:'M18 27h7l10-8v26l-10-8h-7z M14 50L48 14',
      microphone:'M26 19a6 6 0 0 1 12 0v12a6 6 0 0 1-12 0z M20 30a12 12 0 0 0 24 0 M32 42v7 M26 49h12',
      microphone_off:'M26 19a6 6 0 0 1 12 0v12a6 6 0 0 1-12 0z M20 30a12 12 0 0 0 24 0 M32 42v7 M26 49h12 M16 49L48 15',
      bell:'M32 14a3 3 0 0 1 3 3v1.5a11 11 0 0 1 8 10.5v7l4 5v2H17v-2l4-5v-7a11 11 0 0 1 8-10.5V17a3 3 0 0 1 3-3z M28 46a4 4 0 0 0 8 0',
      check:'M20 33l8 8 16-17',
      star:'M32 14l5.3 11.3 12.4 1.5-9.1 8.6 2.4 12.3L32 41.6l-11 6.1 2.4-12.3-9.1-8.6 12.4-1.5z',
      gift:'M17 26h30v8H17z M19 34h26v13H19z M32 26v21 M32 26c-4-8-12-6-9-1 M32 26c4-8 12-6 9-1',
      friend:'M32 17a7 7 0 1 1 0 14a7 7 0 1 1 0-14z M19 47a13 13 0 0 1 26 0',
      family:'M25 19a5 5 0 1 1 0 10a5 5 0 1 1 0-10z M40 21a4 4 0 1 1 0 8a4 4 0 1 1 0-8z M15 45a10 10 0 0 1 20 0 M33 45a8 8 0 0 1 16 0',
      sale:'M17 31V17h14l17 17-14 14z M24 24h.5',
      comment:'M16 18h32v20H30l-8 7v-7h-6z',
      trade:'M18 26h26 M38 20l6 6-6 6 M46 40H20 M26 34l-6 6 6 6',
      clip:'M16 20h32v24H16z M16 27h32 M22 20l4 7 M32 20l4 7 M42 20l4 7',
      item:'M18 25l14-7 14 7v16l-14 7-14-7z M18 25l14 7 14-7 M32 32v16',
      battery:'M10 22h38v20H10z M48 28h5v8h-5',
      chevron_up:'M20 38l12-12 12 12',
      chevron_down:'M20 26l12 12 12-12',
      alert:'M32 12l22 38H10z M32 26v12 M32 44v1',
      vr_headset:'M14 24h36a4 4 0 0 1 4 4v10a4 4 0 0 1-4 4H40l-4-6h-8l-4 6H14a4 4 0 0 1-4-4V28a4 4 0 0 1 4-4z',
      vr_controller:'M21 23a11 11 0 1 1 22 0 M28 26h8v20a4 4 0 0 1-8 0z M31 32h2',
      vr_tracker:'M32 17l16 8v6l-16 8-16-8v-6z M32 39v8 M24 48h16',
      vr_base_station:'M20 15h24v24H20z M26 21h12v12H26z M32 39v8 M24 48h16',
      haptic_vest:'M24 14l-8 6v30h32V20l-8-6-8 6z M32 20v30 M22 28h3 M39 28h3 M22 36h3 M39 36h3 M22 44h3 M39 44h3',
      haptic_arms:'M14 25h36v14H14z M21 30v4 M28 30v4 M36 30v4 M43 30v4',
      haptic_hands:'M24 48V31l-5-8 M24 31V17 M30 30V13 M36 30V15 M42 32V21 M24 48h16l2-16 M28 40h2 M34 40h2',
      haptic_feet:'M26 13h10v22l11 6v7H22V23z M27 42h2 M34 42h2 M41 42h2',
      haptic_face:'M14 26h36v9a7 7 0 0 1-7 7H21a7 7 0 0 1-7-7z M21 34h2 M31 34h2 M41 34h2',
      haptic_glove:'M24 48V31l-5-8 M24 31V17 M30 30V13 M36 30V15 M42 32V21 M24 48h16l2-16 M24 42h18',
      // The Bracer's Controls actions (BRACER_RUN).
      play_pause:'M18 21v22l15-11z M40 21v22 M47 21v22',
      next_track:'M16 21v22l14-11z M30 21v22l14-11z M48 21v22',
      previous_track:'M48 21v22L34 32z M34 21v22L20 32z M16 21v22',
      camera:'M14 23h9l3-5h12l3 5h9v23H14z M32 27a7 7 0 1 1 0 14a7 7 0 1 1 0-14z',
      // Capture's record button: a ring with a dot to start, a square to stop.
      record:'M32 16a16 16 0 1 1 0 32a16 16 0 1 1 0-32z M32 26a6 6 0 1 1 0 12a6 6 0 1 1 0-12z',
      record_stop:'M32 16a16 16 0 1 1 0 32a16 16 0 1 1 0-32z M27 27h10v10H27z',
      recenter:'M32 18a14 14 0 1 1 0 28a14 14 0 1 1 0-28z M32 29a3 3 0 1 1 0 6a3 3 0 1 1 0-6z M32 11v7 M32 46v7 M11 32h7 M46 32h7',
      // Playspaces: Travel Mode (a car) and SteamVR's floor-height step.
      travel:'M13 42v-9l6-12h26l6 12v9z M13 33h38 M14 42v5h7v-5 M43 42v5h7v-5 M21 37h.01 M43 37h.01',
      floor:'M12 49h40 M32 14v26 M25 21l7-7 7 7 M25 33l7 7 7-7',
      graph:'M15 47h34 M17 41l9-11 7 6 13-16 M40 20h6v6',
      brightness:'M32 24a8 8 0 1 1 0 16a8 8 0 1 1 0-16z M32 13v5 M32 46v5 M13 32h5 M46 32h5 M18.6 18.6l3.5 3.5 M41.9 41.9l3.5 3.5 M45.4 18.6l-3.5 3.5 M22.1 41.9l-3.5 3.5',
      visor:'M12 26c6-5 13-7 20-7s14 2 20 7v9c-4 6-9 8-14 8l-6-6-6 6c-5 0-10-2-14-8z',
      terminal:'M14 18h36v28H14z M21 27l7 5-7 5 M31 39h12',
    };
    if (kind === 'gear') {
      // A simple eight-tooth silhouette reads clearly at the header's small size.
      svg.appendChild(svgNode('path', {d:'M29 14h6l1.4 5.2 4.1 1.7 4.7-2.7 4.2 4.2-2.7 4.7 1.7 4.1L54 32v6l-5.2 1.4-1.7 4.1 2.7 4.7-4.2 4.2-4.7-2.7-4.1 1.7L35 57h-6l-1.4-5.2-4.1-1.7-4.7 2.7-4.2-4.2 2.7-4.7-1.7-4.1L10 38v-6l5.2-1.4 1.7-4.1-2.7-4.7 4.2-4.2 4.7 2.7 4.1-1.7z',
        fill:'none',stroke:`url(#${id})`,'stroke-width':'2.5','stroke-linejoin':'round',transform:'translate(0 -3) scale(.84) translate(6 6)'}));
      svg.appendChild(svgNode('circle', {cx:32,cy:32,r:5.5,fill:'none',stroke:`url(#${id})`,'stroke-width':'2.5'}));
    } else if (kind === 'wifi' && shapes?.level !== undefined) {
      // The dot and three arcs, lit from the inside out by signal strength.
      ['M32 49v.5', 'M26 43a8 8 0 0 1 12 0', 'M20 36a17 17 0 0 1 24 0', 'M14 29a26 26 0 0 1 36 0'].forEach((d, index) => {
        const lit = shapes.level == null || index <= shapes.level;
        target.appendChild(svgNode('path', {d, fill:'none', stroke:lit ? `url(#${id})` : 'var(--fw-inactive)',
          'stroke-opacity':lit ? 1 : 0.3, 'stroke-width':'4', 'stroke-linecap':'round', 'stroke-linejoin':'round'}));
      });
    } else if (kind === 'speaker' && shapes?.volume !== undefined) {
      // Volume: the speaker, then a dot and up to three waves, each larger, for the level.
      const level = volumeLevel(shapes.volume);
      ['M12 27h6l9-8v26l-9-8h-6z', 'M33 32v.5', 'M37 26a8 8 0 0 1 0 12', 'M41 21a14 14 0 0 1 0 22',
       'M45 16a20 20 0 0 1 0 32'].slice(0, 1 + level).forEach((d, index) => target.appendChild(svgNode('path', {d,
        fill:'none', stroke:`url(#${id})`, 'stroke-width':'4', 'stroke-linecap':'round', 'stroke-linejoin':'round',
        ...(index ? {'data-fw-wave':index} : {})})));
    } else if (shapes?.length) {
      const group = target.appendChild(svgNode('g', {transform:'translate(14 14)'}));
      for (const shape of shapes) group.appendChild(svgNode('path', {d:shape.d, fill:fill || `url(#${id})`,
        ...(shape.evenodd ? {'fill-rule':'evenodd','clip-rule':'evenodd'} : {})}));
    } else if (paths[kind]) target.appendChild(svgNode('path', {d:paths[kind],fill:'none',
      // Stop shows only while recording: red in the artwork itself, so icons drawn outside the
      // page's styles (the Bracer's, sent to the overlay as SVG) match the Command Bar's fw-recording.
      stroke:kind === 'record_stop' ? '#ff5a5f' : `url(#${id})`,
      'stroke-width':'4','stroke-linecap':'round','stroke-linejoin':'round'}));
    return svg;
  }
  function iconAction(kind, label, click, extraClass = '', soundKind = 'tap') {
    const btn = action(null, click, 'fw-symbol-button' + (extraClass ? ' ' + extraClass : ''), false, soundKind);
    btn.title = label; btn.setAttribute('aria-label', label); btn.appendChild(glyph(kind));
    return btn;
  }
  // A right-click menu (the PC app's mouse): a few actions beside the pointer, as [label, run,
  // danger] items (falsy ones are left out). Closes on a choice, Escape, or a press elsewhere.
  let contextMenuElement = null;
  function closeContextMenu() { contextMenuElement?.remove(); contextMenuElement = null; }
  function contextMenu(event, items) {
    event.preventDefault(); event.stopPropagation?.();
    closeContextMenu();
    const list = items.filter(Boolean);
    if (!list.length) return null;
    const menu = node('div', null, 'fw-context-menu'); menu.setAttribute('role', 'menu');
    for (const [label, run, danger] of list) {
      const item = action(label, () => { closeContextMenu(); run(); }, 'fw-context-item' + (danger ? ' fw-context-danger' : ''));
      item.setAttribute('role', 'menuitem'); menu.appendChild(item);
    }
    menu.style.left = event.clientX + 'px'; menu.style.top = event.clientY + 'px';
    panel.appendChild(menu); contextMenuElement = menu;
    // Kept inside the window.
    const box = menu.getBoundingClientRect?.();
    if (box && typeof window.innerWidth === 'number') {
      if (box.right > window.innerWidth) menu.style.left = Math.max(0, event.clientX - box.width) + 'px';
      if (box.bottom > window.innerHeight) menu.style.top = Math.max(0, event.clientY - box.height) + 'px';
    }
    menu.querySelector?.('button')?.focus?.();
    return menu;
  }
  document.addEventListener('pointerdown', event => {
    if (contextMenuElement && !contextMenuElement.contains?.(event.target)) closeContextMenu();
  }, true);
  document.addEventListener('keydown', event => { if (event.key === 'Escape') closeContextMenu(); });
  // In the PC app, the browser's own menu (Back, Reload...) is never offered; text fields keep theirs.
  if (window.FrameWorkDesktop) document.addEventListener('contextmenu', event => {
    if (!event.defaultPrevented && !event.target?.closest?.('input,textarea,[contenteditable="true"]')) event.preventDefault();
  });
  // The app's lock button: open (unlocked) while something can be moved, closed otherwise.
  function editLock(unlocked, label, toggle, disabled = false) {
    const lock = iconAction(unlocked ? 'unlock' : 'lock', (unlocked ? 'Lock ' : 'Unlock ') + label, toggle,
      'fw-state fw-edit-lock' + (unlocked ? '' : ' fw-on'));
    lock.setAttribute('aria-pressed', String(!unlocked)); lock.disabled = !!disabled;
    return lock;
  }
  // App-wide icon buttons: a floppy disk saves or applies, a trash can removes, an eye previews.
  // `armed` shows a remove button waiting for its confirming second tap.
  function saveButton(label, click, disabled = false) {
    const btn = iconAction('save', label, click, 'fw-icon-save'); btn.disabled = !!disabled; return btn;
  }
  function primaryStar(primary, name, kind, choose, disabled = false) {
    const label = primary ? name + ' is the primary ' + kind : 'Make ' + name + ' the primary ' + kind;
    const star = iconAction('star', label, () => { if (!primary) choose(); },
      'fw-state fw-primary-star' + (primary ? ' fw-on' : ''));
    star.setAttribute('aria-pressed', String(primary));
    star.disabled = !!disabled;
    return star;
  }
  function eyeButton(label, click, disabled = false) {
    const btn = iconAction('eye', label, click, 'fw-icon-eye'); btn.disabled = !!disabled; return btn;
  }
  function trashButton(label, click, disabled = false, armed = false) {
    const btn = iconAction('remove', armed ? 'Tap again to confirm: ' + label : label, click,
      'fw-icon-trash' + (armed ? ' fw-armed' : ''));
    btn.disabled = !!disabled; return btn;
  }
  // The power mark beside a battery: a plug with a bolt while charging, a plug with a check
  // mark when plugged in but not charging, nothing on battery power.
  function powerMark(charging, plugged) {
    if (!charging && !plugged) return null;
    const label = charging ? 'Plugged in, charging' : 'Plugged in, not charging';
    const wrap = node('span', null, 'fw-power-mark'); wrap.title = label;
    wrap.setAttribute('role', 'img'); wrap.setAttribute('aria-label', label);
    const mark = glyph(charging ? 'plug_bolt' : 'plug_check');
    mark.style.width = '100%'; mark.style.height = '100%';
    wrap.appendChild(mark);
    return wrap;
  }
  function batteryMeter(percent, charging, plugged) {
    const wrap = node('span', null, 'fw-battery-chip');
    const low = percent != null && percent <= 20 && !charging;
    const meter = node('span', null, 'fw-battery-meter' + (low ? ' fw-low' : ''));
    meter.setAttribute('aria-hidden', 'true');
    for (let index = 0; index < 4; index++) {
      const slice = node('span', null, 'fw-battery-segment');
      slice.style.setProperty('--fw-battery-fill', `${Math.max(0, Math.min(100, ((percent ?? 0) - index * 25) * 4))}%`);
      meter.appendChild(slice);
    }
    const mark = powerMark(charging, plugged);
    append(wrap, ...(mark ? [mark] : []), meter,
      node('span', percent == null ? '—' : `${percent}%`, 'fw-battery fw-battery-percent' + (low ? ' fw-low' : '')));
    return wrap;
  }
  // Collapsed cards are remembered on this device.
  const collapsedCards = new Set();
  try { for (const id of JSON.parse(localStorage.getItem('framework-collapsed') || '[]')) collapsedCards.add(String(id)); }
  catch (_) { /* storage is optional */ }
  // A section on a card of its own. `build` fills it through `content`, like a page does.
  // `closed`: it starts closed, and the ones opened are remembered instead (Settings).
  const expandedCards = new Set();
  try { for (const id of JSON.parse(localStorage.getItem('framework-expanded') || '[]')) expandedCards.add(String(id)); }
  catch (_) { /* storage is optional */ }
  // Opens or folds a section that starts folded (expandedCards), remembered on this device.
  function setExpanded(id, open) {
    if (open) expandedCards.add(id); else expandedCards.delete(id);
    try { localStorage.setItem('framework-expanded', JSON.stringify([...expandedCards])); } catch (_) {}
  }
  function card(id, title, build, closed = false) {
    const box = node('section', null, 'fw-card'); box.dataset.fwComponent = id;
    const open = closed ? expandedCards.has(id) : !collapsedCards.has(id);
    const head = action(null, () => {
      const set = closed ? expandedCards : collapsedCards, key = closed ? 'framework-expanded' : 'framework-collapsed';
      if (set.has(id)) set.delete(id); else set.add(id);
      try { localStorage.setItem(key, JSON.stringify([...set])); } catch (_) {}
      render();
    }, 'fw-card-head', false, 'tab');
    head.setAttribute('aria-expanded', String(open));
    head.setAttribute('aria-label', (open ? 'Collapse ' : 'Expand ') + title);
    append(head, chevron(open, 'fw-chevron-side'), node('span', title, 'fw-card-title'));
    box.appendChild(head);
    if (open) {
      const body = node('div', null, 'fw-card-body'), outer = content;
      content = body;
      try { build(body); } finally { content = outer; }
      box.appendChild(body);
    }
    return box;
  }
  // Dialog title with its close button on the same line.
  function dialogHead(title, close, label = 'Close') {
    return append(node('div', null, 'fw-dialog-head'), node('strong', title), iconAction('close', label, close, '', 'close'));
  }
  // A field and its buttons on one line (folder pickers).
  function fieldRow(input, ...buttons) { return append(node('div', null, 'fw-field-row'), input, ...buttons); }
  // Every on/off control is a slider switch.
  function switchInput(checked, label) {
    const input = node('input', null, 'fw-switch'); input.type = 'checkbox'; input.checked = !!checked;
    input.setAttribute('role', 'switch'); input.setAttribute('aria-label', label);
    input.setAttribute('aria-checked', checked ? 'true' : 'false');
    input.addEventListener('change', () => input.setAttribute('aria-checked', input.checked ? 'true' : 'false'));
    return input;
  }
  // ---- The layout shared by Customization, Tweaks and Settings ----
  // Each page shows one tab at a time; the tab chosen on each page is remembered on this device.
  const pageTabs = {};
  try { Object.assign(pageTabs, JSON.parse(localStorage.getItem('framework-tabs') || '{}')); }
  catch (_) { /* storage is optional */ }
  function showTab(pageId, id) {
    if ((pageId === 'manage' || pageId === 'systems') && pageTabs[pageId] !== id) bracerEntry = true;
    pageTabs[pageId] = id;
    try { localStorage.setItem('framework-tabs', JSON.stringify(pageTabs)); } catch (_) {}
  }
  // The tab bar across the top of a page: `tabs` is [[id, label, attention]]. Returns the tab shown.
  function subnav(pageId, label, tabs, onChange) {
    const current = tabs.some(([id]) => id === pageTabs[pageId]) ? pageTabs[pageId] : tabs[0][0];
    // Six or more tabs: smaller text, each tab as wide as its name, so the names still fit.
    const bar = node('div', null, 'fw-subnav' + (tabs.length > 5 ? ' fw-subnav-dense' : ''));
    bar.setAttribute('role', 'tablist'); bar.setAttribute('aria-label', label);
    for (const [id, text, attention] of tabs) {
      const tab = action(text, () => {
        if (id === current) return;
        showTab(pageId, id); renderedPage = ''; error = ''; render(); onChange?.();
      }, attention ? 'fw-attention' : '', false, 'tab');
      tab.setAttribute('role', 'tab'); tab.setAttribute('aria-selected', String(id === current));
      tab.dataset.fwTab = pageId + ':' + id;
      bar.appendChild(tab);
    }
    content.appendChild(bar);
    return current;
  }
  // A titled group of rows, filled by `build` through `content`. `aside`: a short note at the
  // right of the title. A group left empty is not shown.
  function group(title, build, aside = '', locked = false) {
    const box = node('section', null, 'fw-group'); box.dataset.fwGroup = title;
    if (title) {
      const head = append(node('div', null, 'fw-group-title'), node('span', title));
      // `aside`: a short note, or a control (an arrangeable list's lock) at the title's right.
      if (aside) head.appendChild(typeof aside === 'string' ? node('span', aside, 'fw-group-aside') :
        append(node('span', null, 'fw-group-lock'), aside));
      box.appendChild(head);
    }
    const body = node('div', null, 'fw-group-body' + (locked ? ' fw-locked' : '')), outer = content;
    content = body;
    try { build(body); } finally { content = outer; }
    box.appendChild(body);
    if (body.children.length) content.appendChild(box);
    return box;
  }
  // The PC app's own tabs (Systems' Panel, Bar, Bracers, Visor and Monitors, Modules, and Settings →
  // FrameWork) and the Bracers' and Visor's VR Previews: the tab names the page, so it starts with
  // its first card: no module title, and in Systems the first group's title (which only repeated
  // the tab's name) left off. (The headset keeps its titles: the module's close button is there.)
  function systemsPane() {
    if (!window.FrameWorkDesktop) return false;
    if (!desktopControls) return page === 'bracer' || page === 'visor' || page === 'arrangement';
    return !['add', 'edit', 'folder_edit'].includes(page);
  }
  function leadGroup(title, build, aside = '') {
    const box = group(title, build, aside);
    if (title && systemsPane() && box.children.length > 1) box.children[0].remove();
    return box;
  }
  // One setting: its label (and a one-line hint) on the left, its control(s) on the right.
  // options.label: the whole row is a <label>, so tapping anywhere on it flips its switch.
  // options.stack: the control goes under the label, full width (long option lists).
  // options.why: why the control is unavailable, on its own line under the hint.
  function setting(label, controls, hint = '', options = {}) {
    const list = [].concat(controls ?? []).filter(Boolean);
    const row = node(options.label ? 'label' : 'div', null, 'fw-set' + (options.stack ? ' fw-stack' : '') +
      (options.locked ? ' fw-locked' : '') + (options.cls ? ' ' + options.cls : ''));
    // `icon`: a glyph before the label (the module switches show each module's rail icon).
    const name = node('span', options.icon ? null : label, 'fw-set-label' + (options.icon ? ' fw-set-iconic' : ''));
    if (options.icon) append(name, glyph(options.icon), node('span', label, 'fw-set-name'));
    const text = append(node('span', null, 'fw-set-text'), name);
    if (hint) text.appendChild(typeof hint === 'string' ? node('span', hint, 'fw-set-hint') : hint);
    if (options.why) text.appendChild(node('span', options.why, 'fw-set-hint fw-set-why'));
    row.appendChild(text);
    if (list.length) row.appendChild(append(node('span', null, 'fw-set-control'), ...list));
    if (options.group) { row.setAttribute('role', 'group'); row.setAttribute('aria-label', options.group); }
    return content.appendChild(row);
  }
  function settingDisclosure(row, label, open, toggle) {
    const text = row.children[0];
    const button = action(null, toggle, 'fw-fold' + (open ? ' fw-open' : ''));
    button.appendChild(chevron(open, 'fw-chevron-side'));
    button.setAttribute('aria-label', label);
    button.setAttribute('aria-expanded', String(open));
    text.classList.add('fw-fold-text');
    text.addEventListener('click', toggle);
    row.insertBefore(button, text);
  }
  // A setting that is on or off: the usual slider switch at the row's right.
  const switchChanges = new Map();
  function switchSetting(label, checked, apply, {hint = '', disabled = false, aria = label, locked = false, data = {}, icon = '', indicator = false,
    why = ''} = {}) {
    const target = page === 'screens' ? screensSelected : page === 'bracer' ? bracerSelection : '';
    const key = page + ':' + target + ':' + aria;
    const toggle = switchInput(checked, aria);
    const status = node('span', '', 'fw-switch-progress');
    const dot = indicator ? node('span', null, 'fw-module-dot') : null;
    dot?.setAttribute('aria-hidden', 'true');
    status.setAttribute('role', 'status');
    const paint = change => {
      // Settling: the change went through but this drawing still has the old setting (its new
      // state is on its way): keep showing the new place, so the switch never flicks back.
      if (change?.settling && !!checked === change.enabled) {
        clearTimeout(change.timer);
        switchChanges.delete(key);
        change = null;
      }
      const busy = change?.pending === true || change?.settling === true;
      toggle.checked = busy ? change.enabled : !!checked;
      dot?.classList.toggle('fw-on', toggle.checked);
      toggle.disabled = change?.pending === true || disabled;
      toggle.setAttribute('aria-checked', String(toggle.checked));
      toggle.setAttribute('aria-busy', String(busy));
      toggle.dataset.fwWaiting = busy && change.feedback ? 'visible' : '';
      status.textContent = !change?.feedback ? '' : change.pending ? (change.enabled ? 'Enabling…' : 'Disabling…') :
        toggle.checked !== change.enabled ? 'Unchanged' : (toggle.checked ? 'On' : 'Off');
    };
    paint.checked = !!checked;
    Object.assign(toggle.dataset, data);
    const current = switchChanges.get(key);
    if (current) current.paint = paint;
    paint(current);
    toggle.addEventListener('change', async () => {
      const previous = switchChanges.get(key);
      if (previous?.pending || disabled) return;
      if (previous) clearTimeout(previous.timer);
      const enabled = toggle.checked;
      const change = {enabled, pending:true, feedback:false, paint, timer:null};
      switchChanges.set(key, change);
      paint(change);
      let failed = false;
      try {
        const result = apply(enabled);
        if (result && typeof result.then === 'function') {
          change.timer = setTimeout(() => {
            change.feedback = true;
            change.paint(change);
          }, 400);
          // request() answers a refusal with null and its error on the page, rather than throwing.
          if (await result === null && error) failed = true;
        } else if (change.paint === paint) {
          checked = enabled;
        }
      } catch (err) {
        failed = true;
        if (!stopped) setError(err);
      } finally {
        clearTimeout(change.timer);
        if (switchChanges.get(key) === change) {
          change.pending = false;
          const clear = () => {
            switchChanges.delete(key);
            change.paint(null);
          };
          if (!failed && change.paint.checked !== enabled) {
            // Through, but the page hasn't drawn the new setting yet: hold the new place until it
            // does (paint lets go then), or for 3 s at most, then show whatever the Frame says.
            change.settling = true;
            change.paint(change);
            change.timer = setTimeout(() => { if (switchChanges.get(key) === change) clear(); }, 3000);
          } else if (change.feedback) {
            change.paint(change);
            change.timer = setTimeout(clear, 650);
          } else clear();
        }
      }
    });
    const row = setting(label, [status, toggle], hint, {label:true, locked, why,
      cls:dot ? 'fw-switch-row fw-module-toggle' : 'fw-switch-row', icon});
    if (dot) {
      const title = row.children[0].children[0];
      title.classList.add('fw-set-iconic');
      title.replaceChildren(dot, node('span', label));
    }
    return toggle;
  }
  // A choice between a few options as one joined control; `options` is [[value, text, aria]].
  function segmented(label, options, current, apply, disabled = false, full = false) {
    const seg = node('div', null, 'fw-seg' + (full ? ' fw-seg-full' : ''));
    seg.setAttribute('role', 'group'); seg.setAttribute('aria-label', label);
    for (const [value, text, aria] of options) {
      const chosen = value === current;
      const btn = action(text, () => { if (!chosen) apply(value); }, chosen ? 'fw-on' : '', disabled);
      btn.setAttribute('aria-pressed', String(chosen));
      if (aria) btn.setAttribute('aria-label', aria);
      seg.appendChild(btn);
    }
    return seg;
  }
  // − value +, for a number changed a step at a time.
  function stepControl(label, shown, less, more, {lessLabel = 'less', moreLabel = 'more', canLess = true,
    canMore = true, disabled = false} = {}) {
    const down = action('−', less, '', disabled || !canLess), up = action('+', more, '', disabled || !canMore);
    down.setAttribute('aria-label', `${label}: ${lessLabel}`); up.setAttribute('aria-label', `${label}: ${moreLabel}`);
    return append(node('span', null, 'fw-step'), down, node('span', shown, 'fw-step-value'), up);
  }
  // A slider with its value beside it; the setting is written when the slider is let go.
  // A slider: `commit` saves its value when it is let go; `live` (optional) shows each value while
  // it moves (a preview), before it is saved.
  function slideControl(label, min, max, step, value, format, commit, disabled = false, live = null) {
    const range = node('input'); range.type = 'range'; range.min = min; range.max = max; range.step = step;
    range.value = value; range.disabled = !!disabled; range.setAttribute('aria-label', label);
    const shown = node('span', format(Number(value)), 'fw-slide-value');
    range.addEventListener('pointerdown', holdRender);
    range.addEventListener('input', () => { shown.textContent = format(Number(range.value)); live?.(Number(range.value)); });
    range.addEventListener('change', () => { releaseRender(); commit(Number(range.value)); });
    return append(node('span', null, 'fw-slide'), range, shown);
  }
  // A row of buttons at the foot of a group, and free content (pickers, grids) inside one.
  function actions(...buttons) { return content.appendChild(append(node('div', null, 'fw-actions'), ...buttons.filter(Boolean))); }
  function block(...children) { return content.appendChild(append(node('div', null, 'fw-block'), ...children.filter(Boolean))); }
  // The state of what a page depends on, at its top: kind is good, warn, bad or off.
  function statusBanner(kind, title, detail = '', pills = [], button = null) {
    const text = append(node('span', null, 'fw-status-text'), node('span', title, 'fw-status-title'));
    if (detail) text.appendChild(node('span', detail, 'fw-status-detail'));
    const banner = append(node('div', null, 'fw-status fw-status-' + kind), node('span', null, 'fw-status-dot'), text);
    banner.setAttribute('role', 'status');
    if (pills.length) text.appendChild(append(node('span', null, 'fw-status-pills'),
      ...pills.map(([pillKind, label]) => node('span', label, 'fw-pill fw-' + pillKind))));
    if (button) banner.appendChild(button);
    return content.appendChild(banner);
  }

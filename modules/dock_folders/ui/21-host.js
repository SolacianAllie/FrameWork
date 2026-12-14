  // The native panel reports attach/detach; refresh the settings toggle if it is showing.
  // Only what the page draws differently: the panel's and bar's fractions of the page are CSS
  // variables (set by the native page), so a bar being resized does not rebuild the page.
  let panelStateKey = '';
  function onPanelState() {
    const native = window.frameworkPanel || {};
    const key = JSON.stringify([native.attached, native.stripDetached, native.stripDock, native.stripSized,
      native.zoomLevel, native.barView, native.wristSettings]);
    if (key === panelStateKey) return;
    panelStateKey = key;
    if (visible) render();
  }
  // The native panel draws one page onto its OpenVR surfaces. It needs to know when most of
  // the page is deliberately empty, and where a detached Command Bar ends and the panel begins.
  let reportedLayout = '', bodyElement = null, railElement = null, looseStripNow = false;
  function reportLayout(body, looseStrip, force = false) {
    const native = window.frameworkPanel;
    if (!native?.layout) return;
    const ratio = window.devicePixelRatio || 1;
    const split = looseStrip && stripElement && !barElsewhere() ? {
      strip: Math.round(stripElement.getBoundingClientRect().bottom * ratio),
      body: Math.round(body.getBoundingClientRect().top * ratio)} : {strip:0, body:0};
    // A closed module leaves only the navigation rail: the panel's move grip goes to its top.
    const box = moduleClosed && railElement?.isConnected ? railElement.getBoundingClientRect() : null;
    const rail = box ? {left:Math.round(box.left), top:Math.round(box.top), width:Math.round(box.right - box.left),
      height:Math.max(0, Math.round(box.bottom - box.top))} : null;
    const next = JSON.stringify({sparse:moduleClosed || !!panelSlide, ...split, rail});
    if (next === reportedLayout && !force) return;
    reportedLayout = next; native.layout(moduleClosed || !!panelSlide, split.strip, split.body, rail);
  }
  // The native panel resized or zoomed the page: the split moved in page pixels. It waits for
  // this report before showing the next frame, so it is always sent, once the page has laid out.
  function relayout() {
    const send = () => { if (bodyElement?.isConnected) reportLayout(bodyElement, looseStripNow, true); };
    if (window.requestAnimationFrame) requestAnimationFrame(() => requestAnimationFrame(send)); else send();
  }
  window.addEventListener?.('resize', relayout);
  window.addEventListener?.('fw-panel-state', onPanelState);
  // A Command Bar across the window is drawn by a small page of its own (native/bar.html), so this
  // page stays the panel's width: the headset draws pages in software, at a cost that grows with
  // their size. This page keeps the bar (hidden) with its state and actions, tells the helper
  // when it changes, hands it a copy (barPayload) and acts on taps passed back (barEvent).
  function barElsewhere() { return !!window.frameworkPanel?.barView; }
  let barObserver = null, barWatched = null, barQueued = false, barLast = '', barCss = '';
  function barPath(el) {
    const path = [];
    while (el && el !== stripElement) {
      if (!el.parentNode) return null;
      path.unshift(Array.prototype.indexOf.call(el.parentNode.children, el));
      el = el.parentNode;
    }
    return el ? path : null;
  }
  function barState() {
    if (!stripElement?.isConnected) return null;
    const values = Array.from(stripElement.querySelectorAll?.('input') || [], input => [barPath(input), input.value]);
    // The page's classes that shape a detached bar (its width handle and the end it sits at).
    const body = String(document.body?.className || '').split(/\s+/)
      .filter(name => ['fw-strip-loose', 'fw-strip-across', 'fw-strip-dock-right'].includes(name)).join(' ');
    return {html:stripElement.outerHTML, cls:panel.className.replace(/\s*\bfw-bar-elsewhere\b/, ''),
      style:panel.getAttribute('style') || '', root:document.documentElement?.getAttribute?.('style') || '', body, values};
  }
  function barChanged() {
    if (barQueued) return;
    barQueued = true;
    Promise.resolve().then(() => {
      barQueued = false;
      const state = visible && barElsewhere() ? barState() : null;
      const text = state ? JSON.stringify(state) : '';
      if (!text || text === barLast) return;
      barLast = text;
      window.frameworkPanel?.barChanged?.();
    });
  }
  function watchBar() {
    const want = barElsewhere() && stripElement?.isConnected && typeof MutationObserver === 'function';
    if (!want) { barObserver?.disconnect(); barWatched = null; barLast = ''; return; }
    if (barWatched !== stripElement) {
      barObserver ||= new MutationObserver(barChanged);
      barObserver.disconnect();
      barObserver.observe(stripElement, {subtree:true, childList:true, attributes:true, characterData:true});
      barObserver.observe(panel, {attributes:true});
      if (document.documentElement) barObserver.observe(document.documentElement, {attributes:true});
      barWatched = stripElement;
    }
    barChanged();
  }
  // The bar's copy for its page; `full` adds the page's stylesheets (sent again when they change).
  function barPayload(full = false) {
    const state = barElsewhere() ? barState() : null;
    if (!state) return '';
    const css = Array.from(document.querySelectorAll?.('style') || [], style => style.textContent).join('\n');
    if (full || css !== barCss) { state.css = css; barCss = css; }
    return JSON.stringify(state);
  }
  // A tap or slider move on the bar's page, on the same element of this page's bar. A tap is only
  // passed on to the button it was meant for (same place and label).
  function barEvent(event) {
    if (event?.type === 'release') { releaseRender(); return true; }
    if (!barElsewhere() || !stripElement?.isConnected || !Array.isArray(event?.path) || !event.path.length) return false;
    let el = stripElement;
    for (const index of event.path) el = Number.isInteger(index) ? el?.children?.[index] : null;
    if (!el) return false;
    if (event.type === 'click') {
      if (el.tagName !== 'BUTTON' || (el.getAttribute('aria-label') || '') !== String(event.label || '')) return false;
      el.click();
      return true;
    }
    if (el.tagName !== 'INPUT' || !['pointerdown', 'input', 'change'].includes(event.type)) return false;
    if (typeof event.value === 'number' && Number.isFinite(event.value)) el.value = String(event.value);
    el.dispatchEvent(new Event(event.type, {bubbles:true}));
    return true;
  }
  // The PC companion reports when the Frame stops or starts answering.
  function connection(online) {
    if (frameOffline === !online) return;
    frameOffline = !online;
    if (visible && page === 'manage') refreshTweaks();
    if (visible && online) refreshStrip(true);
    if (visible) render();
  }
  // The wrist's arm buttons: for each module asked for, whether it is enabled, its rail icon
  // as a standalone SVG in the theme's colours (its face left as FWSURFACE for the helper to
  // colour per look), and its press sound. Audio is a run: action that opens a page, so it
  // uses the page buttons' tab; other run: actions keep the tap.
  const WRIST_GLYPHS = {
    ...Object.fromEntries(Object.keys(MODULE_ARTWORK).map(kind => [kind.slice('module:'.length), kind])),
    bracer_lock:'lock', bracer_home:'reset', panel_toggle:'apps', tweaks:'brightness',
  };
  const WRIST_ENABLED = {accessibility:()=>true,home:appsEnabled, cooling:coolingEnabled, diagnostics:diagnosticsEnabled,
    devices:devicesEnabled, controls:controlsEnabled,screens:screensEnabled, customization:customizationEnabled, capture:captureEnabled,
    manage:() => true};
  // The helper asks every few seconds; the icons are only drawn again when something they show
  // (the pages, their colours, which modules are on) has changed.
  let wristRailKey = '', wristRailJson = '';
  function wristRail(pages) {
    const style = getComputedStyle(panel);
    const value = name => style.getPropertyValue(name).trim();
    const colours = {'--fw-accent-blue':value('--fw-accent-blue') || '#30b9ff', '--fw-accent':value('--fw-accent') || '#9d66ff',
      '--fw-surface-raised':value('--fw-surface-raised') || '#101c2b'};
    const key = JSON.stringify([pages, colours, typeof window.frameworkPanel?.wristSettings?.bracerRadius,
      Object.keys(WRIST_ENABLED).map(name => WRIST_ENABLED[name]()), !!captureState().recording]);
    if (key === wristRailKey) return wristRailJson;
    wristRailKey = key;
    return wristRailJson = JSON.stringify((typeof window.frameworkPanel?.wristSettings?.bracerRadius==='number'?(Array.isArray(pages)?pages:[]):[...(Array.isArray(pages) ? pages : []).filter(p=>p!=='accessibility'),'accessibility']).filter(bracerKnown).map(target => {
      let svg = new XMLSerializer().serializeToString(glyph(bracerGlyph(target)));
      svg = svg.replace(/var\(--fw-surface\)/g, 'FWSURFACE')
        .replace(/var\((--fw-accent-blue|--fw-accent|--fw-surface-raised)\)/g, (_, name) => colours[name]);
      return {page:target, enabled:bracerInstant(target)||!WRIST_ENABLED[target]?true:WRIST_ENABLED[target](), svg,
        sound:target === 'run:audio_slider' ? 'tab' : 'tap'};
    }));
  }
  const api = {receive,receiveState,toggleMenu,openPage,setView,refreshTweaks,dispose,relayout,connection,barPayload,barEvent,
    selectBracer:which => selectBracer(which,false),
    shareMonitors:receiveMonitors,toggleEditLock,
    setPreviewMirror:on => { bracerMirror = !!on; bracerLiveKey = ''; render(); },
    desktopVisibility:on => {
      if (!window.FrameWorkDesktop || visible === !!on) return;
      if (!on && desktopControls) bracerEntry = true;
      visible = !!on; render();
    },
    wristRail,desktopKeyboard,
    // The wrist's native buttons play the panel's own tap sounds.
    cue:kind => playSound(['tab', 'close', 'tap'].includes(kind) ? kind : 'tap'),
    // The Bracer panel shows `target` (or hides, with no target), without telling the service
    // the menu opened: the dashboard panel's state is its own.
    wristShow:target => {
      if (!target) { if (visible) hide(); return; }
      const opening = !visible || page !== target;
      visible = true;
      openPage(target, false, opening);
    },
    close:() => { if (visible) hide(); },
    // The Visor's Command Bar page shows the bar at the top (`place` 'top') or bottom slot: at the
    // bottom its cards open above it, so the bar stays at the edge it is held by.
    visorBar:place => {
      if (!visorBarView) return false;
      document.body?.classList?.toggle?.('fw-visor-bottom', place === 'bottom');
      visible = true; render(); refreshStrip(true);
      return true;
    },
    // The Visor's Panel page opens (its rail on `side`, 'left' or 'right') or closes (null). Opening
    // and closing it is the Visor's own: the helper keeps it from the dashboard menu's state.
    visorPanel:side => {
      if (!visorPanelView) return false;
      if (side !== 'left' && side !== 'right') { if (visible) hide(); return true; }
      const moved = side !== visorPanelSide;
      visorPanelSide = side;
      if (!visible) toggleMenu(); else if (moved) render();
      return true;
    },
    // The headset's panel is open but drew nothing for a while: its menu is open to match (it may
    // have closed by itself), and its layout is reported again.
    ensureOpen:() => { if (!visible) toggleMenu(); else relayout(); return visible; },
    heartbeat:() => { lease = Date.now(); }};
  window.FrameWorkUI = api;
  call('get_state').then(r => { if (r.ok) receiveState(r.value); });
})();

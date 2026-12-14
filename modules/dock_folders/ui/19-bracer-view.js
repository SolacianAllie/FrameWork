  // The Bracer's Display Brightness and Audio pages. They share the retired `tweaks`
  // page key on the wrist; the open button chooses the view, and the service remembers
  // that choice for that arm while the panel is open.
  function wristArm() { return window.FrameWorkBracer === 'secondary' ? 'secondary' : 'primary'; }
  async function refreshWristBrightness() {
    if (wristBrightnessLoading) return;
    wristBrightnessLoading = true;
    let reply = await call('settings_status');
    if (!reply.ok && /unknown.*action/i.test(reply.error || '')) reply = await call('tweaks_status');
    wristBrightnessLoading = false;
    wristBrightnessStatus = reply.ok ? displayBrightnessRead(reply.value)
      : {level:null, locked:true, reason:reply.error || 'Settings unavailable'};
    if (page === 'tweaks' && visible && wristPageMode !== 'audio') renderSoon();
  }
  async function setWristBrightness(level) {
    if (wristBrightnessBusy || !Number.isFinite(level)) return;
    const previous = wristBrightnessStatus?.level ?? null;
    wristBrightnessBusy = true;
    wristBrightnessStatus = {...(wristBrightnessStatus || {}), level:Math.round(level), locked:false};
    if (page === 'tweaks' && wristPageMode !== 'audio') render();
    const reply = await call('set_vr_setting', {name:'display_brightness', value:Math.round(level) / 100});
    wristBrightnessBusy = false;
    if (!reply.ok) {
      wristBrightnessStatus = {...(wristBrightnessStatus || {}), level:previous, locked:true};
      setError(reply.error || 'Display brightness could not be changed');
      return;
    }
    error = '';
    tweaksStatus = reply.value;
    wristBrightnessStatus = displayBrightnessRead(reply.value);
    if (page === 'tweaks' && wristPageMode !== 'audio') render();
  }
  async function refreshWristAudio() {
    if (wristAudioLoading) return;
    wristAudioLoading = true;
    const reply = await call('strip_status', {fresh:true});
    wristAudioLoading = false;
    if (!reply.ok) {
      wristAudioError = reply.error || 'Audio controls are unavailable';
    } else {
      wristAudioError = '';
      stripStatus = reply.value;
    }
    if (page === 'tweaks' && visible && wristPageMode === 'audio') renderSoon();
  }
  function renderWristDisplay() {
    group('Display', () => {
      if (!wristBrightnessStatus) {
        block(node('p', 'Reading SteamVR settings…', 'fw-muted'));
        return;
      }
      const state = wristBrightnessStatus;
      const level = Number.isFinite(state.level) ? state.level : 100;
      setting('Display Brightness',
        slideControl('Display brightness', 40, 125, 1, level, value => value + '%',
          value => setWristBrightness(value), wristBrightnessBusy || state.locked),
        'SteamVR display brightness (analogGain).',
        {locked:wristBrightnessBusy || state.locked,
          why:state.locked ? (state.reason || 'SteamVR is not running on the Frame.') : ''});
    });
    block(node('p', 'This changes the Frame’s SteamVR display brightness.', 'fw-muted'));
  }
  function renderWristAudio() {
    group('Audio', () => {
      if (!stripStatus) {
        block(node('p', wristAudioError || 'Reading audio controls…', wristAudioError ? 'fw-error' : 'fw-muted'));
        return;
      }
      const audio = stripStatus.audio;
      const mic = stripStatus.microphone;
      if (!audio && !mic?.available) {
        block(node('p', 'Audio controls are turned off in Settings → Command Bar.', 'fw-muted'));
        return;
      }
      if (audio) block(volumeRow(audio));
      if (mic?.available) block(micRow(mic));
    });
    block(node('p', 'This changes the Frame’s headset and microphone volume.', 'fw-muted'));
  }
  function renderWristControls() {
    if (!wristPageMode) {
      block(node('p', 'Reading the Bracer page…', 'fw-muted'));
      return;
    }
    if (wristPageMode === 'audio') {
      if (!stripStatus && !wristAudioLoading) refreshWristAudio();
      renderWristAudio();
    } else {
      if (!wristBrightnessStatus && !wristBrightnessLoading) refreshWristBrightness();
      renderWristDisplay();
    }
  }
  async function openWristPageMode() {
    const reply = await call('controls_bracer_page_open', {bracer:wristArm()});
    wristPageMode = reply.ok && (reply.value || {}).mode === 'audio' ? 'audio' : 'brightness';
    if (page === 'tweaks' && visible) renderSoon();
  }
  async function refreshWristPageMode() {
    if (wristModeLoading) return;
    wristModeLoading = true;
    const reply = await call('controls_bracer_page_mode', {bracer:wristArm()});
    wristModeLoading = false;
    if (!reply.ok) return;
    const mode = (reply.value || {}).mode === 'audio' ? 'audio' : 'brightness';
    if (mode !== wristPageMode) {
      wristPageMode = mode;
      if (page === 'tweaks' && visible) renderSoon();
    }
  }
  function pollWristPageMode() {
    clearTimeout(wristModeTimer);
    wristModeTimer = 0;
    if (page !== 'tweaks' || !visible) return;
    refreshWristPageMode();
    wristModeTimer = setTimeout(pollWristPageMode, 700);
  }
  function startWristPageMode() {
    clearTimeout(wristModeTimer);
    wristModeTimer = 0;
    openWristPageMode().then(() => {
      if (page === 'tweaks' && visible) pollWristPageMode();
    });
  }
  function stopWristPageMode() {
    clearTimeout(wristModeTimer);
    wristModeTimer = 0;
  }

  // The PC app's two views of the Frame: the panel, or the Bracer on its own.
  // Frame Controls' parts: the settings pane shows that part's settings; the preview shows the
  // panel, or for the Bracers and the Visor their own view (`page` 'bracer', 'visor').
  // Monitors' preview is the PC's display arrangement (`page` 'arrangement', 12-monitors.js).
  const OWN_VIEWS = ['bracer', 'visor', 'arrangement'];
  function setView(view) {
    if (!window.FrameWorkDesktop || !['panel', 'bar', 'bracer', 'visor', 'screens', 'capture'].includes(view)) return;
    if ((view === 'screens' || view === 'capture') && desktopControls) { openPage(view); return; }
    if (view === 'capture') view = 'panel';   // its preview: the Panel, as the headset shows it
    if (view !== 'bracer' && desktopControls) {
      openPage('manage', view); return;
    }
    desktopPanelSetup = false;
    // The PC app clears its header's lock on each switch: told again, even when nothing changed.
    if (desktopPreview) { previewView = view; editLockSent = ''; Promise.resolve().then(reportEditLock); }
    if (view === 'screens') view = 'arrangement';
    if (OWN_VIEWS.includes(view)) {
      if (page === view) return;
      if (!OWN_VIEWS.includes(page)) panelPage = page;
      leavePage(); page = view; setModuleClosed(false); error = ''; wristResetConfirm = false;
      visible = true; render(); if (view === 'bracer') refreshBracer();
      if (view === 'arrangement') { refreshDesktopLayout(); window.frameworkShareMonitors?.('{"ask":true}'); }
    } else if (OWN_VIEWS.includes(page)) {
      // Back to the panel: shown as the headset opens it, the rail alone.
      page = 'home';
      if (['home','cooling','diagnostics','devices','controls','screens','customization','capture','manage'].includes(panelPage)) page = panelPage;
      leavePage(); error = '';
      if (railFirst) { if (panelSlide) stopSlide(); moduleClosed = true; }
      render();
    }
  }
  // The preview's lock, for the PC app's header: what it unlocks in this view, and whether it is open.
  function visorUnlocked() { return snapshot?.visor?.unlocked === true || visorMapUnlocked; }
  function editLockState() {
    if (!desktopPreview) return null;
    if (previewView === 'screens') return {view:'screens', unlocked:desktopUnlocked, label:'the display arrangement'};
    if (previewView === 'visor') return snapshot?.visor?.enabled ? {view:'visor', unlocked:visorUnlocked(), label:'Visor modules'} : null;
    if (previewView === 'bracer') {
      const wrist = panelControls()?.wristSettings;
      return wrist && wrist.on !== false ? {view:'bracer', unlocked:wrist.locked === false, label:'the Bracer'} : null;
    }
    if (previewView === 'panel') return {view:'panel', unlocked:layoutUnlocked, label:'module order'};
    return null;
  }
  function reportEditLock() {
    const state = editLockState(), message = JSON.stringify(state || {view:null});
    if (message === editLockSent) return;
    editLockSent = message; window.frameworkEditLock?.(message);
  }
  function toggleEditLock() {
    const state = editLockState();
    if (!state) return;
    const on = !state.unlocked;
    if (state.view === 'screens') desktopUnlocked = on;
    else if (state.view === 'visor') {
      // The headset's Move Modules too; with the Frame away the map still unlocks.
      visorMapUnlocked = on;
      call('visor_unlock', {on}).then(reply => { if (reply.ok && reply.value?.config) receiveState(reply.value, true); });
    }
    else if (state.view === 'bracer') panelControls()?.wrist({locked:!on});
    else if (state.view === 'panel') { layoutUnlocked = on; selected = null; }
    render();
  }
  // The preview is drawn to fit the page's width.
  let bracerResize = 0;
  window.addEventListener?.('resize', () => {
    clearTimeout(bracerResize);
    bracerResize = setTimeout(() => { if (!stopped && (page === 'bracer' || page === 'arrangement') && visible && !desktopDrag) render(); }, 150);
  });
  // While the Bracer view is up, its live state (shown, open, tracked) is asked for every few seconds.
  function syncBracerPoll() {
    const want = page === 'bracer' && visible;
    if (want && !bracerPoll) bracerPoll = setInterval(refreshBracer, 3000);
    else if (!want && bracerPoll) { clearInterval(bracerPoll); bracerPoll = 0; }
  }
  async function refreshBracer() {
    if (page !== 'bracer' || !visible) return;
    try { bracerChild()?.FrameWorkUI.heartbeat(); } catch (_) {}
    const resp = await call('get_state');
    if (resp.ok && page === 'bracer') receiveState(resp.value);
  }
  async function bracerTest(name, arg) {
    bracerBusy = name; render();
    await request('panel_action', {action:'wristTest', ...arg, ...(bracerSelection==='secondary'?{bracer:'secondary'}:{})});
    bracerBusy = ''; render(); refreshBracer();
  }
  function bracerLive() { return snapshot?.panel_state?.[bracerSelection==='secondary'?'bracerSecondary':'bracer'] || null; }
  function bracerChild() { return bracerFrame?.contentWindow?.FrameWorkUI ? bracerFrame.contentWindow : null; }
  // As the headset's Bracer does: the arm's buttons come out first and the panel rises from them
  // once its page is drawn; a change of module takes the panel down first; retracting takes the
  // panel down, then the arm back in. One step at a time toward what is wanted (renders come often).
  function bracerSync() {
    if (!bracerScreen) return;
    const key = (bracerOpen ? 'open:' : 'retracted:') + bracerModule;
    if (bracerTarget === key) return;  // already on its way there
    clearTimeout(bracerSlide); bracerTarget = key;
    bracerStep();
  }
  function bracerArmClass() { bracerStage?.children[1]?.classList.toggle('fw-arm-out', bracerArmOut); }
  function bracerStep() {
    bracerSlide = 0;
    if (!bracerScreen) { bracerTarget = null; return; }
    const now = Date.now(), want = bracerModule, open = bracerOpen;
    const later = ms => { bracerSlide = setTimeout(bracerStep, Math.max(0, ms)); };
    const left = since => bracerAnim - (now - since);
    const up = bracerScreen.classList.contains('fw-up');
    // The panel goes down for another module, or to retract.
    if (up && (want !== bracerShown || !open)) {
      bracerScreen.classList.remove('fw-up'); bracerDownAt = now; later(bracerAnim); return;
    }
    if (!up && left(bracerDownAt) > 0) { later(left(bracerDownAt)); return; }
    // Down: the page changes.
    if (!up && want !== bracerShown) {
      bracerShown = want; bracerDrawnAt = now;
      try { bracerChild()?.FrameWorkUI.wristShow(want); } catch (_) {}
    }
    if (!open) {
      // Retracting: the arm goes back in, then its buttons go.
      if (bracerArmOut) { bracerArmOut = false; bracerArmAt = now; bracerArmClass(); later(bracerAnim); return; }
      if (left(bracerArmAt) > 0) { later(left(bracerArmAt)); return; }
      bracerTarget = null;
      if (bracerArmShown) { bracerArmShown = false; render(); }
      return;
    }
    // Extending: the buttons are drawn under the FrameWork button, then come out.
    if (!bracerArmShown) { bracerArmShown = true; render(); later(30); return; }
    if (!bracerArmOut) { bracerArmOut = true; bracerArmAt = now; bracerArmClass(); later(bracerAnim); return; }
    if (left(bracerArmAt) > 0) { later(left(bracerArmAt)); return; }
    // Out: the panel rises with its page, a frame or two after it was drawn.
    if (want && !up) {
      if (now - bracerDrawnAt < 60) { later(60 - (now - bracerDrawnAt)); return; }
      bracerScreen.classList.add('fw-up');
    }
    bracerTarget = null;
    bracerIdleSync();
  }
  // Retract After: out with no module open, the arm goes back in once that long has passed without
  // a press (the headset's own Bracer does the same by itself, so this is not sent to it).
  function bracerIdleSync() {
    const counting = bracerOpen && !bracerModule && bracerRetractAfter > 0;
    if (!counting) { clearTimeout(bracerIdle); bracerIdle = 0; return; }
    if (bracerIdle && bracerIdleFor === bracerRetractAfter) return;  // already counting (renders come often)
    clearTimeout(bracerIdle); bracerIdleFor = bracerRetractAfter;
    bracerIdle = setTimeout(() => {
      bracerIdle = 0;
      if (!bracerOpen || bracerModule || page !== 'bracer') return;
      bracerOpen = false; bracerSync(); render();
    }, bracerRetractAfter * 1000);
  }
  // Something pressed on the preview, as if on the Bracer: shown in the preview, and in the
  // headset too while it is mirrored.
  function bracerPress(next) {
    clearTimeout(bracerIdle); bracerIdle = 0;
    if ('open' in next) { bracerOpen = next.open; if (!next.open) bracerModule = ''; }
    if ('page' in next && !bracerInstant(next.page) && next.page!=='accessibility') { bracerModule = next.page; if (next.page) bracerOpen = true; }
    bracerSync();
    const live = bracerLive();
    if (bracerMirror && live?.on) {
      call('panel_action', {action:'wristTest', ...next, ...(bracerSelection==='secondary'?{bracer:'secondary'}:{})}).then(resp => {
        if (!resp.ok) setError(resp.error || 'The Bracer did not answer');
        else refreshBracer();
      });
    }
    render();
  }
  // The preview's panel is a second copy of this page, as the headset's Bracer panel is: one
  // module, no rail or Command Bar, at the Bracer panel's size and text size. Its requests go
  // through this page.
  function bracerHost(child) {
    const remote = () => panelControls(false) || {};
    return {
      wristView:true,
      get attached() { return remote().attached; }, get stripDetached() { return remote().stripDetached; },
      get stripDock() { return remote().stripDock; }, get stripSized() { return remote().stripSized; },
      get zoomLevel() { return remote().zoomLevel; }, get wristSettings() { return remote().wristSettings; },
      get secondaryWristSettings() { return remote().secondaryWristSettings; },
      wrist:change => remote().wrist?.(change), attach:on => remote().attach?.(on), zoomTo:value => remote().zoomTo?.(value),
      strip:on => remote().strip?.(on), stripPlace:place => remote().stripPlace?.(place), reset:() => remote().reset?.(),
      wristClose:() => { if (bracerModule) bracerPress({page:''}); }};
  }
  function relay(payload, child) {
    let req;
    try { req = JSON.parse(payload); } catch (_) { return; }
    const reply = value => { try { child.FrameWorkUI?.receive(req.id, value); } catch (_) {} };
    // Opening and closing the menu is the Panel's own business (as in the headset).
    if (req.action === 'menu_state') { reply({ok:true, value:null}); return; }
    call(req.action, req.arg || {}).then(reply);
  }
  function makeBracerFrame() {
    const frame = node('iframe', null, 'fw-bracer-frame');
    frame.setAttribute('title', 'Bracer panel');
    frame.addEventListener('load', () => {
      const child = frame.contentWindow, doc = frame.contentDocument;
      if (!child || !doc || !SELF_SRC) return;
      child.FrameWorkDesktop = true;
      child.FrameWorkBracer=bracerSelection;
      child.frameworkPanel = bracerHost(child);
      child.frameworkCall = payload => relay(payload, child);
      for (const name of ['frameworkPreview', 'frameworkSplashPreview', 'frameworkSplashImport'])
        if (typeof window[name] === 'function') child[name] = window[name];
      const script = doc.createElement('script');
      script.src = SELF_SRC;
      script.onload = () => { clearTimeout(bracerSlide); bracerShown = ''; bracerTarget = null; bracerSync(); };
      doc.head.appendChild(script);
    });
    frame.srcdoc = '<!doctype html><html><head><meta charset="utf-8"><style>' +
      'html,body{width:100%;height:100%;margin:0;overflow:hidden;background:transparent}' +
      '#framework-main{top:0!important;right:0!important;width:100%!important;height:100%!important;' +
      'max-height:100%!important;transform:none!important;border-radius:18px!important;border:0!important;' +
      'box-shadow:none!important;background:transparent!important}' +
      '#framework-main .fw-body{border-radius:18px!important;border:0!important;box-shadow:none!important}' +
      '#framework-main .fw-rail,#framework-main .fw-strip{display:none!important}' +
      '#framework-main .fw-content{padding-top:14px!important}' +
      '</style></head><body class="fw-wrist-view"></body></html>';
    return frame;
  }
  // The FrameWork button's mark: FrameWork's icon (native/framework.svg), asked of the service
  // once (the PC app answers from its own copy) and drawn from then on; until it comes, the mark
  // is empty and the pages draw again when it arrives.
  let frameworkIconTree = null, frameworkIconAsked = 0;
  function frameworkGlyph() {
    const svg = svgNode('svg', {viewBox:'0 0 64 64', class:'fw-symbol fw-framework-icon', 'aria-hidden':'true'});
    if (frameworkIconTree) return drawIcon(svg, frameworkIconTree);
    if (Date.now() - frameworkIconAsked > 30000) {
      frameworkIconAsked = Date.now();
      call('framework_icon').then(reply => {
        if (reply.ok && Array.isArray(reply.value)) { frameworkIconTree = reply.value; renderSoon(); }
      });
    }
    return svg;
  }
  // The PC app's Bracer view: how it is now, the live preview, and its settings (the same as
  // Settings → Bracer in the headset).
  function dropBracerStage() {
    bracerStage?.remove(); bracerStage = null; bracerWindow = null; bracerFrame = null; bracerScreen = null;
    bracerArm = new Map();
  }
  function renderBracer() {
    if(window.FrameWorkDesktop && !snapshot){statusBanner('off','Waiting for Frame settings','The Bracer controls will appear when the Frame responds.');return;}
    selectInitialBracer(panelControls(false));
    const host = panelControls();
    if (!host?.wristSettings || typeof host.wrist !== 'function' || host.wristSettings.on === false) dropBracerStage();
    if (!host?.wristSettings || typeof host.wrist !== 'function') {
      if(bracerSelection==='secondary'){group('',bracerArms);block(node('p','This Bracer needs the updated Frame runtime.','fw-muted'));return;}
      statusBanner('off', 'The Bracer needs the native panel', 'Install FrameWork 1.0.22 or newer on the Frame, with its native panel.');
      return;
    }
    const wrist = host.wristSettings, live = bracerLive();
    const hand = wrist.hand === 'right' ? 'right' : 'left';
    // Mirrored, the preview follows what the Bracer in the headset does.
    const liveKey = live ? `${live.open}|${live.module}` : '';
    if(wrist.frameworkButton===false)bracerOpen=true;
    if (bracerMirror && live && liveKey !== bracerLiveKey) {
      bracerOpen = live.open || !!live.module;
      if ((live.module || '') !== bracerModule) {
        bracerModule = live.module || '';
        bracerSync();
      }
    }
    bracerLiveKey = liveKey;
    if(!desktopControls){
    if (wrist.on === false) statusBanner('off', `The ${hand === 'right' ? 'Right' : 'Left'} Bracer is off`, 'Turn it on under Enable Bracers.');
    else if (!live) statusBanner('off', 'SteamVR is not running on the Frame', 'The preview and settings work now; the headset follows once SteamVR runs.');
    else if (!live.tracked) statusBanner('warn', `The ${hand} controller is not tracked`, 'Turn it on, or bring it into view.');
    else statusBanner('good', live.shown ? 'Showing on your wrist now' : `On your ${hand} wrist`,
      live.module ? `${bracerName(live.module)} is open` + (live.panel ? ' on its panel.' : '; turn your wrist toward you to see it.') :
        live.open ? 'Its arm buttons are out.' : 'Turn your wrist toward you to see it.');
    }
    if (wrist.on !== false && window.FrameWorkDesktop && !desktopControls) {
      // The preview stays where it is in the page (see bracerContent): what came before it goes above it.
      if (!bracerStage || bracerStage.parentNode !== content) { renderCuffStage(wrist, host); content.appendChild(bracerStage); }
      else {
        for (const child of Array.from(content.children)) if (child !== bracerStage) content.insertBefore(child, bracerStage);
        renderCuffStage(wrist, host);
      }
    }
    if (!desktopPreview) wristSettings(host);
  }

  // Moving between pages, and taking in the service's state (receiveState): a switched-off module's
  // page left, live readings updated in place, and the panel shown or hidden (toggleMenu/hide).
  function leavePage() { if (page === 'devices') stopDeviceScan(); themeDraft = null;
    bracerEntry = true;
    themeModalOpen = false; themeColorKey = ''; themeDeleteConfirm = ''; movieDropdownOpen = false; splashPreview = false; splashOpen = ''; splashRemoveConfirm = false;
    moviePreviewId = ''; movieRemoveConfirm = ''; forgetConfirm = null; stopGameConfirm = '';
    controlsOpen = ''; controlsConfirm = ''; controlsNotice = '';
    if (page === 'cooling') { stopCoolingEdit(); coolingDraft = null; coolingPickerOpen = false; } }
  async function tweakAction(act, arg) {
    const reply = await call(act, arg);
    if (!reply.ok) { setError(reply.error || 'Action failed'); return; }
    error = ''; tweaksStatus = reply.value; render();
  }
  function folders() { return dock().folders || []; }
  // The folder that holds Transfer, Logs, Boot_Videos, Splash_Images and Screenshots on the Frame.
  function contentRoot() {
    const conf = snapshot?.config?.modules?.customization || {};
    const from = (path, tail) => typeof path === 'string' && path.endsWith('/' + tail) ? path.slice(0, -tail.length - 1) : '';
    return from(conf.logs_folder, 'Logs') || from(conf.movie_folder, 'Boot_Videos') ||
      from(conf.splash_folder, 'Splash_Images') || from(conf.transfer_folder, 'Transfer') || '~/Documents/FrameWork';
  }
  function members(location) {
    return location === PANEL ? (dock().root_members || []) :
      (folders().find(f => f.id === location)?.members || []);
  }
  // The state without what changes while FrameWork is simply in use: a recording's seconds and its
  // copy's progress, where the eyes are, and the Bracers' tracking (outside the Bracer view, the one
  // page that draws it). Counted as changes, they rebuilt the open page every second or so while
  // recording or wearing the headset, swapping out what the pointer was over: the stutter. The
  // recording clock, copy progress and Look line are kept up to date in place (liveLines).
  function stateShape(state) {
    const capture = state.capture && {...state.capture, seconds:0,
      copy:state.capture.copy && {...state.capture.copy, progress:0}};
    const visor = state.visor && {...state.visor, gaze:''};
    const live = state.panel_state;
    const panelState = live && page !== 'bracer' ? {...live, bracer:null, bracerSecondary:null} : live;
    return {...state, capture, visor, panel_state:panelState, strip_serial:0};  // the bar rereads itself (receiveState)
  }
  function liveLines() {
    const copy = captureState().copy || {};
    if (captureCopyElement?.isConnected && copy.sending)
      captureCopyElement.textContent = `Copying ${copy.sending} to the PC… ${Math.round((copy.progress || 0) * 100)}%`;
    if (visorGazeElement?.isConnected) {
      const gaze = visorGazeElement.dataset.fwLooks === 'true' ? (snapshot?.visor?.gaze || 'waiting') : 'off';
      visorGazeElement.textContent = VISOR_GAZE[gaze] || '';
      visorGazeElement.className = gaze === 'unavailable' ? 'fw-error' : 'fw-muted';
    }
  }
  function receiveState(state, force = false) {
    if (!state?.config?.modules?.dock_folders) return;
    // The same state again (a refresh, or a push for something this page does not show)
    // leaves the panel as it is.
    const native = window.frameworkPanel;
    const changed = replyChanged('state', [stateShape(state), native && [native.attached, native.stripDetached, native.stripDock,
      native.stripSized, native.zoomLevel]]) || force;
    // A controller or Bracer button changed something the bar shows: reread it now.
    const stripMoved = snapshot && state.strip_serial !== snapshot.strip_serial;
    snapshot = state;
    if (stripMoved) refreshStrip(true);
    if (!changed) liveLines();
    const controls = state.config.modules.controls;
    if (desktopControls && controlsStatus && controls?.screenshots && controls.osc) {
      controlsStatus = {...controlsStatus, settings:{...controlsStatus.settings, ...controls}, error:null};
    }
    if (changed) try { bracerChild()?.FrameWorkUI.receiveState(state); } catch (_) {}
    // The PC app's Modules tab keeps a switched-off module's page: its switch is there (pcModuleSwitch).
    if (!appsEnabled() && APP_PAGES.includes(page) && page !== 'home') page = desktopControls ? 'home' : firstPage();
    // In the headset a module switched off leaves for the first one on (Customization's page stays
    // as the Keyboard's while FrameWork's keyboard is on).
    if (!desktopControls && page !== 'customization' && PANEL_MODULE_INFO[page]?.enabled() === false) page = firstPage();
    if (addDestination !== PANEL && !folders().some(f => f.id === addDestination)) addDestination = PANEL;
    if (folderEditId && !folders().some(f => f.id === folderEditId)) {
      folderEditId = ''; folderEditName = '';
    }
    if (removeFolderId && !folders().some(f => f.id === removeFolderId)) removeFolderId = '';
    if (visible) {
      if (changed && !deferForTyping()) render();
      if (page === 'cooling' && !coolingStatus) refreshCooling();
      if (page === 'diagnostics' && !diagnosticsStatus) refreshDiagnostics();
      if (page === 'capture' && !controlsStatus) refreshControls();
      if (page === 'devices' && !devicesStatus) refreshDevices();
      if (page === 'controls' && !controlsStatus) refreshControls();
      if (page === 'playspaces' && !playspacesStatus) refreshPlayspaces(true);
      if (keyboardShown() && !controlsStatus) refreshControls();
      if (page === 'screens' && !screensStatus) refreshScreens();
      if (page === 'customization' && ((startupShown() && !customizationStatus) ||
          (pageTabs.customization === 'room' && !appearance))) refreshCustomization();
    } else {
      // Hidden, the theme's colours are still kept current: the Bracer button and the arm's
      // buttons take theirs from this page.
      applyTheme();
    }
  }
  // On the PC, a state pushed from the headset must not rebuild the form under a field being
  // typed in: it is applied when the field loses focus. Only a field typed in: a slider or switch
  // keeps the focus after it is used, and its own change must show at once.
  let typingDeferred = false;
  const TYPED = new Set(['text', 'search', 'number', 'password', 'email', 'url', 'tel']);
  function deferForTyping() {
    const active = document.activeElement;
    if (!window.FrameWorkDesktop || !active || active.tagName !== 'INPUT' || !panel.contains?.(active)) return false;
    if (!TYPED.has(String(active.type || 'text').toLowerCase())) return false;
    if (!typingDeferred) {
      typingDeferred = true;
      active.addEventListener('blur', () => { typingDeferred = false; if (visible && !stopped) setTimeout(render, 0); }, {once:true});
    }
    return true;
  }
  function toggleMenu() {
    if (visible) { hide(); return false; }
    // In the headset, the rail alone: the panel slides out once a module is chosen.
    if (railFirst) { if (panelSlide) stopSlide(); moduleClosed = true; }
    visible = true; page = snapshot ? firstPage() : 'home'; error = ''; render();
    if (!moduleClosed) PANEL_MODULE_INFO[page]?.refresh?.();
    refreshStrip(true);
    call('get_state').then(r => { if (r.ok) receiveState(r.value);
      else setError(r.error || 'Could not refresh panel'); });
    call('menu_state', {open:true});
    return true;
  }
  function hide() {
    onPointerCancel();
    bracerEntry = true;
    visible = false; layoutUnlocked = false; playspacesUnlocked = false; selected = null; edit = null; folderEditId = ''; folderEditName = '';
    removeFolderId = ''; exitConfirm = false; wristResetConfirm = false; repairConfirm = false; backupConfirm = false; backupNote = '';
    themeDraft = null; themeDeleteConfirm = '';
    themeModalOpen = false; themeColorKey = ''; movieDropdownOpen = false; moviePreviewId = ''; splashPreview = false; splashOpen = ''; splashRemoveConfirm = false;
    movieRemoveConfirm = ''; renderHeld = false; renderPending = false;
    stopDeviceScan(); forgetConfirm = null;
    render(); call('menu_state', {open:false});
  }
  // A headset menu closes when its page is hidden. The PC window's pages do not: Chromium reports
  // them hidden while the window is minimized or the screen sleeps, nothing showed them again, and
  // Frame Controls and the VR Preview stayed blank. The window says when they show (desktopVisibility).
  function onVisibilityChange() {
    if (!window.frameworkPanel && !window.FrameWorkDesktop && document.visibilityState === 'hidden' && visible) hide();
  }

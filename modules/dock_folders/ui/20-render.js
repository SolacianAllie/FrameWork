  // render(): the rail, the open page's header and the page itself, redrawn after every change. The
  // PC App's Modules tab adds each module's switch (pcModuleSwitch).
  function layoutLockButton() {
    const lock = iconAction(layoutUnlocked ? 'unlock' : 'lock', layoutUnlocked ? 'Lock layout' : 'Unlock layout', () => {
      layoutUnlocked = !layoutUnlocked; selected = null; render();
    }, 'fw-state' + (layoutUnlocked ? '' : ' fw-on'));
    lock.setAttribute('aria-pressed', String(!layoutUnlocked));
    return lock;
  }

  // The PC app's Modules tab: each module's page starts with its own switch (in the headset they are in
  // Settings → Systems → Panel → Buttons). Capture has its two parts' switches instead, and Monitors is
  // a system (Systems → Monitors). Returns whether the page goes on.
  function pcModuleSwitch() {
    const entry = desktopControls && page !== 'capture' && page !== 'screens' && PANEL_MODULE_INFO[page];
    if (!entry) return true;
    const {module:id, label} = entry, on = entry.enabled();
    if (page === 'cooling' && on) {
      const summary = coolingStatus && !coolingStatus.error ? coolingSummary(coolingStatus).message : '';
      coolingDetailElement = node('span', summary, 'fw-set-hint');
    }
    const hint = page === 'cooling' ? (on ? coolingDetailElement : 'Steam Defaults Active') :
      page === 'controls' && on ? controlsHeadPointerHint() : '';
    leadGroup(label, () => switchSetting(label, on, value => request('set_module_enabled', {module_id:id, enabled:value}),
      {aria:`Enable ${label} module`, indicator:true, hint}));
    return on;
  }

  // The header's title on pages that are not a module's own (PANEL_MODULE_INFO names those).
  const PAGE_TITLES = {manage:'Settings', accessibility:'Accessibility', bracer:'Bracers', visor:'Visor', add:'Add',
    edit:'Customize app', folder_edit:'Folder settings'};
  function render() {
    if (renderHeld && visible) { renderPending = true; return; }
    reportEditLock();
    applyTheme();
    applyIconSize();
    if (previewVideo && (!visible || page !== 'customization' || previewVideo.id !== moviePreviewId)) {
      previewVideo.video.pause?.(); previewVideo.video.removeAttribute?.('src'); previewVideo.video.load?.();
      previewVideo = null;
    }
    panel.style.display = visible ? 'flex' : 'none';
    if (!visible) return;
    const scroll = renderedPage === page ? content?.scrollTop || 0 : 0;
    const pickerScroll = pickerListElement?.scrollTop || 0;
    syncBracerPoll();
    // The Visor's own Panel stands alone: the Command Bar is the Visor's own module there.
    const withStrip = stripShown();
    const looseStrip = withStrip && !!window.frameworkPanel?.stripDetached;
    const panelClass = (withStrip ? 'fw-with-strip' : '') + (looseStrip ? ' fw-strip-detached' : '') +
      (looseStrip && barElsewhere() ? ' fw-bar-elsewhere' : '') +
      ((visorPanelView ? visorPanelSide : snapshot?.config?.modules?.dock_folders?.nav_side) === 'left' ? ' fw-nav-left' : '') +
      (page === 'bracer' ? ' fw-bracer-view' : page === 'visor' ? ' fw-visor-view' : page === 'arrangement' ? ' fw-arrangement-view' : '');
    if (panel.className !== panelClass) panel.className = panelClass;
    // The bar and the body stay in place across renders (only what changed in them is redrawn);
    // dialogs and the rest go.
    const keptStrip = withStrip && stripElement?.parentNode === panel ? stripElement : null;
    const keptBody = bodyElement?.parentNode === panel ? bodyElement : null;
    for (const child of Array.from(panel.children)) if (child !== keptStrip && child !== keptBody) child.remove();
    stripElement = !withStrip ? null : keptStrip ? patchStrip(keptStrip, renderStrip()) : renderStrip();
    if (visorBarView) {
      // The Visor's Command Bar: the bar alone, no rail or module.
      if (stripElement && stripElement.parentNode !== panel) panel.appendChild(stripElement);
      window.frameworkPanel?.dirty?.();
      return;
    }
    const body = keptBody || node('div', null, 'fw-body');
    const bodyClass = 'fw-body' + (moduleClosed ? ' fw-module-closed' : '') + (panelSlide?.body === body ? ' fw-sliding' : '');
    if (body.className !== bodyClass) body.className = bodyClass;
    if (stripElement && stripElement.parentNode !== panel) panel.insertBefore(stripElement, keptBody);
    if (!keptBody) panel.appendChild(body);
    coolingLiveElement = null; coolingDetailElement = null; coolingGraphElement = null; diagnosticsElement = null; pickerListElement = null;
    const keptRail = railElement?.parentNode === body ? railElement : null;
    // The Bracer view keeps its content box and the preview in it (see bracerStage).
    const keptContent = page === 'bracer' && bracerContent?.parentNode === body ? bracerContent : null;
    if (page !== 'bracer' || (bracerContent && !keptContent)) {
      bracerContent = null; bracerStage = null; bracerWindow = null; bracerFrame = null; bracerScreen = null;
      bracerArm = new Map();
    }
    for (const child of Array.from(body.children)) if (child !== keptRail && child !== keptContent) child.remove();
    if (keptContent) {
      content = keptContent;
      for (const child of Array.from(content.children)) if (child !== bracerStage) child.remove();
    } else {
      content = node('div', null, 'fw-content');
      if (keptRail) body.insertBefore(content, keptRail); else body.appendChild(content);
    }
    if (page === 'bracer') bracerContent = content;
    renderedPage = page;
    const rail = node('nav', null, 'fw-rail');
    rail.setAttribute('aria-label', 'FrameWork sections');
    // A tab per module that is on. Customization's stays as the Keyboard's while FrameWork's keyboard is
    // on without it; Capture's shows a recording.
    const customizationOn = customizationEnabled(), recording = captureState().recording;
    const moduleTabs = {};
    for (const id of PANEL_MODULES) {
      const keyboard = id === 'customization' && !customizationOn;
      if (!(PANEL_MODULE_INFO[id].enabled() || (keyboard && keyboardSettings().takeover))) continue;
      const active = id === 'home' ? APP_PAGES.includes(page) : page === id, live = id === 'capture' && recording;
      const tab = iconAction(keyboard ? 'keyboard_settings' : 'module:' + id,
        keyboard ? 'Keyboard' : live ? 'Capture: recording' : PANEL_MODULE_INFO[id].label, () => {
          if (collapseIfOpen(active)) return;
          if (id === 'home') { appPickerOpen = false; locationOpen = false; }
          openPage(id);
        }, 'fw-rail-tab' + (active ? ' fw-active' : '') + (live ? ' fw-recording' : ''), 'tab');
      tab.setAttribute('aria-current', active ? 'page' : 'false');
      moduleTabs[id] = tab;
    }
    // Dock beside the active window: a toggle above Settings (it was on the Command Bar).
    const native = window.frameworkPanel;
    const canDock = !!native || !!snapshot?.panel_attachment;
    const dockAvailable = !!native || !!snapshot?.panel_attachment?.available;
    const attached = native ? !!native.attached : !!snapshot?.panel_attachment?.attached;
    const dockTab = canDock ? iconAction('dock_panel', !dockAvailable ?
      'Dock is unavailable while the dashboard fallback is in use' : attached ?
      'Detach from the active window' : 'Dock beside the active window', async () => {
        if (native) native.attach(!attached);
        else await request('set_panel_attachment', {attached:!attached});
      }, 'fw-rail-tab fw-rail-dock' + (attached ? ' fw-on' : '')) : null;
    if (dockTab) { dockTab.disabled = !dockAvailable; dockTab.setAttribute('aria-pressed', String(attached)); }
    // The PC Desktop's capture fix is in Settings → General (it was in Tweaks).
    const settingsTab = iconAction('module:manage', pcStuck() ? 'FrameWork settings: PC Desktop needs attention' : 'FrameWork settings', () => {
      if (collapseIfOpen(page === 'manage')) return;
      leavePage(); page = 'manage'; setModuleClosed(false); error = ''; exitConfirm = false; wristResetConfirm = false; render();refreshTweaks();
    }, 'fw-rail-tab' + (page === 'manage' ? ' fw-active' : '') + (pcStuck() ? ' fw-attention' : ''), 'tab');
    settingsTab.setAttribute('aria-current', page === 'manage' ? 'page' : 'false');
    for (const [id, button] of Object.entries(moduleTabs)) bindPanelModule(button, id);
    const enabledTabs = panelModuleOrder().map(id => moduleTabs[id]).filter(Boolean);
    append(rail, ...enabledTabs, node('div', null, enabledTabs.length ? 'fw-rail-break fw-rail-bottom' : 'fw-rail-bottom'),
      ...(dockTab ? [dockTab] : []), settingsTab);
    // Collapsed, no module is open: no tab shows as the open one.
    if (moduleClosed) for (const tab of rail.children) if (tab.classList?.contains('fw-active')) {
      tab.classList.remove('fw-active'); tab.setAttribute('aria-current', 'false');
    }
    if (keptRail) morphChildren(keptRail, Array.from(rail.children)); else body.appendChild(rail);
    bodyElement = body; railElement = keptRail || rail; looseStripNow = looseStrip;
    watchBar();
    reportLayout(body, looseStrip);
    // Opened from the rail alone: the module slides out of it.
    const opened = renderedClosed === true && !moduleClosed;
    renderedClosed = moduleClosed;
    if (opened) slidePanel(true);
    if (moduleClosed) {
      body.classList.add('fw-module-closed');
      content.style.display = 'none';
      return;
    }
    const header = node('div', null, 'fw-head');
    const title = node('span', page === 'customization' && !customizationOn ? 'Keyboard' :
      PANEL_MODULE_INFO[page]?.label || PAGE_TITLES[page] || '', 'fw-head-title');
    diagnosticsTimeElement = page === 'diagnostics' ? node('span', '', 'fw-head-time') : null;
    if (diagnosticsTimeElement) header.classList.add('fw-diagnostics-head');
    const appPage = APP_PAGES.includes(page);
    const back = appPage && page !== 'home' ? iconAction('back', 'Back to Apps', () => { page = 'home'; render(); }, '', 'tab') : null;
    const add = iconAction('add', 'Add app or folder', () => { page = 'add'; addMode = 'app'; addChoice = ''; addName = ''; addIcon = null; resetIconPicker(); error = ''; appPickerOpen = false; locationOpen = false; render(); }, 'fw-tab' + (page === 'add' ? ' fw-active' : ''), 'tab');
    const close = iconAction('close', 'Close ' + title.textContent + ' module', () => {
      leavePage();
      slidePanel(false, () => { setModuleClosed(true); render(); });
    }, '', 'close');
    append(header, ...(back ? [back] : []), title, ...(diagnosticsTimeElement ? [diagnosticsTimeElement] : []),
      // The PC app's Systems → Panel has one lock for the module order, in its VR Preview's header
      // (toggleEditLock); its Modules → Apps, with no preview, has the page's own.
      ...(appPage ? [...(window.FrameWorkDesktop && !desktopControls ? [] : [layoutLockButton()]), add] : []), ...(page === 'bracer' || page === 'visor' || desktopControls ? [] : [close]));
    const pane = systemsPane(), desktopApps = pane && desktopControls && page === 'home';
    if (!pane) {
      content.appendChild(header);
      updateDiagnosticsTime();
      const hint = page === 'controls' ? controlsHeadPointerHint() : '';
      if (hint) content.appendChild(node('p', hint, 'fw-muted'));
      content.appendChild(node('div', null, 'fw-home-divider'));
    }
    // The PC's own displays: shown with the Frame away too.
    if (page === 'arrangement') { renderArrangement(); return; }
    if (snapshot?.bar_defaults) {
      content.appendChild(node('p', 'Connect the Frame to read its settings. You can set up the Command Bar and theme now.', 'fw-muted'));
      if (desktopPanelSetup !== 'bar' && page !== 'customization') return;
    } else if (frameOffline) content.appendChild(node('p', 'Showing the Frame’s last known settings. Offline edits sync when it reconnects.', 'fw-error fw-offline'));
    if (error) content.appendChild(node('p', error, 'fw-error'));
    if (!snapshot) { content.appendChild(node('p', 'Connecting to FrameWork…')); return; }
    // Keyboard controls also work with Customization switched off.
    const moduleOn = pcModuleSwitch();
    if (desktopApps) {
      title.remove();
      header.classList.add('fw-head-tools');
      content.appendChild(header);
    }
    if (!moduleOn) { if (page === 'customization') renderKeyboardControls(); }
    else if (page === 'manage') renderSettings();
    else if (page === 'cooling') renderCooling();
    else if (page === 'diagnostics') renderDiagnostics();
    else if (page === 'devices') renderDevices();
    else if (page === 'controls') renderControls();
    else if (page === 'accessibility') renderAccessibility();
    else if (page === 'screens') renderScreens();
    else if (page === 'customization') renderCustomization();
    else if (page === 'capture') renderCapture();
    else if (page === 'playspaces') renderPlayspaces();
    else if (page === 'bracer') renderBracer();
    else if (page === 'visor') renderVisorMap();
    else if (page === 'add') renderAdd();
    else if (page === 'edit') renderEdit();
    else if (page === 'folder_edit') renderFolderEdit();
    else renderHome();
    if (page === 'customization' && customizationEnabled() && themeModalOpen) renderThemeModal();
    if (page === 'customization' && moviePreviewId) {
      const movie = customizationStatus?.movies?.find(item => item.id === moviePreviewId);
      if (movie) renderMoviePreview(movie);
    }
    if (removeFolderId) {
      const folder = folders().find(f => f.id === removeFolderId);
      if (folder) {
        const backdrop = node('div', null, 'fw-confirm-backdrop');
        const confirm = node('div', null, 'fw-confirm');
        confirm.setAttribute('role', 'alertdialog');
        confirm.setAttribute('aria-label', 'Remove folder ' + folder.name + '?');
        append(confirm, node('p', 'Remove ' + folder.name + ' and its ' + folder.members.length +
          ' app' + (folder.members.length === 1 ? '' : 's') + ' from FrameWork? Original icons will be restored.'),
          line(action('Cancel', () => { removeFolderId = ''; render(); }),
            action('Remove Folder', async () => {
              const id = removeFolderId;
              const result = await request('delete_folder', {folder_id:id});
              if (result) { removeFolderId = ''; folderEditId = ''; page = 'home'; render(); }
            }, 'fw-danger')));
        showDialog(append(backdrop, confirm));
      }
    }
    content.scrollTop = scroll;
    if (pickerListElement) pickerListElement.scrollTop = pickerScroll;
  }
  function dispose() {
    if (stopped) return;
    clearTimeout(screensRemoveTimer);
    stopped = true; keyboardChannel?.close(); clearTimeout(frameUpdatesPoll); clearInterval(watchdog); clearInterval(coolingPoll); clearInterval(diagnosticsPoll); clearInterval(tweaksPoll); clearInterval(devicesPoll); clearInterval(playspacesPoll); clearInterval(recordingClock); clearInterval(controlsPoll); clearInterval(screensPoll); clearInterval(desktopPoll); clearInterval(stripPoll);
    onPointerCancel(); markDrop(null);
    callbacks.forEach(cb => cb({ok:false,error:'unloaded'})); callbacks.clear();
    for (const change of switchChanges.values()) clearTimeout(change.timer);
    switchChanges.clear();
    document.removeEventListener?.('visibilitychange', onVisibilityChange);
    document.removeEventListener?.('pointermove', onPointerMove);
    document.removeEventListener?.('pointerup', onPointerUp);
    document.removeEventListener?.('pointercancel', onPointerCancel);
    window.removeEventListener?.('fw-panel-state', onPanelState);
    window.removeEventListener?.('resize', relayout);
    barObserver?.disconnect();
    if (panel.isConnected) panel.remove(); if (style.isConnected) style.remove();
    if (window.FrameWorkUI === api) delete window.FrameWorkUI;
  }
  document.addEventListener?.('visibilitychange', onVisibilityChange);
  document.addEventListener?.('pointermove', onPointerMove);
  document.addEventListener?.('pointerup', onPointerUp);
  document.addEventListener?.('pointercancel', onPointerCancel);

  function layoutLockButton() {
    const lock = iconAction(layoutUnlocked ? 'unlock' : 'lock', layoutUnlocked ? 'Lock layout' : 'Unlock layout', () => {
      layoutUnlocked = !layoutUnlocked; selected = null; render();
    }, 'fw-state' + (layoutUnlocked ? '' : ' fw-on'));
    lock.setAttribute('aria-pressed', String(!layoutUnlocked));
    return lock;
  }

  // The PC app's Modules tab: each module's page starts with its own switch (in the headset they are in
  // Settings → Systems → Panel → Buttons). Capture has its two parts' switches instead. Returns
  // whether the page goes on.
  const PC_MODULE_SWITCHES = {home:['dock_folders', 'Apps', appsEnabled], cooling:['cooling', 'Cooling', coolingEnabled],
    diagnostics:['diagnostics', 'Diagnostics', diagnosticsEnabled], devices:['devices', 'Devices', devicesEnabled],
    controls:['controls', 'Controls', controlsEnabled], customization:['customization', 'Customization', customizationEnabled]};
  function pcModuleSwitch() {
    const entry = desktopControls && PC_MODULE_SWITCHES[page];
    if (!entry) return true;
    const [id, label, enabled] = entry, on = enabled();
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
    panel.classList.toggle('fw-bracer-compact', !!wristView && page === 'tweaks');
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
    const appsTab = appsEnabled() ? iconAction('module:home', 'Apps', () => {
      if (collapseIfOpen(['home','add','edit','folder_edit'].includes(page))) return;
      leavePage(); page = 'home'; setModuleClosed(false); error = ''; appPickerOpen = false; locationOpen = false; render();
    }, 'fw-rail-tab' + (['home','add','edit','folder_edit'].includes(page) ? ' fw-active' : ''), 'tab') : null;
    appsTab?.setAttribute('aria-current', ['home','add','edit','folder_edit'].includes(page) ? 'page' : 'false');
    const coolingTab = coolingEnabled() ? iconAction('module:cooling', 'Cooling', () => {
      if (collapseIfOpen(page === 'cooling')) return;
      leavePage(); page = 'cooling'; setModuleClosed(false); error = ''; render(); refreshCooling();
    }, 'fw-rail-tab' + (page === 'cooling' ? ' fw-active' : ''), 'tab') : null;
    coolingTab?.setAttribute('aria-current', page === 'cooling' ? 'page' : 'false');
    const diagnosticsTab = diagnosticsEnabled() ? iconAction('module:diagnostics', 'Diagnostics', () => {
      if (collapseIfOpen(page === 'diagnostics')) return;
      leavePage(); page = 'diagnostics'; setModuleClosed(false); error = ''; render(); refreshDiagnostics();
    }, 'fw-rail-tab' + (page === 'diagnostics' ? ' fw-active' : ''), 'tab') : null;
    diagnosticsTab?.setAttribute('aria-current', page === 'diagnostics' ? 'page' : 'false');
    const devicesTab = devicesEnabled() ? iconAction('module:devices', 'Devices', () => {
      if (collapseIfOpen(page === 'devices')) return;
      leavePage(); page = 'devices'; setModuleClosed(false); error = ''; render(); refreshDevices();
    }, 'fw-rail-tab' + (page === 'devices' ? ' fw-active' : ''), 'tab') : null;
    devicesTab?.setAttribute('aria-current', page === 'devices' ? 'page' : 'false');
    const controlsTab = controlsEnabled() ? iconAction('module:controls', 'Controls', () => {
      if (collapseIfOpen(page === 'controls')) return;
      leavePage(); page = 'controls'; setModuleClosed(false); error = ''; render(); refreshControls();
    }, 'fw-rail-tab' + (page === 'controls' ? ' fw-active' : ''), 'tab') : null;
    controlsTab?.setAttribute('aria-current', page === 'controls' ? 'page' : 'false');
    const screensTab=screensEnabled()?iconAction('module:screens','Monitors',()=>{
      if(collapseIfOpen(page==='screens'))return;
      openPage('screens');
    },'fw-rail-tab'+(page==='screens'?' fw-active':''),'tab'):null;
    screensTab?.setAttribute('aria-current',page==='screens'?'page':'false');
    const customizationOn = customizationEnabled();
    const customizationTab = customizationOn || keyboardSettings().takeover ?
      iconAction(customizationOn ? 'module:customization' : 'keyboard', customizationOn ? 'Customization' : 'Keyboard', () => {
      if (collapseIfOpen(page === 'customization')) return;
      leavePage(); page = 'customization'; setModuleClosed(false); error = ''; render(); refreshCustomization();
    }, 'fw-rail-tab' + (page === 'customization' ? ' fw-active' : ''), 'tab') : null;
    customizationTab?.setAttribute('aria-current', page === 'customization' ? 'page' : 'false');
    const captureTab = captureEnabled() ? iconAction('module:capture', captureState().recording ? 'Capture: recording' : 'Capture', () => {
      if (collapseIfOpen(page === 'capture')) return;
      openPage('capture');
    }, 'fw-rail-tab' + (page === 'capture' ? ' fw-active' : '') + (captureState().recording ? ' fw-recording' : ''), 'tab') : null;
    captureTab?.setAttribute('aria-current', page === 'capture' ? 'page' : 'false');
    // Dock beside the active window: a toggle above Settings (it was on the Command Bar).
    const native = window.frameworkPanel;
    const canDock = !!native || !!snapshot?.panel_attachment;
    const dockAvailable = !!native || !!snapshot?.panel_attachment?.available;
    const attached = native ? !!native.attached : !!snapshot?.panel_attachment?.attached;
    const dockTab = canDock ? iconAction('attach', !dockAvailable ?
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
    const moduleTabs={home:appsTab,cooling:coolingTab,diagnostics:diagnosticsTab,devices:devicesTab,
      controls:controlsTab,screens:screensTab,customization:customizationTab,capture:captureTab};
    for(const [id,button] of Object.entries(moduleTabs))bindPanelModule(button,id);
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
    const title = node('span', page === 'home' ? 'Apps' : page === 'manage' ? 'Settings' : page === 'cooling' ? 'Cooling' :
      page === 'diagnostics' ? 'Diagnostics' : page === 'devices' ? 'Devices' :
      page === 'accessibility' ? 'Accessibility' : page === 'controls' ? 'Controls' : page === 'screens' ? 'Monitors' : page === 'customization' ? (customizationEnabled() ? 'Customization' : 'Keyboard') : page === 'capture' ? 'Capture' : page === 'tweaks' ? (wristPageMode === 'audio' ? 'Audio' : 'Display Brightness') : page === 'bracer' ? 'Bracers' : page === 'visor' ? 'Visor' :
      page === 'add' ? 'Add' : page === 'edit' ? 'Customize app' :
        page === 'folder_edit' ? 'Folder settings' : '', 'fw-head-title');
    diagnosticsTimeElement = page === 'diagnostics' ? node('span', '', 'fw-head-time') : null;
    if (diagnosticsTimeElement) header.classList.add('fw-diagnostics-head');
    const appPage = ['home','add','edit','folder_edit'].includes(page);
    const back = appPage && page !== 'home' ? iconAction('back', 'Back to Apps', () => { page = 'home'; render(); }, '', 'tab') : null;
    const add = iconAction('plus', 'Add app or folder', () => { page = 'add'; addMode = 'app'; addChoice = ''; addName = ''; addIcon = null; resetIconPicker(); error = ''; appPickerOpen = false; locationOpen = false; render(); }, 'fw-tab' + (page === 'add' ? ' fw-active' : ''), 'tab');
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
    else if (page === 'tweaks') renderWristControls();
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
    stopped = true; clearTimeout(frameUpdatesPoll); clearInterval(watchdog); clearInterval(coolingPoll); clearInterval(diagnosticsPoll); clearInterval(tweaksPoll); clearInterval(devicesPoll); clearInterval(recordingClock); clearInterval(controlsPoll); clearInterval(screensPoll); clearInterval(desktopPoll); clearInterval(stripPoll);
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

  function startupShown() { return visible && page === 'customization' && customizationEnabled() && pageTabs.customization === 'startup'; }
  function keyboardShown() {
    return visible && page === 'customization' && (!customizationEnabled() || pageTabs.customization === 'keyboard');
  }
  async function refreshCustomization() {
    if (keyboardShown()) { refreshControls(); return; }
    if (!visible || page !== 'customization' || !customizationEnabled()) return;
    if (pageTabs.customization === 'room') refreshAppearance();
    if (!startupShown() || customizationLoading) return;
    refreshSplash();
    customizationLoading = true;
    const previous = customizationStatus, choice = movieChoice;
    const reply = await call('customization_status');
    customizationLoading = false;
    if (!startupShown() || customizationStatus !== previous) return;
    customizationStatus = reply.ok ? reply.value : {error:reply.error || 'Customization unavailable'};
    if (reply.ok && movieChoice === choice) {
      const selection = customizationStatus.selection || {};
      movieChoice = customizationStatus.movies?.find(m => selection.id !== '0' ? m.item_id === selection.id :
        m.source !== 'Owned' && m.steam_url === selection.path)?.id || 'default';
    }
    renderSoon();
  }
  function coolingConfig() { return snapshot?.config?.modules?.cooling || {profile:'stock'}; }
  // The fan has 69 steps (30-98) for 31-100%: rounded up, every percentage shows but 51% (75% and
  // 80% among them), as framework/cooling.py fan_percent.
  function fanPercent(pwm, maximum = 98) { return Math.ceil(pwm * 100 / maximum - 1e-9) + '%'; }
  async function refreshCooling() {
    if (coolingLoading || !visible || page !== 'cooling' || !coolingEnabled()) return;
    coolingLoading = true;
    const reply = await call('cooling_status');
    coolingLoading = false;
    if (!visible || page !== 'cooling') return;
    coolingStatus = reply.ok ? reply.value : {error:reply.error || 'Readings unavailable'};
    if (!replyChanged('cooling', coolingStatus) && (coolingLiveElement?.isConnected || coolingStatus.error)) return;
    if (coolingLiveElement && !coolingStatus.error) {
      if (coolingDetailElement) coolingDetailElement.textContent = coolingSummary(coolingStatus).message;
      coolingLiveElement.replaceChildren(...coolingLive(coolingStatus));
    } else renderSoon();
  }
  async function refreshDiagnostics() {
    if (diagnosticsLoading || !visible || page !== 'diagnostics' || !diagnosticsEnabled()) return;
    diagnosticsLoading = true;
    const reply = await call('diagnostics_status');
    diagnosticsLoading = false;
    if (!visible || page !== 'diagnostics') return;
    diagnosticsStatus = reply.ok ? reply.value : {error:reply.error || 'Readings unavailable'};
    updateDiagnosticsTime();
    if (diagnosticsElement) updateDiagnosticCards();
    else render();
  }
  function updateDiagnosticsTime() {
    if (diagnosticsTimeElement) diagnosticsTimeElement.textContent = diagnosticsStatus?.sampled_at ?
      `Updated: ${new Date(diagnosticsStatus.sampled_at * 1000).toLocaleTimeString()}` : '';
  }
  function generalSettingsShown() {
    return visible && !moduleClosed && page === 'manage' && !desktopPanelSetup &&
      (desktopControls || (pageTabs.manage || 'general') === 'general');
  }
  async function refreshTweaks() {
    if (tweaksLoading || !generalSettingsShown()) return;
    tweaksLoading = true;
    let reply = await call('settings_status');
    if(!reply.ok && /unknown.*action/i.test(reply.error||''))reply=await call('tweaks_status');
    tweaksLoading = false;
    if (!generalSettingsShown()) return;
    tweaksStatus = reply.ok ? reply.value : {error:reply.error || 'Settings unavailable'};
    if (replyChanged('tweaks', tweaksStatus)) renderSoon();
  }
  // Whether this view draws the Command Bar (the Visor's own Panel and the PC's settings pane never do).
  function stripShown() {
    return !desktopControls && !visorPanelView && stripEnabled() && !!snapshot &&
      ((page !== 'bracer' && page !== 'visor' && page !== 'arrangement') || visorBarView);
  }
  // The bar's status is read only where something shows it: the bar, or the Visor map's clock and battery.
  function stripUsed() { return stripShown() || page === 'visor'; }
  async function refreshStrip(fresh = false) {
    if (stripLoading || !visible || !stripEnabled() || frameOffline || !stripUsed()) return;
    stripLoading = true;
    const reply = await call('strip_status', {fresh});
    stripLoading = false;
    if (!visible) return;
    if (reply.ok && (replyChanged('strip', reply.value) || (stripShown() && !stripElement?.isConnected))) { stripStatus = reply.value; updateStrip(); }
  }
  // Only the strip changes on its own refresh, so the page below keeps its scroll and edits.
  function updateStrip() {
    if (renderHeld && visible) { renderPending = true; return; }  // a slider is being dragged
    // Where no bar is drawn, a whole-page rebuild only for the Visor map, which shows its clock and
    // battery; anywhere else the status waits for the bar to be shown. (Rebuilding on every poll
    // replaced the page under the pointer every few seconds.)
    if (!stripElement?.isConnected || !visible) {
      if (!visible || stripShown() || (page === 'visor' && replyChanged('visorMapStrip',
        [stripStatus?.battery?.percent, stripStatus?.clock?.hour24, stripStatus?.clock?.zone]))) render();
      return;
    }
    patchStrip(stripElement, renderStrip());
    watchBar();
    if (bodyElement?.isConnected) reportLayout(bodyElement, looseStripNow);
  }
  // The bar showing takes a fresh build's state: unchanged buttons and tabs stay as drawn.
  function patchStrip(shown, fresh) {
    if (shown.className !== fresh.className) shown.className = fresh.className;
    for (const [name, value] of Object.entries(fresh.fwVars || {})) setVar(shown, name, value);
    shown.fwVars = fresh.fwVars;
    const moved = morphChildren(shown, Array.from(fresh.children));
    clockElement = moved.get(clockElement) || clockElement;
    speakerButton = moved.get(speakerButton) || speakerButton;
    return shown;
  }
  // A strip control uses the same validated action as its page, then rereads the strip and,
  // when that page is open, the page too.
  async function stripAction(name, act, arg) {
    stripBusy = name; updateStrip();
    const reply = await call(act, arg);
    if (!reply.ok) setError(reply.error || 'Action failed');
    stripBusy = '';
    if (reply.ok && act === 'strip_action' && reply.value) {
      stripStatus = reply.value;
      updateStrip();
    } else refreshStrip(true);
    if (page === 'devices') refreshDevices();
    if (page === 'manage') refreshTweaks();
    if (page === 'tweaks') refreshWristAudio();
  }
  function openPage(target, setup = false, opening = false) {
    // `tweaks` is the Bracer's Display Brightness page on the wrist. On the desk it still opens
    // Settings → General, where those settings moved.
    const wasWristPage = target === 'tweaks' && !opening && page === 'tweaks' && visible;
    if (target === 'tweaks' && !wristView) target = 'manage';
    if (!['home','cooling','diagnostics','devices','controls','screens','customization','capture','manage','accessibility','tweaks'].includes(target)) return;
    desktopPanelSetup = setup;
    if (target === 'tweaks' && !wasWristPage) { wristPageMode = null; wristBrightnessStatus = null; }
    leavePage(); page = target; setModuleClosed(false); error = ''; exitConfirm = false; wristResetConfirm = false; render();
    if (target === 'tweaks') {
      // A fresh opening asks the service which view the button chose; a re-show of the same
      // page polls for an Audio press while it is already open.
      if (!wasWristPage) startWristPageMode(); else pollWristPageMode();
      refreshWristAudio();
    } else {
      stopWristPageMode();
    }
    if (target === 'manage') refreshTweaks();
    // The PC app answers its own capture service (pc_monitors_*); the headset asks through the Frame.
    if (target === 'screens' && !desktopControls) refreshMonitorService();
    if (target === 'cooling') refreshCooling();
    if (target === 'diagnostics') refreshDiagnostics();
    if (target === 'devices') refreshDevices();
    if (target === 'controls') refreshControls();
    if (target === 'screens') refreshScreens();
    if (target === 'customization') refreshCustomization();
    if (target === 'capture') refreshControls();  // screenshots
  }

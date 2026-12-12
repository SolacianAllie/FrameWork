  // The page's state: the panel element, which page and tab are open, each module's last answer and
  // the polls that keep the open page current. Every part below reads and sets these.
  const style = document.createElement('style');
  style.dataset.framework = '1'; style.textContent = css;
  (document.head || document.documentElement).appendChild(style);
  const panel = document.createElement('div');
  panel.id = 'framework-main'; panel.dataset.framework = '1';
  panel.setAttribute('role', 'dialog'); panel.setAttribute('aria-label', 'FrameWork panel');
  (document.body || document.documentElement).appendChild(panel);
  const callbacks = new Map();
  let sequence = 0, glyphSequence = 0, snapshot = null, visible = false, moduleClosed = false, page = 'home';
  // Whether the panel is collapsed to its navigation rail. The puzzle piece always opens the rail
  // alone, and a module's tab slides the panel out of it. The PC app's VR Preview is the same
  // panel and does the same (showing it there is opening it); its settings pane has no rail.
  // The wrist's module panel (the helper's second copy of this page, `?view=wrist`) shows one
  // module at a time, without the rail or the Command Bar; closing the module retracts it.
  const wristView = !!window.frameworkPanel?.wristView;
  // The Visor's Command Bar (the helper's copy of this page at `?view=visorbar`): the bar alone.
  const visorBarView = !!window.frameworkPanel?.visorBarView;
  // The Visor's own Panel (`?view=visorpanel`): rail first, the rail on the side of the Visor's
  // button (visorPanelSide, set by the helper) rather than where Settings puts it.
  const visorPanelView = !!window.frameworkPanel?.visorPanelView;
  let visorPanelSide = 'right';
  const railFirst = !wristView && !visorBarView && window.FrameWorkDesktopRole !== 'controls';
  function setModuleClosed(closed) {
    // Opened again while it was sliding shut: it stays open.
    if (!closed && panelSlide && !panelSlide.opening) stopSlide();
    moduleClosed = closed;
    if (wristView && closed) window.frameworkPanel.wristClose?.();
  }
  // A second tap on the open module's tab collapses the panel to the rail.
  function collapseIfOpen(current) {
    if (!current || moduleClosed) return false;
    leavePage(); error = '';
    slidePanel(false, () => { setModuleClosed(true); render(); });
    return true;
  }
  // ---- The panel sliding out of its rail (a module opening) and back into it (closing) ----
  // The body is kept across renders, so the slide is on it: its clip follows the moving edge and
  // its content moves with it (registered properties, so they animate smoothly). While it moves,
  // the page counts as mostly empty for the headset, which copies frames faster meanwhile.
  const SLIDE_MS = 240;
  let panelSlide = null, renderedClosed = null;
  try {
    for (const name of ['--fw-slide', '--fw-reveal'])
      window.CSS?.registerProperty?.({name, syntax:'<length>', inherits:true, initialValue:'0px'});
  } catch (_) {}  // already registered by an earlier copy of this script
  function canSlide(body) {
    if (wristView || !visible || !body?.isConnected || typeof body.animate !== 'function') return false;
    if (!window.CSS?.supports?.('clip-path', 'inset(0 0 0 1px round 18px)')) return false;
    return !window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
  }
  function stopSlide() {
    const slide = panelSlide;
    if (!slide) return;
    panelSlide = null;
    slide.animation.cancel();
    slide.body.classList.remove('fw-sliding');
    reportLayout(slide.body, looseStripNow, true);
  }
  function slidePanel(opening, done = null) {
    const body = bodyElement;
    stopSlide();
    if (!canSlide(body)) { done?.(); return; }
    const width = body.getBoundingClientRect().width, rail = railElement?.getBoundingClientRect().width || 56;
    const distance = Math.max(0, Math.round(width - rail));
    if (!distance) { done?.(); return; }
    const away = panel.classList.contains('fw-nav-left') ? -distance : distance;
    const hidden = {'--fw-slide':away + 'px', '--fw-reveal':distance + 'px'}, shown = {'--fw-slide':'0px', '--fw-reveal':'0px'};
    body.classList.add('fw-sliding');
    const animation = body.animate(opening ? [hidden, shown] : [shown, hidden],
      {duration:SLIDE_MS, easing:'cubic-bezier(.45,0,.55,1)', fill:'forwards'});
    const slide = panelSlide = {animation, body, opening};
    window.frameworkPanel?.motion?.(SLIDE_MS);
    reportLayout(body, looseStripNow, true);
    animation.onfinish = () => {
      if (panelSlide !== slide) return;
      if (done) done();
      stopSlide();
    };
  }
  let addDestination = PANEL, addChoice = '', addName = '';
  let addMode = 'app', newFolderName = '', folderEditId = '', folderEditName = '', locationOpen = false;
  // Command Bar Items' lock (its cards' and buttons' order); a row being dragged in an arrangeable list.
  let barItemsUnlocked = false, arrangeDrag = null, arrangeClickBlock = 0;
  let layoutUnlocked = false, selected = null, edit = null, editName = '', appPickerOpen = false;
  let panelModuleDrag=null,panelModuleClickAfter=0;
  let exitConfirm = false, wristResetConfirm = false, removeFolderId = '', ignoredOpen = false, handleRailOpen = false;
  // Settings → Visor: the modules whose options are open (each module is one row until opened).
  // The PC app shows the panel or, on its Bracer tab, the Bracer view (`page` 'bracer'); the
  // panel's page is kept for coming back. `bracerPoll`: its live state is asked for meanwhile.
  let panelPage = 'home', bracerPoll = 0, bracerBusy = '';
  let bracerSelection = window.FrameWorkBracer === 'secondary' ? 'secondary' : 'primary';
  let bracerEntry = true;
  let bracerPreviewFace = null, bracerEditButton = '';
  let visorResetConfirm = false;  // Visor → Look: Reset pressed once, waiting for its confirming press
  let railDrag = null;  // a Bracer layout rail being dragged into a new place (renderCuffEditor)
  // The Bracer layout's open slot (its choices under its rail), the new-command form and its
  // draft, and Controls' actions for the Bracer's own buttons (asked for every 30 s at most).
  let bracerSlotOpen = null, bracerCommandForm = false, bracerCommandDraft = {name:'', line:''};
  let bracerControls = null, bracerControlsAt = 0;
  const bracerCameras={primary:{yaw:0,pitch:0,roll:0},secondary:{yaw:0,pitch:0,roll:0}};
  // The PC app's Frame Controls → Panel or Command Bar: the settings of that part only ("panel", "bar").
  let desktopPanelSetup = false;
  // The edit locks: what can be moved is locked until its lock is opened. The PC preview's view
  // ('panel', 'bar', 'bracer', 'visor', 'screens'), whose lock the PC app shows in the preview's header.
  let previewView = '', desktopUnlocked = false, visorMapUnlocked = false, editLockSent = '';
  const desktopControls = window.FrameWorkDesktopRole === 'controls';
  const desktopPreview = window.FrameWorkDesktopRole === 'preview';
  // The Bracer preview: what is open on it (`bracerModule`, its arm out: `bracerOpen`), whether it
  // follows and drives the headset (`bracerMirror`), the headset's state last seen, and the parts
  // kept across renders: its content box, the preview's section and its live panel (an iframe,
  // reloaded if it is ever moved, so it never is).
  let bracerModule = '', bracerOpen = true, bracerMirror = true, bracerLiveKey = '';
  let bracerContent = null, bracerStage = null, bracerWindow = null, bracerFrame = null;
  // The preview's panel slides up out of the arm like the headset's: `bracerScreen` moves inside
  // its slot (`bracerWindow`); `bracerShown`: the module on it now, which may lag `bracerModule`
  // while it goes down for a change.
  let bracerScreen = null, bracerShown = '', bracerSlide = 0, bracerAnim = 220, bracerTarget = null, bracerDownAt = 0;
  // The preview's arm: its buttons (kept across renders so they can move), whether they are drawn,
  // whether they are out (or on their way), and when that last changed.
  let bracerArm = new Map(), bracerArmShown = false, bracerArmOut = false, bracerArmAt = 0, bracerDrawnAt = 0;
  // Retract After, in the preview: counting from the last press while the arm is out with no module.
  let bracerIdle = 0, bracerIdleFor = 0, bracerRetractAfter = 0;
  let backupStatus = null, backupConfirm = false, backupNote = '', backupBusy = false;
  async function backupAction(name, arg = {}) {
    backupBusy = true; backupConfirm = false; render();
    const reply = await call(name, arg);
    backupBusy = false;
    if (!reply.ok && name === 'backup_status') {
      // An older Frame service has no backup support yet; say so once instead of raising an error.
      backupStatus = {count:0, latest:'', folder:'', unavailable:true}; render(); return;
    }
    if (!reply.ok) { setError(reply.error || 'Backup failed'); return; }
    error = '';
    if (name === 'backup_restore') {
      backupNote = 'Settings restored from the latest backup.';
      receiveState(reply.value, true); backupAction('backup_status');
    } else {
      if (name === 'backup_save') backupNote = 'Saved ' + reply.value.latest;
      backupStatus = reply.value; render();
    }
  }
  // Custom icon chooser shared by Add and Edit; addIcon is the Add page's pending choice.
  let iconPicker = {open:false, source:'system', query:'', results:null, loading:false}, addIcon = null;
  let coolingStatus = null, coolingLoading = false, coolingLiveElement = null, coolingDetailElement = null;
  let diagnosticsStatus = null, diagnosticsLoading = false, diagnosticsElement = null, diagnosticsTimeElement = null, healthExpanded = false;
  let incidentsExpanded = false, incidentShown = null, incidentDeleteArmed = false, incidentExported = '';
  let tweaksStatus = null, tweaksLoading = false, repairConfirm = false, stopGameConfirm = '';
  let controlsStatus = null, controlsLoading = false, controlsOpen = '', controlsConfirm = '', controlsNotice = '';
  let devicesStatus = null, devicesLoading = false, forgetConfirm = null, deviceWorking = null;
  let customizationStatus = null, customizationLoading = false, applyingTheme = '', themeDraft = null;
  let themeModalOpen = false, themeModalScroll = 0, themeColorKey = '', themeDeleteConfirm = '', themeResetConfirm = '';
  let keyboardColorKey = '';  // the keyboard colour whose picker is open
  let pcKeyboards = null, pcKeyboardsLoading = false;  // the Keyboard tab's Your PC group (pc_keyboard_status)
  // Splash screen: `splashPick` holds a choice not saved yet for each slot (null: as installed).
  let splashStatus = null, splashBusy = false, splashPick = {logo:null, background:null};
  let splashOpen = '', splashPreview = false, splashRemoveConfirm = false;
  let movieChoice = 'default', movieDropdownOpen = false, moviePreviewId = '';
  let movieRemoveConfirm = '', previewVideo = null, movieBusy = '';
  // A slider drag must not be cut short by a background state push rebuilding the panel.
  let renderHeld = false, renderPending = false;
  const THEME_DEFAULTS = {accent:'#a675ff','accent-soft':'#7050b8',blue:'#30b9ff',
    surface:'#111e2c','surface-raised':'#1a2e42',control:'#29445e',
    'control-hover':'#40739a',border:'#547b9a',focus:'#9ad5ff',selected:'#353365',
    'scroll-thumb':'#6555b5',text:'#f4f8ff',inactive:'#8795a5',passthrough:'#0500ff'};
  const THEME_LABELS = {accent:'Accent','accent-soft':'Accent fill',blue:'Second accent',
    surface:'Background','surface-raised':'Cards',control:'Buttons',
    'control-hover':'Button hover',border:'Borders',focus:'Focus outline',
    selected:'Selected', 'scroll-thumb':'Scrollbar',text:'Text',inactive:'Muted text',passthrough:'Passthrough'};
  let stripStatus = null, stripLoading = false, stripBusy = '', stripElement = null;
  // Playspaces (10-playspaces.js): the Frame's answer, a request in flight, the playspace whose editor is
  // open (and its name being typed), and a remove waiting for its second tap.
  let playspacesStatus = null, playspacesLoading = false, playspacesBusy = '';
  let playspaceEdit = '', playspaceName = '', playspaceRemoveArmed = '', playspacesUnlocked = false;
  let stripArmed = '', stripArmTimer = 0;
  let coolingDraft = null, coolingDirty = false, coolingPickerOpen = false;
  // The curve being edited: `coolingDraftKey` names whose it is (a saved profile's id, 'new', or 'custom').
  let coolingDraftKey = '', coolingName = '', coolingNew = false, coolingEdit = false, coolingDeleteConfirm = false;
  let coolingGraphElement = null;  // the fan curve's picture under Cooling's status
  let content = null, dragHint = null, pickerListElement = null, renderedPage = '';
  let audioContext = null, audioIdleTimer = 0, frameOffline = false;
  // Background replies (polls and state pushes) re-render at most once per frame, and not at
  // all when nothing they carry has changed: each rebuild repaints the whole panel, which the
  // headset then copies and uploads.
  let renderSoonQueued = false;
  function renderSoon() {
    if (renderSoonQueued) return;
    renderSoonQueued = true;
    const run = () => { renderSoonQueued = false; if (!stopped) render(); };
    if (window.requestAnimationFrame) window.requestAnimationFrame(run); else Promise.resolve().then(run);
  }
  // Remembers the last reply of each kind; true when this one differs.
  const lastReplies = new Map();
  function replyChanged(kind, value) {
    let text;
    try { text = JSON.stringify(value); } catch (_) { return true; }
    if (lastReplies.get(kind) === text) return false;
    lastReplies.set(kind, text);
    return true;
  }
  let press = null, suppressClick = null, dropMarked = null;
  let stopped = false, error = '', lease = Date.now();
  // In the headset the FrameWork service renews the lease; a page it stops renewing closes. The PC
  // window renews it from the same page, and closes its pages itself. There the watchdog only
  // misfired: after five minutes hidden (minimized, screen asleep, another tab) Chromium runs a
  // page's timers about once a minute, the lease looked a minute old, and the page closed for good.
  const watchdog = setInterval(() => { if (!window.FrameWorkDesktop && Date.now() - lease > 18000) dispose(); }, 4000);
  const coolingPoll = setInterval(() => { if (visible && page === 'cooling') refreshCooling(); }, 3000);
  const diagnosticsPoll = setInterval(() => { if (visible && page === 'diagnostics') refreshDiagnostics(); }, 5000);
  const tweaksPoll = setInterval(() => { if (visible && page === 'manage') refreshTweaks(); }, 5000);
  const devicesPoll = setInterval(() => { if (visible && page === 'devices') refreshDevices(); }, 2000);
  // The playspace in use and Travel Mode, on the Playspaces page and while the bar's Playspace card is open.
  const playspacesPoll = setInterval(() => { if (playspacesShown()) refreshPlayspaces(); }, 3500);
  // The recording's running time on the Capture page (the state only changes when it starts or stops).
  const recordingClock = setInterval(() => {
    if (captureTimerElement?.isConnected && captureState().recording) captureTimerElement.textContent = 'Recording ' + recordingTime();
  }, 1000);
  let screensRemoveArmed=null,screensRemoveTimer=null;
  let screensStatus=null, screensLoading=false, screensBusy=false, screensSelected=null, screensResolutionOpen=false,screensPickerOpen=false;
  // The PC app also reads its own Monitors setup again every five seconds (a startup change waiting
  // for SteamVR to close clears by itself); either redraws only when its answer changed.
  const screensPoll=setInterval(()=>{if(!visible || page!=='screens')return;refreshScreens();
    if(desktopControls&&!pcMonitorsBusy&&Date.now()-pcMonitorsAt>5000)refreshPcMonitors();},2000);
  // Every 1.2 s, and every 0.4 s during a calibration so each knock's verdict shows as it lands.
  let controlsTicks = 0;
  const controlsPoll = setInterval(() => {
    if (visible && page === 'controls' && (controlsStatus?.status?.calibration || ++controlsTicks % 3 === 0)) refreshControls();
  }, 400);
  const stripPoll = setInterval(() => { if (visible) { tickClock(); refreshStrip(); } }, 5000);

  // Talking to the service (call/request/receive), which modules are on, the Panel's module table
  // (PANEL_MODULE_INFO), and the theme applied to the page.
  function field(placeholder, value = '', keyboardId = '') {
    const input = node('input'); input.type = 'text'; input.maxLength = 100;
    input.placeholder = placeholder; input.value = value;
    input.dataset.fwKeyboardField = keyboardId;
    return input;
  }
  function setError(message) { error = String(message || '').slice(0, 300); render(); }
  function call(act, arg = {}, timeoutMs = 7000) {
    if (window.FrameWorkDesktop) timeoutMs = Math.max(timeoutMs, 20000);
    return new Promise(resolve => {
      if (stopped || typeof window.frameworkCall !== 'function') {
        resolve({ok:false,error:'Local service is not connected'}); return;
      }
      const id = ++sequence; callbacks.set(id, resolve);
      try { window.frameworkCall(JSON.stringify({id,action:act,arg})); }
      catch (e) { callbacks.delete(id); resolve({ok:false,error:String(e)}); }
      setTimeout(() => { if (callbacks.has(id)) { callbacks.delete(id); resolve({ok:false,error:'Request timed out'}); } }, timeoutMs);
    });
  }
  function receive(id, reply) { const cb = callbacks.get(id); if (cb) { callbacks.delete(id); cb(reply); } }
  async function request(act, arg = {}) {
    const resp = await call(act, arg);
    if (!resp.ok) { setError(resp.error || 'Action failed'); return null; }
    error = '';
    if (resp.value?.config) receiveState(resp.value, true); else render();
    return resp.value;
  }
  function dock() { return snapshot?.config?.modules?.dock_folders || {}; }
  function appsEnabled() { return snapshot?.config?.modules?.dock_folders?.enabled !== false; }
  function coolingEnabled() { return snapshot?.config?.modules?.cooling?.enabled !== false; }
  function diagnosticsEnabled() { return snapshot?.config?.modules?.diagnostics?.enabled !== false; }
  function devicesEnabled() { return snapshot?.config?.modules?.devices?.enabled !== false; }
  // Off until turned on (it takes the aux button from SteamVR).
  function controlsEnabled() { return snapshot?.config?.modules?.controls?.enabled === true; }
  function screensEnabled(){return snapshot?.config?.modules?.screens?.enabled!==false;}
  function customizationEnabled() { return snapshot?.config?.modules?.customization?.enabled !== false; }
  function captureEnabled() { return snapshot?.config?.modules?.capture?.enabled !== false; }
  // Capture's two parts, each with its own switch and tab (framework/recorder.py capture_parts).
  function captureParts() {
    const capture = snapshot?.config?.modules?.capture || {}, on = capture.enabled !== false;
    return {record:on && capture.record !== false, screenshots:on && capture.screenshots !== false};
  }
  function recordingEnabled() { return captureParts().record; }
  function stripEnabled() { return snapshot?.config?.modules?.control_strip?.enabled !== false; }
  function pcStuck() { return !!snapshot?.pc_desktop?.stuck; }
  // Whether this Frame is paired with a PC's FrameWork PC App (an older service doesn't say: paired).
  function pcPaired() { return snapshot?.pc_desktop?.paired !== false; }
  const PC_APP_NEEDED = 'Requires the FrameWork PC App on your streaming PC. Install it there and pair it with this Frame.';
  // The Panel's modules, by page, in their default rail order: the module's id in the saved layout
  // (config.modules), its name, whether it is on, and what its page reads when it opens. The rail, the
  // Bracer's buttons, Settings → Panel → Buttons and the PC App's Modules tab all list modules from
  // here, so a new module is added once (plus its page's render, and framework/config.py's ids).
  const PANEL_MODULE_INFO = {
    home:{module:'dock_folders', label:'Apps', enabled:appsEnabled},
    cooling:{module:'cooling', label:'Cooling', enabled:coolingEnabled, refresh:() => refreshCooling()},
    diagnostics:{module:'diagnostics', label:'Diagnostics', enabled:diagnosticsEnabled, refresh:() => refreshDiagnostics()},
    devices:{module:'devices', label:'Devices', enabled:devicesEnabled, refresh:() => refreshDevices()},
    controls:{module:'controls', label:'Controls', enabled:controlsEnabled, refresh:() => refreshControls()},
    screens:{module:'screens', label:'Monitors', enabled:screensEnabled, refresh:() => refreshScreens()},
    customization:{module:'customization', label:'Customization', enabled:customizationEnabled,
      refresh:() => refreshCustomization()},
    capture:{module:'capture', label:'Capture', enabled:captureEnabled, refresh:() => refreshControls()},  // screenshots
    playspaces:{module:'playspaces', label:'Playspaces', enabled:playspacesEnabled, refresh:() => refreshPlayspaces(true)}};
  const PANEL_MODULES = Object.keys(PANEL_MODULE_INFO);
  // The pages that are the Apps module's.
  const APP_PAGES = ['home', 'add', 'edit', 'folder_edit'];
  // The page the Panel opens on: the first module that is on, else Settings.
  function firstPage() { return PANEL_MODULES.find(id => PANEL_MODULE_INFO[id].enabled()) || 'manage'; }
  function currentTheme() { return snapshot?.config?.modules?.customization?.theme || 'classic'; }
  function applyTheme() {
    const id = customizationEnabled() ? applyingTheme || currentTheme() : 'classic';
    const colors = themeDraft?.colors || snapshot?.themes?.find(theme => theme.id === id)?.colors || {};
    if (window.FrameWorkDesktop) {
      // A darker backdrop than the cards, as the world is behind the headset's cards.
      const backdrop = `color-mix(in srgb, ${colors.surface || THEME_DEFAULTS.surface} 55%, #000)`;
      document.documentElement.style.background = backdrop;
      document.body.style.background = backdrop;
      setVar(document.documentElement, '--fw-preview-frame', colors.accent || THEME_DEFAULTS.accent || '');
    }
    // The native panel's move and resize marks sit outside the panel element.
    const themed = window.frameworkPanel && document.documentElement?.style ? [panel, document.documentElement] : [panel];
    for (const name of ['accent','accent-soft','blue','surface','surface-raised','control',
      'control-hover','border','focus','selected','scroll-thumb','text','inactive']) {
      for (const target of themed) setVar(target, '--fw-theme-' + name, colors[name] || '');
    }
  }
  function applyIconSize() {
    const size = snapshot?.config?.modules?.dock_folders?.icon_size || 'medium';
    const metrics = {
      small: ['70px','72px','3px','38px','28px','27px','32px','65px','32px','18px','26px','28px','20px'],
      medium: ['87px','86px','4px','48px','35px','32px','39px','78px','38px','20px','31px','34px','24px'],
      large: ['104px','102px','5px','58px','44px','38px','44px','95px','42px','22px','35px','40px','29px'],
    }[size] || ['87px','86px','4px','48px','35px','32px','39px','78px','38px','20px','31px','34px','24px'];
    ['--fw-tile-min','--fw-tile-height','--fw-grid-gap','--fw-icon-shell','--fw-tile-icon',
      '--fw-rail-icon','--fw-action-icon','--fw-icon-result-min','--fw-strip-icon','--fw-chip-icon',
      '--fw-secondary-icon','--fw-choice-icon','--fw-choice-image']
      .forEach((name, index) => setVar(panel, name, metrics[index]));
  }
  function hexToHsl(hex) {
    const [r,g,b] = [1,3,5].map(i => parseInt(hex.slice(i,i+2),16)/255);
    const max = Math.max(r,g,b), min = Math.min(r,g,b), delta = max-min;
    let hue = 0, sat = 0, light = (max+min)/2;
    if (delta) {
      sat = delta/(1-Math.abs(2*light-1));
      switch (max) {
        case r: hue = ((g-b)/delta)%6; break;
        case g: hue = (b-r)/delta+2; break;
        default: hue = (r-g)/delta+4;
      }
      hue = (hue*60+360)%360;
    }
    return [Math.round(hue),Math.round(sat*100),Math.round(light*100)];
  }
  function hslToHex(h,s,l) {
    s/=100; l/=100;
    const chroma=(1-Math.abs(2*l-1))*s, x=chroma*(1-Math.abs((h/60)%2-1)), m=l-chroma/2;
    const [r,g,b] = h<60?[chroma,x,0]:h<120?[x,chroma,0]:h<180?[0,chroma,x]:
      h<240?[0,x,chroma]:h<300?[x,0,chroma]:[chroma,0,x];
    return '#'+[r,g,b].map(v=>Math.round((v+m)*255).toString(16).padStart(2,'0')).join('');
  }

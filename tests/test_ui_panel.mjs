// The headset panel: tiles, folders, editing, settings, the closed module and the theme. Split from test_main_ui.mjs (roadmap I-4).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import vm from 'node:vm';
import { Element, descendants, find, flush, openTab, source } from './helpers/main_ui_dom.mjs';

test('global add, themed controls, long press edit, drag placement, and consolidation', async () => {
  const head = new Element('head'); const body = new Element('body');
  const handlers = new Map(); let holdTimer = null; let hit = null, coolingTick = null, diagnosticsTick = null;
  let deferBarChange = false, barReply, showSwitchProgress, clearSwitchProgress;
  const document = {
    head, body, createElement: tag => new Element(tag), createElementNS: (_,tag) => new Element(tag),
    addEventListener(name, handler) { handlers.set(name, handler); },
    removeEventListener(name) { handlers.delete(name); },
    elementFromPoint() { return hit; },
    fire(name, extra = {}) { handlers.get(name)?.({clientX:0,clientY:0,target:hit,...extra}); },
  };
  const state = {
    config:{modules:{diagnostics:{enabled:true},tweaks:{enabled:true},devices:{enabled:true},customization:{enabled:true,theme:'classic'},cooling:{enabled:true,profile:'stock',custom_curve:[[40,30],[55,35],[70,58],[80,78],[90,98]]},dock_folders:{enabled:true,hide_grouped_icons:false,ignored_apps:[],
      root_members:[],folders:[{id:'utilities',name:'Utilities',members:[]}]}}},
    themes:[{id:'classic',name:'Classic',colors:{passthrough:'#0500ff'},builtin:true,defaults:{passthrough:'#0500ff'}},
      {id:'ember',name:'Ember',colors:{accent:'#ffae70',blue:'#f47b73',surface:'#251a1b',passthrough:'#ff6f00'},builtin:true,
       defaults:{accent:'#ffae70',blue:'#f47b73',surface:'#251a1b',passthrough:'#ff6f00'}}],
    candidates:[{key:'overlay:aux',label:'Aux Button',icon:'/overlays/thumbnail?key=aux'},
      {key:'overlay:perf',label:'Perf',icon:'/overlays/thumbnail?key=perf'},
      {key:'overlay:spare',label:'Spare',icon:''},
      {key:'overlay:extra',label:'Extra',icon:''}],
    recovered:false,
  };
  let opened = [], repairs = 0, clears = 0;
  const stoppedGames = [];
  const pc = {capture:{state:'stuck',reason:'Steam could not start a new capture thread',hangs_detected:1,last_hang:1000},
    repair:{state:'idle',message:''},prevention:{installed:true},steam:{running:true},
    games:[{app_id:620,scope:'app-steam-app620-4.scope',name:'Portal 2'}],
    vr:{values:{multilink:true,foveated_angle:0,encode_sharpening:true,encode_sharpening_strength:0.45,
      share_eye_tracking:false,osc:false,osc_face:false,floor_reflections:true}}};
  const stream = {active:true, links:2};
  const frameVr = {values:{foveated_sharpening:true,highlight_foveated:0,eye_tracking:true,dominant_eye:1,dominant_eye_only:false}};
  const btCalls = [], stripCalls = [];
  const strip = {battery:{percent:98,state:'Plugged in · not charging (full)',charging:false,plugged:true},
    health:{state:'degraded',issues:['Wi-Fi Connection packet loss']},
    bluetooth:{available:true,enabled:true,connected:1}, radios:{wifi:true,airplane:false},
    stream_links:1, tray:{room_view:{present:true,active:false,label:'',icon:[{d:'M1 1L35 35Z',evenodd:true}]},playspace:{present:true,active:false,label:''},
      streaming:{present:true,active:false,label:'Streaming from Veratus-PC',icon:[{d:'M2 2L30 30Z',evenodd:false}]}}, pc_stuck:false};
  const bt = {available:true,enabled:true,scanning:false,
    paired:[{id:7,name:'MX Keys',mac:'AA:BB:CC:DD:EE:FF',kind:'keyboard',paired:true,connected:true,pairing:false,busy:false,battery:15,signal:-50}],
    nearby:[{id:9,name:'Pro Controller',mac:'11:22:33:44:55:66',kind:'gamepad',paired:false,connected:false,pairing:false,busy:false,battery:null,signal:-60},
      {id:11,name:'Tactosy2_L',mac:'11:22:33:44:55:77',kind:'haptic_arms',side:'left',paired:false,connected:false,pairing:false,busy:false,battery:null,signal:-70}],
    vr:[{id:'vr-frame-H',name:'Steam Frame',kind:'vr_headset',side:null,source:'frame',connected:true,battery:97,charging:false,plugged:true,power:'Plugged in · not charging (full)'},
      {id:'vr-frame-R',name:'Steam Frame Controller',kind:'vr_controller',side:'right',source:'frame',connected:true,battery:63,charging:false},
      {id:'vr-pc-T',name:'VIVE Tracker',kind:'vr_tracker',side:null,source:'pc',connected:true,battery:18,charging:false}]};
  function groups() { return [state.config.modules.dock_folders.root_members,
    ...state.config.modules.dock_folders.folders.map(f => f.members)]; }
  function destination(id) { return id === '@panel' ? groups()[0] :
    state.config.modules.dock_folders.folders.find(f => f.id === id).members; }
  const window = {frameworkCall(payload) {
    const req = JSON.parse(payload); const {action,arg} = req;
    if (action === 'add_member') {
      const candidate = state.candidates.find(c => c.key === arg.key);
      destination(arg.folder_id).push({key:candidate.key,label:arg.name || candidate.label});
    } else if (action === 'place_member') {
      const member = groups().flat().find(m => m.key === arg.key);
      for (const group of groups()) { const index = group.findIndex(m => m.key === arg.key); if (index >= 0) group.splice(index,1); }
      const target = destination(arg.folder_id);
      const index = arg.before_key ? target.findIndex(m => m.key === arg.before_key) : target.length;
      target.splice(index,0,member);
    } else if (action === 'rename_member') {
      destination(arg.folder_id).find(m => m.key === arg.key).label = arg.name;
    } else if (action === 'set_member_icon') {
      const member = destination(arg.folder_id).find(m => m.key === arg.key);
      if (arg.path) { member.icon = 'abcdefabcdefabcdef12.png'; state.custom_icons = {[member.icon]:'data:image/png;base64,AA=='}; }
      else delete member.icon;
    } else if (action === 'remove_member') {
      const group = destination(arg.folder_id); group.splice(group.findIndex(m => m.key === arg.key),1);
    } else if (action === 'activate_member') opened.push(arg.key);
    else if (action === 'ignore_app') state.config.modules.dock_folders.ignored_apps.push(
      {key:arg.key,label:state.candidates.find(c => c.key === arg.key).label});
    else if (action === 'restore_app') state.config.modules.dock_folders.ignored_apps =
      state.config.modules.dock_folders.ignored_apps.filter(item => item.key !== arg.key);
    else if (action === 'set_consolidation') state.config.modules.dock_folders.hide_grouped_icons = arg.enabled;
    else if (action === 'set_icon_size') state.config.modules.dock_folders.icon_size = arg.size;
    else if (action === 'set_module_enabled') (state.config.modules[arg.module_id] ||= {enabled:true}).enabled = arg.enabled;
    else if (action === 'set_theme') state.config.modules.customization.theme = arg.theme;
    else if (action === 'set_system_theme') state.config.modules.customization.system_wide = arg.enabled;
    else if (action === 'set_keyboard_theme') {
      const keyboard = state.config.modules.customization.keyboard ||= {};
      for (const [name, value] of Object.entries(arg.changes)) {
        if (name !== 'colors') { keyboard[name] = value; continue; }
        keyboard.colors ||= {};
        for (const [role, color] of Object.entries(value)) { if (color === null) delete keyboard.colors[role]; else keyboard.colors[role] = color; }
      }
    }
    else if (action === 'save_theme' && !arg.id?.startsWith('user_') && arg.id) {
      const theme = state.themes.find(item => item.id === arg.id);
      Object.assign(theme, {colors:{...theme.defaults, passthrough:arg.colors.passthrough, accent:arg.colors.accent}, edited:true});
    } else if (action === 'reset_theme') {
      const theme = state.themes.find(item => item.id === arg.id);
      Object.assign(theme, {colors:{...theme.defaults}, edited:false});
    } else if (action === 'set_theme_tint') state.config.modules.customization.passthrough_theme = arg.enabled;
    else if (action === 'save_theme') {
      const id = arg.id || 'user_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa';
      state.config.modules.customization.profiles ||= [];
      const profile = {id,name:arg.name,colors:arg.colors};
      state.config.modules.customization.profiles = state.config.modules.customization.profiles.filter(p => p.id !== id).concat(profile);
      state.themes = state.themes.filter(p => p.id !== id).concat({...profile,builtin:false});
    } else if (action === 'delete_theme') {
      state.config.modules.customization.profiles = state.config.modules.customization.profiles.filter(p => p.id !== arg.id);
      state.themes = state.themes.filter(p => p.id !== arg.id);
      if (state.config.modules.customization.theme === arg.id) state.config.modules.customization.theme = 'classic';
    }
    else if (action === 'set_strip_collapsed') (state.config.modules.control_strip ||= {enabled:true}).collapsed = arg.collapsed;
    if (['strip_status','set_strip_collapsed'].includes(action)) stripCalls.push([action, arg]);
    if (action === 'set_bluetooth') strip.bluetooth.enabled = arg.enabled;
    if (action === 'strip_action') { stripCalls.push([action, arg]);
      if (arg.name === 'wifi') strip.radios.wifi = arg.enabled;
      if (arg.name === 'airplane') strip.radios.airplane = arg.enabled;
      if (arg.name === 'room_view') strip.tray.room_view.active = !strip.tray.room_view.active; }
    else if (action === 'set_cooling_profile') state.config.modules.cooling.profile = arg.profile;
    else if (action === 'set_cooling_curve') state.config.modules.cooling.custom_curve = arg.points;
    else if (action === 'save_cooling_profile') {
      const cooling = state.config.modules.cooling; cooling.saved_profiles ||= [];
      let entry = cooling.saved_profiles.find(profile => profile.id === arg.id);
      if (!entry) { entry = {id:'profile' + (cooling.saved_profiles.length + 1)}; cooling.saved_profiles.push(entry); }
      Object.assign(entry, {name:arg.name, curve:arg.points});
      Object.assign(cooling, {profile:'custom', custom_curve:arg.points, active_profile:entry.id});
    }
    else if (action === 'use_cooling_profile') {
      const cooling = state.config.modules.cooling, entry = cooling.saved_profiles.find(profile => profile.id === arg.id);
      Object.assign(cooling, {profile:'custom', custom_curve:entry.curve, active_profile:entry.id});
    }
    else if (action === 'delete_cooling_profile') {
      const cooling = state.config.modules.cooling;
      cooling.saved_profiles = cooling.saved_profiles.filter(profile => profile.id !== arg.id);
      Object.assign(cooling, {profile:'stock', active_profile:''});
    }
    else if (action === 'set_strip_item') ((state.config.modules.control_strip ||= {enabled:true}).items ||= {})[arg.item] = arg.enabled;
    else if (action === 'set_panel_sides') Object.assign(state.config.modules.dock_folders, arg);
    if (['devices_status','device_action','devices_scan','set_bluetooth','set_vr_setting'].includes(action)) btCalls.push([action, arg]);
    if (action === 'device_action' && arg.action === 'disconnect') bt.paired[0].connected = false;
    if (action === 'device_action' && arg.action === 'forget') bt.paired = bt.paired.filter(d => d.id !== arg.id);
    if (action === 'devices_scan') bt.scanning = arg.enabled;
    if (action === 'set_vr_setting') (arg.name in frameVr.values ? frameVr.values : pc.vr.values)[arg.name] = arg.value;
    if (action === 'stop_pc_game') {
      stoppedGames.push(arg);
      pc.games = pc.games.filter(game => game.scope !== arg.scope);
    }
    const btView = () => ({...bt, nearby: bt.scanning ? bt.nearby : []});
    if (action.startsWith('playspace_')) stripCalls.push([action, arg]);
    const value = action.startsWith('playspace_') ? {settings:state.config.modules.playspaces || {enabled:true, items:[], active:{}},
        live:{universe:'7', awake:true, worn:true, tracking:true, walls:4}, travel:false, room:'', active:'', error:''} :
      ['strip_status','strip_action'].includes(action) ? JSON.parse(JSON.stringify(strip)) :
      ['devices_status','device_action','devices_scan','set_bluetooth'].includes(action) ? btView() :
      ['set_vr_setting','stop_pc_game'].includes(action) ? {paired:true,status:pc,frame_vr:frameVr,streaming:{...stream}} :
      action === 'cooling_status' ? {stock_control:true,framework_controller:false,
      fan_alarm:0,rpm_estimate:3200,pwm:30,hottest:{celsius:52.5}} :
      ['tweaks_status','settings_status'].includes(action) ? {paired:true,status:pc,frame_vr:frameVr,streaming:{...stream}} :
      action === 'appearance_status' ? {values:{passthrough_auto_tint:true,passthrough_hue:0.67,chaperone_style:0,
        chaperone_red:0,chaperone_green:255,chaperone_blue:255,chaperone_opacity:153,chaperone_floor:false,
        chaperone_distance:0.7,chaperone_height:2.4}} :
      ['splash_status','set_splash_folder','set_splash_image','restore_splash_image'].includes(action) ? (() => {
        state.splashCalls = [...(state.splashCalls || []), [action, arg]];
        if (action === 'set_splash_folder') state.splashFolder = arg.path;
        if (action === 'set_splash_image') { state.splashSlot = arg.slot; state.splashSource = arg.path.split('/').pop(); }
        if (action === 'restore_splash_image') state.splashSlot = '';
        return {folder:state.splashFolder || '~/Pictures',
          images:[{path:'/home/steamos/Pictures/moon.png',name:'Moon',bytes:1500000,
            file_url:'file:///home/steamos/Pictures/moon.png'}],
          slots:{background:{installed:state.splashSlot === 'background',managed:state.splashSlot === 'background',
              source:state.splashSlot === 'background' ? state.splashSource : ''},
            logo:{installed:state.splashSlot === 'logo',managed:state.splashSlot === 'logo',
              source:state.splashSlot === 'logo' ? state.splashSource : ''}}};
      })() :
      ['customization_status','set_movie_folder','download_startup_movie','import_startup_movie','select_startup_movie','remove_startup_movie'].includes(action) ? (() => {
        state.movieCalls = [...(state.movieCalls || []), [action, arg]];
        state.customMovies ||= [{id:'custom:intro.webm',filename:'intro.webm',name:'Steamframe Startup',
          source:'Custom',bytes:1000000,selectable:true,managed:false,
          steam_url:'/uioverrides/movies/intro.webm',file_url:'file:///tmp/intro.webm'}];
        state.ownedMovie ||= {id:'owned:26962494458',item_id:'26962494458',name:'Paddles',source:'Owned',
          downloaded:false,selectable:true,managed:false,bytes:0,
          steam_url:'https://shared.steamstatic.com/community_assets/images/items/1675200/a.webm',
          file_url:'https://shared.steamstatic.com/community_assets/images/items/1675200/a.webm'};
        const local = '/communityitemscache/startupmovies/26962494458_abc.webm';
        if (action === 'download_startup_movie' && arg.id === state.ownedMovie.id)
          Object.assign(state.ownedMovie, {downloaded:true, steam_url:local, file_url:'file:///tmp/paddles.webm'});
        if (action === 'set_movie_folder') state.movieFolder = arg.path;
        if (action === 'select_startup_movie' && arg.id === state.ownedMovie.id) {
          state.movieSelection = {path:local,id:'26962494458',shuffle:false};
        } else if (action === 'select_startup_movie') state.movieSelection =
          {path:state.customMovies.find(m => m.id === arg.id)?.steam_url || '',id:'0',shuffle:false};
        if (action === 'remove_startup_movie' && arg.id === state.ownedMovie.id) {
          Object.assign(state.ownedMovie, {downloaded:false, steam_url:'https://x/a.webm', file_url:'https://x/a.webm'});
          if (state.movieSelection?.id === '26962494458') state.movieSelection = {path:'',id:'0',shuffle:false};
        }
        if (action === 'import_startup_movie') state.customMovies.push({id:'custom:framework_clip_0123456789abcdef.webm',
          filename:'framework_clip_0123456789abcdef.webm',name:'Clip',source:'Custom',bytes:2000000,selectable:true,
          managed:true,steam_url:'/uioverrides/movies/framework_clip_0123456789abcdef.webm',file_url:'file:///tmp/clip.webm'});
        if (action === 'remove_startup_movie') state.customMovies = state.customMovies.filter(m => m.id !== arg.id);
        return {movies:[{id:'steam:startup_machine.webm',filename:'startup_machine.webm',name:'Startup machine',
          source:'Steam',bytes:3000000,selectable:false,managed:false,steam_url:'/movies/startup_machine.webm',
          file_url:'file:///tmp/startup_machine.webm'}, ...state.customMovies, {...state.ownedMovie}],
          importable:[{path:'/home/steamos/Videos/clip.webm',name:'Clip',folder:'Videos',bytes:2000000}],
          movie_folder:state.movieFolder || '~/Videos',
          imported_movie:action === 'import_startup_movie' ? 'framework_clip_0123456789abcdef.webm' : undefined,
          selection:state.movieSelection ||= {path:'',id:'0',shuffle:false},selection_available:true,
          system_theme:{active:!!state.config.modules.customization.system_wide,surfaces:9}};
      })() :
      action === 'repair_pc_desktop' ? (repairs++, pc.repair = {state:'restarting',message:'Closing Steam'},
        pc.capture = {state:'idle',hangs_detected:1,last_hang:1000}, {paired:true,status:pc}) :
      action === 'search_icons' ? {results:[{path:'/usr/share/icons/hicolor/48x48/apps/gauge.png',
        name:'gauge',preview:'data:image/png;base64,BB==',too_large:false},
        {path:'/home/steamos/Pictures/huge.png',name:'huge',preview:'',too_large:true}]} :
      action === 'connection_clear' ? (clears++, {summary:{state:'good',links:['Wi-Fi Connection'],issues:[],recent_warnings:0,recent_minutes:10},
        events:[],retention_hours:24}) :
      action === 'diagnostics_status' ? {sampled_at:1000,conflicts:{fan_safe:false,issues:[
        {name:'Other fan override',detail:'Fan service has another drop-in'}]},health:{retention_hours:24,
        summary:{state:'degraded',links:['Wireless Adapter','Wi-Fi Connection'],issues:['Wi-Fi Connection packet loss'],recent_warnings:2,recent_minutes:10},
        events:[{at:990,source:'stream',level:'warn',text:'Wi-Fi Connection packet loss 2%',count:3,
          nearby:[{source:'wifi',text:'Wi-Fi roamed to another access point (5 GHz)',offset:-4}]},
          {at:986,source:'wifi',level:'warn',text:'Wi-Fi roamed to another access point (5 GHz)',count:1,nearby:[]}]},system:{battery:{percent:76,state:'Discharging'},
        cpu_percent:28.5,gpu:{percent:29,source:'MSM DRM render-node debugfs load'},
        memory:{used_mib:2000,total_mib:4000},
        system_storage:{free_gib:6,total_gib:10,source:'filesystem (/)'},
        storage:{free_gib:891.3,total_gib:928.5,source:'filesystem (/home/steamos)'},
        temperature_c:52.5,cpu_temp_c:52.5,gpu_temp_c:47.5,fan:{rpm:3200,output_percent:31,alarm:0}},
        connection:{interface:'wlan0',gateway:'10.100.10.1',link_state:'up',
          wifi:{connected:true,signal_dbm:-41,frequency_mhz:5500,rx_mbps:1200,tx_mbps:900},
          framework:{dashboard:true,taskbar:true},
          stream_telemetry:{state:'live',observed_at:1000,source:'SteamVR streaming status',
            links:[{name:'Wireless Adapter',connected:true,quality:'Excellent',packet_loss_percent:0,ping_ms:10.4},
              {name:'Wi-Fi Connection',connected:true,quality:'Excellent',packet_loss_percent:0,ping_ms:11.2}]}}} : state;
    const reply = () => window.FrameWorkUI?.receive(req.id, {ok:true,value});
    if (deferBarChange && action === 'set_module_enabled' && arg.module_id === 'control_strip') barReply = reply;
    else queueMicrotask(reply);
  }};
  vm.runInNewContext(source, {window,document,setInterval:(callback,delay) => {
    if (delay === 3000) coolingTick = callback;
    if (delay === 5000) diagnosticsTick = callback;
    return 1;
  },clearInterval:() => {},
    setTimeout:(callback,delay) => {
      if (delay === 400) showSwitchProgress = callback;
      if (delay === 650) clearSwitchProgress = callback;
      if (delay === 500) holdTimer = callback;
      return 1;
    },
    clearTimeout:() => { holdTimer = null; },Date,Math});
  await flush();
  const panel = body.children.find(child => child.id === 'framework-main');
  assert.ok(panel);
  window.FrameWorkUI.toggleMenu(); await flush();
  assert.equal(panel.style.display, 'flex');
  // The puzzle piece opens the rail alone, no tab marked open; a module's tab slides the panel out.
  assert.ok(find(panel, el => el.classList?.contains('fw-module-closed')), 'the rail alone');
  assert.ok(!find(panel, el => el.className === 'fw-head'));
  assert.ok(!find(panel, el => el.className?.includes?.('fw-rail-tab') && el.className.includes('fw-active')));
  assert.equal(find(panel, el => el.attributes?.get('aria-label') === 'Apps').attributes.get('aria-current'), 'false');
  find(panel, el => el.attributes?.get('aria-label') === 'Apps').fire('click'); await flush();
  assert.ok(!find(panel, el => el.classList?.contains('fw-module-closed')));
  assert.equal(find(panel, el => el.className === 'fw-head')?.textContent.includes('Apps'), true);
  assert.ok(!find(panel, el => el.className === 'fw-section' && ['Panel apps','Folders'].includes(el.textContent)));

  // Control Strip: its own card above the panel body, with live readings and quick toggles.
  await flush();
  const stripCard = () => find(panel, el => el.dataset?.fwComponent === 'framework.control_strip');
  assert.ok(stripCard(), 'the Control Strip is on by default');
  assert.equal(panel.children[0], stripCard(), 'it sits above the panel');
  assert.equal(panel.children[1].className, 'fw-body');
  assert.equal(panel.className, 'fw-with-strip');
  assert.ok(!/Stream issues|Streaming well/.test(stripCard().textContent), 'no separate health chip');
  assert.match(stripCard().textContent, /98%/);
  const meter = find(stripCard(), el => el.className?.includes?.('fw-battery-meter'));
  assert.equal(meter.children.length, 4, 'Frame battery has four diagonal 25% sections');
  assert.deepEqual(meter.children.map(el => el.style['--fw-battery-fill']),
    ['100%', '100%', '100%', '92%'], 'the last section shows the exact partial charge');
  const stripButtons = () => descendants(stripCard()).filter(el => el.className?.includes?.('fw-strip-btn'));
  assert.deepEqual(stripButtons().map(el => el.children[0].tag), Array(7).fill('svg'), 'seven icon-only buttons (Record too)');
  assert.ok(find(stripCard(), el => el.attributes?.get?.('aria-label') === 'Record what you see'), "Capture's record button");
  assert.ok(stripButtons().every(el => el.children[0].children[1].attributes.get('d') === 'M20 3H44L61 20V44L44 61H20L3 44V20Z'),
    'each sits in the octagon frame');
  assert.ok(stripButtons().every(el => !el.ownText), 'no text labels');
  const lastStripAction = () => stripCalls.filter(([a]) => a === 'strip_action').at(-1);
  const stripBtn = label => stripButtons().find(el => el.attributes.get('aria-label')?.startsWith(label));
  assert.ok(!stripBtn('Eye tracking') && !stripBtn('Multi-Link'));
  assert.equal(stripBtn('Bluetooth on').attributes.get('aria-pressed'), 'true');
  assert.ok(stripBtn('Bluetooth on').className.includes('fw-on'));
  // Turning Wi-Fi off cuts the PC stream, so the first tap only arms it.
  stripBtn('Wi-Fi on').fire('click'); await flush();
  assert.ok(!stripCalls.some(([a]) => a === 'strip_action'), 'first tap does not turn Wi-Fi off');
  assert.ok(stripBtn('Tap again to turn off Wi-Fi').className.includes('fw-armed'));
  stripBtn('Tap again to turn off Wi-Fi').fire('click'); await flush(); await flush();
  assert.deepEqual(lastStripAction(), ['strip_action', {name:'wifi', enabled:false}]);
  assert.equal(stripBtn('Wi-Fi off').attributes.get('aria-pressed'), 'false');
  stripBtn('Wi-Fi off').fire('click'); await flush(); await flush();
  assert.deepEqual(lastStripAction(), ['strip_action', {name:'wifi', enabled:true}], 'turning it back on is immediate');
  stripBtn('Airplane mode off').fire('click'); await flush();
  assert.ok(stripBtn('Tap again to turn on airplane mode'), 'airplane mode asks first');
  stripBtn('Room View off').fire('click'); await flush(); await flush();
  assert.deepEqual(lastStripAction(), ['strip_action', {name:'room_view'}]);
  assert.ok(stripBtn('Room View on').className.includes('fw-on'));
  // The Playspace button opens FrameWork's own card in the bar (Recenter, Travel Mode, SteamVR's
  // setup steps), not Steam's pop-up.
  stripBtn('Playspace').fire('click'); await flush(); await flush();
  assert.deepEqual(lastStripAction(), ['strip_action', {name:'room_view'}], 'no Steam pop-up is opened');
  assert.ok(stripCalls.some(([a]) => a === 'playspace_status'), 'the card reads the playspace');
  const playspaceCard = () => find(panel, el => el.className === 'fw-stream-panel fw-playspace-card');
  assert.ok(playspaceCard());
  find(playspaceCard(), el => el.attributes.get('aria-label') === 'Recenter (Home here)').fire('click'); await flush(); await flush();
  assert.deepEqual(stripCalls.at(-1), ['playspace_recenter', {}]);
  find(playspaceCard(), el => el.attributes.get('aria-label') === 'Travel Mode: off').fire('click'); await flush(); await flush();
  assert.deepEqual(stripCalls.at(-1), ['playspace_travel', {enabled:true}]);
  stripBtn('Playspace').fire('click'); await flush();
  assert.ok(!playspaceCard(), 'the same button closes it');
  // The streaming button opens FrameWork's own card in the bar, not Steam's pop-up.
  stripBtn('Streaming from Veratus-PC').fire('click'); await flush(); await flush();
  assert.deepEqual(lastStripAction(), ['strip_action', {name:'room_view'}], 'no Steam pop-up is opened');
  assert.ok(find(panel, el => el.className === 'fw-stream-panel'));
  assert.ok(find(panel, el => el.tag === 'button' && el.textContent === 'Stop Streaming'));
  stripBtn('Streaming from Veratus-PC').fire('click'); await flush();
  assert.ok(!find(panel, el => el.className === 'fw-stream-panel'), 'the same button closes it');
  stripBtn('Bluetooth on').fire('click'); await flush(); await flush();
  assert.deepEqual(btCalls.at(-1), ['set_bluetooth', {enabled:false}]);
  assert.ok(stripBtn('Bluetooth off'));
  assert.ok(!find(stripCard(), el => el.attributes.get('aria-label') === 'Collapse Command Bar'));
  assert.equal(stripCard().children.at(-1).attributes.get('aria-label').startsWith('Frame battery'), true,
    'battery reading is at the right end of the Command Bar');
  const tabs = stripCard().children.filter(el => el.className?.includes?.('fw-strip-tab'));
  assert.ok(tabs.length === 2 && stripCard().className.includes('fw-has-tab'),
    'battery and clock in tabs standing on the bar, so they stay put as the bar changes size');
  const clockTab = tabs.find(el => el.className.includes('fw-clock-tab'));
  assert.match(clockTab.attributes.get('aria-label'), /^Time \d{1,2}:\d{2}/, 'the clock tab shows the time');
  assert.equal(clockTab.dataset.fwClockSize, 'small', 'the clock starts small');
  assert.match(stripCard().textContent, /98%/);
  const roomIcon = descendants(stripBtn('Room View')).find(el => el.attributes?.get?.('d') === 'M1 1L35 35Z');
  assert.ok(roomIcon, 'Room View keeps SteamVR\'s own icon');
  assert.equal(stripBtn('Streaming from').children[0].children.at(-1).children[0].attributes.get('fill'), 'var(--fw-accent-blue)',
    'single link is blue');
  // Already on Apps: no tap needed (a second tap on the open module would collapse it).
  assert.equal(find(panel, el => el.className === 'fw-head-title')?.textContent, 'Apps');
  strip.bluetooth.enabled = true; strip.tray.room_view.active = false;

  const headBar = find(panel, el => el.className === 'fw-head');
  const headerIcons = descendants(headBar).filter(el => el.className?.includes('fw-symbol-button'));
  assert.equal(headerIcons.length, 3);
  assert.deepEqual(headerIcons.slice(0, 2).map(el => el.attributes.get('aria-label')),
    ['Unlock layout', 'Add app or folder']);
  assert.ok(headerIcons.every(el => el.children[0].tag === 'svg'));
  assert.ok(!find(headBar, el => el.className === 'fw-head-mark'), 'no puzzle mark in the header');
  assert.ok(!find(headBar, el => el.attributes.get('aria-label') === 'FrameWork settings'));
  const rail = find(panel, el => el.className === 'fw-rail');
  assert.equal(rail.children[0].attributes.get('aria-label'), 'Apps');
  assert.equal(rail.children[1].attributes.get('aria-label'), 'Cooling');
  assert.equal(rail.children[2].attributes.get('aria-label'), 'Diagnostics');
  assert.equal(rail.children[3].attributes.get('aria-label'), 'Devices');
  assert.equal(rail.children[4].attributes.get('aria-label'), 'Monitors');
  assert.equal(rail.children[5].attributes.get('aria-label'), 'Customization');
  assert.ok(descendants(rail.children[5]).filter(el => el.tag === 'circle').length >= 5,
    'Customization uses a painter palette with paint wells');
  assert.equal(rail.children[6].attributes.get('aria-label'), 'Capture');
  assert.equal(rail.children[7].attributes.get('aria-label'), 'Playspaces');
  assert.ok(!rail.children.some(tab => tab.attributes?.get('aria-label') === 'Tweaks'), 'Tweaks is in Settings and Controls now');
  for (const tab of rail.children.slice(0, 8))
    assert.equal(tab.children[0].children[1].attributes.get('d'), 'M20 3H44L61 20V44L44 61H20L3 44V20Z',
      tab.attributes.get('aria-label') + ' has the octagon frame');
  // A break, then Settings (Dock just above Settings when available).
  assert.equal(rail.children[8].className, 'fw-rail-break fw-rail-bottom');
  assert.equal(rail.children[9].attributes.get('aria-label'), 'FrameWork settings');
  assert.equal(rail.children[9].children[0].children[1].attributes.get('d'), 'M20 3H44L61 20V44L44 61H20L3 44V20Z',
    'Settings has the same octagon frame');

  rail.children[5].fire('click'); await flush(); await flush();
  // Customization shows one tab at a time (Theme, Room, Startup); the tab survives a re-render.
  assert.deepEqual(descendants(panel).filter(el => el.dataset?.fwTab?.startsWith('customization:')).map(el => el.textContent),
    ['Themes', 'Keyboard', 'Room', 'Startup']);
  const editTheme = find(panel, el => el.attributes.get('aria-label') === 'Edit selected theme');
  assert.equal(editTheme.parent.children.at(-1), editTheme);
  assert.equal(editTheme.parent.children.at(-2).attributes.get('aria-label'), 'Add theme');
  assert.ok(!find(panel, el => el.attributes.get('aria-label') === 'Save theme choice'));
  openTab(panel, 'customization:startup'); await flush(); await flush();
  assert.ok(panel.textContent.includes('Startup Video') && panel.textContent.includes('Splash Screen'));
  assert.ok(!find(panel, el => el.attributes.get('aria-label') === 'Edit selected theme'), 'other tabs are not shown');
  window.FrameWorkUI.receiveState(state); await flush();
  assert.ok(!find(panel, el => el.textContent === 'Custom Boot Videos' || el.textContent === 'Copy PNGs from PC' ||
    el.attributes.get('aria-label') === 'Refresh images'));
  for (const label of ['Preview video', 'Preview splash screen'])
    assert.equal(find(panel, el => el.attributes.get('aria-label') === label).parent.children[0].className, 'fw-spacer');
  // Splash screen: a picker each for logo and background, then eye, floppy disk and trash.
  assert.ok(!find(panel, el => el.tag === 'button' && el.textContent === 'Customize Splash Images'));
  assert.ok(find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Save splash screen').disabled, 'nothing to save until a picker changes');
  assert.ok(find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Remove custom splash images').disabled, 'nothing custom to remove');
  find(panel, el => el.attributes.get('aria-label') === 'Background image picker').fire('click');
  find(panel, el => el.tag === 'button' && el.textContent === 'Moon').fire('click');
  assert.match(find(panel, el => el.attributes.get('aria-label') === 'Background image picker').textContent, /^Moon/);
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Preview splash screen').fire('click');
  const stage = find(panel, el => el.attributes.get('aria-label') === 'Splash screen preview');
  assert.ok(stage, 'the preview opens in the section');
  assert.ok(!find(panel, el => el.className === 'fw-confirm-backdrop'), 'not as a dialog over the panel');
  const pickerIndex = content => descendants(content).findIndex(el => el.attributes.get('aria-label') === 'Background image picker');
  assert.ok(descendants(panel).indexOf(stage) > pickerIndex(panel), 'below the pickers and buttons');
  assert.ok(panel.textContent.includes('Logo: the stock image'));
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Hide splash screen preview').fire('click');
  assert.ok(!find(panel, el => el.attributes.get('aria-label') === 'Splash screen preview'), 'the eye hides it again');
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Save splash screen').fire('click');
  await flush(); await flush(); await flush();
  assert.deepEqual(state.splashCalls.at(-1), ['set_splash_image',
    {slot:'background',path:'/home/steamos/Pictures/moon.png'}]);
  assert.match(find(panel, el => el.attributes.get('aria-label') === 'Background image picker').textContent, /^Moon/);
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Remove custom splash images').fire('click');
  assert.notDeepEqual(state.splashCalls.at(-1), ['restore_splash_image', {slot:'background'}], 'the first tap only arms Remove');
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Tap again to confirm: Remove custom splash images').fire('click');
  await flush(); await flush(); await flush();
  assert.deepEqual(state.splashCalls.at(-1), ['restore_splash_image', {slot:'background'}]);
  assert.match(find(panel, el => el.attributes.get('aria-label') === 'Background image picker').textContent, /^Stock/);
  assert.equal(find(panel, el => el.className === 'fw-set-value').textContent, 'Steam default', 'playing at startup');
  assert.ok(!panel.textContent.includes('Steamframe Startup'), 'movie list starts collapsed');
  find(panel, el => el.attributes.get('aria-label') === 'Startup video picker').fire('click');
  assert.ok(panel.textContent.includes('Steamframe Startup'));
  assert.ok(panel.textContent.includes('Steam default · current'));
  assert.ok(panel.textContent.includes('Steam clips · preview only'), 'built-in clips are grouped');
  find(panel, el => el.textContent === 'Startup machine').fire('click');
  assert.ok(find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Use this video at startup').disabled, 'built-in clips are preview only');
  find(panel, el => el.attributes.get('aria-label') === 'Startup video picker').fire('click');
  find(panel, el => el.textContent === 'Steamframe Startup').fire('click');
  assert.ok(!find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Remove video'), 'hand-placed clips are not removable');
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Preview video').fire('click');
  const previewVideo = find(panel, el => el.tag === 'video');
  assert.equal(previewVideo.src, '/uioverrides/movies/intro.webm');
  previewVideo.videoWidth = 1186; previewVideo.videoHeight = 544; previewVideo.fire('loadedmetadata');
  assert.ok(panel.textContent.includes('Steam may crop this'), 'wide videos show a fit warning');
  window.FrameWorkUI.receiveState(state); await flush();
  assert.equal(find(panel, el => el.tag === 'video'), previewVideo, 'a background re-render keeps the playing video');
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Close preview').fire('click');
  assert.ok(!find(panel, el => el.tag === 'video'));
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Use this video at startup').fire('click'); await flush(); await flush();
  assert.equal(state.movieSelection.path, '/uioverrides/movies/intro.webm');
  assert.equal(find(panel, el => el.className === 'fw-set-value').textContent, 'Steamframe Startup', 'playing at startup');
  // A video in the configured folder can be previewed and then used from the same picker.
  find(panel, el => el.attributes.get('aria-label') === 'Startup video picker').fire('click');
  find(panel, el => el.tag === 'button' && el.textContent === 'Clip').fire('click');
  find(panel, el => el.attributes.get('aria-label') === 'Preview video').fire('click'); await flush(); await flush();
  assert.ok(find(panel, el => el.tag === 'video'), 'adding a custom clip opens its preview');
  assert.equal(state.movieSelection.path, '/uioverrides/movies/intro.webm', 'preview does not set the new clip');
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Close preview').fire('click');
  assert.deepEqual(state.movieCalls.at(-1), ['import_startup_movie', {path:'/home/steamos/Videos/clip.webm'}]);
  assert.match(find(panel, el => el.attributes.get('aria-label') === 'Startup video picker').textContent, /^Clip/);
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Remove video').fire('click');
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Tap again to confirm: Remove video').fire('click'); await flush(); await flush();
  assert.deepEqual(state.movieCalls.at(-1), ['remove_startup_movie', {id:'custom:framework_clip_0123456789abcdef.webm'}]);
  assert.match(find(panel, el => el.attributes.get('aria-label') === 'Startup video picker').textContent, /^Steam default/);
  // Saving a folder entry directly imports it and selects its installed copy.
  find(panel, el => el.attributes.get('aria-label') === 'Startup video picker').fire('click');
  find(panel, el => el.tag === 'button' && el.textContent === 'Clip').fire('click');
  find(panel, el => el.attributes.get('aria-label') === 'Use this video at startup').fire('click');
  await flush(); await flush();
  assert.deepEqual(state.movieCalls.slice(-2).map(([action]) => action), ['import_startup_movie', 'select_startup_movie']);
  // Owned Points Shop movies: listed, previewable from Steam, downloaded on use, removable.
  find(panel, el => el.attributes.get('aria-label') === 'Startup video picker').fire('click');
  assert.ok(panel.textContent.includes('Owned on Steam'));
  find(panel, el => el.tag === 'button' && el.textContent === 'Paddles · download').fire('click');
  assert.ok(find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Download and preview'));
  assert.ok(!find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Remove download'), 'nothing to remove yet');
  assert.ok(find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Use this video at startup').disabled);
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Download and preview').fire('click'); await flush(); await flush();
  assert.deepEqual(state.movieCalls.at(-1), ['download_startup_movie', {id:'owned:26962494458'}]);
  assert.equal(find(panel, el => el.tag === 'video').src, '/communityitemscache/startupmovies/26962494458_abc.webm');
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Close preview').fire('click');
  assert.equal(find(panel, el => el.className === 'fw-set-value').textContent, 'Clip', 'preview kept the prior selection');
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Use this video at startup').fire('click');
  await flush(); await flush();
  assert.deepEqual(state.movieCalls.at(-1), ['select_startup_movie', {id:'owned:26962494458'}]);
  assert.equal(find(panel, el => el.className === 'fw-set-value').textContent, 'Paddles', 'playing at startup');
  assert.ok(find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Use this video at startup').disabled, 'already in use');
  find(panel, el => el.attributes.get('aria-label') === 'Startup video picker').fire('click');
  assert.ok(find(panel, el => el.tag === 'button' && el.textContent === 'Paddles · current'));
  find(panel, el => el.attributes.get('aria-label') === 'Startup video picker').fire('click');
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Remove download').fire('click');
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Tap again to confirm: Remove download').fire('click'); await flush(); await flush();
  assert.deepEqual(state.movieCalls.at(-1), ['remove_startup_movie', {id:'owned:26962494458'}]);
  assert.equal(find(panel, el => el.className === 'fw-set-value').textContent, 'Steam default', 'playing at startup');
  assert.ok(find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Download and preview'), 'still owned, can download again');
  openTab(panel, 'customization:theme');
  find(panel, el => el.attributes.get('aria-label') === 'Apply Ember theme').fire('click');
  assert.equal(panel.style['--fw-theme-accent'], '#ffae70');
  assert.ok(!panel.textContent.includes('Restore Classic'));
  await flush(); await flush();
  assert.equal(state.config.modules.customization.theme, 'ember');
  const wide = find(panel, el => el.attributes.get('aria-label') === 'Apply System-Wide');
  assert.equal(wide.checked, false, 'System-Wide is opt-in');
  assert.ok(!panel.textContent.includes('Also recolor Steam and SteamVR menus'));
  wide.checked = true; wide.fire('change'); await flush(); await flush();
  assert.equal(state.config.modules.customization.system_wide, true);
  assert.equal(find(panel, el => el.attributes.get('aria-label') === 'Apply System-Wide').checked, true);
  assert.ok(!panel.textContent.includes('Steam and SteamVR use this theme on 9 surfaces'));
  const wideOff = find(panel, el => el.attributes.get('aria-label') === 'Apply System-Wide');
  wideOff.checked = false; wideOff.fire('change'); await flush(); await flush();
  assert.equal(state.config.modules.customization.system_wide, false);
  // Keyboard: Steam's keyboard in FrameWork colours, off until switched on, with a live preview.
  openTab(panel, 'customization:keyboard'); await flush();
  const keyboardPreview = find(panel, el => el.attributes.get('aria-label') === 'Keyboard preview');
  assert.ok(keyboardPreview, 'a preview');
  assert.equal(keyboardPreview.style['--kb-hi'], '#ffae70', 'the highlight follows the Ember accent');
  const keyboardSwitch = find(panel, el => el.attributes.get('aria-label') === 'Theme the Keyboard');
  assert.equal(keyboardSwitch.checked, false, 'opt-in');
  keyboardSwitch.checked = true; keyboardSwitch.fire('change'); await flush(); await flush();
  assert.equal(state.config.modules.customization.keyboard.enabled, true);
  find(find(panel, el => el.attributes.get('aria-label') === 'Key style'), el => el.textContent === 'Outline').fire('click'); await flush(); await flush();
  assert.equal(state.config.modules.customization.keyboard.style, 'outline');
  find(panel, el => el.attributes.get('aria-label') === 'Pick keyboard highlight color').fire('click'); await flush();
  find(panel, el => el.attributes.get('aria-label') === 'Choose color #ffffff').fire('click'); await flush(); await flush();
  assert.deepEqual(state.config.modules.customization.keyboard.colors, {highlight:'#ffffff'});
  assert.equal(find(panel, el => el.attributes.get('aria-label') === 'Keyboard preview').style['--kb-on-hi'], '#000', 'dark text on white');
  assert.match(panel.textContent, /Your color/);
  find(panel, el => el.tag === 'button' && el.textContent === 'Use Theme Color').fire('click'); await flush(); await flush();
  assert.deepEqual(state.config.modules.customization.keyboard.colors, {}, 'back to the theme');
  // The key pointed at and the key pressed: the highlight until chosen, each on its own.
  let kbPreview = find(panel, el => el.attributes.get('aria-label') === 'Keyboard preview');
  assert.equal(kbPreview.style['--kb-pressed'], '#ffae70', 'pressed follows the highlight');
  assert.match(panel.textContent, /Pressed key.*As highlight/);
  assert.ok(find(kbPreview, el => el.classList?.contains?.('fw-kb-pressed') && el.textContent === 'J'), 'a pressed key shows');
  find(panel, el => el.attributes.get('aria-label') === 'Pick keyboard pressed key color').fire('click'); await flush();
  find(panel, el => el.attributes.get('aria-label') === 'Choose color #000000').fire('click'); await flush(); await flush();
  assert.deepEqual(state.config.modules.customization.keyboard.colors, {pressed:'#000000'});
  kbPreview = find(panel, el => el.attributes.get('aria-label') === 'Keyboard preview');
  assert.equal(kbPreview.style['--kb-pressed'], '#000000');
  assert.equal(kbPreview.style['--kb-on-pressed'], '#fff', 'light text on black');
  assert.equal(kbPreview.style['--kb-hi'], '#ffae70', 'the pointed-at key keeps the highlight');
  find(panel, el => el.tag === 'button' && el.textContent === 'Use Highlight').fire('click'); await flush(); await flush();
  assert.deepEqual(state.config.modules.customization.keyboard.colors, {}, 'pressed follows the highlight again');
  find(panel, el => el.attributes.get('aria-label') === 'Pick keyboard pointed-at key color').fire('click'); await flush();
  find(panel, el => el.attributes.get('aria-label') === 'Choose color #ffffff').fire('click'); await flush(); await flush();
  assert.deepEqual(state.config.modules.customization.keyboard.colors, {hover:'#ffffff'});
  assert.equal(find(panel, el => el.attributes.get('aria-label') === 'Keyboard preview').style['--kb-hi'], '#ffffff');
  find(panel, el => el.tag === 'button' && el.textContent === 'Use Highlight').fire('click'); await flush(); await flush();
  find(panel, el => el.tag === 'button' && el.textContent === 'Done').fire('click'); await flush();
  openTab(panel, 'customization:theme'); await flush();
  find(panel, el => el.attributes.get('aria-label') === 'Edit selected theme').fire('click'); await flush();
  assert.ok(find(panel, el => el.attributes.get('aria-label') === 'Edit Themes'));
  // A built-in theme opens drafted (Ember is in use): its name is fixed and it cannot be deleted.
  assert.equal(find(panel, el => el.dataset?.fwKeyboardField === 'theme-name').value, 'Ember');
  assert.ok(find(panel, el => el.dataset?.fwKeyboardField === 'theme-name').disabled);
  assert.ok(!find(panel, el => el.attributes.get('aria-label') === 'Delete theme'));
  assert.ok(!find(panel, el => el.tag === 'button' && el.textContent === 'Reset to Default'), 'nothing to reset yet');
  // The colours are grouped by what they paint; the passthrough button is sized like the rest.
  const colorSection = title => find(panel, el => el.tag === 'section' && el.attributes.get('aria-label') === title);
  for (const [title, label] of [['FrameWork & SteamVR', 'Pick Accent color'], ['FrameWork controls', 'Pick Buttons color'],
    ['Keyboard', 'Pick keyboard highlight color'], ['Room View', 'Pick Passthrough color']]) {
    assert.ok(find(colorSection(title), el => el.attributes.get('aria-label') === label), label + ' in ' + title);
  }
  assert.equal(find(colorSection('Room View'), el => el.tag === 'button').className, 'fw-theme-color');
  find(colorSection('Keyboard'), el => el.attributes.get('aria-label') === 'Pick keyboard highlight color').fire('click');
  assert.ok(find(colorSection('Keyboard'), el => el.classList?.contains?.('fw-color-picker')), 'the picker opens in its section');
  find(panel, el => el.tag === 'button' && el.textContent === 'Done').fire('click');
  find(panel, el => el.attributes.get('aria-label') === 'Pick Passthrough color').fire('click');
  assert.ok(!find(panel, el => el.attributes.get('aria-label') === 'Brightness'), 'the passthrough tint is a hue alone');
  find(panel, el => el.attributes.get('aria-label') === 'Choose color #00ff00').fire('click');
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Save theme').fire('click'); await flush(); await flush();
  assert.equal(state.themes.find(item => item.id === 'ember').colors.passthrough, '#00ff00');
  // An edited built-in theme carries a mark, and Reset to Default (tapped twice) restores it.
  const emberCard = find(panel, el => el.attributes.get('aria-label') === 'Apply Ember theme');
  assert.ok(find(emberCard, el => el.attributes.get('aria-label') === 'Edited'), 'edited mark');
  assert.ok(!find(find(panel, el => el.attributes.get('aria-label') === 'Apply Classic theme'),
    el => el.attributes.get('aria-label') === 'Edited'));
  find(panel, el => el.tag === 'button' && el.textContent === 'Reset to Default').fire('click'); await flush();
  find(panel, el => el.tag === 'button' && el.textContent === 'Confirm Reset').fire('click'); await flush(); await flush();
  assert.equal(state.themes.find(item => item.id === 'ember').edited, false);
  assert.ok(!find(find(panel, el => el.attributes.get('aria-label') === 'Apply Ember theme'),
    el => el.attributes.get('aria-label') === 'Edited'));
  // Room: Match Tint to Theme shows the theme's tint and leads to the theme's editor.
  openTab(panel, 'customization:room'); await flush(); await flush();
  assert.ok(panel.textContent.includes('Match Tint to Theme') && !panel.textContent.includes('Match Tint to Content'));
  const match = find(panel, el => el.attributes.get('aria-label') === 'Match passthrough tint to theme');
  assert.equal(match.checked, false);
  assert.ok(find(panel, el => el.attributes.get('aria-label') === 'Change Passthrough Color'), 'its own colour while off');
  match.checked = true; match.fire('change'); await flush(); await flush();
  assert.equal(state.config.modules.customization.passthrough_theme, true);
  assert.ok(panel.textContent.includes('Ember sets the tint'));
  find(panel, el => el.attributes.get('aria-label') === "Edit the Ember theme's passthrough color").fire('click'); await flush();
  assert.equal(find(panel, el => el.dataset?.fwKeyboardField === 'theme-name').value, 'Ember');
  assert.ok(find(panel, el => el.attributes.get('aria-label') === 'Hue'), 'opens on the passthrough picker');
  find(panel, el => el.attributes.get('aria-label') === 'Close Edit Themes').fire('click'); await flush();
  openTab(panel, 'customization:theme');
  find(panel, el => el.attributes.get('aria-label') === 'Add theme').fire('click'); await flush();
  const themeName = find(panel, el => el.dataset?.fwKeyboardField === 'theme-name');
  themeName.value = 'Sunset'; themeName.fire('input');
  assert.ok(!find(panel, el => el.dataset?.fwKeyboardField === 'theme-accent'), 'no hex text field');
  find(panel, el => el.attributes.get('aria-label') === 'Pick Accent color').fire('click');
  const brightness = find(panel, el => el.attributes.get('aria-label') === 'Brightness');
  brightness.fire('pointerdown');
  brightness.value = 80; brightness.fire('input');
  assert.match(panel.style['--fw-theme-accent'], /^#[0-9a-f]{6}$/);
  // A changed state (an identical one is not rendered at all).
  window.FrameWorkUI.receiveState({...state, pushed:1}); await flush();
  assert.equal(find(panel, el => el.attributes.get('aria-label') === 'Brightness'), brightness,
    'a state push during a slider drag waits for the drag to end');
  brightness.fire('change');
  assert.notEqual(find(panel, el => el.attributes.get('aria-label') === 'Brightness'), brightness,
    'the held render runs once the drag ends');
  find(panel, el => el.attributes.get('aria-label') === 'Choose color #8e0b0b').fire('click');
  assert.equal(panel.style['--fw-theme-accent'], '#8e0b0b');
  assert.equal(find(panel, el => el.attributes.get('aria-label') === 'Choose color #8e0b0b').attributes.get('aria-pressed'),
    'true', 'the picker stays open on the chosen preset for fine-tuning');
  const nameField = find(panel, el => el.dataset?.fwKeyboardField === 'theme-name');
  nameField.value = '  '; nameField.fire('input');
  assert.ok(find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Save theme').disabled, 'a blank name cannot be saved');
  nameField.value = 'Sunset'; nameField.fire('input');
  assert.ok(!find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Save theme').disabled);
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Save theme').fire('click'); await flush(); await flush();
  assert.equal(state.config.modules.customization.profiles[0].name, 'Sunset');
  assert.equal(state.config.modules.customization.profiles[0].colors.accent, '#8e0b0b');
  find(panel, el => el.attributes.get('aria-label') === 'Apply Sunset theme').fire('click'); await flush(); await flush();
  assert.equal(state.config.modules.customization.theme, 'user_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa');
  find(panel, el => el.attributes.get('aria-label') === 'Edit selected theme').fire('click'); await flush();
  descendants(panel).filter(el => el.tag === 'button' && el.textContent === 'Sunset').at(-1).fire('click'); await flush();
  const rename = find(panel, el => el.dataset?.fwKeyboardField === 'theme-name');
  rename.value = 'Evening'; rename.fire('input');
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Save theme').fire('click'); await flush(); await flush();
  assert.equal(state.config.modules.customization.profiles[0].name, 'Evening');
  find(panel, el => el.attributes.get('aria-label') === 'Edit selected theme').fire('click'); await flush();
  descendants(panel).filter(el => el.tag === 'button' && el.textContent === 'Evening').at(-1).fire('click'); await flush();
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Delete theme').fire('click'); await flush();
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Tap again to confirm: Delete theme').fire('click'); await flush(); await flush();
  assert.equal(state.config.modules.customization.theme, 'classic');
  assert.equal(state.config.modules.customization.profiles.length, 0);
  find(panel, el => el.attributes.get('aria-label') === 'Apps').fire('click'); await flush();

  // Devices: paired devices with battery, a confirmed Forget, and a scan that stops on leaving.
  find(panel, el => el.attributes.get('aria-label') === 'Devices').fire('click'); await flush(); await flush();
  assert.ok(panel.textContent.includes('MX Keys'));
  assert.ok(panel.textContent.includes('Keyboard · Connected'));
  assert.ok(panel.textContent.includes('VR & Controllers'));
  assert.ok(panel.textContent.includes('Steam Frame ControllerVR controller · Right · Connected · 63%'));
  assert.ok(panel.textContent.includes('VR headset · Connected · 97%'));
  assert.ok(!panel.textContent.includes('Plugged in · not charging'), 'power state is an icon beside the battery meter');
  const headsetRow = find(panel, el => el.dataset?.fwDevice === 'vr-frame-H');
  assert.ok(find(headsetRow, el => el.className === 'fw-battery-meter'), 'devices use the battery meter');
  assert.ok(find(headsetRow, el => el.attributes.get('aria-label') === 'Plugged in, not charging'), 'plug with a check mark');
  assert.ok(!find(panel, el => el.attributes.get('aria-label') === 'Plugged in, charging'));
  assert.ok(panel.textContent.includes('Tracker · On PC · Connected · 18%'));
  assert.ok(panel.textContent.indexOf('VR & Controllers') < panel.textContent.indexOf('Bluetooth Devices'));
  const battery = find(panel, el => el.className?.includes?.('fw-battery-percent') && el.textContent === '15%');
  assert.ok(battery.className.includes('fw-low'), 'low battery is highlighted');
  find(panel, el => el.tag === 'button' && el.textContent === 'Disconnect').fire('click');
  await flush(); await flush();
  assert.deepEqual(btCalls.at(-1), ['device_action', {action:'disconnect', id:7}]);
  assert.ok(panel.textContent.includes('Not connected'));
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Forget MX Keys').fire('click');
  assert.ok(!btCalls.some(([a, arg]) => a === 'device_action' && arg.action === 'forget'), 'first press only asks');
  assert.ok(!panel.textContent.includes('Pro Controller'), 'nearby devices only while searching');
  const power = find(panel, el => el.attributes.get('aria-label') === 'Bluetooth');
  assert.equal(power.attributes.get('role'), 'switch');
  assert.ok(power.className.includes('fw-switch'), 'Bluetooth power is a slider switch');
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Search for devices').fire('click');
  await flush(); await flush();
  assert.ok(panel.textContent.includes('Pro Controller'));
  assert.ok(panel.textContent.includes('bHaptics sleeves · Left'));
  assert.ok(find(panel, el => el.className === 'fw-device fw-haptic'), 'bHaptics devices get their own styling');
  const searching = find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Stop searching');
  assert.equal(searching.attributes.get('aria-pressed'), 'true');
  assert.ok(searching.className.includes('fw-searching'));
  find(panel, el => el.tag === 'button' && el.textContent === 'Pair').fire('click');
  await flush(); await flush();
  assert.deepEqual(btCalls.at(-1), ['device_action', {action:'pair', id:9}]);
  find(panel, el => el.attributes.get('aria-label') === 'Cooling').fire('click'); await flush();
  assert.deepEqual(btCalls.at(-1), ['devices_scan', {enabled:false}], 'leaving Devices stops the search');
  find(panel, el => el.attributes.get('aria-label') === 'Devices').fire('click'); await flush(); await flush();
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Forget MX Keys').fire('click');
  find(panel, el => el.tag === 'button' && el.textContent === 'Forget' && el.className.includes('fw-danger')).fire('click');
  await flush(); await flush();
  assert.ok(panel.textContent.includes('No paired devices yet.'));

  // Settings: a stuck PC Desktop capture asks before restarting Steam on the PC.
  window.FrameWorkUI.openPage('manage');openTab(panel,'manage-general:streaming');await flush();await flush();
  const multi = find(panel, el => el.attributes.get('aria-label') === 'Multi-Link streaming');
  assert.equal(multi.checked, true);
  multi.checked = false; multi.fire('change'); await flush(); await flush();
  assert.deepEqual(btCalls.at(-1), ['set_vr_setting', {name:'multilink', value:false}]);
  assert.equal(find(panel, el => el.attributes.get('aria-label') === 'Multi-Link streaming').checked, false);
  assert.ok(panel.textContent.includes('Default'), 'foveated area starts at the default');
  find(panel, el => el.attributes.get('aria-label') === 'Foveated area: More area').fire('click');
  await flush(); await flush();
  assert.deepEqual(btCalls.at(-1), ['set_vr_setting', {name:'foveated_angle', value:2}]);
  assert.ok(panel.textContent.includes('+2°'));
  assert.ok(panel.textContent.includes('Sharpening strength'), 'strength shows while sharpening is on');
  // "Disable floor reflections" reads the opposite of SteamVR's enableLTCReflections.
  window.FrameWorkUI.openPage('tweaks');await flush();await flush();
  const floor = () => find(panel, el => el.attributes.get('aria-label') === 'Disable floor reflections');
  assert.equal(floor().checked, false, 'reflections on (SteamVR default): Disable is off');
  floor().checked = true; floor().fire('change'); await flush(); await flush();
  assert.deepEqual(btCalls.at(-1), ['set_vr_setting', {name:'floor_reflections', value:false}]);
  assert.equal(floor().checked, true);
  window.FrameWorkUI.openPage('manage');openTab(panel,'manage-general:eyes');await flush();await flush();
  find(panel, el => el.tag === 'button' && el.textContent === 'Left').fire('click');
  await flush(); await flush();
  assert.deepEqual(btCalls.at(-1), ['set_vr_setting', {name:'dominant_eye', value:0}]);
  assert.equal(find(panel, el => el.tag === 'button' && el.textContent === 'Left').attributes.get('aria-pressed'), 'true', 'current choice is selected');
  const allSwitches = root => { const out = []; (function walk(el) {
    if (el.tag === 'input' && el.type === 'checkbox') out.push(el); (el.children || []).forEach(walk); })(root); return out; };
  assert.ok(allSwitches(panel).length >= 2);
  for (const box of allSwitches(panel)) assert.equal(box.attributes.get('role'), 'switch',
    `${box.attributes.get('aria-label')} is a slider switch`);
  const eyes = find(panel, el => el.attributes.get('aria-label') === 'Eye tracking');
  eyes.checked = false; eyes.fire('change'); await flush(); await flush();
  assert.ok(!panel.textContent.includes('Dominant eye'), 'eye options hide while eye tracking is off');
  // Without a PC stream, streaming settings keep their values but cannot be changed.
  stream.active = false; stream.links = 0;
  find(panel, el => el.attributes.get('aria-label') === 'Apps').fire('click'); await flush();
  window.FrameWorkUI.openPage('manage');await flush();await flush();openTab(panel,'manage-general:streaming');
  assert.ok(panel.textContent.includes('Not streaming'));
  assert.ok(panel.textContent.includes('Start streaming from the PC to change this.'), 'locked rows say why');
  const lockedMulti = find(panel, el => el.attributes.get('aria-label') === 'Multi-Link streaming');
  assert.equal(lockedMulti.checked, false, 'shows the configured value');
  assert.ok(lockedMulti.disabled && lockedMulti.parent.parent.className.includes('fw-locked'));
  assert.ok(find(panel, el => el.attributes.get('aria-label') === 'Foveated sharpening').disabled);
  assert.ok(find(panel, el => el.attributes.get('aria-label') === 'Foveated area: More area').disabled);
  assert.ok(find(panel, el => el.tag === 'button' && el.textContent === 'Solid').disabled);
  openTab(panel,'manage-general:eyes');
  assert.ok(!find(panel, el => el.attributes.get('aria-label') === 'Eye tracking').disabled,
    "the Frame's own eye tracking stays editable");
  stream.active = true; stream.links = 2;
  find(panel, el => el.attributes.get('aria-label') === 'Apps').fire('click'); await flush();
  assert.ok(!panel.textContent.includes('PC Desktop capture is stuck'), 'the fix lives in Settings only');
  state.pc_desktop = {stuck:true}; window.FrameWorkUI.receiveState(state); await flush();
  assert.ok(find(panel, el => el.attributes.get('aria-label') === 'FrameWork settings: PC Desktop needs attention'),
    'Settings is marked while it is stuck');
  delete state.pc_desktop; window.FrameWorkUI.receiveState(state); await flush();
  window.FrameWorkUI.openPage('manage'); await flush(); await flush();
  assert.ok(panel.textContent.includes('PC Desktop capture is stuck'), 'Desktop Capture is in Settings → General');
  assert.equal(repairs, 0);
  find(panel, el => el.tag === 'button' && el.textContent === 'Restart Steam on PC').fire('click');
  assert.equal(repairs, 0, 'first press only asks');
  find(panel, el => el.tag === 'button' && el.textContent === 'Restart Steam').fire('click');
  await flush(); await flush();
  assert.equal(repairs, 1);
  assert.ok(panel.textContent.includes('Restarting Steam on the PC'));
  find(panel, el => el.attributes.get('aria-label') === 'Apps').fire('click');
  assert.ok(!headBar.textContent.includes('FrameWork'), 'no FrameWork title text');
  assert.ok(!panel.textContent.includes('+ Add to'));
  assert.ok(!panel.textContent.includes('←'));

  find(panel, el => el.attributes.get('aria-label') === 'Add app or folder').fire('click');
  assert.match(panel.textContent, /Add app/);
  assert.match(find(panel, el => el.attributes.get('aria-label') === 'Choose app').textContent, /Select App\.\.\./);
  assert.ok(find(panel, el => el.tag === 'button' && el.textContent === 'Add app').disabled);
  assert.ok(!panel.textContent.includes('Select icon from left bar'));
  find(panel, el => el.attributes.get('aria-label') === 'Choose app').fire('click');
  find(panel, el => el.attributes.get('aria-label') === 'Ignore Spare').fire('click');
  await flush();
  assert.deepEqual(state.config.modules.dock_folders.ignored_apps.map(item => item.key), ['overlay:spare']);
  assert.ok(!find(panel, el => el.dataset.fwChoice === 'overlay:spare'));
  assert.equal(panel.style.display, 'flex', 'ignoring an app keeps the panel open');
  assert.equal(find(panel, el => el.attributes.get('aria-label') === 'Choose app').getAttribute('aria-expanded'), 'true');
  assert.ok(find(panel, el => el.dataset.fwChoice === 'overlay:aux'), 'picker remains open for another choice');
  find(panel, el => el.attributes.get('aria-label') === 'Ignore Extra').fire('click');
  await flush();
  assert.deepEqual(state.config.modules.dock_folders.ignored_apps.map(item => item.key),
    ['overlay:spare','overlay:extra'], 'several apps can be ignored without reopening the picker');
  find(panel, el => el.dataset.fwChoice === 'overlay:aux').fire('click');
  const name = find(panel, el => el.tag === 'input' && el.placeholder === 'Optional display name');
  name.value = 'Aux'; name.fire('input');
  assert.ok(!descendants(panel).some(el => el.tag === 'select'), 'native panel cannot show select popups');
  const pick = (group, id) => {
    if (group === 'Location') find(panel, el => el.attributes.get('aria-label') === 'Choose destination').fire('click');
    find(find(panel, el => el.attributes.get('aria-label') === group),
      el => el.dataset.fwChoice === id).fire('click');
  };
  pick('Location', 'utilities');
  find(panel, el => el.tag === 'button' && el.textContent === 'Add app').fire('click');
  await flush();
  assert.equal(state.config.modules.dock_folders.folders[0].members[0].label, 'Aux');

  find(panel, el => el.attributes.get('aria-label') === 'Add app or folder').fire('click');
  assert.match(find(panel, el => el.attributes.get('aria-label') === 'Choose app').textContent, /Select App\.\.\./);
  find(panel, el => el.attributes.get('aria-label') === 'Choose app').fire('click');
  find(panel, el => el.dataset.fwChoice === 'overlay:perf').fire('click');
  pick('Location', '@panel');
  find(panel, el => el.tag === 'button' && el.textContent === 'Add app').fire('click');
  await flush();
  assert.equal(state.config.modules.dock_folders.root_members[0].label, 'Perf');
  const perfLaunch = find(panel, el => el.className === 'fw-tile-button' && el.textContent.includes('Perf'));
  assert.ok(perfLaunch); assert.ok(!descendants(panel).some(el => el.tag === 'button' && el.textContent === 'Open'));
  perfLaunch.fire('click'); await flush(); assert.deepEqual(opened, ['overlay:perf']);

  find(panel, el => el.attributes.get('aria-label') === 'Unlock layout').fire('click');
  assert.ok(find(panel, el => el.attributes.get('aria-label') === 'Edit Perf'), 'pencil shows without a long press');
  const perfTile = find(panel, el => el.dataset.fwKey === 'overlay:perf');
  assert.equal(perfTile.draggable, false, 'pointer drag only; HTML5 drag fails offscreen');
  perfTile.fire('pointerdown', {target:perfTile});
  assert.ok(holdTimer); holdTimer();
  assert.deepEqual(opened, ['overlay:perf']);
  const pencil = find(panel, el => el.attributes.get('aria-label') === 'Edit Perf');
  assert.ok(pencil); assert.equal(pencil.children[0].tag, 'svg');
  pencil.fire('click');
  find(panel, el => el.tag === 'button' && el.textContent === 'Choose icon').fire('click');
  await flush(); await flush();
  assert.equal(find(panel, el => el.attributes.get('aria-label') === 'huge is too large to use').disabled, true);
  find(panel, el => el.attributes.get('aria-label') === 'Use gauge').fire('click');
  await flush();
  assert.equal(state.config.modules.dock_folders.root_members[0].icon, 'abcdefabcdefabcdef12.png');
  assert.ok(descendants(panel).some(el => el.tag === 'img' && el.src === 'data:image/png;base64,AA=='),
    'saved custom icon replaces the app icon');
  const editName = find(panel, el => el.tag === 'input' && el.placeholder === 'Display name');
  editName.value = 'Performance'; editName.fire('input');
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Save name').fire('click');
  await flush();
  assert.equal(state.config.modules.dock_folders.root_members[0].label, 'Performance');

  const tile = find(panel, el => el.dataset.fwKey === 'overlay:perf');
  const folder = find(panel, el => el.className === 'fw-folder');
  hit = folder;
  tile.fire('pointerdown', {target:tile,clientX:0,clientY:0});
  document.fire('pointermove', {clientX:20,clientY:0});
  assert.ok(find(panel, el => el.className === 'fw-drag-hint').textContent.includes('Utilities'));
  assert.ok(folder.parent.classList.contains('fw-drop-into'), 'folder destination is highlighted');
  document.fire('pointerup', {clientX:20,clientY:0});
  await flush();
  assert.equal(state.config.modules.dock_folders.root_members.length, 0);
  assert.deepEqual(state.config.modules.dock_folders.folders[0].members.map(m => m.label), ['Aux','Performance']);
  const folderCount = find(panel, el => el.className === 'fw-folder-count');
  assert.equal(folderCount.textContent, '2');
  assert.ok(folderCount.parent.className.includes('fw-folder'), 'count is inside the folder bar');

  const movedTile = find(panel, el => el.dataset.fwKey === 'overlay:perf');
  hit = find(panel, el => el.dataset.fwKey === 'overlay:aux');
  movedTile.fire('pointerdown', {target:movedTile,clientX:0,clientY:0});
  document.fire('pointermove', {clientX:20,clientY:0});
  document.fire('pointerup', {clientX:20,clientY:0});
  await flush();
  assert.deepEqual(state.config.modules.dock_folders.folders[0].members.map(m => m.label), ['Performance','Aux']);

  const afterTile = find(panel, el => el.dataset.fwKey === 'overlay:perf');
  hit = find(panel, el => el.dataset.fwKey === 'overlay:aux');
  hit.getBoundingClientRect = () => ({left:0,width:20});
  afterTile.fire('pointerdown', {target:afterTile,clientX:0,clientY:0});
  document.fire('pointermove', {clientX:20,clientY:0});
  assert.ok(hit.classList.contains('fw-drop-after'), 'insertion marker follows pointer side');
  assert.match(find(panel, el => el.className === 'fw-drag-hint').textContent, /after Aux/);
  document.fire('pointerup', {clientX:20,clientY:0});
  await flush();
  assert.deepEqual(state.config.modules.dock_folders.folders[0].members.map(m => m.label), ['Aux','Performance']);

  find(panel, el => el.attributes.get('aria-label') === 'FrameWork settings').fire('click'); openTab(panel, 'manage:general');
  openTab(panel,'manage:panel');
  const smallIcons = find(panel, el => el.attributes.get('aria-label') === 'Small icons');
  assert.equal(smallIcons.textContent, 'S');
  smallIcons.fire('click'); await flush();
  assert.equal(state.config.modules.dock_folders.icon_size, 'small');
  assert.equal(panel.style['--fw-tile-min'], '70px');
  assert.equal(panel.style['--fw-tile-icon'], '28px');
  assert.equal(panel.style['--fw-rail-icon'], '27px');
  openTab(panel,'panel:behavior');
  assert.ok(panel.textContent.includes('Ignored Apps'), 'Apps is under Panel → Behavior');
  assert.ok(!find(panel, el => el.attributes.get('aria-label') === 'Restore Spare'), 'ignored list starts collapsed');
  const ignoredToggle = () => find(panel, el => el.attributes.get('aria-label') === 'Ignored Apps');
  assert.equal(ignoredToggle().getAttribute('aria-expanded'), 'false');
  assert.equal(ignoredToggle().parentNode.children[0], ignoredToggle(), 'the chevron precedes the label');
  assert.ok(ignoredToggle().children[0].classList.contains('fw-chevron-side'));
  assert.equal(ignoredToggle().textContent, '');
  ignoredToggle().fire('click');
  assert.equal(ignoredToggle().getAttribute('aria-expanded'), 'true');
  ignoredToggle().parentNode.children[1].fire('click');
  assert.equal(ignoredToggle().getAttribute('aria-expanded'), 'false');
  ignoredToggle().fire('click');
  const restore = find(panel, el => el.attributes.get('aria-label') === 'Restore Spare');
  assert.ok(restore.className.includes('fw-restore'), 'Restore has its own full-width style');
  restore.fire('click');
  await flush();
  find(panel, el => el.attributes.get('aria-label') === 'Restore Extra').fire('click');
  await flush();
  assert.equal(state.config.modules.dock_folders.ignored_apps.length, 0);
  assert.ok(!panel.textContent.includes('Save name'));
  const checkbox = find(panel, el => el.attributes.get('aria-label') === 'Hide assigned original icons');
  checkbox.checked = true; checkbox.fire('change'); await flush();
  assert.equal(state.config.modules.dock_folders.hide_grouped_icons, true);
  find(panel, el => el.attributes.get('aria-label') === 'Cooling').fire('click');
  await flush();
  find(panel, el => el.attributes.get('aria-label') === 'Choose Cooling profile').fire('click');
  find(panel, el => el.tag === 'button' && el.textContent === 'Full').fire('click');
  await flush();
  assert.equal(state.config.modules.cooling.profile, 'full');
  // Fan profiles are named: "+ New Profile" opens the curve editor, the floppy disk saves it.
  find(panel, el => el.attributes.get('aria-label') === 'Choose Cooling profile').fire('click');
  assert.ok(!find(panel, el => el.tag === 'button' && el.textContent === 'Custom'), 'no unnamed Custom entry');
  find(panel, el => el.tag === 'button' && el.textContent === '+ New Profile').fire('click');
  await flush();
  assert.equal(state.config.modules.cooling.profile, 'full', 'nothing changes until the new profile is saved');
  const curvePlot = find(panel, el => el.attributes.get('aria-label') === 'Fan speed curve');
  assert.ok(curvePlot);
  assert.deepEqual(descendants(curvePlot).filter(el => el.attributes.get('data-fw-guide')).map(el => el.attributes.get('data-fw-guide')),
    ['40', '55', '70', '80', '90'], 'a dotted guide at every temperature the curve is set at');
  assert.ok(descendants(curvePlot).filter(el => el.attributes.get('data-fw-guide')).every(el => el.attributes.get('stroke-dasharray')));
  assert.match(panel.textContent, /Fan output \(% of max\)/);
  assert.match(panel.textContent, /31%/);
  assert.ok(!panel.textContent.includes('PWM'), 'no raw temperature and PWM line under the picker');
  const saveProfile = () => find(panel, el => el.attributes.get('aria-label') === 'Save fan profile');
  assert.ok(saveProfile().disabled, 'a profile needs a name');
  const profileName = find(panel, el => el.dataset?.fwKeyboardField === 'cooling-profile-name');
  profileName.value = 'Night'; profileName.fire('input');
  assert.ok(!saveProfile().disabled);
  const coolingContent = find(panel, el => el.className === 'fw-content');
  const curveButton = find(panel, el => el.attributes.get('aria-label') === 'Increase fan output at 40 degrees');
  coolingContent.scrollTop = 180;
  coolingTick(); await flush();
  assert.equal(find(panel, el => el.className === 'fw-content'), coolingContent, 'sensor poll keeps the page');
  assert.equal(coolingContent.scrollTop, 180, 'sensor poll keeps the scroll position');
  assert.equal(find(panel, el => el.attributes.get('aria-label') === 'Increase fan output at 40 degrees'), curveButton,
    'sensor poll keeps the curve controls');
  assert.ok(!descendants(panel).some(el => el.tag === 'select'), 'native Cooling picker stays inside the panel');
  find(panel, el => el.attributes.get('aria-label') === 'Increase fan output at 40 degrees').fire('click');
  saveProfile().fire('click');
  await flush();
  assert.equal(state.config.modules.cooling.custom_curve[0][1], 31);
  assert.deepEqual(state.config.modules.cooling.saved_profiles.map(profile => profile.name), ['Night']);
  assert.equal(state.config.modules.cooling.active_profile, 'profile1');
  assert.match(find(panel, el => el.attributes.get('aria-label') === 'Choose Cooling profile').textContent, /^Profile: Night/);
  find(panel, el => el.attributes.get('aria-label') === 'Choose Cooling profile').fire('click');
  find(panel, el => el.tag === 'button' && el.textContent === 'Quiet').fire('click'); await flush();
  find(panel, el => el.attributes.get('aria-label') === 'Choose Cooling profile').fire('click');
  find(panel, el => el.tag === 'button' && el.textContent === 'Night').fire('click'); await flush();
  assert.equal(state.config.modules.cooling.active_profile, 'profile1', 'a saved profile is chosen by name');
  // Chosen, it is shown, not edited: its curve under the status, no name box until the pencil.
  assert.ok(!find(panel, el => el.dataset?.fwKeyboardField === 'cooling-profile-name'), 'no name box outside editing');
  const live = find(panel, el => el.className === 'fw-cooling-live');
  assert.equal(live.children[1].attributes.get('aria-label'), 'Fan speed curve', 'the curve sits right under the status');
  assert.ok(!find(panel, el => el.attributes.get('aria-label') === 'Remove fan profile Night'));
  find(panel, el => el.attributes.get('aria-label') === 'Edit Night').fire('click'); await flush();
  assert.equal(find(panel, el => el.dataset?.fwKeyboardField === 'cooling-profile-name').value, 'Night', 'the pencil edits and renames');
  find(panel, el => el.attributes.get('aria-label') === 'Remove fan profile Night').fire('click');
  assert.equal(state.config.modules.cooling.saved_profiles.length, 1, 'the first tap only arms the trash button');
  find(panel, el => el.attributes.get('aria-label') === 'Tap again to confirm: Remove fan profile Night').fire('click');
  await flush();
  assert.equal(state.config.modules.cooling.saved_profiles.length, 0);
  assert.equal(state.config.modules.cooling.profile, 'stock');
  find(panel, el => el.attributes.get('aria-label') === 'Diagnostics').fire('click');
  await flush();
  const diagnosticsHead = find(panel, el => el.classList.contains('fw-diagnostics-head'));
  assert.equal(diagnosticsHead.children[1].textContent,
    `Updated: ${new Date(1000 * 1000).toLocaleTimeString()}`);
  assert.ok(find(panel, el => el.className === 'fw-home-divider'), 'module title has a divider');
  assert.ok(!panel.textContent.includes('Sources:'));
  assert.ok(find(panel, el => el.dataset.fwComponent === 'framework.status'));
  assert.match(panel.textContent, /76%/);
  assert.ok(find(panel, el => el.dataset.fwComponent === 'framework.connection.stream'));
  assert.match(panel.textContent, /System disk free/);
  assert.match(panel.textContent, /User disk free/);
  assert.match(panel.textContent, /891.3 \/ 928.5 GiB/);
  assert.match(panel.textContent, /GPU load/);
  assert.match(panel.textContent, /Wireless AdapterConnected · Excellent/);
  assert.match(panel.textContent, /Wi-Fi Connection loss · ping0% · 11.2 ms/);
  assert.match(panel.textContent, /Signal-41 dBm · 5 GHz \(5500 MHz\)/);
  const cards = [];
  (function walk(el) { if (el.className === 'fw-card') cards.push(el); (el.children || []).forEach(walk); })(panel);
  assert.deepEqual(cards.map(el => el.dataset.fwComponent), ['framework.status', 'framework.conflicts',
    'framework.connection.stream', 'framework.connection.wifi', 'framework.connection.bridges', 'framework.connection.health'],
    'every Diagnostics section is its own collapsible card');
  for (const card of cards) {
    const [mark, title] = card.children[0].children;
    assert.ok(mark.classList.contains('fw-chevron-side'));
    assert.ok(mark.classList.contains('fw-open'));
    assert.equal(title.className, 'fw-card-title');
  }
  find(panel, el => el.attributes.get('aria-label') === 'Collapse Compatibility').fire('click');
  assert.ok(!panel.textContent.includes('Other fan override'), 'a collapsed card hides its rows');
  assert.ok(!find(panel, el => el.getAttribute('aria-label') === 'Expand Compatibility').children[0].classList.contains('fw-open'));
  diagnosticsTick(); await flush();
  assert.ok(!panel.textContent.includes('Other fan override'), 'a refresh keeps the card collapsed');
  find(panel, el => el.attributes.get('aria-label') === 'Expand Compatibility').fire('click');
  assert.match(panel.textContent, /Compatibility/);
  assert.match(panel.textContent, /Other fan overrideFan service has another drop-in/);
  assert.equal((panel.textContent.match(/Wireless Adapter/g) || []).length, 2, 'each link appears once plus its loss · ping row');
  assert.ok(panel.textContent.indexOf('PC Streaming') < panel.textContent.indexOf('Frame Wi-Fi'));
  assert.ok(panel.textContent.indexOf('Frame Wi-Fi') < panel.textContent.indexOf('Recent Events'));
  assert.ok(find(panel, el => el.dataset.fwComponent === 'framework.connection.health'));
  assert.match(panel.textContent, /Streaming with issues/);
  assert.match(panel.textContent, /Wi-Fi Connection packet loss 2% \(×3\)/);
  assert.match(panel.textContent, /Nearby: Wi-Fi · Wi-Fi roamed to another access point \(5 GHz\) \(-4s\)/);
  find(panel, el => el.tag === 'button' && el.textContent === 'Clear history').fire('click');
  await flush();
  assert.equal(clears, 1);
  assert.match(panel.textContent, /No connection events recorded yet/);
  const diagnosticsContent = find(panel, el => el.className === 'fw-content');
  const heldCard = find(panel, el => el.attributes.get('aria-label') === 'Collapse System Status');
  diagnosticsContent.scrollTop = 220;
  diagnosticsTick(); await flush();
  assert.equal(find(panel, el => el.className === 'fw-content'), diagnosticsContent);
  assert.equal(diagnosticsContent.scrollTop, 220);
  assert.equal(find(panel, el => el.attributes.get('aria-label') === 'Collapse System Status'), heldCard);
  find(panel, el => el.attributes.get('aria-label') === 'FrameWork settings').fire('click'); openTab(panel, 'manage:bar');
  const stripToggle = find(panel, el => el.attributes.get('aria-label') === 'Enable Command Bar module');
  stripToggle.checked = false; stripToggle.fire('change');
  assert.equal(stripToggle.disabled, true);
  assert.equal(stripToggle.attributes.get('aria-busy'), 'true');
  assert.doesNotMatch(panel.textContent, /Disabling…/);
  await flush();
  assert.ok(!find(panel, el => el.dataset?.fwComponent === 'framework.control_strip'), 'turning it off removes the strip');
  assert.equal(panel.children[0].className, 'fw-body', 'the panel takes back the space');
  const stripBack = find(panel, el => el.attributes.get('aria-label') === 'Enable Command Bar module');
  deferBarChange = true;
  stripBack.checked = true; stripBack.fire('change');
  assert.equal(stripBack.checked, true);
  assert.doesNotMatch(panel.textContent, /Enabling…/);
  showSwitchProgress();
  assert.match(panel.textContent, /Enabling…/);
  barReply();
  await flush();
  deferBarChange = false;
  assert.doesNotMatch(panel.textContent, /Enabling…/);
  assert.equal(find(panel, el => el.attributes.get('aria-label') === 'Enable Command Bar module').disabled, false);
  assert.ok(find(panel, el => el.className === 'fw-switch-progress' && el.textContent === 'On'));
  clearSwitchProgress();
  assert.ok(!find(panel, el => el.className === 'fw-switch-progress' && el.textContent));
  for (const box of allSwitches(panel)) assert.equal(box.attributes.get('role'), 'switch',
    `${box.attributes.get('aria-label')} is a slider switch`);
  openTab(panel, 'manage:general');
  openTab(panel,'manage-system:modules');
  const appsToggle = find(panel, el => el.attributes.get('aria-label') === 'Enable Apps module');
  assert.ok(appsToggle);
  appsToggle.checked = false; appsToggle.fire('change'); await flush();
  assert.ok(!find(panel, el => el.attributes.get('aria-label') === 'Apps'));
  assert.ok(find(panel, el => el.attributes.get('aria-label') === 'FrameWork settings'));
  const reenable = find(panel, el => el.attributes.get('aria-label') === 'Enable Apps module');
  reenable.checked = true; reenable.fire('change'); await flush();
  assert.ok(find(panel, el => el.attributes.get('aria-label') === 'Apps'));
  for (const label of ['Apps','Cooling','Diagnostics','Devices','Monitors','Customization','Capture','Playspaces']) {
    openTab(panel,'manage-system:modules');
    const toggle = find(panel, el => el.attributes.get('aria-label') === `Enable ${label} module`);
    toggle.checked = false; toggle.fire('change'); await flush();
  }
  assert.equal(find(panel, el => el.className === 'fw-rail').children.map(el => el.attributes.get('aria-label')).filter(Boolean).join(), 'FrameWork settings',
    'Settings remains in the rail when every optional page is disabled');
  find(panel, el => el.attributes.get('aria-label') === 'Close Settings module').fire('click');
  assert.equal(panel.style.display, 'flex');
  assert.ok(find(panel, el => el.className === 'fw-rail'));
  assert.ok(stripCard());
  window.FrameWorkUI.toggleMenu();
  assert.equal(panel.style.display, 'none');
  window.FrameWorkUI.toggleMenu(); await flush();
  assert.ok(find(panel, el => el.classList?.contains('fw-module-closed')), 'it reopens collapsed, as it was left');
  find(panel, el => el.attributes.get('aria-label') === 'FrameWork settings').fire('click'); await flush();
  openTab(panel,'manage-system:modules');
  assert.ok(find(panel, el => el.attributes.get('aria-label') === 'Enable Apps module'),
    'Settings (the only module left) opens so disabled modules can be restored');
  window.FrameWorkUI.dispose();
});

test('closed launch-menu programs stay launchable and appear in Add; aliased windows do not', async () => {
  const head = new Element('head'); const body = new Element('body');
  const document = {head, body, createElement: tag => new Element(tag), createElementNS: (_,tag) => new Element(tag),
    addEventListener() {}, removeEventListener() {}, elementFromPoint() { return null; }};
  const prog = 'program:/home/steamos/.local/share/applications/org.chromium.Chromium.desktop';
  const state = {config:{modules:{dock_folders:{enabled:true,hide_grouped_icons:true,
      root_members:[{key:prog,label:'Chromium'}],folders:[]}}},
    candidates:[{key:'overlay:gamescope.gamescope-0.window.7',label:'New Tab - Chromium',icon:''}],
    programs:[{key:prog,label:'Chromium',icon:'data:image/png;base64,AAAA'},
      {key:'program:/x/desktop.desktop',label:'SteamOS Desktop',icon:''}],
    aliases:{'overlay:gamescope.gamescope-0.window.7':prog}, running:{[prog]:2}, recovered:false};
  const opened = [], closed = [];
  const window = {frameworkCall(payload) {
    const req = JSON.parse(payload);
    if (req.action === 'activate_member') opened.push(req.arg.key);
    if (req.action === 'close_member') closed.push(req.arg.key);
    queueMicrotask(() => window.FrameWorkUI?.receive(req.id, {ok:true,value:state}));
  }};
  vm.runInNewContext(source, {window,document,setInterval:() => 1,clearInterval:() => {},
    setTimeout:() => 1,clearTimeout:() => {},Date,Math});
  await flush();
  const panel = body.children.find(child => child.id === 'framework-main');
  window.FrameWorkUI.toggleMenu(); await flush();
  find(panel, el => el.attributes?.get('aria-label') === 'Apps').fire('click'); await flush();
  assert.ok(find(panel, el => el.className === 'fw-running'), 'running program is marked');
  assert.equal(find(panel, el => el.className === 'fw-count').textContent, '2');
  find(panel, el => el.attributes.get('aria-label') === 'Close Chromium').fire('click'); await flush();
  assert.deepEqual(closed, [prog]);
  // Close the app: its window disappears, but the tile keeps its icon and still launches.
  state.candidates = []; state.aliases = {}; state.running = {};
  window.FrameWorkUI.receiveState(state); await flush();
  const launch = find(panel, el => el.className === 'fw-tile-button' && el.textContent.includes('Chromium'));
  assert.ok(!launch.disabled);
  assert.ok(!find(panel, el => el.attributes.get('aria-label') === 'Close Chromium'), 'closed apps have no close button');
  assert.ok(find(launch, el => el.tag === 'img' && String(el.src).startsWith('data:image/png')));
  launch.fire('click'); await flush();
  assert.deepEqual(opened, [prog]);
  find(panel, el => el.attributes.get('aria-label') === 'Add app or folder').fire('click');
  find(panel, el => el.attributes.get('aria-label') === 'Choose app').fire('click');
  const list = find(panel, el => el.attributes.get('aria-label') === 'Available apps');
  assert.deepEqual(descendants(list).filter(el => el.dataset.fwChoice).map(el => el.dataset.fwChoice),
    ['program:/x/desktop.desktop']);
  assert.equal(list.children[0].textContent, 'Select App...');
});

test('settings controls, state indicators, and exit confirmation', async () => {
  const head = new Element('head'); const body = new Element('body');
  const document = {head, body, createElement: tag => new Element(tag), createElementNS: (_,tag) => new Element(tag),
    addEventListener() {}, removeEventListener() {}};
  const state = {config:{modules:{cooling:{enabled:true},dock_folders:{enabled:true,hide_grouped_icons:false,sound_enabled:true,
    root_members:[],folders:[{id:'utilities',name:'Utilities',members:[]}]}}}, recovered:false};
  const zooms = []; let resets = 0, exits = 0, tones = 0, liveCooling = {};
  class AudioContext {
    currentTime = 0; destination = {};
    resume() { return Promise.resolve(); }
    createOscillator() { return {frequency:{value:0},connect() {},start() { tones++; },stop() {}}; }
    createGain() { return {gain:{setValueAtTime() {},exponentialRampToValueAtTime() {}},connect() {}}; }
  }
  const native = {attached:true, attach() {}, zoom: factor => zooms.push(factor), zoomTo: value => zooms.push(value),
    zoomLevel:0.81, reset: () => resets++};
  const window = {frameworkPanel:native, AudioContext, frameworkCall(payload) {
    const req = JSON.parse(payload);
    if (req.action === 'exit_framework') exits++;
    if (req.action === 'set_sounds') state.config.modules.dock_folders.sound_enabled = req.arg.enabled;
    if (req.action === 'set_module_enabled') state.config.modules.cooling.enabled = req.arg.enabled;
    const reading = {stock_service:'active',stock_control:true,override_present:false,
      rpm_estimate:3325,pwm:30,fan_alarm:0,
      hottest:{sensor:'cpu7_middle_thermal',celsius:55.7},temperatures_c:{cpu7_middle_thermal:55.7}, ...liveCooling};
    queueMicrotask(() => window.FrameWorkUI?.receive(req.id,
      {ok:true,value:req.action === 'cooling_status' ? reading : state}));
  }};
  vm.runInNewContext(source, {window,document,setInterval:() => 1,clearInterval:() => {},
    setTimeout:() => 1,clearTimeout:() => {},Date,Math});
  await flush();
  const panel = body.children.find(child => child.id === 'framework-main');
  window.FrameWorkUI.toggleMenu(); await flush();
  const byLabel = label => find(panel, el => el.attributes.get('aria-label') === label);
  byLabel('Apps').fire('click'); await flush();
  assert.equal(byLabel('Unlock layout').attributes.get('aria-pressed'), 'true');
  assert.equal(byLabel('Detach from the active window').attributes.get('aria-pressed'), 'true');
  // Docking is on the navigation rail, just above Settings, not on the Command Bar.
  const rail = find(panel, el => el.tag === 'nav');
  const railLabels = rail.children.map(el => el.attributes.get('aria-label'));
  assert.deepEqual(railLabels.slice(-2), ['Detach from the active window', 'FrameWork settings']);
  assert.equal(rail.children.at(-3).className, 'fw-rail-break fw-rail-bottom', 'a break above Dock');
  byLabel('Cooling').fire('click'); await flush();
  assert.match(panel.textContent, /Cooling/);
  assert.match(panel.textContent, /Stock cooling is active/);
  assert.match(panel.textContent, /3,325 RPM/);
  // The status names the profile the controller runs, with its curve right under it.
  Object.assign(state.config.modules.cooling, {profile:'quiet'}); window.FrameWorkUI.receiveState(state); await flush();
  liveCooling = {framework_controller:true, controller_mode:'custom', stock_control:false,
    profile_curves:{quiet:[[40,30],[55,32],[70,48],[80,78],[90,98]]}};
  byLabel('Apps').fire('click'); await flush(); byLabel('Cooling').fire('click'); await flush(); await flush();
  assert.match(panel.textContent, /Quiet cooling is active/);
  assert.ok(byLabel('Fan speed curve'), 'a built-in profile shows its curve');
  assert.ok(byLabel('Edit a copy of Quiet'), 'a built-in profile is edited as a copy');
  liveCooling = {}; Object.assign(state.config.modules.cooling, {profile:'stock'}); window.FrameWorkUI.receiveState(state); await flush();
  byLabel('Apps').fire('click'); await flush(); byLabel('Cooling').fire('click'); await flush(); await flush();
  assert.equal(byLabel('Cooling').attributes.get('aria-current'), 'page');
  byLabel('FrameWork settings').fire('click'); openTab(panel, 'manage:general');
  openTab(panel,'manage-system:modules');
  const moduleToggle = byLabel('Enable Cooling module');
  moduleToggle.checked = false; moduleToggle.fire('change'); await flush();
  assert.ok(!byLabel('Cooling'), 'disabled module leaves the rail');
  const moduleEnable = byLabel('Enable Cooling module');
  moduleEnable.checked = true; moduleEnable.fire('change'); await flush();
  assert.ok(byLabel('Cooling'), 'module can be enabled from Settings');
  assert.ok(tones > 0, 'tab produces a sound');
  openTab(panel,'manage-general:interface');
  const sounds = byLabel('Interface sounds');
  assert.ok(sounds.checked);
  sounds.checked = false; sounds.fire('change'); await flush();
  const quiet = tones;
  byLabel('Apps').fire('click');
  byLabel('FrameWork settings').fire('click'); openTab(panel, 'manage:general');
  assert.equal(tones, quiet, 'tabs stay silent when sounds are off');
  const enableSounds = byLabel('Interface sounds');
  enableSounds.checked = true; enableSounds.fire('change'); await flush();
  assert.ok(tones > quiet, 'enabling sounds gives confirmation');
  assert.ok(!find(panel, el => el.tag === 'button' && el.textContent === 'Rename'));
  assert.ok(!find(panel, el => el.tag === 'button' && el.textContent === 'Delete'));
  assert.ok(!find(panel, el => el.attributes.get('aria-label') === 'Choose folder'));
  assert.ok(!byLabel('Create folder'));
  assert.ok(!panel.textContent.includes('Hold the bar at the top centre'));
  openTab(panel,'manage:panel'); openTab(panel,'panel:fit');
  assert.ok(panel.textContent.includes('Text Size'));
  assert.ok(!panel.textContent.includes('T  Text size'));
  assert.ok(!panel.textContent.includes('Panel Larger'));
  assert.ok(!panel.textContent.includes('Panel Smaller'));
  // Text Size: S/M/L in the Interface section; the panel's current magnification is pressed.
  assert.equal(byLabel('Medium text').attributes.get('aria-pressed'), 'true');
  assert.equal(byLabel('Medium text').dataset.fwTextSize, 'medium');
  byLabel('Small text').fire('click'); byLabel('Large text').fire('click');
  assert.deepEqual(zooms, [0.70,0.96]);
  assert.ok(!byLabel('Decrease text size') && !byLabel('Increase text size'), 'no step buttons');
  // Settings is in tabs: the panel's text size under Panel → Fit, its icon size under Buttons,
  // the bar's sizes under Bar → Fit.
  assert.ok(find(find(panel, el => el.dataset?.fwGroup === 'Text'), el => el.attributes.get('aria-label') === 'Text Size'));
  openTab(panel,'panel:buttons');
  assert.ok(find(find(panel, el => el.dataset?.fwGroup === 'Icons'), el => el.attributes.get('aria-label') === 'Icon Size'));
  openTab(panel, 'manage:bar'); openTab(panel, 'bar:fit');
  const barGroup = find(panel, el => el.dataset?.fwGroup === 'Sizes');
  for (const label of ['Clock Size', 'Battery Size'])
    assert.ok(find(barGroup, el => el.attributes.get('aria-label') === label), label + ' is with the Command Bar');
  openTab(panel,'manage:panel'); openTab(panel,'panel:fit');
  find(panel, el => el.tag === 'button' && el.textContent === 'Reset Panel').fire('click');
  assert.equal(resets, 1);
  openTab(panel, 'manage-system:about');
  find(panel, el => el.tag === 'button' && el.textContent === 'Exit FrameWork').fire('click');
  assert.ok(byLabel('Exit FrameWork?'));
  // Over the panel body (what the headset shows), not the whole page.
  assert.equal(byLabel('Exit FrameWork?').parentNode.parentNode.className, 'fw-body');
  find(panel, el => el.tag === 'button' && el.textContent === 'Cancel').fire('click');
  assert.equal(exits, 0);
  find(panel, el => el.tag === 'button' && el.textContent === 'Exit FrameWork').fire('click');
  find(panel, el => el.tag === 'button' && el.textContent === 'Exit').fire('click');
  await flush();
  assert.equal(exits, 1);
  window.FrameWorkUI.dispose();
});

test('plus creates folders, unlocked folders rename and reorder, and trash removes tiles', async () => {
  const head = new Element('head'); const body = new Element('body');
  let hit = null, panel;
  const handlers = new Map();
  const document = {head, body, createElement: tag => new Element(tag), createElementNS: (_,tag) => new Element(tag),
    addEventListener(name, handler) { handlers.set(name, handler); }, removeEventListener(name) { handlers.delete(name); },
    elementFromPoint() { return hit?.dataset.fwTrash && !panel.classList.contains('fw-drag-active') ? null : hit; },
    fire(name, extra = {}) { handlers.get(name)?.({clientX:0,clientY:0,target:hit,...extra}); }};
  const state = {config:{modules:{dock_folders:{enabled:true,hide_grouped_icons:true,
    root_members:[{key:'overlay:perf',label:'Perf'}],folders:[{id:'utilities',name:'Utilities',members:[]}]}}},
    candidates:[{key:'overlay:perf',label:'Perf',icon:''}],recovered:false};
  const actions = [];
  const window = {frameworkCall(payload) {
    const req = JSON.parse(payload); actions.push(req.action);
    const folders = state.config.modules.dock_folders.folders;
    if (req.action === 'create_folder') folders.push({id:'new_folder',name:req.arg.name,members:[]});
    if (req.action === 'set_folder_open') {
      const dockConf = state.config.modules.dock_folders;
      const others = (dockConf.open_folders || []).filter(id => id !== req.arg.folder_id);
      dockConf.open_folders = req.arg.open ? [...others, req.arg.folder_id] : others;
    }
    if (req.action === 'rename_folder') folders.find(f => f.id === req.arg.folder_id).name = req.arg.name;
    if (req.action === 'delete_folder') folders.splice(folders.findIndex(f => f.id === req.arg.folder_id), 1);
    if (req.action === 'reorder_folder') {
      const index = folders.findIndex(f => f.id === req.arg.folder_id);
      const [moving] = folders.splice(index, 1);
      const before = folders.findIndex(f => f.id === req.arg.before_folder_id);
      folders.splice(before < 0 ? folders.length : before, 0, moving);
    }
    if (req.action === 'remove_member') {
      const target = req.arg.folder_id === '@panel' ? state.config.modules.dock_folders.root_members :
        folders.find(f => f.id === req.arg.folder_id).members;
      target.splice(target.findIndex(m => m.key === req.arg.key), 1);
    }
    queueMicrotask(() => window.FrameWorkUI?.receive(req.id, {ok:true,value:state}));
  }};
  vm.runInNewContext(source, {window,document,setInterval:() => 1,clearInterval:() => {},
    setTimeout:() => 1,clearTimeout:() => {},Date,Math});
  await flush();
  panel = body.children.find(child => child.id === 'framework-main');
  window.FrameWorkUI.toggleMenu(); await flush();
  const byLabel = label => find(panel, el => el.attributes.get('aria-label') === label);
  byLabel('Apps').fire('click'); await flush();
  byLabel('Add app or folder').fire('click');
  const addType = byLabel('Add type');
  find(addType, el => el.dataset.fwChoice === 'folder').fire('click');
  const name = find(panel, el => el.tag === 'input' && el.placeholder === 'Folder name');
  name.value = 'Games'; name.fire('input');
  find(panel, el => el.tag === 'button' && el.textContent === 'Create folder').fire('click');
  await flush();
  assert.deepEqual(state.config.modules.dock_folders.folders.map(f => f.name), ['Utilities','Games']);
  // Folders open independently, and which are open is saved in the Frame's settings.
  const folderBar = label => find(panel, el => el.className === 'fw-folder' && el.textContent.includes(label));
  const openStates = () => descendants(panel).filter(el => el.className === 'fw-folder').map(el => el.attributes.get('aria-expanded'));
  assert.deepEqual(state.config.modules.dock_folders.open_folders, ['new_folder'], 'a new folder opens');
  folderBar('Utilities').fire('click'); await flush();
  assert.deepEqual(openStates(), ['true', 'true'], 'two folders open at once');
  assert.deepEqual(state.config.modules.dock_folders.open_folders, ['new_folder', 'utilities']);
  folderBar('Utilities').fire('click'); await flush();
  assert.deepEqual(openStates(), ['false', 'true']);
  assert.equal(actions.filter(action => action === 'set_folder_open').length, 3);
  byLabel('FrameWork settings').fire('click');
  assert.ok(!find(panel, el => el.tag === 'input' && el.placeholder === 'New folder name'));
  byLabel('Apps').fire('click');
  byLabel('Unlock layout').fire('click');
  byLabel('Folder settings for Games').fire('click');
  assert.ok(byLabel('Remove folder Games'), 'removing is a trash button');
  byLabel('Remove folder Games').fire('click');
  assert.ok(byLabel('Remove folder Games?'));
  find(panel, el => el.tag === 'button' && el.textContent === 'Cancel').fire('click');
  assert.ok(!actions.includes('delete_folder'));
  const rename = find(panel, el => el.tag === 'input' && el.placeholder === 'Folder name');
  rename.value = 'Favorites'; rename.fire('input');
  window.FrameWorkUI.receiveState(state);
  assert.equal(find(panel, el => el.tag === 'input' && el.placeholder === 'Folder name').value,
    'Favorites', 'a state refresh preserves the folder rename draft');
  find(panel, el => el.tag === 'button' && el.attributes.get('aria-label') === 'Save name').fire('click');
  await flush();
  assert.equal(state.config.modules.dock_folders.folders[1].name, 'Favorites');
  const handle = find(panel, el => el.className === 'fw-folder' && el.textContent.includes('Favorites'));
  assert.ok(!find(panel, el => el.className === 'fw-folder-handle'));
  hit = find(panel, el => el.dataset.fwFolder === 'utilities');
  handle.fire('pointerdown', {clientX:0,clientY:0});
  document.fire('pointermove', {clientX:20,clientY:0});
  assert.ok(hit.classList.contains('fw-drop-before'));
  assert.match(find(panel, el => el.className === 'fw-drag-hint').textContent, /before Utilities/);
  document.fire('pointerup', {clientX:20,clientY:0});
  await flush();
  assert.deepEqual(state.config.modules.dock_folders.folders.map(f => f.name), ['Favorites','Utilities']);
  const tile = find(panel, el => el.dataset.fwKey === 'overlay:perf');
  hit = find(panel, el => el.dataset.fwTrash);
  tile.fire('pointerdown', {target:tile,clientX:0,clientY:0});
  document.fire('pointermove', {clientX:20,clientY:0});
  assert.ok(hit.classList.contains('fw-drop-target'), 'trash lights up during drag');
  document.fire('pointerup', {clientX:20,clientY:0});
  await flush();
  assert.equal(state.config.modules.dock_folders.root_members.length, 0);
  assert.ok(actions.includes('remove_member'));
  const folderHandle = find(panel, el => el.className === 'fw-folder' && el.textContent.includes('Favorites'));
  hit = find(panel, el => el.dataset.fwTrash);
  folderHandle.fire('pointerdown', {clientX:0,clientY:0});
  document.fire('pointermove', {clientX:20,clientY:0});
  assert.ok(hit.classList.contains('fw-drop-target'), 'trash lights up for folder drag');
  document.fire('pointerup', {clientX:20,clientY:0});
  assert.ok(byLabel('Remove folder Favorites?'));
  find(panel, el => el.tag === 'button' && el.textContent === 'Remove Folder').fire('click');
  await flush();
  assert.ok(actions.includes('delete_folder'));
  assert.deepEqual(state.config.modules.dock_folders.folders.map(f => f.name), ['Utilities']);
  window.FrameWorkUI.dispose();
});

test('closed module, detachable Command Bar, streaming marks, and Root directory', async () => {
  const head = new Element('head'); const body = new Element('body');
  const document = {head, body, createElement: tag => new Element(tag), createElementNS: (_,tag) => new Element(tag),
    addEventListener() {}, removeEventListener() {}};
  const state = {config:{modules:{control_strip:{enabled:true,hide_tray:true},
    customization:{enabled:true,theme:'classic',profiles:[],logs_folder:'~/Media/FW/Logs',pc_transfer_folder:'/home/pc/FW/Transfer'},
    dock_folders:{enabled:true,hide_grouped_icons:false,sound_enabled:false,root_members:[],folders:[]}}}, recovered:false};
  const strip = {battery:{percent:80,state:'Discharging',charging:false}, radios:{}, stream_links:1,
    tray:{streaming:{present:true,label:'PC streaming'}}};
  const layouts = [], strips = [], saved = [];
  const native = {attached:false, stripDetached:false, attach() {}, zoom() {}, reset() {},
    strip: on => strips.push(on), layout: (...values) => layouts.push(values)};
  const window = {frameworkPanel:native, devicePixelRatio:1, addEventListener() {}, removeEventListener() {},
    frameworkCall(payload) {
      const req = JSON.parse(payload);
      if (req.action === 'set_content_folders') saved.push(req.arg);
      queueMicrotask(() => window.FrameWorkUI?.receive(req.id,
        {ok:true,value:req.action === 'strip_status' ? strip : req.action === 'customization_status' ? {} : state}));
    }};
  const stored = new Map();
  const localStorage = {getItem: key => stored.has(key) ? stored.get(key) : null, setItem: (key, value) => stored.set(key, String(value))};
  vm.runInNewContext(source, {window,document,setInterval:() => 1,clearInterval:() => {},
    setTimeout:() => 1,clearTimeout:() => {},Date,Math,localStorage});
  await flush();
  const panel = body.children.find(child => child.id === 'framework-main');
  window.FrameWorkUI.toggleMenu(); await flush(); await flush();
  const byLabel = label => find(panel, el => el.attributes.get('aria-label') === label);
  const stream = find(panel, el => /fw-stream-single/.test(el.className || ''));
  assert.ok(stream, 'one stream link is marked on the PC Streaming button');
  assert.ok(stream.className.includes('fw-on'), 'streaming: the same bar as every other enabled item');
  const pips = () => descendants(find(panel, el => /fw-stream-(single|multi)/.test(el.className || '')))
    .filter(el => el.className === 'fw-stream-pip').length;
  assert.equal(pips(), 1, 'one glowing pip for one link');
  strip.stream_links = 2;
  byLabel('FrameWork settings').fire('click'); await flush(); openTab(panel, 'manage:bar');
  assert.equal(pips(), 2, 'two glowing pips on Multi-Link');
  openTab(panel, 'bar:behavior');
  assert.match(panel.textContent, /Hide Migrated System Tools/);
  assert.ok(!panel.textContent.includes('Room View, Playspace and Streaming in the SteamVR tray'));
  openTab(panel, 'manage-system:storage');
  assert.match(panel.textContent, /Storage/);
  assert.match(panel.textContent, /Backup/);
  assert.ok(!panel.textContent.includes('Desktop Companion Transfers'));
  const root = byLabel('Root directory');
  assert.equal(root.value, '~/Media/FW');
  root.value = '~/Media/New/';
  byLabel('Save root directory').fire('click'); await flush();
  assert.deepEqual(saved, [{frame_root:'~/Media/New', pc_transfer_folder:'/home/pc/FW/Transfer'}]);
  assert.deepEqual(layouts.at(-1), [false, 0, 0, null]);
  byLabel('Close Settings module').fire('click'); await flush();
  assert.equal(JSON.stringify(layouts.at(-1)), JSON.stringify([true, 0, 0, {left:0, top:90, width:400, height:0}]),
    'the native panel learns the page is mostly empty, and where the rail is for the move grip');
  assert.ok(find(panel, el => el.classList.contains('fw-module-closed')));
  assert.ok(byLabel('FrameWork settings'), 'the rail stays');
  assert.ok(find(panel, el => /fw-strip\b/.test(el.className || '')), 'the Command Bar stays');
  // Hidden with the puzzle piece and shown again, the panel comes back as the rail alone.
  const collapsed = () => !!find(panel, el => el.classList?.contains('fw-module-closed'));
  window.FrameWorkUI.toggleMenu(); await flush();
  window.FrameWorkUI.toggleMenu(); await flush(); await flush();
  assert.ok(collapsed(), 'reopens collapsed to the rail');
  assert.ok(!stored.has('framework-module-closed'), 'nothing to remember: the headset always opens the rail');
  // A module's tab opens it; a second tap on the open module's tab collapses the panel again.
  byLabel('Apps').fire('click'); await flush();
  assert.ok(!collapsed());
  assert.equal(find(panel, el => el.className === 'fw-head-title')?.textContent, 'Apps');
  // Switching modules redraws only what changed: the bar, its buttons and the untouched rail
  // tabs stay the same elements, and a kept tab still opens its module.
  const barNow = () => find(panel, el => /(^|\s)fw-strip(\s|$)/.test(el.className || ''));
  const bar = barNow(), barButtons = barNow().children.slice(), settingsTab = byLabel('FrameWork settings');
  byLabel('Diagnostics').fire('click'); await flush();
  assert.equal(find(panel, el => el.className === 'fw-head-title')?.textContent, 'Diagnostics');
  assert.equal(barNow(), bar, 'the Command Bar is kept');
  assert.deepEqual(barNow().children, barButtons, 'and so are its buttons');
  assert.equal(byLabel('FrameWork settings'), settingsTab, 'an unchanged rail tab is kept');
  assert.ok(byLabel('Diagnostics').className.includes('fw-active'), 'the changed tabs are redrawn');
  assert.ok(!byLabel('Apps').className.includes('fw-active'));
  settingsTab.fire('click'); await flush();
  assert.equal(find(panel, el => el.className === 'fw-head-title')?.textContent, 'Settings');
  byLabel('Apps').fire('click'); await flush();
  window.FrameWorkUI.toggleMenu(); await flush();
  window.FrameWorkUI.toggleMenu(); await flush(); await flush();
  assert.ok(collapsed(), 'left open on Apps, it still reopens as the rail alone');
  assert.equal(JSON.stringify(layouts.at(-1)[0]), 'true', 'the native panel learns it is mostly empty');
  byLabel('Apps').fire('click'); await flush();
  assert.ok(!collapsed());
  assert.equal(find(panel, el => el.className === 'fw-head-title')?.textContent, 'Apps');
  byLabel('Apps').fire('click'); await flush();
  assert.ok(collapsed(), 'a second tap on the open module collapses it');
  const docked = byLabel('Detach the Command Bar: move it by its grip, or drop it above the docked window to dock it there');
  assert.equal(docked.getAttribute('aria-pressed'), 'true', "the Bar's dock button is lit while it is docked, as the Panel's is");
  docked.fire('click');
  assert.deepEqual(strips, [true]);
  native.stripDetached = true;
  byLabel('FrameWork settings').fire('click'); await flush();
  assert.match(panel.className, /fw-strip-detached/);
  assert.deepEqual(layouts.at(-1), [false, 82, 90, null], 'bar and panel rows are reported once detached');
  assert.equal(byLabel('Return the Command Bar to the panel').getAttribute('aria-pressed'), 'false', 'and unlit once detached');
  // Across the window the bar has a page of its own: this page hides its bar, reports no split,
  // hands out a copy, and acts on taps passed back only for the button they were meant for.
  native.barView = true;
  byLabel('FrameWork settings').fire('click'); await flush();
  assert.match(panel.className, /fw-bar-elsewhere/);
  assert.deepEqual(layouts.at(-1).slice(1, 3), [0, 0], 'no bar rows on this page');
  const copy = JSON.parse(window.FrameWorkUI.barPayload(true));
  assert.match(copy.html, /Return the Command Bar to the panel/);
  assert.ok(!/fw-bar-elsewhere/.test(copy.cls), 'the copy is shown, not hidden');
  assert.equal(typeof copy.css, 'string');
  assert.equal(JSON.parse(window.FrameWorkUI.barPayload()).css, undefined, 'styles are sent again only when they change');
  const shownBar = find(panel, el => /(^|\s)fw-strip(\s|$)/.test(el.className || ''));
  const popout = byLabel('Return the Command Bar to the panel');
  const path = [shownBar.children.indexOf(popout)];
  assert.equal(window.FrameWorkUI.barEvent({type:'click', path, label:'Something else'}), false);
  assert.deepEqual(strips, [true], 'a tap meant for another button does nothing');
  assert.equal(window.FrameWorkUI.barEvent({type:'click', path, label:'Return the Command Bar to the panel'}), true);
  assert.deepEqual(strips, [true, false]);
  assert.equal(window.FrameWorkUI.barEvent({type:'click', path:[99], label:''}), false);
  window.FrameWorkUI.dispose();
});

test('the theme is applied before the panel is first opened (the Bracer button takes its colours from it)', async () => {
  const head = new Element('head'); const body = new Element('body');
  const document = {head, body, createElement: tag => new Element(tag), createElementNS: (_, tag) => new Element(tag),
    addEventListener() {}, removeEventListener() {}, documentElement:new Element('html')};
  const window = {frameworkCall() {}};
  vm.runInNewContext(source, {window, document, setInterval:() => 1, clearInterval:() => {}, setTimeout:() => 1,
    clearTimeout:() => {}, Date, Math, Promise});
  await flush();
  const panel = body.children.find(child => child.id === 'framework-main');
  window.FrameWorkUI.receiveState({config:{modules:{customization:{enabled:true,theme:'ember'},
    dock_folders:{enabled:true,hide_grouped_icons:false,ignored_apps:[],root_members:[],folders:[]}}},
    themes:[{id:'ember',name:'Ember',colors:{accent:'#ffae70',blue:'#f47b73',surface:'#251a1b'}}],
    candidates:[], recovered:false});
  assert.notEqual(panel.style.display, 'flex', 'still closed');
  assert.equal(panel.style['--fw-theme-accent'], '#ffae70');
});

test('a Steam field keyboard\'s Type on key asks the Panel page for Type on PC', async () => {
  // modules/customization/framework_keyboard.js posts on this channel; the Panel page has the service.
  const head = new Element('head'); const body = new Element('body');
  const document = {head, body, createElement: tag => new Element(tag), createElementNS: (_, tag) => new Element(tag),
    addEventListener() {}, removeEventListener() {}, documentElement:new Element('html'), currentScript:{src:'file:///fw/main_ui.js'}};
  const state = {config:{modules:{dock_folders:{enabled:true, hide_grouped_icons:false, ignored_apps:[], root_members:[],
    folders:[]}}}, themes:[], candidates:[], recovered:false};
  const calls = [], channels = [];
  class BroadcastChannel {
    constructor(name) { this.name = name; this.closed = false; channels.push(this); }
    close() { this.closed = true; }
  }
  const window = {frameworkCall(payload) {
    const req = JSON.parse(payload);
    calls.push([req.action, req.arg]);
    queueMicrotask(() => window.FrameWorkUI.receive(req.id, {ok:true, value:req.action === 'desktop_keyboard' ? null : state}));
  }};
  vm.runInNewContext(source, {window, document, setInterval:() => 1, clearInterval() {}, setTimeout:() => 1,
    clearTimeout() {}, Date, Math, Promise, JSON, BroadcastChannel});
  await flush();
  const channel = channels.find(c => c.name === 'framework-keyboard');
  assert.ok(channel, 'listening');
  channel.onmessage({data:{type:'something else'}});
  channel.onmessage({data:{type:'type_on_pc'}});
  await flush();
  assert.deepEqual(calls.filter(([action]) => action === 'desktop_keyboard'), [['desktop_keyboard', {on:true}]]);
  window.FrameWorkUI.dispose();
  assert.equal(channel.closed, true, 'a replaced page stops listening');
});

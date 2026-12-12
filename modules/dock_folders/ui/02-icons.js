  // Every icon FrameWork draws in the panel, the Command Bar, the Bracer and the PC app, in one place.
  //
  // ICONS says which drawing each feature's button shows. To give a feature another icon, change its
  // entry here: every place the feature appears (Panel, Command Bar, Bracer, Visor, PC app) follows.
  // An entry's value is either a drawing (DRAWINGS below, or a module's artwork from
  // modules/dock_folders/icons) or another entry's name, for the same feature reached from somewhere
  // else (the Bracer's Record is the Command Bar's Record), which then follows that entry.
  //
  // Each feature has a drawing of its own: tests/test_icons.mjs fails when two features share one, when
  // a button asks for a name missing here, or when a Bracer quick action has none. Pictures of a kind
  // of thing in a list (device:, note:, playspace:) may repeat a feature's drawing.
  const ICONS = {
    // Modules: the rail, the PC app's tabs and the Bracer's module buttons. Their artwork is the SVG
    // named for each in tools/build_main_ui.py (MODULE_ICONS).
    'module:home':'module:home',
    'module:cooling':'module:cooling',
    'module:diagnostics':'module:diagnostics',
    'module:devices':'module:devices',
    'module:controls':'module:controls',
    'module:screens':'module:screens',
    'module:customization':'module:customization',
    'module:capture':'module:capture',
    'module:playspaces':'module:playspaces',
    'module:tweaks':'module:tweaks',
    'module:manage':'module:manage',
    'module:accessibility':'module:accessibility',  // the Bracer's Keyboard: shows the keyboard

    // Keyboards.
    keyboard_settings:'keyboard_settings',  // the Panel's Keyboard tab while Customization is off
    pc_keyboard:'keyboard_to_pc',           // Type on PC: the Frame's keyboard types on the PC's desktop
    frame_keyboard:'keyboard_to_frame',     // PC Keyboard to Frame: the PC's keyboard types on the Frame

    // The Command Bar's buttons and cards, and their states.
    clock:'clock',
    battery:'battery_card',
    wifi:'wifi',
    bluetooth:'bluetooth',
    airplane:'airplane',
    audio:'speaker',
    audio_muted:'speaker_off',
    microphone:'microphone',
    microphone_muted:'microphone_off',
    audio_mirror:'audio_mirror',            // Mirror Audio: the PC's speakers play along
    room_view:'room_view',
    playspace:'playspace',
    streaming:'stream_pc',
    record:'record',
    record_stop:'record_stop',              // Record while recording: stops it
    notifications:'bell',
    dock_bar:'dock_bar',                    // returns the Command Bar to the Panel, or detaches it
    fix_pc_desktop:'alert',
    expand:'chevron_down',
    collapse:'chevron_up',
    charging:'plug_bolt',
    plugged:'plug_check',

    // Playspaces.
    recenter:'recenter',
    travel:'travel',                        // Travel Mode
    floor:'floor',                          // SteamVR's floor height
    boundary:'boundary',                    // SteamVR's new boundary
    this_room:'pin',

    // Quick actions: Controls' actions, by their ids, as the Bracer offers them (BRACER_RUN).
    passthrough_toggle:'room_view',
    passthrough_style:'passthrough_style',
    mic_mute_toggle:'microphone_muted',
    audio_mirror_toggle:'audio_mirror',
    vrchat_mute:'chat_mute',
    media_play_pause:'play_pause',
    media_next:'next_track',
    media_previous:'previous_track',
    screenshot:'camera',
    record_toggle:'record',
    playspace_next:'playspace_next',
    travel_toggle:'travel',
    dashboard_open:'vr_headset',
    perf_graph_toggle:'graph',
    brightness_cycle:'brightness',
    visor_access:'visor_touch',
    visor_unlock:'move',
    visor_diagnostics:'visor_diagnostics',
    visor_toggle:'visor',
    visor_quick_check:'eye_check',
    command:'terminal',                     // a command of the user's own
    // The Bracer's own buttons.
    bracer_lock:'lock',
    bracer_home:'reset',
    panel_toggle:'panel',

    // Buttons that mean the same everywhere.
    lock:'lock',
    unlock:'unlock',
    edit:'pencil',
    add:'plus',
    close:'close',
    back:'back',
    save:'save',
    remove:'remove',
    trash:'trash',                          // the Apps page's drop zone
    view:'eye',
    primary:'star',
    search:'search',
    dock_panel:'attach',                    // docks the Panel beside the active window
    folder_settings:'gear',

    // Kinds of thing in a list.
    'playspace:room':'playspace',
    'playspace:seated':'seated',
    'device:phone':'phone',
    'device:computer':'computer',
    'device:headset':'headphones',
    'device:headphones':'headphones',
    'device:speaker':'speaker',
    'device:audio':'speaker',
    'device:mouse':'mouse',
    'device:joystick':'gamepad',
    'device:gamepad':'gamepad',
    'device:keyboard':'keyboard',
    'device:vr_headset':'vr_headset',
    'device:vr_controller':'vr_controller',
    'device:vr_tracker':'vr_tracker',
    'device:vr_base_station':'vr_base_station',
    'device:haptic_vest':'haptic_vest',
    'device:haptic_arms':'haptic_arms',
    'device:haptic_hands':'haptic_hands',
    'device:haptic_feet':'haptic_feet',
    'device:haptic_face':'haptic_face',
    'device:haptic_glove':'haptic_glove',
    'note:gift':'gift',
    'note:friend':'friend',
    'note:family':'family',
    'note:sale':'sale',
    'note:comment':'comment',
    'note:trade':'trade',
    'note:game':'gamepad',
    'note:clip':'clip',
    'note:item':'item',
    'note:steam':'bell',
  };
  // The drawing an ICONS entry shows: its value, or the value of the entry it names; '' for a name
  // ICONS does not have.
  function iconDrawing(name) {
    if (!Object.hasOwn(ICONS, name)) return '';
    for (let step = 0; step < 8 && ICONS[name] !== name && Object.hasOwn(ICONS, ICONS[name]); step++) name = ICONS[name];
    return ICONS[name];
  }
  // Drawings shown without the octagon frame (the Control Strip's small marks, the Apps page's Trash).
  const PLAIN_DRAWINGS = new Set(['plug', 'plug_bolt', 'plug_check', 'battery', 'chevron_up', 'chevron_down', 'alert', 'trash']);
  // The drawings: 64 x 64 stroked paths, drawn inside the octagon in the theme's gradient. A module's
  // artwork (MODULE_ARTWORK) and 'gear' are drawn by glyph() (03-widgets.js) itself.
  const DRAWINGS = {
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
    // Quick actions (Controls' actions, as the Bracer offers them).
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
    // Keyboards: the Keyboard tab's (a slider under it), Type on PC's (to the PC's screen) and PC
    // Keyboard to Frame's (to the headset).
    keyboard_settings:'M14 12h36v18H14z M20 18h2 M27 18h2 M34 18h2 M41 18h2 M23 24h18 M16 43h11 M37 43h11 M32 38a5 5 0 1 1 0 10a5 5 0 1 1 0-10z',
    keyboard_to_pc:'M20 11h24v15H20z M32 26v3 M14 34h36v16H14z M20 40h2 M27 40h2 M34 40h2 M41 40h2 M24 45h16',
    keyboard_to_frame:'M18.5 12h27a3 3 0 0 1 3 3v7.5a3 3 0 0 1-3 3H38l-3-4.5h-6l-3 4.5h-7.5a3 3 0 0 1-3-3V15a3 3 0 0 1 3-3z M14 34h36v16H14z M20 40h2 M27 40h2 M34 40h2 M41 40h2 M24 45h16',
    // Mirror Audio: two speakers back to back.
    audio_mirror:'M28 27h-6l-10-8v26l10-8h6z M36 27h6l10-8v26l-10-8h-6z',
    // Passthrough Style: the view's corners round a half-filled square (see-through or room only).
    passthrough_style:'M15 22v-6h8 M41 16h8v6 M49 42v6h-8 M23 48h-8v-6 M23 23h18v18H23z M23 41L41 23',
    chat_mute:'M16 18h32v20H30l-8 7v-7h-6z M14 50L50 14',
    playspace_next:'M11 47l9-13h24l9 13z M20 22h22 M36 16l6 6-6 6',
    boundary:'M11 47l9-13h24l9 13z M32 13v14 M25 20h14',
    seated:'M21 12l3 23h18v15 M24 35v15',
    // The Visor's: its interaction (a pointer), its Diagnostics card (a pulse), its eye tracking check.
    visor_touch:'M12 20c6-5 13-7 20-7s14 2 20 7v9c-4 6-9 8-14 8l-6-6-6 6c-5 0-10-2-14-8z M36 34l13 5-6 2 5 7-3 2-5-7-4 4z',
    visor_diagnostics:'M12 26c6-5 13-7 20-7s14 2 20 7v9c-4 6-9 8-14 8l-6-6-6 6c-5 0-10-2-14-8z M17 29h7l3-5 5 9 3-4h12',
    eye_check:'M10 27s7-10 18-10 18 10 18 10-7 10-18 10-18-10-18-10z M28 23a4 4 0 1 1 0 8a4 4 0 1 1 0-8z M37 45l5 5 10-11',
    // The Panel: its rail beside its page.
    panel:'M14 16h36v32H14z M24 16v32 M19 23v.5 M19 32v.5 M19 41v.5',
  };

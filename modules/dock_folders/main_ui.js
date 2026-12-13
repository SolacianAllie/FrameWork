// Built by tools/build_main_ui.py from modules/dock_folders/ui/ and icons/.
  // ── ui/00-start.js ──
/* FrameWork panel in Steam's main overlay. All nodes are owned by this module. */
(() => {
  'use strict';
  if (window.FrameWorkUI?.dispose) window.FrameWorkUI.dispose();
  // Where this script was loaded from: the PC's Bracer preview runs a second copy of it.
  const SELF_SRC = document.currentScript?.src || '';
  const PANEL = '@panel';
  const MODULE_ARTWORK = {
    "module:home": ["svg",{"viewBox":"0 0 64 64"},[["defs",{},[["linearGradient",{"id":"mark","gradientUnits":"userSpaceOnUse","x1":"0","y1":"0","x2":"1","y2":"1","gradientTransform":"matrix(30 0 0 30 17 17)"},[["stop",{"offset":"0%","stop-color":"var(--fw-accent-blue)"},[]],["stop",{"offset":"100%","stop-color":"var(--fw-accent)"},[]]]]]],["g",{"id":"artwork"},[["g",{"id":"app-grid","transform":"translate(7.7 7.7) scale(0.76)","fill":"none","stroke":"url(#mark)","stroke-width":"4","stroke-linecap":"round","stroke-linejoin":"round"},[["path",{"id":"tile-top-left","d":"M17 17h12v12H17z"},[]],["path",{"id":"tile-top-right","d":"M35 17h12v12H35z"},[]],["path",{"id":"tile-bottom-left","d":"M17 35h12v12H17z"},[]],["path",{"id":"tile-bottom-right","d":"M35 35h12v12H35z"},[]]]]]]]],
    "module:cooling": ["svg",{"viewBox":"0 0 64 64"},[["defs",{},[["linearGradient",{"id":"mark","x1":"0%","y1":"0%","x2":"100%","y2":"100%"},[["stop",{"offset":"0%","stop-color":"var(--fw-accent-blue)"},[]],["stop",{"offset":"100%","stop-color":"var(--fw-accent)"},[]]]]]],["g",{"id":"artwork"},[["g",{"transform":"translate(7.7 7.7) scale(0.76)"},[["circle",{"id":"fan-ring","cx":"32","cy":"32","r":"24","fill":"none","stroke":"url(#mark)","stroke-width":"3"},[]],["path",{"id":"blade-top","d":"M30 28C22 27 19 19 23 15C29 10 38 17 36 29Z","fill":"url(#mark)"},[]],["path",{"id":"blade-right","d":"M30 28C22 27 19 19 23 15C29 10 38 17 36 29Z","fill":"url(#mark)","transform":"rotate(120 32 32)"},[]],["path",{"id":"blade-left","d":"M30 28C22 27 19 19 23 15C29 10 38 17 36 29Z","fill":"url(#mark)","transform":"rotate(240 32 32)"},[]],["circle",{"id":"fan-hub","cx":"32","cy":"32","r":"4","fill":"var(--fw-surface)","stroke":"url(#mark)","stroke-width":"2"},[]]]]]]]],
    "module:diagnostics": ["svg",{"viewBox":"0 0 64 64"},[["defs",{},[["linearGradient",{"id":"mark","x1":"0%","y1":"0%","x2":"100%","y2":"100%"},[["stop",{"offset":"0%","stop-color":"var(--fw-accent-blue)"},[]],["stop",{"offset":"100%","stop-color":"var(--fw-accent)"},[]]]]]],["g",{"id":"artwork"},[["g",{"transform":"translate(7.7 7.7) scale(0.76)"},[["path",{"id":"heartbeat-line","d":"M7 33h10l6-11 8 22 7-16 4 5h15","fill":"none","stroke":"url(#mark)","stroke-width":"4.5","stroke-linecap":"round","stroke-linejoin":"round"},[]]]]]]]],
    "module:devices": ["svg",{"viewBox":"0 0 64 64"},[["defs",{},[["linearGradient",{"id":"mark","x1":"0%","y1":"0%","x2":"100%","y2":"100%"},[["stop",{"offset":"0%","stop-color":"var(--fw-accent-blue)"},[]],["stop",{"offset":"100%","stop-color":"var(--fw-accent)"},[]]]]]],["g",{"id":"artwork"},[["path",{"id":"bluetooth-mark","d":"M22 23l20 18-10 9V14l10 9-20 18","fill":"none","stroke":"url(#mark)","stroke-width":"4","stroke-linecap":"round","stroke-linejoin":"round"},[]]]]]],
    "module:controls": ["svg",{"viewBox":"0 0 64 64"},[["defs",{},[["linearGradient",{"id":"mark","x1":"0%","y1":"0%","x2":"100%","y2":"100%"},[["stop",{"offset":"0%","stop-color":"var(--fw-accent-blue)"},[]],["stop",{"offset":"100%","stop-color":"var(--fw-accent)"},[]]]]]],["g",{"id":"artwork"},[["path",{"id":"direction-pad","d":"M25 13h14v12h12v14H39v12H25V39H13V25h12z","fill":"none","stroke":"url(#mark)","stroke-width":"4","stroke-linejoin":"round"},[]],["path",{"id":"arrows","d":"M32 16.5l-4.5 5.5h9z M32 47.5l-4.5-5.5h9z M16.5 32l5.5-4.5v9z M47.5 32l-5.5-4.5v9z","fill":"url(#mark)"},[]]]]]],
    "module:screens": ["svg",{"viewBox":"0 0 64 64"},[["defs",{},[["linearGradient",{"id":"mark","x1":"0%","y1":"0%","x2":"100%","y2":"100%"},[["stop",{"offset":"0%","stop-color":"var(--fw-accent-blue)"},[]],["stop",{"offset":"100%","stop-color":"var(--fw-accent)"},[]]]]]],["g",{"id":"artwork"},[["path",{"id":"screen-and-stand","d":"M14 17h36v25H14z M26 48h12 M32 42v6","fill":"none","stroke":"url(#mark)","stroke-width":"4","stroke-linecap":"round","stroke-linejoin":"round"},[]]]]]],
    "module:customization": ["svg",{"viewBox":"0 0 64 64"},[["defs",{},[["linearGradient",{"id":"mark","x1":"0%","y1":"0%","x2":"100%","y2":"100%"},[["stop",{"offset":"0%","stop-color":"var(--fw-accent-blue)"},[]],["stop",{"offset":"100%","stop-color":"var(--fw-accent)"},[]]]]]],["g",{"id":"artwork"},[["g",{"transform":"translate(7.7 7.7) scale(0.76)"},[["path",{"id":"palette-outline","d":"M32 9C19 9 9 19 9 32s10 23 23 23h5c5 0 7-4 4-8-2-3 0-6 4-6h5c8 0 12-5 12-12C62 18 48 9 32 9Z","fill":"none","stroke":"url(#mark)","stroke-width":"3.5","stroke-linejoin":"round"},[]],["circle",{"id":"paint-well-left","cx":"20","cy":"32","r":"3","fill":"url(#mark)"},[]],["circle",{"id":"paint-well-upper-left","cx":"26","cy":"20","r":"3","fill":"url(#mark)"},[]],["circle",{"id":"paint-well-upper-right","cx":"40","cy":"18","r":"3","fill":"url(#mark)"},[]],["circle",{"id":"paint-well-right","cx":"50","cy":"29","r":"3","fill":"url(#mark)"},[]],["circle",{"id":"paint-well-lower","cx":"30","cy":"44","r":"3","fill":"url(#mark)"},[]]]]]]]],
    "module:capture": ["svg",{"viewBox":"0 0 64 64"},[["defs",{},[["linearGradient",{"id":"mark","x1":"0%","y1":"0%","x2":"100%","y2":"100%"},[["stop",{"offset":"0%","stop-color":"var(--fw-accent-blue)"},[]],["stop",{"offset":"100%","stop-color":"var(--fw-accent)"},[]]]]]],["g",{"id":"artwork"},[["path",{"id":"camera-body","d":"M13 22h26v20H13z M39 29l12-7v20l-12-7","fill":"none","stroke":"url(#mark)","stroke-width":"4","stroke-linecap":"round","stroke-linejoin":"round"},[]],["path",{"id":"record-dot","d":"M26 28a4 4 0 1 1 0 8a4 4 0 1 1 0-8z","fill":"url(#mark)","stroke":"none"},[]]]]]],
    "module:playspaces": ["svg",{"viewBox":"0 0 64 64"},[["defs",{},[["linearGradient",{"id":"mark","x1":"0%","y1":"0%","x2":"100%","y2":"100%"},[["stop",{"offset":"0%","stop-color":"var(--fw-accent-blue)"},[]],["stop",{"offset":"100%","stop-color":"var(--fw-accent)"},[]]]]]],["g",{"id":"artwork"},[["path",{"id":"floor","d":"M8 48l10-14h28l10 14z","fill":"none","stroke":"url(#mark)","stroke-width":"4","stroke-linecap":"round","stroke-linejoin":"round"},[]],["path",{"id":"person","d":"M32 30v12 M26 35h12","fill":"none","stroke":"url(#mark)","stroke-width":"4","stroke-linecap":"round","stroke-linejoin":"round"},[]],["path",{"id":"head","d":"M32 16a5 5 0 1 1 0 10a5 5 0 1 1 0-10z","fill":"url(#mark)","stroke":"none"},[]]]]]],
    "module:tweaks": ["svg",{"viewBox":"0 0 64 64"},[["defs",{},[["linearGradient",{"id":"mark","x1":"0%","y1":"0%","x2":"100%","y2":"100%"},[["stop",{"offset":"0%","stop-color":"var(--fw-accent-blue)"},[]],["stop",{"offset":"100%","stop-color":"var(--fw-accent)"},[]]]]]],["g",{"id":"artwork"},[["path",{"id":"wrench","d":"M44 15a10 10 0 0 0-12 13L16 44l4 4 16-16a10 10 0 0 0 13-12l-6 6-6-1-1-6z","fill":"none","stroke":"url(#mark)","stroke-width":"4","stroke-linecap":"round","stroke-linejoin":"round"},[]]]]]],
    "module:manage": ["svg",{"viewBox":"0 0 64 64"},[["defs",{},[["linearGradient",{"id":"mark","x1":"0%","y1":"0%","x2":"100%","y2":"100%"},[["stop",{"offset":"0%","stop-color":"var(--fw-accent-blue)"},[]],["stop",{"offset":"100%","stop-color":"var(--fw-accent)"},[]]]]]],["g",{"id":"artwork"},[["path",{"id":"gear-outline","d":"M29 14h6l1.4 5.2 4.1 1.7 4.7-2.7 4.2 4.2-2.7 4.7 1.7 4.1L54 32v6l-5.2 1.4-1.7 4.1 2.7 4.7-4.2 4.2-4.7-2.7-4.1 1.7L35 57h-6l-1.4-5.2-4.1-1.7-4.7 2.7-4.2-4.2 2.7-4.7-1.7-4.1L10 38v-6l5.2-1.4 1.7-4.1-2.7-4.7 4.2-4.2 4.7 2.7 4.1-1.7z","fill":"none","stroke":"url(#mark)","stroke-width":"2.5","stroke-linejoin":"round","transform":"translate(0 -3) scale(.84) translate(6 6)"},[]],["circle",{"id":"gear-center","cx":"32","cy":"32","r":"5.5","fill":"none","stroke":"url(#mark)","stroke-width":"2.5"},[]]]]]],
    "module:accessibility": ["svg",{"viewBox":"0 0 64 64"},[["defs",{},[["linearGradient",{"id":"mark","gradientUnits":"userSpaceOnUse","x1":"0","y1":"0","x2":"1","y2":"1","gradientTransform":"matrix(36 0 0 20 14 22)"},[["stop",{"offset":"0%","stop-color":"var(--fw-accent-blue)"},[]],["stop",{"offset":"100%","stop-color":"var(--fw-accent)"},[]]]]]],["g",{"id":"artwork"},[["g",{"id":"keyboard","fill":"none","stroke":"url(#mark)","stroke-width":"4","stroke-linecap":"round","stroke-linejoin":"round"},[["path",{"id":"case","d":"M14 22h36v20H14z"},[]],["path",{"id":"key-1","d":"M20 28h2"},[]],["path",{"id":"key-2","d":"M27 28h2"},[]],["path",{"id":"key-3","d":"M34 28h2"},[]],["path",{"id":"key-4","d":"M41 28h2"},[]],["path",{"id":"spacebar","d":"M22 36h20"},[]]]]]]]],
  };
  // ── ui/01-styles.js ──
  // The panel's stylesheet (all under #framework-main), themed through the --fw-* colours that
  // applyTheme (04-requests.js) sets. 02-state.js puts it in the page.
  const css = `
  #framework-main{--fw-accent:var(--fw-theme-accent,#a675ff);--fw-accent-soft:var(--fw-theme-accent-soft,#7050b8);
    --fw-tile-min:87px;--fw-tile-height:86px;--fw-grid-gap:4px;--fw-icon-shell:48px;
    --fw-tile-icon:35px;--fw-rail-icon:32px;--fw-action-icon:39px;
    --fw-secondary-icon:31px;--fw-choice-icon:34px;--fw-choice-image:24px;
    --fw-accent-blue:var(--fw-theme-blue,#30b9ff);--fw-inactive:var(--fw-theme-inactive,#8795a5);
    --fw-scroll-track:var(--fw-surface);--fw-scroll-thumb:var(--fw-theme-scroll-thumb,#6555b5);
    --fw-surface:var(--fw-theme-surface,#111e2c);--fw-surface-raised:var(--fw-theme-surface-raised,#1a2e42);
    --fw-text:var(--fw-theme-text,#f4f8ff);--fw-border:var(--fw-theme-border,#547b9a);
    --fw-control:var(--fw-theme-control,#29445e);--fw-control-hover:var(--fw-theme-control-hover,#40739a);
    --fw-focus:var(--fw-theme-focus,#9ad5ff);--fw-selected:var(--fw-theme-selected,#353365);
    --fw-danger:var(--fw-theme-danger,#562e3c);
    position:fixed;z-index:99999;top:11px;right:11px;width:min(500px,92vw);
    max-height:86vh;overflow:visible;border-radius:15px;background:transparent;color:var(--fw-text);
    border:0;font:17px system-ui,sans-serif;gap:8px;
    padding:0;box-sizing:border-box;display:none;flex-direction:column;text-align:left;
    transform:scale(.9);transform-origin:top right;scrollbar-color:var(--fw-scroll-thumb) var(--fw-scroll-track)}
  #framework-main *{box-sizing:border-box}
  #framework-main .fw-body,#framework-main .fw-strip{background:var(--fw-surface);border:1px solid var(--fw-border);
    border-radius:15px;box-shadow:0 12px 45px #000b;overflow:hidden}
  #framework-main .fw-body{flex:1;min-height:0;display:flex;flex-direction:row}
  /* Control Strip: the most-used controls in a separate card above the panel. */
  #framework-main .fw-strip{flex:0 0 auto;display:flex;align-items:center;gap:5px;padding:7px 8px;flex-wrap:wrap}
  #framework-main .fw-strip-spacer{flex:1}
  /* The battery stands in a small tab on the bar's top-right corner, so it stays put however the
     bar is sized or wraps. The bar leaves room above itself for the tab. */
  #framework-main .fw-strip.fw-has-tab{position:relative;overflow:visible;margin-top:var(--fw-tab-h,28px)}
  #framework-main .fw-strip-tab{position:absolute;bottom:100%;right:22px;height:28px;display:flex;
    align-items:center;padding:3px 12px 0;background:var(--fw-surface);border:1px solid var(--fw-border);border-bottom:0;
    border-radius:12px 12px 0 0;font-size:14px}
  #framework-main .fw-strip-tab::before,#framework-main .fw-strip-tab::after{content:'';position:absolute;bottom:0;
    width:10px;height:10px;pointer-events:none}
  #framework-main .fw-strip-tab::before{left:-10px;background:radial-gradient(circle at 0 0,transparent 9.5px,var(--fw-surface) 10px)}
  #framework-main .fw-strip-tab::after{right:-10px;background:radial-gradient(circle at 100% 0,transparent 9.5px,var(--fw-surface) 10px)}
  /* The clock: the same tab, mirrored on the bar's top-left corner. */
  #framework-main .fw-strip-tab.fw-clock-tab{right:auto;left:22px;height:var(--fw-clock-h,28px);
    font-size:var(--fw-clock-font,14px);font-variant-numeric:tabular-nums;font-weight:700;white-space:nowrap}
  /* The time in the theme's blue-to-accent gradient, like FrameWork's icons. */
  #framework-main .fw-clock-time{background:linear-gradient(90deg,var(--fw-accent-blue),var(--fw-accent));
    -webkit-background-clip:text;background-clip:text;color:transparent}
  #framework-main .fw-strip-tab .fw-battery-meter{height:14px}
  /* Visor settings: the place picker (a 3 x 3 grid round the middle of the view) and the chord's buttons. */
  #framework-main .fw-visor-places{display:grid;grid-template-columns:repeat(3,34px);grid-auto-rows:30px;gap:4px}
  #framework-main .fw-visor-places button{min-width:0;min-height:0;padding:0;font-size:15px}
  #framework-main .fw-visor-centre{border-radius:8px;border:1px dashed var(--fw-line,rgba(255,255,255,.18))}
  #framework-main .fw-visor-chord{display:flex;flex-wrap:wrap;gap:6px}
  #framework-main .fw-visor-chord button.fw-on,#framework-main .fw-visor-places button.fw-on{background:var(--fw-selected);
    color:var(--fw-text);box-shadow:inset 0 0 0 2px var(--fw-accent);opacity:1}
  /* Settings' battery sizes scale the whole tab from its foot, so it stays on the bar's corner. */
  #framework-main .fw-battery-chip.fw-strip-tab{transform:scale(var(--fw-battery-scale,1));transform-origin:100% 100%}
  #framework-main .fw-strip-tab .fw-power-mark{width:18px;height:18px;flex:0 0 18px}
  /* The cards' order (Settings → Bar → Buttons): the first on the left corner, the next on the right. */
  #framework-main .fw-strip .fw-strip-tab.fw-tab-left{left:22px;right:auto;transform-origin:0 100%}
  #framework-main .fw-strip .fw-strip-tab.fw-tab-right{right:22px;left:auto;transform-origin:100% 100%}
  /* An arrangeable list unlocked (Modules, Command Bar Items): rows drag into a new order. */
  #framework-main .fw-set-grid.fw-arranging .fw-set{cursor:grab;touch-action:none;border-radius:8px;
    outline:1px dashed color-mix(in srgb,var(--fw-accent) 55%,transparent);outline-offset:-3px}
  #framework-main .fw-set-grid .fw-set.fw-arrange-dragging{opacity:.55;cursor:grabbing}
  #framework-main .fw-set-grid .fw-set.fw-arrange-before{box-shadow:inset 3px 0 0 var(--fw-accent)}
  #framework-main .fw-set-grid .fw-set.fw-arrange-after{box-shadow:inset -3px 0 0 var(--fw-accent)}
  #framework-main .fw-arranging>.fw-playspace{cursor:grab;touch-action:none;border-radius:10px;
    outline:1px dashed color-mix(in srgb,var(--fw-accent) 55%,transparent);outline-offset:-3px}
  #framework-main .fw-arranging>.fw-playspace button.fw-playspace-pick{pointer-events:none}
  #framework-main .fw-playspace.fw-arrange-dragging{opacity:.55;cursor:grabbing}
  #framework-main .fw-playspace.fw-arrange-before{box-shadow:0 -3px 0 var(--fw-accent)}
  #framework-main .fw-playspace.fw-arrange-after{box-shadow:0 3px 0 var(--fw-accent)}
  #framework-main .fw-group-lock{margin-left:auto;align-self:center}
  #framework-main .fw-group-lock .fw-symbol-button{width:32px;height:32px;min-width:32px;min-height:32px;padding:0}
  /* The octagon is the button: drawn to its edges, never past them into the group below. */
  #framework-main .fw-group-lock .fw-symbol-button .fw-symbol{width:100%;height:100%}
  #framework-main .fw-subhead{margin:10px 4px 4px;font-size:11.5px;font-weight:700;color:var(--fw-muted,#9fb1c6);
    letter-spacing:.04em;text-transform:uppercase}
  #framework-main button.fw-chip,#framework-main .fw-chip{display:inline-flex;align-items:center;gap:5px;min-height:40px;
    padding:4px 9px;border-radius:20px;font-size:14px;font-weight:600;white-space:nowrap}
  #framework-main span.fw-chip{border:1px solid transparent;color:var(--fw-text)}
  /* FrameWork's icon (drawIcon): its role colours as the theme's surface and accent. */
  #framework-main .fw-framework-icon{--fw-icon-face:var(--fw-surface);--fw-icon-blue:var(--fw-accent-blue);
    --fw-icon-accent:var(--fw-accent);--fw-icon-edge:var(--fw-accent);--fw-icon-background:var(--fw-surface-raised)}
  #framework-main .fw-chip .fw-symbol{width:var(--fw-chip-icon,20px);height:var(--fw-chip-icon,20px);flex:0 0 var(--fw-chip-icon,20px)}
  #framework-main button.fw-chip[aria-pressed=true]{background:var(--fw-accent-soft);border-color:var(--fw-accent)}
  #framework-main button.fw-chip:disabled{opacity:.5}
  #framework-main button.fw-chip.fw-alert-chip{background:var(--fw-danger);border-color:#ff8f8a}
  #framework-main .fw-chip .fw-health-dot{width:11px;height:11px;flex:0 0 11px;border-radius:6px;background:var(--fw-inactive)}
  #framework-main .fw-chip.fw-health-good .fw-health-dot{background:#4fd18b}
  #framework-main .fw-chip.fw-health-degraded .fw-health-dot{background:#ffb35c}
  #framework-main button.fw-strip-btn{position:relative;width:44px;min-width:44px;height:44px;min-height:44px;padding:2px;
    border:0;background:transparent;display:grid;place-items:center;border-radius:9px}
  #framework-main button.fw-strip-btn .fw-symbol{width:var(--fw-strip-icon,38px);height:var(--fw-strip-icon,38px)}
  #framework-main button.fw-strip-btn:hover{background:var(--fw-control-hover)}
  #framework-main button.fw-strip-btn.fw-on{background:var(--fw-selected)}
  #framework-main button.fw-strip-btn.fw-on::after{content:'';position:absolute;left:10px;right:10px;bottom:1px;
    height:3px;border-radius:3px;background:var(--fw-accent);box-shadow:0 0 8px var(--fw-accent)}
  /* PC streaming: the usual bar while streaming or while its card is open; a glowing pip per
     active link in the top-right corner, and the icon blue on one link, purple on Multi-Link. */
  #framework-main .fw-stream-pips{position:absolute;top:3px;right:3px;display:flex;gap:3px;pointer-events:none}
  #framework-main .fw-stream-pip{width:6px;height:6px;border-radius:50%;background:var(--fw-pip);
    box-shadow:0 0 5px 1px var(--fw-pip)}
  #framework-main .fw-stream-single{--fw-pip:var(--fw-accent-blue)}
  #framework-main .fw-stream-multi{--fw-pip:var(--fw-accent)}
  #framework-main button.fw-strip-btn.fw-stream-single:disabled,
  #framework-main button.fw-strip-btn.fw-stream-multi:disabled{opacity:1}
  /* A closed module leaves only the Command Bar and the navigation rail. */
  #framework-main .fw-body.fw-module-closed{align-self:flex-end;background:transparent}
  /* A module opening slides out of the rail, and closing slides back into it (slidePanel). */
  #framework-main .fw-body.fw-sliding{clip-path:inset(0 0 0 var(--fw-reveal,0px) round 18px)}
  #framework-main.fw-nav-left .fw-body.fw-sliding{clip-path:inset(0 var(--fw-reveal,0px) 0 0 round 18px)}
  #framework-main .fw-body.fw-sliding .fw-content{transform:translateX(var(--fw-slide,0px))}
  #framework-main .fw-body.fw-sliding .fw-rail{position:relative;z-index:1}
  #framework-main .fw-body.fw-module-closed .fw-rail{border-left:0}
  #framework-main.fw-bracer-view .fw-rail,#framework-main.fw-visor-view .fw-rail,#framework-main.fw-arrangement-view .fw-rail{display:none}
  #framework-main .fw-visor-map{display:block;width:100%;height:auto;margin:2px 0 6px}
  #framework-main .fw-visor-map text{font-family:inherit}
  #framework-main .fw-visor-key{display:flex;flex-wrap:wrap;justify-content:center;gap:6px 16px;font-size:12px;color:var(--fw-inactive)}
  #framework-main .fw-visor-key-item{display:inline-flex;align-items:center;gap:6px}
  #framework-main .fw-visor-key-mark{display:inline-block;width:18px;height:10px;border-radius:3px}
  #framework-main .fw-visor-key-mark.fw-key-edge{border:1.5px dashed var(--fw-accent)}
  #framework-main .fw-visor-key-mark.fw-key-grid{background:linear-gradient(90deg,transparent 45%,var(--fw-border) 45% 55%,transparent 55%),
    linear-gradient(0deg,transparent 40%,var(--fw-border) 40% 60%,transparent 60%);opacity:.7}
  #framework-main .fw-visor-key-mark.fw-key-look{border:1px dashed var(--fw-text);background:color-mix(in srgb,var(--fw-accent) 14%,transparent)}
  #framework-main .fw-desk-map{display:block;width:100%;height:auto;max-height:340px;margin:6px 0 2px;touch-action:none;user-select:none}
  #framework-main.fw-arrangement-view .fw-desk-map{max-height:none;margin-top:0}
  #framework-main.fw-arrangement-view .fw-content{overflow:hidden;padding-bottom:16px}
  #framework-main .fw-map-locked,#framework-main .fw-map-locked *{cursor:default!important}
  #framework-main .fw-desk-map text{font-family:inherit;pointer-events:none}
  #framework-main .fw-desk-display:focus{outline:none}
  #framework-main .fw-desk-display:focus-visible rect{stroke:var(--fw-focus,var(--fw-accent))}
  #framework-main .fw-desk-display:hover rect{filter:brightness(1.12)}
  #framework-main .fw-desk-info .fw-set-label{font-size:14.5px;font-variant-numeric:tabular-nums}
  #framework-main .fw-bracer-stage{position:relative;margin:4px auto 0;overflow:hidden}
  #framework-main .fw-bracer-stage>*{position:absolute;box-sizing:border-box}
  #framework-main .fw-bracer-window{overflow:hidden;border-radius:12px}
  #framework-main .fw-bracer-screen{position:absolute;inset:0;overflow:hidden;border-radius:12px;
    background:var(--fw-surface);box-shadow:inset 0 0 0 1px var(--fw-border);transform:translateY(100%);
    transition:transform var(--fw-bracer-anim,220ms) cubic-bezier(.45,0,.55,1)}
  #framework-main .fw-bracer-screen.fw-up{transform:none}
  @media (prefers-reduced-motion:reduce){#framework-main .fw-bracer-screen{transition:none}}
  #framework-main .fw-cuff-map{display:grid;margin:4px 0;gap:4px;align-items:stretch;touch-action:none;user-select:none}
  #framework-main .fw-cuff-ends{grid-column:2 / -1;display:flex;justify-content:space-between;color:var(--fw-inactive);font-size:11px;padding:0 4px}
  #framework-main .fw-cuff-rail{display:flex;align-items:center;gap:6px;color:var(--fw-inactive);font-size:12px;line-height:1.15;padding-right:4px}
  #framework-main .fw-set-label .fw-set-state{margin-left:10px;font-size:.85em;font-weight:600;color:var(--fw-inactive)}
  #framework-main .fw-set-label .fw-set-state.fw-good{color:var(--fw-accent)}
  #framework-main .fw-set-label .fw-set-state.fw-bad{color:#ff8f8a}
  #framework-main .fw-cuff-rail-name{display:block;color:var(--fw-text);font-weight:600}
  #framework-main .fw-cuff-rail.fw-rail-movable{cursor:grab;touch-action:none;border-radius:8px;outline:1px dashed color-mix(in srgb,var(--fw-accent) 55%,transparent);outline-offset:-2px}
  #framework-main .fw-cuff-rail.fw-rail-dragging{opacity:.55;cursor:grabbing}
  #framework-main .fw-cuff-rail.fw-rail-before{box-shadow:inset 0 3px 0 var(--fw-accent)}
  #framework-main .fw-cuff-rail.fw-rail-after{box-shadow:inset 0 -3px 0 var(--fw-accent)}
  #framework-main .fw-cuff-rail-hint{display:block;font-size:10px}
  #framework-main .fw-rail-glyph{width:22px;height:22px;flex:none;color:var(--fw-text)}
  #framework-main .fw-cuff-map .fw-cuff-cell{position:relative;aspect-ratio:1;min-width:0;min-height:28px;max-height:44px;padding:3px;
    border:1px dashed var(--fw-border);border-radius:8px;background:transparent;display:flex;align-items:center;justify-content:center}
  #framework-main .fw-cuff-map .fw-cuff-cell:hover{border-color:var(--fw-accent)}
  #framework-main .fw-cuff-map .fw-cuff-cell.fw-filled{border-style:solid;cursor:grab;background:color-mix(in srgb,var(--fw-accent) 6%,transparent)}
  #framework-main .fw-cuff-map .fw-cuff-cell.fw-selected{border:2px solid var(--fw-accent);background:color-mix(in srgb,var(--fw-accent) 18%,transparent)}
  #framework-main .fw-cuff-map .fw-cuff-cell .fw-symbol{width:100%;height:100%;pointer-events:none}
  #framework-main .fw-cuff-map.fw-dragging .fw-cuff-cell{cursor:grabbing}
  #framework-main .fw-cuff-map .fw-cuff-cell.fw-drop{border:2px solid #5aeba4;background:#5aeba422}
  #framework-main .fw-cuff-map .fw-cuff-cell.fw-swap{border:2px solid var(--fw-accent-blue);background:color-mix(in srgb,var(--fw-accent-blue) 18%,transparent)}
  #framework-main .fw-cuff-map .fw-cuff-cell.fw-blocked{border:2px solid #ff7878;background:#ff787822}
  #framework-main .fw-cuff-map .fw-cuff-cell:not(.fw-filled):hover::after,#framework-main .fw-cuff-map .fw-cuff-cell.fw-target::after{content:'+';
    position:absolute;inset:0;display:flex;align-items:center;justify-content:center;color:var(--fw-accent);font-size:20px;line-height:1;pointer-events:none}
  #framework-main .fw-cuff-map .fw-cuff-cell.fw-movable:hover::after{content:'↧'}
  #framework-main .fw-cuff-map .fw-cuff-cell.fw-target{border:2px solid var(--fw-accent);background:color-mix(in srgb,var(--fw-accent) 14%,transparent)}
  #framework-main .fw-cuff-drawer{grid-column:1 / -1;touch-action:auto;user-select:text;margin:2px 0 6px;padding:10px 12px;
    border:1px solid var(--fw-accent);border-radius:12px;background:color-mix(in srgb,var(--fw-accent) 7%,var(--fw-surface))}
  #framework-main .fw-cuff-drawer .fw-block{margin:0}
  #framework-main .fw-cuff-drawer .fw-set{padding-left:0;padding-right:0;border:0}
  #framework-main .fw-cuff-drawer-head{display:flex;align-items:center;gap:10px}
  #framework-main .fw-cuff-drawer-head>.fw-symbol{width:36px;height:36px;flex:none}
  #framework-main .fw-cuff-drawer-text{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px}
  #framework-main .fw-cuff-section{margin:10px 0 6px;font-size:11px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--fw-inactive)}
  #framework-main .fw-cuff-new .fw-symbol{opacity:.85}
  #framework-main .fw-cuff-command{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
  #framework-main .fw-cuff-command input{flex:1 1 12em;min-width:0}
  #framework-main .fw-cuff-notice:empty{display:none}
  #framework-main .fw-bracer-arms-row{border-bottom:0}
  #framework-main .fw-bracer-arms{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,15em),1fr));gap:10px;width:100%;margin-top:8px}
  #framework-main .fw-bracer-arm-tile{display:flex;align-items:center;gap:8px;padding:4px 12px 4px 4px;border:1px solid var(--fw-border);
    border-radius:12px;background:var(--fw-surface)}
  #framework-main .fw-bracer-arm-tile.fw-selected{border:2px solid var(--fw-accent);padding:3px 11px 3px 3px;background:color-mix(in srgb,var(--fw-accent) 12%,var(--fw-surface))}
  #framework-main .fw-bracer-arm-tile .fw-bracer-arm-pick{flex:1;min-width:0;display:flex;flex-direction:column;align-items:flex-start;gap:2px;
    padding:8px 10px;border:0;background:transparent;box-shadow:none;text-align:left}
  #framework-main .fw-bracer-arm-name{font-weight:700;font-size:15px}
  #framework-main .fw-bracer-arm-state{font-size:12px;color:var(--fw-inactive)}
  #framework-main .fw-bracer-arm-tile.fw-selected .fw-bracer-arm-state{color:var(--fw-accent)}
  #framework-main .fw-cuff-tray{display:flex;flex-wrap:wrap;gap:6px}
  #framework-main .fw-cuff-chip{display:inline-flex;align-items:center;gap:6px;padding:4px 10px 4px 4px}
  #framework-main .fw-cuff-chip .fw-symbol{width:26px;height:26px}
  #framework-main .fw-cuff-view{display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:8px;margin:2px 0 0}
  #framework-main .fw-cuff-view .fw-cuff-facing{min-width:11em;text-align:center}
  #framework-main .fw-cuff-view .fw-cuff-reset{margin-left:8px}
  #framework-main .fw-cuff-rail-label{font-weight:600;pointer-events:none}
  #framework-main .fw-cuff-target{fill:transparent;stroke:#5aeba4;stroke-width:2}
  #framework-main .fw-cuff-target.fw-swap{stroke:var(--fw-accent-blue)}
  #framework-main .fw-cuff-target.fw-blocked{stroke:#ff7878;stroke-dasharray:3 3}
  #framework-main .fw-cuff-target.fw-chosen{fill:#5aeba455;stroke-width:3}
  #framework-main .fw-bracer-stage .fw-bracer-arm.fw-moving{z-index:1000!important;cursor:grabbing;filter:drop-shadow(0 0 6px var(--fw-accent))}
  #framework-main .fw-cuff-wire{position:absolute;left:0;width:100%;pointer-events:none}
  #framework-main .fw-module-unlocked{cursor:grab;touch-action:none;outline:1px dashed var(--fw-border)}
  #framework-main .fw-module-dragging{opacity:.45;cursor:grabbing}
  #framework-main .fw-module-before{box-shadow:0 -4px var(--fw-accent)!important}
  #framework-main .fw-module-after{box-shadow:0 4px var(--fw-accent)!important}
  #framework-main .fw-bracer-frame{border:0;transform-origin:0 0;background:transparent;display:block}
  #framework-main .fw-bracer-stage button{min-width:0;min-height:0;padding:0;border:0;background:transparent;cursor:pointer}
  #framework-main .fw-bracer-stage button .fw-symbol{width:100%;height:100%}
  #framework-main .fw-bracer-stage button:disabled{opacity:.4;cursor:default}
  #framework-main .fw-cuff-stage .fw-bracer-arm{transition:none!important;transform-origin:center center}
  #framework-main .fw-bracer-stage button.fw-active .fw-symbol{filter:drop-shadow(0 0 4px var(--fw-accent))}
  #framework-main .fw-home-divider + .fw-section.fw-section-break{border-top:0;padding-top:0;margin-top:0}
  #framework-main button.fw-strip-btn.fw-armed{background:var(--fw-danger);outline:2px solid #ff8f8a}
  #framework-main button.fw-strip-btn:disabled{opacity:.4}
  #framework-main .fw-strip-gap{width:6px;flex:0 0 6px}
  #framework-main .fw-strip.fw-collapsed{padding:4px 8px}
  #framework-main .fw-strip.fw-collapsed button.fw-strip-btn{width:34px;min-width:34px;height:34px;min-height:34px}
  #framework-main .fw-strip.fw-collapsed button.fw-strip-btn .fw-symbol{width:30px;height:30px}
  #framework-main .fw-strip.fw-collapsed .fw-chip{min-height:30px;font-size:14px}
  #framework-main button.fw-strip-toggle{width:34px;min-width:34px;height:40px;min-height:40px;padding:0;border-radius:20px;
    display:grid;place-items:center;background:transparent;border-color:transparent}
  #framework-main .fw-strip.fw-collapsed button.fw-strip-toggle{height:30px;min-height:30px}
  #framework-main button.fw-strip-toggle .fw-symbol{width:24px;height:24px}
  #framework-main .fw-content{flex:1;min-width:0;min-height:0;overflow:auto;padding:16px 18px 44px}
  #framework-main .fw-rail{width:56px;flex:0 0 56px;align-self:stretch;display:flex;flex-direction:column;
    align-items:center;gap:clamp(3px,1.1vh,8px);padding:14px 5px 10px;border-left:1px solid var(--fw-border);background:var(--fw-surface-raised)}
  #framework-main .fw-rail-bottom{margin-top:auto}
  #framework-main .fw-rail-break{flex:none;align-self:stretch;height:1px;margin-left:6px;margin-right:6px;background:var(--fw-border)}
  #framework-main button.fw-rail-tab{position:relative;width:44px;min-width:44px;height:48px;min-height:48px;
    padding:3px;border:0;background:transparent;display:grid;place-items:center}
  /* On a short panel the buttons draw closer, so Settings stays in reach. */
  #framework-main .fw-rail button.fw-rail-tab{flex:0 1 44px;min-height:34px}
  #framework-main button.fw-rail-tab:hover{background:var(--fw-control-hover)}
  #framework-main button.fw-rail-tab.fw-active{background:var(--fw-selected)}
  #framework-main button.fw-rail-tab.fw-rail-dock{margin-bottom:4px}
  #framework-main button.fw-rail-tab.fw-rail-dock.fw-on{background:var(--fw-control);box-shadow:inset 0 0 0 2px var(--fw-accent)}
  #framework-main button.fw-rail-tab.fw-active::after{content:'';position:absolute;left:10px;right:10px;bottom:2px;
    height:3px;border-radius:3px;background:var(--fw-accent);box-shadow:0 0 8px var(--fw-accent)}
  #framework-main button.fw-rail-tab .fw-symbol{width:var(--fw-rail-icon);height:var(--fw-rail-icon)}
  #framework-main *{scrollbar-color:var(--fw-scroll-thumb) var(--fw-scroll-track)}
  #framework-main::-webkit-scrollbar,#framework-main *::-webkit-scrollbar{width:10px;height:10px}
  #framework-main::-webkit-scrollbar-button,#framework-main *::-webkit-scrollbar-button{display:none;width:0;height:0}
  #framework-main::-webkit-scrollbar-track,#framework-main *::-webkit-scrollbar-track{background:var(--fw-scroll-track);border-radius:10px}
  #framework-main::-webkit-scrollbar-corner,#framework-main *::-webkit-scrollbar-corner{background:transparent}
  #framework-main::-webkit-scrollbar-thumb,#framework-main *::-webkit-scrollbar-thumb{background:linear-gradient(var(--fw-accent-blue),var(--fw-scroll-thumb));border:2px solid var(--fw-scroll-track);border-radius:10px}
  #framework-main .fw-head{display:flex;align-items:center;gap:7px;margin-bottom:7px;font-weight:700;font-size:22px}
  #framework-main .fw-head-time{font-size:13px;font-weight:400;color:var(--fw-inactive);white-space:nowrap}
  #framework-main .fw-head.fw-diagnostics-head .fw-head-title{flex:0 0 auto}
  #framework-main .fw-head-time{margin-right:auto}
  #framework-main .fw-home-divider{height:1px;background:var(--fw-border);margin:0 0 10px}
  #framework-main .fw-grid.fw-home-grid{margin:0 0 12px}
  #framework-main .fw-home-grid + .fw-home-divider{margin:0 0 10px}
  #framework-main .fw-head-title{flex:1;min-width:0}
  #framework-main .fw-head.fw-head-tools{justify-content:flex-end}
  #framework-main .fw-row{display:flex;gap:8px;align-items:center;margin:8px 0;flex-wrap:wrap}
  #framework-main button{background:var(--fw-control);color:var(--fw-text);border:1px solid var(--fw-border);
    padding:9px 13px;min-height:42px;border-radius:8px;font:inherit;cursor:pointer}
  #framework-main button:hover,#framework-main button:focus-visible{background:var(--fw-control-hover);outline:2px solid var(--fw-focus)}
  #framework-main button.fw-primary{background:var(--fw-selected);border-color:var(--fw-accent)}
  #framework-main button.fw-danger{background:var(--fw-danger);border-color:var(--fw-theme-danger-edge,#915166)}
  #framework-main button.fw-symbol-button{width:44px;min-width:44px;height:44px;min-height:44px;padding:2px;
    border:0;background:transparent;display:grid;place-items:center}
  #framework-main button.fw-symbol-button:hover{background:var(--fw-control-hover);border-radius:9px}
  #framework-main .fw-tab{position:relative}
  #framework-main .fw-tab.fw-active::after{content:'';position:absolute;left:10px;right:10px;bottom:-4px;
    height:4px;border:2px solid var(--fw-accent);border-top:0;border-radius:0 0 4px 4px;box-shadow:0 2px 7px var(--fw-accent)}
  #framework-main .fw-state .fw-symbol path:last-child,#framework-main .fw-state .fw-symbol circle{stroke:var(--fw-inactive)}
  #framework-main .fw-state.fw-on .fw-symbol path:last-child,#framework-main .fw-state.fw-on .fw-symbol circle{stroke:var(--fw-accent);filter:drop-shadow(0 0 4px var(--fw-accent))}
  #framework-main .fw-primary-star.fw-on .fw-symbol path:last-child{fill:var(--fw-accent)}
  #framework-main .fw-symbol{width:var(--fw-action-icon);height:var(--fw-action-icon);display:block}
  #framework-main .fw-symbol stop:first-child,#framework-main .fw-logo stop:first-child{stop-color:var(--fw-accent-blue)}
  #framework-main .fw-symbol stop:last-child,#framework-main .fw-logo stop:last-child{stop-color:var(--fw-accent)}
  /* Recording: the record buttons and Capture's rail tab glow red. */
  #framework-main button.fw-record-button{display:inline-flex;align-items:center;gap:6px}
  #framework-main button.fw-record-button .fw-symbol{width:24px;height:24px}
  #framework-main .fw-recording .fw-symbol path:not(:first-of-type),#framework-main button.fw-recording .fw-symbol path:not(:first-of-type){stroke:#ff5a5f}
  #framework-main .fw-rail-tab.fw-recording,#framework-main button.fw-strip-btn.fw-recording{box-shadow:0 0 0 2px #ff5a5f;border-radius:9px}
  #framework-main .fw-rail-tab.fw-attention{box-shadow:0 0 0 2px var(--fw-theme-danger-edge,#915166);border-radius:9px}
  #framework-main .fw-device{display:flex;align-items:center;gap:10px;background:var(--fw-surface-raised);
    padding:8px 10px;border-radius:9px;margin:6px 0;min-width:0}
  #framework-main .fw-device .fw-symbol{width:var(--fw-secondary-icon);height:var(--fw-secondary-icon);flex:0 0 var(--fw-secondary-icon)}
  #framework-main .fw-device-text{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px}
  #framework-main .fw-device-name{overflow-wrap:anywhere}
  #framework-main .fw-device-actions{display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end}
  #framework-main .fw-device-actions button{min-height:36px;padding:6px 10px;font-size:15px}
  #framework-main .fw-battery{color:var(--fw-accent)}
  #framework-main .fw-battery.fw-low{color:var(--fw-accent-blue)}
  #framework-main .fw-battery-meter{display:inline-flex;align-items:center;gap:2px;width:58px;height:16px;
    flex:0 0 58px;--fw-battery-fill-color:var(--fw-accent)}
  #framework-main .fw-battery-meter.fw-low{--fw-battery-fill-color:var(--fw-accent-blue)}
  #framework-main .fw-battery-segment{position:relative;display:block;flex:0 0 13px;height:14px;
    background:var(--fw-control);clip-path:polygon(28% 0,100% 0,72% 100%,0 100%)}
  #framework-main .fw-battery-segment::before{content:'';position:absolute;left:0;top:0;bottom:0;
    width:var(--fw-battery-fill,0%);background:var(--fw-battery-fill-color)}
  #framework-main .fw-battery-percent{min-width:38px;text-align:right;font-variant-numeric:tabular-nums}
  #framework-main .fw-stepper-label{flex-basis:100%}
  #framework-main .fw-stepper-value{min-width:72px;text-align:center;font-variant-numeric:tabular-nums}
  #framework-main .fw-charging{color:#8ee6a8}
  #framework-main .fw-haptic .fw-symbol{filter:hue-rotate(-40deg) saturate(1.3)}
  #framework-main .fw-row .fw-spacer{flex:1}
  #framework-main .fw-splash-preview{display:block;max-width:200px;max-height:200px;object-fit:contain;
    background:var(--fw-surface-raised);border:1px solid var(--fw-border);border-radius:8px;margin:8px auto}
  #framework-main .fw-switch-label{display:flex;align-items:center;gap:12px;font-weight:650;cursor:pointer}
  #framework-main input[type=checkbox]{appearance:none;-webkit-appearance:none;position:relative;margin:0;flex:0 0 52px;
    min-height:0;padding:0;border:0;
    width:52px;height:30px;border-radius:15px;background:var(--fw-inactive);cursor:pointer;transition:background .15s}
  #framework-main input[type=checkbox]::before{content:'';position:absolute;top:3px;left:3px;width:24px;height:24px;
    border-radius:12px;background:#fff;transition:transform .15s}
  #framework-main input[type=checkbox]:checked{background:var(--fw-accent)}
  #framework-main input[type=checkbox]:checked::before{transform:translateX(22px)}
  #framework-main input[type=checkbox]:disabled{opacity:.55}
  #framework-main .fw-switch[aria-busy=true][data-fw-waiting=""]{opacity:1}
  #framework-main .fw-switch[data-fw-waiting=visible]{background:var(--fw-inactive)}
  #framework-main .fw-switch-row .fw-set-control{position:relative}
  #framework-main .fw-switch-progress{position:absolute;top:100%;right:0;margin-top:1px;line-height:13px;
    font-size:11px;color:var(--fw-text);white-space:nowrap;pointer-events:none}
  #framework-main .fw-switch-progress:empty{display:none}
  #framework-main button.fw-symbol-button.fw-searching{background:var(--fw-accent-soft);border-radius:9px;
    animation:fw-search-pulse 1.4s ease-in-out infinite}
  @keyframes fw-search-pulse{50%{opacity:.6}}
  #framework-main .fw-diagnostic-section{margin:14px 0 4px;padding-top:10px;border-top:1px solid #ffffff1f;
    font-size:13px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--fw-inactive)}
  #framework-main .fw-health-state{display:flex;align-items:center;gap:9px;font-weight:650;margin-bottom:6px}
  #framework-main .fw-health-dot{width:12px;height:12px;border-radius:6px;flex:0 0 12px;background:var(--fw-inactive)}
  #framework-main .fw-health-good .fw-health-dot{background:#4fd18b}
  #framework-main .fw-health-degraded .fw-health-dot{background:#ffb35c}
  #framework-main .fw-event{display:grid;grid-template-columns:auto 1fr;gap:2px 9px;padding:6px 0;
    border-top:1px solid #ffffff14;font-size:15px}
  #framework-main .fw-event-time{color:var(--fw-inactive);font-variant-numeric:tabular-nums}
  #framework-main .fw-event-warn .fw-event-text{color:#ffd29a}
  #framework-main .fw-event-bad .fw-event-text{color:#ffb1af}
  #framework-main .fw-event-near{grid-column:2;color:var(--fw-inactive);font-size:13px}
  #framework-main .fw-cal-now{font-size:20px;font-weight:600;margin:6px 0}
  #framework-main .fw-cal-now.fw-cal-warn,#framework-main p.fw-cal-warn{color:#ffd29a}
  #framework-main p.fw-cal-good{color:#8fe3b4}
  #framework-main .fw-cal-dots{display:flex;gap:8px;margin:4px 0 8px}
  #framework-main .fw-cal-dot{width:16px;height:16px;border-radius:8px;border:2px solid var(--fw-inactive)}
  #framework-main .fw-cal-dot.fw-on{background:var(--fw-accent);border-color:var(--fw-accent)}
  #framework-main .fw-cal-meter{position:relative;height:10px;border-radius:5px;background:#ffffff1a;margin:4px 0 8px}
  #framework-main .fw-cal-bar{display:block;height:100%;border-radius:5px;background:#ffb35c}
  #framework-main .fw-cal-bar.fw-on{background:#4fd18b}
  #framework-main .fw-cal-need{position:absolute;left:50%;top:-3px;bottom:-3px;width:2px;background:var(--fw-text, #fff)}
  #framework-main .fw-code{font-family:monospace;background:var(--fw-surface-raised);padding:8px;border-radius:7px;overflow-wrap:anywhere}
  #framework-main .fw-notes{font:inherit;font-size:.92em;white-space:pre-wrap;overflow-wrap:anywhere;max-height:320px;overflow:auto;margin:0;background:var(--fw-surface-raised);padding:10px;border-radius:7px}
  #framework-main .fw-tile-edit{position:absolute;top:0;left:0;z-index:2;width:31px!important;
    min-width:31px!important;height:31px!important;min-height:31px!important;padding:0!important}
  #framework-main .fw-tile-edit .fw-symbol{width:var(--fw-secondary-icon);height:var(--fw-secondary-icon)}
  #framework-main .fw-icon-results{display:grid;grid-template-columns:repeat(auto-fill,minmax(var(--fw-icon-result-min,78px),1fr));gap:6px;
    max-height:300px;overflow:auto;padding:2px}
  #framework-main button.fw-icon-option{display:flex;flex-direction:column;align-items:center;gap:4px;padding:6px 3px;
    font-size:11px;overflow-wrap:anywhere;min-width:0}
  #framework-main button.fw-icon-option:disabled{opacity:.45}
  #framework-main .fw-folder-row{display:flex;align-items:center;gap:6px;margin:8px 0}
  #framework-main button.fw-folder,#framework-main .fw-quick-access-heading{flex:1;min-width:0;display:flex;align-items:center;gap:9px;text-align:left;font-weight:650}
  #framework-main .fw-quick-access-heading{margin:0;padding:9px 13px;min-height:42px;box-sizing:border-box;
    font-size:inherit;background:var(--fw-control);border:1px solid var(--fw-border);border-radius:8px}
  #framework-main .fw-folder-name{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  #framework-main .fw-folder-count{flex:none;margin-left:auto;color:var(--fw-accent);font-variant-numeric:tabular-nums}
  #framework-main .fw-folder-row.fw-unlocked button.fw-folder{cursor:grab;touch-action:none;user-select:none}
  #framework-main .fw-folder-row.fw-dragging button.fw-folder{cursor:grabbing}
  #framework-main button.fw-folder-gear{width:38px;min-width:38px;height:38px;min-height:38px}
  #framework-main button.fw-folder-gear .fw-symbol{width:var(--fw-secondary-icon);height:var(--fw-secondary-icon)}
  #framework-main button:disabled{opacity:.44;cursor:default}
  #framework-main input,#framework-main select{font:inherit;min-height:42px;border-radius:7px;
    background:var(--fw-control);color:var(--fw-text);border:1px solid var(--fw-border);padding:7px;max-width:100%}
  #framework-main .fw-list{margin:8px 0 15px;display:flex;flex-direction:column;gap:8px}
  #framework-main .fw-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(var(--fw-tile-min),1fr));gap:var(--fw-grid-gap);
    margin:10px 0 18px;min-height:36px;border-radius:10px}
  #framework-main .fw-grid.fw-unlocked{outline:1px dashed var(--fw-border);padding:5px}
  #framework-main .fw-tile{position:relative;min-width:0;padding:6px;border:1px solid var(--fw-border);
    border-radius:10px;background:var(--fw-surface-raised)}
  #framework-main .fw-unlocked .fw-tile{touch-action:none}
  #framework-main .fw-tile,#framework-main .fw-tile *{user-select:none;-webkit-user-select:none;-webkit-user-drag:none}
  #framework-main .fw-drop-into{outline:2px solid var(--fw-accent)!important;outline-offset:2px;
    background:var(--fw-selected)!important;box-shadow:0 0 12px var(--fw-accent)}
  #framework-main .fw-folder-row{position:relative}
  #framework-main .fw-tile.fw-drop-before::before,#framework-main .fw-tile.fw-drop-after::after{
    content:'';position:absolute;top:5px;bottom:5px;width:4px;border-radius:3px;z-index:4;
    background:var(--fw-accent);box-shadow:0 0 9px var(--fw-accent)}
  #framework-main .fw-tile.fw-drop-before::before{left:-7px}
  #framework-main .fw-tile.fw-drop-after::after{right:-7px}
  #framework-main .fw-folder-row.fw-drop-before::before,#framework-main .fw-folder-row.fw-drop-after::after{
    content:'';position:absolute;left:5px;right:5px;height:4px;border-radius:3px;z-index:4;
    background:var(--fw-accent);box-shadow:0 0 9px var(--fw-accent)}
  #framework-main .fw-folder-row.fw-drop-before::before{top:-6px}
  #framework-main .fw-folder-row.fw-drop-after::after{bottom:-6px}
  #framework-main .fw-drag-hint{position:absolute;left:calc((100% - 56px)/2);bottom:57px;
    transform:translateX(-50%);display:none;z-index:9;max-width:calc(100% - 90px);padding:5px 11px;
    border:1px solid var(--fw-accent);border-radius:8px;background:var(--fw-surface-raised);
    color:var(--fw-text);font-size:13px;text-align:center;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;
    pointer-events:none;box-shadow:0 0 8px var(--fw-accent)}
  #framework-main.fw-drag-active .fw-drag-hint{display:block}
  #framework-main .fw-label{margin-bottom:-4px}
  #framework-main .fw-choices{display:flex;flex-wrap:wrap;gap:7px}
  #framework-main .fw-picker{position:relative}
  #framework-main button.fw-picker-toggle{width:100%;display:flex;align-items:center;gap:9px;text-align:left}
  #framework-main .fw-picker-name{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  #framework-main .fw-picker-list{max-height:230px;overflow:auto;display:flex;flex-direction:column;gap:3px;
    margin-top:6px;padding:5px;border:1px solid var(--fw-accent-soft);border-radius:11px;background:var(--fw-surface-raised);
    box-shadow:0 10px 26px #00000059}
  #framework-main button.fw-picker-option{display:flex;align-items:center;gap:9px;width:100%;text-align:left;background:transparent}
  #framework-main button.fw-picker-option{border-color:transparent;border-radius:8px;min-height:38px}
  #framework-main button.fw-picker-option:hover{background:var(--fw-control-hover)}
  #framework-main button.fw-picker-option[aria-selected="true"]{background:var(--fw-selected);border-color:transparent;
    box-shadow:inset 3px 0 0 var(--fw-accent)}
  #framework-main .fw-picker-option span:last-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  #framework-main .fw-picker-app-row{display:flex;align-items:stretch;gap:5px;min-height:52px}
  #framework-main .fw-picker-app-row .fw-picker-option{flex:1;min-width:0}
  #framework-main button.fw-ignore-app{flex:none;width:52px;min-width:52px;min-height:52px;padding:4px;border-radius:7px;
    color:var(--fw-inactive);background:transparent}
  #framework-main button.fw-ignore-app:hover{color:var(--fw-accent);border-color:var(--fw-accent)}
  #framework-main .fw-ignored-card{margin:16px 0 8px;border:1px solid var(--fw-border);
    border-radius:10px;background:var(--fw-surface-raised);overflow:hidden}
  #framework-main button.fw-ignored-toggle{display:flex;align-items:center;justify-content:space-between;
    width:100%;border:0;border-radius:0;background:transparent;text-align:left;font-weight:650}
  #framework-main .fw-ignored-body{padding:0 12px 8px;border-top:1px solid var(--fw-border)}
  #framework-main .fw-ignored-row{display:flex;align-items:center;gap:8px;margin:5px 0}
  #framework-main .fw-ignored-row span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  #framework-main button.fw-restore{flex:none;min-width:86px;padding:6px 10px;white-space:nowrap}
  #framework-main .fw-compact-row{display:flex;align-items:center;gap:8px;flex-wrap:nowrap;margin:8px 0}
  #framework-main .fw-compact-row .fw-grow{flex:1;min-width:0}
  #framework-main button.fw-compact{width:42px;min-width:42px;padding:5px}
  #framework-main .fw-body{position:relative}
  #framework-main .fw-context-menu{position:fixed;z-index:30;display:flex;flex-direction:column;min-width:150px;padding:5px;
    border:1px solid var(--fw-accent);border-radius:10px;background:var(--fw-surface);box-shadow:0 8px 24px rgba(0,0,0,.45)}
  #framework-main .fw-context-menu button.fw-context-item{justify-content:flex-start;text-align:left;min-height:0;padding:7px 12px;
    border:0;border-radius:7px;background:transparent;font-weight:600}
  #framework-main .fw-context-menu button.fw-context-item:hover,#framework-main .fw-context-menu button.fw-context-item:focus-visible{
    background:color-mix(in srgb,var(--fw-accent) 18%,var(--fw-surface))}
  #framework-main .fw-context-menu button.fw-context-danger{color:#ff8f8a}
  #framework-main .fw-confirm-backdrop{position:absolute;inset:0;z-index:10;display:grid;place-items:center;
    padding:16px;background:#000b;border-radius:inherit}
  #framework-main .fw-confirm{width:min(100%,350px);padding:18px;border:1px solid var(--fw-accent);
    border-radius:11px;background:var(--fw-surface-raised);box-shadow:0 15px 35px #000b}
  #framework-main button.fw-choice{display:flex;align-items:center;gap:8px;font-size:15px;padding:6px 11px}
  #framework-main button.fw-choice[aria-checked="true"]{background:var(--fw-selected);border-color:var(--fw-accent);
    box-shadow:0 0 0 2px var(--fw-accent-soft)}
  #framework-main button.fw-choice .fw-app-icon-shell{width:var(--fw-choice-icon);height:var(--fw-choice-icon);padding:2px}
  #framework-main button.fw-choice .fw-tile-icon{width:var(--fw-choice-image);height:var(--fw-choice-image)}
  #framework-main button.fw-choice .fw-tile-fallback{font-size:13px}
  #framework-main .fw-tile.fw-selected{border-color:var(--fw-accent);box-shadow:0 0 0 2px var(--fw-accent-soft)}
  #framework-main .fw-tile.fw-dragging{opacity:.76;border-color:var(--fw-accent);box-shadow:0 0 10px var(--fw-accent)}
  #framework-main .fw-folder-row.fw-dragging{opacity:.76}
  #framework-main .fw-trash-zone{position:absolute;left:calc((100% - 56px)/2);bottom:9px;transform:translateX(-50%);
    z-index:9;display:none;align-items:center;gap:7px;padding:7px 15px;border:2px solid var(--fw-theme-danger-edge,#915166);
    border-radius:12px;background:var(--fw-danger);box-shadow:0 6px 22px #000b;color:var(--fw-text)}
  #framework-main.fw-drag-active .fw-trash-zone{display:flex}
  #framework-main .fw-trash-zone:hover,#framework-main .fw-trash-zone.fw-drop-target{background:var(--fw-theme-danger-hover,#8d3a53);
    border-color:var(--fw-accent);box-shadow:0 0 14px var(--fw-accent),0 6px 22px #000b;
    transform:translateX(-50%) scale(1.08)}
  #framework-main .fw-trash-zone .fw-symbol{width:27px;height:27px;pointer-events:none}
  #framework-main .fw-tile-button{width:100%;min-height:var(--fw-tile-height);display:flex;flex-direction:column;align-items:center;
    justify-content:center;gap:5px;padding:5px;border:0;background:transparent;overflow-wrap:anywhere;font-size:12px}
  #framework-main .fw-tile-button:hover{background:var(--fw-control-hover)}
  #framework-main .fw-app-icon-shell{width:var(--fw-icon-shell);height:var(--fw-icon-shell);padding:3px;display:grid;place-items:center;
    background:linear-gradient(135deg,var(--fw-accent-blue),var(--fw-accent));clip-path:polygon(27% 0,73% 0,100% 27%,100% 73%,73% 100%,27% 100%,0 73%,0 27%)}
  #framework-main .fw-app-icon-face{width:100%;height:100%;display:grid;place-items:center;
    background:var(--fw-surface);clip-path:polygon(27% 0,73% 0,100% 27%,100% 73%,73% 100%,27% 100%,0 73%,0 27%)}
  #framework-main .fw-tile-icon{width:var(--fw-tile-icon);height:var(--fw-tile-icon);object-fit:contain}
  #framework-main .fw-tile-fallback{font-size:18px;font-weight:750;color:var(--fw-text)}
  #framework-main .fw-tile-name{width:100%;text-align:center;line-height:1.15;overflow-wrap:anywhere}
  #framework-main .fw-tile-close{position:absolute;top:0;right:0;z-index:2;width:31px!important;
    min-width:31px!important;height:31px!important;min-height:31px!important;padding:0!important}
  #framework-main .fw-tile-close .fw-symbol{width:var(--fw-secondary-icon);height:var(--fw-secondary-icon)}
  #framework-main .fw-count{position:absolute;bottom:4px;left:6px;min-width:18px;height:18px;border-radius:9px;background:var(--fw-accent);color:var(--fw-surface);font-size:12px;line-height:18px;text-align:center}
  #framework-main .fw-running{position:absolute;bottom:4px;left:50%;width:14px;height:3px;margin-left:-7px;border-radius:2px;background:var(--fw-accent-blue)}
  #framework-main .fw-item{background:var(--fw-surface-raised);padding:9px;border-radius:9px;display:flex;
    justify-content:space-between;align-items:center;gap:9px;min-width:0}
  #framework-main .fw-item-label{flex:1;min-width:0;overflow-wrap:anywhere}
  #framework-main .fw-foldout{margin:4px 0 14px 12px;padding:5px 0 3px 12px;border-left:2px solid var(--fw-border)}
  #framework-main .fw-muted{color:var(--fw-inactive);font-size:14px}
  #framework-main .fw-section{font-weight:650;margin:16px 0 7px;font-size:18px}
  #framework-main .fw-section.fw-section-break{border-top:1px solid var(--fw-border);padding-top:14px;margin-top:17px}
  #framework-main .fw-section-row{display:flex;align-items:center;gap:8px;margin:16px 0 7px}
  #framework-main .fw-section-row .fw-section{margin:0;flex:1;min-width:0}
  #framework-main .fw-section-row .fw-system-wide{margin:0;white-space:nowrap;font-size:14px}
  #framework-main button.fw-icon-size{width:52px;height:52px;min-height:52px;padding:0;border:0;background:transparent;
    display:grid;place-items:center;clip-path:polygon(27% 0,73% 0,100% 27%,100% 73%,73% 100%,27% 100%,0 73%,0 27%)}
  /* Hover, focus and the chosen size fill the octagon itself: behind it they would hide under the
     larger sizes (L fills all but a sliver of its button). */
  #framework-main button.fw-icon-size:hover .fw-size-example-label,
  #framework-main button.fw-icon-size:focus-visible .fw-size-example-label{background:var(--fw-control-hover)}
  #framework-main button.fw-icon-size[aria-pressed=true] .fw-size-example-label{background:var(--fw-selected)}
  #framework-main .fw-size-example{display:grid;place-items:center;font-weight:800;color:var(--fw-text);line-height:1;
    background:linear-gradient(135deg,var(--fw-accent-blue),var(--fw-accent));
    clip-path:polygon(27% 0,73% 0,100% 27%,100% 73%,73% 100%,27% 100%,0 73%,0 27%)}
  #framework-main .fw-size-example-label{width:calc(100% - 4px);height:calc(100% - 4px);display:grid;place-items:center;
    background:var(--fw-surface);clip-path:polygon(27% 0,73% 0,100% 27%,100% 73%,73% 100%,27% 100%,0 73%,0 27%)}
  #framework-main .fw-size-example-small{width:25px;height:25px;font-size:13px}
  #framework-main .fw-size-example-medium{width:34px;height:34px;font-size:17px}
  #framework-main .fw-size-example-large{width:43px;height:43px;font-size:21px}
  #framework-main .fw-error{color:#ffb1af;font-size:14px;margin:7px 0}
  #framework-main .fw-form{display:flex;flex-direction:column;gap:10px;margin-top:12px}
  #framework-main .fw-form label{display:flex;flex-direction:column;gap:5px}
  #framework-main .fw-theme-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(135px,1fr));gap:9px}
  #framework-main button.fw-theme-card{display:flex;flex-direction:column;align-items:flex-start;gap:8px;text-align:left;min-width:0}
  #framework-main button.fw-theme-card[aria-pressed="true"]{outline:2px solid var(--fw-focus)}
  #framework-main .fw-theme-swatches{display:flex;gap:5px;max-width:100%;min-width:0;padding-right:3px;box-sizing:border-box}
  #framework-main .fw-theme-swatch{width:23px;height:23px;border-radius:50%;border:1px solid var(--fw-border)}
  #framework-main .fw-theme-swatches .fw-theme-swatch{flex:0 1 23px;min-width:12px;height:auto;aspect-ratio:1}
  #framework-main .fw-theme-dialog{width:min(100%,470px);max-height:calc(100% - 20px);overflow:auto}
  #framework-main .fw-movie-dialog{width:min(100%,470px);max-height:calc(100% - 20px);overflow:auto}
  #framework-main .fw-movie-dialog .fw-movie-item{margin:6px 0}
  #framework-main .fw-theme-colors{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px;margin:10px 0}
  #framework-main button.fw-theme-color{display:flex;align-items:center;gap:7px;min-width:0;text-align:left;font-size:14px;padding:5px 7px}
  #framework-main .fw-theme-color .fw-theme-swatch{flex:0 0 23px}
  #framework-main .fw-color-picker{padding:9px;border:1px solid var(--fw-border);border-radius:8px;background:var(--fw-surface)}
  #framework-main .fw-color-presets{display:grid;grid-template-columns:repeat(8,1fr);gap:5px;margin:8px 0}
  #framework-main button.fw-color-choice{width:100%;min-width:0;min-height:34px;padding:0;border-radius:6px}
  #framework-main .fw-hue-sample{width:28px;height:28px;flex:0 0 28px;border-radius:8px;border:1px solid var(--fw-border)}
  #framework-main .fw-color-sliders{display:grid;gap:4px}
  #framework-main .fw-kb-preview{display:grid;gap:4px;padding:8px;border-radius:10px;background:var(--kb-bg);border:1px solid var(--fw-border)}
  #framework-main .fw-kb-row{display:flex;gap:4px;justify-content:center}
  #framework-main .fw-kb-key{flex:0 1 30px;min-width:0;height:30px;display:flex;align-items:center;justify-content:center;font-size:12px;
    color:var(--kb-label);background:var(--kb-key);border-radius:var(--kb-radius);box-shadow:var(--kb-shadow);overflow:hidden}
  #framework-main .fw-kb-special{flex-basis:44px;background:var(--kb-special)}
  #framework-main .fw-kb-active{flex-basis:52px;background:var(--kb-active);font-weight:700}
  #framework-main .fw-kb-space{flex:0 1 220px}
  #framework-main .fw-kb-focus{background:var(--kb-hi);color:var(--kb-on-hi);box-shadow:var(--kb-shadow-hi)}
  #framework-main .fw-kb-pressed{background:var(--kb-pressed);color:var(--kb-on-pressed);box-shadow:var(--kb-shadow-pressed)}
  #framework-main .fw-kbl-grid{position:relative;container-type:inline-size;width:100%}
  #framework-main .fw-kbl-key{position:absolute;height:auto;min-width:0;box-sizing:border-box;font-size:10px;font-size:calc(100cqw / var(--kbl-units) * .3);overflow:hidden;white-space:nowrap}
  #framework-main .fw-kbl-long{font-size:8px;font-size:calc(100cqw / var(--kbl-units) * .22)}
  #framework-main .fw-kb-color-name{display:flex;flex-direction:column;min-width:0}
  #framework-main .fw-color-sliders label{display:grid;grid-template-columns:80px 1fr;align-items:center;font-size:13px}
  #framework-main .fw-color-sliders input[type=range]{width:100%;min-height:32px;padding:0;accent-color:var(--fw-accent)}
  #framework-main .fw-movie-picker{position:relative}
  #framework-main button.fw-movie-toggle{width:100%;text-align:left}
  #framework-main .fw-movie-options{max-height:210px;overflow:auto;display:flex;flex-direction:column;gap:2px;padding:5px;
    border:1px solid var(--fw-accent-soft);border-radius:11px;background:var(--fw-surface-raised);box-shadow:0 10px 26px #00000059}
  #framework-main .fw-movie-options button{display:block;width:100%;min-height:38px;text-align:left;border:0;border-radius:8px;
    background:transparent}
  #framework-main .fw-movie-options button:hover{background:var(--fw-control-hover)}
  #framework-main .fw-movie-options button[aria-selected="true"]{background:var(--fw-selected);box-shadow:inset 3px 0 0 var(--fw-accent)}
  #framework-main .fw-movie-group{padding:7px 10px 3px;font-size:13px;color:var(--fw-inactive);border-top:1px solid var(--fw-border)}
  #framework-main .fw-movie-current{margin:0 0 7px}
  #framework-main .fw-system-wide{margin-top:12px}
  #framework-main .fw-dialog-head{display:flex;align-items:center;gap:8px;margin:-6px -6px 4px 0}
  #framework-main .fw-dialog-head strong{flex:1;min-width:0}
  #framework-main .fw-dialog-head .fw-symbol-button,#framework-main .fw-field-row .fw-symbol-button{flex:none}
  #framework-main .fw-field-row{display:flex;align-items:center;gap:8px}
  #framework-main .fw-field-row input{flex:1;min-width:0}
  #framework-main button.fw-theme-new{justify-content:center;border-style:dashed}
  #framework-main .fw-picker-head{display:flex;align-items:center;gap:8px}
  #framework-main .fw-picker-head strong{flex:1}
  #framework-main .fw-locked{opacity:.55}
  #framework-main .fw-locked :disabled{opacity:1}
  #framework-main .fw-stream-note{margin:4px 0 8px}
  #framework-main button.fw-color-choice[aria-pressed="true"]{outline:3px solid var(--fw-focus);outline-offset:1px}
  #framework-main .fw-color-picker .fw-theme-swatch{display:inline-block;vertical-align:middle;margin-left:8px}
  #framework-main .fw-video-dialog{width:min(100%,470px);max-height:calc(100% - 20px);overflow:auto}
  #framework-main .fw-video-dialog video{display:block;width:100%;max-height:300px;background:#000;border-radius:8px;margin:10px 0}
  #framework-main .fw-movie-list{display:flex;flex-direction:column;gap:5px}
  #framework-main .fw-movie-item{padding:8px 10px;border:1px solid var(--fw-border);border-radius:8px;background:var(--fw-surface-raised)}
  #framework-main .fw-preview{display:flex;gap:10px;align-items:center;background:var(--fw-surface-raised);padding:10px;border-radius:9px}
  #framework-main .fw-cooling-status{display:flex;align-items:center;gap:9px;padding:10px 12px;
    border:1px solid var(--fw-border);border-radius:10px;background:var(--fw-surface-raised);margin:8px 0 14px}
  #framework-main .fw-cooling-dot{width:10px;height:10px;flex:none;border-radius:50%;
    background:var(--fw-accent);box-shadow:0 0 9px var(--fw-accent)}
  #framework-main .fw-cooling-status.fw-alert .fw-cooling-dot{background:var(--fw-theme-danger-edge,#915166);box-shadow:none}
  #framework-main .fw-cooling-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:9px}
  #framework-main .fw-diagnostic-card{margin:12px 0;padding:11px;border:1px solid var(--fw-border);
    border-radius:10px;background:var(--fw-surface-raised)}
  #framework-main .fw-diagnostic-title{font-size:18px;font-weight:700;margin-bottom:8px}
  #framework-main .fw-diagnostic-row{display:flex;align-items:baseline;justify-content:space-between;gap:10px;
    padding:5px 0;border-top:1px solid var(--fw-border)}
  #framework-main .fw-diagnostic-row span:last-child{text-align:right;font-variant-numeric:tabular-nums}
  #framework-main .fw-cooling-card{padding:13px;border:1px solid var(--fw-border);border-radius:10px;
    background:var(--fw-surface-raised);min-width:0}
  #framework-main .fw-cooling-value{display:block;color:var(--fw-text);font-size:25px;font-weight:700;line-height:1.2}
  #framework-main .fw-cooling-label{display:block;color:var(--fw-inactive);font-size:13px;margin-top:4px}
  #framework-main .fw-cooling-profile{margin:16px 0 8px}
  #framework-main .fw-cooling-profile-row{display:flex;align-items:center;gap:8px}
  #framework-main button.fw-cooling-profile-toggle{flex:1;min-width:0;width:100%;text-align:left}
  #framework-main .fw-cooling-live .fw-curve-preview{margin:9px 0}
  #framework-main .fw-curve-row{display:flex;align-items:center;gap:8px;margin:6px 0}
  #framework-main .fw-curve-temp{flex:1;min-width:0}
  #framework-main .fw-curve-pwm{min-width:42px;text-align:center;font-weight:700}
  #framework-main button.fw-curve-step{min-width:42px;padding:5px}
  #framework-main .fw-curve-preview{width:100%;height:118px;margin:7px 0;display:block;
    border:1px solid var(--fw-border);border-radius:8px;background:var(--fw-surface-raised)}
  /* Collapsible cards: one per section on Diagnostics, Customization and Tweaks. */
  #framework-main .fw-card{margin:10px 0;border:1px solid var(--fw-border);border-radius:10px;
    background:var(--fw-surface-raised);overflow:hidden}
  #framework-main button.fw-card-head{display:flex;align-items:center;gap:8px;width:100%;min-height:44px;padding:8px 12px;
    border:0;border-radius:0;background:transparent;text-align:left;font-weight:700;font-size:18px}
  #framework-main button.fw-card-head:hover{background:var(--fw-control-hover)}
  #framework-main .fw-card-title{flex:1;min-width:0}
  #framework-main .fw-card-head .fw-chevron{color:var(--fw-accent)}
  #framework-main .fw-card-body{padding:8px 12px 10px;border-top:1px solid var(--fw-border)}
  #framework-main .fw-card-body .fw-label{margin:6px 0 5px}
  #framework-main .fw-card-body .fw-movie-picker{margin:6px 0}
  #framework-main .fw-card-body .fw-item,#framework-main .fw-card-body .fw-device,
  #framework-main .fw-card-body .fw-cooling-status{background:var(--fw-surface)}
  /* Icon buttons with one meaning everywhere: save, remove, preview. */
  #framework-main button.fw-symbol-button.fw-armed{background:var(--fw-danger);outline:2px solid #ff8f8a;border-radius:9px}
  #framework-main button.fw-symbol-button:disabled{opacity:.35}
  #framework-main .fw-power-mark{width:22px;height:22px;flex:0 0 22px;display:inline-block;vertical-align:middle}
  #framework-main .fw-battery-chip{display:inline-flex;align-items:center;gap:5px;vertical-align:middle}
  /* Volume row inside the Command Bar. */
  #framework-main .fw-strip-row{flex:1 0 100%;display:flex;align-items:center;gap:8px;padding:2px 4px 0}
  #framework-main .fw-strip-row input[type=range]{flex:1;min-width:0;min-height:34px;padding:0;accent-color:var(--fw-accent)}
  #framework-main .fw-strip-row .fw-volume-value{min-width:44px;text-align:right;font-variant-numeric:tabular-nums;font-size:14px}
  #framework-main .fw-mirror-row{min-height:40px}
  #framework-main .fw-mirror-label{flex:1;min-width:0;display:flex;flex-direction:column;line-height:1.2}
  #framework-main .fw-mirror-label small{opacity:.72;font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  #framework-main .fw-mirror-device .fw-picker{flex:1;min-width:0}
  /* Streaming card inside the Command Bar: a card per link, then the general state. */
  #framework-main .fw-stream-panel{flex:1 0 100%;display:grid;gap:5px;padding:2px 2px 0}
  #framework-main .fw-stream-link{border:1px solid var(--fw-border);border-radius:9px;background:var(--fw-surface-raised);overflow:hidden}
  #framework-main button.fw-stream-head{display:flex;align-items:center;gap:9px;width:100%;min-height:42px;padding:4px 10px;
    border:0;border-radius:0;background:transparent;text-align:left;font-size:15px;font-weight:650}
  #framework-main button.fw-stream-head:hover{background:var(--fw-control-hover)}
  #framework-main .fw-stream-head .fw-stream-name{flex:1;min-width:0}
  #framework-main .fw-stream-state{font-weight:400;color:var(--fw-inactive);font-size:14px}
  #framework-main .fw-stream-state.fw-live{color:var(--fw-accent)}
  #framework-main .fw-stream-head .fw-symbol{width:18px;height:18px;flex:0 0 18px}
  #framework-main .fw-steam-icon{width:30px;height:30px;flex:0 0 30px;display:block;color:var(--fw-text)}
  #framework-main .fw-stream-body{padding:2px 10px 6px;border-top:1px solid var(--fw-border);font-size:14px}
  #framework-main .fw-stream-body .fw-diagnostic-row{padding:3px 0;border-top:0}
  #framework-main .fw-stream-general{display:flex;align-items:center;gap:9px;padding:2px 4px;font-size:15px}
  #framework-main .fw-stream-general .fw-stream-name{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  #framework-main .fw-stream-general button{min-height:36px;padding:5px 11px;font-size:14px}
  /* Playspaces: the status line, the tools (octagon buttons), and a row per playspace (tap to use it). */
  #framework-main .fw-playspace-status{display:flex;align-items:center;gap:9px;padding:4px 2px 8px;font-size:16px;font-weight:650}
  #framework-main .fw-playspace-status.fw-error{color:#ffb1af}
  #framework-main .fw-playspace-tools{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:2px 0 10px}
  #framework-main .fw-playspace{display:flex;align-items:center;gap:8px;margin:0 0 6px}
  #framework-main button.fw-playspace-pick{flex:1;min-width:0;display:flex;align-items:center;gap:10px;min-height:52px;
    padding:6px 12px;text-align:left;border:1px solid var(--fw-border);border-radius:9px;background:var(--fw-surface-raised)}
  #framework-main button.fw-playspace-pick:hover:not(:disabled){background:var(--fw-control-hover)}
  #framework-main .fw-playspace.fw-on button.fw-playspace-pick{border-color:var(--fw-accent);background:var(--fw-selected);
    box-shadow:0 0 0 1px var(--fw-accent) inset}
  #framework-main .fw-playspace.fw-elsewhere button.fw-playspace-pick{opacity:.55}
  #framework-main .fw-playspace-pick .fw-symbol{width:28px;height:28px;flex:0 0 28px}
  #framework-main .fw-playspace-text{display:grid;min-width:0;gap:1px}
  #framework-main .fw-playspace-name{font-size:16px;font-weight:650;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  #framework-main .fw-playspace-detail{font-size:13px;color:var(--fw-inactive);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  #framework-main .fw-playspace-editor{padding:2px 0 4px 12px;border-left:2px solid var(--fw-accent);margin:0 0 4px}
  /* Saved Playspaces' card: each row (and an open editor) inset from its edges. */
  #framework-main .fw-group-body>.fw-playspace{margin:0;padding:6px 8px}
  #framework-main .fw-group-body>.fw-playspace-editor{margin:0;padding:6px 8px 6px 18px;border-left:0;
    box-shadow:inset 10px 0 0 var(--fw-surface-raised),inset 12px 0 0 var(--fw-accent)}
  #framework-main .fw-playspace-card .fw-playspace-tools{padding:2px 4px 4px}
  #framework-main .fw-playspace-card .fw-playspace{margin:0}
  #framework-main .fw-playspace-card button.fw-playspace-pick{min-height:44px}
  /* Notifications: a bell left of the battery with an unread badge, and its card in the bar. */
  #framework-main .fw-note-badge{position:absolute;top:0;right:0;min-width:17px;height:17px;padding:0 4px;border-radius:9px;
    background:var(--fw-accent);color:var(--fw-surface);font-size:11px;font-weight:800;line-height:17px;text-align:center;
    box-shadow:0 0 6px var(--fw-accent);pointer-events:none}
  #framework-main .fw-note-panel{flex:1 0 100%;display:grid;gap:5px;padding:2px 2px 0}
  #framework-main .fw-note-head{display:flex;align-items:center;gap:8px;padding:2px 4px}
  #framework-main .fw-note-head .fw-symbol{width:30px;height:30px;flex:0 0 30px}
  #framework-main .fw-note-title{flex:1;font-size:16px;font-weight:700}
  #framework-main .fw-note-head button{min-height:34px;padding:4px 10px;font-size:13px}
  #framework-main .fw-note{display:flex;align-items:center;gap:8px;padding:5px 6px;border:1px solid var(--fw-border);
    border-radius:9px;background:var(--fw-surface-raised)}
  #framework-main .fw-note.fw-unread{border-left:3px solid var(--fw-accent)}
  #framework-main .fw-note>.fw-symbol{width:32px;height:32px;flex:0 0 32px}
  #framework-main .fw-note-text{flex:1;min-width:0}
  #framework-main .fw-note-line{display:flex;gap:8px;align-items:baseline}
  #framework-main .fw-note-name{flex:1;min-width:0;font-size:14px;font-weight:700;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  #framework-main .fw-note:not(.fw-unread) .fw-note-name{font-weight:500;color:var(--fw-inactive)}
  #framework-main .fw-note-time{font-size:12px;color:var(--fw-inactive);white-space:nowrap}
  #framework-main .fw-note-detail{font-size:13px;color:var(--fw-inactive);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  #framework-main button.fw-note-more{justify-self:center;min-height:32px;padding:3px 12px;font-size:13px}
  #framework-main .fw-stream-empty{padding:4px 6px;font-size:14px;color:var(--fw-inactive)}
  /* Navigation bar on the left of the panel instead of the right. */
  #framework-main.fw-nav-left .fw-body{flex-direction:row-reverse}
  #framework-main.fw-nav-left .fw-rail{border-left:0;border-right:1px solid var(--fw-border)}
  #framework-main.fw-nav-left .fw-body.fw-module-closed{align-self:flex-start}
  #framework-main.fw-nav-left .fw-body.fw-module-closed .fw-rail{border-right:0}
  #framework-main.fw-nav-left .fw-drag-hint,#framework-main.fw-nav-left .fw-trash-zone{left:calc(56px + (100% - 56px)/2)}
  #framework-main .fw-two-col{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 14px}
  #framework-main .fw-two-col .fw-section{font-size:15px;color:var(--fw-inactive);margin:4px 0 2px}
  #framework-main .fw-two-col .fw-row{flex-wrap:nowrap;margin:6px 0}
  /* Colour picker: a saturation/brightness field, a hue strip and quick swatches. */
  #framework-main .fw-pick{display:grid;gap:8px;margin:6px 0 10px}
  #framework-main .fw-pick-head{display:flex;align-items:center;gap:8px;font-size:14px}
  #framework-main .fw-pick-head span:first-child{flex:1}
  #framework-main .fw-pick-field,#framework-main .fw-pick-hue{position:relative;border:1px solid var(--fw-border);
    border-radius:8px;touch-action:none;cursor:crosshair;overflow:hidden}
  #framework-main .fw-pick-field{height:120px}
  #framework-main .fw-pick-hue{height:34px;background:linear-gradient(to right,#f00,#ff0,#0f0,#0ff,#00f,#f0f,#f00)}
  #framework-main .fw-pick-knob{position:absolute;width:16px;height:16px;margin:-8px 0 0 -8px;border-radius:50%;
    border:2px solid #fff;box-shadow:0 0 0 1px #000,0 0 4px #000;pointer-events:none}
  #framework-main .fw-pick-hue .fw-pick-knob{top:50%;height:26px;margin-top:-13px;width:10px;margin-left:-5px;border-radius:5px}
  #framework-main .fw-pick-swatches{display:flex;gap:4px}
  #framework-main button.fw-pick-swatch{flex:1;min-width:0;min-height:30px;padding:0;border-radius:6px}
  #framework-main .fw-splash-stage{position:relative;width:100%;max-width:100%;box-sizing:border-box;aspect-ratio:1;
    margin:8px 0 4px;border-radius:8px;overflow:hidden;background:#000;border:1px solid var(--fw-border)}
  #framework-main .fw-splash-stage img{position:absolute;inset:0;width:100%;height:100%;object-fit:contain}
  #framework-main .fw-splash-stage .fw-splash-note{position:absolute;left:8px;right:8px;top:50%;transform:translateY(-50%);
    margin:0;text-align:center}
  #framework-main .fw-offline{margin:0 0 8px}
  /* Customization, Tweaks and Settings share one layout: a tab bar, then titled groups of rows,
     each row a label (with a one-line hint) on the left and its control on the right. */
  #framework-main .fw-subnav{display:flex;gap:3px;padding:3px;margin:0 0 14px;border:1px solid var(--fw-border);
    border-radius:12px;background:var(--fw-surface-raised)}
  #framework-main .fw-subnav button{flex:1 1 0;min-width:0;min-height:40px;padding:5px 6px;border:0;border-radius:9px;
    background:transparent;color:var(--fw-inactive);font-size:15px;font-weight:650;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  #framework-main .fw-subnav.fw-subnav-dense button{flex:1 1 auto;padding:5px 4px;font-size:13px}
  #framework-main .fw-subnav button:hover{color:var(--fw-text)}
  #framework-main .fw-subnav button[aria-selected=true]{background:var(--fw-selected);color:var(--fw-text);
    box-shadow:inset 0 0 0 1px var(--fw-accent-soft),inset 0 -3px 0 var(--fw-accent)}
  #framework-main .fw-subnav button.fw-attention::after{content:'';display:inline-block;width:7px;height:7px;margin-left:6px;
    vertical-align:middle;border-radius:50%;background:#ffb35c}
  #framework-main .fw-group{margin:0 0 16px}
  #framework-main .fw-group-title{display:flex;align-items:baseline;gap:8px;margin:0 4px 6px;font-size:12.5px;font-weight:750;
    letter-spacing:.07em;text-transform:uppercase;color:var(--fw-inactive)}
  #framework-main .fw-group-aside{margin-left:auto;font-size:12.5px;font-weight:500;letter-spacing:0;text-transform:none}
  #framework-main .fw-group-body{border:1px solid var(--fw-border);border-radius:12px;background:var(--fw-surface-raised);overflow:hidden}
  #framework-main .fw-group-body>*+*{border-top:1px solid #ffffff17}
  #framework-main .fw-group-body.fw-locked>*{opacity:.55}
  #framework-main .fw-set{display:flex;align-items:center;gap:12px;min-height:54px;padding:7px 12px;margin:0;cursor:default}
  #framework-main label.fw-set{cursor:pointer}
  #framework-main .fw-set.fw-locked{opacity:.55}
  #framework-main .fw-set-text{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px}
  #framework-main .fw-set-label{font-size:16px;font-weight:600;line-height:1.2}
  #framework-main .fw-set-hint{font-size:13px;line-height:1.3;color:var(--fw-inactive)}
  #framework-main .fw-set-why{color:var(--fw-text);margin-top:2px}
  #framework-main .fw-visor-module .fw-set-control{gap:10px}
  #framework-main .fw-fold{flex:none;display:inline-flex;align-items:center;justify-content:center;width:22px;height:28px;
    margin:0 -4px 0 -6px;padding:0;min-width:0;min-height:0;border:0;border-radius:6px;background:transparent;color:var(--fw-accent)}
  #framework-main button.fw-fold:hover{background:var(--fw-control-hover)}
  #framework-main button.fw-fold .fw-chevron{width:12px;height:12px;margin:0;opacity:1}
  #framework-main .fw-fold-text{cursor:pointer}
  #framework-main .fw-subsettings{background:color-mix(in srgb,var(--fw-surface) 70%,transparent);
    box-shadow:inset 3px 0 0 var(--fw-accent-soft)}
  #framework-main .fw-subsettings>*+*{border-top:1px solid #ffffff10}
  #framework-main .fw-subsettings .fw-set{min-height:48px;padding-left:20px}
  #framework-main .fw-subsettings .fw-block{padding-left:20px}
  #framework-main .fw-set-value{font-size:15px;color:var(--fw-inactive);text-align:right;font-variant-numeric:tabular-nums}
  #framework-main .fw-set-control{flex:none;display:flex;align-items:center;gap:6px;max-width:100%}
  #framework-main .fw-set.fw-stack{flex-wrap:wrap;row-gap:8px}
  #framework-main .fw-set.fw-stack .fw-set-control{flex:1 0 100%}
  #framework-main .fw-set .fw-icon-size{width:46px;height:46px;min-height:46px}
  #framework-main .fw-block{padding:10px 12px}
  #framework-main .fw-block>.fw-muted,#framework-main .fw-block>p{margin:6px 0 0}
  #framework-main .fw-block>:first-child{margin-top:0}
  #framework-main .fw-block .fw-movie-picker+.fw-movie-picker{margin-top:6px}
  #framework-main .fw-set-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}
  #framework-main .fw-set-grid .fw-set{min-height:48px}
  #framework-main .fw-set.fw-switch-row{min-height:60px}
  #framework-main .fw-set-grid .fw-set-label{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  #framework-main .fw-set-label.fw-set-iconic{display:flex;align-items:center;gap:8px;min-width:0}
  #framework-main .fw-module-dot{box-sizing:border-box;width:10px;height:10px;flex:none;border-radius:50%;
    border:1px solid var(--fw-inactive)}
  #framework-main .fw-module-dot.fw-on{border-color:var(--fw-accent);background:var(--fw-accent);box-shadow:0 0 8px var(--fw-accent)}
  #framework-main .fw-module-toggle .fw-set-hint{margin-left:18px}
  #framework-main .fw-module-toggle .fw-set-hint:empty{display:none}
  #framework-main .fw-set-iconic .fw-symbol{flex:none;width:22px;height:22px}
  #framework-main .fw-set-iconic .fw-set-name{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  #framework-main .fw-set-grid .fw-set:nth-child(odd){border-right:1px solid #ffffff17}
  #framework-main .fw-set-grid .fw-set:nth-child(n+3){border-top:1px solid #ffffff17}
  #framework-main .fw-actions{display:flex;align-items:center;gap:8px;flex-wrap:wrap;padding:8px 12px}
  #framework-main .fw-actions .fw-spacer{flex:1}
  #framework-main .fw-actions button:not(.fw-symbol-button){min-height:40px;padding:7px 13px;font-size:15px}
  #framework-main .fw-seg{display:inline-flex;flex-wrap:wrap;gap:2px;padding:3px;border:1px solid var(--fw-border);
    border-radius:10px;background:var(--fw-surface)}
  #framework-main .fw-seg button{min-height:36px;padding:5px 12px;border:0;border-radius:7px;background:transparent;
    color:var(--fw-inactive);font-size:14.5px;font-weight:600}
  #framework-main .fw-seg button:hover{color:var(--fw-text)}
  #framework-main .fw-seg button[aria-pressed=true]{background:var(--fw-selected);color:var(--fw-text);
    box-shadow:inset 0 0 0 1px var(--fw-accent)}
  #framework-main .fw-seg.fw-seg-full{display:flex;width:100%}
  #framework-main .fw-seg.fw-seg-full button{flex:1 1 auto;padding:5px 8px}
  #framework-main .fw-step{display:inline-flex;align-items:center;gap:2px;padding:2px;border:1px solid var(--fw-border);
    border-radius:10px;background:var(--fw-surface)}
  #framework-main .fw-step button{width:38px;min-width:38px;min-height:36px;padding:0;border:0;border-radius:8px;
    background:transparent;font-size:20px;line-height:1}
  #framework-main .fw-step .fw-step-value{min-width:74px;text-align:center;font-size:15px;font-variant-numeric:tabular-nums}
  #framework-main .fw-slide{display:flex;align-items:center;gap:10px;width:100%}
  #framework-main .fw-slide-row .fw-set-control{flex:0 1 52%;min-width:0;max-width:250px}
  #framework-main .fw-slide input[type=range]{flex:1;min-width:0;min-height:34px;padding:0;border:0;background:transparent;accent-color:var(--fw-accent)}
  #framework-main .fw-slide .fw-slide-value{min-width:48px;text-align:right;font-size:14px;color:var(--fw-inactive);font-variant-numeric:tabular-nums}
  #framework-main .fw-status{display:flex;align-items:center;gap:10px;margin:0 0 12px;padding:10px 12px;
    border:1px solid var(--fw-border);border-radius:12px;background:var(--fw-surface-raised)}
  #framework-main .fw-status-dot{width:10px;height:10px;flex:0 0 10px;border-radius:50%;background:var(--fw-inactive)}
  #framework-main .fw-status-good .fw-status-dot{background:#4fd18b;box-shadow:0 0 8px #4fd18b}
  #framework-main .fw-status-warn .fw-status-dot{background:#ffb35c;box-shadow:0 0 8px #ffb35c}
  #framework-main .fw-status-bad{border-color:var(--fw-theme-danger-edge,#915166)}
  #framework-main .fw-status-bad .fw-status-dot{background:#ff7d7a;box-shadow:0 0 8px #ff7d7a}
  #framework-main .fw-status-text{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px}
  #framework-main .fw-status-title{font-weight:650}
  #framework-main .fw-status-detail{font-size:13px;color:var(--fw-inactive)}
  #framework-main .fw-status-pills{display:flex;gap:6px;flex-wrap:wrap;margin-top:4px}
  #framework-main .fw-status>button{flex:none;min-height:38px;padding:6px 12px;font-size:14px}
  #framework-main .fw-pill{display:inline-flex;align-items:center;gap:6px;padding:3px 9px;border-radius:999px;
    border:1px solid var(--fw-border);background:var(--fw-surface);font-size:13px;white-space:nowrap}
  #framework-main .fw-pill::before{content:'';width:7px;height:7px;border-radius:50%;background:var(--fw-inactive)}
  #framework-main .fw-pill.fw-good::before{background:var(--fw-accent)}
  #framework-main .fw-pill.fw-warn::before{background:#ffb35c}
  #framework-main .fw-pill.fw-bad::before{background:#ff7d7a}
  #framework-main button.fw-swatch-button{display:inline-flex;align-items:center;gap:8px;min-height:38px;padding:4px 10px 4px 5px;font-size:14px}
  #framework-main .fw-swatch-button .fw-hue-sample{width:28px;height:28px}
  #framework-main .fw-group .fw-pick{margin:0;padding:10px 12px}
  #framework-main .fw-group .fw-pick-head{display:none}
  #framework-main .fw-group .fw-theme-grid{grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:7px}
  #framework-main .fw-group button.fw-theme-card{min-height:70px;padding:8px 10px;gap:7px}
  #framework-main .fw-group button.fw-theme-card[aria-pressed="true"]{outline:0;border-color:var(--fw-accent);
    background:var(--fw-selected);box-shadow:0 0 0 2px var(--fw-accent-soft)}
  #framework-main .fw-theme-current{font-size:12px;font-weight:500;color:var(--fw-accent)}
  #framework-main .fw-theme-name{display:flex;align-items:center;gap:6px;max-width:100%;min-width:0}
  #framework-main .fw-theme-name strong{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  #framework-main .fw-theme-edited{flex:0 0 15px;width:15px;height:15px;color:var(--fw-accent)}
  #framework-main .fw-theme-swatches .fw-theme-tint{margin-left:5px;box-shadow:0 0 0 2px var(--fw-surface),0 0 0 3px #ffffff59}
  #framework-main .fw-group .fw-ignored-card{margin:0;border:0;border-radius:0;background:transparent}
  #framework-main .fw-arm-row .fw-compact{width:38px;min-width:38px;min-height:36px;padding:0}
  #framework-main .fw-size-choices{display:flex;gap:2px}
  #framework-main .fw-dropdown-row .fw-set-control{flex:0 1 62%;min-width:0}
  #framework-main .fw-dropdown-row .fw-set-control>button:not(.fw-dropdown){flex:none}
  #framework-main .fw-dropdown-row .fw-dropdown{min-width:0}
  #framework-main button.fw-dropdown{display:flex;align-items:center;gap:8px;width:100%;min-height:40px;padding:6px 12px;font-size:15px;
    text-align:left}
  #framework-main button.fw-dropdown[aria-expanded="true"],#framework-main button.fw-picker-toggle[aria-expanded="true"]{
    border-color:var(--fw-accent)}
  /* A chevron is drawn centred in its own square (a masked SVG in the text colour), so it stays
     centred in its button however it is turned: down, up when open; a side one right, down open. */
  #framework-main .fw-chevron{flex:none;display:inline-block;width:12px;height:12px;margin:0 2px 0 auto;background:currentColor;
    -webkit-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 12 12'%3E%3Cpath d='M2.5 4.25 6 7.75 9.5 4.25' fill='none' stroke='%23000' stroke-width='1.9' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E") center/100% 100% no-repeat;mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 12 12'%3E%3Cpath d='M2.5 4.25 6 7.75 9.5 4.25' fill='none' stroke='%23000' stroke-width='1.9' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E") center/100% 100% no-repeat;opacity:.9;transition:transform .15s ease}
  #framework-main .fw-chevron.fw-open{transform:rotate(180deg)}
  #framework-main .fw-chevron.fw-chevron-side{margin:0 4px 0 0;transform:rotate(-90deg)}
  #framework-main .fw-chevron.fw-chevron-side.fw-open{transform:none}
  /* Monitors' list: a line per monitor (chosen: an accent edge), its star and trash can at the right. */
  #framework-main .fw-monitor-row{padding:4px 8px 4px 4px;min-height:58px}
  #framework-main .fw-monitor-row.fw-on{box-shadow:inset 3px 0 0 var(--fw-accent);background:color-mix(in srgb,var(--fw-selected) 55%,transparent)}
  #framework-main .fw-monitor-row>.fw-set-text{padding:6px 8px}
  #framework-main button.fw-monitor-pick{flex:1;min-width:0;display:flex;align-items:center;min-height:48px;padding:5px 8px;
    border:0;background:transparent;text-align:left;border-radius:8px}
  #framework-main button.fw-monitor-pick .fw-set-label{font-size:15.5px}
  #framework-main .fw-monitor-row .fw-set-control{gap:2px}
  #framework-main .fw-monitor-row button.fw-symbol-button{width:40px;min-width:40px;height:40px;min-height:40px}
  #framework-main .fw-monitor-row .fw-symbol{width:30px;height:30px}
  #framework-main button.fw-compact-action{min-height:36px;padding:5px 12px;font-size:14px}
  #framework-main .fw-block .fw-movie-options{max-height:240px}
  #framework-main .fw-set-control .fw-pill{font-size:13.5px}
  #framework-main .fw-legal{max-height:420px;font-size:.85em;white-space:normal;overflow-wrap:break-word}
  #framework-main .fw-legal h4{margin:12px 0 4px;font-size:1.05em}
  #framework-main .fw-legal h4:first-child{margin-top:0}
  #framework-main .fw-legal p{margin:0 0 8px;line-height:1.4}
  #framework-main .fw-legal ul{margin:0 0 8px;padding-left:18px}
  #framework-main .fw-legal li{margin:0 0 6px;line-height:1.4}
  #framework-main .fw-about{display:flex;align-items:center;gap:10px;padding:10px 12px}
  #framework-main .fw-about .fw-set-text{gap:0}
  `;
  // ── ui/02-icons.js ──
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
  // ── ui/02-state.js ──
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
  // ── ui/03-widgets.js ──
  // Building blocks every page draws with: elements, icons and glyphs, buttons, switches, settings
  // rows, groups, menus, and the redraw that keeps unchanged elements in place (morphChildren).
  function node(tag, text, cls) {
    const el = document.createElement(tag);
    if (text !== undefined && text !== null) el.textContent = String(text);
    if (cls) el.className = cls;
    return el;
  }
  function append(parent, ...children) { for (const child of children) parent.appendChild(child); return parent; }
  function line(...children) { return append(node('div', null, 'fw-row'), ...children); }
  // A dropdown's or disclosure's chevron: down while closed, turned up while open.
  // One item chosen from a list opened in the page (a native <select> pops up a window the headset's
  // panel cannot show or click). `open` and `setOpen` keep it open across redraws; setOpen redraws.
  function listPicker({label, toggleLabel = label, items, value, open, setOpen, onChange, placeholder = '', prefix = '',
    disabled = false}) {
    const chosen = items.find(item => item.id === value);
    const wrap = node('div', null, 'fw-picker');
    wrap.setAttribute('aria-label', label);
    const toggle = action(null, () => setOpen(!open), 'fw-picker-toggle', disabled);
    toggle.setAttribute('aria-label', toggleLabel);
    toggle.setAttribute('aria-expanded', String(open && !disabled));
    append(toggle, node('span', prefix + (chosen?.name || placeholder), 'fw-picker-name'), chevron(open && !disabled));
    wrap.appendChild(toggle);
    if (open && !disabled) {
      const list = node('div', null, 'fw-picker-list');
      list.setAttribute('role', 'listbox');
      for (const item of items) {
        const option = action(item.name, () => { setOpen(false); onChange(item.id); }, 'fw-picker-option');
        option.dataset.fwChoice = item.id;
        option.setAttribute('role', 'option');
        option.setAttribute('aria-selected', String(item.id === value));
        list.appendChild(option);
      }
      wrap.appendChild(list);
    }
    return wrap;
  }
  function chevron(open, cls = '') {
    const mark = node('span', null, 'fw-chevron' + (open ? ' fw-open' : '') + (cls ? ' ' + cls : ''));
    mark.setAttribute('aria-hidden', 'true');
    return mark;
  }
  // The headset draws this page in software: anything rebuilt is laid out and repainted again
  // even when it looks the same, and a window-wide Command Bar is wide. A fresh build of the
  // bar or the rail is compared with what is showing; elements that match stay in place and
  // take the fresh build's click actions, so only what changed is drawn again. Subtrees with
  // form fields or media are always replaced (their state is not in the markup).
  const LIVE_PARTS = 'input,select,textarea,video,canvas,iframe';
  function markup(el) {
    if (el.matches?.(LIVE_PARTS) || el.querySelector?.(LIVE_PARTS)) return null;
    const html = el.outerHTML;
    return typeof html === 'string' ? html.replace(/fw-glyph-\d+/g, 'fw-glyph').replace(/-fwi\d+/g, '-fwi') : null;
  }
  function adopt(kept, fresh, moved) {
    if (fresh.fwClick) kept.fwClick = fresh.fwClick;
    moved.set(fresh, kept);
    for (let i = 0; i < fresh.children.length; i++) adopt(kept.children[i], fresh.children[i], moved);
  }
  // Brings `target`'s element children in line with `fresh`, keeping matching ones where they
  // are. `moved` maps fresh elements to the kept ones that stand in for them.
  function morphChildren(target, fresh, moved = new Map()) {
    const old = Array.from(target.children), oldMarks = old.map(markup);
    let cursor = 0;
    for (const next of fresh) {
      const mark = markup(next);
      let hit = -1;
      if (mark !== null) for (let i = cursor; i < old.length; i++) if (oldMarks[i] === mark) { hit = i; break; }
      if (hit >= 0) {
        for (let i = cursor; i < hit; i++) old[i].remove();
        adopt(old[hit], next, moved);
        cursor = hit + 1;
      } else if (cursor < old.length) target.insertBefore(next, old[cursor]);
      else target.appendChild(next);
    }
    for (let i = cursor; i < old.length; i++) old[i].remove();
    return moved;
  }
  // Inline custom properties are set only when they change: a change on the page root restyles
  // every element.
  function setVar(target, name, value) {
    if (!target?.style) return;
    if (value) { if (target.style.getPropertyValue?.(name) !== value) target.style.setProperty?.(name, value); }
    else if (target.style.getPropertyValue?.(name) !== '') target.style.removeProperty?.(name);
  }
  function playSound(kind = 'tap') {
    if (snapshot?.config?.modules?.dock_folders?.sound_enabled === false) return;
    const Audio = window.AudioContext || window.webkitAudioContext;
    if (!Audio) return;
    try {
      if (!audioContext) audioContext = new Audio();
      audioContext.resume?.().catch?.(() => {});
      const notes = kind === 'close' ? [560, 390] : kind === 'tab' ? [520, 700] : [620];
      const start = audioContext.currentTime;
      notes.forEach((frequency, index) => {
        const oscillator = audioContext.createOscillator();
        const gain = audioContext.createGain();
        const at = start + index * 0.055;
        oscillator.type = 'sine'; oscillator.frequency.value = frequency;
        gain.gain.setValueAtTime(0.0001, at);
        gain.gain.exponentialRampToValueAtTime(0.028, at + 0.012);
        gain.gain.exponentialRampToValueAtTime(0.0001, at + 0.095);
        oscillator.connect(gain); gain.connect(audioContext.destination);
        oscillator.start(at); oscillator.stop(at + 0.1);
      });
      // A running context keeps an audio output stream (and its thread) busy while idle;
      // suspend it once the cue has played. The next cue resumes it.
      clearTimeout(audioIdleTimer);
      audioIdleTimer = setTimeout(() => { audioContext?.suspend?.()?.catch?.(() => {}); }, 1500);
    } catch (_) { /* Audio is optional when the web renderer cannot play it. */ }
  }
  function action(text, click, cls, disabled = false, soundKind = 'tap') {
    const btn = node('button', text, cls || ''); btn.type = 'button'; btn.disabled = disabled;
    // The action lives on the button, so a button kept by morphChildren runs its fresh build's action.
    btn.fwClick = click;
    btn.addEventListener('click', event => { try {
      if(btn.dataset.fwPanelModule && (panelModuleDrag || Date.now()<panelModuleClickAfter))return;
      if (!btn.disabled) playSound(soundKind); btn.fwClick(event); }
      catch (e) { setError(String(e)); } });
    return btn;
  }
  function svgNode(tag, attributes = {}) {
    const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [key, value] of Object.entries(attributes)) el.setAttribute(key, String(value));
    return el;
  }
  // FrameWork's icon (native/framework.svg) from the checked tree framework/app_icon.py makes:
  // drawn into `svg` with its role colours as CSS variables so each place themes it,
  // and its ids made unique to this copy. (Kept the same in
  // bar.js and ui/03-widgets.js: tests/test_bar_button.mjs compares them.)
  let iconCopies = 0;
  function drawIcon(svg, tree) {
    const roles = {'#17283b':'face', '#30b9ff':'blue', '#9d66ff':'accent', '#dfcaff':'edge', '#101c2b':'background'};
    const suffix = '-fwi' + (++iconCopies);
    const value = (name, text) => name === 'id' || name === 'href' ? text + suffix :
      roles[text] ? 'var(--fw-icon-' + roles[text] + ',' + text + ')' :
      text.replace(/url\(\s*#([\w.-]+)\s*\)/g, (_, id) => 'url(#' + id + suffix + ')');
    const add = (parent, [tag, attributes, children]) => {
      const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
      for (const [name, text] of Object.entries(attributes)) el.setAttribute(name, value(name, String(text)));
      for (const child of children) add(el, child);
      parent.appendChild(el);
    };
    for (const [name, text] of Object.entries(tree[1])) if (name !== 'viewBox') svg.setAttribute(name, value(name, String(text)));
    for (const child of tree[2]) add(svg, child);
    return svg;
  }
  // An icon from ICONS (02-icons.js), by the feature's name there, in its octagon frame. `shapes`
  // draws SteamVR's own 36x36 icon (filled paths) inside the frame instead of FrameWork's drawing;
  // `fill` is its colour, FrameWork's gradient by default.
  function glyph(name, shapes = null, fill = '') {
    const kind = iconDrawing(name);
    const id = 'fw-glyph-' + ++glyphSequence;
    const svg = svgNode('svg', {viewBox:'0 0 64 64',class:'fw-symbol','aria-hidden':'true'});
    const gradient = svgNode('linearGradient', {id,x1:'0%',y1:'0%',x2:'100%',y2:'100%'});
    append(gradient, svgNode('stop', {offset:'0%','stop-color':'var(--fw-accent-blue)'}),
      svgNode('stop', {offset:'100%','stop-color':'var(--fw-accent)'}));
    svg.appendChild(append(svgNode('defs'), gradient));
    if (!PLAIN_DRAWINGS.has(kind)) svg.appendChild(svgNode('path',
      {d:'M20 3H44L61 20V44L44 61H20L3 44V20Z',fill:'var(--fw-surface)',
        stroke:`url(#${id})`,'stroke-width':'3'}));
    const artwork = MODULE_ARTWORK[kind];
    if (artwork) {
      svg.appendChild(drawIcon(svgNode('g'), artwork));
      return svg;
    }
    if (kind === 'gear') {
      // A simple eight-tooth silhouette reads clearly at the header's small size.
      svg.appendChild(svgNode('path', {d:'M29 14h6l1.4 5.2 4.1 1.7 4.7-2.7 4.2 4.2-2.7 4.7 1.7 4.1L54 32v6l-5.2 1.4-1.7 4.1 2.7 4.7-4.2 4.2-4.7-2.7-4.1 1.7L35 57h-6l-1.4-5.2-4.1-1.7-4.7 2.7-4.2-4.2 2.7-4.7-1.7-4.1L10 38v-6l5.2-1.4 1.7-4.1-2.7-4.7 4.2-4.2 4.7 2.7 4.1-1.7z',
        fill:'none',stroke:`url(#${id})`,'stroke-width':'2.5','stroke-linejoin':'round',transform:'translate(0 -3) scale(.84) translate(6 6)'}));
      svg.appendChild(svgNode('circle', {cx:32,cy:32,r:5.5,fill:'none',stroke:`url(#${id})`,'stroke-width':'2.5'}));
    } else if (kind === 'wifi' && shapes?.level !== undefined) {
      // The dot and three arcs, lit from the inside out by signal strength.
      ['M32 49v.5', 'M26 43a8 8 0 0 1 12 0', 'M20 36a17 17 0 0 1 24 0', 'M14 29a26 26 0 0 1 36 0'].forEach((d, index) => {
        const lit = shapes.level == null || index <= shapes.level;
        svg.appendChild(svgNode('path', {d, fill:'none', stroke:lit ? `url(#${id})` : 'var(--fw-inactive)',
          'stroke-opacity':lit ? 1 : 0.3, 'stroke-width':'4', 'stroke-linecap':'round', 'stroke-linejoin':'round'}));
      });
    } else if (kind === 'speaker' && shapes?.volume !== undefined) {
      // Volume: the speaker, then a dot and up to three waves, each larger, for the level.
      const level = volumeLevel(shapes.volume);
      ['M12 27h6l9-8v26l-9-8h-6z', 'M33 32v.5', 'M37 26a8 8 0 0 1 0 12', 'M41 21a14 14 0 0 1 0 22',
       'M45 16a20 20 0 0 1 0 32'].slice(0, 1 + level).forEach((d, index) => svg.appendChild(svgNode('path', {d,
        fill:'none', stroke:`url(#${id})`, 'stroke-width':'4', 'stroke-linecap':'round', 'stroke-linejoin':'round',
        ...(index ? {'data-fw-wave':index} : {})})));
    } else if (shapes?.length) {
      const group = svg.appendChild(svgNode('g', {transform:'translate(14 14)'}));
      for (const shape of shapes) group.appendChild(svgNode('path', {d:shape.d, fill:fill || `url(#${id})`,
        ...(shape.evenodd ? {'fill-rule':'evenodd','clip-rule':'evenodd'} : {})}));
    } else if (DRAWINGS[kind]) svg.appendChild(svgNode('path', {d:DRAWINGS[kind],fill:'none',
      // Stop shows only while recording: red in the artwork itself, so icons drawn outside the
      // page's styles (the Bracer's, sent to the overlay as SVG) match the Command Bar's fw-recording.
      stroke:kind === 'record_stop' ? '#ff5a5f' : `url(#${id})`,
      'stroke-width':'4','stroke-linecap':'round','stroke-linejoin':'round'}));
    return svg;
  }
  function iconAction(kind, label, click, extraClass = '', soundKind = 'tap') {
    const btn = action(null, click, 'fw-symbol-button' + (extraClass ? ' ' + extraClass : ''), false, soundKind);
    btn.title = label; btn.setAttribute('aria-label', label); btn.appendChild(glyph(kind));
    return btn;
  }
  // A right-click menu (the PC app's mouse): a few actions beside the pointer, as [label, run,
  // danger] items (falsy ones are left out). Closes on a choice, Escape, or a press elsewhere.
  let contextMenuElement = null;
  function closeContextMenu() { contextMenuElement?.remove(); contextMenuElement = null; }
  function contextMenu(event, items) {
    event.preventDefault(); event.stopPropagation?.();
    closeContextMenu();
    const list = items.filter(Boolean);
    if (!list.length) return null;
    const menu = node('div', null, 'fw-context-menu'); menu.setAttribute('role', 'menu');
    for (const [label, run, danger] of list) {
      const item = action(label, () => { closeContextMenu(); run(); }, 'fw-context-item' + (danger ? ' fw-context-danger' : ''));
      item.setAttribute('role', 'menuitem'); menu.appendChild(item);
    }
    menu.style.left = event.clientX + 'px'; menu.style.top = event.clientY + 'px';
    panel.appendChild(menu); contextMenuElement = menu;
    // Kept inside the window.
    const box = menu.getBoundingClientRect?.();
    if (box && typeof window.innerWidth === 'number') {
      if (box.right > window.innerWidth) menu.style.left = Math.max(0, event.clientX - box.width) + 'px';
      if (box.bottom > window.innerHeight) menu.style.top = Math.max(0, event.clientY - box.height) + 'px';
    }
    menu.querySelector?.('button')?.focus?.();
    return menu;
  }
  document.addEventListener('pointerdown', event => {
    if (contextMenuElement && !contextMenuElement.contains?.(event.target)) closeContextMenu();
  }, true);
  document.addEventListener('keydown', event => { if (event.key === 'Escape') closeContextMenu(); });
  // In the PC app, the browser's own menu (Back, Reload...) is never offered; text fields keep theirs.
  if (window.FrameWorkDesktop) document.addEventListener('contextmenu', event => {
    if (!event.defaultPrevented && !event.target?.closest?.('input,textarea,[contenteditable="true"]')) event.preventDefault();
  });
  // The app's lock button: open (unlocked) while something can be moved, closed otherwise.
  function editLock(unlocked, label, toggle, disabled = false) {
    const lock = iconAction(unlocked ? 'unlock' : 'lock', (unlocked ? 'Lock ' : 'Unlock ') + label, toggle,
      'fw-state fw-edit-lock' + (unlocked ? '' : ' fw-on'));
    lock.setAttribute('aria-pressed', String(!unlocked)); lock.disabled = !!disabled;
    return lock;
  }
  // App-wide icon buttons: a floppy disk saves or applies, a trash can removes, an eye previews.
  // `armed` shows a remove button waiting for its confirming second tap.
  function saveButton(label, click, disabled = false) {
    const btn = iconAction('save', label, click, 'fw-icon-save'); btn.disabled = !!disabled; return btn;
  }
  function primaryStar(primary, name, kind, choose, disabled = false) {
    const label = primary ? name + ' is the primary ' + kind : 'Make ' + name + ' the primary ' + kind;
    const star = iconAction('primary', label, () => { if (!primary) choose(); },
      'fw-state fw-primary-star' + (primary ? ' fw-on' : ''));
    star.setAttribute('aria-pressed', String(primary));
    star.disabled = !!disabled;
    return star;
  }
  function eyeButton(label, click, disabled = false) {
    const btn = iconAction('view', label, click, 'fw-icon-eye'); btn.disabled = !!disabled; return btn;
  }
  function trashButton(label, click, disabled = false, armed = false) {
    const btn = iconAction('remove', armed ? 'Tap again to confirm: ' + label : label, click,
      'fw-icon-trash' + (armed ? ' fw-armed' : ''));
    btn.disabled = !!disabled; return btn;
  }
  // The power mark beside a battery: a plug with a bolt while charging, a plug with a check
  // mark when plugged in but not charging, nothing on battery power.
  function powerMark(charging, plugged) {
    if (!charging && !plugged) return null;
    const label = charging ? 'Plugged in, charging' : 'Plugged in, not charging';
    const wrap = node('span', null, 'fw-power-mark'); wrap.title = label;
    wrap.setAttribute('role', 'img'); wrap.setAttribute('aria-label', label);
    const mark = glyph(charging ? 'charging' : 'plugged');
    mark.style.width = '100%'; mark.style.height = '100%';
    wrap.appendChild(mark);
    return wrap;
  }
  function batteryMeter(percent, charging, plugged) {
    const wrap = node('span', null, 'fw-battery-chip');
    const low = percent != null && percent <= 20 && !charging;
    const meter = node('span', null, 'fw-battery-meter' + (low ? ' fw-low' : ''));
    meter.setAttribute('aria-hidden', 'true');
    for (let index = 0; index < 4; index++) {
      const slice = node('span', null, 'fw-battery-segment');
      slice.style.setProperty('--fw-battery-fill', `${Math.max(0, Math.min(100, ((percent ?? 0) - index * 25) * 4))}%`);
      meter.appendChild(slice);
    }
    const mark = powerMark(charging, plugged);
    append(wrap, ...(mark ? [mark] : []), meter,
      node('span', percent == null ? '—' : `${percent}%`, 'fw-battery fw-battery-percent' + (low ? ' fw-low' : '')));
    return wrap;
  }
  // Collapsed cards are remembered on this device.
  const collapsedCards = new Set();
  try { for (const id of JSON.parse(localStorage.getItem('framework-collapsed') || '[]')) collapsedCards.add(String(id)); }
  catch (_) { /* storage is optional */ }
  // A section on a card of its own. `build` fills it through `content`, like a page does.
  // `closed`: it starts closed, and the ones opened are remembered instead (Settings).
  const expandedCards = new Set();
  try { for (const id of JSON.parse(localStorage.getItem('framework-expanded') || '[]')) expandedCards.add(String(id)); }
  catch (_) { /* storage is optional */ }
  // Opens or folds a section that starts folded (expandedCards), remembered on this device.
  function setExpanded(id, open) {
    if (open) expandedCards.add(id); else expandedCards.delete(id);
    try { localStorage.setItem('framework-expanded', JSON.stringify([...expandedCards])); } catch (_) {}
  }
  function card(id, title, build, closed = false) {
    const box = node('section', null, 'fw-card'); box.dataset.fwComponent = id;
    const open = closed ? expandedCards.has(id) : !collapsedCards.has(id);
    const head = action(null, () => {
      const set = closed ? expandedCards : collapsedCards, key = closed ? 'framework-expanded' : 'framework-collapsed';
      if (set.has(id)) set.delete(id); else set.add(id);
      try { localStorage.setItem(key, JSON.stringify([...set])); } catch (_) {}
      render();
    }, 'fw-card-head', false, 'tab');
    head.setAttribute('aria-expanded', String(open));
    head.setAttribute('aria-label', (open ? 'Collapse ' : 'Expand ') + title);
    append(head, chevron(open, 'fw-chevron-side'), node('span', title, 'fw-card-title'));
    box.appendChild(head);
    if (open) {
      const body = node('div', null, 'fw-card-body'), outer = content;
      content = body;
      try { build(body); } finally { content = outer; }
      box.appendChild(body);
    }
    return box;
  }
  // Dialog title with its close button on the same line.
  function dialogHead(title, close, label = 'Close') {
    return append(node('div', null, 'fw-dialog-head'), node('strong', title), iconAction('close', label, close, '', 'close'));
  }
  // A field and its buttons on one line (folder pickers).
  function fieldRow(input, ...buttons) { return append(node('div', null, 'fw-field-row'), input, ...buttons); }
  // Every on/off control is a slider switch.
  function switchInput(checked, label) {
    const input = node('input', null, 'fw-switch'); input.type = 'checkbox'; input.checked = !!checked;
    input.setAttribute('role', 'switch'); input.setAttribute('aria-label', label);
    input.setAttribute('aria-checked', checked ? 'true' : 'false');
    input.addEventListener('change', () => input.setAttribute('aria-checked', input.checked ? 'true' : 'false'));
    return input;
  }
  // ---- The layout shared by Customization, Tweaks and Settings ----
  // Each page shows one tab at a time; the tab chosen on each page is remembered on this device.
  const pageTabs = {};
  try { Object.assign(pageTabs, JSON.parse(localStorage.getItem('framework-tabs') || '{}')); }
  catch (_) { /* storage is optional */ }
  function showTab(pageId, id) {
    if ((pageId === 'manage' || pageId === 'systems') && pageTabs[pageId] !== id) bracerEntry = true;
    pageTabs[pageId] = id;
    try { localStorage.setItem('framework-tabs', JSON.stringify(pageTabs)); } catch (_) {}
  }
  // The tab bar across the top of a page: `tabs` is [[id, label, attention]]. Returns the tab shown.
  function subnav(pageId, label, tabs, onChange) {
    const current = tabs.some(([id]) => id === pageTabs[pageId]) ? pageTabs[pageId] : tabs[0][0];
    // Six or more tabs: smaller text, each tab as wide as its name, so the names still fit.
    const bar = node('div', null, 'fw-subnav' + (tabs.length > 5 ? ' fw-subnav-dense' : ''));
    bar.setAttribute('role', 'tablist'); bar.setAttribute('aria-label', label);
    for (const [id, text, attention] of tabs) {
      const tab = action(text, () => {
        if (id === current) return;
        showTab(pageId, id); renderedPage = ''; error = ''; render(); onChange?.();
      }, attention ? 'fw-attention' : '', false, 'tab');
      tab.setAttribute('role', 'tab'); tab.setAttribute('aria-selected', String(id === current));
      tab.dataset.fwTab = pageId + ':' + id;
      bar.appendChild(tab);
    }
    content.appendChild(bar);
    return current;
  }
  // A titled group of rows, filled by `build` through `content`. `aside`: a short note at the
  // right of the title. A group left empty is not shown.
  function group(title, build, aside = '', locked = false) {
    const box = node('section', null, 'fw-group'); box.dataset.fwGroup = title;
    if (title) {
      const head = append(node('div', null, 'fw-group-title'), node('span', title));
      // `aside`: a short note, or a control (an arrangeable list's lock) at the title's right.
      if (aside) head.appendChild(typeof aside === 'string' ? node('span', aside, 'fw-group-aside') :
        append(node('span', null, 'fw-group-lock'), aside));
      box.appendChild(head);
    }
    const body = node('div', null, 'fw-group-body' + (locked ? ' fw-locked' : '')), outer = content;
    content = body;
    try { build(body); } finally { content = outer; }
    box.appendChild(body);
    if (body.children.length) content.appendChild(box);
    return box;
  }
  // The PC app's own tabs (Systems' Panel, Bar, Bracers, Visor and Monitors, Modules, and Settings →
  // FrameWork) and the Bracers' and Visor's VR Previews: the tab names the page, so it starts with
  // its first card: no module title, and in Systems the first group's title (which only repeated
  // the tab's name) left off. (The headset keeps its titles: the module's close button is there.)
  function systemsPane() {
    if (!window.FrameWorkDesktop) return false;
    if (!desktopControls) return page === 'bracer' || page === 'visor' || page === 'arrangement';
    return !['add', 'edit', 'folder_edit'].includes(page);
  }
  function leadGroup(title, build, aside = '') {
    const box = group(title, build, aside);
    if (title && systemsPane() && box.children.length > 1) box.children[0].remove();
    return box;
  }
  // One setting: its label (and a one-line hint) on the left, its control(s) on the right.
  // options.label: the whole row is a <label>, so tapping anywhere on it flips its switch.
  // options.stack: the control goes under the label, full width (long option lists).
  // options.why: why the control is unavailable, on its own line under the hint.
  function setting(label, controls, hint = '', options = {}) {
    const list = [].concat(controls ?? []).filter(Boolean);
    const row = node(options.label ? 'label' : 'div', null, 'fw-set' + (options.stack ? ' fw-stack' : '') +
      (options.locked ? ' fw-locked' : '') + (options.cls ? ' ' + options.cls : ''));
    // `icon`: a glyph before the label (the module switches show each module's rail icon).
    const name = node('span', options.icon ? null : label, 'fw-set-label' + (options.icon ? ' fw-set-iconic' : ''));
    if (options.icon) append(name, glyph(options.icon), node('span', label, 'fw-set-name'));
    const text = append(node('span', null, 'fw-set-text'), name);
    if (hint) text.appendChild(typeof hint === 'string' ? node('span', hint, 'fw-set-hint') : hint);
    if (options.why) text.appendChild(node('span', options.why, 'fw-set-hint fw-set-why'));
    row.appendChild(text);
    if (list.length) row.appendChild(append(node('span', null, 'fw-set-control'), ...list));
    if (options.group) { row.setAttribute('role', 'group'); row.setAttribute('aria-label', options.group); }
    return content.appendChild(row);
  }
  function settingDisclosure(row, label, open, toggle) {
    const text = row.children[0];
    const button = action(null, toggle, 'fw-fold' + (open ? ' fw-open' : ''));
    button.appendChild(chevron(open, 'fw-chevron-side'));
    button.setAttribute('aria-label', label);
    button.setAttribute('aria-expanded', String(open));
    text.classList.add('fw-fold-text');
    text.addEventListener('click', toggle);
    row.insertBefore(button, text);
  }
  // A setting that is on or off: the usual slider switch at the row's right.
  const switchChanges = new Map();
  function switchSetting(label, checked, apply, {hint = '', disabled = false, aria = label, locked = false, data = {}, icon = '', indicator = false,
    why = ''} = {}) {
    const target = page === 'screens' ? screensSelected : page === 'bracer' ? bracerSelection : '';
    const key = page + ':' + target + ':' + aria;
    const toggle = switchInput(checked, aria);
    const status = node('span', '', 'fw-switch-progress');
    const dot = indicator ? node('span', null, 'fw-module-dot') : null;
    dot?.setAttribute('aria-hidden', 'true');
    status.setAttribute('role', 'status');
    const paint = change => {
      // Settling: the change went through but this drawing still has the old setting (its new
      // state is on its way): keep showing the new place, so the switch never flicks back.
      if (change?.settling && !!checked === change.enabled) {
        clearTimeout(change.timer);
        switchChanges.delete(key);
        change = null;
      }
      const busy = change?.pending === true || change?.settling === true;
      toggle.checked = busy ? change.enabled : !!checked;
      dot?.classList.toggle('fw-on', toggle.checked);
      toggle.disabled = change?.pending === true || disabled;
      toggle.setAttribute('aria-checked', String(toggle.checked));
      toggle.setAttribute('aria-busy', String(busy));
      toggle.dataset.fwWaiting = busy && change.feedback ? 'visible' : '';
      status.textContent = !change?.feedback ? '' : change.pending ? (change.enabled ? 'Enabling…' : 'Disabling…') :
        toggle.checked !== change.enabled ? 'Unchanged' : (toggle.checked ? 'On' : 'Off');
    };
    paint.checked = !!checked;
    Object.assign(toggle.dataset, data);
    const current = switchChanges.get(key);
    if (current) current.paint = paint;
    paint(current);
    toggle.addEventListener('change', async () => {
      const previous = switchChanges.get(key);
      if (previous?.pending || disabled) return;
      if (previous) clearTimeout(previous.timer);
      const enabled = toggle.checked;
      const change = {enabled, pending:true, feedback:false, paint, timer:null};
      switchChanges.set(key, change);
      paint(change);
      let failed = false;
      try {
        const result = apply(enabled);
        if (result && typeof result.then === 'function') {
          change.timer = setTimeout(() => {
            change.feedback = true;
            change.paint(change);
          }, 400);
          // request() answers a refusal with null and its error on the page, rather than throwing.
          if (await result === null && error) failed = true;
        } else if (change.paint === paint) {
          checked = enabled;
        }
      } catch (err) {
        failed = true;
        if (!stopped) setError(err);
      } finally {
        clearTimeout(change.timer);
        if (switchChanges.get(key) === change) {
          change.pending = false;
          const clear = () => {
            switchChanges.delete(key);
            change.paint(null);
          };
          if (!failed && change.paint.checked !== enabled) {
            // Through, but the page hasn't drawn the new setting yet: hold the new place until it
            // does (paint lets go then), or for 3 s at most, then show whatever the Frame says.
            change.settling = true;
            change.paint(change);
            change.timer = setTimeout(() => { if (switchChanges.get(key) === change) clear(); }, 3000);
          } else if (change.feedback) {
            change.paint(change);
            change.timer = setTimeout(clear, 650);
          } else clear();
        }
      }
    });
    const row = setting(label, [status, toggle], hint, {label:true, locked, why,
      cls:dot ? 'fw-switch-row fw-module-toggle' : 'fw-switch-row', icon});
    if (dot) {
      const title = row.children[0].children[0];
      title.classList.add('fw-set-iconic');
      title.replaceChildren(dot, node('span', label));
    }
    return toggle;
  }
  // A choice between a few options as one joined control; `options` is [[value, text, aria]].
  function segmented(label, options, current, apply, disabled = false, full = false) {
    const seg = node('div', null, 'fw-seg' + (full ? ' fw-seg-full' : ''));
    seg.setAttribute('role', 'group'); seg.setAttribute('aria-label', label);
    for (const [value, text, aria] of options) {
      const chosen = value === current;
      const btn = action(text, () => { if (!chosen) apply(value); }, chosen ? 'fw-on' : '', disabled);
      btn.setAttribute('aria-pressed', String(chosen));
      if (aria) btn.setAttribute('aria-label', aria);
      seg.appendChild(btn);
    }
    return seg;
  }
  // − value +, for a number changed a step at a time.
  function stepControl(label, shown, less, more, {lessLabel = 'less', moreLabel = 'more', canLess = true,
    canMore = true, disabled = false} = {}) {
    const down = action('−', less, '', disabled || !canLess), up = action('+', more, '', disabled || !canMore);
    down.setAttribute('aria-label', `${label}: ${lessLabel}`); up.setAttribute('aria-label', `${label}: ${moreLabel}`);
    return append(node('span', null, 'fw-step'), down, node('span', shown, 'fw-step-value'), up);
  }
  // A slider with its value beside it; the setting is written when the slider is let go.
  // A slider: `commit` saves its value when it is let go; `live` (optional) shows each value while
  // it moves (a preview), before it is saved.
  function slideControl(label, min, max, step, value, format, commit, disabled = false, live = null) {
    const range = node('input'); range.type = 'range'; range.min = min; range.max = max; range.step = step;
    range.value = value; range.disabled = !!disabled; range.setAttribute('aria-label', label);
    const shown = node('span', format(Number(value)), 'fw-slide-value');
    range.addEventListener('pointerdown', holdRender);
    range.addEventListener('input', () => { shown.textContent = format(Number(range.value)); live?.(Number(range.value)); });
    range.addEventListener('change', () => { releaseRender(); commit(Number(range.value)); });
    return append(node('span', null, 'fw-slide'), range, shown);
  }
  // A row of buttons at the foot of a group, and free content (pickers, grids) inside one.
  function actions(...buttons) { return content.appendChild(append(node('div', null, 'fw-actions'), ...buttons.filter(Boolean))); }
  function block(...children) { return content.appendChild(append(node('div', null, 'fw-block'), ...children.filter(Boolean))); }
  // The state of what a page depends on, at its top: kind is good, warn, bad or off.
  function statusBanner(kind, title, detail = '', pills = [], button = null) {
    const text = append(node('span', null, 'fw-status-text'), node('span', title, 'fw-status-title'));
    if (detail) text.appendChild(node('span', detail, 'fw-status-detail'));
    const banner = append(node('div', null, 'fw-status fw-status-' + kind), node('span', null, 'fw-status-dot'), text);
    banner.setAttribute('role', 'status');
    if (pills.length) text.appendChild(append(node('span', null, 'fw-status-pills'),
      ...pills.map(([pillKind, label]) => node('span', label, 'fw-pill fw-' + pillKind))));
    if (button) banner.appendChild(button);
    return content.appendChild(banner);
  }
  // ── ui/04-requests.js ──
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
  // ── ui/05-appearance.js ──
  // Room View tint and Chaperone boundary: SteamVR's own settings, read from the running SteamVR.
  let appearance = null, appearanceLoading = false;
  async function refreshAppearance() {
    if (appearanceLoading) return;
    appearanceLoading = true;
    const reply = await call('appearance_status');
    appearanceLoading = false;
    const previous = appearance;
    appearance = reply.ok ? reply.value : {values:null, reason:reply.error || 'SteamVR settings are unavailable'};
    // (Customization shows these, and Monitors its passthrough switch.)
    if (visible && (page === 'screens' || page === 'customization' && pageTabs.customization === 'room') &&
        JSON.stringify(previous) !== JSON.stringify(appearance)) renderSoon();
  }
  async function setAppearance(changes) {
    const reply = await call('set_appearance', {changes});
    if (!reply.ok) { setError(reply.error || 'SteamVR refused the setting'); refreshAppearance(); return; }
    error = ''; appearance = reply.value; render();
  }
  function hsvToRgb(h, s, v) {
    const f = n => { const k = (n + h / 60) % 6; return Math.round(255 * (v - v * s * Math.max(0, Math.min(k, 4 - k, 1)))); };
    return [f(5), f(3), f(1)];
  }
  function rgbToHsv(r, g, b) {
    r /= 255; g /= 255; b /= 255;
    const max = Math.max(r, g, b), delta = max - Math.min(r, g, b);
    let h = 0;
    if (delta) h = max === r ? ((g - b) / delta) % 6 : max === g ? (b - r) / delta + 2 : (r - g) / delta + 4;
    return [(h * 60 + 360) % 360, max ? delta / max : 0, max];
  }
  const rgbCss = rgb => `rgb(${rgb[0]},${rgb[1]},${rgb[2]})`;
  // A colour picker: quick swatches, a saturation/brightness field and a hue strip. `hueOnly`
  // leaves out the field (Room View takes a hue and nothing else). `commit(h, s, v)` runs when
  // a swatch is tapped or a drag ends.
  function colorPicker(label, [hue, sat, val], hueOnly, commit) {
    const state = {h:hue, s:hueOnly ? 1 : sat, v:hueOnly ? 1 : val};
    const wrap = node('div', null, 'fw-pick');
    wrap.setAttribute('role', 'group'); wrap.setAttribute('aria-label', label);
    const sample = node('span', null, 'fw-hue-sample');
    wrap.appendChild(append(node('div', null, 'fw-pick-head'), node('span', label), sample));
    const swatches = node('div', null, 'fw-pick-swatches');
    const presets = Array.from({length:12}, (_, index) => [index * 30, 1, 1]);
    if (!hueOnly) presets.push([0, 0, 1]);
    for (const [h, s, v] of presets) {
      const pick = action(null, () => commit(h, s, v), 'fw-pick-swatch');
      pick.style.backgroundColor = rgbCss(hsvToRgb(h, s, v));
      pick.setAttribute('aria-label', `${label}: ${s ? 'hue ' + h + '°' : 'white'}`);
      swatches.appendChild(pick);
    }
    wrap.appendChild(swatches);
    const field = hueOnly ? null : node('div', null, 'fw-pick-field');
    const fieldKnob = field ? field.appendChild(node('span', null, 'fw-pick-knob')) : null;
    const strip = node('div', null, 'fw-pick-hue'), stripKnob = strip.appendChild(node('span', null, 'fw-pick-knob'));
    const paint = () => {
      sample.style.backgroundColor = rgbCss(hsvToRgb(state.h, state.s, state.v));
      stripKnob.style.left = (state.h / 360 * 100) + '%';
      if (field) {
        field.style.background = `linear-gradient(to top,#000,transparent),linear-gradient(to right,#fff,transparent),${rgbCss(hsvToRgb(state.h, 1, 1))}`;
        fieldKnob.style.left = (state.s * 100) + '%'; fieldKnob.style.top = ((1 - state.v) * 100) + '%';
      }
    };
    // Dragging follows the pointer; the setting is written once, when the trigger is released.
    const drag = (element, apply) => {
      const move = event => {
        const box = element.getBoundingClientRect();
        apply(Math.max(0, Math.min(1, (event.clientX - box.left) / Math.max(1, box.width))),
              Math.max(0, Math.min(1, (event.clientY - box.top) / Math.max(1, box.height))));
        paint();
      };
      element.dataset.fwTouchDrag = '';  // a touch on the Bracer drags it (not scrolls)
      element.addEventListener('pointerdown', event => {
        if (event.button > 0) return;
        event.preventDefault(); holdRender(); move(event);
        try { element.setPointerCapture?.(event.pointerId); } catch (_) {}
        const finish = () => {
          element.removeEventListener('pointermove', move);
          document.removeEventListener('pointerup', finish); document.removeEventListener('pointercancel', finish);
          commit(state.h, state.s, state.v);
        };
        element.addEventListener('pointermove', move);
        document.addEventListener('pointerup', finish); document.addEventListener('pointercancel', finish);
      });
    };
    if (field) { drag(field, (px, py) => { state.s = px; state.v = 1 - py; }); wrap.appendChild(field); }
    drag(strip, px => { state.h = Math.min(359.9, px * 360); });
    wrap.appendChild(strip);
    paint();
    return wrap;
  }
  // Passthrough tint and the Chaperone boundary: SteamVR's own settings. A colour shows as a
  // swatch; its picker opens under the row when the swatch is tapped.
  let colorOpen = '';
  function colorSetting(key, label, rgb, picker, locked = false, hint = '') {
    const open = colorOpen === key;
    const sample = node('span', null, 'fw-hue-sample'); sample.style.backgroundColor = rgbCss(rgb);
    const toggle = action(null, () => { colorOpen = open ? '' : key; render(); }, 'fw-swatch-button', locked);
    append(toggle, sample, node('span', open ? 'Done' : 'Change'));
    toggle.setAttribute('aria-expanded', String(open));
    toggle.setAttribute('aria-label', (open ? 'Close ' : 'Change ') + label);
    setting(label, toggle, hint);
    if (open) content.appendChild(picker());
  }
  function renderAppearance() {
    const v = appearance?.values;
    if (!v) {
      statusBanner(appearance ? 'warn' : 'off', appearance ? 'SteamVR settings are unavailable' : 'Reading SteamVR settings…',
        appearance?.reason && appearance.reason !== 'SteamVR settings are unavailable' ? appearance.reason : '');
      return;
    }
    group('Passthrough', () => {
      // The theme in use can set the tint (its Passthrough colour), or the tint is picked here.
      const matchTheme = snapshot.config.modules.customization?.passthrough_theme === true;
      const theme = (snapshot.themes || []).find(item => item.id === currentTheme());
      switchSetting('Match Tint to Theme', matchTheme, async enabled => {
        if (await request('set_theme_tint', {enabled})) refreshAppearance();
      }, {aria:'Match passthrough tint to theme', hint:matchTheme && theme ?
        `${theme.name} sets the tint. Change themes and it follows.` : 'Let the theme you use set the tint.'});
      if (matchTheme) {
        const sample = node('span', null, 'fw-hue-sample');
        sample.style.backgroundColor = theme?.colors?.passthrough || THEME_DEFAULTS.passthrough;
        const edit = action(null, () => openThemeEditor(theme?.id, 'passthrough'), 'fw-swatch-button', !theme);
        append(edit, sample, node('span', 'Edit Theme'));
        edit.setAttribute('aria-label', `Edit the ${theme?.name || ''} theme's passthrough color`);
        setting('Passthrough Color', edit, 'Set by the theme.');
        return;
      }
      const hue = Math.min(359.9, v.passthrough_hue * 360);
      colorSetting('passthrough', 'Passthrough Color', hsvToRgb(hue, 1, 1), () => colorPicker('Passthrough Color',
        [hue, 1, 1], true, next => setAppearance({passthrough_hue:Math.round(next / 360 * 1000) / 1000})), false,
        v.passthrough_auto_tint ? 'SteamVR is matching it to content; a color replaces that.' : '');
    });
    group('Boundary', () => {
      setting('Style', segmented('Chaperone boundary style', [[0, 'Beginner'], [1, 'Intermediate'], [2, 'Squares'],
        [3, 'Advanced'], [4, 'Developer']], v.chaperone_style, style => setAppearance({chaperone_style:style}), false, true),
        'From a full grid (Beginner) to the floor outline alone (Developer).', {stack:true});
      const rgb = [v.chaperone_red, v.chaperone_green, v.chaperone_blue];
      colorSetting('boundary', 'Boundary Color', rgb, () => colorPicker('Boundary Color', rgbToHsv(...rgb), false,
        (h, s, value) => {
          const [red, green, blue] = hsvToRgb(h, s, value);
          setAppearance({chaperone_red:red, chaperone_green:green, chaperone_blue:blue});
        }));
      setting('Opacity', slideControl('Opacity', 30, 255, 1, v.chaperone_opacity, value => Math.round(value / 2.55) + '%',
        opacity => setAppearance({chaperone_opacity:Math.round(opacity)})), '', {cls:'fw-slide-row'});
      setting('Activation Distance', slideControl('Activation Distance', 0.2, 2, 0.05, v.chaperone_distance,
        value => value.toFixed(2) + ' m', distance => setAppearance({chaperone_distance:distance})),
        'How close you come before it shows.', {cls:'fw-slide-row'});
      setting('Wall Height', slideControl('Wall Height', 1, 4, 0.1, v.chaperone_height, value => value.toFixed(1) + ' m',
        height => setAppearance({chaperone_height:height})), '', {cls:'fw-slide-row'});
      switchSetting('Floor Bounds Always On', v.chaperone_floor, on => setAppearance({chaperone_floor:on}));
    });
  }
  // ── ui/06-refresh.js ──
  // Reading each module's live status from the service while its page shows, and openPage.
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
  }
  function openPage(target, setup = false) {
    if (target === 'tweaks') target = 'manage';  // Tweaks' settings are in Settings → General now
    if (!PANEL_MODULE_INFO[target] && target !== 'manage' && target !== 'accessibility') return;
    desktopPanelSetup = setup;
    leavePage(); page = target; setModuleClosed(false); error = ''; exitConfirm = false; wristResetConfirm = false; render();
    if (target === 'manage') refreshTweaks();
    // The PC app answers its own capture service (pc_monitors_*); the headset asks through the Frame.
    if (target === 'screens' && !desktopControls) refreshMonitorService();
    PANEL_MODULE_INFO[target]?.refresh?.();
  }
  // ── ui/07-command-bar.js ──
  // The Command Bar: its cards (clock, battery), buttons (Wi-Fi, Bluetooth, audio, Room View,
  // Playspace, PC Streaming, Record…) and the card each button opens.
  function chip(kind, label, click, pressed, busyName, title) {
    const btn = action(null, click, 'fw-chip', stripBusy === busyName || pressed === null);
    if (kind) btn.appendChild(glyph(kind));
    btn.appendChild(node('span', label));
    btn.setAttribute('aria-label', title || label); btn.title = title || label;
    if (pressed !== undefined && pressed !== null) btn.setAttribute('aria-pressed', pressed ? 'true' : 'false');
    return btn;
  }
  // An icon-only octagon button; `confirm` makes the first tap arm it and the second act,
  // for changes that cut the PC stream.
  function stripButton(kind, label, on, act, confirm = '', disabled = false, shapes = null, fill = '') {
    const armed = stripArmed === kind;
    const btn = iconAction(kind, armed ? confirm : label, () => {
      if (confirm && !armed) {
        stripArmed = kind; clearTimeout(stripArmTimer);
        stripArmTimer = setTimeout(() => { if (stripArmed === kind) { stripArmed = ''; updateStrip(); } }, 4000);
        updateStrip(); return;
      }
      stripArmed = ''; act();
    }, 'fw-strip-btn' + (on ? ' fw-on' : '') + (armed ? ' fw-armed' : ''));
    if (shapes?.length) btn.replaceChildren(glyph(kind, shapes, fill));
    btn.disabled = disabled || stripBusy === kind || (desktopPreview && frameOffline);
    if (on !== undefined) btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    return btn;
  }
  // The icons of SteamVR's own streaming panel (36 x 36 filled shapes), drawn in theme colours.
  // `arcs`: its three signal arcs, lit by link quality.
  const STEAM_ICONS = {
    adapter: [{d:'M20.6562 8.56543L26.5586 2.5L34.0019 9.94336L28.0019 15.9648L20.6562 8.56543ZM28.6094 6.97071L26.9189 5.28028L23.3213 8.87793L25.0117 10.5684L28.6094 6.97071ZM31.3633 9.72461L29.6738 8.03516L26.0762 11.6328L27.7656 13.3223L31.3633 9.72461Z', evenodd:true},
      {d:'M11.6279 33.5C10.9754 33.5 10.3627 33.2479 9.90624 32.79L3.7119 26.5967C2.76319 25.648 2.76319 24.103 3.7119 23.1543L18.2998 8.56543L27.9375 18.2022L13.3486 32.79C12.8908 33.2477 12.2802 33.4999 11.6279 33.5Z'}],
    wifi: [{d:'M23 7.83887V5.5H27V11.7285L32.1973 16.7832L30.8027 18.2168L28.9971 16.4609L28.9824 32.3721H7L7.01465 16.4482L5.19727 18.2168L3.80273 16.7832L18 2.97754L23 7.83887ZM9.0166 14.8076L9.00195 30.3721H26.9844L26.999 14.8066L18.0078 6.14746L9.0166 14.8076Z'}],
    host: [{d:'M34 6H2V28H10.6L9 34H27L25.4 28H34V6ZM30 24H6V10H30V24Z'}],
    arcs: ['M7.9728 6.62415C7.67855 6.46671 7.3536 6.3861 7.02452 6.38891C6.69545 6.39173 6.37159 6.47788 6.07942 6.64034C5.78725 6.80279 5.53507 7.03694 5.3435 7.32362C5.17589 7.57445 4.85023 7.63252 4.61613 7.45332C4.38202 7.27413 4.32811 6.92553 4.49572 6.67471C4.78308 6.24468 5.16135 5.89347 5.5996 5.64978C6.03786 5.4061 6.52365 5.27686 7.01726 5.27264C7.51088 5.26843 7.9983 5.38934 8.43967 5.6255C8.88104 5.86167 9.26384 6.20637 9.55676 6.63144C9.72762 6.87937 9.67825 7.22885 9.4465 7.41203C9.21475 7.5952 8.88838 7.54271 8.71752 7.29478C8.52224 7.0114 8.26705 6.78159 7.9728 6.62415Z',
      'M7.02829 2.63868C8.0361 2.63542 9.03018 2.86733 9.92956 3.31526C10.8291 3.76327 11.608 4.41478 12.203 5.21644C12.3922 5.47143 12.3362 5.82903 12.0775 6.01567C11.8187 6.20228 11.455 6.14697 11.2657 5.89192C10.7789 5.23607 10.1414 4.70319 9.40553 4.33666C8.66974 3.97021 7.85651 3.78013 7.03202 3.78277C6.20734 3.78548 5.39428 3.98045 4.66065 4.35183C3.92706 4.72321 3.29304 5.26057 2.81039 5.91964C2.62271 6.17592 2.25972 6.23401 1.99971 6.04911C1.73973 5.8642 1.68169 5.50639 1.86937 5.25012C2.45927 4.44465 3.23379 3.78757 4.13037 3.3337C5.02702 2.87981 6.02038 2.642 7.02829 2.63868Z',
      'M6.99919 2.94894e-07C8.34461 -0.000354706 9.67111 0.319813 10.8701 0.933627C12.0692 1.5475 13.1069 2.43805 13.8981 3.53238C14.0711 3.77173 14.0185 4.10725 13.7805 4.28126C13.5425 4.45525 13.209 4.40199 13.0359 4.16274C12.3436 3.20519 11.4356 2.42555 10.3864 1.88841C9.33725 1.35131 8.17627 1.07186 6.99895 1.07223C5.82164 1.07262 4.66076 1.35327 3.61194 1.89104C2.56325 2.42881 1.65554 3.20813 0.963889 4.16597C0.790969 4.40545 0.4577 4.45933 0.219542 4.28545C-0.0184666 4.11158 -0.0710612 3.77623 0.101716 3.53681C0.892281 2.44197 1.92948 1.55052 3.1282 0.935903C4.32688 0.321317 5.65367 0.000419026 6.99919 2.94894e-07Z'],
  };
  // Steam's own drawings. The host computer is filled with the theme's blue-to-accent gradient,
  // like FrameWork's own icons.
  function steamIcon(name, arcs = null) {
    const svg = svgNode('svg', {viewBox:'0 0 36 36', class:'fw-steam-icon', 'aria-hidden':'true'});
    let paint = 'currentColor';
    if (name === 'host') {
      const id = 'fw-glyph-' + ++glyphSequence;
      svg.appendChild(append(svgNode('defs'), append(svgNode('linearGradient', {id,x1:'0%',y1:'0%',x2:'100%',y2:'100%'}),
        svgNode('stop', {offset:'0%','stop-color':'var(--fw-accent-blue)'}), svgNode('stop', {offset:'100%','stop-color':'var(--fw-accent)'}))));
      paint = `url(#${id})`;
    }
    for (const shape of STEAM_ICONS[name]) svg.appendChild(svgNode('path', {d:shape.d, fill:paint,
      ...(shape.evenodd ? {'fill-rule':'evenodd', 'clip-rule':'evenodd'} : {})}));
    if (arcs !== null) STEAM_ICONS.arcs.forEach((d, index) => svg.appendChild(svgNode('path', {d,
      fill:index < arcs ? 'var(--fw-accent-blue)' : 'var(--fw-inactive)', 'fill-opacity':index < arcs ? 1 : 0.35, 'data-fw-arc':index})));
    return svg;
  }
  // SteamVR's streaming icon: blue on one link, purple on Multi-Link, grey when not streaming.
  // It opens FrameWork's own streaming card in the bar (Steam's pop-up cannot be moved).
  // The bar's cards (volume, notifications, PC streaming): one open at a time.
  let stripCard = '';
  function toggleCard(name) { stripCard = stripCard === name ? '' : name; }
  let stopArmed = false, stopTimer = 0;
  const streamExpanded = new Set();
  function streamButton(status) {
    const tray = status.tray || {}, links = status.stream_links || 0;
    // Usable to start a stream too, when Steam knows a PC that can stream VR here.
    const present = !!tray.streaming?.present || !!status.stream?.hosts?.length;
    const fill = !present ? 'var(--fw-inactive)' : links >= 2 ? 'var(--fw-accent)' : 'var(--fw-accent-blue)';
    const label = desktopPreview && frameOffline ? 'PC Streaming' : !present ? 'Not streaming from a PC' :
      `${tray.streaming?.label || 'PC streaming'}${links >= 2 ? ' · Multi-Link' : links === 1 ? ' · single link' : ''}`;
    const btn = stripButton('streaming', label, present && (streamLive(status) || stripCard === 'stream'),
      () => { toggleCard('stream'); stopArmed = false; updateStrip(); }, '', !present, tray.streaming?.icon, fill);
    btn.className += links >= 2 ? ' fw-stream-multi' : links === 1 ? ' fw-stream-single' : '';
    if (links > 0) {
      const pips = btn.appendChild(node('span', null, 'fw-stream-pips'));
      for (let i = 0; i < Math.min(links, 2); i++) pips.appendChild(node('span', null, 'fw-stream-pip'));
    }
    btn.setAttribute('aria-expanded', String(stripCard === 'stream' && present));
    return btn;
  }
  function streamLive(status) { return status.stream?.active === true || (status.stream_links || 0) > 0; }
  // Not streaming: each PC Steam can stream VR from, with Start Streaming (SteamVR's home, no game).
  function streamStart(status, wrap) {
    const hosts = status.stream?.hosts || [];
    for (const host of hosts) {
      const row = node('div', null, 'fw-stream-general');
      row.dataset.fwHost = host.id;
      const busy = stripBusy === 'start_streaming';
      append(row, steamIcon('host'), node('span', host.name, 'fw-stream-name'),
        node('span', host.online ? 'Available' : 'Offline', 'fw-stream-state' + (host.online ? ' fw-live' : '')),
        action(busy ? 'Starting…' : 'Start Streaming', () => {
          stripAction('start_streaming', 'strip_action', {name:'start_streaming', host:host.id});
        }, '', busy || !host.online));
      wrap.appendChild(row);
    }
    if (!hosts.length) wrap.appendChild(node('div', 'No PC is ready to stream VR. Pair one in Steam’s Remote Play settings.', 'fw-stream-empty'));
    return wrap;
  }
  // A card per link (tap for quality, loss and ping), then the general state with Stop Streaming.
  function streamPanel(status) {
    const wrap = node('div', null, 'fw-stream-panel');
    wrap.setAttribute('role', 'group'); wrap.setAttribute('aria-label', 'PC Streaming');
    if (!streamLive(status)) return streamStart(status, wrap);
    const links = status.stream?.links || [], active = links.filter(link => link.connected).length;
    for (const link of links) {
      const open = streamExpanded.has(link.name);
      const card = node('div', null, 'fw-stream-link'); card.dataset.fwLink = link.name;
      const head = action(null, () => {
        if (open) streamExpanded.delete(link.name); else streamExpanded.add(link.name);
        updateStrip();
      }, 'fw-stream-head', false, 'tab');
      head.setAttribute('aria-expanded', String(open));
      head.setAttribute('aria-label', `${link.name}: ${link.connected ? 'active' : 'inactive'}`);
      const arcs = !link.connected ? 0 : ({Excellent:3, Good:2, Poor:1})[link.quality] || 0;
      append(head, steamIcon(/wi-?fi/i.test(link.name) ? 'wifi' : 'adapter', arcs), node('span', link.name, 'fw-stream-name'),
        node('span', link.connected ? 'Active' : 'Inactive', 'fw-stream-state' + (link.connected ? ' fw-live' : '')),
        glyph(open ? 'collapse' : 'expand'));
      card.appendChild(head);
      if (open) {
        const body = node('div', null, 'fw-stream-body');
        const row = (label, value) => body.appendChild(append(node('div', null, 'fw-diagnostic-row'), node('span', label), node('span', value)));
        row('Quality', link.connected ? link.quality || 'Unavailable' : 'Not in use');
        if (link.connected) {
          row('Packet loss', link.packet_loss_percent == null ? 'Unavailable' : link.packet_loss_percent + '%');
          row('Ping', link.ping_ms == null ? 'Unavailable' : link.ping_ms + ' ms');
        }
        card.appendChild(body);
      }
      wrap.appendChild(card);
    }
    const general = node('div', null, 'fw-stream-general');
    const host = status.stream?.host || '';
    const mode = active >= 2 ? 'Multi-Link Streaming' : active === 1 ? 'Single-link streaming' : links.length ? 'Connecting' : 'Streaming';
    const stop = action(stopArmed ? 'Tap again to stop' : 'Stop Streaming', () => {
      if (!stopArmed) {
        stopArmed = true; clearTimeout(stopTimer);
        stopTimer = setTimeout(() => { stopArmed = false; updateStrip(); }, 4000);
        updateStrip(); return;
      }
      stopArmed = false; if (stripCard === 'stream') stripCard = '';
      stripAction('stop_streaming', 'strip_action', {name:'stop_streaming', confirm:true});
    }, stopArmed ? 'fw-danger' : '', stripBusy === 'stop_streaming');
    append(general, steamIcon('host'), node('span', host ? `${host} · ${mode}` : mode, 'fw-stream-name'), stop);
    wrap.appendChild(general);
    return wrap;
  }
  // Command Bar items can be switched off one by one in Settings.
  function stripItem(name) { return snapshot?.config?.modules?.control_strip?.items?.[name] !== false; }
  // The Command Bar's cards (the tabs on its top edge) and buttons, each in the user's order
  // (control_strip card_order, button_order), with any the saved order lacks in their default places.
  const STRIP_CARDS = ['clock', 'battery'];
  const STRIP_BUTTONS = ['wifi', 'bluetooth', 'airplane', 'audio', 'room_view', 'playspace', 'streaming', 'record', 'notifications'];
  function stripOrder(kind) {
    const known = kind === 'cards' ? STRIP_CARDS : STRIP_BUTTONS;
    const saved = snapshot?.config?.modules?.control_strip?.[kind === 'cards' ? 'card_order' : 'button_order'];
    const order = (Array.isArray(saved) ? saved : []).filter((id, n, all) => known.includes(id) && all.indexOf(id) === n);
    known.forEach((id, n) => {
      if (order.includes(id)) return;
      const before = known.slice(0, n).filter(other => order.includes(other));
      order.splice(before.length ? order.indexOf(before[before.length - 1]) + 1 : 0, 0, id);
    });
    return order;
  }
  // Wi-Fi arcs lit by signal strength: 0 (dot only) to 3 (all arcs); null lights everything.
  function wifiLevel(dbm) { return dbm == null ? null : dbm >= -55 ? 3 : dbm >= -67 ? 2 : dbm >= -78 ? 1 : 0; }
  function wifiGlyph(level) { return glyph('wifi', {level}); }
  // Marks beside the speaker: 0 at 0%, a dot up to 25%, then one more wave per quarter.
  function volumeLevel(volume) { return volume > 0 ? Math.min(4, Math.ceil(volume / 25)) : 0; }
  function speakerGlyph(audio) { return audio.muted ? glyph('audio_muted') : glyph('audio', {volume:audio.volume}); }
  let speakerButton = null;
  function micGlyph(mic) { return glyph(mic.muted ? 'microphone_muted' : 'microphone'); }
  // A level follows its slider while it moves: one request at a time per control, always the
  // latest value next. Releasing the slider sends the final value and rereads the bar.
  const liveLevels = {};
  async function sendLive(name, value) {
    const live = liveLevels[name] ||= {busy:false, next:null};
    live.next = value;
    if (live.busy) return;
    live.busy = true;
    while (live.next !== null) {
      const next = live.next; live.next = null;
      await call('strip_action', {name, value:next, live:true});
    }
    live.busy = false;
  }
  // One audio row: a mute button with the level's icon, a slider and the percentage.
  // `apply` keeps the bar's known level at the slider's, so a redraw before Steam answers does not
  // jump back to the old level.
  function levelRow({label, level, muted, icon, muteName, levelName, mutedLabel, unmutedLabel, onLive, apply}) {
    const row = node('div', null, 'fw-strip-row');
    row.setAttribute('role', 'group'); row.setAttribute('aria-label', label);
    const mute = stripButton(muteName, muted ? mutedLabel : unmutedLabel, muted,
      () => stripAction(muteName, 'strip_action', {name:muteName, enabled:!muted}));
    mute.replaceChildren(icon(level));
    const range = node('input'); range.type = 'range'; range.min = 0; range.max = 100; range.step = 1;
    range.value = level; range.setAttribute('aria-label', label);
    const value = node('span', level + '%', 'fw-volume-value');
    range.addEventListener('pointerdown', holdRender);
    range.addEventListener('input', () => {
      const next = Number(range.value);
      value.textContent = next + '%';
      mute.replaceChildren(icon(next));
      apply?.(next);
      onLive?.(next);
      sendLive(levelName, next);
    });
    range.addEventListener('change', () => {
      apply?.(Number(range.value));
      releaseRender();
      if (liveLevels[levelName]) liveLevels[levelName].next = null;
      stripAction(levelName, 'strip_action', {name:levelName, value:Number(range.value)});
    });
    return append(row, mute, range, value);
  }
  function volumeRow(audio) {
    return levelRow({label:audio.backend==='steam_vr'?'Headset Volume':'Volume', level:audio.volume, muted:audio.muted, muteName:'mute', levelName:'volume',
      mutedLabel:'Unmute', unmutedLabel:'Mute', icon:level => speakerGlyph({...audio, volume:level}),
      apply:level => { if (stripStatus?.audio) stripStatus.audio.volume = level; },
      onLive:level => {
        if (!speakerButton?.isConnected) return;
        speakerButton.replaceChildren(speakerGlyph({...audio, volume:level}));
        speakerButton.dataset.fwVolumeLevel = audio.muted ? 'muted' : String(volumeLevel(level));
      }});
  }
  function micRow(mic) {
    return levelRow({label:'Microphone', level:mic.volume, muted:mic.muted, muteName:'mic_mute', levelName:'mic_volume',
      mutedLabel:'Unmute microphone', unmutedLabel:'Mute microphone', icon:() => micGlyph(mic),
      apply:level => { if (stripStatus?.microphone) stripStatus.microphone.volume = level; }});
  }
  function mirrorRow(audio){
    return levelRow({label:'Audio Mirror',level:audio.volume,muted:audio.muted,muteName:'mirror_mute',levelName:'mirror_volume',
      mutedLabel:'Unmute audio mirror',unmutedLabel:'Mute audio mirror',icon:level=>speakerGlyph({...audio,volume:level}),
      apply:level=>{if(stripStatus?.audio_mirror)stripStatus.audio_mirror.volume=level;}});
  }
  // Mirror Audio: the sound streamed from the paired PC plays in the headset and on a device of the PC's
  // (the Mirror Device) together. The Audio card and Settings → General show the same switch and choice.
  function pcMirrorDetail(mirror) {
    if (mirror.on && !mirror.active) return mirror.reason || 'Plays while streaming';
    return 'Headset + ' + (mirror.speakers || 'PC speakers');
  }
  // The PC's outputs to choose from (on Windows, SteamVR's own Mirror Device setting).
  function pcMirrorDevices(mirror) {
    const automatic = 'Automatic' + (!mirror.device && mirror.speakers ? ` (${mirror.speakers})` : '');
    return [{id:'', name:automatic}, ...(mirror.devices || []).map(device => ({id:device.name, name:device.label}))];
  }
  let mirrorDeviceOpen = false;
  function pcMirrorRows(mirror) {
    const busy = stripBusy === 'pc_audio_mirror';
    const row = node('div', null, 'fw-strip-row fw-mirror-row');
    const toggle = switchInput(mirror.on, 'Mirror Audio to the headset and the Mirror Device');
    toggle.disabled = busy;
    toggle.addEventListener('change', () =>
      stripAction('pc_audio_mirror', 'strip_action', {name:'pc_audio_mirror', enabled:toggle.checked}));
    const rows = [append(row, glyph('audio_mirror'), append(node('span', null, 'fw-mirror-label'), node('span', 'Mirror Audio'),
      node('small', pcMirrorDetail(mirror))), toggle)];
    if (mirror.devices) {
      const setOpen = open => { mirrorDeviceOpen = open; updateStrip(); };
      const choose = device => stripAction('pc_audio_mirror', 'strip_action', {name:'pc_audio_mirror_device', device});
      rows.push(append(node('div', null, 'fw-strip-row fw-mirror-device'), listPicker({label:'Mirror Device',
        toggleLabel:'Choose the Mirror Device', prefix:'Mirror Device: ', items:pcMirrorDevices(mirror),
        value:mirror.device || '', open:mirrorDeviceOpen, setOpen, onChange:choose, disabled:busy})));
    }
    return rows;
  }
  // Steam's notifications: a bell left of the battery (a badge counts unread ones) that opens
  // FrameWork's notifications card in the bar.
  let notesAll = false, dismissArmed = '', dismissTimer = 0;
  function noteAction(what, id) {
    stripAction('notification', 'strip_action', {name:'notification', do:what, ...(id ? {id} : {})});
  }
  function notesButton(status) {
    const notes = status.notifications || {}, unread = notes.unread || 0;
    const label = desktopPreview && frameOffline ? 'Notifications' : !notes.available ? 'Notifications are unavailable' :
      unread ? `Notifications: ${unread} unread` : 'Notifications';
    const open = stripCard === 'notes';
    const btn = stripButton('notifications', label, open, () => {
      toggleCard('notes'); notesAll = false; dismissArmed = '';
      // Opening the list is what Steam counts as seeing it: its own bell stops calling.
      if (stripCard === 'notes' && notes.unviewed > 0) noteAction('viewed'); else updateStrip();
    });
    if (unread) btn.appendChild(node('span', unread > 9 ? '9+' : String(unread), 'fw-note-badge'));
    btn.setAttribute('aria-expanded', String(open));
    return btn;
  }
  function ago(seconds) {
    if (!seconds) return '';
    const age = Math.max(0, Date.now() / 1000 - seconds);
    if (age < 60) return 'now';
    if (age < 3600) return Math.floor(age / 60) + ' min';
    if (age < 86400) return Math.floor(age / 3600) + ' h';
    if (age < 7 * 86400) return Math.floor(age / 86400) + ' d';
    return new Date(seconds * 1000).toLocaleDateString();
  }
  function notesPanel(status) {
    const notes = status.notifications || {};
    const wrap = node('div', null, 'fw-note-panel');
    wrap.setAttribute('role', 'group'); wrap.setAttribute('aria-label', 'Notifications');
    const busy = stripBusy === 'notification';
    const head = append(node('div', null, 'fw-note-head'), glyph('notifications'), node('span', 'Notifications', 'fw-note-title'));
    if (notes.unread) head.appendChild(action('Mark All Read', () => noteAction('read_all'), '', busy));
    wrap.appendChild(head);
    if (!notes.available) {
      wrap.appendChild(node('div', "Steam's notifications are not available right now.", 'fw-stream-empty'));
      return wrap;
    }
    const items = notes.items || [];
    for (const item of notesAll ? items : items.slice(0, 5)) {
      const card = node('div', null, 'fw-note' + (item.read ? '' : ' fw-unread'));
      card.dataset.fwNote = item.id;
      const text = append(node('div', null, 'fw-note-text'),
        append(node('div', null, 'fw-note-line'), node('span', item.title + (item.count > 1 ? ` (${item.count})` : ''), 'fw-note-name'),
          node('span', ago(item.timestamp), 'fw-note-time')),
        ...(item.detail ? [node('div', item.detail, 'fw-note-detail')] : []));
      // Every notification has the same two buttons, sized and highlighted like the bar's own:
      // the eye opens it (its page in Steam, marking it read), X dismisses it (two taps).
      const armed = dismissArmed === item.id;
      const view = iconAction('view', 'View', () => noteAction('view', item.id), 'fw-strip-btn fw-note-act');
      const dismiss = iconAction('close', armed ? 'Tap again to dismiss' : 'Dismiss', () => {
        if (!armed) {
          dismissArmed = item.id; clearTimeout(dismissTimer);
          dismissTimer = setTimeout(() => { dismissArmed = ''; updateStrip(); }, 4000);
          updateStrip(); return;
        }
        dismissArmed = ''; noteAction('dismiss', item.id);
      }, 'fw-strip-btn fw-note-act' + (armed ? ' fw-armed' : ''));
      view.disabled = dismiss.disabled = busy;
      append(card, glyph(Object.hasOwn(ICONS, 'note:' + item.kind) ? 'note:' + item.kind : 'note:steam'), text, view, dismiss);
      wrap.appendChild(card);
    }
    if (items.length > 5) wrap.appendChild(action(notesAll ? 'Show Fewer' : `Show All (${items.length})`,
      () => { notesAll = !notesAll; updateStrip(); }, 'fw-note-more'));
    if (!items.length) wrap.appendChild(node('div', 'No new notifications', 'fw-stream-empty'));
    return wrap;
  }
  // The time in Steam's own clock format (12 or 24 hours, as the bar reports it), kept current
  // by the bar's regular refresh.
  let clockElement = null;
  // Settings' clock sizes: the time's font size and its tab's height (pixels).
  const CLOCK_SIZES = {small:[14, 28], medium:[18, 34], large:[23, 40]};
  // Settings' text sizes: the native panel's magnification (Medium is its default).
  const TEXT_SIZES = {small:0.70, medium:0.81, large:0.96};
  function clockSize() {
    const size = snapshot?.config?.modules?.control_strip?.clock_size;
    return CLOCK_SIZES[size] ? size : 'small';
  }
  // Settings' battery sizes: the tab's scale (its height is 28 pixels at Small, as tall as the
  // clock's tab of the same size at the others).
  const BATTERY_SIZES = {small:1, medium:34 / 28, large:40 / 28};
  function batterySize() {
    const size = snapshot?.config?.modules?.control_strip?.battery_size;
    return BATTERY_SIZES[size] ? size : 'small';
  }
  function clockText() {
    const hour24 = stripStatus?.clock?.hour24;
    const options = {hour:'numeric', minute:'2-digit', ...(typeof hour24 === 'boolean' ? {hour12:!hour24} : {})};
    // On the PC the bar shows the Frame's time, in the Frame's time zone.
    const zone = window.FrameWorkDesktop && typeof stripStatus?.clock?.zone === 'string' ? stripStatus.clock.zone : '';
    if (zone) try { return new Date().toLocaleTimeString([], {...options, timeZone:zone}); } catch (_) { /* unknown zone */ }
    try { return new Date().toLocaleTimeString([], options); } catch (_) { return ''; }
  }
  // The panel's own placement controls: the headset's native panel, or on the PC the same
  // headset settings applied through validated requests (never a PC-only imitation).
  function panelControls(selected=true) {
    const native = window.frameworkPanel;
    if (native) return selected?selectedBracerHost(native):native;
    const saved = snapshot?.panel_state || {};
    const barSetup = desktopPanelSetup === 'bar' && (frameOffline || snapshot?.bar_defaults);
    if (!window.FrameWorkDesktop || (!saved.available && !barSetup)) return null;
    const host={remote:true, attached:!!saved.attached, stripDetached:!!saved.stripDetached,
      stripDock:Number.isInteger(saved.stripDock) ? saved.stripDock : -1, stripSized:!!saved.stripSized,
      zoomLevel:typeof saved.zoom === 'number' ? saved.zoom : 0,
      wristSettings:saved.wrist && typeof saved.wrist === 'object' ? saved.wrist : null,
      secondaryWristSettings:saved.wristSecondary || null,
      wrist:change => request('panel_action', {...change, action:'wrist'}),
      attach:on => request('set_panel_attachment', {attached:!!on}),
      zoomTo:value => request('panel_action', {action:'zoomTo', value}),
      strip:on => request('panel_action', {action:'strip', on:!!on}),
      stripPlace:place => request('panel_action', {action:'stripPlace', place}),
      reset:() => request('panel_action', {action:'reset'})};
    return selected?selectedBracerHost(host):host;
  }
  function selectedBracerHost(host) {
    const base=host.wrist;
    if(bracerSelection==='secondary')return {...host,wristSettings:host.secondaryWristSettings,
      wrist:change=>base({...change,bracer:'secondary'})};
    return host;
  }
  function setBracerSelection(which) {
    if(!['primary','secondary'].includes(which) || which===bracerSelection)return false;
    bracerSelection=which;dropBracerStage();bracerContent=null;bracerLiveKey='';bracerModule='';bracerTarget=null;
    bracerEditButton='';bracerSlotOpen=null;bracerCommandForm=false;bracerPreviewFace=null;wristResetConfirm=false;handleRailOpen=false;
    return true;
  }
  function selectBracer(which,notify=true) {
    if(!setBracerSelection(which))return;
    if(notify)window.frameworkSelectBracer?.(which);
    render();
  }
  function bracersByHand(pair) {
    const first = ['primary', pair?.wristSettings], second = ['secondary', pair?.secondaryWristSettings];
    return first[1]?.hand === 'right' ? {left:second, right:first} : {left:first, right:second};
  }
  function primaryBracerHand(pair) {
    const preferred = dock().primary_bracer || 'left', other = preferred === 'left' ? 'right' : 'left';
    const arms = bracersByHand(pair);
    const enabled = hand => !!arms[hand][1] && arms[hand][1].on !== false;
    return !enabled(preferred) && enabled(other) ? other : preferred;
  }
  function selectInitialBracer(pair) {
    if (!bracerEntry || !pair?.wristSettings) return;
    bracerEntry = false;
    const {left, right} = bracersByHand(pair);
    const enabled = ([, wrist]) => !!wrist && wrist.on !== false;
    const [which] = !enabled(left) && enabled(right) ? right : left;
    setBracerSelection(which);
    if (desktopControls) window.frameworkSelectBracer?.(which);
  }
  // The arm tile opens its editor, the star sets the mirror source, and the switch enables it.
  function bracerArms() {
    const pair=panelControls(false), arms=bracersByHand(pair), primary=primaryBracerHand(pair);
    const tiles=node('div',null,'fw-bracer-arms');tiles.setAttribute('role','group');tiles.setAttribute('aria-label','Enable Bracers');
    for(const [hand,name] of [['left','Left'],['right','Right']]){
      const [which,wrist]=arms[hand];
      const on=!!wrist&&wrist.on!==false,editing=which===bracerSelection;
      const tile=node('div',null,'fw-bracer-arm-tile'+(editing?' fw-selected':'')+(on?'':' fw-off'));
      const pick=action(null,()=>selectBracer(which),'fw-bracer-arm-pick',!wrist);
      append(pick,node('span',name+' Bracer','fw-bracer-arm-name'),
        node('span',!wrist?'Needs the updated Frame runtime':editing?(on?'Editing':'Off · Editing'):on?'On':'Off','fw-bracer-arm-state'));
      pick.setAttribute('aria-pressed',String(editing));pick.setAttribute('aria-label','Edit the '+name+' Bracer');
      const toggle=switchInput(on,'Enable the '+name+' Bracer');toggle.disabled=!wrist||typeof pair?.wrist!=='function';
      toggle.addEventListener('change',()=>{
        toggle.disabled=true;
        pair.wrist({on:toggle.checked,...(which==='secondary'?{bracer:'secondary'}:{})});
        if(toggle.checked&&!editing)selectBracer(which);
      });
      const otherWrist=arms[hand==='left'?'right':'left'][1];
      const star=primaryStar(hand===primary,name+' Bracer','bracer',()=>request('set_primary_bracer',{hand}),
        !wrist||(!on&&!!otherWrist&&otherWrist.on!==false));
      tiles.appendChild(append(tile,pick,star,toggle));
    }
    setting('Enable Bracers',null,'',{stack:true,cls:'fw-bracer-arms-row'}).appendChild(tiles);
  }
  const bracerChooser=bracerArms;
  function tickClock() {
    if (!clockElement?.isConnected) return;
    const text = clockText();
    if (clockElement.textContent !== text) { clockElement.textContent = text; clockElement.parentElement?.setAttribute?.('aria-label', 'Time ' + text); }
  }
  function renderStrip() {
    const preview = desktopPreview && frameOffline;
    const status = stripStatus || {};
    const strip = node('div', null, 'fw-strip');
    strip.dataset.fwComponent = 'framework.control_strip';
    strip.setAttribute('role', 'toolbar'); strip.setAttribute('aria-label', 'Command Bar');
    // The clock's tab on the bar's top-left corner, mirroring the battery's on the right.
    clockElement = null;
    let clockTab = null;
    if (stripItem('clock')) {
      const time = clockText();
      clockElement = node('span', time, 'fw-clock-time');
      const tab = append(node('span', null, 'fw-strip-tab fw-clock-tab'), clockElement);
      tab.setAttribute('role', 'img'); tab.setAttribute('aria-label', 'Time ' + time);
      tab.dataset.fwClockSize = clockSize();
      strip.appendChild(tab); clockTab = tab;
    }
    // The bar leaves room above itself for its tallest tab; the native panel's move grip below it.
    const [clockFont, clockHeight] = CLOCK_SIZES[clockSize()];
    const batteryScale = BATTERY_SIZES[batterySize()];
    const batteryShown = stripItem('battery') && (preview || status.battery?.percent != null);
    const tabHeight = Math.ceil(Math.max(28, clockElement ? clockHeight : 0, batteryShown ? 28 * batteryScale : 0));
    strip.fwVars = {'--fw-clock-font':clockFont + 'px', '--fw-clock-h':clockHeight + 'px', '--fw-tab-h':tabHeight + 'px',
      '--fw-battery-scale':String(batteryScale)};
    for (const [name, value] of Object.entries(strip.fwVars)) strip.style.setProperty(name, value);
    if (window.frameworkPanel) setVar(document.documentElement, '--fw-tab-h', tabHeight + 'px');
    const battery = status.battery || {};
    const batteryChip = batteryShown ? (() => {
      const power = batteryMeter(battery.percent, battery.charging, battery.plugged);
      power.className += ' fw-strip-tab';
      power.dataset.fwBatterySize = batterySize();
      power.title = preview ? 'Frame battery' : `Frame battery ${battery.percent}% · ${battery.state}`; power.setAttribute('aria-label', power.title);
      return power;
    })() : null;
    const audio = stripItem('audio') && status.audio?.available ? status.audio : null;
    const hasAudio=stripItem('audio')&&(preview||audio||status.microphone?.available||status.audio_mirror?.available||status.pc_audio_mirror);
    // The buttons, left to right in the user's order (Settings → Bar → Buttons).
    const radios = status.radios || {}, tray = status.tray || {}, bt = status.bluetooth;
    const airplane = radios.airplane === true;
    const buttons = {
      wifi:() => {
        if (!(preview || 'wifi' in radios)) return null;
        const level = radios.wifi ? wifiLevel(status.wifi_signal) : null;
        const strength = ['weak', 'fair', 'good', 'strong'][level] || '';
        const wifi = stripButton('wifi', preview ? 'Wi-Fi' : !radios.wifi ? 'Wi-Fi off' : strength ?
          `Wi-Fi on · ${strength} signal (${Math.round(status.wifi_signal)} dBm)` : 'Wi-Fi on', radios.wifi,
          () => stripAction('wifi', 'strip_action', {name:'wifi', enabled:!radios.wifi}),
          radios.wifi ? 'Tap again to turn off Wi-Fi. PC streaming over Wi-Fi stops.' : '');
        if (level != null) { wifi.replaceChildren(wifiGlyph(level)); wifi.dataset.fwSignal = String(level); }
        return wifi;
      },
      bluetooth:() => (preview ? devicesEnabled() : bt?.available) ? stripButton('bluetooth',
        preview ? 'Bluetooth' : `Bluetooth ${bt.enabled ? 'on' : 'off'}${bt.connected ? `, ${bt.connected} connected` : ''}`, bt?.enabled,
        () => stripAction('bluetooth', 'set_bluetooth', {enabled:!bt.enabled})) : null,
      airplane:() => (preview || 'airplane' in radios) ? stripButton('airplane',
        preview ? 'Airplane Mode' : airplane ? 'Airplane mode on' : 'Airplane mode off',
        airplane, () => stripAction('airplane', 'strip_action', {name:'airplane', enabled:!airplane}),
        airplane ? '' : 'Tap again to turn on airplane mode. Wi-Fi, Bluetooth and PC streaming stop.') : null,
      audio:() => {
        if (!hasAudio) return null;
        const speaker = stripButton(audio?.muted ? 'audio_muted' : 'audio',
          preview?'Audio controls':audio?`Volume ${audio.volume}%${audio.muted ? ', muted' : ''}`:'Audio controls', stripCard === 'volume', () => { toggleCard('volume'); updateStrip(); });
        speaker.replaceChildren(speakerGlyph(audio||{volume:0,muted:false}));
        speaker.dataset.fwVolumeLevel = audio?.muted ? 'muted' : String(volumeLevel(audio?.volume||0));
        speakerButton = speaker;
        return speaker;
      },
      room_view:() => (preview || tray.room_view?.present) ? stripButton('room_view',
        preview ? 'Room View' : tray.room_view.active ? 'Room View on' : 'Room View off', tray.room_view?.active,
        () => stripAction('room_view', 'strip_action', {name:'room_view'}), '', false, tray.room_view?.icon) : null,
      // FrameWork's own Playspace card (Steam's pop-up cannot be moved), as PC Streaming's.
      playspace:() => {
        if (!(preview || tray.playspace?.present || playspacesEnabled())) return null;
        const open = stripCard === 'playspace';
        const btn = stripButton('playspace', 'Playspace', open, () => {
          toggleCard('playspace'); updateStrip();
          if (stripCard === 'playspace') refreshPlayspaces(true);
        }, '', false, tray.playspace?.icon);
        btn.setAttribute('aria-expanded', String(open));
        return btn;
      },
      streaming:() => streamButton(status),
      // Capture's record button: lit (a stop square) while recording.
      record:() => {
        if (!recordingEnabled()) return null;
        const recording = !preview && !!captureState().recording;
        const record = stripButton(recording ? 'record_stop' : 'record', preview ? 'Record' : recording ?
          'Stop recording (' + recordingTime() + ')' : 'Record what you see', recording,
          () => stripAction('record', 'capture_toggle', {}));
        if (recording) record.classList.add('fw-recording');
        return record;
      },
      notifications:() => (preview || status.notifications) ? notesButton(status) : null,
    };
    for (const id of stripOrder('buttons')) {
      const made = stripItem(id) && buttons[id]?.();
      if (made) strip.appendChild(made);
    }
    if (!preview && status.pc_stuck) {
      const fix = chip('fix_pc_desktop', 'Fix PC Desktop', () => { repairConfirm = false; showTab('manage', 'general'); openPage('manage'); });
      fix.className += ' fw-alert-chip'; strip.appendChild(fix);
    }
    strip.appendChild(node('span', null, 'fw-strip-spacer'));
    const barHost = panelControls();
    if (barHost?.strip && !visorBarView) {
      // Lit while the Bar is docked on the Panel, as the Panel's own dock button is while docked.
      const loose = !!barHost.stripDetached;
      strip.appendChild(stripButton('dock_bar', loose ? 'Return the Command Bar to the panel' : barHost.remote ?
        'Detach the Command Bar in the headset' :
        'Detach the Command Bar: move it by its grip, or drop it above the docked window to dock it there',
        !loose, () => barHost.strip(!loose)));
    }
    if (batteryChip) strip.appendChild(batteryChip);
    // The cards on the bar's top edge, in the user's order: the first at the left corner, the next at
    // the right (one alone keeps its own side: the clock's left, the battery's right).
    const cards = stripOrder('cards').map(id => id === 'clock' ? clockTab : id === 'battery' ? batteryChip : null)
      .filter(Boolean);
    if (cards.length > 1) cards.forEach((card, n) => card.classList.add(n ? 'fw-tab-right' : 'fw-tab-left'));
    if (batteryChip || clockElement) strip.className += ' fw-has-tab';
    if (preview) return strip;
    if (audio && stripCard === 'volume') strip.appendChild(volumeRow(audio));
    if (hasAudio && stripCard === 'volume' && status.audio_mirror?.available) strip.appendChild(mirrorRow(status.audio_mirror));
    if (hasAudio && stripCard === 'volume' && status.microphone?.available) strip.appendChild(micRow(status.microphone));
    if (hasAudio && stripCard === 'volume' && status.pc_audio_mirror) append(strip, ...pcMirrorRows(status.pc_audio_mirror));
    if (stripCard === 'notes' && stripItem('notifications') && status.notifications) strip.appendChild(notesPanel(status));
    if (stripCard === 'stream' && stripItem('streaming') && (status.tray?.streaming?.present || status.stream?.hosts?.length))
      strip.appendChild(streamPanel(status));
    if (stripCard === 'playspace' && stripItem('playspace')) strip.appendChild(playspacePanel(playspacesStatus));
    return strip;
  }
  // ── ui/08-navigation.js ──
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
  // ── ui/09-apps.js ──
  // In-page choice buttons instead of <select>: native select popups are separate
  // windows that the OpenVR panel cannot display or click.
  function choices(label, items, value, onChange) {
    const group = node('div', null, 'fw-choices');
    group.setAttribute('role', 'radiogroup'); group.setAttribute('aria-label', label);
    for (const item of items) {
      const btn = action(item.icon !== undefined ? null : item.name, () => onChange(item.id), 'fw-choice');
      if (item.icon !== undefined) append(btn, iconFrame(item.name, item.icon), node('span', item.name));
      btn.setAttribute('role', 'radio'); btn.dataset.fwChoice = item.id;
      btn.setAttribute('aria-checked', String(item.id === value));
      group.appendChild(btn);
    }
    return group;
  }
  function appPicker(items, value, onChange) {
    const chosen = items.find(item => item.key === value);
    const wrap = node('div', null, 'fw-picker');
    const toggle = action(null, () => { appPickerOpen = !appPickerOpen; locationOpen = false; render(); }, 'fw-picker-toggle');
    toggle.setAttribute('aria-label', 'Choose app');
    toggle.setAttribute('aria-expanded', String(appPickerOpen));
    if (chosen) toggle.appendChild(iconFrame(chosen.label, chosen.icon));
    append(toggle, node('span', chosen?.label || 'Select App...', 'fw-picker-name'),
      chevron(appPickerOpen));
    wrap.appendChild(toggle);
    if (appPickerOpen) {
      const list = node('div', null, 'fw-picker-list');
      pickerListElement = list;
      list.setAttribute('role', 'listbox'); list.setAttribute('aria-label', 'Available apps');
      const placeholder = action('Select App...', () => { appPickerOpen = false; onChange(''); }, 'fw-picker-option');
      placeholder.dataset.fwChoice = '';
      placeholder.setAttribute('role', 'option'); placeholder.setAttribute('aria-selected', String(!value));
      list.appendChild(placeholder);
      for (const item of items) {
        const row = node('div', null, 'fw-picker-app-row');
        const option = action(null, () => { appPickerOpen = false; onChange(item.key); }, 'fw-picker-option');
        option.dataset.fwChoice = item.key;
        option.setAttribute('role', 'option'); option.setAttribute('aria-selected', String(item.key === value));
        append(option, iconFrame(item.label, item.icon), node('span', item.label));
        const ignore = action('−', async () => {
          const scroll = list.scrollTop;
          const result = await request('ignore_app', {key:item.key});
          if (result) {
            if (addChoice === item.key) addChoice = '';
            if (pickerListElement) pickerListElement.scrollTop = scroll;
          }
        }, 'fw-ignore-app');
        ignore.setAttribute('aria-label', 'Ignore ' + item.label);
        ignore.title = 'Ignore ' + item.label;
        list.appendChild(append(row, option, ignore));
      }
      wrap.appendChild(list);
    }
    return wrap;
  }
  function locationSelect(value, onChange) {
    const items = [{id:PANEL, name:'Apps'}, ...folders()];
    return listPicker({label:'Location', toggleLabel:'Choose destination', items, value, onChange,
      placeholder:items[0].name, open:locationOpen,
      setOpen:open => { locationOpen = open; appPickerOpen = false; render(); }});
  }
  function iconFrame(label, icon) {
    const shell = node('span', null, 'fw-app-icon-shell');
    const face = node('span', null, 'fw-app-icon-face');
    const fallback = node('span', label.slice(0, 2).toUpperCase(), 'fw-tile-fallback');
    if (icon) {
      const img = node('img', null, 'fw-tile-icon'); img.src = icon; img.alt = ''; img.draggable = false;
      fallback.style.display = 'none';
      img.addEventListener('error', () => { img.style.display = 'none'; fallback.style.display = ''; });
      face.appendChild(img);
    }
    face.appendChild(fallback); shell.appendChild(face); return shell;
  }
  function memberIcon(member, candidate) {
    return (member?.icon && snapshot.custom_icons?.[member.icon]) || candidate?.icon;
  }
  function resetIconPicker() { iconPicker = {open:false, source:'system', query:'', results:null, loading:false}; }
  async function searchIcons() {
    iconPicker.loading = true; render();
    const value = await request('search_icons', {source:iconPicker.source, query:iconPicker.query.trim()});
    iconPicker.loading = false; iconPicker.results = value?.results || []; render();
  }
  // "Choose icon": installed theme icons or the user's own images; onPick receives a result.
  function iconChooser(hasCustom, onPick, onDefault) {
    const wrap = node('div', null, 'fw-form');
    wrap.appendChild(node('div', 'Icon', 'fw-label'));
    wrap.appendChild(line(
      action(iconPicker.open ? 'Hide icons' : 'Choose icon', () => {
        iconPicker.open = !iconPicker.open;
        if (iconPicker.open && !iconPicker.results) searchIcons(); else render();
      }),
      action('Use app icon', onDefault, '', !hasCustom)));
    if (!iconPicker.open) return wrap;
    wrap.appendChild(choices('Icon source', [{id:'system',name:'Installed icons'}, {id:'files',name:'My images'}],
      iconPicker.source, value => { iconPicker.source = value; iconPicker.results = null; searchIcons(); }));
    const query = field(iconPicker.source === 'system' ? 'Search icon names' : 'Search file names',
      iconPicker.query, 'icon-search:' + iconPicker.source);
    query.maxLength = 255;
    query.addEventListener('input', () => { iconPicker.query = query.value; });
    query.addEventListener('keydown', event => { if (event.key === 'Enter') { event.preventDefault(); searchIcons(); } });
    wrap.appendChild(line(query, action('Search', () => searchIcons())));
    wrap.appendChild(node('p', iconPicker.source === 'system'
      ? 'Icons installed by apps and themes. You can also type a full file path.'
      : 'Images in Pictures, Downloads, Desktop and Documents. You can also type a full file path.', 'fw-muted'));
    if (iconPicker.loading) { wrap.appendChild(node('p', 'Searching…', 'fw-muted')); return wrap; }
    const results = iconPicker.results || [];
    if (!results.length) { wrap.appendChild(node('p', 'No images found.', 'fw-muted')); return wrap; }
    const grid = node('div', null, 'fw-icon-results');
    for (const entry of results) {
      const option = action(null, () => onPick(entry), 'fw-icon-option', !!entry.too_large);
      option.title = entry.too_large ? entry.name + ' is too large to use' : 'Use ' + entry.name;
      option.setAttribute('aria-label', option.title);
      append(option, iconFrame(entry.name, entry.preview), node('span', entry.name));
      grid.appendChild(option);
    }
    wrap.appendChild(grid);
    return wrap;
  }
  function suppress(key) { suppressClick = {key,until:Date.now() + 700}; }
  function resolveDrop(source, element, x, y) {
    const trash = element?.closest?.('[data-fw-trash]');
    if (trash) return {element:trash, placement:'target', label:'Remove ' + source.label,
      destination:{trash:true}};
    if (source.kind === 'folder') {
      const row = element?.closest?.('[data-fw-folder]');
      const targetId = row?.dataset.fwFolder;
      if (!targetId || targetId === source.folderId) return null;
      const order = folders();
      const index = order.findIndex(folder => folder.id === targetId);
      if (index < 0) return null;
      const rect = row.getBoundingClientRect?.();
      const after = !!rect && y >= rect.top + rect.height / 2;
      const beforeId = after ? order[index + 1]?.id || null : targetId;
      if (beforeId === source.folderId) return null;
      return {element:row,placement:after ? 'after' : 'before',
        label:'Place ' + source.label + (after ? ' after ' : ' before ') + order[index].name,
        beforeFolderId:beforeId};
    }
    const tile = element?.closest?.('[data-fw-key]');
    if (tile) {
      const location = tile.dataset.fwLocation;
      const targetKey = tile.dataset.fwKey;
      if (!location || !targetKey || targetKey === source.key) return null;
      const rect = tile.getBoundingClientRect?.();
      const after = !!rect && x >= rect.left + rect.width / 2;
      const items = members(location).filter(member => member.key !== source.key);
      const index = items.findIndex(member => member.key === targetKey);
      if (index < 0) return null;
      const beforeKey = after ? items[index + 1]?.key || null : targetKey;
      return {element:tile,placement:after ? 'after' : 'before',
        label:'Place ' + source.label + (after ? ' after ' : ' before ') + items[index].label,
        destination:{folder_id:location,before_key:beforeKey}};
    }
    const zone = element?.closest?.('[data-fw-location]');
    const location = zone?.dataset.fwLocation;
    if (!location) return null;
    const row = zone.closest?.('[data-fw-folder]');
    const name = location === PANEL ? 'Panel apps' : folders().find(folder => folder.id === location)?.name;
    if (!name) return null;
    return {element:row || zone,placement:'into',label:'Move ' + source.label + ' to ' + name,
      destination:{folder_id:location,before_key:null}};
  }
  async function place(source, destination) {
    if (!destination) return;
    const result = destination.trash
      ? await request('remove_member', {folder_id:source.location,key:source.key})
      : await request('place_member', {key:source.key,...destination});
    if (result) {
      selected = null;
      if (!destination.trash && destination.folder_id !== PANEL) setFolderOpen(destination.folder_id, true);
      render();
    }
  }
  function askRemoveFolder(folderId) { removeFolderId = folderId; render(); }
  function markDrop(resolved) {
    if (dropMarked?.element?.classList) {
      dropMarked.element.classList.remove('fw-drop-target');
      dropMarked.element.classList.remove('fw-drop-' + dropMarked.placement);
    }
    dropMarked = resolved;
    if (resolved?.element?.classList) {
      resolved.element.classList.add('fw-drop-target');
      resolved.element.classList.add('fw-drop-' + resolved.placement);
    }
    if (dragHint) dragHint.textContent = resolved?.label || 'Move over an app, folder, or Trash';
  }
  function onPointerMove(event) {
    if (!press) return;
    if (!press.dragging && Math.hypot(event.clientX - press.x, event.clientY - press.y) > 10) {
      clearTimeout(press.timer); press.dragging = true;
      if (press.entry.isConnected) press.entry.className += ' fw-dragging';
      panel.classList.add('fw-drag-active');
    }
    if (press.dragging) {
      const under = document.elementFromPoint?.(event.clientX, event.clientY);
      markDrop(resolveDrop(press, under, event.clientX, event.clientY));
    }
  }
  function holdRender() { renderHeld = true; }
  function releaseRender() {
    if (!renderHeld) return;
    renderHeld = false;
    if (renderPending) { renderPending = false; render(); }
  }
  function onPointerUp(event) {
    releaseRender();
    if (!press) return;
    const state = press; press = null; clearTimeout(state.timer);
    // Hit-test while the trash is visible; hiding it first makes elementFromPoint miss it.
    const target = state.dragging ? document.elementFromPoint?.(event.clientX, event.clientY) || event.target : null;
    const drop = state.dragging ? resolveDrop(state, target, event.clientX, event.clientY) : null;
    markDrop(null); panel.classList.remove('fw-drag-active');
    state.entry.className = state.entry.className.replace(' fw-dragging', '');
    if (state.dragging) {
      suppress(state.kind === 'folder' ? 'folder:' + state.folderId : state.key);
      if (state.kind === 'folder') {
        if (drop?.destination?.trash) askRemoveFolder(state.folderId);
        else if (drop?.beforeFolderId !== undefined)
          request('reorder_folder', {folder_id:state.folderId,before_folder_id:drop.beforeFolderId});
      }
      else place(state, drop?.destination);
    } else if (state.held) suppress(state.key);
  }
  function onPointerCancel() {
    releaseRender();
    markDrop(null);
    panel.classList.remove('fw-drag-active');
    if (press) {
      clearTimeout(press.timer);
      press.entry.className = press.entry.className.replace(' fw-dragging', '');
    }
    press = null;
  }
  function launchables() {
    // Launch-menu programs stay launchable while closed; running windows only while open.
    const map = new Map((snapshot.candidates || []).map(c => [c.key,c]));
    for (const p of snapshot.programs || []) map.set(p.key, p);
    return map;
  }
  function running(key) { return Number((snapshot.running || {})[key]) || 0; }
  function renderMembers(location) {
    const grid = node('div', null, 'fw-grid' + (layoutUnlocked ? ' fw-unlocked' : ''));
    grid.dataset.fwLocation = location;
    const candidates = launchables();
    const items = members(location);
    for (const member of items) {
      const candidate = candidates.get(member.key);
      const entry = node('div', null, 'fw-tile' + (selected?.key === member.key ? ' fw-selected' : ''));
      entry.dataset.fwKey = member.key; entry.dataset.fwLocation = location;
      entry.draggable = false;
      const launch = action(null, event => {
        if (!candidate) return;
        if (suppressClick?.key === member.key && Date.now() < suppressClick.until) {
          suppressClick = null; event?.preventDefault?.(); return;
        }
        request('activate_member', {folder_id:location,key:member.key});
      }, 'fw-tile-button', !candidate && !layoutUnlocked);
      launch.title = candidate ? 'Open ' + member.label : member.label + ' is unavailable';
      launch.setAttribute('aria-label', launch.title);
      append(launch, iconFrame(member.label, memberIcon(member, candidate)), node('span', member.label, 'fw-tile-name'));
      const open = member.key.startsWith('program:') ? running(member.key) : 0;
      if (open) {
        launch.appendChild(node('span', null, 'fw-running'));
        if (open > 1) launch.appendChild(node('span', String(open), 'fw-count'));
        launch.title = 'Show ' + member.label + (open > 1 ? ' (' + open + ' windows open)' : '');
        launch.setAttribute('aria-label', launch.title);
      }
      entry.appendChild(launch);
      if (open) {
        // Steam's own Close for the app's windows, as on its taskbar item.
        entry.appendChild(iconAction('close', 'Close ' + member.label, () => {
          request('close_member', {folder_id:location,key:member.key});
        }, 'fw-tile-close'));
      }
      if (layoutUnlocked) {
        entry.dataset.fwTouchDrag = '';  // rearranged by a held touch on the Bracer
        entry.addEventListener('pointerdown', event => {
          if (event.target?.closest?.('.fw-tile-edit') || event.target?.closest?.('.fw-tile-close') ||
              event.button > 0) return;
          onPointerCancel();
          press = {kind:'member',location,key:member.key,label:member.label,
            x:event.clientX,y:event.clientY,entry,dragging:false,held:false,
            timer:setTimeout(() => {
              if (!press || press.key !== member.key || press.dragging) return;
              press.held = true; selected = {location,key:member.key}; suppress(member.key); render();
            }, 500)};
        });
        // Pointer events only: HTML5 drag is cancelled by Qt's offscreen platform.
        entry.addEventListener('dragstart', event => event.preventDefault());
        // Unlocked: every tile offers its name and icon for editing.
        entry.appendChild(iconAction('edit', 'Edit ' + member.label, () => {
          edit = {location,key:member.key}; editName = member.label; resetIconPicker(); page = 'edit'; render();
        }, 'fw-tile-edit'));
      }
      grid.appendChild(entry);
    }
    if (!items.length) grid.appendChild(node('p',
      location === PANEL ? 'No apps yet.' : 'This folder is empty.', 'fw-muted'));
    return grid;
  }
  // Any number of folders can be open; which ones is kept in the Frame's settings, so it lasts
  // across restarts and the PC's Frame Controls shows the same. The change shows at once.
  function folderOpen(id) { return (dock().open_folders || []).includes(id); }
  function setFolderOpen(id, open) {
    if (folderOpen(id) === open) return;
    const others = (dock().open_folders || []).filter(item => item !== id);
    dock().open_folders = open ? [...others, id] : others;
    render();
    call('set_folder_open', {folder_id:id, open}).then(reply => { if (!reply.ok) setError(reply.error || 'Folder state not saved'); });
  }
  function renderHome() {
    if (desktopControls) content.appendChild(append(node('div', null, 'fw-folder-row'),
      append(node('h3', null, 'fw-quick-access-heading'), node('span', 'Quick Access', 'fw-folder-name'))));
    const apps = renderMembers(PANEL);
    apps.classList.add('fw-home-grid');
    content.appendChild(apps);
    content.appendChild(node('div', null, 'fw-home-divider'));
    for (const folder of folders()) {
      const expanded = folderOpen(folder.id);
      const button = action(null, event => {
          if (suppressClick?.key === 'folder:' + folder.id && Date.now() < suppressClick.until) {
            suppressClick = null; event?.preventDefault?.(); return;
          }
          setFolderOpen(folder.id, !expanded);
        }, 'fw-folder', false, 'tab');
      append(button, chevron(expanded, 'fw-chevron-side'), node('span', folder.name, 'fw-folder-name'),
        node('span', String(folder.members.length), 'fw-folder-count'));
      button.setAttribute('aria-label', `${folder.name}, ${folder.members.length} items`);
      button.setAttribute('aria-expanded', String(expanded));
      button.dataset.fwLocation = folder.id;
      const row = node('div', null, 'fw-folder-row' + (layoutUnlocked ? ' fw-unlocked' : ''));
      row.dataset.fwFolder = folder.id; row.dataset.fwLocation = folder.id;
      if (layoutUnlocked) {
        button.title = 'Tap to expand; drag to reorder ' + folder.name;
        button.dataset.fwTouchDrag = '';
        button.addEventListener('pointerdown', event => {
          if (event.button > 0) return;
          onPointerCancel();
          press = {kind:'folder',folderId:folder.id,label:folder.name,x:event.clientX,y:event.clientY,
            entry:row,dragging:false,held:false,timer:0};
        });
        button.addEventListener('dragstart', event => event.preventDefault());
      }
      row.appendChild(button);
      if (layoutUnlocked) row.appendChild(iconAction('folder_settings', 'Folder settings for ' + folder.name, () => {
        folderEditId = folder.id; folderEditName = folder.name; page = 'folder_edit'; render();
      }, 'fw-folder-gear'));
      content.appendChild(row);
      if (expanded) content.appendChild(append(node('div', null, 'fw-foldout'), renderMembers(folder.id)));
    }
    if (!folders().length) content.appendChild(node('p', 'No folders yet. Use + to create one.', 'fw-muted'));
    if (layoutUnlocked) {
      dragHint = node('div', 'Move over an app, folder, or Trash', 'fw-drag-hint');
      dragHint.setAttribute('role', 'status');
      panel.appendChild(dragHint);
      const trash = node('div', null, 'fw-trash-zone');
      trash.dataset.fwTrash = '1';
      trash.setAttribute('aria-label', 'Remove app or folder from FrameWork');
      append(trash, glyph('trash'), node('span', 'Trash'));
      panel.appendChild(trash);
    } else dragHint = null;
  }
  function availableCandidates() {
    const assigned = new Set([...members(PANEL), ...folders().flatMap(f => f.members)].map(m => m.key));
    const aliased = new Set(Object.keys(snapshot.aliases || {}));
    const ignored = new Set((dock().ignored_apps || []).map(item => item.key));
    return [...(snapshot.programs || []),
      ...(snapshot.candidates || []).filter(c => !aliased.has(c.key))]
      .filter(c => !assigned.has(c.key) && !ignored.has(c.key));
  }
  function renderAdd() {
    content.appendChild(choices('Add type', [{id:'app',name:'App'}, {id:'folder',name:'Folder'}],
      addMode, value => { addMode = value; render(); }));
    if (addMode === 'folder') {
      const form = node('div', null, 'fw-form');
      const name = field('Folder name', newFolderName, 'add-folder'); name.maxLength = 42;
      name.addEventListener('input', () => { newFolderName = name.value; });
      append(form, append(node('label', 'Folder name'), name),
        action('Create folder', async () => {
          const result = await request('create_folder', {name:newFolderName.trim()});
          if (result) { if (folders().length) setFolderOpen(folders().at(-1).id, true); newFolderName = '';
            page = 'home'; render(); }
        }, 'fw-primary'));
      content.appendChild(form);
      return;
    }
    const available = availableCandidates();
    if (!available.some(c => c.key === addChoice)) addChoice = '';
    const form = node('div', null, 'fw-form');
    const candidate = available.find(c => c.key === addChoice);
    form.appendChild(node('div', 'App', 'fw-label'));
    if (available.length) form.appendChild(appPicker(available, addChoice,
      value => { addChoice = value; render(); }));
    else form.appendChild(node('p', 'No unassigned apps were found.', 'fw-muted'));
    append(form, node('div', 'Place in', 'fw-label'),
      locationSelect(addDestination, value => { addDestination = value; render(); }));
    const name = field('Optional display name', addName, 'add-app');
    name.addEventListener('input', () => { addName = name.value; });
    append(form, append(node('label', 'Display name (optional)'), name));
    if (candidate) {
      form.appendChild(append(node('div', null, 'fw-preview'),
        iconFrame(addName.trim() || candidate.label, addIcon?.preview || candidate.icon),
        node('span', addIcon ? 'Custom icon: ' + addIcon.name : 'App icon')));
      form.appendChild(iconChooser(!!addIcon, entry => { addIcon = entry; iconPicker.open = false; render(); },
        () => { addIcon = null; render(); }));
    }
    form.appendChild(action('Add app', async () => {
      if (!addChoice) return;
      const result = await request('add_member', {folder_id:addDestination,key:addChoice,
        ...(addName.trim() ? {name:addName.trim()} : {}), ...(addIcon ? {icon_path:addIcon.path} : {})});
      if (result) { page = 'home'; addName = ''; addIcon = null; resetIconPicker();
        if (addDestination !== PANEL) setFolderOpen(addDestination, true); render(); }
    }, 'fw-primary', !candidate));
    content.appendChild(form);
  }
  function renderEdit() {
    const member = members(edit?.location).find(m => m.key === edit?.key);
    if (!member) { page = 'home'; edit = null; renderHome(); return; }
    const candidate = launchables().get(member.key);
    content.appendChild(append(node('div', null, 'fw-preview'),
      iconFrame(member.label, memberIcon(member, candidate)), node('span', member.label)));
    const input = field('Display name', editName, 'edit-member:' + edit.location + ':' + edit.key);
    input.addEventListener('input', () => { editName = input.value; });
    append(content, append(node('label', 'Display name', 'fw-form'), fieldRow(input,
      saveButton('Save name', async () => {
        const result = await request('rename_member', {folder_id:edit.location,key:edit.key,name:editName.trim()});
        if (result) { page = 'home'; edit = null; render(); }
      }),
      trashButton('Remove ' + member.label + ' from FrameWork', async () => {
        const result = await request('remove_member', {folder_id:edit.location,key:edit.key});
        if (result) { page = 'home'; edit = null; selected = null; render(); }
      }))));
    const setIcon = async path => {
      const result = await request('set_member_icon', {folder_id:edit.location,key:edit.key,path});
      if (result) { iconPicker.open = false; render(); }
    };
    content.appendChild(iconChooser(!!member.icon, entry => setIcon(entry.path), () => setIcon('')));
  }
  function renderFolderEdit() {
    const folder = folders().find(f => f.id === folderEditId);
    if (!folder) { page = 'home'; renderHome(); return; }
    const form = node('div', null, 'fw-form');
    const name = field('Folder name', folderEditName, 'edit-folder:' + folder.id); name.maxLength = 42;
    name.addEventListener('input', () => { folderEditName = name.value; });
    append(form, append(node('label', 'Folder name'), fieldRow(name,
      saveButton('Save name', async () => {
        const result = await request('rename_folder', {folder_id:folder.id,name:folderEditName.trim()});
        if (result) { folderEditId = ''; folderEditName = ''; page = 'home'; render(); }
      }),
      trashButton('Remove folder ' + folder.name, () => askRemoveFolder(folder.id)))));
    content.appendChild(form);
  }
  // ── ui/10-cooling.js ──
  // Cooling's profiles: Stock (Valve's fan control), the built-in curves, and the user's saved ones.
  const COOLING_BUILT_IN = [['stock','Stock'],['quiet','Quiet'],['balanced','Balanced'],['performance','Performance'],['full','Full']];
  const COOLING_DEFAULT_CURVE = [[40,30],[55,40],[70,58],[80,80],[90,98]];
  // What is chosen: its name and curve (none for Stock). The built-in curves come with the Frame's status.
  function coolingChoice(status = coolingStatus) {
    const conf = coolingConfig(), selected = conf.profile || 'stock', saved = conf.saved_profiles || [];
    const active = selected === 'custom' ? saved.find(profile => profile.id === conf.active_profile) || null : null;
    const name = selected === 'custom' ? active?.name || 'Custom' : COOLING_BUILT_IN.find(([id]) => id === selected)?.[1] || 'Stock';
    const curve = selected === 'stock' ? null : selected === 'custom' ? active?.curve || conf.custom_curve || null :
      status?.profile_curves?.[selected] || null;
    return {conf, selected, saved, active, name, curve};
  }
  function coolingSummary(status) {
    const live = status.framework_controller && status.controller_mode === 'custom';
    const stock = (status.stock_control || (status.framework_controller && status.controller_mode === 'stock'));
    const healthy = (live || stock) && status.fan_alarm === 0;
    return {healthy, message:healthy ? (live ? coolingChoice(status).name : 'Stock') + ' cooling is active' :
      status.offline ? 'Connect the Frame to see its fan' : 'Check the fan controller'};
  }
  function coolingBanner(status) {
    const {healthy, message} = coolingSummary(status);
    const banner = node('div', null, 'fw-cooling-status' + (healthy ? '' : ' fw-alert'));
    return append(banner, node('span', null, 'fw-cooling-dot'), node('span', message));
  }
  // The status, the curve right under it, then the readings. Refreshed in place (refreshCooling): the
  // curve's picture is kept, so an edit in progress is not redrawn under the pointer.
  function coolingLive(status) {
    const grid = node('div', null, 'fw-cooling-grid');
    function card(value, label) {
      return append(node('div', null, 'fw-cooling-card'),
        node('span', value, 'fw-cooling-value'), node('span', label, 'fw-cooling-label'));
    }
    append(grid,
      card(status.rpm_estimate == null ? '—' : '≈' + status.rpm_estimate.toLocaleString() + ' RPM', 'Fan speed'),
      card(status.hottest ? status.hottest.celsius.toFixed(1) + ' °C' : '—', 'Hottest sampled CPU/GPU'),
      card(status.pwm == null ? '—' : fanPercent(status.pwm, status.pwm_max || 98), 'Fan output setting'),
      card(status.fan_alarm == null ? '—' : status.fan_alarm === 0 ? 'Clear' : 'Alarm', 'Fan alarm'));
    // Not editing, the chosen profile's curve (drawn again as readings arrive: the built-in curves come with them).
    if (!coolingEditing()) {
      const curve = coolingChoice(status).curve;
      coolingGraphElement = curve ? coolingGraph(curve) : null;
    }
    return [...(desktopControls ? [] : [coolingBanner(status)]), ...(coolingGraphElement ? [coolingGraphElement] : []), grid];
  }
  function coolingEditing() { return coolingNew || coolingEdit; }
  // Editing starts from the chosen profile: a saved one is changed (and can be renamed); a built-in
  // one, or a curve from before profiles had names, becomes a new profile to name.
  function startCoolingEdit(draw = true) {
    const {selected, active, curve} = coolingChoice();
    coolingPickerOpen = false; coolingDeleteConfirm = false; coolingDirty = false;
    coolingDraft = (curve || coolingConfig().custom_curve || COOLING_DEFAULT_CURVE).map(point => [...point]);
    coolingNew = !active; coolingEdit = !!active; coolingName = active?.name || '';
    coolingDraftKey = active?.id || 'new:' + selected;
    if (draw) render();
  }
  function stopCoolingEdit() {
    coolingNew = false; coolingEdit = false; coolingDraftKey = ''; coolingDirty = false; coolingDeleteConfirm = false;
  }
  function renderCooling() {
    const status = coolingStatus;
    if (!status) {
      content.appendChild(node('p', 'Reading fan and temperature sensors…', 'fw-muted'));
      return;
    }
    if (status.error) {
      content.appendChild(node('p', status.error, 'fw-error'));
      return;
    }
    const {conf, selected, saved, active, name, curve} = coolingChoice(status);
    const editing = coolingEditing();
    if (editing && !coolingDraft) startCoolingEdit(false);
    coolingGraphElement = editing ? coolingGraph(coolingDraft) : null;
    coolingLiveElement = node('div', null, 'fw-cooling-live');
    coolingLiveElement.replaceChildren(...coolingLive(status));
    content.appendChild(coolingLiveElement);
    // The profile picker, and beside it the pencil that edits the chosen profile.
    const profileBox = node('div', null, 'fw-cooling-profile');
    const row = node('div', null, 'fw-cooling-profile-row');
    const toggle = action(null, () => {
      coolingPickerOpen = !coolingPickerOpen; render();
    }, 'fw-cooling-profile-toggle fw-dropdown');
    append(toggle, node('span', 'Profile: ' + (coolingNew ? 'New Profile' : name), 'fw-picker-name'), chevron(coolingPickerOpen));
    toggle.setAttribute('aria-label', 'Choose Cooling profile');
    toggle.setAttribute('aria-expanded', String(coolingPickerOpen));
    row.appendChild(toggle);
    if (selected !== 'stock' || editing) {
      const pencil = iconAction('edit', editing ? 'Stop editing' : active ? 'Edit ' + active.name :
        selected === 'custom' ? 'Name and edit this curve' : 'Edit a copy of ' + name, () => {
        if (editing) { stopCoolingEdit(); render(); } else startCoolingEdit();
      }, 'fw-state' + (editing ? ' fw-on' : ''));
      pencil.setAttribute('aria-pressed', String(editing));
      row.appendChild(pencil);
    }
    profileBox.appendChild(row);
    if (coolingPickerOpen) {
      const list = node('div', null, 'fw-picker-list');
      const option = (label, chosen, pick) => {
        const item = action(label, () => { coolingPickerOpen = false; stopCoolingEdit(); pick(); }, 'fw-picker-option');
        item.setAttribute('aria-selected', String(chosen));
        list.appendChild(item);
      };
      for (const [id, label] of COOLING_BUILT_IN)
        option(label, !coolingNew && id === selected, () => request('set_cooling_profile', {profile:id}));
      for (const profile of saved)
        option(profile.name, !coolingNew && active?.id === profile.id, () => request('use_cooling_profile', {id:profile.id}));
      // A custom curve from before profiles had names stays selectable until it is saved under one.
      if (selected === 'custom' && !active) option('Custom', !coolingNew, () => render());
      option('+ New Profile', coolingNew, () => {
        coolingNew = true; coolingName = ''; coolingDirty = false;
        coolingDraft = (curve || COOLING_DEFAULT_CURVE).map(point => [...point]); coolingDraftKey = 'new:' + selected;
        render();
      });
      profileBox.appendChild(list);
    }
    content.appendChild(profileBox);
    if (selected !== 'stock' && !status.framework_controller && !status.offline) content.appendChild(node('p',
      'Profile saved. Install FrameWork again with your Frame password to apply it; stock cooling stays on.', 'fw-muted'));
    else if (status.framework_controller && status.controller_current === false) content.appendChild(node('p',
      'Install FrameWork again with your Frame password to update the Cooling controller.', 'fw-muted'));
    if (editing) renderCoolingEditor(active, saved.length);
    renderPerformance(status, conf);
  }
  // The fan curve's picture (a draft being edited, or the chosen profile's).
  function coolingGraph(points) {
    const plot = svgNode('svg', {viewBox:'0 0 520 118',class:'fw-curve-preview',
      role:'img','aria-label':'Fan speed curve'});
    const x = temp => 24 + (temp - 40) * 9.44, y = pwm => 88 - (pwm - 30) * 1.15;
    // Dotted guides: one upright line at each temperature the curve is set at, and the
    // lowest and highest fan output across.
    for (const pwm of [30, 98]) plot.appendChild(svgNode('line', {x1:10, x2:510, y1:y(pwm), y2:y(pwm),
      stroke:'var(--fw-inactive)', 'stroke-width':1, 'stroke-dasharray':'2 5', 'stroke-opacity':0.6}));
    for (const [temp] of points) {
      plot.appendChild(svgNode('line', {x1:x(temp), x2:x(temp), y1:6, y2:94, stroke:'var(--fw-inactive)',
        'stroke-width':1, 'stroke-dasharray':'2 4', 'data-fw-guide':temp}));
      const label = svgNode('text', {x:x(temp), y:110, 'text-anchor':'middle', 'font-size':11, fill:'var(--fw-inactive)'});
      label.textContent = temp + '°';
      plot.appendChild(label);
    }
    const graph = svgNode('polyline', {fill:'none',stroke:'var(--fw-accent)',
      'stroke-width':4,'stroke-linecap':'round','stroke-linejoin':'round'});
    plot.appendChild(graph);
    const dots = points.map(() => plot.appendChild(svgNode('circle', {r:5, fill:'var(--fw-surface)',
      stroke:'var(--fw-accent-blue)', 'stroke-width':2.5})));
    plot.update = () => {
      graph.setAttribute('points', points.map(([temp,pwm]) => `${x(temp)},${y(pwm)}`).join(' '));
      points.forEach(([temp, pwm], index) => { dots[index].setAttribute('cx', x(temp)); dots[index].setAttribute('cy', y(pwm)); });
    };
    plot.update();
    return plot;
  }
  // Standalone performance profiles: stock-limit CPU/GPU clock ranges, applied by the Cooling controller.
  const PERFORMANCE = [['stock','Stock'],['responsive','Responsive'],['balanced_battery','Balanced Battery'],
    ['battery_saver','Battery Saver']];
  const PERFORMANCE_HELP = {
    stock:'SteamOS decides CPU and GPU clocks across their full range.',
    responsive:'Keeps the GPU from dropping below 500 MHz, so it ramps up sooner: steadier frames, more power.',
    balanced_battery:'Caps the GPU at 770 MHz and the CPU at 2.5 GHz: longer battery, small headroom loss.',
    battery_saver:'Caps the GPU at 629 MHz and the CPU at 1.95 GHz: longest battery, for light apps and video.',
  };
  function renderPerformance(status, conf) {
    const chosen = conf.performance || 'stock', applied = status.performance;
    const box = node('section', null, 'fw-cooling-performance');
    box.appendChild(node('h3', 'Performance', 'fw-section-title'));
    box.appendChild(segmented('Performance profile', PERFORMANCE, chosen,
      value => request('set_performance_profile', {profile:value}), false, true));
    box.appendChild(node('p', PERFORMANCE_HELP[chosen] + ' Never above stock clocks; thermal limits still apply.', 'fw-muted'));
    let state = '';
    if (!applied || !applied.available) {
      if (chosen !== 'stock') state = 'Saved. Install FrameWork again with your Frame password to apply it; stock clocks remain.';
    } else if (applied.detail) state = applied.detail;
    else if (applied.profile !== chosen) state = 'Applying…';
    if (state) box.appendChild(node('p', state, applied?.detail ? 'fw-error' : 'fw-muted'));
    content.appendChild(box);
  }
  // Editing a profile: its name, then its five points (the curve above follows them).
  function renderCoolingEditor(active, savedCount) {
    const name = field('Profile name', coolingName, 'cooling-profile-name'); name.maxLength = 30;
    name.setAttribute('aria-label', 'Profile name');
    const canSave = () => !!coolingName.trim() && (coolingDirty || coolingNew || !active || coolingName.trim() !== active.name);
    const save = saveButton('Save fan profile', async () => {
      const result = await request('save_cooling_profile',
        {id:coolingNew ? null : active?.id || null, name:coolingName.trim(), points:coolingDraft});
      if (result) { stopCoolingEdit(); render(); }
    }, !canSave());
    name.addEventListener('input', () => { coolingName = name.value; save.disabled = !canSave(); });
    const buttons = [save, action('Cancel', () => { stopCoolingEdit(); render(); })];
    if (!coolingNew && active) buttons.push(trashButton('Remove fan profile ' + active.name, async () => {
      if (!coolingDeleteConfirm) { coolingDeleteConfirm = true; render(); return; }
      coolingDeleteConfirm = false;
      if (await request('delete_cooling_profile', {id:active.id})) { stopCoolingEdit(); render(); }
    }, false, coolingDeleteConfirm));
    content.appendChild(fieldRow(name, ...buttons));
    if (coolingNew && savedCount >= 12)
      content.appendChild(node('p', 'Twelve profiles are saved. Remove one before saving another.', 'fw-error'));
    content.appendChild(node('div', 'Fan output (% of max)', 'fw-section'));
    coolingDraft.forEach((point, index) => {
      const row = node('div', null, 'fw-curve-row');
      const value = node('span', fanPercent(point[1]), 'fw-curve-pwm');
      const floor = index === 3 ? 78 : index === 4 ? 98 : index ? coolingDraft[index - 1][1] : 30;
      const ceiling = index === 4 ? 98 : index < 4 ? coolingDraft[index + 1][1] : 98;
      const step = (delta) => {
        point[1] = Math.max(floor, Math.min(ceiling, point[1] + delta));
        coolingDirty = true; value.textContent = fanPercent(point[1]); coolingGraphElement?.update?.(); render();
      };
      const down = action('−', () => step(-1), 'fw-curve-step');
      const up = action('+', () => step(1), 'fw-curve-step');
      down.disabled = point[1] <= floor; up.disabled = point[1] >= ceiling;
      down.setAttribute('aria-label', `Decrease fan output at ${point[0]} degrees`);
      up.setAttribute('aria-label', `Increase fan output at ${point[0]} degrees`);
      append(content, append(row, node('span', `${point[0]} °C`, 'fw-curve-temp'), down,
        value, up));
    });
    content.appendChild(node('p', 'Available output: 31–100%. At 80 °C the minimum is 80%; at 90 °C it is 100%. Charging keeps at least 41%.', 'fw-muted'));
  }
  // ── ui/10-playspaces.js ──
  // Playspaces: named rooms and seated setups (framework/playspaces.py). The Frame keeps each room's
  // home and boundary and recognises the room itself; a Room-scale playspace names a room, a Seated one
  // works anywhere. The page lists them with the tools; the Command Bar's Playspace card carries the
  // same tools and the playspaces usable in this room. The saved list comes with the state (so the PC
  // App shows it with the Frame away); the room the Frame is in comes from playspace_status.
  function playspacesEnabled() { return snapshot?.config?.modules?.playspaces?.enabled !== false; }
  function playspaceItems() { return snapshot?.config?.modules?.playspaces?.items || []; }
  function playspacesShown() {
    return visible && !frameOffline && ((page === 'playspaces' && !moduleClosed) || stripCard === 'playspace');
  }
  async function refreshPlayspaces(force = false) {
    if (playspacesLoading || frameOffline || (!force && !playspacesShown())) return;
    playspacesLoading = true;
    const reply = await call('playspace_status');
    playspacesLoading = false;
    // A Frame running an older FrameWork has no Playspaces yet.
    const value = reply.ok ? reply.value : {error:/unknown.*action|invalid action/i.test(reply.error || '') ?
      'Update FrameWork on the Frame to use Playspaces' : reply.error || 'Playspaces unavailable'};
    if (!reply.ok && playspacesStatus && !playspacesStatus.error) return;  // keep the last good answer
    playspacesStatus = value;
    if (replyChanged('playspaces', value)) playspacesRedraw();
  }
  function playspacesRedraw() { if (page === 'playspaces' && !moduleClosed) renderSoon(); else updateStrip(); }
  // Every change answers with the new status, shown at once.
  async function playspaceAction(act, arg = {}, busy = act) {
    playspacesBusy = busy; playspacesRedraw();
    const reply = await call(act, arg, 15000);
    playspacesBusy = '';
    if (!reply.ok) { setError(reply.error || 'Action failed'); return null; }
    error = '';
    playspacesStatus = reply.value; lastReplies.set('playspaces', JSON.stringify(reply.value));
    playspacesRedraw();
    return reply.value;
  }
  function playspaceUsable(item, status) {
    return item.kind === 'seated' || (!!status?.live?.universe && item.universe === status.live.universe);
  }
  function playspaceSummary(status) {
    if (frameOffline) return 'Frame away';
    if (!status) return 'Reading SteamVR’s playspace…';
    if (status.error) return status.error;
    if (!status.live?.awake) return 'Headset asleep';
    if (!status.live?.universe) return 'Looking for the room…';
    const active = playspaceItems().find(item => item.id === status.active);
    const room = playspaceItems().find(item => item.id === status.room);
    if (!active) return room ? room.name : playspacesEnabled() ? 'New room' : 'Room recognised';
    return `${active.name} · ${active.kind === 'seated' ? 'Seated' : 'Room-scale'}` +
      (room && room !== active ? ' · in ' + room.name : '');
  }
  // Recenter, Travel Mode, then SteamVR's own floor-height and boundary steps.
  function playspaceTools(status, withSave) {
    const live = status?.live || {}, travel = status?.travel, offline = frameOffline || !status || !!status.error;
    const tools = node('div', null, 'fw-playspace-tools');
    tools.setAttribute('role', 'group'); tools.setAttribute('aria-label', 'Playspace tools');
    const tool = (kind, label, act, arg, disabled, on) => {
      const btn = iconAction(kind, label, () => playspaceAction(act, arg, kind), 'fw-state' + (on ? ' fw-on' : ''));
      btn.disabled = offline || !!disabled || !!playspacesBusy;
      if (on !== undefined) btn.setAttribute('aria-pressed', String(!!on));
      return btn;
    };
    append(tools,
      tool('recenter', 'Recenter (Home here)', 'playspace_recenter', {}, !live.worn),
      // Each switch restarts the Frame's tracking; the service spaces them out (travel_wait).
      tool('travel', travel ? 'Travel Mode: on' : 'Travel Mode: off', 'playspace_travel', {enabled:!travel},
        typeof travel !== 'boolean' || status?.travel_wait > 0, travel === true),
      tool('floor', 'Floor height (SteamVR)', 'playspace_setup', {step:'floor'}, !live.awake),
      tool('boundary', 'New boundary (SteamVR)', 'playspace_setup', {step:'full'}, !live.awake));
    if (withSave) {
      // A room not saved yet is saved as Room-scale, then a Seated one; its editor opens to name it.
      // Travel Mode tracks in a room of its own, never saved as a room.
      const kind = status?.room || status?.travel ? 'seated' : 'room';
      const save = saveButton(kind === 'room' ? 'Save this room' : 'Save a Seated playspace', async () => {
        const result = await playspaceAction('playspace_save', {kind}, 'save');
        const saved = result && playspaceItems().find(item => item.id === result.active) ||
          result?.settings?.items?.find(item => item.id === result.active);
        if (saved) { playspaceEdit = saved.id; playspaceName = saved.name; playspaceRemoveArmed = ''; render(); }
      }, offline || !live.universe || !!playspacesBusy || playspaceItems().length >= 24);
      tools.appendChild(save);
    }
    return tools;
  }
  // One playspace: tap to use it (again: its Travel Mode back, a Seated one recentered). `compact` (the
  // Command Bar, or the list being put in order) leaves out the editing pencil; `arranging` rows only
  // drag, so a tap never puts one in use.
  function playspaceRow(item, status, compact, arranging = false) {
    const usable = playspaceUsable(item, status), active = status?.active === item.id;
    const row = node('div', null, 'fw-playspace' + (active ? ' fw-on' : '') + (usable ? '' : ' fw-elsewhere'));
    row.dataset.fwPlayspace = item.id;
    const pick = action(null, () => { if (!arranging) playspaceAction('playspace_use', {id:item.id}, item.id); },
      'fw-playspace-pick');
    // Arranging, the row takes the pointer (the button lets it through: fw-arranging in 01-styles.js).
    const unusable = !usable || frameOffline || !status || !!status.error || !status.live?.awake || !!playspacesBusy;
    if (arranging) pick.setAttribute('aria-disabled', 'true'); else pick.disabled = unusable;
    pick.setAttribute('aria-pressed', String(active));
    pick.setAttribute('aria-label', (active ? 'In use: ' : 'Use ') + item.name);
    const detail = [item.kind === 'seated' ? 'Seated' : 'Room-scale', ...(item.travel ? ['Travel Mode'] : []),
      ...(usable ? [] : ['another room']), ...(playspacesBusy === item.id ? ['switching…'] : [])].join(' · ');
    const seated = item.kind === 'seated';
    append(pick, glyph(seated ? 'playspace:seated' : 'playspace:room'),
      append(node('span', null, 'fw-playspace-text'), node('span', item.name, 'fw-playspace-name'),
        node('span', detail, 'fw-playspace-detail')));
    row.appendChild(pick);
    if (!compact) {
      const open = playspaceEdit === item.id;
      const pencil = iconAction('edit', open ? 'Stop editing' : 'Edit ' + item.name, () => {
        playspaceEdit = open ? '' : item.id; playspaceName = item.name; playspaceRemoveArmed = ''; render();
      }, 'fw-state' + (open ? ' fw-on' : ''));
      pencil.setAttribute('aria-pressed', String(open));
      row.appendChild(pencil);
    }
    return row;
  }
  // The open playspace's name, This Room, remove, then its type and Travel Mode.
  function renderPlayspaceEditor(item, status) {
    const name = field('Playspace name', playspaceName, 'playspace-name'); name.maxLength = 30;
    name.setAttribute('aria-label', 'Playspace name');
    const canSave = () => !!playspaceName.trim() && playspaceName.trim() !== item.name;
    const save = saveButton('Save name', () => playspaceAction('playspace_edit', {id:item.id, changes:{name:playspaceName.trim()}}, 'edit'),
      !canSave() || !!playspacesBusy);
    name.addEventListener('input', () => { playspaceName = name.value; save.disabled = !canSave() || !!playspacesBusy; });
    const live = status?.live;
    // This is the room: it names the room the Frame is in now (after a new scan gave it a new id, say).
    const here = iconAction('this_room', 'This is the room I’m in', () => playspaceAction('playspace_room', {id:item.id}, 'room'));
    here.disabled = frameOffline || !live?.universe || item.universe === live.universe || !!playspacesBusy ||
      (item.kind === 'room' && !!status?.room && status.room !== item.id);
    const armed = playspaceRemoveArmed === item.id;
    const remove = trashButton('Remove ' + item.name, async () => {
      if (!armed) { playspaceRemoveArmed = item.id; render(); return; }
      playspaceRemoveArmed = '';
      if (await playspaceAction('playspace_remove', {id:item.id}, 'remove')) { playspaceEdit = ''; render(); }
    }, !!playspacesBusy, armed);
    const box = node('div', null, 'fw-playspace-editor');
    box.appendChild(fieldRow(name, save, here, remove));
    content.appendChild(box);
    setting('Type', segmented('Playspace type', [['room', 'Room-scale'], ['seated', 'Seated']], item.kind,
      kind => playspaceAction('playspace_edit', {id:item.id, changes:{kind}}, 'edit'), !!playspacesBusy ||
        (item.kind === 'seated' && playspaceItems().some(other => other.kind === 'room' && other.universe === item.universe))),
      item.kind === 'seated' ? 'Recenters where you sit when you choose it' : 'Names the room; the Frame keeps its home and boundary');
    switchSetting('Travel Mode', item.travel,
      on => playspaceAction('playspace_edit', {id:item.id, changes:{travel:on}}, 'edit'),
      {hint:'For a moving car, train or plane only. Switching restarts tracking'});
  }
  function renderPlayspaces() {
    const status = playspacesStatus;
    if (!status && !frameOffline) refreshPlayspaces(true);
    const head = node('div', null, 'fw-playspace-status' + (status?.error ? ' fw-error' : ''));
    head.setAttribute('role', 'status');
    append(head, node('span', playspaceSummary(status), 'fw-playspace-summary'));
    content.appendChild(head);
    // A room backup restored from the PC App goes in place while SteamVR is stopped.
    if (status?.restore_pending) content.appendChild(node('p', 'Rooms from a backup come back when SteamVR restarts.', 'fw-muted'));
    // A Travel Mode switch waits its turn after the last one (the service switches it on its own).
    if (status?.travel_pending) content.appendChild(node('p', `Travel Mode switches in ${Math.max(1, status.travel_wait || 0)} s…`, 'fw-muted'));
    else if (status?.travel_wait > 0) content.appendChild(node('p', 'Tracking is restarting after a Travel Mode switch…', 'fw-muted'));
    content.appendChild(playspaceTools(status, true));
    // The room's boundary is off while a Seated playspace is in use (framework/playspaces.py sync_bounds).
    switchSetting('Hide the boundary while seated', snapshot?.config?.modules?.playspaces?.hide_seated_bounds !== false,
      on => playspaceAction('playspace_options', {changes:{hide_seated_bounds:on}}, 'options'),
      {hint:'The boundary’s walls and floor outline go invisible. A Room-scale playspace brings them back'});
    const items = playspaceItems();
    if (!items.length) { content.appendChild(node('p', 'No playspaces saved yet.', 'fw-muted')); return; }
    // Their order is the Command Bar card's and Next Playspace's. The lock at the title's right puts
    // them in a new one (saved offline too, from the PC App: pc_gui/offline.py).
    const arranging = playspacesUnlocked && items.length > 1;
    const lock = items.length > 1 ? arrangeLock(arranging, 'playspace order', () => {
      playspacesUnlocked = !arranging; playspaceEdit = ''; playspaceRemoveArmed = ''; render();
    }) : '';
    group('Saved Playspaces', list => {
      const rows = items.map(item => {
        const row = content.appendChild(playspaceRow(item, status, arranging, arranging));
        if (!arranging && playspaceEdit === item.id) renderPlayspaceEditor(item, status);
        return row;
      });
      if (arranging) arrangeRows(list, rows, items.map(item => item.id),
        ids => playspaceAction('playspace_reorder', {ids}, 'reorder'), true);
    }, lock);
  }
  // The Command Bar's Playspace card: the tools, then the playspaces usable here.
  function playspacePanel(status) {
    const wrap = node('div', null, 'fw-stream-panel fw-playspace-card');
    wrap.setAttribute('role', 'group'); wrap.setAttribute('aria-label', 'Playspace');
    const head = node('div', null, 'fw-stream-general');
    append(head, node('span', playspaceSummary(status), 'fw-stream-name'));
    wrap.appendChild(head);
    wrap.appendChild(playspaceTools(status, false));
    if (playspacesEnabled()) {
      const usable = playspaceItems().filter(item => playspaceUsable(item, status));
      for (const item of usable) wrap.appendChild(playspaceRow(item, status, true));
    }
    return wrap;
  }
  // ── ui/11-diagnostics.js ──
  // Polls update only the cards whose readings changed. Keep the header under the pointer
  // and leave other cards (including the incident controls) attached to the page.
  function updateDiagnosticCards() {
    const status = diagnosticsStatus, target = diagnosticsElement;
    if (status?.error && target.children.length === 1 && target.children[0].className === 'fw-error' &&
        target.children[0].textContent === status.error) return;
    const kept = new Map(Array.from(target.children, el => [el.dataset.fwComponent, el]));
    function readingCard(id, title, readings, build) {
      const shown = kept.get(id), key = JSON.stringify(readings);
      if (shown) {
        const body = shown.children[1];
        if (body && key !== shown.fwReadings) {
          const fresh = node('div');
          build(fresh);
          morphChildren(body, Array.from(fresh.children));
        }
        shown.fwReadings = key;
        return shown;
      }
      const el = card(id, title, build);
      el.fwReadings = key;
      return el;
    }
    const cards = diagnosticCards(status, readingCard);
    for (let i = 0; i < cards.length; i++) {
      if (cards[i] !== target.children[i]) target.insertBefore(cards[i], target.children[i] || null);
    }
    while (target.children.length > cards.length) target.children[target.children.length - 1].remove();
  }
  function diagnosticCards(status, readingCard) {
    if (!status) return [node('p', 'Reading system and connection state…', 'fw-muted')];
    if (status.error) return [node('p', status.error, 'fw-error')];
    const cells = [];
    const value = (number, suffix = '') => number == null ? 'Unavailable' : `${number}${suffix}`;
    const rowsCard = (title, id, rows) => readingCard(id, title, rows, box => {
      for (const [label, reading] of rows) box.appendChild(append(node('div', null, 'fw-diagnostic-row'),
        node('span', label), node('span', reading)));
    });
    const sys = status.system || {}, net = status.connection || {};
    const battery = sys.battery || {}, gpu = sys.gpu || {}, memory = sys.memory || {};
    const storage = sys.storage || {}, systemStorage = sys.system_storage || {};
    const fan = sys.fan || {};
    const stream = net.stream_telemetry && typeof net.stream_telemetry === 'object' ? net.stream_telemetry : {};
    cells.push(rowsCard('System Status', 'framework.status', [
      ['Battery', battery.percent == null ? 'Unavailable' : `${battery.percent}% · ${battery.state}`],
      ['CPU load', sys.cpu_percent == null ? 'Waiting for next reading' : `${sys.cpu_percent}%`],
      ['GPU load', value(gpu.percent, '%')],
      ['Memory used', memory.used_mib == null ? 'Unavailable' : `${memory.used_mib} / ${memory.total_mib} MiB`],
      ['System disk free', systemStorage.free_gib == null ? 'Unavailable' : `${systemStorage.free_gib} / ${systemStorage.total_gib} GiB`],
      ['User disk free', storage.free_gib == null ? 'Unavailable' : `${storage.free_gib} / ${storage.total_gib} GiB`],
      ['CPU temperature', value(sys.cpu_temp_c, ' °C')],
      ['GPU temperature', value(sys.gpu_temp_c, ' °C')],
      ['Fan speed', value(fan.rpm, ' RPM')],
      ['Fan output', value(fan.output_percent, '%')],
      ['Fan alarm', fan.alarm == null ? 'Unavailable' : fan.alarm ? 'Alarm' : 'Clear'],
    ]));
    const conflicts = status.conflicts || {};
    const issues = Array.isArray(conflicts.issues) ? conflicts.issues : [];
    cells.push(rowsCard('Compatibility', 'framework.conflicts', issues.length
      ? issues.map(issue => [issue.name || 'Conflict', issue.detail || 'Review the conflicting app'])
      : [['Conflicting apps', 'None detected'], ['Fan control', conflicts.fan_safe ? 'Single owner verified' : 'Ownership unavailable']]));
    cells.push(...connectionCard(status, net, stream, value, readingCard));
    return cells;
  }
  const SOURCE_LABELS = {stream:'Stream', wifi:'Wi-Fi', pc:'PC'};
  const HEALTH_LABELS = {good:'Streaming well', degraded:'Streaming with issues', idle:'Not streaming from a PC'};
  const wifiBand = mhz => mhz == null ? null : mhz < 3000 ? '2.4 GHz' : mhz < 5925 ? '5 GHz' : '6 GHz';
  // Everything between the PC and this Frame, a card each: the stream links with overall
  // health, the Frame's Wi-Fi underneath them, FrameWork's own Steam bridges, the event history.
  function connectionCard(status, net, stream, value, readingCard) {
    const row = (box, label, reading) => box.appendChild(append(node('div', null, 'fw-diagnostic-row'),
      node('span', label), node('span', reading)));
    const health = status.health || null, summary = health?.summary || {};
    const wifi = net.wifi || {}, bridge = net.framework || {};
    const links = Array.isArray(stream.links) ? stream.links : [];
    const cards = [];
    const age = stream.state === 'last_seen' && stream.observed_at != null
      ? Math.max(0, status.sampled_at - stream.observed_at) : null;
    cards.push(readingCard('framework.connection.stream', 'PC Streaming', [!!health, summary.state, summary.issues, stream.state, links, age], box => {
      if (health) {
        const state = summary.state || 'idle';
        box.appendChild(append(node('div', null, 'fw-health-state fw-health-' + state),
          node('span', null, 'fw-health-dot'), node('span', HEALTH_LABELS[state] || HEALTH_LABELS.idle)));
        if (summary.issues?.length) row(box, 'Issues now', summary.issues.join(', '));
      }
      row(box, 'Reading', stream.state === 'live' ? 'Live from SteamVR'
        : age !== null
          ? `Last shown ${age}s ago` : 'Waiting for Steam streaming status');
      for (const link of links) {
        row(box, link.name, link.connected ? `Connected · ${link.quality || 'quality unavailable'}` : 'Disconnected');
        if (link.connected) row(box, `${link.name} loss · ping`,
          `${value(link.packet_loss_percent, '%')} · ${value(link.ping_ms, ' ms')}`);
      }
    }));
    cards.push(readingCard('framework.connection.wifi', 'Frame Wi-Fi', [wifi, net.interface, net.gateway], box => {
      row(box, 'Wi-Fi', wifi.connected == null ? 'Unavailable' : wifi.connected ? 'Connected' : 'Disconnected');
      if (wifi.connected) {
        const band = wifiBand(wifi.frequency_mhz);
        row(box, 'Signal', `${value(wifi.signal_dbm, ' dBm')}${band ? ` · ${band} (${wifi.frequency_mhz} MHz)` : ''}`);
        row(box, 'Link rate', wifi.rx_mbps == null || wifi.tx_mbps == null ? 'Unavailable' :
          `RX ${wifi.rx_mbps} / TX ${wifi.tx_mbps} Mbit/s`);
      }
      row(box, 'Network route', net.interface ? `${net.interface} → ${net.gateway || 'gateway unavailable'}` : 'Unavailable');
    }));
    cards.push(readingCard('framework.connection.bridges', 'FrameWork', bridge, box => {
      row(box, 'Steam Dashboard', bridge.dashboard ? 'Connected' : 'Disconnected');
      row(box, 'FrameWork taskbar', bridge.taskbar ? 'Connected' : 'Disconnected');
    }));
    if (health) cards.push(readingCard('framework.connection.health', 'Recent Events', [health.events, summary.recent_minutes, summary.recent_warnings], box => {
      row(box, `Warnings, last ${summary.recent_minutes || 10} min`, String(summary.recent_warnings || 0));
      const events = Array.isArray(health.events) ? health.events : [];
      if (!events.length) box.appendChild(node('p', 'No connection events recorded yet.', 'fw-muted'));
      for (const event of events.slice(0, healthExpanded ? 30 : 6)) {
        const item = node('div', null, 'fw-event fw-event-' + event.level);
        const count = event.count > 1 ? ` (×${event.count})` : '';
        append(item, node('span', new Date(event.at * 1000).toLocaleTimeString(), 'fw-event-time'),
          node('span', `${SOURCE_LABELS[event.source] || ''} · ${event.text}${count}`, 'fw-event-text'));
        for (const near of event.nearby || []) item.appendChild(node('span',
          `Nearby: ${SOURCE_LABELS[near.source] || ''} · ${near.text} (${near.offset > 0 ? '+' : ''}${near.offset}s)`, 'fw-event-near'));
        box.appendChild(item);
      }
      const buttons = [];
      if (events.length > 6) buttons.push(action(healthExpanded ? 'Show fewer' : 'Show more', () => {
        healthExpanded = !healthExpanded; render(); }));
      if (events.length) buttons.push(action('Clear history', async () => {
        const reply = await call('connection_clear');
        if (!reply.ok) { setError(reply.error || 'Could not clear history'); return; }
        if (diagnosticsStatus) diagnosticsStatus = {...diagnosticsStatus, health:reply.value};
        render();
      }));
      if (buttons.length) box.appendChild(line(...buttons));
    }));
    const capture = status.incidents;
    if (capture) cards.push(readingCard('framework.connection.incidents', 'Incident Capture', capture, box => incidentCard(box, capture)));
    return cards;
  }
  // Optional, bounded capture of serious connection events (off by default). Files stay on this
  // Frame until exported (to the Logs folder) or pulled with the PC's Get Logs.
  function incidentCard(box, capture) {
    const limits = capture.limits || {};
    const toggle = switchInput(capture.enabled, 'Capture incidents');
    toggle.addEventListener('change', async () => {
      toggle.disabled = true;
      const reply = await call('set_incident_capture', {enabled:toggle.checked});
      if (!reply.ok) setError(reply.error || 'Could not change Incident Capture');
      else if (diagnosticsStatus) diagnosticsStatus = {...diagnosticsStatus, incidents:reply.value};
      render();
    });
    box.appendChild(append(node('label', null, 'fw-diagnostic-row'), node('span', 'Capture incidents'), toggle));
    box.appendChild(node('p', 'Saves the minute around a serious stream, Wi-Fi or PC event, on this Frame: ' +
      `up to ${limits.per_day || 20} a day, kept ${limits.retention_days || 7} days (${limits.max_mb || 5} MB).`, 'fw-muted'));
    if (capture.collecting) box.appendChild(node('p', 'Capturing an incident now…', 'fw-muted'));
    const list = Array.isArray(capture.incidents) ? capture.incidents : [];
    if (!list.length) box.appendChild(node('p', capture.enabled ? 'No incidents captured yet.' : 'No incidents.', 'fw-muted'));
    const update = reply => {
      if (!reply.ok) { setError(reply.error || 'Incident action failed'); return; }
      if (diagnosticsStatus) diagnosticsStatus = {...diagnosticsStatus, incidents:reply.value};
      incidentExported = reply.value?.exported || '';
      render();
    };
    for (const item of list.slice(0, incidentsExpanded ? 50 : 5)) {
      const row = node('div', null, 'fw-event fw-event-' + (item.severity === 'bad' ? 'bad' : 'warn'));
      append(row, node('span', new Date(item.at * 1000).toLocaleString(), 'fw-event-time'),
        node('span', `${SOURCE_LABELS[item.source] || ''} · ${item.trigger || 'Incident'}`, 'fw-event-text'));
      if (incidentShown?.id === item.id) {
        const record = incidentShown;
        const samples = (record.samples?.before?.length || 0) + (record.samples?.after?.length || 0);
        row.appendChild(node('span', `${samples} readings · ${record.events?.length || 0} events · ` +
          `${record.log?.length || 0} log lines`, 'fw-event-near'));
        for (const event of (record.events || []).slice(0, 8)) row.appendChild(node('span',
          `${new Date(event.at * 1000).toLocaleTimeString()} ${SOURCE_LABELS[event.source] || ''} · ${event.text}`, 'fw-event-near'));
      }
      row.appendChild(line(
        action(incidentShown?.id === item.id ? 'Hide' : 'View', async () => {
          if (incidentShown?.id === item.id) { incidentShown = null; render(); return; }
          const reply = await call('incident_get', {id:item.id});
          if (!reply.ok) { setError(reply.error || 'Could not open the incident'); return; }
          incidentShown = reply.value; render();
        }),
        action('Export', async () => update(await call('incident_export', {id:item.id}))),
        action('Delete', async () => update(await call('incident_delete', {id:item.id})))));
      box.appendChild(row);
    }
    const buttons = [];
    if (list.length > 5) buttons.push(action(incidentsExpanded ? 'Show fewer' : 'Show all', () => {
      incidentsExpanded = !incidentsExpanded; render(); }));
    if (list.length) {
      buttons.push(action('Export all', async () => update(await call('incident_export', {}))));
      buttons.push(action(incidentDeleteArmed ? 'Tap again to delete all' : 'Delete all', async () => {
        if (!incidentDeleteArmed) {
          incidentDeleteArmed = true; render();
          setTimeout(() => { incidentDeleteArmed = false; render(); }, 4000);
          return;
        }
        incidentDeleteArmed = false;
        update(await call('incident_delete', {all:true, confirm:true}));
      }, incidentDeleteArmed ? 'fw-danger' : ''));
    }
    if (buttons.length) box.appendChild(line(...buttons));
    if (incidentExported) box.appendChild(node('p', 'Exported to ' + incidentExported, 'fw-muted'));
  }
  function renderDiagnostics() {
    diagnosticsElement = node('div', null, 'fw-diagnostic-content');
    updateDiagnosticCards();
    content.appendChild(diagnosticsElement);
  }
  // SteamVR setting controls remain visible with their last saved values when the owner is down.
  // locked: shown as configured, but only changeable while a PC stream is running.
  // `invert`: the switch reads the opposite of the setting ("Disable …" over an enable key).
  // `reason` (from vrContext): why the row can't be changed now, shown only while it can't.
  function vrToggle(label, name, values, reason, help, locked = false, invert = false) {
    const box = switchInput(values?.[name] === !invert, label);
    box.disabled = !values || locked;
    box.addEventListener('change', () => { box.disabled = true; tweakAction('set_vr_setting', {name, value:invert ? !box.checked : box.checked}); });
    setting(label, box, help, {label:true, locked, why:box.disabled ? reason : ''});
  }
  function vrChoice(label, name, values, options, reason, help, locked = false) {
    setting(label, segmented(label, options, values?.[name], value => tweakAction('set_vr_setting', {name, value}),
      !values || locked), help, {locked, why:!values || locked ? reason : ''});
  }
  function vrStepper(label, name, values, {min, max, step, format, less, more}, reason, help, locked = false) {
    const value = values?.[name];
    const set = next => tweakAction('set_vr_setting', {name, value:Math.round(Math.min(max, Math.max(min, next)) * 1000) / 1000});
    setting(label, stepControl(label, values ? format(value) : '—', () => set(value - step), () => set(value + step),
      {lessLabel:less, moreLabel:more, canLess:value > min, canMore:value < max, disabled:!values || locked}), help,
      {locked, why:!values || locked ? reason : ''});
  }
  // ── ui/12-monitors.js ──
  // What the PC Desktop capture is doing, in a few words.
  function pcDesktopState(status) {
    if (status.paired === false) return {kind:'off', text:'PC companion not installed'};
    if (status.error && !status.status) return {kind:'bad', text:'PC companion unreachable'};
    const pc = status.status, capture = pc.capture || {}, repair = pc.repair || {};
    if (repair.state === 'restarting') return {kind:'warn', text:'Restarting Steam on the PC… ' + (repair.message || '')};
    if (capture.state === 'stuck') return {kind:'bad', text:'PC Desktop capture is stuck'};
    if (repair.state === 'failed') return {kind:'bad', text:'Restart failed'};
    if (!pc.steam?.running) return {kind:'off', text:'Steam is not running on the PC'};
    return {kind:'good', text:capture.state === 'streaming' ? 'PC Desktop capture is running' :
      capture.state === 'starting' ? 'PC Desktop capture is starting' : 'PC Desktop capture is ready'};
  }
  function renderPcDesktop(status) {
    if (status.paired === false) {
      group('PC Companion', () => block(node('p', 'Steam on a Linux PC can leave the PC Desktop black after quickly ' +
        'restarting its desktop capture. The FrameWork PC companion watches for this and can fix it, and ' +
        'enables the PC streaming settings.'),
        node('p', 'On the streaming PC, run this from the FrameWork folder:', 'fw-muted'),
        node('p', 'bash pc/install-pc.sh steamos@frame', 'fw-code')));
      return;
    }
    if (!status.status) {
      group('PC Companion', () => {
        setting('Connection', node('span', 'Unreachable', 'fw-set-value'), String(status.error||'The PC companion has not reported its status yet.').replace(/^PC companion unreachable:\s*/, ''));
        if (!status.desktop) block(node('p', 'Make sure the PC is streaming to the Frame and its firewall allows TCP 47621.', 'fw-muted'));
      });
      return;
    }
    const pc = status.status, capture = pc.capture || {}, repair = pc.repair || {};
    if (pc.platform === 'windows') return;   // the capture that gets stuck is Linux's
    const stuck = capture.state === 'stuck';
    const restarting = repair.state === 'restarting';
    // One group: prevention first, then what the capture is doing and the way back from a hang.
    group('Desktop Capture', () => {
      switchSetting('Capture Protection', !!pc.prevention?.installed, enabled => tweakAction('set_desktop_fix', {enabled}),
        {aria:'Keep SteamVR Status from taking focus', hint:'Keeps SteamVR Status from taking focus, which hangs the capture.'});
      const state = pcDesktopState(status);
      setting('Capture', node('span', state.text.replace(/^PC Desktop capture is /, '').replace(/^./, c => c.toUpperCase()),
        'fw-pill fw-' + state.kind), state.text);
      if (repair.state === 'failed') block(node('p', 'Restart failed: ' + (repair.message || ''), 'fw-error'));
      if (stuck && !restarting) {
        block(node('p', (capture.reason || 'Steam stopped capturing the desktop') +
          '. Steam has to restart to recover: this closes Steam and SteamVR on the PC, starts them again, ' +
          'and briefly drops the VR Link connection.', 'fw-muted'));
        if (repairConfirm) actions(action('Cancel', () => { repairConfirm = false; render(); }),
          action('Restart Steam', () => { repairConfirm = false; tweakAction('repair_pc_desktop', {confirm:true}); }, 'fw-danger'));
        else actions(action('Restart Steam on PC', () => { repairConfirm = true; render(); }, 'fw-primary'));
      }
      const hangs = capture.hangs_detected || 0;
      setting('Stuck Captures', node('span', String(hangs), 'fw-set-value'), hangs ? 'In Steam\'s current log, last on ' +
        new Date(capture.last_hang * 1000).toLocaleString() : "None in Steam's current log.");
    });
  }
  // ---- Controls: the aux button, knocks and headset taps (framework/controls.py) ----
  const CONTROL_SLOTS = {
    aux:[['press_1', 'Press once'], ['press_2', 'Press twice'], ['press_3', 'Press three times'],
      ['press_4', 'Press four times'], ['press_5', 'Press five times'], ['long_press', 'Hold']],
    knocks:[['double', 'Knock twice'], ['triple', 'Knock three times']],
    taps:[['double', 'Tap twice'], ['triple', 'Tap three times']]};
  const KNOCK_KINDS = [['together', 'Controllers together', 'Knock the two controllers against each other'],
    ['surface', 'On a surface', 'Knock a controller on a desk, a wall or your leg'],
    ['headset', 'On the headset', 'Knock a controller lightly on the headset']];
  async function refreshScreens() {
    if(screensLoading || screensBusy || !visible || page!=='screens' || !screensEnabled())return;
    screensLoading=true;const reply=await call('screens_status');screensLoading=false;
    if(!visible || page!=='screens')return;
    screensStatus=reply.ok?reply.value:{error:reply.error||'Monitors unavailable'};
    const live=screensStatus.status||{};
    if(replyChanged('screens',[screensStatus.error,screensStatus.settings,screensStatus.closed,live.connected,live.steamvr_running,live.platform,live.phase,live.error,live.features,live.virtual_sessions,
      screensStatus.dock,screensStatus.dock_status,live.input?.desktop_control,
      (live.screens||[]).map(s=>[s.id,s.kind,s.visible,s.locked,s.mount,s.carried,s.width_m,s.curvature,s.pitch,s.roll,s.phase,s.error,s.resolution_current,s.resolution_modes,s.vertical_linked,s.vertical_bend])]))renderSoon();
  }
  async function screenAction(action,extra={}) {
    if(screensBusy)return;screensBusy=true;
    const reply=await call('screens_action',{action,...extra});screensBusy=false;
    if(!reply.ok){setError(reply.error||'Monitor control failed');return;}
    screensStatus={...screensStatus,...reply.value};error='';render();
  }
  async function desktopKeyboard(){const r=await call('desktop_keyboard',{on:true});if(!r.ok)setError(r.error);return r.ok;}
  function renderAccessibility() {
    block(node('p','Desktop tools stay on this wrist rail. Turn your wrist back to return to your modules.','fw-muted'));
    actions(action('Show Desktop Keyboard',desktopKeyboard),
      action('Hide Keyboard',()=>call('desktop_keyboard',{on:false})));
    group('Desktop keys',()=>{
      actions(...[['Backspace','Backspace'],['Enter','Enter'],['Tab','Tab'],['Escape','Escape'],['←','Left'],['↑','Up'],['↓','Down'],['→','Right']].map(([label,key])=>action(label,()=>call('desktop_key',{key}))));
    });
  }
  // The PC app's Monitors setup: this PC's capture service, SteamVR startup and default frame rate.
  // FrameBridge answers these on the PC (companion.py monitor_setup), so they work with the Frame away.
  let pcMonitors=null,pcMonitorsBusy=false,pcMonitorsAt=0;
  async function refreshPcMonitors(){
    if(pcMonitorsBusy)return;pcMonitorsBusy=true;pcMonitorsAt=Date.now();
    const reply=await call('pc_monitors_status');pcMonitorsBusy=false;
    pcMonitors=reply.ok?reply.value:{error:reply.error||'The PC companion is unavailable'};
    if(visible&&page==='screens'&&replyChanged('pcMonitors',pcMonitors))render();
  }
  async function changePcMonitors(change){
    if(pcMonitorsBusy)return;pcMonitorsBusy=true;render();
    const reply=await call('pc_monitors_set',change);pcMonitorsBusy=false;pcMonitorsAt=Date.now();
    if(reply.ok){pcMonitors=reply.value;error='';render();}
    else setError(reply.error||'The monitor setting could not be changed');
  }
  // Monitors is one switch: the Frame's module and this PC's capture service go on and off together
  // (off also stops its start with SteamVR), so nothing of Monitors runs while it is off. The switch
  // reads on while either part runs. Should the two ever disagree (an older setup, or a change that
  // failed), one row says which and puts it right.
  function monitorsSwitch(on, service, busy, apply, retry) {
    const known = typeof service?.enabled === 'boolean', running = on || service?.enabled === true;
    const needsPc = !running && !pcPaired();
    switchSetting('Monitors', running, apply, {aria:'Enable Monitors module', disabled:needsPc,
      hint:needsPc ? PC_APP_NEEDED : 'Your PC’s monitors in the headset: docking, controller input and tracking.'});
    if (!running) return false;
    if (known && service.enabled !== on) setting('PC Capture Service',
      action(on ? 'Start' : 'Stop', () => apply(on), '', busy), on ? 'Off, so Monitors cannot show this PC.' : 'Still on.');
    else if (!known) setting('PC Capture Service', action(busy ? 'Checking…' : 'Check PC', retry, '', busy),
      service?.error || 'Connect the paired PC to start its capture service.');
    return on;
  }
  async function setMonitorsOn(enabled){
    if(screensEnabled()!==enabled)await request('set_module_enabled',{module_id:'screens',enabled});
    if (typeof pcMonitors?.service?.enabled === 'boolean')
      await changePcMonitors({service:enabled});
  }
  function renderMonitorSetup(){
    if(!pcMonitorsBusy&&Date.now()-pcMonitorsAt>5000)refreshPcMonitors();
    leadGroup('Setup',()=>{
      const service=pcMonitors?.service&&!pcMonitors.service.error?pcMonitors.service:
        {error:pcMonitors?.service?.error||pcMonitors?.error||(pcMonitors?'':'Reading this PC’s capture service…')};
      if(!monitorsSwitch(screensEnabled(),service,pcMonitorsBusy,setMonitorsOn,refreshPcMonitors))return;
      // Monitors on means it starts with SteamVR (the PC keeps the two together); a line says so only
      // while that waits for SteamVR to close, or could not be set.
      const start=pcMonitors?.autostart;
      if(start&&(start.pending||start.error||start.available===false))setting('Start with SteamVR',
        node('span',start.error?'Not set':start.pending?'Waiting':'Unavailable','fw-set-value'),start.note||'');
      if(typeof pcMonitors?.default_fps==='number')setting('Default Frame Rate',segmented('Default monitor frame rate',
        [15,30,45,60,72,90,120,144].map(fps=>[fps,String(fps),fps+' FPS']),pcMonitors.default_fps,
        default_fps=>changePcMonitors({default_fps}),pcMonitorsBusy,true),
        'For monitors set to Auto. The headset and Steam streaming can lower it.',{stack:true});
    });
  }
  // ---- The PC's display arrangement (pc/desktop_layout.py), as KDE's and Windows' display settings
  // arrange it: drag a display beside another; it snaps to their edges and middles, and where it is
  // let go it lands touching one (never over one), as the outline shows while dragging. FrameBridge
  // answers on the PC, so it works with the Frame away. It is Monitors' preview, beside the
  // settings pane (`page` 'arrangement'); the two share FrameWork's monitor names and the chosen
  // monitor through frameworkShareMonitors (FrameBridge.shareMonitors). ----
  let desktopLayout=null,desktopLayoutBusy=false,desktopLayoutAt=0,desktopUndo=null,desktopSelected='',desktopDrag=null;
  let desktopNames=[],desktopShared='';
  const desktopPoll=setInterval(()=>{if(visible&&page==='arrangement'&&!desktopDrag&&Date.now()-desktopLayoutAt>4500)refreshDesktopLayout();},5000);
  // The settings pane's names for the monitors it shows, [[x, y], id, name], with where they are on the desktop.
  function desktopNamesFromStatus(){
    const live=screensStatus?.status?.screens||[],conf=screensStatus?.settings?.screens||[],names=[];
    // With SteamVR closed, a saved display of the PC's sits where KDE has it (screensStatus.closed).
    const closed=screensStatus?.status?.connected?null:screensStatus?.closed;
    const virtualOf=saved=>String(saved.source_id||'').startsWith('managed-virtual:');
    for(const kind of ['physical','virtual']){
      let n=0;
      for(const saved of conf){
        const item=closed?null:live.find(s=>s.id===saved.id);
        if(closed?virtualOf(saved)!==(kind==='virtual'):!item||(item.kind==='virtual')!==(kind==='virtual'))continue;
        n++;
        const at=closed?closed.displays?.find(d=>d.source&&d.source===saved.source_id)?.position:item.desktop_position;
        if(Array.isArray(at))names.push([at.slice(0,2),saved.id,(kind==='virtual'?'Virtual Monitor ':'Monitor ')+n]);
      }
    }
    return names;
  }
  function shareMonitors(){
    if(!desktopControls)return;
    const message=JSON.stringify({names:desktopNamesFromStatus(),selected:screensSelected||''});
    if(message===desktopShared)return;
    desktopShared=message;window.frameworkShareMonitors?.(message);
  }
  // From the other view: the names and choice (to the preview), or a display chosen on the map (to the settings).
  function receiveMonitors(raw){
    let value;try{value=JSON.parse(raw);}catch(_){return;}
    if(!value||typeof value!=='object')return;
    if(desktopPreview){
      if(Array.isArray(value.names))desktopNames=value.names.filter(n=>Array.isArray(n)&&Array.isArray(n[0])&&typeof n[1]==='string'&&typeof n[2]==='string');
      if(typeof value.selected==='string'&&value.selected!==screensSelected){
        screensSelected=value.selected;
        const at=desktopNames.find(n=>n[1]===value.selected)?.[0];
        const d=at&&desktopLayout?.displays?.find(e=>e.x===at[0]&&e.y===at[1]);if(d)desktopSelected=d.id;
      }
      if(visible&&page==='arrangement'&&!desktopDrag)render();
    }else if(desktopControls&&value.ask){desktopShared='';shareMonitors();
    }else if(desktopControls&&typeof value.selected==='string'&&value.selected&&value.selected!==screensSelected){
      screensSelected=value.selected;screensPickerOpen=false;screensResolutionOpen=false;
      if(visible&&page==='screens')render();
    }
  }
  async function refreshDesktopLayout(){
    if(desktopLayoutBusy)return;desktopLayoutBusy=true;desktopLayoutAt=Date.now();
    const reply=await call('pc_desktop_layout',{},10000);desktopLayoutBusy=false;
    desktopLayout=reply.ok?reply.value:{available:false,note:reply.error||'This PC’s displays could not be read',displays:[]};
    if(visible&&page==='arrangement'&&!desktopDrag&&replyChanged('desktop',desktopLayout))render();
  }
  async function arrangeDesktop(positions,undo){
    desktopLayoutBusy=true;
    // Shown where it was put at once; the reply is the arrangement as the system made it.
    for(const d of desktopLayout.displays){const p=positions.find(q=>q.id===d.id);if(p){d.x=p.x;d.y=p.y;}}
    render();
    const reply=await call('pc_desktop_arrange',{displays:positions},20000);
    desktopLayoutBusy=false;desktopLayoutAt=Date.now();
    if(reply.ok){desktopLayout=reply.value;desktopUndo=undo;error='';render();}
    else{setError(reply.error||'The displays could not be arranged');desktopLayoutAt=0;refreshDesktopLayout();}
  }
  // Rectangles [x0, y0, x1, y1]: over one another, or sharing part of an edge.
  const deskOverlap=(a,b)=>Math.min(a[2],b[2])>Math.max(a[0],b[0])&&Math.min(a[3],b[3])>Math.max(a[1],b[1]);
  const deskTouch=(a,b)=>((a[2]===b[0]||b[2]===a[0])&&Math.min(a[3],b[3])>Math.max(a[1],b[1]))||
    ((a[3]===b[1]||b[3]===a[1])&&Math.min(a[2],b[2])>Math.max(a[0],b[0]));
  function deskValid(rects){
    for(let i=0;i<rects.length;i++)for(let j=i+1;j<rects.length;j++)if(deskOverlap(rects[i],rects[j]))return false;
    const joined=new Set([0]),todo=[0];
    while(todo.length){const a=todo.pop();rects.forEach((r,b)=>{if(!joined.has(b)&&deskTouch(rects[a],r)){joined.add(b);todo.push(b);}});}
    return joined.size===rects.length;
  }
  // Where a display dragged to (x, y) lands: there, snapped to the others' edges and middles within
  // `snap`; and if that is over another or touches none, the nearest place touching one that is not.
  function deskPlace(displays,id,x,y,snap){
    const self=displays.find(d=>d.id===id),w=self.width,h=self.height,others=displays.filter(d=>d.id!==id);
    const rect=(d,px=d.x,py=d.y)=>[px,py,px+d.width,py+d.height];
    const snapTo=(value,targets)=>{let best=value,gap=snap;for(const t of targets){const g=Math.abs(t-value);if(g<gap){gap=g;best=t;}}return best;};
    const xs=others.flatMap(o=>[o.x+o.width,o.x-w,o.x,o.x+o.width-w,Math.round(o.x+o.width/2-w/2)]);
    const ys=others.flatMap(o=>[o.y+o.height,o.y-h,o.y,o.y+o.height-h,Math.round(o.y+o.height/2-h/2)]);
    const fits=(px,py)=>deskValid([rect(self,px,py),...others.map(o=>rect(o))]);
    const sx=Math.round(snapTo(x,xs)),sy=Math.round(snapTo(y,ys));
    const free=[sx,sy];
    if(fits(...free))return {at:free,free};
    let best=null,bestGap=Infinity;
    const clamp=(v,lo,hi)=>Math.max(lo,Math.min(hi,v));
    for(const o of others){
      const ay=Math.round(clamp(snapTo(y,ys),o.y-h+1,o.y+o.height-1)),ax=Math.round(clamp(snapTo(x,xs),o.x-w+1,o.x+o.width-1));
      for(const [px,py] of [[o.x+o.width,ay],[o.x-w,ay],[ax,o.y+o.height],[ax,o.y-h]]){
        const gap=Math.hypot(px-x,py-y);
        if(gap<bestGap&&fits(px,py)){best=[px,py];bestGap=gap;}
      }
    }
    return {at:best||[self.x,self.y],free};
  }
  function renderArrangement(){
    if(!desktopLayoutBusy&&!desktopDrag&&Date.now()-desktopLayoutAt>5000)refreshDesktopLayout();
    leadGroup('Arrangement',()=>{
      if(!desktopLayout){block(node('p','Reading this PC’s displays…','fw-muted'));return;}
      if(!desktopLayout.available||!desktopLayout.displays?.length){block(node('p',desktopLayout.note||'No displays found.','fw-muted'));return;}
      const displays=desktopLayout.displays.map(d=>({...d}));
      // FrameWork's names for the displays it shows (matched by where they are on the desktop).
      const named=new Map(desktopNames.map(([at,id,name])=>[at.join(','),{id,name}]));
      const known=d=>named.get(d.x+','+d.y);
      // Virtual displays FrameWork has not named (SteamVR off): numbered left to right.
      const virtuals=displays.filter(d=>d.kind==='virtual').sort((a,b)=>a.x-b.x||a.y-b.y).map(d=>d.id);
      const fallback=d=>d.kind==='virtual'?'Virtual display'+(virtuals.length>1?' '+(virtuals.indexOf(d.id)+1):''):d.name;
      if(!displays.some(d=>d.id===desktopSelected))desktopSelected=(displays.find(d=>known(d)?.id===screensSelected)||displays.find(d=>d.primary)||displays[0]).id;
      // The view: every display and room round them to drag into, as tall as the pane leaves room
      // for under the line below it.
      let x0=Math.min(...displays.map(d=>d.x)),y0=Math.min(...displays.map(d=>d.y));
      let x1=Math.max(...displays.map(d=>d.x+d.width)),y1=Math.max(...displays.map(d=>d.y+d.height));
      const widest=Math.max(...displays.map(d=>d.width)),tallest=Math.max(...displays.map(d=>d.height));
      x0-=widest*0.2;x1+=widest*0.2;y0-=tallest*0.3;y1+=tallest*0.3;
      // (The pane never scrolls: its padding and the line under the map come off its height.)
      const room=(content?.clientHeight||window.innerHeight||0)-120,across=(content?.clientWidth||window.innerWidth||0)-40;
      const shape=room>0&&across>0?Math.max(0.3,Math.min(1.1,room/across)):0.45;
      if((y1-y0)<(x1-x0)*shape){const grow=((x1-x0)*shape-(y1-y0))/2;y0-=grow;y1+=grow;}
      if((y1-y0)>(x1-x0)*shape){const grow=((y1-y0)/shape-(x1-x0))/2;x0-=grow;x1+=grow;}
      const vw=x1-x0,vh=y1-y0,u=vw/640;   // u: about a pixel of the drawing
      const svg=svgNode('svg',{viewBox:`${x0} ${y0} ${vw} ${vh}`,class:'fw-desk-map',role:'group',
        'aria-label':'Display arrangement: drag a display to move it'});
      svg.dataset.fwTouchDrag='';
      append(svg,svgNode('rect',{x:x0,y:y0,width:vw,height:vh,rx:10*u,fill:'var(--fw-surface-raised)'}));
      const ghost=svgNode('rect',{fill:'none',stroke:'var(--fw-accent)','stroke-width':2*u,'stroke-dasharray':`${6*u} ${4*u}`,rx:5*u,visibility:'hidden'});
      ghost.dataset.fwDeskGhost='';
      const pointerAt=event=>{const r=svg.getBoundingClientRect(),w=r.right-r.left,h=r.bottom-r.top;
        return w>0&&h>0?[x0+(event.clientX-r.left)/w*vw,y0+(event.clientY-r.top)/h*vh]:null;};
      const shapes=new Map();
      for(const d of displays){
        const label=known(d)?.name||fallback(d),selected=d.id===desktopSelected;
        const g=svgNode('g',{class:'fw-desk-display'+(selected?' fw-on':''),tabindex:'0',role:'button',
          'aria-label':`${label}, ${d.pixels[0]} × ${d.pixels[1]}`+(d.primary?', primary':'')+(selected?', selected':'')});
        g.dataset.fwDeskDisplay=d.id;g.style.cursor=desktopUnlocked&&desktopLayout.displays.length>1?'grab':'pointer';
        const box=svgNode('rect',{x:d.x+2*u,y:d.y+2*u,width:d.width-4*u,height:d.height-4*u,rx:6*u,
          fill:d.kind==='virtual'?'var(--fw-accent-soft)':'var(--fw-control)',
          stroke:selected?'var(--fw-accent)':'var(--fw-border)','stroke-width':(selected?2.5:1.2)*u});
        const size=Math.min(15*u,d.height*0.16,d.width/Math.max(6,label.length*0.62));
        const text=(dy,value,attributes)=>{const t=svgNode('text',{x:d.x+d.width/2,y:d.y+d.height/2+dy,'text-anchor':'middle',
          'dominant-baseline':'central',fill:'var(--fw-text)',...attributes});t.textContent=value;return t;};
        append(g,box,text(-size*0.55,label,{'font-size':size,'font-weight':700}),
          text(size*0.75,`${d.pixels[0]} × ${d.pixels[1]}`+(d.kind==='physical'&&known(d)?' · '+d.name:''),{'font-size':size*0.72,fill:'var(--fw-inactive)'}));
        if(d.primary)g.appendChild(text(d.height/2-size*0.95,'Primary',{'font-size':size*0.66,fill:'var(--fw-accent)','font-weight':700}));
        const choose=()=>{desktopSelected=d.id;const id=known(d)?.id;
          if(id&&id!==screensSelected){screensSelected=id;window.frameworkShareMonitors?.(JSON.stringify({selected:id}));}render();};
        g.addEventListener('keydown',event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault?.();choose();}});
        g.addEventListener('pointerdown',event=>{
          const at=pointerAt(event);if(event.button!==0||!at||desktopDrag||desktopLayoutBusy)return;
          desktopDrag={id:event.pointerId,display:d.id,x:event.clientX,y:event.clientY,from:at,moved:false,g,choose};
          svg.setPointerCapture?.(event.pointerId);event.stopPropagation?.();
        });
        shapes.set(d.id,g);svg.appendChild(g);
      }
      svg.appendChild(ghost);
      svg.addEventListener('pointermove',event=>{
        const drag=desktopDrag;if(!drag||event.pointerId!==drag.id)return;
        if(!drag.moved){if(Math.hypot(event.clientX-drag.x,event.clientY-drag.y)<4||displays.length<2||!desktopUnlocked)return;drag.moved=true;holdRender();drag.g.style.cursor='grabbing';}
        const at=pointerAt(event);if(!at)return;
        const d=displays.find(e=>e.id===drag.display),r=svg.getBoundingClientRect(),perPx=vw/Math.max(1,r.right-r.left);
        const place=deskPlace(displays,d.id,d.x+at[0]-drag.from[0],d.y+at[1]-drag.from[1],14*perPx);
        drag.to=place.at;
        drag.g.setAttribute('transform',`translate(${place.free[0]-d.x} ${place.free[1]-d.y})`);
        const landed=place.at[0]===place.free[0]&&place.at[1]===place.free[1];
        for(const [key,value] of Object.entries({x:place.at[0]+u,y:place.at[1]+u,width:d.width-2*u,height:d.height-2*u}))ghost.setAttribute(key,String(value));
        ghost.setAttribute('visibility',landed?'hidden':'visible');
      });
      const finish=(event,cancel)=>{
        const drag=desktopDrag;if(!drag||(event.pointerId!=null&&event.pointerId!==drag.id))return;
        desktopDrag=null;svg.releasePointerCapture?.(drag.id);
        if(!drag.moved){if(!cancel)drag.choose();return;}
        const d=displays.find(e=>e.id===drag.display);desktopSelected=d.id;
        if(!cancel&&drag.to&&(drag.to[0]!==d.x||drag.to[1]!==d.y)){
          const undo=displays.map(e=>({id:e.id,x:e.x,y:e.y}));
          const next=displays.map(e=>({id:e.id,x:e.id===d.id?drag.to[0]:e.x,y:e.id===d.id?drag.to[1]:e.y}));
          renderPending=false;releaseRender();arrangeDesktop(next,undo);return;
        }
        renderPending=true;releaseRender();
      };
      svg.addEventListener('pointerup',event=>finish(event,false));
      svg.addEventListener('pointercancel',event=>finish(event,true));
      svg.addEventListener('lostpointercapture',event=>finish(event,true));
      block(svg);
      const chosen=displays.find(d=>d.id===desktopSelected);
      const line=chosen?[known(chosen)?.name||fallback(chosen),chosen.kind==='virtual'?'virtual':'',`${chosen.pixels[0]} × ${chosen.pixels[1]}`,
        chosen.primary?'primary':'',`at ${chosen.x}, ${chosen.y}`].filter(Boolean).join(' · '):'';
      const undo=desktopUndo&&action('Undo',()=>{const back=desktopUndo;arrangeDesktop(back,null);},'',desktopLayoutBusy);
      setting(line,undo,desktopLayoutBusy?'Arranging…':displays.length<2?'Add a virtual monitor to arrange it beside this one.':
        !desktopUnlocked?'Unlock to drag a display beside another.':'Drag a display beside another: the pointer crosses where they meet.',{cls:'fw-desk-info'});
    });
  }
  // The headset's Monitors setup (once in Settings → General): the Frame's side, and the paired PC's
  // capture service through the Frame. Turned off here, the module (and this page) goes from the rail;
  // Settings → Panel → Modules turns it on again.
  function renderFrameMonitorSetup() {
    if (!monitorService && !monitorServiceBusy) refreshMonitorService();
    group('Setup', () => {
      monitorsSwitch(screensEnabled(), monitorService, monitorServiceBusy, async enabled => {
        if (screensEnabled() !== enabled) await request('set_module_enabled', {module_id:'screens', enabled});
        if (typeof monitorService?.enabled === 'boolean' && monitorService.enabled !== enabled) await setMonitorService(enabled);
      }, refreshMonitorService);
    });
  }
  // A display mode as KDE names it (3440x1440@120), as people read it: 3440 × 1440 · 120 Hz.
  function modeText(label){
    const m=/^(\d+)\s*[x×]\s*(\d+)(?:\s*@\s*(\d+(?:\.\d+)?))?/.exec(String(label||''));
    return m?`${m[1]} × ${m[2]}`+(m[3]?` · ${Math.round(Number(m[3]))} Hz`:''):String(label||'');
  }
  // Monitors' list: one line for each monitor FrameWork shows, or makes when SteamVR next starts,
  // with its size, refresh and frame rate, a star for the primary and a trash can to remove it.
  // Choosing a line opens that monitor's settings under the list.
  function monitorRow({name,detail,selected=false,select=null,controls=[]}){
    const text=append(node('span',null,'fw-set-text'),node('span',name,'fw-set-label'));
    if(detail)text.appendChild(node('span',detail,'fw-set-hint'));
    let pick=text;
    if(select){pick=action(null,select,'fw-monitor-pick');pick.appendChild(text);
      pick.setAttribute('aria-pressed',String(selected));pick.setAttribute('aria-label',name+(detail?', '+detail:''));}
    const row=append(node('div',null,'fw-set fw-monitor-row'+(selected?' fw-on':'')),pick);
    const list=controls.filter(Boolean);
    if(list.length)row.appendChild(append(node('span',null,'fw-set-control'),...list));
    return content.appendChild(row);
  }
  // A remove button that asks for a second tap; `key` names what it removes.
  function removeButton(key,label,run,disabled=false){
    const armed=screensRemoveArmed===key;
    return trashButton(label,()=>{
      clearTimeout(screensRemoveTimer);
      if(armed){screensRemoveArmed=null;run();return;}
      screensRemoveArmed=key;screensRemoveTimer=setTimeout(()=>{screensRemoveArmed=null;renderSoon();},4000);render();
    },disabled,armed);
  }
  function renderScreens() {
    const live=screensStatus?.status||{},connected=!!live.connected,closed=!connected;
    if (screensStatus && !screensStatus.error && closed && (!desktopControls || screensEnabled())) {
      if (live.steamvr_running) {
        const startup = pcMonitors?.autostart;
        const hint = startup?.note && (startup.pending || startup.error) ? startup.note :
          startup?.enabled === false ? 'Quit SteamVR normally, then start it again: Monitors starts with it.' :
          'Restart SteamVR normally so it can launch the FrameWork Monitors helper.';
        statusBanner('warn', 'SteamVR is running on the PC · waiting for Monitors', hint);
      } else {
        statusBanner('off', 'SteamVR is closed', 'Changes here apply when SteamVR next starts.');
      }
    }
    if (desktopControls) {
      renderMonitorSetup();
      shareMonitors();
      if (!screensEnabled()) return;
    } else renderFrameMonitorSetup();
    if(!screensStatus){block(node('p','Reading PC monitors…','fw-muted'));return;}
    if(screensStatus.error){block(node('p',screensStatus.error,'fw-error'));return;}
    const conf=screensStatus.settings||{},features=live.features||{};
    const streaming=conf.enabled&&live.streaming!==false;
    const windows=live.platform==='windows';   // the helper's own system: Windows capture asks no approval
    const current=new Map((live.screens||[]).map(s=>[s.id,s]));
    // With SteamVR closed, the saved monitors: changed here, they take effect when it next starts
    // (screensctl.configure saves them), all but what needs the monitors in view. The PC's service
    // adds what the list shows then (screensctl.closed_workspace): the PC's own displays, the ones
    // left out, and the virtual monitors still to be made.
    const away=closed?screensStatus.closed||{}:{};
    const kindOf=s=>current.get(s.id)?.kind||(String(s.source_id||'').startsWith('managed-virtual:')?'virtual':'physical');
    const monitors=(conf.screens||[]).filter(s=>closed||current.has(s.id));
    const savedLinks=screensStatus.links||[];
    if(!monitors.some(s=>s.id===screensSelected))screensSelected=monitors[0]?.id||null;
    shareMonitors();
    const name=id=>{
      const saved=monitors.find(s=>s.id===id),kind=saved&&kindOf(saved),same=monitors.filter(s=>kindOf(s)===kind);
      return saved?(kind==='virtual'?'Virtual Monitor ':'Monitor ')+(same.findIndex(s=>s.id===id)+1):'Unavailable monitor';
    };
    const sharingStopped=String(live.error||'').includes('permission revoked');
    if(connected || live.error)statusBanner(connected&&streaming&&!live.error?'good':'off',live.error?'Sharing stopped':!streaming?'Desktop sharing stopped':
      monitors.length+' '+(monitors.length===1?'monitor':'monitors'),
      sharingStopped?(windows?'Restart SteamVR on your PC to share your monitors again.':'Restart SteamVR on your PC, then approve screen sharing and mouse control.'):
        live.error||(!streaming?'Capture and monitor uploads are paused. Resume to return to your workspace.':''));
    const saved=monitors.find(s=>s.id===screensSelected),item=current.get(screensSelected)||{};
    const pending=(live.virtual_sessions||[]).some(s=>['starting','selecting-virtual-monitor','creating-virtual-monitor'].includes(s.phase));
    const savedVirtual=monitors.filter(s=>kindOf(s)==='virtual').length;
    const waiting=closed?Math.max(0,away.virtual_waiting??((conf.virtual_count||0)-savedVirtual)):0;   // made when SteamVR starts
    const virtuals=savedVirtual+waiting;
    const displays=away.displays||[],removedSources=away.removed||[];
    const primaryId=conf.primary_screen||monitors[0]?.id;
    const canRemove=closed||features.monitor_remove,canPrimary=closed||features.monitor_budget;
    const rate=s=>s.fps?s.fps+' FPS in VR':'Auto, '+(conf.fps||30)+' FPS in VR';
    // A saved monitor's size (and a display's refresh): as the helper shows it, or with SteamVR
    // closed, the size its virtual monitor is made at or the PC's display mode.
    const displayOf=s=>displays.find(d=>d.source&&d.source===s.source_id);
    const sizeOf=s=>{
      if(connected){const live=current.get(s.id)||{};
        return modeText(live.resolution_modes?.find(m=>m.id===live.resolution_current)?.label)||(live.width?`${live.width} × ${live.height}`:'');}
      if(kindOf(s)==='virtual'){const size=away.virtual_sizes?.[s.id]||[1920,1080];return `${size[0]} × ${size[1]}`;}
      const d=displayOf(s);
      return d?modeText(d.modes.find(m=>m.id===d.mode)?.label)||`${d.pixels[0]} × ${d.pixels[1]}`:'';
    };
    group('All Monitors',()=>{
      for(const s of monitors){
        const label=name(s.id),physical=kindOf(s)!=='virtual',d=physical&&displayOf(s);
        const detail=[sizeOf(s),rate(s),d?d.name:'',
          closed&&physical&&s.source_id&&displays.length&&!d&&!windows?'not connected':'',(connected?current.get(s.id)?.visible:s.visible)===false?'hidden':''].filter(Boolean).join(' · ');
        monitorRow({name:label,detail,selected:s.id===screensSelected,
          select:()=>{if(screensSelected!==s.id){screensSelected=s.id;screensResolutionOpen=false;render();}},
          controls:[canPrimary&&primaryStar(s.id===primaryId,label,'monitor',()=>screenAction('primary',{screen:s.id}),screensBusy),
            canRemove&&removeButton(s.id,'Remove '+label,()=>screenAction('remove',{screen:s.id,value:true}),screensBusy)]});
      }
      // Virtual monitors asked for while SteamVR was closed: made when it starts.
      for(let n=0;n<waiting;n++)monitorRow({name:'Virtual Monitor '+(savedVirtual+n+1),detail:'1920 × 1080 · Auto, '+(conf.fps||30)+' FPS in VR · made when SteamVR starts',
        controls:[removeButton('waiting-'+n,'Remove the new virtual monitor',()=>screenAction('virtual_cancel'),screensBusy)]});
      // The PC's displays FrameWork does not show yet, or that were removed (SteamVR closed).
      // Windows names its capture sources by device, so there only a first start's displays show.
      const shown=new Set(monitors.map(s=>s.source_id).filter(Boolean));
      const others=displays.filter(d=>d.source?!shown.has(d.source):windows&&!monitors.some(s=>kindOf(s)!=='virtual'));
      for(const d of others){
        const removed=!!d.source&&removedSources.includes(d.source);
        const note=removed?'Removed':!d.source?'Shown in VR when SteamVR starts':away.selection_pending?'Choose it in the sharing dialog when SteamVR starts':'Not shown in VR: use Choose Monitors';
        monitorRow({name:d.name,detail:[modeText(d.modes?.find(m=>m.id===d.mode)?.label)||`${d.pixels[0]} × ${d.pixels[1]}`,note].join(' · '),
          controls:[removed?action('Restore',()=>screenAction('restore',{value:d.source}),'fw-compact-action',screensBusy):
            d.source&&primaryStar(false,d.name,'monitor',()=>screenAction('primary',{value:d.source}),screensBusy)]});
      }
      const add = iconAction('add','Add Virtual Monitor',()=>screenAction('virtual_add'));
      add.disabled = screensBusy||pending||connected&&(!features.multiple_virtual||!streaming)||
        virtuals>=8||virtuals+monitors.filter(s=>kindOf(s)!=='virtual').length>=8;
      const choose = action(windows?'Restore Removed Monitors':'Choose Monitors…',()=>screenAction('select'),'',screensBusy);
      if(!monitors.length&&!waiting&&!others.length)setting('No Monitors Yet.',[add,choose]);
      else actions(node('span',null,'fw-spacer'),add,choose);
      if(windows&&live.selection_pending)block(node('p','Removed monitors return next time SteamVR starts.','fw-muted'));
    },'',false);
    if(pending)statusBanner('warn',windows?'Adding the new monitor':'Approve the new monitor',
      windows?'Windows is adding a virtual monitor to your desktop.':'Confirm the sharing dialog on your PC.');
    for(const session of live.virtual_sessions||[])if(session.error)block(node('p',session.error,'fw-error'));
    const linkedNow=item.linked_left||item.linked_right||item.linked_above||item.linked_below;
    const linked=!!(connected?linkedNow:saved&&savedLinks.some(edge=>edge.includes(saved.id)));
    if(saved)group(name(saved.id),()=>{
      switchSetting('Visible',!!saved.visible,on=>screenAction(on?'show':'hide',{screen:saved.id}),{disabled:screensBusy});
      if(features.workspace_visibility||closed){
        switchSetting('Keep Visible in Games',saved.pinned??conf.pinned??true,
          pinned=>screenAction('set',{screen:saved.id,settings:{pinned}}),
          {disabled:screensBusy,hint:'Keep this monitor floating when the Steam Dashboard closes.'});
        // Passthrough with monitors: Opaque Pass-Through (it shows streamed content), and SteamVR's
        // camera at the room's edge off: it is drawn over anything past the play area's edge, so a
        // monitor placed there vanished. Read from SteamVR, so the switch shows what is set.
        const room=appearance?.values;
        if(!appearance)refreshAppearance();
        const inPassthrough=!!room && room.passthrough_style===4 && room.passthrough_room_edge===false;
        switchSetting('Monitors in Passthrough',inPassthrough,async on=>{
          const reply=await call('set_appearance',{changes:on?{passthrough_style:4,passthrough_room_edge:false}:{passthrough_room_edge:true}});
          if(!reply.ok){setError(reply.error||'SteamVR refused the setting');refreshAppearance();return;}
          appearance=reply.value;
          if(on)await screenAction('set',{screen:saved.id,settings:{pinned:true}});
          else render();
        },{disabled:screensBusy||!room,hint:room?'Monitors stay in view past the play area’s edge. Turn passthrough on as usual.':
          appearance?'SteamVR settings are unavailable.':'Reading SteamVR settings…'});
      }
      if(item.input_error)block(node('p',item.input_error,'fw-error'));
      // Sizes: while SteamVR runs, the monitor's own; closed, a virtual monitor's size for when it is
      // made, or (KDE) the PC display's own modes.
      const display=closed&&kindOf(saved)!=='virtual'&&displayOf(saved);
      const modes=connected?(features.resolution?item.resolution_modes||[]:[]):kindOf(saved)==='virtual'?away.virtual_modes||[]:display?display.modes:[];
      const chosen=connected?item.resolution_current:kindOf(saved)==='virtual'?(away.virtual_sizes?.[saved.id]||[1920,1080]).join('x'):display?.mode;
      // A virtual monitor stands either way: its sizes for the way it stands now, and the other way
      // round (the same size turned, else the nearest the driver offers) where any are offered.
      const tall=mode=>Array.isArray(mode?.size)&&mode.size[1]>mode.size[0];
      const current=modes.find(mode=>mode.id===chosen);
      if(kindOf(saved)==='virtual'&&current&&modes.some(mode=>tall(mode)!==tall(current))){
        const turn=portrait=>{if(portrait===tall(current))return;
          const [w,h]=current.size,same=modes.find(mode=>mode.size[0]===h&&mode.size[1]===w);
          const other=same||modes.filter(mode=>tall(mode)===portrait).sort((a,b)=>Math.abs(a.size[0]*a.size[1]-w*h)-Math.abs(b.size[0]*b.size[1]-w*h))[0];
          if(other)screenAction('resolution',{screen:saved.id,value:other.id});};
        setting('Orientation',segmented('Monitor orientation',[[false,'Landscape'],[true,'Portrait']],tall(current),turn,screensBusy),'',{stack:true});
      }
      const shownModes=kindOf(saved)==='virtual'&&current?modes.filter(mode=>tall(mode)===tall(current)):modes;
      if(shownModes.length)dropdownSetting('Resolution','Screen resolution',
        modeText(modes.find(mode=>mode.id===chosen)?.label)||sizeOf(saved)||'—',screensResolutionOpen,
        ()=>{screensResolutionOpen=!screensResolutionOpen;render();},options=>{
          for(const mode of shownModes){const button=action(modeText(mode.label),()=>{screensResolutionOpen=false;screenAction('resolution',{screen:saved.id,value:mode.id});},mode.id===chosen?'fw-on':'',screensBusy);
            button.setAttribute('role','option');button.setAttribute('aria-selected',String(mode.id===chosen));options.appendChild(button);}
        });
      else if(closed)setting('Resolution',node('span','While SteamVR runs','fw-set-value'),'This display’s own sizes show once SteamVR finds it.');
      if(features.per_monitor_fps||closed) {
        // Stacked: nine choices across the card, and the live rates as one line under the label.
        const options=[[0,'Auto','Default ('+(conf.fps||30)+' FPS)'],[15,'15'],[30,'30'],[45,'45'],[60,'60'],[72,'72'],[90,'90'],[120,'120'],[144,'144']];
        const selected=Number(saved.fps||0);
        const rates=[`Cap ${item.fps_cap||Math.min(selected||conf.fps||30,live.headset_refresh_cap||144)} FPS`,
          item.source_fps?`source ${item.source_fps}`:'',
          typeof item.observed_upload_fps==='number'?`sending ${item.observed_upload_fps.toFixed(1)}`:''].filter(Boolean).join(' · ');
        const note=closed?'Applies when SteamVR starts.':rates+'. The headset and Steam streaming can lower it.';
        setting('Frame Rate',segmented('Monitor frame rate',options,selected,
          fps=>screenAction('set',{screen:saved.id,settings:{fps}}),screensBusy,true),
          note,{stack:true});
      }
      // Settings acknowledge the user's choice before the helper's next poll.
      // An older live sample must not immediately flip the switch back.
      const locked=!conf.arrange||!!saved.locked;
      // Size and shape, as the handles in VR set them.
      // Narrowest a monitor goes: what the running helper allows (older ones, 30 cm).
      const narrowest=connected?Number(features.min_width||0.3):0.15;
      setting('Size',slideControl('Monitor width',narrowest,8,0.05,Number(saved.width||2),v=>v.toFixed(2)+' m wide',
        value=>screenAction('set',{screen:saved.id,settings:{width:value}}),screensBusy),linked?'Linked monitors scale together.':'',{stack:true});
      setting('Curvature',slideControl('Monitor curvature',0,35,1,Math.round((saved.curvature||0)*100),v=>v+'%',
        value=>screenAction('set',{screen:saved.id,settings:{curvature:value/100}}),screensBusy||connected&&!features.curvature),'',{stack:true});
      const mount=saved.mount||'';
      if(!mount)setting('Tilt',slideControl('Monitor tilt',-90,90,1,Number(saved.pitch||0),v=>Math.round(v)+'°',
        pitch=>screenAction('set',{screen:saved.id,settings:{pitch}}),screensBusy||connected&&!features.orientation),'',{stack:true});
      setting('Opacity',slideControl('Monitor opacity',10,100,5,Math.round(Number(saved.opacity??1)*100),v=>v+'%',
        value=>screenAction('set',{screen:saved.id,settings:{opacity:value/100}}),screensBusy),'',{stack:true});
      // Seen only from in front: within this angle of straight ahead (as the Bracer's button is).
      if(features.view_angle||closed)setting('Viewing Angle',slideControl('Monitor viewing angle',10,90,5,Number(saved.view_angle??90),
        v=>v>=90?'Anywhere in front':'Within '+Math.round(v)+'°',view_angle=>screenAction('set',{screen:saved.id,settings:{view_angle}}),
        screensBusy),'Hidden from behind, and when you look at it from further to the side.',{stack:true});
      // Its lock: in the button row, or just inside a corner (locked, the lock is all that shows).
      if(features.lock_place||closed)setting('Lock Position',segmented('Monitor lock position',
        [['row','Button Row'],['top-left','Top Left'],['top-right','Top Right'],['bottom-left','Bottom Left'],['bottom-right','Bottom Right']],
        saved.lock_place||'row',lock_place=>screenAction('set',{screen:saved.id,settings:{lock_place}}),screensBusy,true),
        linked?'Linked monitors share it.':'',{stack:true});
      // Docked: carried on the Visor (it moves with your head) or a Bracer's hand (with that arm),
      // rather than standing in the room. In VR, while it's held, outlines on the Bracers show where
      // it can dock: let go on one. Undock beside its lock puts it back where it last stood in the room.
      if(features.mounting||closed){
        setting('Dock',segmented('Dock this monitor',[['','None'],['visor','Visor'],['left','Left Bracer'],['right','Right Bracer']],mount,
          value=>screenAction('set',{screen:saved.id,settings:{mount:value}}),screensBusy||linked&&!mount,true),
          linked?'Unlink it to dock it.':mount==='visor'?'Moves with your head.':mount?'Moves with that arm.':'',{stack:true});
        if(mount&&saved.mount_at){
          const at={x:0,y:0,z:0,yaw:0,pitch:0,roll:0,...saved.mount_at};
          const cmText=v=>Math.round(v*100)+' cm',deg=v=>Math.round(v)+'°';
          const place=(key,next,low,high)=>screenAction('set',{screen:saved.id,
            settings:{mount_at:{...at,[key]:Math.round(Math.max(low,Math.min(high,next))*1000)/1000}}});
          // Distance is how far out in front (the device looks along its −Z).
          for(const [label,key,step,low,high,shown,sign] of [['Across','x',.02,-3,3,cmText,1],['Up','y',.02,-3,3,cmText,1],
            ['Distance','z',.02,-3,3,cmText,-1],['Turn','yaw',5,-180,180,deg,1],['Tilt','pitch',5,-90,90,deg,1],['Roll','roll',5,-180,180,deg,1]])
            setting(label,stepControl(label,shown(at[key]*sign),()=>place(key,at[key]-step*sign,low,high),()=>place(key,at[key]+step*sign,low,high),
              {canLess:sign>0?at[key]>low+1e-6:at[key]<high-1e-6,canMore:sign>0?at[key]<high-1e-6:at[key]>low+1e-6,
               lessLabel:'less',moreLabel:'more'}));
        }else if(mount)block(node('p','It takes its place there when SteamVR next shows it.','fw-muted'));
      }
      if(features.monitor_linking||closed){
        setting('Link',action(linked?'Unlink Monitor':'Link Nearby Edges',()=>screenAction(linked?'unlink':'link',{screen:saved.id}),'',
          screensBusy||!linked&&(closed||!item.link_candidate)),
          linked?'Linked monitors move, scale and bend together.':closed?'Link monitors while SteamVR runs: their edges must meet.':
            item.link_candidate?'Joins this monitor to the one whose edge it touches.':'Move a monitor’s edge against another’s in VR to link them.');
      }
      if(connected){
        switchSetting('Lock placement',!!locked,on=>screenAction('lock',{screen:saved.id,value:on}),
          {disabled:screensBusy,hint:locked?'Unlock to move, resize or bend it in VR.':'Grab the top to move, a corner to resize, or a side to bend.'});
        if(!locked)block(node('p','Trigger + the grip in the button row below: move. Hold Grip to rotate or tilt. Stick: push/pull; Grip + stick sideways: turn. The eye hides '+(linkedNow?'this linked group.':'this monitor.')+' Click × twice to remove a monitor.','fw-muted'));
        block(node('p','Resize with the corner; nearby monitors snap to matching height. Pull past the snap to keep resizing. Pull a side grip toward you to bend, push to flatten.','fw-muted'));
      }
      if(connected && features.vertical_linking && item.vertical_linked)setting('Vertical bend',slideControl('Linked row inward bend',0,60,1,Number(item.vertical_bend||0),v=>Math.round(v)+'°',
        value=>screenAction('vertical_curve',{screen:saved.id,value}),screensBusy||locked),'Brings the outer top and bottom edges inward around the center of the stack.',{stack:true});
      if(item.error)block(node('p',item.error,'fw-error'));
      if(connected)block(node('p',live.input?.desktop_control?'Trigger to click · joystick to scroll.':windows?'Desktop control starts with the monitor’s capture.':
        'Approve pointer access in the PC sharing dialog to control desktop windows.','fw-muted'));
    });
    group('Workspace',()=>{
      switchSetting('Show all monitors',conf.visible!==false,on=>screenAction(on?'show':'hide'),{disabled:screensBusy||!conf.enabled});
      if(canPrimary&&monitors.length>1){
        setting('Secondary Limit',segmented('Secondary monitor FPS limit',[[15,'15'],[30,'30'],[60,'60'],...(!connected||features.secondary_fps_max>=144?[[90,'90'],[120,'120']]:[])],conf.secondary_fps||30,
          secondary_fps=>screenAction('budget',{settings:{secondary_fps}}),screensBusy),'The primary monitor (the star) gets the first share of the capture budget; the others are capped here.');
        const budget=live.rate_budget||{},transport=budget.transport||{};
        if(connected)block(node('p',`${budget.pixel_budget_mpps||1600} MP/s shared capture budget. Secondary cap: ${budget.secondary_fps_cap||conf.secondary_fps||30} FPS. `+
          (transport.measured?`Measured stream capacity: ${transport.measured_mbps} Mbit/s; safe ceiling: ${budget.stream_limit_mbps||transport.usable_mbps} Mbit/s. `:transport.note||'Awaiting measured connection capacity. ')+
          'Multi-Link does not automatically multiply this budget.','fw-muted'));
      }
      if(connected)actions(action(streaming?'Stop Desktop Sharing':'Resume Desktop Sharing',()=>screenAction(streaming?'pause':'resume'),streaming?'':'fw-on',screensBusy||!features.stream_pause),
        // Monitors keep their place in the playspace; after a new playspace or a reset they come
        // into view on their own, and this brings them there on demand.
        action('Bring In Front of Me',()=>screenAction('center_view'),'',screensBusy||!features.center_view||!monitors.length),
        action('Lock All',()=>screenAction('lock',{value:true}),'',screensBusy));
    });
  }
  // ── ui/13-controls-tweaks.js ──
  // Controls (aux button, knocks, taps, the actions they run), and Settings' SteamVR and PC Desktop
  // parts that were once the Tweaks module.
  async function refreshControls() {
    if (controlsLoading || !visible || (!['controls','capture'].includes(page) && !keyboardShown())) return;
    controlsLoading = true;
    const reply = await call('controls_status');
    controlsLoading = false;
    if (!visible || (!['controls','capture'].includes(page) && !keyboardShown())) return;
    controlsStatus = reply.ok ? reply.value : {error:reply.error || 'Controls unavailable'};
    if (replyChanged('controls', controlsStatus)) renderSoon();
  }
  async function controlsRequest(act, arg = {}) {
    const reply = await call(act, arg, 15000);
    if (!reply.ok) { setError(reply.error || 'Controls action failed'); return null; }
    error = ''; controlsStatus = reply.value; render();
    return reply.value;
  }
  function controlsChange(path, value) { return controlsRequest('set_controls', {changes:[[path, value]]}); }
  function controlsActionPicker(conf, live, section, slot, label) {
    const current = conf[section].actions[slot], key = section + ':' + slot, open = controlsOpen === key;
    const held = section === 'aux' && slot === 'long_press';
    const items = (live.catalog || []).filter(item => (!item.hold || held) && (!item.aux || section === 'aux'));
    const name = items.find(item => item.id === current)?.label || current.replace(/^command:/, '');
    dropdownSetting(label, label + ': choose what it does', name, open, () => { controlsOpen = open ? '' : key; render(); },
      options => {
        let heading = '';
        for (const item of items) {
          if (item.group !== heading) { heading = item.group; options.appendChild(node('div', heading, 'fw-section')); }
          const choice = action(item.label + (item.id === current ? ' · current' : ''), async () => {
            controlsOpen = '';
            if (item.id === current) render(); else await controlsChange([section, 'actions', slot], item.id);
          });
          choice.setAttribute('role', 'option'); choice.setAttribute('aria-selected', String(item.id === current));
          options.appendChild(choice);
        }
      });
    if (open && current !== 'none' && current !== 'passthrough_peek') actions(action('Try it now', async () => {
      const result = await controlsRequest('controls_run', {action:current});
      if (result) { controlsNotice = `${name}: ${result.result}`; render(); }
    }));
  }
  function controlsHeadPointerHint() {
    return controlsStatus?.status?.aux?.head_pointer
      ? "No controllers: the aux button is SteamVR's head pointer for now." : '';
  }
  function renderControls() {
    const status = controlsStatus;
    if (!status?.settings) {
      block(node('p', status?.error || 'Reading Controls…', status?.error ? 'fw-error' : 'fw-muted')); return;
    }
    const conf = status.settings, live = status.status || {}, replaced = status.replaced || {};
    const auxApp = replaced.aux_shortcuts || {}, knockApp = replaced.knockthru || {};
    const others = [auxApp.running || auxApp.enabled ? 'Frame Aux Shortcuts' : '',
      knockApp.running || knockApp.registered ? 'KnockThru' : ''].filter(Boolean);
    const auxLive = live.aux || {};
    if (status.offline) statusBanner('off', 'Frame disconnected');
    else if (!live.available) statusBanner('off', 'Controls is not built on this Frame',
      'Reinstall FrameWork on the Frame: it builds Controls with the native panel.');
    else if (!live.running) statusBanner('off', 'Waiting for SteamVR', 'Controls starts with SteamVR.');
    else if (auxLive.conflict) statusBanner('warn', 'Frame Aux Shortcuts has the aux button',
      'Controls leaves the button alone while that app runs.');
    else if (auxLive.available === false && conf.aux.enabled) statusBanner('warn', 'The aux button is unavailable', auxLive.problem || '');
    else {
      const detail = live.scene_blocked ? `Knocks and taps are ignored in ${live.scene.name || 'this game'}.` : '';
      if (!desktopControls) statusBanner('good', 'Controls is on', detail);
      else if (detail) block(node('p', detail, 'fw-muted'));
    }
    if (controlsNotice) content.appendChild(node('p', controlsNotice, 'fw-muted'));
    if (others.length) group('Replace the other apps', () => {
      setting(`${others.join(' and ')} ${others.length > 1 ? 'are' : 'is'} still running`, null,
        'Take over copies what they are set to do into Controls, then stops them and keeps them from starting. ' +
        'Nothing is deleted.');
      const armed = controlsConfirm === 'takeover';
      actions(action(armed ? 'Tap again to take over' : 'Take over', async () => {
        if (!armed) { controlsConfirm = 'takeover'; render(); setTimeout(() => { controlsConfirm = ''; render(); }, 5000); return; }
        controlsConfirm = '';
        const result = await controlsRequest('controls_takeover', {confirm:true});
        if (result) { controlsNotice = `Settings taken from ${result.imported.join(' and ') || 'neither app'}. ` +
          (result.done.join('. ') || 'Nothing needed stopping.'); render(); }
      }, armed ? 'fw-danger' : ''));
    });
    const tab = controlsTabs();
    if (tab === 'aux') {
      group('Aux button', () => {
        switchSetting('Use the aux button', conf.aux.enabled, on => controlsChange(['aux', 'enabled'], on),
          {hint:'Off: Steam Defaults'});
        if (conf.aux.enabled) for (const [slot, label] of CONTROL_SLOTS.aux) controlsActionPicker(conf, live, 'aux', slot, label);
      });
      if (conf.aux.enabled) group('Timing', () => {
        setting('Hold for', stepControl('Hold time', `${(conf.aux.long_press_ms / 1000).toFixed(1)} s`,
          () => controlsChange(['aux', 'long_press_ms'], conf.aux.long_press_ms - 100),
          () => controlsChange(['aux', 'long_press_ms'], conf.aux.long_press_ms + 100),
          {canLess:conf.aux.long_press_ms > 300, canMore:conf.aux.long_press_ms < 3000}), 'How long a press counts as a hold.');
        setting('Between presses', stepControl('Press gap', `${conf.aux.gap_ms} ms`,
          () => controlsChange(['aux', 'gap_ms'], conf.aux.gap_ms - 50),
          () => controlsChange(['aux', 'gap_ms'], conf.aux.gap_ms + 50),
          {canLess:conf.aux.gap_ms > 150, canMore:conf.aux.gap_ms < 1000}),
          'How long to wait for another press. Longer is easier; shorter acts sooner.');
        switchSetting("SteamVR's select without controllers", conf.aux.head_pointer_original,
          on => controlsChange(['aux', 'head_pointer_original'], on),
          {hint:'With no controllers on, the button selects for the head pointer instead.'});
      });
    } else if (tab === 'knocks') renderControlsKnocks(conf, live);
    else renderControlsMore(conf, live, auxApp, knockApp);
    const events = live.events || [];
    if (events.length) group('Recent', () => {
      for (const item of events.slice(0, 6)) {
        const row = node('div', null, 'fw-event fw-event-' + (item.ok ? 'good' : 'bad'));
        append(row, node('span', new Date(item.at * 1000).toLocaleTimeString(), 'fw-event-time'),
          node('span', item.text + (item.detail ? ` · ${item.detail}` : ''), 'fw-event-text'));
        content.appendChild(row);
      }
    });
  }
  function controlsTabs() {
    return subnav('controls', 'Controls sections', [['aux', 'Aux button'], ['knocks', 'Knocks'], ['more', 'Preferences']]);
  }
  function renderControlsKnocks(conf, live) {
    const calibrating = live.calibration;
    group('Knocks', () => {
      switchSetting('Knocks', conf.knocks.enabled, on => controlsChange(['knocks', 'enabled'], on),
        {hint:'Knock a controller on something, twice or three times.'});
      if (!conf.knocks.enabled) return;
      // The helper's own check, when knocks can't hear a controller (framework_input checkKnockSense).
      const deaf = {no_controllers:'No controllers are connected.', no_roles:'SteamVR hasn’t given the controllers a hand yet.',
        no_poses:'SteamVR isn’t sending the controllers’ positions, so knocks can’t be heard.',
        no_right:'SteamVR isn’t sending the right controller’s position.', no_left:'SteamVR isn’t sending the left controller’s position.'}[live.knock_sense];
      if (deaf) content.appendChild(node('p', deaf, 'fw-error'));
      switchGrid(KNOCK_KINDS.map(([kind, label]) => [label, conf.knocks.kinds[kind],
        on => controlsChange(['knocks', 'kinds', kind], on), {aria:`Listen for knocks ${label.toLowerCase()}`}]));
      for (const [slot, label] of CONTROL_SLOTS.knocks) controlsActionPicker(conf, live, 'knocks', slot, label);
      if (live.scene?.key) switchSetting(`Ignore knocks in ${live.scene.name || 'this game'}`, live.scene_blocked,
        blocked => controlsRequest('controls_block_game', {blocked}), {hint:'For games where you hit things.'});
      const games = conf.knocks.blocked_apps.length;
      if (games) setting('Games without knocks', null, `${games} game${games > 1 ? 's' : ''}. Open one to change it.`);
    });
    if (conf.knocks.enabled) group('Calibration', () => renderCalibration(conf, live));
    group('Headset taps', () => {
      switchSetting('Headset taps', conf.taps.enabled, on => controlsChange(['taps', 'enabled'], on),
        {hint:'Tap the side of the headset with a finger. A sharp head turn can look like one, so it starts off.'});
      if (conf.taps.enabled) for (const [slot, label] of CONTROL_SLOTS.taps) controlsActionPicker(conf, live, 'taps', slot, label);
    });
  }
  const KNOCK_HOW = {
    together:'Hold both controllers, then tap them together once.',
    surface:'Hold a controller still just above a desk, a wall or your leg, then knock it down once.',
    headset:'Knock a controller once, lightly, against the side of the headset.'};
  const kindLabel = kind => (KNOCK_KINDS.find(([id]) => id === kind)?.[1] || kind).toLowerCase();
  // What each verdict means, and what to change. [good, text].
  function heardText(cal) {
    const last = cal.last || {};
    switch (last.heard) {
      case 'counted': return [true, `Counted (strength ${Math.round(last.peak)}, ${Math.round(last.need)} needed).`];
      case 'countdown': return [false, 'Too early: wait until it says Knock now.'];
      case 'no pause': return [false, 'Not counted: pause for a moment before each knock, then knock once.'];
      case 'moving': return [false, 'Not counted: the controller was moving. Hold it still first, then knock.'];
      case 'too gentle': return [false, 'Not counted: the swing was too small. Start a few centimetres away.'];
      case 'too soon': return [false, 'Not counted: too quick. Wait for the buzz, about a second, between knocks.'];
      case 'other kind': return [false, `Not counted: that felt like a knock ${kindLabel(last.kind)}. ${KNOCK_HOW[cal.kind]}`];
      case 'too light': return [false, `Not counted: too light (strength ${Math.round(last.peak)}, ` +
        `${Math.round(last.need)} needed). Knock a little harder.`];
      default: return [true, KNOCK_HOW[cal.kind]];
    }
  }
  function calibrationMeter(last) {
    // Half way is the strength needed; the bar is the last knock's.
    const meter = node('div', null, 'fw-cal-meter');
    meter.setAttribute('role', 'img');
    meter.setAttribute('aria-label', `Last knock strength ${Math.round(last.peak)}, ${Math.round(last.need)} needed`);
    const bar = node('span', null, 'fw-cal-bar' + (last.peak >= last.need ? ' fw-on' : ''));
    bar.style.width = Math.min(100, Math.round(50 * last.peak / Math.max(1, last.need))) + '%';
    return append(meter, bar, node('span', null, 'fw-cal-need'));
  }
  function renderCalibration(conf, live) {
    const cal = live.calibration;
    if (!cal) {
      block(node('p', 'Calibrating teaches Controls how you knock. It takes about a minute: ten single knocks, ' +
        'then a double knock to check. Each knock buzzes once if it counted and twice if it did not.', 'fw-muted'));
      for (const [kind, label] of KNOCK_KINDS) {
        const saved = conf.knocks.calibration[kind];
        setting(label, action('Calibrate', () => controlsRequest('controls_calibrate', {kind}), '', !live.running,
          'tab'), saved ? `Calibrated to you (strength ${Math.round(saved.peak)})` : 'Standard settings');
      }
      if (!live.running) block(node('p', 'Calibration needs SteamVR running.', 'fw-muted'));
      return;
    }
    const label = KNOCK_KINDS.find(([kind]) => kind === cal.kind)?.[1] || cal.kind;
    setting(`Calibrating: ${label}`, null, KNOCK_HOW[cal.kind]);
    const now = (text, good = true) => block(node('p', text, 'fw-cal-now' + (good ? '' : ' fw-cal-warn')));
    const dots = () => {
      const row = node('div', null, 'fw-cal-dots');
      row.setAttribute('role', 'img'); row.setAttribute('aria-label', `${cal.count} of ${cal.wanted} knocks counted`);
      for (let i = 0; i < cal.wanted; i++) row.appendChild(node('span', null, 'fw-cal-dot' + (i < cal.count ? ' fw-on' : '')));
      block(row);
    };
    const buttons = [];
    if (cal.state === 'recording') {
      if (cal.ready_in > 0) now(`Get ready… ${Math.ceil(cal.ready_in)}`);
      else now(`Knock now: ${cal.count} of ${cal.wanted}`);
      dots();
      if (cal.last) {
        const [good, text] = heardText(cal);
        block(node('p', text, good ? 'fw-cal-good' : 'fw-cal-warn'));
        if (cal.last.peak > 0 && cal.last.heard !== 'countdown') block(calibrationMeter(cal.last));
      } else block(node('p', 'Knock once, wait for the buzz, then knock again.', 'fw-muted'));
      block(node('p', `${cal.time_left} s left`, 'fw-muted'));
    } else if (cal.state === 'expired') {
      now(`Time ran out after ${cal.count} of ${cal.wanted} knocks.`, false);
      block(node('p', 'Nothing was changed. Start again when you are ready.', 'fw-muted'));
      buttons.push(action('Start again', () => controlsRequest('controls_calibrate', {kind:cal.kind})));
    } else if (cal.state === 'checking') {
      now('Ten knocks recorded. Now knock twice, the way you normally will.');
      dots();
      const check = cal.check || {};
      const text = check.state === 'other_kind' ? [false, `That was a knock ${kindLabel(check.heard_kind)}. ${KNOCK_HOW[cal.kind]} Twice.`] :
        check.state === 'wrong_count' ? [false, `Heard ${check.heard_count} knocks: knock exactly twice.`] :
        check.state === 'nothing' ? [false, 'Nothing heard in 30 seconds. Check again and knock a little harder, or record again.'] :
        [true, `Listening… ${cal.time_left} s`];
      block(node('p', text[1], text[0] ? 'fw-muted' : 'fw-cal-warn'));
      if (check.state === 'nothing') buttons.push(action('Check again', () => controlsRequest('controls_trial')));
      buttons.push(action('Record again', () => controlsRequest('controls_calibrate', {kind:cal.kind})));
    } else if (cal.state === 'saved') {
      now(`Saved. Knocks ${kindLabel(cal.kind)} now use your calibration.`);
      buttons.push(action('Undo', () => controlsRequest('controls_calibration_undo')));
      buttons.push(action('Done', () => controlsRequest('controls_calibration_cancel')));
    }
    if (cal.state !== 'saved') buttons.push(action('Cancel', () => controlsRequest('controls_calibration_cancel')));
    actions(...buttons);
  }
  function renderControlsMore(conf, live, auxApp, knockApp) {
    group('Feedback', () => switchGrid([
      ['Buzz', conf.feedback.haptics, on => controlsChange(['feedback', 'haptics'], on), {aria:'Buzz the controllers'}],
      ['Sounds', conf.feedback.sounds, on => controlsChange(['feedback', 'sounds'], on), {aria:'Play a sound'}]]));
    group('Brightness Steps', () => {
      const levels=conf.brightness_levels;
      setting('Number of Steps',segmented('Number of brightness steps',[[2,'2'],[3,'3'],[4,'4']],levels.length,count=>{
        const next=levels.slice(0,count);while(next.length<count)next.push(Math.max(40,next.at(-1)-20));
        controlsChange(['brightness_levels'],next);
      }),'A brightness action cycles through these values in order.');
      levels.forEach((value,index)=>{
        const set=next=>controlsChange(['brightness_levels'],levels.map((v,i)=>i===index?next:v));
        setting('Step '+(index+1),stepControl('Brightness step '+(index+1),value+'%',()=>set(value-5),()=>set(value+5),
          {canLess:value>40,canMore:value<125}),index===0?'The first brightness level in the cycle.':'');
      });
      actions(node('span', null, 'fw-spacer'), action('Restore Defaults',()=>controlsChange(['brightness_levels'],[100,60,40])));
    });
    group('Commands', () => {
      for (const command of conf.commands) setting(command.name, trashButton('Remove ' + command.name, () =>
        controlsChange(['commands'], conf.commands.filter(item => item.id !== command.id))), command.argv.join(' '));
      content.appendChild(node('p', 'Programs in ~/.config/framework/commands on the Frame appear as actions too.', 'fw-muted'));
    });
    group('Motion recording', () => {
      const rec = live.recording;
      setting('Record 20 seconds', action(rec?.state === 'recording' ? 'Recording…' : 'Record',
        () => controlsRequest('controls_record'), '', !live.running || rec?.state === 'recording'),
        rec?.state === 'saved' ? `Saved to ${rec.path.split('/').pop()} in Logs` : rec?.state === 'failed' ? 'The recording failed.' :
          'If knocks are missed or heard when they should not be, record yourself knocking for a report.');
    });
    if (conf.osc) group('VRChat OSC', () => renderControlIntegration('integrations'));
  }
  function vrContext() {
    const status=tweaksStatus||{},pcVr=status.status?.vr;
    const streaming=status.streaming?status.streaming.active===true:true;
    // In the PC app these are set at any time (streaming or not, the Frame there or not): this PC's and
    // the Frame's each keep what SteamVR cannot take yet. The headset changes them while streaming.
    const desktop=status.desktop===true;
    const saved=!pcVr?.values&&status.pc_vr_saved?.values?status.pc_vr_saved:null;
    const frameSaved=!status.frame_vr?.values&&status.frame_vr_saved?.values?status.frame_vr_saved:null;
    const pc=pcVr?.values||saved?.values||null,frame=status.frame_vr?.values||frameSaved?.values||null;
    const sentence=text=>/[.!?]$/.test(text)?text:text+'.';  // the services' reasons may lack one
    const pcOffline=status.paired===false?'Pair the PC companion to use this setting.':!status.status?(desktop&&status.error?sentence(status.error):'The PC companion is unreachable.'):
      !pcVr?'Update the PC companion.':sentence(pcVr.reason||'SteamVR is not running on the PC.');
    const frameReason=sentence(status.frame_vr?.reason||'SteamVR is not running on the Frame.');
    const notStreaming='Start streaming from the PC to change this.';
    // The reasons are shown only on rows that are unavailable (see vrToggle).
    return {status,streaming,saved,frameSaved,pc,frame,frameReason,desktop,away:status.frame_away===true,
      pcLocked:!desktop&&(!streaming||!!saved),streamLocked:!desktop&&(!streaming||!!frameSaved),
      frameLocked:!desktop&&!!frameSaved,
      pcReason:saved?pcOffline+' Showing its last values.':!pc?pcOffline:!streaming&&!desktop?notStreaming:'',
      streamReason:frameSaved||!frame?frameReason:!streaming&&!desktop?notStreaming:''};
  }
  // Settings → General's streaming and eye tracking rows.
  function renderVrSettings() {
    if(!tweaksStatus){if(!tweaksLoading)refreshTweaks();statusBanner('off','Reading SteamVR settings…');return;}
    const {streaming,saved,frameSaved,pc,frame,pcReason,frameReason,streamReason,pcLocked,streamLocked,frameLocked,
      desktop,away}=vrContext();
    group('Streaming',()=>{
      // Why rows are locked, once at the top rather than under every row.
      const reasons=[...new Set([pcLocked||!pc?pcReason:'',streamLocked||!frame?streamReason:''].filter(Boolean))];
      if(reasons.length)block(node('p',reasons.join(' '),'fw-muted'));
      vrToggle('Multi-Link streaming','multilink',pc,'','Use the Wireless Adapter and Wi-Fi together.',pcLocked);
      vrStepper('Foveated area','foveated_angle',pc,{min:-20,max:20,step:2,less:'More detail',more:'More area',
        format:v=>v===0?'Default':(v>0?'+':'')+v+'°'},'','Adjust the sharp area that follows your gaze.',pcLocked);
      vrToggle('Foveated sharpening','foveated_sharpening',frame,'','Sharpen the running app where you look.',streamLocked);
      vrToggle('Sharpen before encoding','encode_sharpening',pc,'','Apply FidelityFX CAS on the PC before encoding.',pcLocked);
      if(pc?.encode_sharpening)vrStepper('Sharpening strength','encode_sharpening_strength',pc,
        {min:0,max:1,step:.05,less:'Softer',more:'Sharper',format:v=>v.toFixed(2)},'','',pcLocked);
      vrChoice('Highlight foveated areas','highlight_foveated',frame,[[0,'Off'],[1,'On'],[2,'Solid']],'','Show the areas while tuning.',streamLocked);
    },saved?'Last known PC settings':streaming?'Applies to the active stream':desktop?'Applies to the next stream':'Not streaming');
    group('Eye Tracking',()=>{
      const reasons=[...new Set([frameLocked||!frame?frameReason:'',pcLocked||!pc?pcReason:''].filter(Boolean))];
      if(reasons.length)block(node('p',reasons.join(' '),'fw-muted'));
      vrToggle('Eye tracking','eye_tracking',frame,'','Use the headset’s eye tracking.',frameLocked);
      if(frame?.eye_tracking!==false){
        vrChoice('Dominant eye','dominant_eye',frame,[[0,'Left'],[1,'Right']],'','Used for screenshots and the spectator view.',frameLocked);
        vrToggle('Track dominant eye only','dominant_eye_only',frame,'','Ignore the other eye.',frameLocked);
      }
      vrToggle('Share with PC apps','share_eye_tracking',pc,'',
        'Allow PC apps to read eye tracking during streaming.',pcLocked);
    },away&&frame?'Sent when the Frame answers':frameSaved&&!desktop?'Last known settings':'');
  }
  function renderControlIntegration(section) {
    // (Called for screenshots, then the integrations: one notice while their settings load.)
    if(!controlsStatus){if(!controlsLoading)refreshControls();if(section==='screenshots')statusBanner('off','Reading screenshot and integration settings…');return;}
    if(controlsStatus.error){if(section==='screenshots')statusBanner('off',controlsStatus.error);return;}
    const conf=controlsStatus.settings;
    if(!conf?.screenshots)return;
    if(section==='screenshots'){
      group('Screenshots',()=>{
        switchSetting('Save to Steam',conf.screenshots.to_steam,on=>controlsChange(['screenshots','to_steam'],on),
          {hint:'Add captured screenshots to Steam’s screenshot library.'});
        if(typeof conf.screenshots.to_pc==='boolean')switchSetting('Copy to PC',conf.screenshots.to_pc,on=>controlsChange(['screenshots','to_pc'],on),
          {hint:'Copy each screenshot to the Screenshots folder in FrameWork’s folder on the paired PC, once it can be reached.'});
      });
      // Last, as on the Recording tab. Empty: the Screenshots folder in FrameWork's root folder.
      group('Save Folder',()=>{
        const inRoot=contentRoot()+'/Screenshots';
        const input=field(inRoot,conf.screenshots.folder||'','controls-screenshots');input.setAttribute('aria-label','Screenshot folder');
        block(fieldRow(input,saveButton('Save screenshot folder',()=>controlsChange(['screenshots','folder'],input.value.trim().replace(/\/+$/,'')))));
      });
    }
    // Controls → Preferences: where VRChat's mute action sends (inside the group it is called in).
    if(section==='integrations'&&conf.osc){
      const host=field('auto',conf.osc.host,'controls-osc-host');host.setAttribute('aria-label','VRChat PC address');
      const port=field('9000',String(conf.osc.port),'controls-osc-port');port.type='number';port.min=1;port.max=65535;port.setAttribute('aria-label','VRChat OSC port');
      setting('OSC Destination',null,'Address and port. Auto uses the paired PC. Enable OSC in VRChat to use the mute action.');
      block(fieldRow(host,port,saveButton('Save VRChat address',()=>controlsRequest('set_controls',
        {changes:[[['osc','host'],host.value.trim()||'auto'],[['osc','port'],Number(port.value)]]}))));
    }
  }
  // Capture: recording what the wearer sees (framework/recorder.py), and the screenshot settings.
  const CAPTURE_QUALITY=[['high','High'],['medium','Medium'],['low','Low']];
  function captureState(){return snapshot?.capture||{};}
  function recordingTime(state=captureState()){
    const seconds=state.recording?Math.max(0,Math.floor(Date.now()/1000-(state.since||Date.now()/1000))):0;
    const h=Math.floor(seconds/3600),m=Math.floor(seconds/60)%60,s=seconds%60;
    return (h?h+':'+String(m).padStart(2,'0'):String(m))+':'+String(s).padStart(2,'0');
  }
  let captureTimerElement=null,captureCopyElement=null;
  function setRecording(changes){return request('set_recording',{changes});}
  function toggleRecording(){return request('capture_toggle',{});}
  function setCaptureParts(parts){return request('set_capture_parts',{parts});}
  // Capture: two parts, each switched on its own and with its own tab (one on: its tab opens).
  function renderCapture(){
    const parts=captureParts(),state=captureState(),rec={fps:30,quality:'high',codec:'hevc',audio:true,microphone:false,to_pc:false,
      block_passthrough:true,folder:'',
      ...(snapshot?.config?.modules?.capture?.recording||{})};
    captureTimerElement=null;captureCopyElement=null;
    leadGroup('Capture',()=>{
      switchSetting(desktopControls ? 'Recording' : 'Recording Capture',parts.record,record=>setCaptureParts({record}),
        {aria:'Enable Recording Capture',icon:desktopControls ? '' : 'record',indicator:desktopControls});
      switchSetting(desktopControls ? 'Screenshots' : 'Screenshot Capture',parts.screenshots,screenshots=>setCaptureParts({screenshots}),
        {aria:'Enable Screenshot Capture',icon:desktopControls ? '' : 'screenshot',indicator:desktopControls});
    });
    const tabs=[...(parts.record?[['recording','Recording']]:[]),...(parts.screenshots?[['screenshots','Screenshots']]:[])];
    if(!tabs.length)return;
    const tab=subnav('capture','Capture sections',tabs);
    if(tab==='screenshots'){renderControlIntegration('screenshots');return;}
    group('Recording',()=>{
      const button=action(null,toggleRecording,state.recording?'fw-danger fw-record-button':'fw-record-button');
      append(button,glyph(state.recording?'record_stop':'record'),node('span',state.recording?'Stop':'Record'));
      button.setAttribute('aria-label',state.recording?'Stop recording':'Start recording');
      const line=state.recording?'Recording '+recordingTime(state):state.stopping?'Saving the recording…':state.error?state.error:state.last?'Saved '+state.last:'Ready';
      const row=setting(state.recording?'Recording':'Not Recording',button,line,{cls:state.recording?'fw-recording':''});
      const text=row.children[0];
      if(state.recording)captureTimerElement=text.children[text.children.length-1];
      const copy=state.copy||{};
      if(rec.to_pc&&(copy.sending||copy.error)){const line=node('p',copy.sending?`Copying ${copy.sending} to the PC… ${Math.round((copy.progress||0)*100)}%`:
        'Copy to PC waiting: '+copy.error,'fw-muted');block(line);if(copy.sending)captureCopyElement=line;}
      setting('Frame Rate',segmented('Frame rate',[[30,'30 fps'],[60,'60 fps']],rec.fps,fps=>setRecording({fps}),state.recording));
      setting('Quality',segmented('Quality',CAPTURE_QUALITY,rec.quality,quality=>setRecording({quality}),state.recording));
      setting('Format',segmented('Video format',[['hevc','H.265'],['h264','H.264']],rec.codec,codec=>setRecording({codec}),state.recording),
        '',{why:rec.codec==='hevc'?'':'Larger files; plays everywhere.'});
      switchSetting('Record Sound',rec.audio,audio=>setRecording({audio}),{disabled:state.recording});
      switchSetting('Record Microphone',rec.microphone,microphone=>setRecording({microphone}),{disabled:state.recording});
      switchSetting('Copy to PC',rec.to_pc,to_pc=>setRecording({to_pc}),
        {hint:'To the Recordings folder in FrameWork’s folder on the paired PC.',aria:'Copy recordings to PC'});
    });
    group('Privacy',()=>{
      switchSetting('Block Passthrough while Recording',rec.block_passthrough,block_passthrough=>setRecording({block_passthrough}),
        {hint:'Passthrough stays off until you stop, and your room never shows in a recording.'});
    });
    group('Save Folder',()=>{
      const inRoot=contentRoot()+'/Recordings';
      const input=field(inRoot,rec.folder||'','capture-folder');input.setAttribute('aria-label','Recording folder');
      block(fieldRow(input,saveButton('Save recording folder',()=>setRecording({folder:input.value.trim().replace(/\/+$/,'')}))));
    });
  }
  // Settings → General, after streaming and eye tracking (once Tweaks): the tracking sent over OSC,
  // SteamVR compatibility, and the PC Desktop's capture. renderVrSettings shows the notice while loading.
  function renderPcSettings() {
    if(!tweaksStatus)return;
    const vr=vrContext();
    group('OSC',()=>{
      vrToggle('Send tracking over OSC','osc',vr.pc,vr.pcReason,'Share tracking with OSC-compatible PC apps.'+
        (vr.pcLocked?' Available while streaming.':''),vr.pcLocked);
      if(vr.pc?.osc)vrToggle('Include face tracking over OSC','osc_face',vr.pc,vr.pcReason,'',vr.pcLocked);
    });
    group('SteamVR Compatibility',()=>vrToggle('Disable floor reflections','floor_reflections',vr.pc,vr.pcReason,
      'Avoid a Linux SteamVR crash when the dashboard or laser appears. Fully applies after SteamVR restarts.',vr.pcLocked,true));
    renderPcMirror(tweaksStatus.status?.audio_mirror);
    renderPcDesktop(tweaksStatus);
  }
  // Mirror Audio: the same switch and Mirror Device as the Command Bar's Audio card.
  let settingsMirrorOpen = false;
  function renderPcMirror(mirror) {
    if (!mirror) return;
    group('Mirror Audio', () => {
      const box = switchInput(mirror.on, 'Mirror Audio');
      box.addEventListener('change', () => { box.disabled = true; tweakAction('set_pc_audio_mirror', {enabled:box.checked}); });
      setting('Mirror Audio', box, pcMirrorDetail(mirror), {label:true});
      if (!mirror.devices) return;
      const items = pcMirrorDevices(mirror), chosen = mirror.device || '';
      dropdownSetting('Mirror Device', 'Choose the Mirror Device', items.find(item => item.id === chosen)?.name || '—',
        settingsMirrorOpen, () => { settingsMirrorOpen = !settingsMirrorOpen; render(); }, options => {
          for (const item of items) {
            const choice = action(item.name, () => {
              settingsMirrorOpen = false;
              if (item.id === chosen) render(); else tweakAction('set_pc_audio_mirror', {device:item.id});
            }, item.id === chosen ? 'fw-on' : '');
            choice.setAttribute('role', 'option'); choice.setAttribute('aria-selected', String(item.id === chosen));
            options.appendChild(choice);
          }
        });
    });
  }

  // ── ui/14-devices.js ──
  // Devices: the headset, controllers and trackers, and Bluetooth pairing.
  async function refreshDevices() {
    if (devicesLoading || !visible || page !== 'devices' || !devicesEnabled()) return;
    devicesLoading = true;
    const reply = await call('devices_status');
    devicesLoading = false;
    if (!visible || page !== 'devices') return;
    devicesStatus = reply.ok ? reply.value : {error:reply.error || 'Bluetooth unavailable'};
    if (replyChanged('devices', devicesStatus)) renderSoon();
  }
  async function deviceRequest(act, arg, working = null) {
    deviceWorking = working; render();
    const reply = await call(act, arg);
    deviceWorking = null;
    if (!reply.ok) { setError(reply.error || 'Bluetooth action failed'); return; }
    error = ''; devicesStatus = reply.value; render();
  }
  function stopDeviceScan() {
    if (devicesStatus?.scanning) { devicesStatus = {...devicesStatus, scanning:false}; call('devices_scan', {enabled:false}); }
  }
  const KIND_LABELS = {phone:'Phone', computer:'Computer', headset:'Headset', headphones:'Headphones',
    speaker:'Speaker', audio:'Audio', mouse:'Mouse', joystick:'Joystick', gamepad:'Controller',
    keyboard:'Keyboard', other:'Device', vr_headset:'VR headset', vr_controller:'VR controller',
    vr_tracker:'Tracker', vr_base_station:'Base station', haptic_vest:'bHaptics vest',
    haptic_arms:'bHaptics sleeves', haptic_hands:'bHaptics hands', haptic_feet:'bHaptics feet',
    haptic_face:'bHaptics face', haptic_glove:'bHaptics glove'};
  // A device's icon (ICONS' device: entries), or `other` for a kind without one.
  function deviceIcon(kind, other) { return Object.hasOwn(ICONS, 'device:' + kind) ? 'device:' + kind : other; }
  const SIDE_LABELS = {left:'Left', right:'Right'};
  // The kind, side and power of a device: "bHaptics sleeves · Left · Connected" then its
  // battery meter, with the plug mark while it is plugged in or charging.
  function deviceStatus(device, parts) {
    const status = node('span', null, 'fw-muted');
    status.textContent = parts.join(' · ');
    const plugged = device.plugged === true || device.charging === true;
    if (device.battery !== null && device.battery !== undefined) {
      status.appendChild(node('span', ' · '));
      status.appendChild(batteryMeter(device.battery, device.charging === true, plugged));
    } else {
      const mark = powerMark(device.charging === true, plugged);
      if (mark) { status.appendChild(node('span', ' · ')); status.appendChild(mark); }
    }
    return status;
  }
  function deviceHead(device) {
    const parts = [KIND_LABELS[device.kind] || 'Device'];
    if (SIDE_LABELS[device.side]) parts.push(SIDE_LABELS[device.side]);
    return parts;
  }
  function vrRow(device) {
    const parts = deviceHead(device);
    if (device.source === 'pc') parts.push('On PC');
    parts.push(device.connected ? 'Connected' : 'Not connected');
    const text = append(node('div', null, 'fw-device-text'), node('span', device.name, 'fw-device-name'),
      deviceStatus(device, parts));
    const row = append(node('div', null, 'fw-device' + (device.kind.startsWith('haptic_') ? ' fw-haptic' : '')),
      glyph(deviceIcon(device.kind, 'device:gamepad')), text);
    row.dataset.fwDevice = device.id;
    return row;
  }
  function deviceRow(device) {
    const text = node('div', null, 'fw-device-text');
    const parts = deviceHead(device);
    if (device.pairing) parts.push('Pairing…');
    else if (device.paired) parts.push(device.connected ? 'Connected' : 'Not connected');
    append(text, node('span', device.name, 'fw-device-name'), deviceStatus(device, parts));
    const buttons = node('div', null, 'fw-device-actions');
    const busy = device.busy || deviceWorking === device.id;
    const act = (label, name, cls = '') => action(label, () => {
      forgetConfirm = null; deviceRequest('device_action', {action:name, id:device.id}, device.id);
    }, cls, busy);
    if (forgetConfirm === device.id) {
      append(buttons, action('Cancel', () => { forgetConfirm = null; render(); }),
        act('Forget', 'forget', 'fw-danger'));
    } else if (device.pairing) {
      buttons.appendChild(act('Cancel', 'cancel_pair'));
    } else if (device.paired) {
      buttons.appendChild(device.connected ? act('Disconnect', 'disconnect') : act('Connect', 'connect', 'fw-primary'));
      buttons.appendChild(trashButton('Forget ' + device.name, () => { forgetConfirm = device.id; render(); }, busy));
    } else {
      buttons.appendChild(act('Pair', 'pair', 'fw-primary'));
    }
    return append(node('div', null, 'fw-device' + (device.kind?.startsWith('haptic_') ? ' fw-haptic' : '')),
      glyph(deviceIcon(device.kind, 'bluetooth')), text, buttons);
  }
  function renderDevices() {
    const status = devicesStatus;
    if (!status) { content.appendChild(node('p', 'Checking devices…', 'fw-muted')); return; }
    // VR hardware and controllers come from SteamVR and Steam Input, not Bluetooth, so they
    // are listed whether Bluetooth is on, off or unavailable.
    const vrSection = () => {
      if (!status.vr?.length) return;
      content.appendChild(node('div', 'VR & Controllers', 'fw-section fw-section-break'));
      for (const device of status.vr) content.appendChild(vrRow(device));
    };
    if (status.error || !status.available) {
      vrSection();
      append(content, append(node('div', null, 'fw-cooling-status fw-alert'),
        node('span', null, 'fw-cooling-dot'), node('span', 'Bluetooth is unavailable')),
        node('p', status.error || "Steam's Bluetooth service is not running.", 'fw-muted'));
      return;
    }
    const power = switchInput(status.enabled, 'Bluetooth');
    power.addEventListener('change', () => { power.disabled = true; deviceRequest('set_bluetooth', {enabled:power.checked}); });
    const search = status.enabled ? iconAction('search', status.scanning ? 'Stop searching' : 'Search for devices',
      () => deviceRequest('devices_scan', {enabled:!status.scanning}), status.scanning ? 'fw-searching' : '') : null;
    search?.setAttribute('aria-pressed', String(status.scanning === true));
    group('', () => setting('Bluetooth', [search, power]));
    vrSection();
    if (!status.enabled) return;
    if (status.scanning) {
      content.appendChild(node('div', 'Nearby Devices', 'fw-section fw-section-break'));
      content.appendChild(node('p', status.nearby.length ? 'Put the device in pairing mode. ' +
        'If it shows a code, confirm it in the prompt Steam shows.' : 'Searching… put the device in pairing mode.', 'fw-muted'));
      for (const device of status.nearby) content.appendChild(deviceRow(device));
    }
    content.appendChild(node('div', 'Bluetooth Devices', 'fw-section fw-section-break'));
    if (!status.paired.length) content.appendChild(node('p', 'No paired devices yet. Tap search to find one.', 'fw-muted'));
    for (const device of status.paired) content.appendChild(deviceRow(device));
  }
  // ── ui/15-customization.js ──
  // Dialogs cover the panel body, not the whole page: on the headset the page can be wider or
  // taller than the part of it the panel shows (a Command Bar across the window, or its rows above).
  function showDialog(backdrop) {
    const body = /\bfw-body\b/.test(content?.parentNode?.className || '') ? content.parentNode : panel;
    body.appendChild(backdrop);
  }
  // A theme card's face: its name, an Edited mark on a changed built-in theme, its three main
  // colours and, set apart, the passthrough tint it gives the room.
  function themeCardFace(card, theme) {
    const name = append(node('span', null, 'fw-theme-name'), node('strong', theme.name));
    if (theme.edited) {
      const mark = svgNode('svg', {viewBox:'0 0 64 64',class:'fw-theme-edited',role:'img','aria-label':'Edited'});
      mark.appendChild(svgNode('title')).textContent = 'Edited: Reset to Default restores it';
      mark.appendChild(svgNode('path', {d:'M18 46l3-11 19-19 8 8-19 19z M37 19l8 8',fill:'none',stroke:'currentColor',
        'stroke-width':'5','stroke-linecap':'round','stroke-linejoin':'round'}));
      name.appendChild(mark);
    }
    card.appendChild(name);
    const swatches = node('span', null, 'fw-theme-swatches');
    for (const key of ['surface', 'blue', 'accent', 'passthrough']) {
      const swatch = node('span', null, 'fw-theme-swatch' + (key === 'passthrough' ? ' fw-theme-tint' : ''));
      swatch.style.backgroundColor = theme.colors?.[key] || THEME_DEFAULTS[key];
      if (key === 'passthrough') swatch.title = 'Passthrough tint';
      swatches.appendChild(swatch);
    }
    card.appendChild(swatches);
  }
  function themeDraftOf(theme) {
    return {id:theme.id, name:theme.name, builtin:!!theme.builtin, colors:{...THEME_DEFAULTS, ...theme.colors}};
  }
  function newThemeDraft() {
    const base = (snapshot?.themes || []).find(item => item.id === currentTheme());
    return {id:null, name:'My theme', builtin:false, colors:{...THEME_DEFAULTS, ...base?.colors}};
  }
  function openThemeEditor(id, key = '') {
    const theme = (snapshot?.themes || []).find(item => item.id === id);
    themeModalOpen = true; themeModalScroll = 0; themeDeleteConfirm = ''; themeResetConfirm = '';
    themeDraft = id === null ? newThemeDraft() : theme ? themeDraftOf(theme) : null; themeColorKey = theme ? key : '';
    render();
  }
  function renderThemeModal() {
    const backdrop = node('div', null, 'fw-confirm-backdrop');
    const dialog = node('div', null, 'fw-confirm fw-theme-dialog');
    dialog.setAttribute('role', 'dialog'); dialog.setAttribute('aria-modal', 'true');
    dialog.setAttribute('aria-label', 'Edit Themes');
    dialog.addEventListener('scroll', () => { themeModalScroll = dialog.scrollTop; });
    const closeThemes = () => {
      themeModalOpen = false; themeDraft = null; themeColorKey = ''; themeDeleteConfirm = ''; themeResetConfirm = '';
      render();
    };
    dialog.appendChild(dialogHead('Edit Themes', closeThemes, 'Close Edit Themes'));
    dialog.appendChild(node('p', 'Choose a theme to change its colors, or make a new one from the previewed colors.', 'fw-muted'));
    if (error) dialog.appendChild(node('p', error, 'fw-error'));
    const themes = snapshot.themes || [];
    const list = node('div', null, 'fw-theme-grid');
    for (const theme of themes) {
      const pick = action(null, () => {
        themeDraft = themeDraftOf(theme); themeColorKey = ''; themeDeleteConfirm = ''; themeResetConfirm = ''; render();
      }, 'fw-theme-card fw-theme-pick');
      pick.setAttribute('aria-label', 'Edit ' + theme.name + (theme.edited ? ' (edited)' : ''));
      pick.setAttribute('aria-pressed', String(themeDraft?.id === theme.id));
      themeCardFace(pick, theme);
      list.appendChild(pick);
    }
    // "New theme" is the last card in the grid rather than a row of its own.
    const custom = themes.filter(theme => theme.builtin === false).length;
    const create = action('+ New theme', () => {
      themeDraft = newThemeDraft();
      themeColorKey = ''; themeDeleteConfirm = ''; themeResetConfirm = ''; render();
    }, 'fw-theme-card fw-theme-new', custom >= 20);
    create.setAttribute('aria-label', 'New theme');
    create.setAttribute('aria-pressed', String(!!themeDraft && !themeDraft.id));
    list.appendChild(create);
    dialog.appendChild(list);
    if (themeDraft) {
      const saved = themes.find(theme => theme.id === themeDraft.id);
      const name = field('Theme name', themeDraft.name, 'theme-name');
      name.maxLength = 40;
      name.disabled = themeDraft.builtin;
      name.addEventListener('input', () => {
        themeDraft.name = name.value;
        if (themeSave) themeSave.disabled = !name.value.trim();
      });
      let themeSave = null;
      dialog.appendChild(append(node('label', 'Name', 'fw-form'), name));
      if (themeDraft.builtin) dialog.appendChild(node('p', saved?.edited ?
        'Built-in theme, edited. Reset to Default brings back its own colors.' :
        'Built-in theme. Your changes are kept apart, and Reset to Default undoes them.', 'fw-muted'));
      const colorSections = [
        ['FrameWork & SteamVR', ['accent', 'blue', 'surface', 'surface-raised', 'control-hover', 'selected', 'inactive']],
        ['FrameWork controls', ['accent-soft', 'control', 'border', 'focus', 'scroll-thumb', 'text']],
        ['Keyboard', Object.keys(KEYBOARD_COLORS).map(role => 'keyboard-' + role)],
        ['Room View', ['passthrough']]
      ];
      const gridSwatches = {};
      let pickerSection;
      const colorLabel = key => THEME_LABELS[key] || KEYBOARD_COLORS[key.slice('keyboard-'.length)][0];
      const draftColor = key => key.startsWith('keyboard-')
        ? keyboardColor({}, key.slice('keyboard-'.length), themeDraft.colors) : themeDraft.colors[key];
      for (const [title, keys] of colorSections) {
        const section = node('section');
        section.setAttribute('aria-label', title);
        section.appendChild(node('h3', title, 'fw-section'));
        if (title === 'Keyboard' && Object.keys(keyboardSettings().colors).length) {
          section.appendChild(node('p', 'Custom colors on the Keyboard tab override their matching theme colors.', 'fw-muted'));
        }
        const grid = node('div', null, 'fw-theme-colors');
        for (const key of keys) {
          const label = colorLabel(key);
          const color = action(null, () => { themeColorKey = themeColorKey === key ? '' : key; render(); }, 'fw-theme-color');
          color.setAttribute('aria-label', 'Pick ' + (title === 'Keyboard' ? 'keyboard ' + label.toLowerCase() : label) + ' color');
          color.setAttribute('aria-pressed', String(themeColorKey === key));
          const swatch = gridSwatches[key] = node('span', null, 'fw-theme-swatch');
          swatch.style.backgroundColor = draftColor(key);
          grid.appendChild(append(color, swatch, node('span', key === 'passthrough' ? 'Passthrough tint' : label)));
        }
        if (keys.includes(themeColorKey)) pickerSection = section;
        dialog.appendChild(append(section, grid));
      }
      if (pickerSection) {
        // The passthrough tint is a hue alone: SteamVR keeps no saturation or brightness for it.
        const key = themeColorKey, hueOnly = key === 'passthrough';
        const picker = node('div', null, 'fw-color-picker');
        const sample = node('span', null, 'fw-theme-swatch');
        const current = draftColor(key);
        sample.style.backgroundColor = current;
        picker.appendChild(append(node('div', null, 'fw-picker-head'),
          append(node('strong', hueOnly ? 'Passthrough tint' : colorLabel(key) + ' color'), sample),
          action('Done', () => { themeColorKey = ''; render(); })));
        if (key.startsWith('keyboard-') && themeDraft.colors[key]) {
          const role = key.slice('keyboard-'.length);
          const linked = KEYBOARD_FOLLOWS[role] ? KEYBOARD_COLORS[KEYBOARD_FOLLOWS[role]][0] : THEME_LABELS[KEYBOARD_COLORS[role][1]];
          picker.appendChild(action('Follow ' + linked, () => { delete themeDraft.colors[key]; render(); }));
        }
        if (hueOnly) picker.appendChild(node('p', 'The room view takes the hue alone.', 'fw-muted'));
        const presetGrid = node('div', null, 'fw-color-presets');
        const presets = hueOnly ? Array.from({length:12}, (_, index) => hslToHex(index * 30, 100, 50)) :
          ['#ffffff','#d4dbe2','#8a99a8','#303946',
           ...Array.from({length:12},(_,index)=>[30,58].map(light=>hslToHex(index*30,85,light))).flat()];
        for (const preset of presets) {
          // Presets keep the picker open so the sliders can fine-tune the choice.
          const choice = action(null, () => { themeDraft.colors[key] = preset; render(); }, 'fw-color-choice');
          choice.style.backgroundColor = preset;
          choice.setAttribute('aria-label', 'Choose color ' + preset);
          choice.setAttribute('aria-pressed', String(current === preset));
          presetGrid.appendChild(choice);
        }
        picker.appendChild(presetGrid);
        const values = hueOnly ? [hexToHsl(current)[0], 100, 50] : hexToHsl(current);
        const sliders = node('div', null, 'fw-color-sliders');
        const ranges = [[0,'Hue',360],[1,'Intensity',100],[2,'Brightness',100]];
        for (const [index,label,max] of hueOnly ? ranges.slice(0, 1) : ranges) {
          const range = node('input'); range.type = 'range'; range.min = 0; range.max = max;
          range.value = values[index]; range.setAttribute('aria-label', label);
          range.addEventListener('pointerdown', holdRender);
          range.addEventListener('input', () => {
            values[index] = Number(range.value);
            const next = hslToHex(...values);
            themeDraft.colors[key] = next;
            sample.style.backgroundColor = next;
            for (const [role, swatch] of Object.entries(gridSwatches)) swatch.style.backgroundColor = draftColor(role);
            applyTheme();
          });
          range.addEventListener('change', releaseRender);
          sliders.appendChild(append(node('label', null), node('span', label), range));
        }
        picker.appendChild(sliders);
        pickerSection.appendChild(picker);
      }
      const deleting = !!themeDraft.id && themeDeleteConfirm === themeDraft.id;
      const resetting = !!saved?.edited && themeResetConfirm === saved.id;
      const remove = themeDraft.builtin ?
        (saved?.edited ? action(resetting ? 'Confirm Reset' : 'Reset to Default', async () => {
          if (!resetting) { themeResetConfirm = saved.id; render(); return; }
          themeResetConfirm = '';
          const reply = await request('reset_theme', {id:saved.id});
          if (!reply) return;
          const fresh = (reply.themes || []).find(theme => theme.id === saved.id);
          if (fresh) themeDraft = themeDraftOf(fresh);
          themeColorKey = ''; render(); refreshAppearance();
        }, resetting ? 'fw-danger' : '') : null) :
        trashButton('Delete theme', async () => {
          if (!deleting) { themeDeleteConfirm = themeDraft.id; render(); return; }
          const id = themeDraft.id;
          const deleted = await request('delete_theme', {id});
          if (!deleted) return;
          themeDraft = null; themeColorKey = ''; themeModalOpen = false;
          themeDeleteConfirm = ''; render(); refreshAppearance();
        }, !themeDraft.id, deleting);
      dialog.appendChild(append(line(themeSave = saveButton('Save theme', async () => {
        const draft = themeDraft;
        const reply = await request('save_theme', {id:draft.id,name:draft.name.trim(),colors:draft.colors});
        if (!reply) return;
        themeDraft = null; themeColorKey = ''; themeModalOpen = false; themeResetConfirm = ''; render();
        refreshAppearance();
      }, !themeDraft.name.trim())), ...[remove].filter(Boolean)));
    }
    showDialog(append(backdrop, dialog));
    dialog.scrollTop = themeModalScroll;
  }
  function renderMoviePreview(movie) {
    const backdrop = node('div', null, 'fw-confirm-backdrop');
    const dialog = node('div', null, 'fw-confirm fw-video-dialog');
    dialog.setAttribute('role', 'dialog'); dialog.setAttribute('aria-modal', 'true');
    dialog.setAttribute('aria-label', 'Preview ' + movie.name);
    dialog.appendChild(dialogHead(movie.name, () => { moviePreviewId = ''; render(); }, 'Close preview'));
    // Re-attaching the same element in this task keeps playback going through a re-render.
    const fresh = previewVideo?.id !== movie.id;
    if (fresh) {
      const video = node('video'); video.controls = true; video.autoplay = true;
      video.playsInline = true; video.preload = 'metadata';
      const message = node('p', '', 'fw-error');
      const details = node('p', '', 'fw-muted');
      if (window.frameworkPreview) {
        message.textContent = 'Preparing preview…';
        window.frameworkPreview(movie, (url, failure) => {
          if (previewVideo?.id !== movie.id) return;
          if (failure) { message.textContent = failure; return; }
          message.textContent = '';
          video.src = url;
          video.play?.()?.catch?.(() => { message.textContent = 'Press play to preview this video.'; });
        });
      } else {
        video.src = window.frameworkPanel ? movie.file_url : movie.steam_url;
      }
      video.addEventListener('loadedmetadata', () => {
        if (!video.videoWidth || !video.videoHeight) return;
        const ratio = video.videoWidth / video.videoHeight;
        details.textContent = `${video.videoWidth} × ${video.videoHeight}` +
          (ratio < 1.65 || ratio > 1.9 ? ' · Steam may crop this on the startup screen. 16:9 is recommended.' : ' · Fits the startup screen.');
      });
      video.addEventListener('error', () => { message.textContent = 'This video could not play here.'; });
      previewVideo = {id:movie.id, video, message, details};
    }
    const {video, message, details} = previewVideo;
    append(dialog, video, details, message);
    showDialog(append(backdrop, dialog));
    if (fresh && !window.frameworkPreview) video.play?.()?.catch?.(() => { message.textContent = 'Press play to preview this video.'; });
  }
  async function useMovie(movie, preview) {
    if (movie?.source === 'Folder') {
      movieBusy = 'import'; render();
      const reply = await call('import_startup_movie', {path:movie.path}, 30000);
      movieBusy = '';
      if (!reply.ok) { setError(reply.error || 'Video import failed'); return; }
      customizationStatus = reply.value;
      movie = reply.value.movies?.find(item => item.filename === reply.value.imported_movie);
      if (!movie) { setError('The imported video is unavailable'); return; }
      movieChoice = movie.id;
    }
    if (preview) await previewMovie(movie);
    else await setStartupMovie(movie?.id || 'default');
  }
  async function previewMovie(movie) {
    if (movie.source === 'Owned' && !movie.downloaded) {
      movieBusy = 'download'; render();
      const reply = await call('download_startup_movie', {id:movie.id}, 200000);
      movieBusy = '';
      if (!reply.ok) { setError(reply.error || 'Could not download video'); return; }
      customizationStatus = reply.value;
    }
    error = ''; moviePreviewId = movie.id; render();
  }
  async function setStartupMovie(id) {
    movieBusy = 'set'; render();
    const reply = await call('select_startup_movie', {id}, 20000);
    movieBusy = '';
    if (!reply.ok) { setError(reply.error || 'Could not set startup video'); return; }
    error = ''; customizationStatus = reply.value; movieChoice = id; render();
  }
  async function removeStartupMovie(movie) {
    if (movieRemoveConfirm !== movie.id) { movieRemoveConfirm = movie.id; render(); return; }
    movieBusy = 'remove'; render();
    const reply = await call('remove_startup_movie', {id:movie.id}, 20000);
    movieBusy = ''; movieRemoveConfirm = '';
    if (!reply.ok) { setError(reply.error || 'Could not remove video'); return; }
    error = ''; customizationStatus = reply.value;
    if (movie.source === 'Custom') movieChoice = 'default';
    render();
  }
  let splashRefreshing = false;
  async function refreshSplash() {
    if (splashRefreshing) return;
    splashRefreshing = true;
    const previous = splashStatus;
    const reply = await call('splash_status');
    splashRefreshing = false;
    if (splashStatus !== previous) return;
    if (!reply.ok && previous && !previous.error) return;
    const status = reply.ok ? reply.value : {error:reply.error || 'Could not read splash images'};
    const changed = JSON.stringify(status) !== JSON.stringify(splashStatus);
    splashStatus = status;
    if (reply.ok) for (const [slot] of SPLASH_SLOTS) {
      const pick = splashPick[slot];
      if (pick && pick !== '@stock' && pick !== '@other' && !status.images?.some(image => image.path === pick))
        splashPick[slot] = null;
    }
    if (changed && startupShown()) renderSoon();
  }
  const SPLASH_SLOTS = [['logo', 'Logo'], ['background', 'Background']];
  // What a slot shows now: an image from the folder, '@stock', or '@other' (a custom image
  // that did not come from this folder).
  function splashCurrent(slot) {
    const info = splashStatus?.slots?.[slot] || {};
    const match = info.source && (splashStatus.images || []).find(item => item.path.split('/').pop() === info.source);
    return match ? match.path : info.installed ? '@other' : '@stock';
  }
  function splashChosen(slot) { return splashPick[slot] ?? splashCurrent(slot); }
  // Saves both pickers: sets the chosen images and returns a slot to stock where Stock is chosen.
  async function saveSplash() {
    splashBusy = true; splashOpen = ''; render();
    let failure = '';
    for (const [slot] of SPLASH_SLOTS) {
      const chosen = splashChosen(slot), current = splashCurrent(slot);
      if (chosen === current || chosen === '@other') continue;
      const reply = chosen === '@stock'
        ? (splashStatus.slots?.[slot]?.managed ? await call('restore_splash_image', {slot}, 20000) : {ok:true, value:splashStatus})
        : await call('set_splash_image', {slot, path:chosen}, 20000);
      if (!reply.ok) { failure = reply.error || 'Could not update the splash image'; break; }
      splashStatus = reply.value;
    }
    splashBusy = false;
    if (failure) { setError(failure); return; }
    error = ''; splashPick = {logo:null, background:null}; render();
  }
  // Returns both slots to the stock images.
  async function removeSplash() {
    if (!splashRemoveConfirm) { splashRemoveConfirm = true; render(); return; }
    splashRemoveConfirm = false; splashBusy = true; render();
    let failure = '';
    for (const [slot] of SPLASH_SLOTS) {
      if (!splashStatus.slots?.[slot]?.managed) continue;
      const reply = await call('restore_splash_image', {slot}, 20000);
      if (!reply.ok) { failure = reply.error || 'Could not restore the stock image'; break; }
      splashStatus = reply.value;
    }
    splashBusy = false;
    if (failure) { setError(failure); return; }
    error = ''; splashPick = {logo:null, background:null}; render();
  }
  // A setting whose value is picked from a list that opens under its row.
  function dropdownSetting(label, aria, shown, open, toggle, fill, leading = null) {
    const button = action(null, toggle, 'fw-movie-toggle fw-dropdown');
    append(button, node('span', shown, 'fw-picker-name'), chevron(open));
    button.setAttribute('aria-label', aria); button.setAttribute('aria-expanded', String(open));
    setting(label, leading ? [leading, button] : button, '', {cls:'fw-dropdown-row'});
    if (open) {
      const options = node('div', null, 'fw-movie-options'); options.setAttribute('role', 'listbox');
      fill(options);
      block(options);
    }
    return button;
  }
  function renderSplash() {
    if (!splashStatus) { block(node('p', 'Finding splash images…', 'fw-muted')); return; }
    if (splashStatus.error) { block(node('p', splashStatus.error, 'fw-error')); return; }
    const images = splashStatus.images || [];
    const nameOf = value => value === '@stock' ? 'Stock' : value === '@other' ? 'Custom image (not in the folder)' :
      images.find(item => item.path === value)?.name || 'Stock';
    for (const [slot, label] of SPLASH_SLOTS) {
      const chosen = splashChosen(slot), current = splashCurrent(slot), open = splashOpen === slot;
      dropdownSetting(label, label + ' image picker', nameOf(chosen) + (chosen !== current ? ' (not saved)' : ''), open,
        () => { splashOpen = open ? '' : slot; render(); }, options => {
          const option = (value, text) => {
            const choice = action(text + (value === current ? ' · current' : ''), () => {
              splashPick[slot] = value === current ? null : value; splashOpen = ''; splashRemoveConfirm = false; render();
            });
            choice.setAttribute('role', 'option'); choice.setAttribute('aria-selected', String(value === chosen));
            options.appendChild(choice);
          };
          option('@stock', 'Stock');
          if (current === '@other') option('@other', 'Custom image (not in the folder)');
          for (const item of images) option(item.path, item.name);
        });
    }
    const pending = SPLASH_SLOTS.some(([slot]) => splashPick[slot] !== null && splashChosen(slot) !== splashCurrent(slot));
    const managed = SPLASH_SLOTS.some(([slot]) => splashStatus.slots?.[slot]?.managed);
    const previewButton = eyeButton(splashPreview ? 'Hide splash screen preview' : 'Preview splash screen',
      () => { splashPreview = !splashPreview; render(); }, splashBusy);
    previewButton.setAttribute('aria-pressed', String(splashPreview));
    actions(node('span', null, 'fw-spacer'), previewButton,
      saveButton('Save splash screen', saveSplash, splashBusy || !pending),
      trashButton('Remove custom splash images', removeSplash, splashBusy || !managed, splashRemoveConfirm));
    // The preview sits in the section, under the pickers and buttons, as wide as the section.
    if (splashPreview) { const outer = content; content = block(); try { renderSplashPreview(); } finally { content = outer; } }
    block(node('p', (images.length ? '' : `No 2048 × 2048 PNG images in ${splashStatus.folder}. `) +
      'Shows before the startup video, from the next boot or the one after.', 'fw-muted'));
  }
  // Where a splash image can be shown: in the headset its own file; on the PC a copy fetched
  // from the Frame (keyed by path, size and time, so a changed file is fetched again).
  const splashPreviews = new Map();
  function splashPreviewSource(item) {
    if (!window.FrameWorkDesktop) return {url:item.file_url || '', error:item.file_url ? '' : 'Not available'};
    if (!window.frameworkSplashPreview) return {url:'', error:'This PC cannot show Frame images'};
    const key = [item.path, item.bytes, item.modified].join('|');
    let entry = splashPreviews.get(key);
    if (!entry) {
      entry = {url:'', error:'', pending:true};
      splashPreviews.set(key, entry);
      window.frameworkSplashPreview(item, (url, failure) => {
        entry.pending = false; entry.url = url || ''; entry.error = url ? '' : failure || 'Could not copy the image';
        if (visible && page === 'customization' && splashPreview) render();
      });
    }
    return entry;
  }
  function renderSplashPreview() {
    const stage = node('div', null, 'fw-splash-stage');
    stage.setAttribute('role', 'img'); stage.setAttribute('aria-label', 'Splash screen preview');
    const notes = [];
    for (const [slot, label] of [['background', 'Background'], ['logo', 'Logo']]) {
      const chosen = splashChosen(slot);
      const item = (splashStatus?.images || []).find(entry => entry.path === chosen);
      if (!item) {
        notes.push(`${label}: ${chosen === '@other' ? 'the installed custom image' : 'the stock image'} (not shown here)`);
        continue;
      }
      const source = splashPreviewSource(item);
      if (source.url) {
        const img = node('img'); img.src = source.url; img.alt = label + ': ' + item.name;
        // Say so rather than leave a blank where the image should be.
        img.addEventListener('error', () => { img.replaceWith(node('p', `${label} could not be shown.`, 'fw-error fw-splash-note')); });
        stage.appendChild(img);
      } else if (source.pending) notes.push(`${label}: preparing preview…`);
      else notes.push(`${label}: ${source.error}`);
    }
    content.appendChild(stage);
    for (const note of notes) content.appendChild(node('p', note, 'fw-muted'));
  }
  function currentMovieLabel(status) {
    const selection = status.selection;
    if (!status.selection_available || !selection) return '';
    if (selection.shuffle) return 'Steam is shuffling startup videos';
    if (selection.id !== '0')
      return status.movies?.find(movie => movie.item_id === selection.id)?.name || 'A Steam Points Shop video';
    if (selection.path) return status.movies?.find(movie => movie.steam_url === selection.path)?.name || 'Custom video';
    return 'Steam default';
  }
  async function applyThemeChoice(id) {
    if (applyingTheme || id === currentTheme()) return;
    applyingTheme = id;
    themeResetConfirm = '';
    render();
    const saved = await request('set_theme', {theme:id});
    applyingTheme = '';
    render();
    if (saved) refreshAppearance();
  }
  function renderThemes() {
    const systemWide = snapshot.config.modules.customization?.system_wide === true;
    const selected = applyingTheme || currentTheme();
    const themes = snapshot.themes || [];
    group('Themes', () => {
      const cards = node('div', null, 'fw-theme-grid');
      for (const theme of themes) {
        const pick = action(null, () => applyThemeChoice(theme.id), 'fw-theme-card', !!applyingTheme);
        pick.setAttribute('aria-pressed', String(theme.id === selected));
        pick.setAttribute('aria-label', 'Apply ' + theme.name + ' theme');
        themeCardFace(pick, theme);
        if (theme.id === currentTheme()) pick.appendChild(node('span', 'In use', 'fw-theme-current'));
        cards.appendChild(pick);
      }
      block(cards);
      const shown = themes.find(theme => theme.id === selected);
      const resetting = !!shown?.edited && themeResetConfirm === shown.id;
      const add = iconAction('add', 'Add theme', () => openThemeEditor(null));
      add.disabled = !!applyingTheme || themes.filter(theme => theme.builtin === false).length >= 20;
      const edit = iconAction('edit', 'Edit selected theme', () => openThemeEditor(selected));
      edit.disabled = !shown || !!applyingTheme;
      actions(shown?.edited ? action(resetting ? 'Confirm Reset' : 'Reset to Default', async () => {
          if (!resetting) { themeResetConfirm = shown.id; render(); return; }
          themeResetConfirm = '';
          if (await request('reset_theme', {id:shown.id})) refreshAppearance();
        }, resetting ? 'fw-danger' : '') : null,
        node('span', null, 'fw-spacer'), add, edit);
    });
    group('', () => {
      switchSetting('Apply System-Wide', systemWide, async enabled => {
        await request('set_system_theme', {enabled});
      }, {hint:"Use the theme in Steam's own menus too."});
    });
  }
  function renderStartupVideos() {
    if (customizationStatus?.error) { block(node('p', customizationStatus.error, 'fw-error')); return; }
    if (!customizationStatus) { block(node('p', 'Finding local videos…', 'fw-muted')); return; }
    const status = customizationStatus;
    const movies = status.movies || [];
    const folderMovies = (status.importable || []).map(item => ({...item, id:'folder:' + item.path, source:'Folder', selectable:true}));
    const current = currentMovieLabel(status);
    setting('Playing at Startup', node('span', current || 'Unknown', 'fw-set-value'),
      current ? '' : status.selection_error || 'Steam startup settings are unavailable.');
    const chosen = [...movies, ...folderMovies].find(movie => movie.id === movieChoice);
    dropdownSetting('Video', 'Startup video picker', chosen?.name || 'Steam default', movieDropdownOpen,
      () => { movieDropdownOpen = !movieDropdownOpen; render(); }, options => {
        const option = item => {
          const isCurrent = item.id === 'default' ? current === 'Steam default' :
            item.source === 'Owned' ? item.item_id === status.selection?.id :
            !!item.steam_url && item.steam_url === status.selection?.path && status.selection?.id === '0';
          const choice = action(item.name + (isCurrent ? ' · current' :
            item.source === 'Owned' && !item.downloaded ? ' · download' : ''),
            () => { movieChoice = item.id; movieDropdownOpen = false; movieRemoveConfirm = ''; render(); });
          choice.setAttribute('role', 'option');
          choice.setAttribute('aria-selected', String(movieChoice === item.id));
          options.appendChild(choice);
        };
        option({id:'default', name:'Steam default'});
        movies.filter(movie => movie.source === 'Custom').forEach(option);
        if (folderMovies.length) {
          options.appendChild(node('div', 'Videos in Folder', 'fw-movie-group'));
          folderMovies.forEach(option);
        }
        const owned = movies.filter(movie => movie.source === 'Owned');
        if (owned.length) {
          options.appendChild(node('div', 'Owned on Steam', 'fw-movie-group'));
          owned.forEach(option);
        }
        const builtIn = movies.filter(movie => !movie.selectable);
        if (builtIn.length) {
          options.appendChild(node('div', 'Steam clips · preview only', 'fw-movie-group'));
          builtIn.forEach(option);
        }
      });
    const owned = chosen?.source === 'Owned';
    const selection = status.selection || {};
    const inUse = chosen?.source !== 'Folder' && !selection.shuffle && (owned ? selection.id === chosen.item_id :
      selection.id === '0' && selection.path === (chosen?.steam_url || ''));
    const removable = !!chosen?.managed || owned && chosen.downloaded;
    const removing = removable && movieRemoveConfirm === chosen.id;
    const busy = !!movieBusy;
    actions(node('span', null, 'fw-spacer'),
      eyeButton(movieBusy === 'download' ? 'Downloading…' : owned && !chosen.downloaded ? 'Download and preview' : 'Preview video',
        () => useMovie(chosen, true), !chosen || busy),
      saveButton('Use this video at startup', () => useMovie(chosen, false),
        busy || !status.selection_available || (!!chosen && (!chosen.selectable || owned && !chosen.downloaded)) || inUse),
      removable ? trashButton(owned ? 'Remove download' : 'Remove video', async () => {
        await removeStartupMovie(chosen);
      }, busy, removing) : null);
    block(status.folder_error ? node('p', status.folder_error, 'fw-error') : null,
      status.owned_error ? node('p', status.owned_error, 'fw-muted') : null,
      movieBusy === 'download' ? node('p', 'Downloading from Steam…', 'fw-muted') : null,
      owned ? node('p', chosen.downloaded ? 'Downloaded from your Steam Points Shop items.' :
        'Owned on Steam. Preview downloads it; then save it for startup.', 'fw-muted') : null,
      node('p', 'Steam plays the saved video on its next start. 16:9 (1920 × 1080) fills the screen.', 'fw-muted'));
  }
  // Steam's headset keyboard in FrameWork's style and colours (framework/keyboard_theme.py). Each
  // colour follows the theme colour beside it until one is chosen; the key pointed at and the key
  // being pressed follow the keyboard's Highlight (KEYBOARD_FOLLOWS).
  const KEYBOARD_COLORS = {background:['Background','surface'], key:['Keys','surface-raised'], label:['Labels','text'],
    special:['Special keys','control'], highlight:['Highlight','accent'], active:['Toggled keys','selected'],
    hover:['Pointed-at key','accent'], pressed:['Pressed key','accent']};
  const KEYBOARD_FOLLOWS = {hover:'highlight', pressed:'highlight'};
  const KEYBOARD_STYLES = [['glow','Glow'],['flat','Flat'],['outline','Outline'],['raised','Raised']];
  function keyboardSettings() {
    const saved = snapshot.config.modules.customization?.keyboard || {};
    return {enabled:false, style:'glow', roundness:6, key_opacity:100, background_opacity:92, takeover:false, layout:'75', bracer_layout:'', size:100,
      ...saved, colors:{...(saved.colors || {})}};
  }
  function keyboardColor(overrides, role, theme) {
    const chosen = overrides[role] || theme['keyboard-' + role];
    if (chosen) return chosen;
    if (KEYBOARD_FOLLOWS[role]) return keyboardColor(overrides, KEYBOARD_FOLLOWS[role], theme);
    const source = KEYBOARD_COLORS[role][1];
    return theme[source] || THEME_DEFAULTS[source];
  }
  function activeKeyboardColor(keyboard, role) {
    const theme = snapshot.themes?.find(item => item.id === currentTheme())?.colors || {};
    return keyboardColor(keyboard.colors, role, theme);
  }
  // The preview's look, worked out as keyboard_theme.js does for Steam's keyboard.
  function keyboardLook(keyboard) {
    const color = role => activeKeyboardColor(keyboard, role);
    const rgba = (hex, alpha) => `rgba(${[1,3,5].map(i => parseInt(hex.slice(i, i + 2), 16)).join(',')},${alpha})`;
    const lum = hex => { const [r,g,b] = [1,3,5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255); return .2126 * r + .7152 * g + .0722 * b; };
    const hi = color('highlight'), label = color('label'), hover = color('hover'), pressed = color('pressed');
    const alpha = keyboard.key_opacity / 100 * (keyboard.style === 'outline' ? .3 : 1);
    const rest = {glow:`0 0 0 1px ${rgba(hi,.35)}, inset 0 0 6px ${rgba(hi,.18)}`, flat:'none',
      outline:`inset 0 0 0 1.5px ${rgba(label,.45)}`, raised:'inset 0 1px 0 rgba(255,255,255,.14), 0 2px 0 rgba(0,0,0,.5)'}[keyboard.style];
    const lit = c => ({glow:`0 0 10px ${rgba(c,.85)}, inset 0 0 8px ${rgba(c,.5)}`, flat:`inset 0 0 0 2px ${c}`,
      outline:`inset 0 0 0 2px ${c}, 0 0 8px ${rgba(c,.5)}`, raised:`inset 0 0 0 2px ${c}, 0 2px 0 rgba(0,0,0,.5)`}[keyboard.style]);
    const on = c => lum(c) > .55 ? '#000' : '#fff';
    return {'--kb-bg':rgba(color('background'), keyboard.background_opacity / 100), '--kb-key':rgba(color('key'), alpha),
      '--kb-special':rgba(color('special'), alpha), '--kb-active':rgba(color('active'), Math.max(alpha, .85)),
      '--kb-label':label, '--kb-hi':hover, '--kb-on-hi':on(hover), '--kb-pressed':pressed, '--kb-on-pressed':on(pressed),
      '--kb-radius':keyboard.roundness + 'px', '--kb-shadow':rest, '--kb-shadow-hi':lit(hover), '--kb-shadow-pressed':lit(pressed)};
  }
  function keyboardPreview(keyboard) {
    const preview = node('div', null, 'fw-kb-preview');
    preview.setAttribute('role', 'img');
    preview.setAttribute('aria-label', 'Keyboard preview');
    const rows = [[...'QWERTYUIOP'], [...'ASDFGHJKL'], [['Shift','active'], ...'ZXCVBNM', ['⌫','special']], [['Space','space']]];
    for (const row of rows) {
      const line = node('div', null, 'fw-kb-row');
      for (const key of row) {
        // F is pointed at, J pressed.
        const [text, kind] = Array.isArray(key) ? key : [key, key === 'F' ? 'focus' : key === 'J' ? 'pressed' : ''];
        line.appendChild(node('span', text, 'fw-kb-key' + (kind ? ' fw-kb-' + kind : '')));
      }
      preview.appendChild(line);
    }
    for (const [name, value] of Object.entries(keyboardLook(keyboard))) preview.style.setProperty(name, value);
    return preview;
  }
  // The FrameWork Keyboard's chosen layout (modules/customization/keyboard_layouts.json), drawn as
  // framework_keyboard.js draws it in the headset: keys placed in key units, in the keyboard's look.
  function layoutPreview(keyboard) {
    const catalog = snapshot.keyboard_layouts, layout = catalog?.layouts?.[keyboard.layout];
    if (!layout) return keyboardPreview(keyboard);
    const preview = node('div', null, 'fw-kb-preview'), grid = preview.appendChild(node('div', null, 'fw-kbl-grid'));
    preview.setAttribute('role', 'img');
    preview.setAttribute('aria-label', (catalog.names[keyboard.layout] || keyboard.layout) + ' keyboard preview');
    const placed = [];
    let y = 0, widest = 0;
    for (const row of layout.rows) {
      let x = 0;
      for (const item of Array.isArray(row) ? row : row.keys) {
        if (item && !Array.isArray(item) && typeof item === 'object') { x += item.gap; continue; }
        const [id, w = 1, h = 1] = Array.isArray(item) ? item : [item];
        placed.push([id, x, y, w, h]);
        x += w;
      }
      widest = Math.max(widest, x);
      y += 1 + (Array.isArray(row) ? 0 : row.gap_after || 0);
    }
    grid.style.aspectRatio = `${widest} / ${y}`;
    grid.style.setProperty('--kbl-units', widest);
    for (const [id, x, top, w, h] of placed) {
      const single = [...id].length === 1;
      const text = single ? id.toUpperCase() : catalog.labels[id] ?? id;
      // F is pointed at, J pressed (as on the simple preview).
      const kind = id === 'f' ? ' fw-kb-focus' : id === 'j' ? ' fw-kb-pressed' : single || /^KP_\d|^KP_Decimal$/.test(id) || id === 'Space' ? '' : ' fw-kb-special';
      const key = node('span', text, 'fw-kb-key fw-kbl-key' + kind);
      const gap = .08;
      Object.assign(key.style, {left:(x + gap / 2) / widest * 100 + '%', top:(top + gap / 2) / y * 100 + '%',
        width:(w - gap) / widest * 100 + '%', height:(h - gap) / y * 100 + '%'});
      if (text.length > 4) key.classList.add('fw-kbl-long');
      grid.appendChild(key);
    }
    for (const [name, value] of Object.entries(keyboardLook(keyboard))) preview.style.setProperty(name, value);
    return preview;
  }
  async function setKeyboard(changes) {
    const result = await request('set_keyboard_theme', {changes});
    if (result && Object.hasOwn(changes, 'takeover')) refreshControls();
    return result;
  }
  function renderKeyboardControls(keyboard = keyboardSettings()) {
    const catalog = snapshot.keyboard_layouts, status = controlsStatus?.framework_keyboard || customizationStatus?.framework_keyboard;
    const pair = panelControls(false), native = !!pair && typeof pair.wrist === 'function';
    const arms = [['primary', pair?.wristSettings], ['secondary', pair?.secondaryWristSettings]].filter(([, s]) => s);
    group('', () => {
      switchSetting('Use FrameWork Keyboard', keyboard.takeover, takeover => setKeyboard({takeover}),
        {hint:'Off: Steam Defaults', indicator:true});
      if (!keyboard.takeover) return;
      if (status?.wanted && !status.active && status.error && status.error !== 'waiting')
        block(node('p', "Using Steam's keyboard for now: " + status.error + '. FrameWork tries again by itself.', 'fw-muted'));
      if (catalog)
        setting('Layout', segmented('Keyboard layout', catalog.order.map(layout => [layout, catalog.names[layout]]), keyboard.layout,
          layout => setKeyboard({layout}), false, true), '', {stack:true});
      const size = typeof keyboard.size === 'number' ? keyboard.size : 100;
      setting('Size', slideControl('Keyboard size', 50, 200, 5, size, value => Math.round(value) + '%',
        value => setKeyboard({size:Math.round(value)})), 'Or drag the corner grip on the keyboard.', {stack:true});
      // Kept open: the pin under the keyboard sets the same (both Bracers share it).
      if (native && arms.length)
        switchSetting('Keep Keyboard Open', arms.some(([, s]) => s.keyboardKeep === true),
          keyboardKeep => { for (const [arm] of arms) pair.wrist({keyboardKeep, bracer:arm}); }, {hint:'Only its own close key closes it.'});
    });
  }
  // Your PC: both ways of typing across, here as well as on a controller or Bracer button.
  async function refreshPcKeyboards() {
    if (pcKeyboardsLoading) return;
    pcKeyboardsLoading = true;
    const reply = await call('pc_keyboard_status');
    pcKeyboardsLoading = false;
    pcKeyboards = reply.ok ? reply.value : {paired:false};
    render();
  }
  async function pcKeyboardRequest(act, arg) {
    const reply = await call(act, arg);
    if (!reply.ok) { setError(reply.error || 'Action failed'); return null; }
    error = '';
    if (reply.value?.paired !== undefined) pcKeyboards = reply.value;
    // Type on PC answers before the keyboard opens: its state is read again once it has.
    if (act === 'desktop_keyboard') setTimeout(refreshPcKeyboards, 800);
    render();
    return reply.value;
  }
  function renderPcKeyboards() {
    if (!pcKeyboards) { refreshPcKeyboards(); return; }
    const pc = pcKeyboards;
    if (!pc.paired) return;
    group('Your PC', () => {
      switchSetting('Type on PC', pc.type_on_pc, on => pcKeyboardRequest('desktop_keyboard', {on}),
        {hint:'The headset keyboard types on your PC.' + (keyboardSettings().takeover ? ' Its Type on key switches between the PC and the Frame.' : '')});
      if (pc.available) {
        switchSetting('PC Keyboard to Frame', pc.to_frame, on => pcKeyboardRequest('pc_keyboard_switch', {on}),
          {hint:pc.streaming ? `Your PC’s keyboard types here. ${pc.hotkey || 'Its hotkey'} on the PC gives it back. ` +
            'Clicking a text field on the PC opens Type on PC.' : 'While streaming from your PC.',
          disabled:!pc.streaming && !pc.to_frame, why:pc.text_fields_reason || ''});
        switchSetting('Keep on Frame', pc.keep, keep => pcKeyboardRequest('pc_keyboard_keep', {keep}),
          {hint:'Stays here through breaks until you give it back.'});
      }
      block(node('p', 'Controls can switch both from a button; the Bracer has one for PC Keyboard to Frame.', 'fw-muted'));
    });
  }
  function renderKeyboard() {
    const keyboard = keyboardSettings(), off = !keyboard.enabled;
    let preview = null;
    renderKeyboardControls(keyboard);
    renderPcKeyboards();
    group('Keyboard Appearance', () => {
      switchSetting(keyboard.takeover ? "Theme Steam's Keyboard" : 'Theme the Keyboard', keyboard.enabled, enabled => setKeyboard({enabled}),
        {hint:keyboard.takeover ? "Shown when FrameWork's keyboard can't be." : "Steam's headset keyboard in FrameWork's style and colors."});
      preview = keyboard.takeover ? layoutPreview(keyboard) : keyboardPreview(keyboard);
      block(preview, !keyboard.takeover && off ? node('p', 'A preview: switch one on to use it.', 'fw-muted') : null);
    });
    // The preview follows a slider as it moves; the keyboard itself once it is let go.
    const showOnPreview = name => value => {
      for (const [prop, css] of Object.entries(keyboardLook({...keyboard, [name]:value}))) preview?.style.setProperty(prop, css);
    };
    group('Style', () => {
      setting('Key Style', segmented('Key style', KEYBOARD_STYLES, keyboard.style, style => setKeyboard({style})));
      setting('Roundness', slideControl('Key roundness', 0, 16, 1, keyboard.roundness, value => value + ' px',
        roundness => setKeyboard({roundness}), false, showOnPreview('roundness')));
      setting('Key Opacity', slideControl('Key opacity', 20, 100, 5, keyboard.key_opacity, value => value + '%',
        key_opacity => setKeyboard({key_opacity}), false, showOnPreview('key_opacity')));
      setting('Background Opacity', slideControl('Background opacity', 0, 100, 5, keyboard.background_opacity,
        value => value + '%', background_opacity => setKeyboard({background_opacity}), false, showOnPreview('background_opacity')));
    });
    group('Colors', () => {
      const grid = node('div', null, 'fw-theme-colors'), swatches = {};
      for (const [role, [label, follows]] of Object.entries(KEYBOARD_COLORS)) {
        const pick = action(null, () => { keyboardColorKey = keyboardColorKey === role ? '' : role; render(); }, 'fw-theme-color');
        pick.setAttribute('aria-label', 'Pick keyboard ' + label.toLowerCase() + ' color');
        pick.setAttribute('aria-pressed', String(keyboardColorKey === role));
        const swatch = swatches[role] = node('span', null, 'fw-theme-swatch');
        swatch.style.backgroundColor = activeKeyboardColor(keyboard, role);
        const theme = snapshot.themes?.find(item => item.id === currentTheme());
        const followed = keyboard.colors[role] ? 'Your color' : theme?.colors?.['keyboard-' + role] ?
          theme.name + ' theme' : KEYBOARD_FOLLOWS[role] ?
          'As ' + KEYBOARD_COLORS[KEYBOARD_FOLLOWS[role]][0].toLowerCase() : 'Theme ' + (THEME_LABELS[follows] || follows).toLowerCase();
        append(pick, swatch, append(node('span', null, 'fw-kb-color-name'), node('span', label), node('span', followed, 'fw-muted')));
        grid.appendChild(pick);
      }
      block(grid);
      const role = keyboardColorKey;
      if (!KEYBOARD_COLORS[role]) return;
      const current = activeKeyboardColor(keyboard, role);
      const picker = node('div', null, 'fw-color-picker');
      const sample = node('span', null, 'fw-theme-swatch');
      sample.style.backgroundColor = current;
      picker.appendChild(append(node('div', null, 'fw-picker-head'),
        append(node('strong', KEYBOARD_COLORS[role][0] + ' color'), sample),
        ...[keyboard.colors[role] ? action(KEYBOARD_FOLLOWS[role] && !snapshot.themes?.find(item => item.id === currentTheme())?.colors?.['keyboard-' + role] ? 'Use Highlight' : 'Use Theme Color',
          () => setKeyboard({colors:{[role]:null}})) : null,
          action('Done', () => { keyboardColorKey = ''; render(); })].filter(Boolean)));
      const presets = node('div', null, 'fw-color-presets');
      for (const preset of ['#ffffff','#d4dbe2','#8a99a8','#303946','#000000','#151515',
        ...Array.from({length:12}, (_, index) => [30,58].map(light => hslToHex(index * 30, 85, light))).flat()]) {
        const choice = action(null, () => setKeyboard({colors:{[role]:preset}}), 'fw-color-choice');
        choice.style.backgroundColor = preset;
        choice.setAttribute('aria-label', 'Choose color ' + preset);
        choice.setAttribute('aria-pressed', String(current === preset));
        presets.appendChild(choice);
      }
      picker.appendChild(presets);
      // The sliders show the change on the preview as they move, and save it when let go.
      const values = hexToHsl(current), sliders = node('div', null, 'fw-color-sliders');
      for (const [index, label, max] of [[0,'Hue',360],[1,'Intensity',100],[2,'Brightness',100]]) {
        const range = node('input'); range.type = 'range'; range.min = 0; range.max = max;
        range.value = values[index]; range.setAttribute('aria-label', label);
        range.addEventListener('pointerdown', holdRender);
        range.addEventListener('input', () => {
          values[index] = Number(range.value);
          const next = hslToHex(...values);
          sample.style.backgroundColor = next; swatches[role].style.backgroundColor = next;
          const look = keyboardLook({...keyboard, colors:{...keyboard.colors, [role]:next}});
          for (const [name, value] of Object.entries(look)) preview.style.setProperty(name, value);
        });
        range.addEventListener('change', () => { releaseRender(); setKeyboard({colors:{[role]:hslToHex(...values)}}); });
        sliders.appendChild(append(node('label', null), node('span', label), range));
      }
      picker.appendChild(sliders);
      block(picker);
    });
  }
  function renderCustomization() {
    if (!customizationEnabled()) { renderKeyboardControls(); return; }
    const tab = subnav('customization', 'Customization sections',
      [['theme', 'Themes'], ['keyboard', 'Keyboard'], ['room', 'Room'], ['startup', 'Startup']], refreshCustomization);
    if (tab === 'theme') renderThemes();
    else if (tab === 'keyboard') renderKeyboard();
    else if (tab === 'room') renderAppearance();
    else {
      group('Startup Video', renderStartupVideos);
      group('Splash Screen', renderSplash);
    }
  }
  // Sizes as three S/M/L octagons, each drawn at its own size.
  function sizeControl(noun, current, pick, key, disabled = false) {
    const wrap = node('span', null, 'fw-size-choices');
    for (const [size, letter] of [['small','S'],['medium','M'],['large','L']]) {
      const choice = action(null, () => pick(size), 'fw-icon-size', disabled);
      choice.setAttribute('aria-label', `${size[0].toUpperCase() + size.slice(1)} ${noun}`);
      choice.setAttribute('aria-pressed', String(current === size));
      if (key) choice.dataset[key] = size;
      choice.appendChild(append(node('span', null, `fw-size-example fw-size-example-${size}`),
        node('span', letter, 'fw-size-example-label')));
      wrap.appendChild(choice);
    }
    return wrap;
  }
  // ── ui/16-settings.js ──
  // A list of on/off settings in two columns (modules, Command Bar items).
  function switchGrid(items) {
    const grid = node('div', null, 'fw-set-grid'), outer = content;
    content = grid;
    try { for (const [label, checked, apply, options] of items) switchSetting(label, checked, apply, options); }
    finally { content = outer; }
    return content.appendChild(grid);
  }
  // A switchGrid whose rows can be put in order while its lock is open (arrangeRows).
  // items: [id, label, checked, apply, options].
  function arrangeGrid(items, unlocked, save) {
    const grid = switchGrid(items.map(([, label, checked, apply, options]) => [label, checked, apply, options]));
    if (unlocked) arrangeRows(grid, [...grid.children], items.map(item => item[0]), save);
    return grid;
  }
  // Every reorderable list (Modules, Command Bar Items, Playspaces) with its lock open: a row drags to a
  // new place (or Alt+arrow keys move it on), and `save` is given the ids in their new order. A grid
  // drops before or after a row by its middle width; a `vertical` list by its middle height.
  function arrangeRows(list, rows, ids, save, vertical = false) {
    list.classList.add('fw-arranging');
    const clear = () => rows.forEach(row => row.classList.remove('fw-arrange-before', 'fw-arrange-after', 'fw-arrange-dragging'));
    const move = (id, to) => {
      const next = ids.filter(other => other !== id);
      next.splice(Math.max(0, Math.min(next.length, to)), 0, id);
      if (next.join() !== ids.join()) save(next);
    };
    rows.forEach((row, index) => {
      const id = ids[index];
      row.dataset.fwArrange = id; row.tabIndex = 0; row.title = 'Drag to reorder (or Alt+arrow keys)';
      row.addEventListener('keydown', event => {
        const step = {ArrowUp:-1, ArrowLeft:-1, ArrowDown:1, ArrowRight:1}[event.key];
        if (!event.altKey || !step) return;
        event.preventDefault(); move(id, index + step);
      });
      row.addEventListener('pointerdown', event => {
        if (event.button !== 0 || event.target?.closest?.('input')) return;
        arrangeDrag = {id, row, pointer:event.pointerId, x:event.clientX, y:event.clientY, moved:false, to:null};
        row.setPointerCapture?.(event.pointerId);
      });
      row.addEventListener('pointermove', event => {
        const drag = arrangeDrag;
        if (!drag || drag.row !== row || event.pointerId !== drag.pointer) return;
        if (!drag.moved) {
          if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 6) return;
          drag.moved = true; holdRender();
        }
        clear(); row.classList.add('fw-arrange-dragging');
        // Before the row under the pointer, or after it past its middle.
        const target = rows.find(other => {
          const r = other.getBoundingClientRect?.();
          return r && event.clientX >= r.left && event.clientX < r.right && event.clientY >= r.top && event.clientY < r.bottom;
        });
        drag.to = null;
        if (!target || target === row) return;
        const r = target.getBoundingClientRect();
        const after = vertical ? event.clientY >= r.top + r.height / 2 : event.clientX >= r.left + r.width / 2;
        target.classList.add(after ? 'fw-arrange-after' : 'fw-arrange-before');
        const at = rows.indexOf(target) + (after ? 1 : 0);
        drag.to = at > index ? at - 1 : at;
      });
      const end = (event, cancel) => {
        const drag = arrangeDrag;
        if (!drag || drag.row !== row || (event.pointerId != null && event.pointerId !== drag.pointer)) return;
        arrangeDrag = null; row.releasePointerCapture?.(drag.pointer); clear();
        if (!drag.moved) return;
        arrangeClickBlock = Date.now() + 400;   // the drag's release is not a tap on the switch
        releaseRender();
        if (!cancel && drag.to != null) move(id, drag.to);
      };
      row.addEventListener('pointerup', event => end(event, false));
      row.addEventListener('pointercancel', event => end(event, true));
      row.addEventListener('click', event => {
        if (Date.now() < arrangeClickBlock) { event.preventDefault(); event.stopPropagation?.(); }
      }, true);
    });
  }
  // An order saved from a list that shows only some of `full` (Record without Capture): the hidden
  // ones keep their places.
  function withHidden(shown, full) {
    const out = [...shown];
    full.forEach((id, n) => { if (!out.includes(id)) out.splice(Math.min(n, out.length), 0, id); });
    return out;
  }
  function arrangeLock(unlocked, label, toggle) {
    const lock = iconAction(unlocked ? 'unlock' : 'lock', (unlocked ? 'Lock ' : 'Unlock ') + label, toggle,
      'fw-state' + (unlocked ? '' : ' fw-on'));
    lock.setAttribute('aria-pressed', String(!unlocked));
    return lock;
  }
  // The paired PC's monitor capture service, asked through the Frame (Monitors' setup in the headset).
  let monitorService = null, monitorServiceBusy = false;
  async function refreshMonitorService() {
    if (monitorServiceBusy) return;
    monitorServiceBusy = true;
    const reply = await call('screens_service_status');
    monitorServiceBusy = false;
    monitorService = reply.ok ? reply.value : {error:reply.error || 'PC unavailable'};
    if (visible && (page === 'screens' || page === 'manage')) render();
  }
  async function setMonitorService(enabled) {
    if (monitorServiceBusy) return;
    monitorServiceBusy = true; render();
    const reply = await call('screens_service_enabled', {enabled});
    monitorServiceBusy = false;
    if (reply.ok) { monitorService = reply.value; error = ''; render(); }
    else setError(reply.error || 'PC monitor service could not be changed');
  }
  // Space between the active window and a panel or Command Bar docked beside or above it (cm).
  function gapSetting(key, label) {
    const value = typeof dock()[key] === 'number' ? dock()[key] : 3;
    const set = next => request('set_panel_gaps', {[key]:Math.round(Math.max(0, Math.min(15, next)) * 10) / 10});
    setting(label, stepControl(label, value.toFixed(1) + ' cm', () => set(value - 0.5), () => set(value + 0.5),
      {lessLabel:'smaller', moreLabel:'larger', canLess:value > 0, canMore:value < 15}));
  }
  // The Command Bar: its own feature (Settings → Command Bar in the headset; Systems → Bar on the
  // PC): on or off at the top, then as the Bracers' are, three tabs. Buttons: what it shows. Fit:
  // its sizes and where it docks. Behavior: how it shares the bar with Steam.
  function renderBarSettings(panelHost) {
    leadGroup('Command Bar', () => {
      switchSetting('Command Bar', stripEnabled(), enabled => request('set_module_enabled', {module_id:'control_strip', enabled}),
        {aria:'Enable Command Bar module', hint:'Status and quick controls above the panel.'});
    });
    if (!stripEnabled()) return;
    const section = subnav('bar', 'Command Bar sections', [['buttons', 'Buttons'], ['fit', 'Fit'], ['behavior', 'Behavior']]);
    if (section === 'behavior') {
      group('Steam’s Own Bar', () => switchSetting('Hide Migrated System Tools', snapshot.config.modules.control_strip?.hide_tray !== false,
        enabled => request('set_strip_hide_tray', {enabled}), {hint:"Hides Steam's own taskbar icons for the items the bar shows."}));
      return;
    }
    if (section === 'fit') {
      group('Sizes', () => {
        setting('Clock Size', sizeControl('clock', clockSize(), size => request('set_clock_size', {size}), 'fwClockSize'),
          '', {group:'Clock Size'});
        setting('Battery Size', sizeControl('battery', batterySize(), size => request('set_battery_size', {size}), 'fwBatterySize'),
          '', {group:'Battery Size'});
      });
      if (panelHost) renderBarDocking(panelHost);
      return;
    }
    // Cards ride on the bar's top edge; buttons sit along it. Each list in the bar's order, and with
    // the lock open, put in a new one.
    const lock = arrangeLock(barItemsUnlocked, 'Command Bar order', () => { barItemsUnlocked = !barItemsUnlocked; render(); });
    group('Command Bar Items', () => {
      const items = ids => ids.map(id => {
        const label = STRIP_ITEM_NAMES[id];
        return [id, label, stripItem(id), enabled => request('set_strip_item', {item:id, enabled}),
          {aria:`Show ${label} on the Command Bar`, data:{fwStripItem:id}, icon:id}];
      });
      block(node('div', 'Cards', 'fw-subhead'));
      arrangeGrid(items(stripOrder('cards')), barItemsUnlocked, order => request('set_strip_order', {kind:'cards', order}));
      block(node('div', 'Buttons', 'fw-subhead'));
      const buttons = stripOrder('buttons').filter(id => id !== 'record' || recordingEnabled());
      arrangeGrid(items(buttons), barItemsUnlocked,
        order => request('set_strip_order', {kind:'buttons', order:withHidden(order, stripOrder('buttons'))}));
    }, lock);
  }
  // The Command Bar's items: their names. Each one's icon is its ICONS entry, by the same id.
  const STRIP_ITEM_NAMES = {clock:'Clock', battery:'Battery', wifi:'Wi-Fi', bluetooth:'Bluetooth', airplane:'Airplane Mode',
    audio:'Audio', room_view:'Room View', playspace:'Playspace', streaming:'PC Streaming', record:'Record',
    notifications:'Notifications'};
  function renderBarDocking(native) {
    group('Docking', () => {
      gapSetting('bar_gap', 'Command Bar Gap');
      // A Command Bar docked above the window can span the window's whole width (room for more controls).
      const across = native.stripDock === 3;
      // A width dragged at the bar's right end is neither: Panel brings back the panel's width.
      const width = across ? 'window' : !native.stripSized ? 'panel' : '';
      setting('Command Bar Width', segmented('Command Bar Width', [
        ['panel', 'Panel', 'Command Bar as wide as the panel'],
        ['window', 'Window', 'Command Bar across the top of the window']], width,
        next => native.stripPlace?.(next === 'window' ? 3 : 1)), 'Window spans the top of the window while docked.');
      // The Command Bar's own button returns it too; this one is here in case the bar is out of reach.
      if (native.stripDetached && native.strip) actions(node('span', null, 'fw-spacer'),
        action('Reset Bar Position', () => native.strip(false)));
    });
  }
  // The Visor: FrameWork modules held in view (framework/visor.py). Its button chord turns
  // interaction on and off so a game keeps the controllers the rest of the time.
  const VISOR_PLACES = [['top-left','↖','Top left'],['top','↑','Top'],['top-right','↗','Top right'],
    ['left','←','Left'],null,['right','→','Right'],['bottom-left','↙','Bottom left'],['bottom','↓','Bottom'],
    ['bottom-right','↘','Bottom right']];
  // The Command Bar and the Panel mount in slots (top or bottom, left or right); the clock and
  // battery cards, shown while the Command Bar is not, go at any of eight places.
  const VISOR_ITEMS = [
    ['bar','Command Bar','The clock, battery and quick actions; grows away from its slot.',
      [['top','Top','Command Bar at the top of the view'],['bottom','Bottom','Command Bar at the bottom of the view']]],
    ['panel','Panel','The FrameWork button, which opens the Visor’s own Panel.',
      [['left','Left','Panel at the left of the view'],['right','Right','Panel at the right of the view']]],
    ['clock','Clock','The time, while the Command Bar is off the Visor.'],
    ['battery','Battery','The headset’s charge, while the Command Bar is off the Visor.'],
    ['diagnostics','Diagnostics','Frame rate and CPU and GPU frame times, as SteamVR’s graph shows them.'],
    ['system','System','The Frame’s CPU and GPU load, temperatures and memory.'],
    ['controllers','Controllers','Each controller’s battery.'],
    ['network','Network','Wi-Fi signal, band and speed, and PC streaming.'],
    ['notifications','Notifications','Steam’s latest notification, for 10 seconds when it arrives.'],
    ['recording','Recording','A red dot and the time while Capture records.']];
  const VISOR_SHOW = {always:'Always', armed:'Interacting', look:'Look'};
  // A module's row while it is on: where it is and when it shows.
  function visorSummary(current, slots) {
    const place = current.place === 'free' ? 'Free' : slots ? slots.find(s => s[0] === current.place)?.[1] :
      VISOR_PLACES.find(p => p?.[0] === current.place)?.[2];
    return [place, VISOR_SHOW[current.show || 'always'], (current.opacity ?? 100) < 100 ? current.opacity + '%' : '']
      .filter(Boolean).join(' · ');
  }
  // The eye tracking's state for Look modules (the native panel's report).
  let visorGazeElement = null;   // the Look line, kept current in place (liveLines)
  const VISOR_GAZE = {
    off:'Set a module’s Visible to Look to show it when you look into its zone.',
    waiting:'Waiting for eye tracking: it starts once the headset is on (Settings → General → Eye Tracking).',
    tracking:'Eye tracking is working.',
    unavailable:'Eye tracking is not available from SteamVR. Update SteamVR, then FrameWork.'};
  const VISOR_BUTTON_NAMES = {grip:'Grip', trigger:'Trigger', thumbstick:'Stick Click', bumper:'Bumper', a:'A', b:'B',
    x:'X', y:'Y', menu:'Menu', view:'View', dpad_up:'D-pad Up', dpad_down:'D-pad Down', dpad_left:'D-pad Left',
    dpad_right:'D-pad Right'};
  function visorButtonName(id) {
    const [hand, name] = id.split('.');
    const label = name === 'thumbstick' ? (hand === 'left' ? 'L3' : 'R3') : VISOR_BUTTON_NAMES[name] || name;
    return (hand === 'left' ? 'Left ' : 'Right ') + label;
  }
  function setVisor(changes) { return request('set_visor', {changes}); }
  // A module's place: a slot, or Free (kept where it is now, then moved by dragging).
  function setVisorPlace(item, place) {
    return setVisor({items:{[item]:place === 'free' ? {place, at:visorCurrentAt(snapshot.visor, item)} : {place}}});
  }
  function visorPlaces(item, current, disabled = false) {
    const grid = node('div', null, 'fw-visor-places');
    grid.setAttribute('role', 'group'); grid.setAttribute('aria-label', 'Visor place for ' + item);
    // The middle of the grid: Free.
    for (const place of VISOR_PLACES.map(p => p || ['free', '✥', 'Free: where you put it'])) {
      const [value, arrow, label] = place, chosen = value === current.place;
      const btn = action(arrow, () => { if (!chosen) setVisorPlace(item, value); }, chosen ? 'fw-on' : '', disabled);
      btn.setAttribute('aria-label', label); btn.setAttribute('aria-pressed', String(chosen));
      grid.appendChild(btn);
    }
    return grid;
  }
  let bindingChord = false;
  async function bindVisorChord() {
    if (bindingChord) return;
    bindingChord = true; render();
    const result = await call('visor_bind_chord', {}, 20000);
    bindingChord = false;
    if (!visible || page !== 'manage' || stopped ||
        (desktopControls ? desktopPanelSetup : pageTabs.manage === 'systems' && pageTabs.systems) !== 'visor') return;
    if (!result.ok) { setError(/unknown action/i.test(result.error || '') ?
      'Update FrameWork on the Frame to bind a controller chord.' : result.error || 'Could not read the controllers'); return; }
    await setVisor({chord:{buttons:result.value}});
  }
  function renderVisorSettings() {
    const visor = snapshot?.visor;
    if (!visor) { statusBanner('off', 'Visor unavailable', 'Update FrameWork on the Frame to use the Visor.'); return; }
    const off = !visor.enabled, chord = visor.chord || {buttons:[], hold_ms:2000};
    // On or off at the top; then, as the Bracers' are, three tabs. Modules: what it shows and
    // where. Fit: how far out and how wide. Behavior: the chord that turns interaction on, and Look.
    leadGroup('Visor', () => {
      switchSetting('Visor', visor.enabled, enabled => setVisor({enabled}), {aria:'Visor',
        hint:'FrameWork held in view. Hold the button chord (under Behavior) to use it.'});
      if (!off && visor.armed) block(node('p', 'Interaction is on now.', 'fw-muted'));
    });
    if (off) return;   // its settings show once it is on
    const section = subnav('visor', 'Visor sections', [['modules', 'Modules'], ['fit', 'Fit'], ['behavior', 'Behavior']]);
    if (section === 'fit') {
      group('Placement', () => {
        setting('Distance', slideControl('Visor distance', 0.5, 2, 0.1, visor.distance, value => value.toFixed(1) + ' m',
          distance => setVisor({distance}), off));
      });
    }
    if (section === 'fit') group('Visor Edges', () => {
      const edges = visor.edges || {side:30, top:20, bottom:20};
      const degrees = value => value + '°';
      setting('Sides', slideControl('Visor side edges', 10, 60, 1, edges.side ?? 30, degrees,
        side => setVisor({edges:{side}}), off));
      setting('Top', slideControl('Visor top edge', 5, 50, 1, edges.top ?? 20, degrees,
        top => setVisor({edges:{top}}), off));
      setting('Bottom', slideControl('Visor bottom edge', 5, 50, 1, edges.bottom ?? 20, degrees,
        bottom => setVisor({edges:{bottom}}), off));
    }, 'Degrees from the middle of view');
    if (section === 'fit') return;
    const looks = VISOR_ITEMS.some(([item]) => visor.items?.[item]?.on !== false && visor.items?.[item]?.show === 'look');
    if (section === 'behavior') group('Look', () => {
      const look = visor.look || {dwell_ms:300, linger_ms:1500};
      // Kept up to date in place as the eyes move (liveLines): the gaze is not a reason to redraw.
      visorGazeElement = node('p', VISOR_GAZE[looks ? (visor.gaze || 'waiting') : 'off'], visor.gaze === 'unavailable' && looks ? 'fw-error' : 'fw-muted');
      visorGazeElement.dataset.fwLooks = String(looks);
      block(visorGazeElement);
      // Calibration: targets in the headset to look at in turn; the fit corrects every look after.
      const progress = visor.calibration, fitted = !!look.calibration, running = progress?.state === 'running';
      const calibrate = action(running ? 'Cancel' : fitted ? 'Calibrate Again' : 'Calibrate',
        () => request('visor_calibrate', {on:!running}), running ? '' : 'fw-on', off && !running);
      calibrate.setAttribute('aria-label', running ? 'Cancel the eye tracking calibration' : 'Calibrate eye tracking');
      // The quick check: five targets, for how the headset sits now (kept on top of the calibration).
      const check = running ? null : action('Quick Check', () => request('visor_calibrate', {on:true, quick:true}), '', off);
      if (check) check.setAttribute('aria-label', 'Quick check of the eye tracking');
      // Reset forgets the calibration: a second, red press confirms it (as other resets do).
      const reset = fitted && !running ? action(visorResetConfirm ? 'Confirm Reset' : 'Reset', () => {
        if (!visorResetConfirm) { visorResetConfirm = true; render(); return; }
        visorResetConfirm = false; setVisor({look:{calibration:null}});
      }, visorResetConfirm ? 'fw-danger' : '', off) : null;
      if (reset) reset.setAttribute('aria-label', visorResetConfirm ? 'Confirm: reset the eye tracking calibration' : 'Reset the eye tracking calibration');
      const cancelReset = reset && visorResetConfirm ? action('Cancel', () => { visorResetConfirm = false; render(); }) : null;
      const quick = progress?.check === true, of = progress?.of ?? (quick ? 5 : 25);
      const drift = look.calibration?.drift;
      // Its state beside the title; what happened, under it, only when there is something to say.
      const state = running ? `${Math.min((progress.step ?? 0) + 1, of)} of ${of}` : progress?.state === 'failed' ? 'Failed' :
        fitted ? 'Calibrated' : 'Not calibrated';
      const detail = running ? 'Look at each target until it moves.' :
        progress?.state === 'failed' ? (quick ? 'Quick check failed: ' : 'Calibration failed: ') + (progress.reason || 'try again') + '.' :
        progress?.state === 'done' && quick && fitted ? `Checked: looks were off by ${progress.before}° on average, now ${progress.after}°.` :
        progress?.state === 'done' && fitted ? `${progress.curved ? 'Fitted to every target: l' : 'L'}ooks were off by ` +
          `${progress.before}° on average, now ${progress.after}° (on targets left out of the fit).` :
        fitted && drift ? `Checked: turned ${drift.roll}°, moved ${drift.x}° and ${drift.y}°.` : '';
      const calibration = setting('Calibration', line(calibrate, ...[check, reset, cancelReset].filter(Boolean)), detail, {stack:true});
      const stateMark = node('span', state, 'fw-set-state' + (fitted && !running && progress?.state !== 'failed' ? ' fw-good' :
        progress?.state === 'failed' ? ' fw-bad' : ''));
      stateMark.setAttribute('role', 'status');
      calibration.children[0].children[0].appendChild(stateMark);   // (the row's text, then its label)
      if (!running) {
        calibration.children[0].appendChild(node('span', 'Calibrate: 25 targets, about 45 s.', 'fw-set-hint'));
        calibration.children[0].appendChild(node('span', 'Quick Check: 5 targets, after putting the headset on.', 'fw-set-hint'));
      }
      // The gaze ring: where the Visor sees you look, and how much a look forgives.
      setting('Gaze Ring', slideControl('Gaze ring size', 0, 15, 1, look.ring ?? 3, value => value === 0 ? 'Point' : value + '°',
        ring => setVisor({look:{ring}}), off),
        'A larger ring shows Look modules more easily.');
      setting('Show Ring', segmented('Show the gaze ring', [['moving','Moving','While Move Modules is on'],['always','Always'],
        ['never','Never']], look.ring_show || 'moving', ring_show => setVisor({look:{ring_show}}), off),
        'Always: shows where you look, to check the tracking.');
      setting('Look For', slideControl('Look time', 0, 2, 0.1, (look.dwell_ms ?? 300) / 1000,
        value => value === 0 ? 'Instant' : value.toFixed(1) + ' s', value => setVisor({look:{dwell_ms:Math.round(value * 10) * 100}}), off),
        'How long a look takes to show a module.');
      setting('Stays For', slideControl('Stay time after looking away', 0, 10, 0.5, (look.linger_ms ?? 1500) / 1000,
        value => value.toFixed(1) + ' s', value => setVisor({look:{linger_ms:Math.round(value * 10) * 100}}), off),
        'How long it stays after you look away.');
    });
    if (section === 'behavior') group('Button Chord', () => {
      setting('Buttons', action(bindingChord ? 'Listening…' : 'Bind', bindVisorChord, '', off || frameOffline || bindingChord),
        bindingChord ? 'Press the controller buttons together, then release them.' :
        (chord.buttons || []).map(visorButtonName).join(' + '));
      setting('Hold For', slideControl('Chord hold time', 0, 5, 0.1, (chord.hold_ms ?? 2000) / 1000,
        value => value === 0 ? 'Instant' : value.toFixed(1) + ' s', value => setVisor({chord:{hold_ms:Math.round(value * 10) * 100}}), off),
        'Instant: on as soon as every button is down.');
      setting('Turn Off After', slideControl('Turn interaction off after', 0, 120, 5, visor.idle_seconds ?? 20,
        value => value === 0 ? 'Never' : value + ' s', idle_seconds => setVisor({idle_seconds}), off),
        'Unused this long, the controllers go back to the game.');
    }, 'Turns interaction on and off');
    if (section === 'behavior') return;
    // Every module as one row (its switch, and what it shows when on); its options open under it
    // with the chevron left of its name (as the Dashboard's cards fold). They start folded, and stay
    // as they were left (on this device); switching a module on opens it.
    group('Modules', () => {
      // Moving modules: the lock (in the PC app, the one in the VR Preview's header).
      if (!desktopControls) setting('Move Modules', editLock(visor.unlocked === true, 'Visor modules',
        () => request('visor_unlock', {on:visor.unlocked !== true}), off), 'Unlock to show every module: point at one, hold the trigger and move it.');
      for (const [item, label, hint, slots] of VISOR_ITEMS) {
        // (An older FrameWork on the Frame has no such card.)
        if (VISOR_CARDS.includes(item) && !visor.items?.[item]) continue;
        const current = visor.items?.[item] || {}, on = current.on !== false, open = on && expandedCards.has('visor:' + item);
        const toggle = switchInput(on, 'Show ' + label + ' on the Visor');
        toggle.disabled = off;
        toggle.addEventListener('change', () => {
          toggle.disabled = true;
          if (toggle.checked) setExpanded('visor:' + item, true);
          setVisor({items:{[item]:{on:toggle.checked}}});
        });
        const row = setting(label, toggle, on ? visorSummary(current, slots) : hint, {cls:'fw-visor-module'});
        row.dataset.fwVisorModule = item;
        if (on) {
          settingDisclosure(row, label + ' options', open, () => { setExpanded('visor:' + item, !open); render(); });
        } else row.insertBefore(node('span', null, 'fw-fold fw-fold-none'), row.children[0]);
        if (open) {
          const sub = node('div', null, 'fw-subsettings'), outer = content;
          content.appendChild(sub); content = sub;
          try { visorModuleOptions(item, label, current, slots, off); } finally { content = outer; }
        }
      }
    });
  }
  // A module's options: where it is, when it shows, its look zone (on Look), the Panel's own, opacity.
  function visorModuleOptions(item, label, current, slots, off) {
    if (item !== 'bar' && item !== 'panel') block(node('p', VISOR_ITEMS.find(i => i[0] === item)[2], 'fw-muted'));
    const freeHint = current.place === 'free' ? `Free, at ${visorDegrees(current.at?.x)}°, ${visorDegrees(current.at?.y)}°. ` +
      (desktopControls ? 'Drag it on the map.' : 'Move it with Move Modules.') : '';
    if (slots) setting('Slot', segmented(label + ' slot', [...slots, ['free', 'Free', label + ' where you put it']], current.place,
      place => setVisorPlace(item, place), off), freeHint);
    else setting('Place', visorPlaces(item, current, off), freeHint || 'The middle is Free.');
    setting('Visible', segmented(label + ' visible', [['always','Always'],['armed','Interacting'],
      ['look','Look','Shown when you look toward it']], current.show || 'always', show => setVisor({items:{[item]:{show}}}), off),
      'Look: when you look toward it, and while interacting.');
    if (current.show === 'look') {
      // The same reach on every side (an older, uneven zone reads as its widest side).
      const reach = Math.max(...Object.values({left:6, right:6, up:6, down:6, ...(current.zone || {})}));
      setting('Look Zone', slideControl(label + ' look zone', 0, VISOR_ZONE_LIMIT, 1, reach,
        value => value + '°', value => setVisor({items:{[item]:{zone:{left:value, right:value, up:value, down:value}}}}), off),
        'How far round it a look counts, on every side.' + (desktopControls ? ' Drag its edge on the map.' : ''));
    }
    if (item === 'panel') {
      // Where the open Panel stands: beside its button, or where it was moved on its own.
      const openAt = current.open_at;
      const beside = action('Beside the Button', () => setVisor({items:{panel:{open_at:null}}}), '', off || !openAt);
      beside.setAttribute('aria-label', 'Open the Visor\'s Panel beside its button again');
      setting('Panel Place', beside, openAt ? `Moved: opens at ${visorDegrees(openAt.x)}°, ${visorDegrees(openAt.y)}°.` :
        'Beside its button. Drag the open Panel’s grip to move it.');
      // Which way the Visor's Panel opens from its button (or from where it was moved): across and up or down.
      const expand = {x:'auto', y:'auto', ...(current.expand || {})};
      setting('Opens Across', segmented('Panel opens across', [['auto','Auto','Toward the middle of the view'],
        ['left','Left'],['right','Right']], expand.x, x => setVisor({items:{panel:{expand:{x}}}}), off),
        'Auto: toward the middle of the view.');
      setting('Opens Up or Down', segmented('Panel opens up or down', [['auto','Auto','Up below the middle of the view, else down'],
        ['down','Down'],['up','Up']], expand.y, y => setVisor({items:{panel:{expand:{y}}}}), off),
        'Auto: up when the button is low in view.');
    }
    setting('Opacity', slideControl(label + ' opacity', 20, 100, 5, current.opacity ?? 100, value => value + '%',
      opacity => setVisor({items:{[item]:{opacity}}}), off));
  }
  // Frame Controls → Visor, its VR Preview: a map of the wearer's view as the headset draws it,
  // on the Visor's plane a metre out (flat, so the edges' frame is the rectangle the headset shows,
  // and straight lines stay straight). Everything is placed as native/overlay/visor.hpp places it,
  // at a metre (the Visor scales with its distance, so the picture is the same at any): slots with
  // outer edges on the edges, rows growing inward, free modules at their `at`, each surface turned
  // to face the eye. The Look modules' zones are drawn as the headset tests them. Dragging a
  // module places it freely; dragging a zone's side sets how far it reaches.
  // (As native/overlay/visor.hpp sizes them: metres at a metre.)
  const VISOR_SIZES = {panel:[0.07, 0.07], clock:[0.12, 0.048], battery:[0.10, 0.048], bar:[0.30, 0.05],
    diagnostics:[0.22, 0.13], system:[0.17, 0.075], controllers:[0.15, 0.048], network:[0.17, 0.06], notifications:[0.24, 0.06],
    recording:[0.12, 0.048]};
  const VISOR_CARDS = ['diagnostics', 'system', 'controllers', 'network', 'notifications', 'recording'];
  const VISOR_SHOW_NAMES = {always:'Always', armed:'Interacting', look:'Look'};
  const VISOR_UNIT = 100;                        // map units for a metre on the plane
  const VISOR_MARGIN = 0.14;                     // the map shows this much (metres on the plane) round the edges
  const VISOR_ZONE_LIMIT = 30;
  let visorDrag = null;                          // a module, or a zone's side, being dragged on the map
  // The PC's monitors docked on the Visor, shown (and placed) on the map: read every few seconds
  // while it shows.
  let visorScreens = null, visorScreensAt = 0, visorScreensLoading = false;
  const visorMonitors = status => (status?.settings?.screens || []).filter(s => s.mount === 'visor' && s.mount_at && -s.mount_at.z > 0.05);
  async function refreshVisorScreens() {
    if (visorScreensLoading || typeof screensEnabled !== 'function' || !screensEnabled()) return;
    visorScreensLoading = true;
    const reply = await call('screens_status');
    visorScreensLoading = false; visorScreensAt = Date.now();
    if (!reply.ok) return;
    const before = JSON.stringify(visorMonitors(visorScreens));
    visorScreens = reply.value;
    if (JSON.stringify(visorMonitors(visorScreens)) !== before && visible && page === 'visor' && !visorDrag) render();
  }
  // A free module's place as shown: to a tenth of a degree.
  const visorDegrees = value => Math.round((Number(value) || 0) * 10) / 10 || 0;
  const visorDeg = radians => radians * 180 / Math.PI, visorTan = degrees => Math.tan(degrees * Math.PI / 180);
  // How far from the middle a surface `size` across stands for its outer edge to be on the edge
  // at `edgeTan` (it faces the eye): as the headset works it out.
  function visorInside(edgeTan, size) {
    const edge = Math.atan(edgeTan);
    let centre = edge;
    for (let i = 0; i < 4; ++i) centre = edge - Math.atan(size / 2 * Math.cos(centre));
    return Math.max(0, Math.tan(centre));
  }
  // The corners, seen from the eye on the plane, of a surface w x h centred at (x, y) on it and
  // turned to face the eye.
  function visorCorners(x, y, w, h) {
    const len = Math.hypot(x, y, 1), z = [-x / len, -y / len, 1 / len];
    const across = Math.hypot(z[2], z[0]), ax = [z[2] / across, 0, -z[0] / across];
    const ay = [z[1] * ax[2] - z[2] * ax[1], z[2] * ax[0] - z[0] * ax[2], z[0] * ax[1] - z[1] * ax[0]];
    return [[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]].map(([i, j]) => {
      const p = [x + ax[0] * w * i + ay[0] * h * j, y + ax[1] * w * i + ay[1] * h * j, -1 + ax[2] * w * i + ay[2] * h * j];
      return [p[0] / -p[2], p[1] / -p[2]];
    });
  }
  // What the eye sees of a surface at (x, y): its extent on the plane [left, right, bottom, top].
  function visorSeen(x, y, w, h) {
    const c = visorCorners(x, y, w, h), xs = c.map(p => p[0]), ys = c.map(p => p[1]);
    return [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  }
  // Moved until what the eye sees of it is inside the edges, on the one it is held by (`sx`: -1
  // left, 1 right; `sy`: -1 bottom, 1 top): the headset's fit().
  function visorOnEdge(lo, hi, s, low, high) {
    return s > 0 ? high - hi : s < 0 ? -low - lo : hi > high ? high - hi : lo < -low ? -low - lo : 0;
  }
  function visorFit(x, y, w, h, sx, sy, tans) {
    for (let k = 0; k < 6; ++k) {
      const [x0, x1, y0, y1] = visorSeen(x, y, w, h);
      const dx = visorOnEdge(x0, x1, sx, tans.side, tans.side), dy = visorOnEdge(y0, y1, sy, tans.bottom, tans.top);
      if (Math.abs(dx) < 1e-6 && Math.abs(dy) < 1e-6) break;
      x += dx; y += dy;
    }
    return [x, y];
  }
  // A free module's `at` (degrees) kept so it stays inside the edges for its size (w x h metres
  // at a metre). The Command Bar's `at` is its held edge: its top above the middle, else its bottom.
  function visorClampAt(item, w, h, x, y, edges) {
    const across = Math.max(0, edges.side - visorDeg(Math.atan(w / 2)));
    const hh = visorDeg(Math.atan(h / 2));
    const up = item === 'bar' ? edges.top : Math.max(0, edges.top - hh);
    const down = item === 'bar' ? edges.bottom : Math.max(0, edges.bottom - hh);
    return [Math.min(across, Math.max(-across, x)), Math.min(up, Math.max(-down, y))];
  }
  // A free module's centre on the plane for its `at`.
  function visorFreeCentre(item, w, h, at) {
    const y = visorTan(at[1]);
    return [visorTan(at[0]), item === 'bar' ? y + (at[1] >= 0 ? -h / 2 : h / 2) : y];
  }
  function visorBox(item, x, y, w, h, place) {
    const corners = visorCorners(x, y, w, h), xs = corners.map(c => c[0]), ys = corners.map(c => c[1]);
    const held = item === 'bar' ? y + (y >= 0 ? h / 2 : -h / 2) : y;
    return {item, x, y, w, h, place, corners, box:[Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)],
      at:[visorDeg(Math.atan(x)), visorDeg(Math.atan(held))]};
  }
  // Where each module stands (or would, when shown), as the headset's layout(true).
  function visorMapLayout(visor) {
    const edges = {side:30, top:20, bottom:20, ...(visor.edges || {})}, items = visor.items || {};
    const tans = {side:visorTan(edges.side), top:visorTan(edges.top), bottom:visorTan(edges.bottom)};
    const on = item => items[item] && items[item].on !== false;
    const free = item => items[item]?.place === 'free';
    const size = item => item === 'bar' && Array.isArray(visor.bar_size) ? visor.bar_size : VISOR_SIZES[item];
    const freeBox = (item, w, h) => {
      const at = items[item].at || {x:0, y:0};
      const [x, y] = visorFit(...visorFreeCentre(item, w, h, visorClampAt(item, w, h, at.x, at.y, edges)), w, h, 0, 0, tans);
      return visorBox(item, x, y, w, h, 'free');
    };
    // The clock and battery ride in the Command Bar while it is on; cards only without it.
    const barOn = on('bar'), boxes = [];
    if (barOn) {
      const [w, h] = size('bar'), low = items.bar.place === 'bottom';
      const [x, y] = visorFit(0, low ? -visorInside(tans.bottom, h) : visorInside(tans.top, h), w, h, 0, low ? -1 : 1, tans);
      boxes.push(free('bar') ? freeBox('bar', w, h) : visorBox('bar', x, y, w, h, low ? 'bottom' : 'top'));
    }
    const parts = [['panel', on('panel')], ['clock', !barOn && on('clock')], ['battery', !barOn && on('battery')],
      ...VISOR_CARDS.map(card => [card, on(card)])];
    for (const [place] of VISOR_PLACES.filter(Boolean)) {
      const row = parts.filter(([item, shown]) => shown && !free(item) && items[item].place === place).map(([item]) => item);
      if (!row.length) continue;
      const gap = 0.015, total = row.reduce((sum, item) => sum + size(item)[0] + gap, -gap);
      const side = place.endsWith('right') ? 1 : place.endsWith('left') ? -1 : 0;
      let cursor = side * visorInside(tans.side, total) - total / 2;
      const sy = place.startsWith('top') ? 1 : place.startsWith('bottom') ? -1 : 0;
      const at = row.map(item => {
        const [w, h] = size(item), x = cursor + w / 2;
        cursor += w + gap;
        return [x, sy > 0 ? visorInside(tans.top, h) : sy < 0 ? -visorInside(tans.bottom, h) : 0];
      });
      // Then as the eye sees them: the row's outer end on the side edge, each card on its edge.
      for (let k = 0; k < 6; ++k) {
        // Side by side as seen, the gap between them (as seen at a metre) kept.
        for (let n = 1; n < row.length; ++n) {
          const left = visorSeen(...at[n - 1], ...size(row[n - 1]))[1], own = visorSeen(...at[n], ...size(row[n]))[0];
          at[n][0] += Math.tan(Math.atan(left) + Math.atan(gap)) - own;
        }
        let lo = Infinity, hi = -Infinity;
        row.forEach((item, n) => {
          const [x0, x1, y0, y1] = visorSeen(...at[n], ...size(item));
          lo = Math.min(lo, x0); hi = Math.max(hi, x1);
          at[n][1] += visorOnEdge(y0, y1, sy, tans.bottom, tans.top);
        });
        const dx = visorOnEdge(lo, hi, side, tans.side, tans.side);
        for (const a of at) a[0] += dx;
      }
      row.forEach((item, n) => boxes.push(visorBox(item, ...at[n], ...size(item), place)));
    }
    for (const [item, shown] of parts) if (shown && free(item)) boxes.push(freeBox(item, ...size(item)));
    return {edges, tans, boxes};
  }
  // A Look module's zone on the plane: its area grown by its zone's degrees, within the edges.
  function visorZone(box, zone, tans) {
    const grow = (at, degrees) => Math.tan(Math.max(-1.4, Math.min(1.4, Math.atan(at) + degrees * Math.PI / 180)));
    const z = {left:6, right:6, up:6, down:6, ...(zone || {})};
    const [x0, x1, y0, y1] = box.box;
    return [Math.max(-tans.side, grow(x0, -z.left)), Math.min(tans.side, grow(x1, z.right)),
            Math.max(-tans.bottom, grow(y0, -z.down)), Math.min(tans.top, grow(y1, z.up))];
  }
  // Where a module is now, as a free `at` (degrees, a tenth's precision): choosing Free keeps it there.
  function visorCurrentAt(visor, item) {
    const box = visorMapLayout(visor).boxes.find(b => b.item === item);
    const round = v => Math.round(v * 10) / 10 || 0;
    return box ? {x:round(box.at[0]), y:round(box.at[1])} : {x:0, y:0};
  }
  // A module's picture as native/overlay/visor.hpp draws it, in its own pixels (2000 a metre, as
  // the headset's cards are drawn): readings this page has (the time, the headset's battery) as
  // they are, the others as the headset shows them before its first reading.
  const VISOR_PX = 2000;
  function visorFaceMatrix(corners, w, h) {
    // The picture's corners onto the surface's (top left, top right, bottom left) on the map.
    const U = VISOR_UNIT, [bl, , tr, tl] = corners.map(([x, y]) => [x * U, -y * U]);
    const pw = w * VISOR_PX, ph = h * VISOR_PX, f = v => v.toFixed(4);
    return `matrix(${f((tr[0] - tl[0]) / pw)} ${f((tr[1] - tl[1]) / pw)} ${f((bl[0] - tl[0]) / ph)} ${f((bl[1] - tl[1]) / ph)} ${f(tl[0])} ${f(tl[1])})`;
  }
  function visorFace(item, w, h) {
    const pw = w * VISOR_PX, ph = h * VISOR_PX, g = svgNode('g', {class:'fw-visor-face'});
    const text = (x, y, value, size, attributes = {}) => {
      const t = svgNode('text', {x, y, 'font-size':size, 'font-weight':700, fill:'var(--fw-text)',
        'dominant-baseline':'central', ...attributes});
      t.textContent = value;
      return g.appendChild(t);
    };
    const dim = {'fill-opacity':0.67}, none = '–';
    const battery = (x, y, bw, bh, percent) => {
      const line = bh > 30 ? 4 : 3, gap = line + 1;
      append(g, svgNode('rect', {x, y, width:bw, height:bh, rx:bh / 6, fill:'none', stroke:'var(--fw-text)', 'stroke-width':line}),
        svgNode('rect', {x:x + bw + 2, y:y + bh / 2 - bh / 5, width:bh / 6, height:bh * 2 / 5, fill:'var(--fw-text)'}));
      if (percent >= 0) g.appendChild(svgNode('rect', {x:x + gap, y:y + gap, width:(bw - 2 * gap) * Math.min(100, percent) / 100,
        height:bh - 2 * gap, rx:3, fill:percent < 20 ? '#ffb020' : 'var(--fw-accent-blue)'}));
    };
    const card = () => g.appendChild(svgNode('rect', {x:3, y:3, width:pw - 6, height:ph - 6, rx:Math.min(ph * 0.32, 30),
      fill:'var(--fw-surface)', 'fill-opacity':0.92, stroke:'var(--fw-border)', 'stroke-width':2}));
    const nested = (svg, x, y, size) => {
      for (const [key, value] of Object.entries({x, y, width:size, height:size})) svg.setAttribute(key, String(value));
      return g.appendChild(svg);
    };
    const charge = stripStatus?.battery?.percent;
    const percent = typeof charge === 'number' ? Math.round(charge) : -1;
    if (item === 'panel') {
      // The FrameWork button: FrameWork's icon, as on the Bracer.
      nested(frameworkGlyph(), pw * 0.06, ph * 0.06, pw * 0.88);
    } else if (item === 'bar') {
      // The Command Bar: its clock, its buttons and the battery, as the panel's bar shows them.
      card();
      const time = stripItem('clock') ? clockText() : '';
      if (time) text(ph * 0.4, ph / 2, time, ph * 0.42, {fill:'var(--fw-accent)'});
      const right = stripItem('battery') ? pw - ph * 0.4 : pw - ph * 0.3;
      if (stripItem('battery')) {
        text(right, ph / 2, percent >= 0 ? percent + '%' : none, ph * 0.36, {'text-anchor':'end', fill:'var(--fw-accent)'});
        battery(right - ph * 1.65, ph * 0.34, ph * 0.5, ph * 0.32, percent);
      }
      // Its buttons' icons (PC Streaming's is Steam's own, left out here).
      const drawn = ['wifi', 'bluetooth', 'airplane', 'audio', 'room_view', 'playspace', 'record', 'notifications'];
      const kinds = stripOrder('buttons').filter(key => drawn.includes(key) && stripItem(key) && (key !== 'record' || recordingEnabled()));
      const size = ph * 0.66, from = time ? ph * 0.4 + time.length * ph * 0.25 : ph * 0.3;
      const room = (stripItem('battery') ? right - ph * 1.9 : right) - from;
      const shown = kinds.slice(0, Math.max(0, Math.floor(room / (size * 1.12))));
      const start = from + (room - shown.length * size * 1.12) / 2;
      shown.forEach((kind, n) => nested(glyph(kind), start + n * size * 1.12, (ph - size) / 2, size));
    } else if (item === 'clock') {
      card();
      text(pw / 2, ph / 2, clockText().replace(/\s*[AP]\.?M\.?$/i, ''), 48, {'text-anchor':'middle'});
    } else if (item === 'battery') {
      card();
      battery(26, 30, 56, 36, percent);
      text(96, ph / 2, percent >= 0 ? percent + '%' : none, 38);
    } else if (item === 'controllers') {
      card();
      [['L', 22], ['R', 162]].forEach(([hand, x]) => {
        text(x, ph / 2, hand, 28, dim);
        battery(x + 28, 36, 40, 24, -1);
        text(x + 76, ph / 2, none, 28);
      });
    } else if (item === 'network') {
      card();
      for (let b = 0; b < 4; ++b) g.appendChild(svgNode('rect', {x:24 + b * 14, y:70 - (b + 1) * 12, width:9, height:(b + 1) * 12,
        rx:2, fill:'var(--fw-text)', 'fill-opacity':0.24}));
      text(96, 30, none + ' dBm', 28);
      text(24, 92, 'Wi-Fi and PC streaming', 24, {...dim, 'font-weight':400});
    } else if (item === 'system') {
      card();
      [['CPU', 34], ['GPU', 74], ['RAM', 114]].forEach(([name, y]) => {
        text(24, y, name, 26, dim);
        text(100, y, none, 30);
        if (name !== 'RAM') text(320, y, none, 30, {'text-anchor':'end'});
      });
    } else if (item === 'diagnostics') {
      card();
      text(24, 36, none, 40);
      text(24, 66, 'fps', 22, dim);
      [['CPU', 27], ['GPU', 57]].forEach(([name, y]) => { text(196, y, name, 24, dim); text(pw - 24, y, none + ' ms', 24, {'text-anchor':'end'}); });
      [108, 180].forEach((top, n) => {
        append(g, svgNode('rect', {x:24, y:top, width:pw - 48, height:66, fill:'var(--fw-text)', 'fill-opacity':0.1}),
          svgNode('line', {x1:24, y1:top + 33, x2:pw - 24, y2:top + 33, stroke:'var(--fw-text)', 'stroke-opacity':0.55,
            'stroke-width':1.5, 'stroke-dasharray':'6 4'}));
        text(28, top + 11, n ? 'GPU' : 'CPU', 16, dim);
      });
    } else if (item === 'recording') {
      card();
      g.appendChild(svgNode('circle', {cx:46, cy:48, r:18, fill:'#ff4d4d'}));
      text(78, ph / 2, captureState().recording ? recordingTime() : '0:00', 40);
    } else if (item === 'notifications') {
      card();
      text(24, 34, 'Latest notification', 28);
      text(24, 84, 'Steam’s newest, for 10 seconds', 24, {...dim, 'font-weight':400});
    }
    return g;
  }
  function renderVisorMap() {
    const visor = snapshot?.visor;
    if (!visor) { statusBanner('off', 'Visor unavailable', 'Update FrameWork on the Frame to use the Visor.'); return; }
    const {edges, tans, boxes} = visorMapLayout(visor), items = visor.items || {};
    // The map is the edges' frame and a little round it: the part of the view the Visor uses.
    const U = VISOR_UNIT, left = -(tans.side + VISOR_MARGIN) * U, top = -(tans.top + VISOR_MARGIN) * U;
    const width = 2 * (tans.side + VISOR_MARGIN) * U, height = (tans.top + tans.bottom + 2 * VISOR_MARGIN) * U;
    if (!visor.enabled) block(node('p', 'The Visor is off: this is where it would put things. Turn it on in its settings.', 'fw-muted'));
    if (visor.unlocked) block(node('p', 'Unlocked in the headset: every module and zone shows there, and the laser moves modules.', 'fw-muted'));
    const svg = svgNode('svg', {viewBox:`${left} ${top} ${width} ${height}`, role:'img',
      class:'fw-visor-map' + (window.FrameWorkDesktop && !visorUnlocked() ? ' fw-map-locked' : ''),
      'aria-label':`Map of the Visor: edges ${edges.side}° to the sides, ${edges.top}° up, ${edges.bottom}° down`});
    svg.dataset.fwTouchDrag = '';  // modules and zones are dragged on it
    if (!visor.enabled) svg.setAttribute('opacity', '0.55');
    const text = (x, y, value, attributes = {}) => {
      const t = svgNode('text', {x, y, 'font-size':6.5, fill:'var(--fw-text)', 'text-anchor':'middle',
        'dominant-baseline':'middle', ...attributes});
      t.textContent = value;
      return t;
    };
    const points = corners => corners.map(([x, y]) => `${(x * U).toFixed(2)},${(-y * U).toFixed(2)}`).join(' ');
    append(svg, svgNode('rect', {x:left, y:top, width, height, rx:10, fill:'var(--fw-surface-raised)'}));
    // A faint line every 10 degrees from the middle of view (unnumbered: the key under the map
    // says so), the middle's two lines a little stronger, and a ring where you look straight ahead.
    const grid = {stroke:'var(--fw-border)', 'stroke-width':0.5, 'stroke-opacity':0.3};
    for (let a = -60; a <= 60; a += 10) {
      const x = visorTan(a) * U, y = -visorTan(a) * U, axis = a === 0 ? {'stroke-opacity':0.6, 'stroke-dasharray':'1.5 1.5'} : {};
      if (x > left + 2 && x < left + width - 2) svg.appendChild(svgNode('line', {x1:x, y1:top, x2:x, y2:top + height, ...grid, ...axis}));
      if (y > top + 2 && y < top + height - 2) svg.appendChild(svgNode('line', {x1:left, y1:y, x2:left + width, y2:y, ...grid, ...axis}));
    }
    append(svg, svgNode('circle', {cx:0, cy:0, r:2.2, fill:'none', stroke:'var(--fw-inactive)', 'stroke-width':0.6}));
    // The edges: the frame the headset shows, each side's angle on a tag over its middle.
    append(svg, svgNode('rect', {x:-tans.side * U, y:-tans.top * U, width:2 * tans.side * U, height:(tans.top + tans.bottom) * U, rx:4,
      fill:'none', stroke:'var(--fw-accent)', 'stroke-width':0.9, 'stroke-dasharray':'6 4'}));
    const edgeTags = [];
    const tag = (x, y, words, label) => {
      const w = words.length * 3.3 + 5, h = 7.5;
      edgeTags.push([x - w / 2, y - h / 2, x + w / 2, y + h / 2, '']);
      const g = svgNode('g', {'data-fw-visor-edge':label});
      g.appendChild(svgNode('title')).textContent = label;
      append(svg, append(g, svgNode('rect', {x:x - w / 2, y:y - h / 2, width:w, height:h, rx:3.75, fill:'var(--fw-surface-raised)',
        stroke:'var(--fw-accent)', 'stroke-width':0.6}), text(x, y + 0.3, words, {'font-size':5, fill:'var(--fw-accent)', 'font-weight':600})));
    };
    tag(0, -tans.top * U, '↑ ' + edges.top + '°', `Top edge: ${edges.top}° above the middle of view`);
    tag(0, tans.bottom * U, '↓ ' + edges.bottom + '°', `Bottom edge: ${edges.bottom}° below the middle of view`);
    tag(-tans.side * U, 0, '← ' + edges.side + '°', `Left edge: ${edges.side}° left of the middle of view`);
    tag(tans.side * U, 0, edges.side + '° →', `Right edge: ${edges.side}° right of the middle of view`);
    // The plane under the pointer.
    const pointerAt = event => {
      const r = svg.getBoundingClientRect(), w = r.right - r.left, h = r.bottom - r.top;
      if (!(w > 0 && h > 0)) return null;
      return [(left + (event.clientX - r.left) / w * width) / U, -(top + (event.clientY - r.top) / h * height) / U];
    };
    const start = (event, drag) => {
      const at = pointerAt(event);
      if (event.button !== 0 || !at || visorDrag || (window.FrameWorkDesktop && !visorUnlocked())) return;
      visorDrag = {...drag, id:event.pointerId, x:event.clientX, y:event.clientY, moved:false, from:at};
      svg.setPointerCapture?.(event.pointerId);
      event.stopPropagation?.();
    };
    const names = Object.fromEntries(VISOR_ITEMS.map(([item, label]) => [item, label]));
    // The Look modules' zones, with a handle on each side to drag.
    const zoneSides = {left:[0, 'x'], right:[1, 'x'], down:[2, 'y'], up:[3, 'y']};
    const drawZone = (rect, zone, handles) => {
      const [x0, x1, y0, y1] = zone;
      rect.setAttribute('x', x0 * U); rect.setAttribute('y', -y1 * U);
      rect.setAttribute('width', (x1 - x0) * U); rect.setAttribute('height', (y1 - y0) * U);
      for (const [side, handle] of Object.entries(handles)) {
        const vertical = zoneSides[side][1] === 'x', at = zone[zoneSides[side][0]] * U;
        handle.setAttribute('x', vertical ? at - 3 : x0 * U); handle.setAttribute('y', vertical ? -y1 * U : -at - 3);
        handle.setAttribute('width', vertical ? 6 : (x1 - x0) * U); handle.setAttribute('height', vertical ? (y1 - y0) * U : 6);
      }
    };
    for (const box of boxes.filter(b => items[b.item]?.show === 'look')) {
      const current = items[box.item];
      const reach = Math.max(...Object.values({left:6, right:6, up:6, down:6, ...(current.zone || {})}));
      const zone = visorZone(box, {left:reach, right:reach, up:reach, down:reach}, tans);
      const rect = svgNode('rect', {fill:'var(--fw-accent)', 'fill-opacity':0.14, stroke:'var(--fw-text)',
        'stroke-opacity':0.75, 'stroke-width':0.9, 'stroke-dasharray':'2.5 2'});
      rect.dataset.fwVisorZone = box.item;
      svg.appendChild(rect);
      const handles = {};
      for (const side of Object.keys(zoneSides)) {
        const handle = svgNode('rect', {fill:'transparent'});
        handle.dataset.fwZoneHandle = box.item + ':' + side;
        handle.style.cursor = zoneSides[side][1] === 'x' ? 'ew-resize' : 'ns-resize';
        handle.addEventListener('pointerdown', event => start(event, {kind:'zone', item:box.item, side, box, rect, handles,
          zone:{left:reach, right:reach, up:reach, down:reach}}));
        handles[side] = handle;
      }
      drawZone(rect, zone, handles);
      append(svg, ...Object.values(handles));
    }
    for (const box of boxes) {
      const current = items[box.item] || {}, show = current.show || 'always';
      // What the headset shows there (its card, the Command Bar, the Panel's button), laid onto the
      // surface as the eye sees it; the outline over it says when it shows, and takes the drags.
      const face = visorFace(box.item, box.w, box.h);
      face.setAttribute('opacity', String(Math.max(0.25, (current.opacity ?? 100) / 100)));
      face.setAttribute('transform', visorFaceMatrix(box.corners, box.w, box.h));
      face.setAttribute('pointer-events', 'none');
      face.dataset.fwVisorFace = box.item;
      const shape = svgNode('polygon', {points:points(box.corners), fill:'transparent', stroke:'var(--fw-accent)',
        'stroke-width':0.7, 'stroke-linejoin':'round'});
      if (show !== 'always') shape.setAttribute('stroke-dasharray', show === 'look' ? '1.2 1.2' : '3.5 2');
      shape.dataset.fwVisorItem = box.item;
      shape.appendChild(svgNode('title')).textContent = names[box.item];
      shape.style.cursor = 'grab';
      shape.addEventListener('pointerdown', event => start(event, {kind:'module', item:box.item, box, shape, face}));
      append(svg, face, shape);
      if (box.item === 'panel') {
        // It opens from its button as set (expand), as the headset places it: Auto is toward the
        // middle across, and up when the button is below the middle of the view.
        // Moved on its own (open_at), it opens from that corner instead, the same way.
        const expand = current.expand || {}, moved = current.open_at;
        const ax = moved ? visorTan(moved.x) : box.x, ay = moved ? visorTan(moved.y) : box.y;
        const dir = expand.x === 'left' ? -1 : expand.x === 'right' ? 1 : ax >= 0 ? -1 : 1;
        const up = expand.y === 'up' || (expand.y !== 'down' && ay < -0.02);
        const from = moved ? ax * U : (dir > 0 ? box.box[1] : box.box[0]) * U + dir * 4, y = -ay * U, to = y + (up ? -8 : 8);
        const arrow = svgNode('polyline', {points:`${from},${y} ${from + dir * 12},${y} ${from + dir * 12},${to}`, fill:'none',
          stroke:'var(--fw-accent)', 'stroke-width':0.6, 'stroke-dasharray':'2 1.5'});
        arrow.dataset.fwVisorOpens = (dir > 0 ? 'right' : 'left') + ' ' + (up ? 'up' : 'down') + (moved ? ' moved' : '');
        if (moved) append(svg, svgNode('circle', {cx:from, cy:y, r:1.6, fill:'var(--fw-accent)'}));
        append(svg, arrow, text(from + dir * 14, y + (up ? 1.6 : 0), (moved ? 'Panel ' : 'opens ') + (up ? '↑' : '↓'),
          {'font-size':4.5, fill:'var(--fw-inactive)', 'text-anchor':dir > 0 ? 'start' : 'end'}));
      }
    }
    // The PC's monitors docked on the Visor, where they sit in view (as far out as they are); dragged,
    // one keeps its distance and turns to face the eye where it is let go.
    if (Date.now() - visorScreensAt > 4000) refreshVisorScreens();
    const liveScreens = visorScreens?.status?.screens || [];
    // Clipped to the map's frame: a big monitor up close is wider than the view, and its edges
    // would otherwise hang off the map. Its name stays inside the part that shows.
    const clipId = 'fw-visor-monitor-clip', monitorLayer = svgNode('g', {'clip-path':`url(#${clipId})`});
    const clip = svgNode('clipPath', {id:clipId});
    clip.appendChild(svgNode('rect', {x:left, y:top, width, height, rx:10}));
    append(svg, append(svgNode('defs'), clip), monitorLayer);
    const labelAt = (cx, cy, w, h) => [Math.max(left + 12, Math.min(left + width - 12, Math.max(cx - w / 2 + 12, Math.min(cx + w / 2 - 12, cx)))),
      Math.max(top + 6, Math.min(top + height - 6, cy))];
    for (const monitor of visorMonitors(visorScreens)) {
      const at = monitor.mount_at, d = -at.z, live = liveScreens.find(s => s.id === monitor.id) || {};
      const aspect = live.width > 0 && live.height > 0 ? live.height / live.width : 0.5625;
      const w = Number(monitor.width || 1) / d * U, h = w * aspect, cx = at.x / d * U, cy = -at.y / d * U;
      const name = 'Monitor ' + (Number(String(monitor.id).split('-')[1]) + 1);
      const rect = svgNode('rect', {x:cx - w / 2, y:cy - h / 2, width:w, height:h, rx:1.5, fill:'var(--fw-blue, #30b9ff)', 'fill-opacity':0.12,
        stroke:'var(--fw-blue, #30b9ff)', 'stroke-width':0.7});
      rect.dataset.fwVisorMonitor = monitor.id;
      rect.appendChild(svgNode('title')).textContent = name + ' (docked on the Visor)';
      rect.style.cursor = 'grab';
      const [lx, ly] = labelAt(cx, cy, w, h);
      const label = text(lx, ly, name, {'font-size':4.5, fill:'var(--fw-text)', 'pointer-events':'none'});
      rect.addEventListener('pointerdown', event => start(event, {kind:'monitor', monitor, rect, label, w, h, d, centre:[at.x / d, at.y / d], labelAt}));
      append(monitorLayer, rect, label);
    }
    // Dragging: a module follows the pointer (kept inside the edges) and is placed freely where it
    // is let go; a zone's side follows it, 0 to 30 degrees out from its module, and the other sides
    // with it (a zone reaches the same way round).
    const angle = v => visorDeg(Math.atan(v));
    const update = (drag, at) => {
      const {box} = drag;
      if (drag.kind === 'monitor') {
        const limit = Math.max(tans.side, tans.top, tans.bottom) + VISOR_MARGIN;
        drag.to = [0, 1].map(i => Math.max(-limit, Math.min(limit, drag.centre[i] + at[i] - drag.from[i])));
        drag.rect.setAttribute('x', drag.to[0] * U - drag.w / 2); drag.rect.setAttribute('y', -drag.to[1] * U - drag.h / 2);
        const [lx, ly] = drag.labelAt(drag.to[0] * U, -drag.to[1] * U, drag.w, drag.h);
        drag.label.setAttribute('x', lx); drag.label.setAttribute('y', ly);
        return;
      }
      if (drag.kind === 'module') {
        const to = [box.at[0] + angle(at[0]) - angle(drag.from[0]), box.at[1] + angle(at[1]) - angle(drag.from[1])];
        drag.to = visorClampAt(drag.item, box.w, box.h, to[0], to[1], edges);
        const [x, y] = visorFit(...visorFreeCentre(drag.item, box.w, box.h, drag.to), box.w, box.h, 0, 0, tans);
        const corners = visorCorners(x, y, box.w, box.h);
        drag.shape.setAttribute('points', points(corners));
        drag.face.setAttribute('transform', visorFaceMatrix(corners, box.w, box.h));
        return;
      }
      const [x0, x1, y0, y1] = box.box;
      const reach = {left:angle(x0) - angle(at[0]), right:angle(at[0]) - angle(x1),
        down:angle(y0) - angle(at[1]), up:angle(at[1]) - angle(y1)}[drag.side];
      drag.value = Math.round(Math.min(VISOR_ZONE_LIMIT, Math.max(0, reach)));
      // A zone grows the same on every side: dragging one side moves them all.
      const even = {left:drag.value, right:drag.value, up:drag.value, down:drag.value};
      drawZone(drag.rect, visorZone(box, even, tans), drag.handles);
    };
    svg.addEventListener('pointermove', event => {
      const drag = visorDrag;
      if (!drag || event.pointerId !== drag.id) return;
      if (!drag.moved) {
        if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 4) return;
        drag.moved = true; holdRender();
      }
      const at = pointerAt(event);
      if (at) update(drag, at);
    });
    const finish = (event, cancel) => {
      const drag = visorDrag;
      if (!drag || (event.pointerId != null && event.pointerId !== drag.id)) return;
      visorDrag = null;
      svg.releasePointerCapture?.(drag.id);
      if (drag.moved && !cancel) {
        const round = v => Math.round(v * 10) / 10 || 0;
        if (drag.kind === 'monitor' && drag.to) {
          // Out along the line to the new place, as far as before, facing back along it.
          const {monitor, d} = drag, x = drag.to[0] * d, y = drag.to[1] * d, r = Math.hypot(x, y, d);
          const deg = v => Math.round(v * 180 / Math.PI * 10) / 10 || 0, m = v => Math.round(v * 1000) / 1000 || 0;
          const mount_at = {x:m(x), y:m(y), z:m(-d), yaw:deg(Math.atan2(-x, d)), pitch:deg(Math.asin(y / r)), roll:Number(monitor.mount_at.roll || 0)};
          monitor.mount_at = mount_at;
          call('screens_action', {action:'set', screen:monitor.id, settings:{mount_at}}).then(reply => {
            if (!reply.ok) setError(reply.error || 'Could not place the monitor');
            visorScreensAt = 0; render();
          });
        } else if (drag.kind === 'module' && drag.to)
          setVisor({items:{[drag.item]:{place:'free', at:{x:round(drag.to[0]), y:round(drag.to[1])}}}});
        else if (drag.kind === 'zone' && drag.value != null && drag.value !== drag.zone[drag.side])
          setVisor({items:{[drag.item]:{zone:{left:drag.value, right:drag.value, up:drag.value, down:drag.value}}}});
      }
      if (drag.moved) { if (cancel) renderPending = true; releaseRender(); }
    };
    svg.addEventListener('pointerup', event => finish(event, false));
    svg.addEventListener('pointercancel', event => finish(event, true));
    svg.addEventListener('lostpointercapture', event => finish(event, true));
    // One label a place, under the row (over it at the bottom); free modules each have their own.
    // A label that would lie over another module's picture (or another label) goes to the row's
    // other side, or is left off: the picture says what it is, and hovering names it.
    const labelKey = box => box.place === 'free' ? 'free:' + box.item : box.place;
    const taken = [...boxes.map(b => [b.box[0] * U, -b.box[3] * U, b.box[1] * U, -b.box[2] * U, b.item]), ...edgeTags];
    const size = 4.8;
    for (const key of new Set(boxes.map(labelKey))) {
      const row = boxes.filter(box => labelKey(box) === key), place = row[0].place, own = new Set(row.map(b => b.item));
      const below = place === 'free' ? row[0].y >= 0 || row[0].box[2] > -tans.bottom + 0.15 : !place.startsWith('bottom');
      const left = Math.min(...row.map(b => b.box[0])) * U, right = Math.max(...row.map(b => b.box[1])) * U;
      const under = -Math.min(...row.map(b => b.box[2])) * U + 5, over = -Math.max(...row.map(b => b.box[3])) * U - 5;
      const [x, anchor] = place.endsWith('right') ? [right, 'end'] : place.endsWith('left') ? [left, 'start'] : [(left + right) / 2, 'middle'];
      const words = row.map(box => names[box.item]).join(' · '), wide = words.length * size * 0.56;
      const x0 = anchor === 'end' ? x - wide : anchor === 'middle' ? x - wide / 2 : x;
      const clear = y => taken.every(([l, t, r, b, item]) => own.has(item) || r <= x0 || l >= x0 + wide || b <= y - size / 2 || t >= y + size / 2);
      const y = [below ? under : over, below ? over : under].find(clear);
      if (y == null) continue;
      taken.push([x0, y - size / 2, x0 + wide, y + size / 2, '']);
      // (Haloed: it stays readable over the grid and the edges.)
      svg.appendChild(text(x, y, words, {'font-size':size, 'text-anchor':anchor,
        stroke:'var(--fw-surface-raised)', 'stroke-width':1.6, 'stroke-linejoin':'round', 'paint-order':'stroke'}));
    }
    block(svg);
    // What the map's marks mean.
    const key = (cls, words) => append(node('span', null, 'fw-visor-key-item'), node('span', null, 'fw-visor-key-mark ' + cls), node('span', words));
    block(append(node('div', null, 'fw-visor-key'), key('fw-key-edge', 'Visor edges: degrees from the middle of view'),
      key('fw-key-grid', 'Grid: every 10°'), ...(boxes.some(b => items[b.item]?.show === 'look') ? [key('fw-key-look', 'Look zone')] : [])));
  }
  // Settings → Updates (in the headset): FrameWork updating itself from GitHub, with no PC needed
  // (framework/frame_updates.py). Its steps run on the Frame; this asks how they are going every two
  // seconds while one runs. Installing restarts FrameWork when it has finished, so it asks first.
  let frameUpdates = null, frameUpdatesBusy = false, frameUpdatesConfirm = false, frameUpdatesPoll = 0, frameNotesOpen = false;
  async function frameUpdateAction(name, arg = {}, quiet = false) {
    if (!quiet) { frameUpdatesBusy = true; render(); }
    const reply = await call(name, arg, 20000);
    frameUpdatesBusy = false;
    if (reply.ok) frameUpdates = reply.value;
    else if (name === 'frame_update_status' && !frameUpdates) frameUpdates = {unavailable:true};
    else if (!quiet) setError(reply.error || 'The update step failed');
    render(); watchFrameUpdates();
  }
  function watchFrameUpdates() {
    clearTimeout(frameUpdatesPoll);
    const u = frameUpdates, last = u?.last_install?.state;
    // While a step runs, and while FrameWork restarts after an install (the Frame stops answering then).
    if (!stopped && u && !u.unavailable && (u.busy || last === 'running' || last === 'installed_pending'))
      frameUpdatesPoll = setTimeout(() => { if (visible && page === 'manage') frameUpdateAction('frame_update_status', {}, true); else watchFrameUpdates(); }, 2000);
  }
  function renderFrameUpdates() {
    if (!frameUpdates && !frameUpdatesBusy) { frameUpdateAction('frame_update_status', {}, true); }
    const u = frameUpdates;
    if (!u) { statusBanner('off', 'Reading update settings…'); return; }
    if (u.unavailable) { statusBanner('off', 'Updates unavailable', 'This FrameWork on the Frame cannot update itself yet; update it from the PC app.'); return; }
    const busy = frameUpdatesBusy || !!u.busy, check = u.check || {}, last = u.last_install;
    if (last?.state === 'running' || last?.state === 'installed_pending')
      statusBanner('on', 'Installing FrameWork ' + last.tag.replace(/^v/, ''), 'FrameWork restarts when it has finished; the Panel closes and comes back. SteamVR keeps running.');
    else if (last?.state === 'failed')
      statusBanner('off', 'FrameWork ' + last.tag.replace(/^v/, '') + ' was not installed', (last.log || '').trim().split('\n').slice(-3).join(' '));
    group('Updates', () => {
      const latest = check.latest ? check.latest.replace(/^v/, '') : '';
      const said = u.busy === 'checking' ? 'Checking GitHub…' : u.busy === 'downloading' ? (u.step || 'Downloading…') :
        u.busy === 'installing' ? 'Starting the install…' : u.error ? u.error :
        check.state === 'done' ? (check.available ? 'FrameWork ' + latest + ' is available.' : latest ? 'Fully up to date' :
          'No releases on this channel yet.') : 'Not checked yet';
      setting('Status', action(u.busy === 'checking' ? 'Checking…' : 'Check for Updates', () => frameUpdateAction('frame_update_check'),
        check.available && !u.prepared ? '' : 'fw-primary', busy), said);
      const buttons = [];
      if (check.available && !u.prepared)
        buttons.push(action(u.busy === 'downloading' ? 'Downloading…' : 'Download ' + latest, () => frameUpdateAction('frame_update_download'), 'fw-primary', busy));
      if (u.prepared && !frameUpdatesConfirm)
        buttons.push(action('Restart FrameWork', () => { frameUpdatesConfirm = true; render(); }, 'fw-primary', busy));
      if (buttons.length) actions(...buttons);
      if (u.prepared && frameUpdatesConfirm) {
        block(node('p', 'FrameWork ' + u.prepared.replace(/^v/, '') + ' is downloaded and checked. Installing takes about a minute; ' +
          'then FrameWork restarts, so the Panel closes and comes back. SteamVR and your game keep running.', 'fw-muted'));
        actions(action('Install and Restart', () => { frameUpdatesConfirm = false; frameUpdateAction('frame_update_install', {confirm:true}); }, 'fw-primary', busy),
          action('Cancel', () => { frameUpdatesConfirm = false; render(); }));
      }
      if (check.available && check.notes) {
        const toggle = action(frameNotesOpen ? 'Hide' : 'Show', () => { frameNotesOpen = !frameNotesOpen; render(); }, 'fw-swatch-button');
        toggle.appendChild(chevron(frameNotesOpen));
        toggle.setAttribute('aria-label', "What's New"); toggle.setAttribute('aria-expanded', String(frameNotesOpen));
        setting("What's New", toggle, 'What changed since ' + u.version + '.');
        if (frameNotesOpen) block(node('pre', check.notes.replace(/^#+ /gm, ''), 'fw-notes'));
      }
      setting('Update Channel', segmented('Update channel', [['stable', 'Stable'], ['beta', 'Beta']], u.channel,
        channel => frameUpdateAction('frame_update_channel', {channel}), busy),
        'Stable gets finished releases. Beta also gets betas and release candidates.');
    });
    // As the PC app's Updates tab has them: what to do first, the versions after.
    group('Versions', () => {
      setting('This Frame', node('span', u.version, 'fw-set-value'),
        last?.state === 'installed' ? 'Updated from ' + (last.from || 'an earlier version') + '.' : '');
    });
  }
  // About's licence and third-party notices: one open at a time, read once from the Frame (or, in
  // the PC app, from its own copies).
  const FRAMEWORK_COPYRIGHT = 'Copyright © 2026 ZoliSoft', FRAMEWORK_REPO = 'github.com/ZoliSoft/FrameWork';
  let legalOpen = '', legalText = '', legalBusy = false;
  const legalCache = new Map();
  async function showLegal(which) {
    if (legalOpen === which) { legalOpen = ''; render(); return; }
    legalOpen = which; legalText = legalCache.get(which) || '';
    if (legalText) { render(); return; }
    legalBusy = true; render();
    const reply = await call('license_text', {which});
    legalBusy = false;
    if (reply.ok && typeof reply.value?.text === 'string') { legalCache.set(which, reply.value.text); if (legalOpen === which) legalText = reply.value.text; }
    else if (legalOpen === which) { legalOpen = ''; setError(reply.error || 'The license could not be read'); return; }
    render();
  }
  // The licence files are hard-wrapped and indented for a terminal; read on a panel they leave
  // gaps. Paragraphs, headings and list items, each one flowing line, with Markdown marks dropped
  // (a link keeps its text, and its address when it is a web one).
  function legalBlocks(text) {
    const blocks = [];
    for (const para of String(text || '').replace(/\r/g, '').split(/\n\s*\n/)) {
      let open = null;
      for (const raw of para.split('\n')) {
        const line = raw.trim(), heading = /^#{1,6}\s+(.*)/.exec(line), bullet = /^[-*]\s+(.*)/.exec(line);
        if (!line) continue;
        if (heading) { blocks.push({kind:'h', text:heading[1]}); open = null; }
        else if (bullet) blocks.push(open = {kind:'li', text:bullet[1]});
        else if (open) open.text += ' ' + line;
        else blocks.push(open = {kind:'p', text:line});
      }
    }
    const plain = t => t.replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '$1 ($2)').replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
      .replace(/\*\*|`/g, '').replace(/\s+/g, ' ').trim();
    return blocks.map(b => ({...b, text:plain(b.text)})).filter(b => b.text);
  }
  function legalView() {
    const box = node('div', legalText ? null : (legalBusy ? 'Reading…' : ''), 'fw-notes fw-legal');
    let list = null;
    for (const b of legalBlocks(legalText)) {
      if (b.kind !== 'li') { list = null; box.appendChild(node(b.kind === 'h' ? 'h4' : 'p', b.text)); continue; }
      if (!list) list = box.appendChild(node('ul'));
      list.appendChild(node('li', b.text));
    }
    return box;
  }
  function renderSettings() {
    if(!snapshot?.config){statusBanner('off','Waiting for Frame settings','The controls will appear when the Frame responds.');return;}
    if(snapshot.recovered)block(node('p','Configuration recovered. Review saved content before making changes.','fw-error'));
    // The PC app's Settings tab: Panel, Command Bar and Bracer settings sit beside their VR preview under Frame
    // Controls there, and folders, backups and the capture service under Settings → PC App.
    const pcSettings=desktopControls&&!desktopPanelSetup;
    // General is one pane: the interface, streaming and eye tracking, storage and backups (once General
    // and System). The modules are switched on and off under Panel, Monitors' own setup is in Monitors,
    // and About has its own tab. The PC app shows only General, with no tabs.
    // In the headset: General, Systems (each system FrameWork has: Panel, Bar, Bracers, Visor,
    // Keyboard and Monitors, as the PC app's Systems tab has them), Updates and About.
    let tab=desktopPanelSetup||(pcSettings?'general':subnav('manage','Settings sections',[
      ['general','General'],['systems','Systems'],['updates','Updates'],['about','About']]));
    if(tab==='systems')tab=subnav('systems','Systems',[['panel','Panel'],['bar','Bar'],['bracers','Bracers'],['visor','Visor'],['screens','Monitors']]);
    if(tab==='bracers')selectInitialBracer(panelControls(false));
    const panelHost=panelControls();
    if(tab==='general'){
      group('Interface',()=>{
        switchSetting('Interface Sounds',dock().sound_enabled!==false,async enabled=>{
          const result=await request('set_sounds',{enabled});if(result&&enabled)playSound('tab');
        },{aria:'Interface sounds',hint:'Play feedback for FrameWork buttons and menus.'});
      });
      renderVrSettings();
      renderPcSettings();
    }else if(tab==='panel'){
      // As the Bracers' are, three tabs. Buttons: the modules its rail offers, their icons and
      // order. Fit: its text size and how it docks. Behavior: how it shares the view with Steam.
      const section=subnav('panel','Panel sections',[['buttons','Buttons'],['fit','Fit'],['behavior','Behavior']]);
      if(section==='buttons'){
        // The modules the panel's rail offers, switched on and off (Monitors too: its own page is
        // only there while it is on).
        // Each with its rail icon, so the switch and the button it adds look alike.
        // In the rail's order; the lock at the title's right puts them in a new one (as the rail's own does).
        group('Modules', () => arrangeGrid(panelModuleOrder().map(rail => {
          const {module:id, label} = PANEL_MODULE_INFO[rail], enabled = PANEL_MODULE_INFO[rail].enabled();
          const needsPc = id === 'screens' && !enabled && !pcPaired();
          return [rail, label, enabled, on => request('set_module_enabled', {module_id:id, enabled:on}),
            {aria:id === 'screens' ? 'Enable Monitors module' : `Enable ${label} module`, icon:'module:' + rail,
             disabled:needsPc, hint:needsPc ? PC_APP_NEEDED : ''}];
        }), layoutUnlocked, order => request('set_module_order', {order})),
        arrangeLock(layoutUnlocked, 'module order', () => { layoutUnlocked = !layoutUnlocked; selected = null; render(); }));
        group('Icons', () => {
          setting('Icon Size', sizeControl('icons', dock().icon_size || 'medium', size => request('set_icon_size', {size}),
            'fwIconSize'), '', {group:'Icon Size'});
        });
      }else if(section==='fit'){
        if (panelHost) group('Text', () => {
          // The panel's text magnification (kept by the native panel with its size and position).
          const native = panelHost;
          const level = typeof native.zoomLevel === 'number' ? native.zoomLevel : 0;
          const current = Object.entries(TEXT_SIZES).find(([, value]) => Math.abs(value - level) < 0.02)?.[0] || '';
          setting('Text Size', sizeControl('text', current, size => {
            if (native.zoomTo) native.zoomTo(TEXT_SIZES[size]);
            else if (level > 0) native.zoom?.(TEXT_SIZES[size] / level);
          }, 'fwTextSize'), '', {group:'Text Size'});
        });
        group('Docking', () => {
          // Space between the active window and the docked panel.
          gapSetting('dock_gap', 'Panel Gap');
          if (panelHost) actions(action('Reset Panel', () => panelHost.reset()));
        });
      }else{
        group('Steam', () => {
          switchSetting('Hide Over PC Tabs', dock().hide_over_pc_tabs !== false,
            enabled => request('set_hide_over_pc_tabs', {enabled}), {aria:'Hide over the PC tabs',
              hint:'While streaming, they step aside on the PC’s Desktop, Library and Settings tabs.'});
        });
        group('Apps', () => {
          switchSetting('Hide Original Icons', !!dock().hide_grouped_icons, enabled => request('set_consolidation', {enabled}),
            {aria:'Hide assigned original icons', hint:'For apps assigned to the panel or a folder.'});
          const ignored = dock().ignored_apps || [];
          const row = setting(`Ignored Apps (${ignored.length})`, null, 'Apps left out of Add.');
          settingDisclosure(row, 'Ignored Apps', ignoredOpen, () => { ignoredOpen = !ignoredOpen; render(); });
          if (ignoredOpen) {
            const body = block();
            if (!ignored.length) body.appendChild(node('p', 'No ignored apps.', 'fw-muted'));
            for (const item of ignored) {
              const restore = action('Restore', async () => { await request('restore_app', {key:item.key}); }, 'fw-restore');
              restore.setAttribute('aria-label', 'Restore ' + item.label);
              body.appendChild(append(node('div', null, 'fw-ignored-row'), node('span', item.label), restore));
            }
          }
        });
      }
    }else if(tab==='bar'){
      renderBarSettings(panelHost);
    }else if(tab==='visor'){
      renderVisorSettings();
    }else if(tab==='bracers'){
      if(typeof panelHost?.wrist==='function')wristSettings(panelHost);
      else statusBanner('off','Bracer controls unavailable','Connect the Frame’s native panel to configure its bracers.');
    }else if(tab==='screens'){
      renderFrameMonitorSetup();
    }else if(tab==='updates'){
      renderFrameUpdates();
    }
    if(tab==='general'){
      if(!pcSettings){
      group('Storage', () => {
        if (customizationEnabled()) {
          const root = field('Root directory', contentRoot(), 'frame-content-root');
          root.maxLength = 480; root.setAttribute('aria-label', 'Root directory');
          const save = saveButton('Save root directory', () => request('set_content_folders', {frame_root: root.value.trim().replace(/\/+$/, ''),
            pc_transfer_folder: snapshot.config.modules.customization?.pc_transfer_folder || '~/Documents/FrameWork/Transfer'}));
          setting('Root Folder', null, 'Transfer, Logs, Boot_Videos, Splash_Images and Screenshots are kept inside it.');
          block(fieldRow(root, save));
        }
      });
      group('Backup', () => {
        if (!backupStatus && !backupBusy) backupAction('backup_status');
        setting('Configuration Backups', node('span', backupStatus?.count ? String(backupStatus.count) : '', 'fw-set-value'),
          backupNote || (backupStatus?.unavailable ? 'Backup needs FrameWork 1.0.22 or newer on the Frame.' :
          backupStatus ? (backupStatus.count ? `Latest: ${backupStatus.latest} in ${backupStatus.folder}` :
          `Backups are saved in ${backupStatus.folder}`) : 'Checking backups…'));
        const restore = action(backupConfirm ? 'Confirm Restore' : 'Restore Latest Backup', () => {
          if (!backupConfirm) { backupConfirm = true; render(); return; }
          backupAction('backup_restore', {confirm:true});
        }, backupConfirm ? 'fw-danger' : '', backupBusy || !backupStatus?.count);
        actions(action('Back Up Configuration', () => backupAction('backup_save'), 'fw-primary', backupBusy),
          restore, backupConfirm ? action('Cancel', () => { backupConfirm = false; render(); }) : null);
      });
      }
    }
    if (tab === 'about') {
      // As the PC app's About has it: the version, the licence and notices (the copies installed
      // with FrameWork, read with license_text), and where the source is.
      group('FrameWork', () => {
        setting('Frame', action('Exit FrameWork',
          () => { exitConfirm = true; render(); }, 'fw-danger'), 'FrameWork ' + (snapshot.version || '') + ' is installed on this Frame.');
        const reader = (which, label) => {
          const button = action(label, () => showLegal(which), legalOpen === which ? 'fw-swatch-button fw-on' : 'fw-swatch-button', legalBusy);
          button.appendChild(chevron(legalOpen === which));
          button.setAttribute('aria-expanded', String(legalOpen === which));
          return button;
        };
        setting('License', line(reader('license', 'License'), reader('notices', 'Third-Party Notices')),
          'GNU General Public License, version 3 or later. ' + FRAMEWORK_COPYRIGHT + '.', {stack:true});
        if (legalOpen) block(legalView());
        setting('GitHub', node('span', FRAMEWORK_REPO, 'fw-set-value'), 'Source code and releases');
      });
    }
    if (exitConfirm) {
      const backdrop = node('div', null, 'fw-confirm-backdrop');
      const confirm = node('div', null, 'fw-confirm');
      confirm.setAttribute('role', 'alertdialog'); confirm.setAttribute('aria-label', 'Exit FrameWork?');
      append(confirm, node('p', window.FrameWorkDesktop ?
        'Close FrameWork on the Frame until the next login or manual start? The PC app stays open.' :
        'Close FrameWork until the next login or manual start?'),
        line(action('Cancel', () => { exitConfirm = false; render(); }),
          action('Exit', async () => { await request('exit_framework'); }, 'fw-danger')));
      showDialog(append(backdrop, confirm));
    }
  }
  // ── ui/17-bracer-geometry.js ──
  // The Bracer: FrameWork's button on one controller, pressed by touching it with the other
  // controller (or its laser) while its face is turned toward you. Where things are is set by
  // moving them by hand (Lock Position off), so only sizes and behaviour are set here.
  function cuffShape(wrist) { return {radius:wrist.bracerRadius||.065,length:wrist.bracerLength||.36,scale:wrist.bracerScale||1,flare:wrist.bracerFlare||0}; }
  function cuffSlots(wrist){return Math.max(1,Math.floor(cuffShape(wrist).length/Math.max(wrist.railStep||.04,Math.max(wrist.size||.045,wrist.railSize||.045)*1.08)+1e-6));}
  function cuffAlong(wrist,slot){return (Math.max(0,Math.min(cuffSlots(wrist)-1,slot))+.5)*cuffShape(wrist).length/cuffSlots(wrist);}
  function cuffClamp(spot,wrist,size) {
    const s=cuffShape(wrist);
    return {face:Math.max(0,Math.min(7,Math.round(spot.face))),
      along:cuffAlong(wrist,Math.floor(spot.along/s.length*cuffSlots(wrist))),across:0};
  }
  function cuffSpot(wrist,key) {
    const size=key==='framework'?(wrist.size||.045):(wrist.railSize||.045),s=cuffShape(wrist);
    if(wrist.placements?.[key])return cuffClamp(wrist.placements[key],wrist,size);
    // No place of its own (as the helper's WristSettings::defaultSpot): the FrameWork button first
    // on the Top rail, the rail's buttons after it, then on round the rails in RAIL_SEQUENCE.
    const capacity=cuffSlots(wrist),index=key==='framework'?0:Math.max(0,(wrist.rail||[]).indexOf(key))+1;
    return {face:cuffRailFace(wrist,RAIL_SEQUENCE[Math.floor(index/capacity)%8]),along:cuffAlong(wrist,index%capacity),across:0};
  }
  function cuffKeys(wrist) { return [...(wrist.frameworkButton!==false?['framework']:[]),...(wrist.rail||[]).filter(bracerKnown)]; }
  function cuffPoint(spot,wrist) {
    const s=cuffShape(wrist),t=spot.face*Math.PI/4,r=s.radius+s.flare*spot.along/s.length;
    return [(Math.sin(t)*r+Math.cos(t)*spot.across)*s.scale,spot.along*s.scale,
      (Math.cos(t)*r-Math.sin(t)*spot.across)*s.scale];
  }
  const cuffMath={
    add:(a,b)=>a.map((v,i)=>v+b[i]),sub:(a,b)=>a.map((v,i)=>v-b[i]),mul:(a,n)=>a.map(v=>v*n),
    dot:(a,b)=>a.reduce((n,v,i)=>n+v*b[i],0),
    cross:(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],
    unit:a=>{const n=Math.max(1e-9,Math.hypot(...a));return a.map(v=>v/n);},
    turn:(a,b,degrees)=>{const r=degrees*Math.PI/180,c=Math.cos(r),d=Math.sin(r);
      return [a.map((v,i)=>v*c+b[i]*d),b.map((v,i)=>v*c-a[i]*d)];}
  };
  function cuffBasis(wrist){
    const {add,mul,cross,unit,turn}=cuffMath,mirror=wrist.hand==='right'?-1:1;
    let x=[1,0,0],y=[0,0,-1],face=[0,1,0];
    [y,face]=turn(y,face,wrist.tilt||0);[face,x]=turn(face,x,(wrist.roll??65)*mirror);[x,y]=turn(x,y,(wrist.spin??60)*mirror);
    let down=unit(add(mul(x,-Math.sin(Math.PI/3)*mirror),mul(y,-Math.cos(Math.PI/3))));
    const r=(wrist.railTurn||0)*mirror*Math.PI/180;down=unit(add(mul(down,Math.cos(r)),mul(cross(face,down),Math.sin(r))));
    if(down[2]<-1e-6||(Math.abs(down[2])<=1e-6&&down[1]<0))down=mul(down,-1);
    const shape=cuffShape(wrist),circum=unit(cross(face,down));
    const root=add([(wrist.side??-.035)*mirror,wrist.lift??.055,wrist.along??.19],
      add(mul(face,-shape.radius*shape.scale),mul(down,-(wrist.size||.045)*shape.scale/2)));
    return {root,circum,down,face};
  }
  function cuffBodyPoint(point,wrist,basis=cuffBasis(wrist)){
    const {add,mul}=cuffMath;return add(basis.root,add(mul(basis.circum,point[0]),add(mul(basis.down,point[1]),mul(basis.face,point[2]))));
  }
  // Every button's artwork is turned half a turn more than its rotation settings say, as the
  // helper does (kButtonUpright): 0 stands it upright on the arm. A Frame from before then
  // (no rotationKnown) still turns it by its settings alone.
  const BUTTON_UPRIGHT=180;
  function cuffButtonFrame(spot,wrist,key,basis=cuffBasis(wrist)){
    const {add,mul,cross,unit,turn}=cuffMath,t=spot.face*Math.PI/4,slope=(wrist.bracerFlare||0)/(wrist.bracerLength||.36);
    const radial=unit(add(mul(basis.circum,Math.sin(t)),mul(basis.face,Math.cos(t))));
    const face=unit(add(radial,mul(basis.down,-slope))),down=unit(add(basis.down,mul(radial,slope)));
    let up=unit(cross(face,down)),across=cross(up,face);
    [across,up]=turn(across,up,(wrist.rotationKnown?BUTTON_UPRIGHT:0)+(wrist.buttonRotation||0)+(wrist.buttonRotations?.[key]||0));
    return {origin:cuffBodyPoint(cuffPoint(spot,wrist),wrist,basis),face,down,up,across};
  }
  function cuffFree(spot,key,wrist) {
    const a=cuffPoint(spot,wrist),size=key==='framework'?(wrist.size||.045):(wrist.railSize||.045);
    return cuffKeys(wrist).filter(k=>k!==key).every(k=>{
      const b=cuffPoint(cuffSpot(wrist,k),wrist),other=k==='framework'?(wrist.size||.045):(wrist.railSize||.045);
      return Math.hypot(...a.map((v,i)=>v-b[i]))>=(size+other)*cuffShape(wrist).scale*.51;
    });
  }
  // Rails are named for where they face on the forearm, worked out from this Bracer's own fit:
  // Top is the thumb side, Outer the back of the hand, Bottom the little-finger side and Inner the
  // palm side. One entry per rail: {face, order (0 = Top, then toward Outer), name, hint}.
  const RAIL_NAMES=['Top','Top Outer','Outer','Bottom Outer','Bottom','Bottom Inner','Inner','Top Inner'];
  // The rails as the layout lists them unless rearranged: Top, then round by the inside.
  const RAIL_SEQUENCE=[0,7,6,5,4,3,2,1];
  function cuffRailFace(wrist,order){return cuffRails(wrist).find(rail=>rail.order===order).face;}
  // The layout's rail order: the user's (Settings, with the Bracer unlocked), or RAIL_SEQUENCE.
  function bracerRailOrder(){
    const saved=snapshot?.config?.modules?.dock_folders?.bracer_rail_order;
    return Array.isArray(saved)&&saved.length===8&&[...saved].sort().join()==='0,1,2,3,4,5,6,7'?saved:RAIL_SEQUENCE;
  }
  const RAIL_HINTS={0:'thumb side',2:'back of the hand',4:'little-finger side',6:'palm side'};
  function cuffRails(wrist){
    const {dot,sub,mul,unit,add,cross}=cuffMath,basis=cuffBasis(wrist),away=wrist.hand==='right'?[1,0,0]:[-1,0,0];
    const flat=v=>sub(v,mul(basis.down,dot(v,basis.down)));
    let up=flat([0,1,0]);if(Math.hypot(...up)<.2)up=flat([0,0,-1]);up=unit(up);
    // Across the arm, on the side away from the body; when the arm points straight across (no such
    // side), always the same one, as the overlay picks it (WristSettings::railFace).
    const side=unit(cross(up,basis.down)),outer=dot(side,away)<-1e-4?mul(side,-1):side;
    const angle=face=>{const t=face*Math.PI/4,radial=add(mul(basis.circum,Math.sin(t)),mul(basis.face,Math.cos(t)));
      return Math.atan2(dot(radial,outer),dot(radial,up));};
    const turn=Math.sin(angle(1)-angle(0))<0?-1:1,first=Math.round(angle(0)/(Math.PI/4));
    return Array.from({length:8},(_,face)=>{const order=((first+turn*face)%8+8)%8;
      return {face,order,name:RAIL_NAMES[order],hint:RAIL_HINTS[order]||''};});
  }
  // The four-arrow handle's rail: as chosen, or (-1, the default) Bottom Inner for this fit, as the
  // overlay works it out (WristSettings::handleRail).
  function cuffHandleFace(wrist){
    return Number.isInteger(wrist.handleFace)&&wrist.handleFace>=0&&wrist.handleFace<8?wrist.handleFace:cuffRails(wrist).find(rail=>rail.order===5).face;
  }
  // A rail drawn as one side of the octagon seen end-on, the outside of the arm on the outside.
  function railGlyph(order,hand){
    const svg=svgNode('svg',{viewBox:'-12 -12 24 24',class:'fw-rail-glyph','aria-hidden':'true'}),side=hand==='right'?1:-1;
    const corners=Array.from({length:8},(_,i)=>{const a=(i-.5)*Math.PI/4;return [(side*Math.sin(a)*10).toFixed(2),(-Math.cos(a)*10).toFixed(2)];});
    svg.appendChild(svgNode('polygon',{points:corners.map(p=>p.join(',')).join(' '),fill:'none',stroke:'currentColor','stroke-opacity':.4,'stroke-width':1.5}));
    const a=corners[order],b=corners[(order+1)%8];
    svg.appendChild(svgNode('line',{x1:a[0],y1:a[1],x2:b[0],y2:b[1],stroke:'var(--fw-accent)','stroke-width':4,'stroke-linecap':'round'}));
    return svg;
  }
  function cuffSize(wrist,key){return key==='framework'?(wrist.size||.045):(wrist.railSize||.045);}
  function cuffSlotOf(wrist,spot){const n=cuffSlots(wrist);return Math.max(0,Math.min(n-1,Math.floor(spot.along/cuffShape(wrist).length*n)));}
  function cuffLabel(key){return key==='framework'?'FrameWork button':bracerName(key);}
  function cuffWhere(wrist,spot,rails=cuffRails(wrist)){return `${rails[spot.face].name} rail, slot ${cuffSlotOf(wrist,spot)+1} from the wrist`;}
  // Where everything goes if `key` is put on a rail's slot: an empty slot takes it, a button there
  // swaps places with it, and a button not yet on this Bracer is added. Every button's place is
  // written out, so nothing else moves. {change} or {error}.
  function cuffPlan(wrist,key,face,slot){
    const keys=cuffKeys(wrist),adding=!keys.includes(key);
    const placements=Object.fromEntries(keys.map(k=>[k,cuffSpot(wrist,k)]));
    const other=keys.find(k=>k!==key&&placements[k].face===face&&cuffSlotOf(wrist,placements[k])===slot);
    if(other&&adding)return {error:'That slot is taken. Choose an empty slot.'};
    if(other)placements[other]=placements[key];
    placements[key]={face,along:cuffAlong(wrist,slot),across:0};
    const rail=adding?[...(wrist.rail||[]),key]:wrist.rail,probe={...wrist,rail,placements};
    if(![key,...(other?[other]:[])].every(k=>cuffFree(placements[k],k,probe)))
      return {error:other?'Those two buttons do not fit in each other’s places at their sizes.':'There is no room there for this button at its size.'};
    return {change:adding?{rail,placements}:{placements},swap:other||''};
  }
  function cuffMove(native,wrist,key,face,slot){
    const plan=cuffPlan(wrist,key,face,slot);
    if(plan.error){setError(plan.error);return false;}
    native.wrist(plan.change);return true;
  }
  function cuffRemove(native,wrist,key){
    if(key==='framework'){native.wrist({frameworkButton:false});return;}
    const placements=Object.fromEntries(cuffKeys(wrist).filter(k=>k!==key).map(k=>[k,cuffSpot(wrist,k)]));
    native.wrist({rail:(wrist.rail||[]).filter(k=>k!==key),placements});
  }
  function fitCuff(native,wrist,key,value) {
    const next={...wrist,[key]:value,placements:{...(wrist.placements||{})}};
    const placed={};
    for(const id of cuffKeys(next)){
      const size=cuffSize(next,id),wanted=cuffSpot(next,id);
      const free=spot=>Object.keys(placed).every(other=>{
        const a=cuffPoint(spot,next),b=cuffPoint(placed[other],next);
        return Math.hypot(...a.map((v,i)=>v-b[i]))>=(size+cuffSize(next,other))*cuffShape(next).scale*.51-1e-9;
      });
      let best=wanted;
      if(!free(best)){
        const candidates=[];for(let face=0;face<8;face++)for(let slot=0;slot<cuffSlots(next);slot++){
          const spot={face,along:cuffAlong(next,slot),across:0};if(free(spot))candidates.push(spot);
        }
        const distance=spot=>{const a=cuffPoint(spot,next),b=cuffPoint(wanted,next);return Math.hypot(...a.map((v,i)=>v-b[i]));};
        candidates.sort((a,b)=>Math.round(distance(a)*1e9)-Math.round(distance(b)*1e9));best=candidates[0];
        if(!best){setError('No free slots at this size. Make the Bracer longer or wider, or remove a button.');return;}
      }
      placed[id]=best;
    }
    native.wrist({[key]:value,placements:{...next.placements,...placed}});
  }
  // Which way a button's artwork points in the layout, in degrees clockwise from up: its top on
  // the Bracer (cuffButtonFrame, with every rotation applied) seen from outside the arm, with the
  // wrist end where the layout puts it. The layout lists the rails Top first, which is the arm's
  // surface mirrored top to bottom, so each icon is turned as it looks on the arm itself.
  function cuffArtAngle(wrist,key){
    const {sub,dot,unit}=cuffMath,basis=cuffBasis(wrist),rails=cuffRails(wrist),spot=cuffSpot(wrist,key);
    const at=s=>cuffBodyPoint(cuffPoint(s,wrist),wrist,basis),{up}=cuffButtonFrame(spot,wrist,key,basis);
    const step=cuffShape(wrist).length/cuffSlots(wrist)/2,order=rails[spot.face].order;
    const rail=o=>rails.find(r=>r.order===((o%8)+8)%8).face;
    let right=unit(sub(at({...spot,along:spot.along+step}),at(spot)));
    if(wrist.hand!=='right')right=right.map(v=>-v);
    const top=unit(sub(at({...spot,face:rail(order+1)}),at({...spot,face:rail(order-1)})));
    const angle=Math.atan2(dot(up,right),dot(up,top))*180/Math.PI;
    return Math.abs(angle)<.5?0:Math.round(angle*10)/10;
  }
  function buttonArt(wrist,key){
    const art=key==='framework'?frameworkGlyph():glyph(bracerGlyph(key)),angle=cuffArtAngle(wrist,key);
    if(angle)art.style.transform=`rotate(${angle}deg)`;
    return art;
  }
  // ── ui/18-bracer-editor.js ──
  // The layout: the Bracer unrolled, one row per rail named for where it faces, Top first. Its
  // columns run along the arm as you see it held in front of you: on the left arm the wrist end
  // is on the right, on the right arm on the left. A button is chosen by pressing it (its options
  // open under its rail) and moved by choosing an empty slot, or dragged onto a slot (onto another
  // button swaps the two). An empty slot, pressed with nothing chosen, offers what can go there.
  // Works the same by touch, laser or mouse.
  function renderCuffEditor(native,wrist) {
    const keys=cuffKeys(wrist),slots=cuffSlots(wrist),rails=cuffRails(wrist),right=wrist.hand==='right';
    if(bracerEditButton&&!keys.includes(bracerEditButton))bracerEditButton='';
    if(bracerSlotOpen&&(bracerSlotOpen.face>7||bracerSlotOpen.slot>=slots))bracerSlotOpen=null;
    const occupant={};for(const key of keys){const spot=cuffSpot(wrist,key);occupant[spot.face+':'+cuffSlotOf(wrist,spot)]=key;}
    if(bracerSlotOpen&&occupant[bracerSlotOpen.face+':'+bracerSlotOpen.slot])bracerSlotOpen=null;
    const columns=Array.from({length:slots},(_,i)=>right?i:slots-1-i);
    const board=node('div',null,'fw-cuff-map');board.setAttribute('role','group');board.setAttribute('aria-label','Bracer layout');
    board.style.gridTemplateColumns=`minmax(96px,auto) repeat(${slots},minmax(30px,1fr))`;
    board.appendChild(node('span'));
    board.appendChild(append(node('span',null,'fw-cuff-ends'),node('span',right?'◂ Wrist':'◂ Elbow'),node('span',right?'Elbow ▸':'Wrist ▸')));
    const cells=[];let dragEnd=0;
    const pick=(face,slot)=>{
      if(Date.now()-dragEnd<400)return;
      const key=occupant[face+':'+slot];
      if(key){bracerEditButton=key===bracerEditButton?'':key;bracerSlotOpen=null;render();return;}
      // Empty: the chosen button moves here; with none chosen, what can be added here is offered.
      if(bracerEditButton){cuffMove(native,wrist,bracerEditButton,face,slot);return;}
      const same=bracerSlotOpen?.face===face&&bracerSlotOpen?.slot===slot;
      bracerSlotOpen=same?null:{face,slot};bracerCommandForm=false;render();
    };
    // The rails in the user's order; with the Bracer unlocked, a rail's name drags to reorder them
    // (or Alt+Up/Down on it), kept for both Bracers (set_bracer_rail_order).
    const railOrder=bracerRailOrder(),arranging=wrist.locked===false,railNames=[];
    const saveRailOrder=(order,from,to)=>{const next=order.filter(o=>o!==from);next.splice(Math.max(0,Math.min(7,to)),0,from);
      if(next.join()!==order.join())request('set_bracer_rail_order',{order:next});};
    for(const order of railOrder){
      const rail=rails.find(r=>r.order===order);
      const name=append(node('span',null,'fw-cuff-rail'+(arranging?' fw-rail-movable':'')),railGlyph(order,wrist.hand),
        append(node('span'),...[node('span',rail.name,'fw-cuff-rail-name'),rail.hint&&node('span',rail.hint,'fw-cuff-rail-hint')].filter(Boolean)));
      name.dataset.fwRail=String(order);railNames.push(name);
      if(arranging){
        name.tabIndex=0;name.title='Drag to reorder the rails';name.setAttribute('aria-label',rail.name+' rail: drag, or Alt+Up and Down, to reorder');
        name.addEventListener('keydown',event=>{
          if(!event.altKey||!['ArrowUp','ArrowDown'].includes(event.key))return;
          event.preventDefault();saveRailOrder(railOrder,order,railOrder.indexOf(order)+(event.key==='ArrowUp'?-1:1));
        });
        name.addEventListener('pointerdown',event=>{
          if(event.button!==0)return;event.preventDefault?.();event.stopPropagation?.();
          railDrag={order,id:event.pointerId,y:event.clientY,moved:false,to:railOrder.indexOf(order)};name.setPointerCapture?.(event.pointerId);
        });
        name.addEventListener('pointermove',event=>{
          if(!railDrag||railDrag.order!==order||event.pointerId!==railDrag.id)return;
          if(!railDrag.moved){if(Math.abs(event.clientY-railDrag.y)<6)return;railDrag.moved=true;holdRender();name.classList.add('fw-rail-dragging');}
          // Before the first row whose middle is below the pointer.
          let to=railNames.findIndex(other=>{const r=other.getBoundingClientRect?.();return r&&event.clientY<r.top+r.height/2;});
          if(to<0)to=railNames.length;
          for(const [i,other] of railNames.entries()){other.classList.toggle('fw-rail-before',i===to);other.classList.toggle('fw-rail-after',to===railNames.length&&i===railNames.length-1);}
          railDrag.to=to>railOrder.indexOf(order)?to-1:to;
        });
        const end=(event,cancel)=>{
          if(!railDrag||railDrag.order!==order||(event.pointerId!=null&&event.pointerId!==railDrag.id))return;
          const done=railDrag;railDrag=null;name.releasePointerCapture?.(done.id);
          for(const other of railNames)other.classList.remove('fw-rail-before','fw-rail-after','fw-rail-dragging');
          if(!done.moved)return;
          releaseRender();if(!cancel)saveRailOrder(railOrder,order,done.to);
        };
        name.addEventListener('pointerup',event=>end(event,false));
        name.addEventListener('pointercancel',event=>end(event,true));
      }
      board.appendChild(name);
      for(const slot of columns){
        const key=occupant[rail.face+':'+slot],where=`${rail.name} rail, slot ${slot+1} from the wrist`;
        const target=!key&&bracerSlotOpen?.face===rail.face&&bracerSlotOpen?.slot===slot;
        const cell=action(null,()=>pick(rail.face,slot),'fw-cuff-cell'+(key?' fw-filled':'')+(key&&key===bracerEditButton?' fw-selected':'')+
          (target?' fw-target':'')+(!key&&bracerEditButton?' fw-movable':''));
        cell.dataset.face=String(rail.face);cell.dataset.slot=String(slot);
        if(key){cell.appendChild(buttonArt(wrist,key));cell.title=cuffLabel(key)+(bracerTip(key)?' · '+bracerTip(key):'');
          cell.setAttribute('aria-label',`${cuffLabel(key)}: ${where}`);cell.setAttribute('aria-pressed',String(key===bracerEditButton));}
        else{cell.title=bracerEditButton?'Move '+cuffLabel(bracerEditButton)+' here':'Add a button here';
          cell.setAttribute('aria-label',(bracerEditButton?'Move '+cuffLabel(bracerEditButton)+' to ':'Add a button: ')+where);
          cell.setAttribute('aria-expanded',String(target));}
        cells.push(cell);board.appendChild(cell);
      }
      // What was chosen on this rail opens under it: the button's options, or the slot's choices.
      const chosen=bracerEditButton&&cuffSpot(wrist,bracerEditButton).face===rail.face;
      if(chosen||bracerSlotOpen?.face===rail.face){
        const drawer=node('div',null,'fw-cuff-drawer'),outer=content;content=drawer;
        try{if(chosen)renderCuffButton(native,wrist,bracerEditButton);else renderCuffPicker(native,wrist,rail,bracerSlotOpen.slot);}
        finally{content=outer;}
        board.appendChild(drawer);
      }
    }
    // While dragging: where it would go (the slot under the pointer is marked green when it fits,
    // blue to swap, red when there is no room).
    const notice=node('p',null,'fw-muted fw-cuff-notice');notice.setAttribute('aria-live','polite');
    let drag=null;
    const target=event=>cells.find(cell=>{const r=cell.getBoundingClientRect?.();
      return r&&event.clientX>=r.left&&event.clientX<r.left+r.width&&event.clientY>=r.top&&event.clientY<r.top+r.height;});
    const mark=cell=>{for(const other of cells)other.classList.remove('fw-drop','fw-swap','fw-blocked');
      if(!cell||!drag)return null;
      const plan=cuffPlan(wrist,drag.key,Number(cell.dataset.face),Number(cell.dataset.slot));
      cell.classList.add(plan.error?'fw-blocked':plan.swap?'fw-swap':'fw-drop');return plan;};
    board.dataset.fwTouchDrag='';
    board.addEventListener('pointerdown',event=>{
      const cell=event.target?.closest?.('.fw-cuff-cell')||cells.find(c=>c===event.target);
      const key=cell&&occupant[cell.dataset.face+':'+cell.dataset.slot];
      if(!key||event.button!==0)return;
      drag={key,id:event.pointerId,x:event.clientX,y:event.clientY,moved:false,cell:null};
    });
    board.addEventListener('pointermove',event=>{
      if(!drag||event.pointerId!==drag.id)return;
      if(!drag.moved){if(Math.hypot(event.clientX-drag.x,event.clientY-drag.y)<6)return;
        drag.moved=true;holdRender();board.setPointerCapture?.(drag.id);board.classList.add('fw-dragging');}
      drag.cell=target(event);const plan=mark(drag.cell);
      notice.textContent=!drag.cell?'Release outside the rails to cancel.':`${cuffLabel(drag.key)} → ${drag.cell.getAttribute('aria-label').replace(/^[^:]*: /,'')}: `+
        (plan.error||(plan.swap?'release to swap with '+cuffLabel(plan.swap):'release to place'));
    });
    const finish=(event,cancel)=>{
      if(!drag||(event.pointerId!=null&&event.pointerId!==drag.id))return;
      const done=drag;drag=null;mark(null);board.classList.remove('fw-dragging');notice.textContent='';
      if(!done.moved)return;
      dragEnd=Date.now();board.releasePointerCapture?.(done.id);
      const cell=cancel?null:target(event)||done.cell;
      if(cell){bracerSlotOpen=null;cuffMove(native,wrist,done.key,Number(cell.dataset.face),Number(cell.dataset.slot));}
      releaseRender();
    };
    board.addEventListener('pointerup',event=>finish(event,false));
    board.addEventListener('pointercancel',event=>finish(event,true));
    board.addEventListener('lostpointercapture',event=>finish(event,true));
    // Right-click: a button's options or its removal; on an empty slot, adding one there (or
    // moving the chosen button there).
    board.addEventListener('contextmenu',event=>{
      const cell=event.target?.closest?.('.fw-cuff-cell');if(!cell)return;
      const face=Number(cell.dataset.face),slot=Number(cell.dataset.slot),key=occupant[face+':'+slot];
      contextMenu(event,key?[
        [key===bracerEditButton?'Close Options':'Options',()=>{bracerEditButton=key===bracerEditButton?'':key;bracerSlotOpen=null;render();}],
        key!=='framework'&&['Remove',()=>{if(bracerEditButton===key)bracerEditButton='';cuffRemove(native,wrist,key);},true]]:[
        ['Add a Button Here',()=>{bracerEditButton='';bracerSlotOpen={face,slot};bracerCommandForm=false;render();}],
        bracerEditButton&&['Move '+cuffLabel(bracerEditButton)+' Here',()=>cuffMove(native,wrist,bracerEditButton,face,slot)]]);
    });
    block(board);block(notice);
  }
  // A chosen button's options, under its rail: what it is, its own rotation, and removing it.
  function renderCuffButton(native,wrist,key){
    const close=iconAction('close','Done with '+cuffLabel(key),()=>{bracerEditButton='';render();},'fw-cuff-drawer-close','close');
    const remove=key==='framework'?null:trashButton('Remove '+cuffLabel(key),()=>{bracerEditButton='';cuffRemove(native,wrist,key);});
    block(append(node('div',null,'fw-cuff-drawer-head'),buttonArt(wrist,key),
      append(node('span',null,'fw-cuff-drawer-text'),node('strong',cuffLabel(key)),
        node('span',key==='framework'?'Brings the other buttons out and puts them away.':bracerTip(key)||'Opens '+cuffLabel(key)+' on the Bracer’s panel.','fw-set-hint')),
      ...(remove?[remove]:[]),close));
    setting('Rotation',slideControl(cuffLabel(key)+' rotation',-180,180,15,wrist.buttonRotations?.[key]||0,
      value=>Math.round(value)+'°',value=>native.wrist({buttonRotations:{...(wrist.buttonRotations||{}),[key]:value}})),
      'Choose an empty slot to move it there.');
  }
  // An empty slot's choices, under its rail: every module, quick action and command not on this
  // Bracer yet (hover or point at one for what it does), and a new command of the user's own.
  function renderCuffPicker(native,wrist,rail,slot){
    const close=iconAction('close','Close',()=>{bracerSlotOpen=null;bracerCommandForm=false;render();},'fw-cuff-drawer-close','close');
    block(append(node('div',null,'fw-cuff-drawer-head'),
      append(node('span',null,'fw-cuff-drawer-text'),node('strong','Add a Button'),node('span',`${rail.name} rail, slot ${slot+1} from the wrist`,'fw-set-hint')),close));
    const on=new Set(wrist.rail||[]),add=key=>{bracerSlotOpen=null;bracerCommandForm=false;cuffMove(native,wrist,key,rail.face,slot);};
    const chip=(key,label=bracerName(key),tip=bracerTip(key))=>{
      const button=action(null,()=>add(key),'fw-cuff-chip');
      append(button,glyph(bracerGlyph(key)),node('span',label));
      button.setAttribute('aria-label','Add '+label+(tip?': '+tip:''));if(tip)button.title=tip;
      return button;
    };
    const section=(title,chips)=>{if(chips.length)block(node('div',title,'fw-cuff-section'),append(node('div',null,'fw-cuff-tray'),...chips));};
    section('Modules',Object.keys(BRACER_NAMES).filter(id=>!BRACER_QUICK[id]&&!on.has(id)).map(id=>chip(id)));
    section('Quick Actions',[...Object.keys(BRACER_QUICK),...Object.keys(BRACER_RUN).filter(id=>!BRACER_UNLISTED.has(id)).map(id=>'run:'+id)].filter(key=>!on.has(key)).map(key=>chip(key)));
    // The user's own: Controls' commands (programs or command lines run on the Frame).
    const catalog=bracerCatalog();
    const commands=(catalog?.status?.catalog||[]).filter(item=>item.id.startsWith('command:')&&!on.has('run:'+item.id));
    const own=commands.map(item=>chip('run:'+item.id,item.label,'Runs '+item.label+' on the Frame.'));
    const create=action(null,()=>{bracerCommandForm=!bracerCommandForm;render();},'fw-cuff-chip fw-cuff-new'+(bracerCommandForm?' fw-on':''));
    append(create,glyph('add'),node('span','New Command'));create.setAttribute('aria-expanded',String(bracerCommandForm));
    create.title='A program or command line of your own, run on the Frame when the button is pressed: another app, a script, anything.';
    section('Your Own',[...own,create]);
    if(!catalog)block(node('p','Reading your commands…','fw-muted'));
    else if(catalog.error)block(node('p',catalog.error,'fw-error'));
    if(bracerCommandForm)renderCommandForm(native,wrist,rail,slot,catalog);
  }
  // A new command: a name for its button and what to run. Saved with Controls' commands (Controls
  // → More lists them too), then put on this slot.
  function renderCommandForm(native,wrist,rail,slot,catalog){
    const name=field('Name, as on its button',bracerCommandDraft.name,'bracer-command-name');name.maxLength=40;name.setAttribute('aria-label','Command name');
    const line=field('Command, e.g. flatpak run org.example.App',bracerCommandDraft.line,'bracer-command-line');line.maxLength=512;line.setAttribute('aria-label','Command to run');
    // (Kept as it is typed: the page is drawn again whenever the Frame's state changes.)
    name.addEventListener('input',()=>{bracerCommandDraft.name=name.value;});line.addEventListener('input',()=>{bracerCommandDraft.line=line.value;});
    const save=action('Add Command',async()=>{
      const label=name.value.trim(),argv=splitCommand(line.value);
      if(!label||!argv.length){setError('Give the command a name and something to run.');return;}
      const list=catalog?.settings?.commands||[],taken=new Set((catalog?.status?.catalog||[]).map(item=>item.id.replace(/^command:/,'')));
      if(list.length>=16){setError('Controls keeps up to 16 commands. Remove one under Controls → More.');return;}
      let id=label.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-+|-+$/g,'').slice(0,28)||'command';
      for(let n=2,base=id;taken.has(id);n++)id=base+'-'+n;
      const reply=await call('set_controls',{changes:[[['commands'],[...list,{id,name:label,argv}]]]},15000);
      if(!reply.ok){setError(reply.error||'The command was not saved');return;}
      bracerControls=reply.value;bracerCommandForm=false;bracerSlotOpen=null;bracerCommandDraft={name:'',line:''};
      cuffMove(native,wrist,'run:command:'+id,rail.face,slot);
    },'fw-primary');
    block(append(node('div',null,'fw-cuff-command'),name,line,save));
    block(node('p','Runs on the Frame as you, without a shell: a program and its arguments. Put a script in ~/.config/framework/commands for more.','fw-muted'));
  }
  // A command line as a program and its arguments: split at spaces, "quoted" or 'quoted' parts kept whole.
  function splitCommand(text){
    const out=[];let word='',quote='',started=false;
    for(const ch of String(text||'').trim()){
      if(quote){if(ch===quote)quote='';else word+=ch;continue;}
      if(ch==='"'||ch==="'"){quote=ch;started=true;continue;}
      if(/\s/.test(ch)){if(started||word){out.push(word);word='';started=false;}continue;}
      word+=ch;
    }
    if(started||word)out.push(word);
    return out.filter(part=>part.length).slice(0,16);
  }
  // Controls' settings and actions (its commands), asked for when the Bracer's buttons are shown.
  function bracerCatalog(){
    if(Date.now()-bracerControlsAt>30000&&!frameOffline){
      bracerControlsAt=Date.now();
      call('controls_status').then(reply=>{
        const next=reply.ok?reply.value:{error:reply.error||'Controls did not answer'};
        if(JSON.stringify(next)!==JSON.stringify(bracerControls)){bracerControls=next;renderSoon();}
      });
    }
    return bracerControls;
  }
  // The PC's 3D preview: the Bracer to scale, turned with the mouse. Every button shows: those on
  // the far side faintly, and the arm's buttons faintly while the Bracer is retracted. Each rail's
  // name is written at its elbow end. Pressing a button uses it as in the headset; dragging one
  // onto a slot moves it there (onto another button swaps the two).
  function renderCuffStage(wrist,native) {
    // Its view controls at the top, centred; the model under them, as tall as it can turn to be.
    if(!bracerStage){bracerStage=append(node('section',null,'fw-group fw-bracer-box'),
      node('div',null,'fw-cuff-view'),node('div',null,'fw-bracer-stage fw-cuff-stage'));bracerStage.dataset.fwGroup='Preview';}
    const stage=bracerStage.children[1];stage._cuffWrist=wrist;stage._native=native;
    // A button drag whose pointer was lost (it never heard the release) ends here: left in place,
    // that button stopped following the camera and sat on the far rails as the model turned.
    if(stage._moving&&stage._moving.button.hasPointerCapture?.(stage._moving.id)!==true)stage._moving.button._endDrag?.();
    stage.setAttribute('aria-label','Rotate Bracer preview');stage.setAttribute('role','group');stage.tabIndex=0;
    stage.style.touchAction='none';stage.style.cursor=stage._orbitDrag?'grabbing':'grab';
    const orbit=bracerCameras[bracerSelection],{dot,mul,add,sub,unit,cross,turn}=cuffMath;
    const keys=cuffKeys(wrist),rails=cuffRails(wrist);
    const viewFace=bracerPreviewFace??(keys.includes('framework')?cuffSpot(wrist,'framework').face:cuffRailFace(wrist,0));
    const redraw=()=>{
      if(stage._orbitFrame)return;
      if(window.requestAnimationFrame)stage._orbitFrame=window.requestAnimationFrame(()=>{stage._orbitFrame=0;stage._paintCamera?.();});
      else stage._paintCamera?.();
    };
    if(!stage._orbitBound){
      stage._orbitBound=true;stage.dataset.fwTouchDrag='';const wrap=value=>((value+180)%360+360)%360-180;
      stage.addEventListener('pointerdown',event=>{
        if(![0,2].includes(event.button)||(event.button===0&&event.target?.closest?.('button,iframe,input,select')))return;
        event.preventDefault();event.stopPropagation();holdRender();
        stage._orbitDrag={id:event.pointerId,x:event.clientX,y:event.clientY,...bracerCameras[bracerSelection]};
        stage.setPointerCapture?.(event.pointerId);stage.style.cursor='grabbing';
      });
      stage.addEventListener('pointermove',event=>{
        const drag=stage._orbitDrag;if(!drag||drag.id!==event.pointerId)return;
        if(event.buttons===0){finish(event);return;}   // its release went elsewhere
        const camera=bracerCameras[bracerSelection],dx=event.clientX-drag.x,dy=event.clientY-drag.y;
        if(event.shiftKey)camera.roll=wrap(drag.roll+dx*.6);
        else{camera.yaw=wrap(drag.yaw+dx*.6);camera.pitch=wrap(drag.pitch+dy*.6);}
        redraw();
      });
      function finish(event){
        const drag=stage._orbitDrag;if(!drag||(event.pointerId!=null&&drag.id!==event.pointerId))return;
        stage._orbitDrag=null;stage.releasePointerCapture?.(drag.id);stage.style.cursor='grab';releaseRender();
      }
      for(const name of ['pointerup','pointercancel','lostpointercapture'])stage.addEventListener(name,finish);
      // A release the stage never hears (its capture lost) still ends the turn.
      for(const name of ['pointerup','pointercancel'])window.addEventListener?.(name,finish);
      stage.addEventListener('contextmenu',event=>event.preventDefault());
      stage.addEventListener('keydown',event=>{
        const camera=bracerCameras[bracerSelection];
        if(event.key==='Home'){Object.assign(camera,{yaw:0,pitch:0,roll:0});camera.base=null;}
        else if(event.key==='ArrowLeft'||event.key==='ArrowRight'){
          const key=event.shiftKey?'roll':'yaw';camera[key]=wrap(camera[key]+(event.key==='ArrowLeft'?-6:6));
        }else if(event.key==='ArrowUp'||event.key==='ArrowDown')camera.pitch=wrap(camera.pitch+(event.key==='ArrowUp'?-6:6));
        else return;event.preventDefault();redraw();
      });
    }
    if(!bracerWindow){bracerFrame=makeBracerFrame();bracerScreen=append(node('div',null,'fw-bracer-screen'),bracerFrame);
      bracerWindow=append(node('div',null,'fw-bracer-window'),bracerScreen);stage.appendChild(bracerWindow);
      bracerShown='';bracerTarget=null;bracerArmShown=bracerArmOut=bracerOpen;}
    const old=new Set([bracerWindow,...bracerArm.values()]);for(const child of Array.from(stage.children))if(!old.has(child))child.remove();
    for(const child of Array.from(bracerStage.children).slice(2))child.remove();
    const width=Math.max(200,content.clientWidth-40),shape=cuffShape(wrist),basis=cuffBasis(wrist);
    const point=local=>cuffBodyPoint(local,wrist,basis),centre=point([0,shape.length*shape.scale/2,0]);
    const away=wrist.hand==='right'?1:-1;
    const resetCamera=face=>{
      bracerPreviewFace=face;Object.assign(orbit,{yaw:0,pitch:0,roll:0});orbit.base=null;renderCuffStage(wrist,native);
    };
    // The camera looks at the chosen rail from outside. It is aimed again whenever what it was
    // aimed from changes (the fit, the arm, the rail), keeping the user's turns: aimed once and
    // kept, a change left it looking from the old side, the buttons behind the shell.
    const baseFor=JSON.stringify([viewFace,away,basis.down,basis.circum,basis.face]);
    const getBase=()=>{
      if(!orbit.base||orbit.baseFor!==baseFor){const t=viewFace*Math.PI/4,radial=unit(add(mul(basis.circum,Math.sin(t)),mul(basis.face,Math.cos(t))));
        const x=mul(basis.down,away);orbit.base=[x,unit(cross(radial,x)),radial];orbit.baseFor=baseFor;}
      return orbit.base;
    };
    const radius=along=>(shape.radius+shape.flare*along/shape.length)/Math.cos(Math.PI/8);
    const k=Math.min((width-150)/(shape.length*shape.scale+.04),330/(2*Math.hypot(shape.length*.5,shape.radius+shape.flare)*shape.scale+.06),1600);
    // The model turns freely about its middle: it stays within this far of it (its rails' names just past it).
    const reach=Math.ceil((Math.hypot(shape.length*.5,shape.radius+shape.flare)*shape.scale+.012)*k+24);
    const panelW=(wrist.panelWidth||.22)*k,panelH=bracerModule?(wrist.panelHeight||.16)*k:0,top=panelH+(bracerModule?35:0),height=top+2*reach;
    stage.style.width=width+'px';stage.style.height=height+'px';stage.classList.toggle('fw-arm-out',bracerArmOut);
    const svg=svgNode('svg',{viewBox:`0 0 ${width} ${height}`,class:'fw-cuff-wire'});svg.style.height=height+'px';stage.insertBefore(svg,bracerWindow);
    const surfaces=[];
    for(let face=0;face<8;face++){
      const points=[];for(const [along,edge] of [[0,-.5],[shape.length,-.5],[shape.length,.5],[0,.5]]){
        const t=(face+edge)*Math.PI/4;points.push(point([Math.sin(t)*radius(along)*shape.scale,along*shape.scale,Math.cos(t)*radius(along)*shape.scale]));
      }
      const polygon=svgNode('polygon',{fill:'var(--fw-accent)','fill-opacity':Math.max(.015,Math.min(.35,wrist.shellOpacity??.045)),
        stroke:'var(--fw-accent)','stroke-opacity':.3,'stroke-width':1});svg.appendChild(polygon);
      // Its name, just past the elbow end.
      const label=svgNode('text',{'text-anchor':'middle','font-size':11,class:'fw-cuff-rail-label'});label.textContent=rails[face].name;
      const t=face*Math.PI/4,r=radius(shape.length),end=along=>point([Math.sin(t)*r*shape.scale,along*shape.scale,Math.cos(t)*r*shape.scale]);
      surfaces.push({face,polygon,points,label,labelAt:end(shape.length+.012),labelFrom:end(shape.length),
        radial:unit(add(mul(basis.circum,Math.sin(t)),mul(basis.face,Math.cos(t)))),centre:point(cuffPoint({face,along:shape.length/2,across:0},wrist))});
    }
    // The controller, where the hand holds it: on the arm's line out of the Bracer's wrist opening,
    // as far out as the controller is from it (the fit moves the Bracer along and around the arm).
    const mouth=basis.root,reachOut=Math.min(-.03,dot(sub([0,0,0],mouth),basis.down)),handPoint=add(mouth,mul(basis.down,reachOut));
    const handLine=svgNode('line',{stroke:'var(--fw-inactive)','stroke-width':1.5,'stroke-dasharray':'3 4','stroke-linecap':'round'});svg.appendChild(handLine);
    const hand=svgNode('circle',{r:7,fill:'none',stroke:'var(--fw-inactive)','stroke-width':2});svg.appendChild(hand);
    const originLabel=svgNode('text',{fill:'var(--fw-inactive)','font-size':12,'text-anchor':'middle'});originLabel.textContent='Controller';svg.appendChild(originLabel);
    for(const surface of surfaces)svg.appendChild(surface.label);
    const buttons=[],visible=new Set();
    for(const key of keys){
      visible.add(key);
      let button=bracerArm.get(key);
      if(!button){
        button=action(null,()=>{
          if(Date.now()-(button._movedAt||0)<400)return;
          if(key==='framework')bracerPress({open:!bracerOpen});
          else if(bracerOpen)bracerPress({page:bracerModule===key?'':key});
        },'fw-bracer-arm');
        bindCuffDrag(stage,button,key);bracerArm.set(key,button);stage.appendChild(button);
      }
      const retracted=key!=='framework'&&!bracerOpen;
      button.className='fw-bracer-arm'+((key==='framework'?bracerOpen:bracerModule===key)?' fw-active':'')+(retracted?' fw-retracted':'');
      const artwork=key==='framework'&&frameworkIconTree?'framework:icon':key;   // drawn again once the icon arrives
      if(button.dataset.fwArtwork!==artwork){button.replaceChildren(key==='framework'?frameworkGlyph():glyph(bracerGlyph(key)));button.dataset.fwArtwork=artwork;}
      button.setAttribute('aria-label',key==='framework'?'FrameWork button: '+(bracerOpen?'retract the Bracer':'open the Bracer'):bracerName(key));
      button.setAttribute('aria-pressed',String(key==='framework'?bracerOpen:bracerModule===key));
      button.title=cuffLabel(key)+' · '+cuffWhere(wrist,cuffSpot(wrist,key),rails)+(retracted?' (retracted: press the FrameWork button)':'');
      const frame=cuffButtonFrame(cuffSpot(wrist,key),wrist,key,basis);
      if(key!=='framework')frame.origin=add(frame.origin,mul(frame.face,.002*shape.scale));
      const size=cuffSize(wrist,key)*shape.scale*k;
      button.style.width=size+'px';button.style.height=size+'px';
      buttons.push({key,button,frame,size,retracted,enabled:key==='framework'||WRIST_ENABLED[key]?.()!==false});
    }
    for(const [key,button] of bracerArm)if(!visible.has(key)){button.remove();bracerArm.delete(key);}
    let handle=null;
    if(wrist.locked===false){
      const frame=cuffButtonFrame({face:cuffHandleFace(wrist),along:(wrist.handleAlong??.5)*shape.length,across:0},wrist,'',basis);
      const at=add(frame.origin,mul(frame.face,(wrist.handleOffset??.025)*shape.scale));
      const circle=svgNode('circle',{r:10,fill:'var(--fw-surface)',stroke:'var(--fw-accent-blue)','stroke-width':2}),
        label=svgNode('text',{'text-anchor':'middle',fill:'var(--fw-text)','font-size':12});label.textContent='Move handle';svg.appendChild(circle);svg.appendChild(label);handle={at,circle,label};
    }
    stage._paintCamera=()=>{
      let [x,y,z]=getBase();[x,z]=turn(x,z,20+orbit.yaw);[y,z]=turn(y,z,orbit.pitch);[x,y]=turn(x,y,orbit.roll);
      const project=world=>{const local=sub(world,centre);return [width/2+dot(local,x)*k,top+reach-dot(local,y)*k];};
      stage._project=project;stage._view=z;
      // The rail turned most toward you is the one marked and named, however the model was turned:
      // marking the rail it was first aimed at put that outline on the far side, seen through the
      // near rail, so Top looked to have moved to the bottom. The far side's edges are dashed.
      const near=surfaces.reduce((a,b)=>dot(b.radial,z)>dot(a.radial,z)?b:a).face;stage._facingFace=near;
      for(const surface of [...surfaces].sort((a,b)=>dot(sub(a.centre,b.centre),z))){
        const facing=dot(surface.radial,z),at=project(surface.labelAt),from=project(surface.labelFrom);
        surface.polygon.setAttribute('points',surface.points.map(p=>project(p).join(',')).join(' '));
        surface.polygon.setAttribute('stroke-opacity',surface.face===near?'.8':facing>0?'.3':'.15');
        surface.polygon.setAttribute('stroke-dasharray',facing>0?'':'3 4');
        svg.insertBefore(surface.polygon,handLine);
        surface.label.setAttribute('x',at[0]);surface.label.setAttribute('y',at[1]+4);
        surface.label.setAttribute('text-anchor',Math.abs(at[0]-from[0])<2?'middle':at[0]<from[0]?'end':'start');
        surface.label.setAttribute('opacity',facing>-.15?String(Math.min(1,.35+facing)):'0');
        surface.label.setAttribute('fill',surface.face===near?'var(--fw-accent)':'var(--fw-inactive)');
      }
      const facingText=`Facing: ${rails[near].name} rail`;
      if(stage._facingLabel&&stage._facingLabel.textContent!==facingText)stage._facingLabel.textContent=facingText;
      // The controller (it can stand past the model): kept at the stage's edge then.
      const handAt=project(handPoint),mouthAt=project(mouth),cx=Math.max(8,Math.min(width-8,handAt[0])),cy=Math.max(top+8,Math.min(height-8,handAt[1]));
      hand.setAttribute('cx',cx);hand.setAttribute('cy',cy);
      handLine.setAttribute('x1',mouthAt[0]);handLine.setAttribute('y1',mouthAt[1]);handLine.setAttribute('x2',cx);handLine.setAttribute('y2',cy);
      originLabel.setAttribute('x',Math.max(40,Math.min(width-40,handAt[0])));originLabel.setAttribute('y',Math.max(top+18,Math.min(height-8,handAt[1]+24)));
      for(const {key,button,frame,size,enabled,retracted} of buttons){
        const facing=dot(frame.face,z)>=Math.cos(Math.min(85,(wrist.angle??45)+(key==='framework'?0:10))*Math.PI/180);
        const front=dot(frame.face,z)>0;
        // The far side stays visible, faintly, so the whole layout can be seen from any angle.
        button.style.display='';button.style.opacity=!front?'.22':retracted||!facing?'.5':'';
        button.style.pointerEvents=facing&&enabled?'auto':'none';button.disabled=!enabled||!facing;
        button.dataset.fwFacing=String(facing);button.dataset.fwFace=String(cuffSpot(wrist,key).face);
        if(stage._moving?.button===button)continue;
        const at=project(frame.origin);button.style.left=(at[0]-size/2)+'px';button.style.top=(at[1]-size/2)+'px';
        button.style.transform=`matrix(${dot(frame.across,x)},${-dot(frame.across,y)},${-dot(frame.up,x)},${dot(frame.up,y)},0,0)`;
        button.style.zIndex=String(100+Math.round(dot(sub(frame.origin,centre),z)*100));
      }
      if(handle){const at=project(handle.at);handle.circle.setAttribute('cx',at[0]);handle.circle.setAttribute('cy',at[1]);handle.label.setAttribute('x',at[0]);handle.label.setAttribute('y',at[1]-17);}
    };
    stage._paintCamera();
    bracerWindow.style.display=bracerModule?'block':'none';bracerWindow.style.left=Math.max(0,(width-panelW)/2)+'px';bracerWindow.style.top='0px';
    bracerWindow.style.width=Math.min(width,panelW)+'px';bracerWindow.style.height=panelH+'px';
    const zoom=wrist.panelZoom||1,cssW=(wrist.panelWidth||.22)*3125/zoom,cssH=(wrist.panelHeight||.16)*3125/zoom;
    bracerFrame.style.width=Math.round(cssW)+'px';bracerFrame.style.height=Math.round(cssH)+'px';bracerFrame.style.transform=`scale(${Math.min(width,panelW)/cssW})`;
    bracerAnim=wrist.anim??220;bracerRetractAfter=wrist.retractAfter||0;stage.style.setProperty('--fw-bracer-anim',bracerAnim+'ms');bracerSync();
    // Turning to face each rail in turn, by name.
    // Round the rails in the layout's order.
    const step=by=>{const list=bracerRailOrder(),at=list.indexOf(rails[stage._facingFace??viewFace].order);resetCamera(cuffRailFace(wrist,list[(at+by+8)%8]));};
    const previous=action('‹',()=>step(-1)),next=action('›',()=>step(1));
    previous.setAttribute('aria-label','Turn to the previous rail');next.setAttribute('aria-label','Turn to the next rail');
    const facing=node('span',`Facing: ${rails[stage._facingFace??viewFace].name} rail`,'fw-cuff-facing');facing.setAttribute('aria-live','polite');stage._facingLabel=facing;
    bracerStage.children[0].replaceChildren(previous,facing,next,action('Reset View',()=>resetCamera(null),'fw-cuff-reset'));
    // How to use it is the preview's tooltip; the line under it speaks only while a button is dragged.
    bracerStage.title='Drag the model to turn it; Shift-drag rolls it. Drag a button to another slot to move it, or onto another button to swap them. Right-click a button to remove it.';
    const notice=node('p','','fw-muted fw-cuff-notice');
    notice.setAttribute('aria-live','polite');stage._notice=notice;bracerStage.appendChild(notice);
  }
  // Moving a button in the 3D preview: once the pointer has moved a little, the slots on the near
  // side are marked and the nearest one under the pointer is chosen; releasing moves the button
  // there through the same rules as the layout. A press without moving stays a press.
  function bindCuffDrag(stage,button,key){
    let drag=null;
    const slotsInView=()=>{
      const wrist=stage._cuffWrist,basis=cuffBasis(wrist),z=stage._view,list=[];
      for(let face=0;face<8;face++)for(let slot=0;slot<cuffSlots(wrist);slot++){
        const frame=cuffButtonFrame({face,along:cuffAlong(wrist,slot),across:0},wrist,key,basis);
        if(cuffMath.dot(frame.face,z)<.15)continue;
        const [x,y]=stage._project(frame.origin),plan=cuffPlan(wrist,key,face,slot);
        const dot=svgNode('circle',{cx:x,cy:y,r:7,class:'fw-cuff-target'+(plan.error?' fw-blocked':plan.swap?' fw-swap':'')});
        stage.querySelector?.('.fw-cuff-wire')?.appendChild(dot);list.push({face,slot,x,y,plan,dot});
      }
      return list;
    };
    button.addEventListener('pointerdown',event=>{
      if(event.button!==0||!stage._native||!stage._project)return;
      if(drag)finish({pointerId:null},true);
      event.stopPropagation();drag={id:event.pointerId,x:event.clientX,y:event.clientY,moved:false,targets:[],choice:null};
      button.setPointerCapture?.(event.pointerId);
      // The release, even where the button never hears it (its capture lost), ends the drag.
      window.addEventListener?.('pointerup',released);window.addEventListener?.('pointercancel',released);
    });
    button.addEventListener('pointermove',event=>{
      if(!drag||event.pointerId!==drag.id)return;
      if(event.buttons===0){finish(event,true);return;}   // its release went elsewhere
      if(!drag.moved){if(Math.hypot(event.clientX-drag.x,event.clientY-drag.y)<6)return;
        drag.moved=true;holdRender();stage._moving={button,id:drag.id};drag.targets=slotsInView();
        drag.left=parseFloat(button.style.left)||0;drag.top=parseFloat(button.style.top)||0;button.classList.add('fw-moving');}
      const dx=event.clientX-drag.x,dy=event.clientY-drag.y;
      button.style.left=(drag.left+dx)+'px';button.style.top=(drag.top+dy)+'px';
      const half=(parseFloat(button.style.width)||0)/2,cx=drag.left+half+dx,cy=drag.top+half+dy;
      let best=null;for(const spot of drag.targets){const d=Math.hypot(spot.x-cx,spot.y-cy);if(d<36&&(!best||d<best.d))best={...spot,d};}
      for(const spot of drag.targets)spot.dot.classList?.toggle('fw-chosen',!!best&&spot.dot===best.dot);
      drag.choice=best;
      if(stage._notice)stage._notice.textContent=!best?'Move onto a slot on the near side, or release to cancel.':
        `${cuffLabel(key)} → ${RAIL_NAMES[cuffRails(stage._cuffWrist)[best.face].order]} rail, slot ${best.slot+1} from the wrist: `+
        (best.plan.error||(best.plan.swap?'release to swap with '+cuffLabel(best.plan.swap):'release to place'));
    });
    const released=event=>finish(event,event.type==='pointercancel');
    const finish=(event,cancel)=>{
      if(!drag||(event.pointerId!=null&&event.pointerId!==drag.id))return;
      const done=drag;drag=null;button.releasePointerCapture?.(done.id);
      window.removeEventListener?.('pointerup',released);window.removeEventListener?.('pointercancel',released);
      if(!done.moved)return;
      button._movedAt=Date.now();if(stage._moving?.button===button)stage._moving=null;button.classList.remove('fw-moving');
      if(stage._notice)stage._notice.textContent='';
      for(const spot of done.targets)spot.dot.remove();
      if(!cancel&&done.choice&&!done.choice.plan.error)cuffMove(stage._native,stage._cuffWrist,key,done.choice.face,done.choice.slot);
      stage._paintCamera?.();releaseRender();
    };
    button._endDrag=()=>finish({pointerId:null},true);
    button.addEventListener('pointerup',event=>finish(event,false));
    button.addEventListener('pointercancel',event=>finish(event,true));
    button.addEventListener('lostpointercapture',event=>finish(event,true));
    // Right-click in the preview: remove it (the FrameWork button stays).
    button.addEventListener('contextmenu',event=>{
      if(!stage._native)return;
      contextMenu(event,[key!=='framework'&&['Remove '+cuffLabel(key),()=>cuffRemove(stage._native,stage._cuffWrist,key),true]]);
    });
  }
  // A Bracer's settings, the same in the headset (Settings → Bracers) and on the PC (Frame
  // Controls → Bracer): which Bracer and whether it shows at the top, then three tabs. Buttons:
  // the layout, what is on it, sizes. Fit: the body and where it sits. Behavior: how it responds.
  function wristSettings(native) {
    const wrist = native.wristSettings;
    if(!wrist){group('',bracerArms);block(node('p','This Bracer needs the updated Frame runtime. Quit SteamVR normally to load the update.','fw-muted'));return;}
    if(typeof wrist.bracerRadius!=='number'){
      group('',bracerArms);
      statusBanner('warn','Frame update ready','Quit SteamVR normally on the Frame to load the Bracer controls.');return;
    }
    if(typeof wrist.bracerFlare!=='number' || typeof wrist.buttonRotation!=='number' || typeof wrist.handleAlong!=='number' || !wrist.buttonSizingKnown)
      statusBanner('warn','Frame update ready','The newest Bracer controls load after a normal SteamVR restart on the Frame.');
    // Where each side of the wrist starts (left-hand values; the right hand is their mirror
    // image): the inner wrist, or the back of the wrist like a watch. Used by Reset and Default Location.
    const placeStart = {
      inner: {side:-0.035, lift:0.055, along:0.19, tilt:0, roll:65, spin:60},
      watch: {side:-0.08, lift:0.055, along:0.19, tilt:0, roll:-65, spin:60}};
    const menuStart = {railTurn:0, panelX:0, panelY:0.01, panelZ:0, panelTilt:0, panelTurn:0, panelRoll:0};
    const sizeStart = {size:0.045, angle:45, touch:0.015, railSize:0.045, railStep:0.04, panelWidth:0.22,
      panelHeight:0.16, panelZoom:1};
    const place = wrist.place === 'watch' ? 'watch' : 'inner';
    const defaults = {...sizeStart, ...placeStart[place], ...menuStart, anim:220};
    const placeKeys = [...Object.keys(placeStart.inner), ...Object.keys(menuStart)];
    const here = () => {
      const spot = {};
      for (const key of placeKeys) spot[key] = typeof wrist[key] === 'number' ? wrist[key] : defaults[key];
      return spot;
    };
    const stepper = (label, key, step, low, high, shown, hint = '') => {
      const value = typeof wrist[key] === 'number' ? wrist[key] : defaults[key];
      const set = next => native.wrist({[key]:Math.round(Math.max(low, Math.min(high, next)) * 10000) / 10000});
      setting(label, stepControl(label, shown(value), () => set(value - step), () => set(value + step),
        {canLess:value > low + 1e-6, canMore:value < high - 1e-6}), hint);
    };
    const slider = (label, key, low, high, step, fallback, format, hint = '', commit = null) => {
      const value = typeof wrist[key] === 'number' ? wrist[key] : fallback;
      setting(label, slideControl(label, low, high, step, value, format, commit || (next => native.wrist({[key]:next}))), hint, {stack:true});
    };
    const choice = (label, options, current, apply, hint = '') =>
      setting(label, segmented(label, options, current, apply), hint);
    const nearest = (options, value, fallback) => typeof value !== 'number' ? fallback :
      options.reduce((best, [option]) => Math.abs(option - value) < Math.abs(best - value) ? option : best, options[0][0]);
    const cm = value => (Math.round(value * 1000) / 10).toFixed(1) + ' cm';
    const degrees = value => Math.round(value) + '°';
    const percent = value => Math.round(value * 100) + '%';
    const inputs = [['touch', 'Touch'], ['laser', 'Laser'], ['both', 'Both']];
    // Sizes as the usual S/M/L frames, each standing for a size in metres.
    const metreSizes = (label, noun, values, current, key) => {
      const names = ['small', 'medium', 'large'];
      const index=typeof current==='number'?values.findIndex(value=>Math.abs(value-current)<1e-5):1;
      setting(label, sizeControl(noun, names[index], size => fitCuff(native,wrist,key,values[names.indexOf(size)]), 'fwWristSize'),
        `${cm(current??values[1])} across${index<0?' (a custom size)':''}.`, {group:label});
    };
    const armName=wrist.hand==='right'?'Right':'Left';
    group('', () => {
      bracerArms();
      if (wrist.on === false) { block(node('p',`The ${armName} Bracer is off. Turn it on above to set it up.`,'fw-muted')); return; }
      // Editing by hand: the lock (in the PC app, the one in the VR Preview's header).
      if(!desktopControls)setting('Edit Bracer',editLock(wrist.locked===false,'the Bracer',()=>native.wrist({locked:wrist.locked===false})),
        wrist.locked===false?'Unlocked: move the Bracer and its buttons by hand, and reorder the layout’s rails. Lock it when done.':
          'Unlock to arrange the Bracer by hand.');
    });
    if (wrist.on === false) return;
    const section=subnav('bracer-'+bracerSelection,'Bracer sections',[['buttons','Buttons'],['fit','Fit'],['behavior','Behavior']]);
    if(section==='buttons'){
      group('Layout',()=>{
        switchSetting('FrameWork Button',wrist.frameworkButton!==false,frameworkButton=>native.wrist({frameworkButton}),
          {hint:'The launcher that brings the other buttons out and puts them away. Off: they stay out.'});
        renderCuffEditor(native,wrist);
      },wrist.locked===false?'Drag a rail’s name to reorder the rails':'Press an empty slot to add a button');
      group('Size and Spacing',()=>{
        metreSizes('FrameWork Button Size','Framework button',[.035,.045,.06],wrist.size,'size');
        metreSizes('Other Button Size','module buttons',[.035,.045,.06],wrist.railSize,'railSize');
        slider('Slot Spacing','railStep',.025,.10,.005,.04,cm,'Distance between slots along a rail; never less than the buttons need.',
          value=>fitCuff(native,wrist,'railStep',value));
        slider('All Button Rotation','buttonRotation',-180,180,15,0,degrees,'Turns the artwork of every button on this Bracer.');
      });
    }else if(section==='fit'){
      // Easy setup: one Bracer placed as the other's mirror image on the other arm.
      const pair=panelControls(false), arms=bracersByHand(pair);
      const from=primaryBracerHand(pair), to=from==='left'?'right':'left';
      const [,source]=arms[from], [target,destination]=arms[to];
      if(source&&destination&&typeof pair.wrist==='function')group('',()=>{
        setting('Mirror Configuration',action('Copy Primary to Secondary',()=>pair.wrist({...mirroredBracer(source),bracer:target})),
          `Mirror the ${from} Bracer’s fit onto the ${to} Bracer.`);
      });
      group('Body',()=>{
        for(const [key,label,low,high,step,fallback,format,hint] of [
          ['bracerScale','Overall Scale',.5,2,.05,1,percent,'Scales the body, buttons and touch targets together.'],
          ['bracerLength','Length',.12,.6,.01,.36,cm,''],['bracerRadius','Wrist Radius',.03,.12,.005,.065,cm,''],
          ['bracerFlare','Elbow Flare',0,.10,.005,0,cm,'Widens the elbow end without changing the wrist end.'],
          ['shellOpacity','Body Opacity',0,.35,.01,.045,percent,'']])
          slider(label,key,low,high,step,fallback,format,hint,next=>fitCuff(native,wrist,key,next));
      });
      group('Position on the Arm',()=>{
        for(const [key,label,low,high,step,fallback,format] of [
          ['side','Across the Arm',-.3,.3,.005,-.035,cm],['lift','Away from the Controller',-.2,.3,.005,.055,cm],
          ['along','Along the Arm',-.15,.6,.005,.19,cm],['tilt','Tilt',-90,90,5,0,degrees],
          ['roll','Roll',-180,180,5,65,degrees],['spin','Turn',-180,180,5,60,degrees]])
          slider(label,key,low,high,step,fallback,format,'',next=>fitCuff(native,wrist,key,next));
      });
      group('Movement Handle',()=>{
        // The page's own list (a native <select> cannot open inside the headset's panel).
        const rails=cuffRails(wrist),face=cuffHandleFace(wrist),automatic=!(Number.isInteger(wrist.handleFace)&&wrist.handleFace>=0);
        const railName=rail=>rail.name+(rail.order===5?' (default)':'');
        dropdownSetting('Handle Rail','Handle Rail: choose a rail',railName(rails[face]),handleRailOpen,
          ()=>{handleRailOpen=!handleRailOpen;render();},options=>{
            for(const rail of [...rails].sort((a,b)=>a.order-b.order)){
              const chosen=rail.face===face;
              const button=action(railName(rail),()=>{handleRailOpen=false;native.wrist({handleFace:rail.order===5?-1:rail.face});render();},
                chosen?'fw-on':'');
              button.setAttribute('role','option');button.setAttribute('aria-selected',String(chosen));
              options.appendChild(button);
            }
          }, action('Reset Handle',()=>native.wrist({handleFace:-1,handleAlong:.5,handleOffset:.025,handleRotation:0})));
        block(node('p',`The rail the handle stands on while the Bracer is unlocked${automatic?'; Bottom Inner follows the Bracer’s fit':''}. `+
          'It turns to face you wherever the arm is held.','fw-muted'));
        slider('Handle Along Arm','handleAlong',0,1,.05,.5,percent,'0% is the wrist end; 100% the elbow end.');
        slider('Handle Offset','handleOffset',0,.15,.005,.025,cm,'How far the handle stands out from its rail.');
        slider('Handle Rotation','handleRotation',-180,180,15,0,degrees,'Turns the handle, its Lock button and the guide together.');
        switchSetting('Show Editing Guide',wrist.handleGuide!==false,handleGuide=>native.wrist({handleGuide}));
      });
      group('Saved Position',()=>{
        // Each side's Default Location: where the user likes it, to come back to after a stray move.
        const homes = wrist.homes && typeof wrist.homes === 'object' ? wrist.homes : {};
        const home = homes[place];
        const atHome = !!home && placeKeys.every(key => typeof home[key] !== 'number' || Math.abs(home[key] - here()[key]) < 1e-4);
        const reset = wristResetConfirm ? null : action('Reset Bracer', () => { wristResetConfirm = true; render(); });
        setting('Default Location', [reset, saveButton('Save Default Location', () => native.wrist({homes:{...homes, [place]:here()}}), atHome)],
          !home ? 'Remember where the Bracer is now.' :
          atHome ? 'Everything is at its Default Location.' : 'Something has moved since it was set.');
        if (wristResetConfirm) {
          const row = setting('Back to FrameWork’s starting sizes and position?', [
            action('Cancel', () => { wristResetConfirm = false; render(); }),
            action('Reset', () => {
              wristResetConfirm = false;
              native.wrist({...sizeStart, ...placeStart[place], ...menuStart,bracerRadius:.065,bracerLength:.36,bracerScale:1,bracerFlare:0,placements:{}});
              render();
            }, 'fw-danger')]);
          row.setAttribute('role', 'group'); row.setAttribute('aria-label', 'Reset Bracer?');
        }
      });
    }else{
      group('Buttons',()=>{
        choice('Button Input',inputs,['laser','both'].includes(wrist.buttonInput)?wrist.buttonInput:'touch',buttonInput=>native.wrist({buttonInput}),
          'Press with your other controller’s tip, its laser, or either.');
        stepper('Viewing Angle','angle',5,15,80,degrees,'How far a button can turn away from you and still show.');
        stepper('Touch Distance','touch',.005,.005,.06,cm,'How close the controller’s tip must come to press.');
        const speeds=[[0,'Off'],[380,'Slow'],[220,'Normal'],[120,'Fast']];
        choice('Animation',speeds,nearest(speeds,wrist.anim,220),anim=>native.wrist({anim}),'How quickly the buttons come out and go back.');
      });
      group('Putting Away',()=>{
        switchSetting('Retract When Out of View',wrist.retractAway===true,retractAway=>native.wrist({retractAway}),
          {hint:'Put the buttons away once you turn your wrist away.'});
        const delays=[[0,'Never'],[10,'10 s'],[30,'30 s'],[60,'1 min'],[300,'5 min']];
        choice('Retract After',delays,nearest(delays,wrist.retractAfter,0),retractAfter=>native.wrist({retractAfter}),
          'When no module is open and nothing has been pressed.');
      });
      group('Module Panel',()=>{
        choice('Panel Input', inputs, ['touch', 'laser'].includes(wrist.panelInput) ? wrist.panelInput : 'both',
          panelInput => native.wrist({panelInput}), 'Touch: tap to click, move to scroll, hold still to drag.');
        stepper('Width', 'panelWidth', 0.01, 0.10, 0.50, cm);
        stepper('Height', 'panelHeight', 0.01, 0.08, 0.40, cm);
        stepper('Text Size', 'panelZoom', 0.1, 0.5, 2.0, percent);
      });
      if(window.FrameWorkDesktop&&!desktopPreview)group('On the PC',()=>{
        switchSetting('Mirror in the Headset',bracerMirror,on=>{bracerMirror=on;bracerLiveKey='';window.frameworkPreviewMirror?.(on);render();},
          {hint:'Presses on the preview act in the headset too, and the preview follows the headset.'});
        setting('Find It',action('Buzz',()=>bracerTest('buzz',{buzz:true}),'',!bracerLive()?.tracked),'Buzzes the controller this Bracer is on.');
      });
    }
  }
  // What makes up a Bracer's placement, copied to the other arm by Easy Setup. Positions are kept for
  // the left arm and mirrored by the overlay for the right, so the values copy as they are; a rail
  // `face` on one arm is rail 8 − face on the other.
  const BRACER_MIRROR_KEYS=['side','lift','along','tilt','roll','spin','railTurn','panelX','panelY','panelZ','panelTilt','panelTurn',
    'panelRoll','bracerRadius','bracerLength','bracerScale','bracerFlare','shellOpacity','handleAlong','handleOffset','handleRotation',
    'keyboardWidth','keyboardX','keyboardY','keyboardZ','keyboardTilt','keyboardTurn','keyboardRoll'];
  function mirroredBracer(from){
    const change={};
    for(const key of BRACER_MIRROR_KEYS)if(typeof from[key]==='number'&&Number.isFinite(from[key]))change[key]=from[key];
    if(['inner','watch'].includes(from.place))change.place=from.place;
    change.handleFace=Number.isInteger(from.handleFace)&&from.handleFace>=0&&from.handleFace<8?(8-from.handleFace)%8:-1;
    return change;
  }
  const BRACER_QUICK={bracer_lock:'Toggle editing and position locking. Unlock to move the Bracer using its handle.',
    bracer_home:'Restore the saved Default Location, keeping button sizes and body fit.',panel_toggle:'Show or hide the main FrameWork panel.'};
  const BRACER_NAMES = {accessibility:'Keyboard',
    ...Object.fromEntries(PANEL_MODULES.map(id => [id, PANEL_MODULE_INFO[id].label])), manage:'Settings',
    bracer_lock:'Edit / Lock Bracer', bracer_home:'Reset Bracer', panel_toggle:'Toggle Panel'};
  // Controls' actions a Bracer button can run (rail key `run:<id>`): a short name for the button and
  // what it does. Each one's icon is its ICONS entry (02-icons.js), by the same id. The user's own
  // commands are `run:command:<id>`, named by Controls.
  const BRACER_RUN={
    passthrough_toggle:['Passthrough','Turns passthrough on or off.'],
    passthrough_style:['Passthrough Style','Switches passthrough between see-through and room only.'],
    mic_mute_toggle:['Mute Mic','Mutes or unmutes the headset’s microphone.'],
    audio_mirror_toggle:['Mirror Audio','Plays the sound streamed from your PC in the headset and on the PC’s speakers together.'],
    vrchat_mute:['VRChat Mute','Sends VRChat’s mute over OSC to the PC.'],
    media_play_pause:['Play / Pause','Plays or pauses the media playing on the Frame.'],
    media_next:['Next Track','Skips to the next track.'],
    media_previous:['Previous Track','Goes back to the previous track.'],
    screenshot:['Screenshot','Takes a screenshot (saved as set in Capture → Screenshots).'],
    record_toggle:['Record','Starts or stops recording what you see (Capture).'],
    recenter:['Recenter','Sets Home where you are, facing where you face (SteamVR’s Recenter).'],
    playspace_next:['Next Playspace','Switches to the next playspace usable where you are (Playspaces).'],
    travel_toggle:['Travel Mode','Turns Valve’s Travel Mode on or off, for a moving car, train or plane.'],
    dashboard_open:['SteamVR Dashboard','Opens the SteamVR dashboard.'],
    pc_keyboard:['Type on PC','Opens the keyboard to type on your PC’s desktop (Monitors), or closes it.'],
    frame_keyboard:['PC Keyboard','While streaming, your PC’s keyboard types on the Frame; again gives it back.'],
    perf_graph_toggle:['Performance Graph','Shows or hides SteamVR’s performance graph.'],
    brightness_cycle:['Brightness','Steps through the brightness levels set in Controls.'],
    visor_access:['Visor Access','Turns interaction with the Visor on or off.'],
    visor_unlock:['Move Visor Modules','Unlocks or locks the Visor’s modules for moving.'],
    visor_diagnostics:['Visor Diagnostics','Shows or hides the Visor’s Diagnostics card.'],
    visor_toggle:['Visor On/Off','Turns the Visor on or off.'],
    visor_quick_check:['Eye Tracking Check','Starts the eye tracking Quick Check.']};
  // Still working on a Bracer that has it, no longer offered: the keyboard's own Type on key does it.
  const BRACER_UNLISTED=new Set(['pc_keyboard']);
  const BRACER_RUN_KEY=/^run:(command:)?[a-z0-9_-]{1,32}$/;
  function bracerRunId(key){return typeof key==='string'&&key.startsWith('run:')?key.slice(4):'';}
  function bracerKnown(key){return !!BRACER_NAMES[key]||BRACER_RUN_KEY.test(key);}
  // Pressed, it acts at once: nothing opens on the Bracer's panel.
  function bracerInstant(key){return !!BRACER_QUICK[key]||!!bracerRunId(key);}
  function bracerName(key){
    const id=bracerRunId(key);if(!id)return BRACER_NAMES[key]||key;
    if(BRACER_RUN[id])return BRACER_RUN[id][0];
    return (bracerControls?.status?.catalog||[]).find(item=>item.id===id)?.label||id.replace(/^command:/,'');
  }
  function bracerGlyph(key){
    const id=bracerRunId(key);
    if(id==='record_toggle'&&captureState().recording)return 'record_stop';  // recording: the button stops it
    if(id)return BRACER_RUN[id]?id:'command';
    return BRACER_QUICK[key]?key:'module:'+key;
  }
  function bracerTip(key){
    const id=bracerRunId(key);if(!id)return BRACER_QUICK[key]||'';
    return BRACER_RUN[id]?.[1]||'Runs '+bracerName(key)+' on the Frame.';
  }
  // The rail's order: the saved one, then any module added since (PANEL_MODULES, 04-requests.js).
  function panelModuleOrder(){
    const saved=Array.isArray(dock().module_order)?dock().module_order:[];
    return [...new Set([...saved,...PANEL_MODULES])].filter(id=>PANEL_MODULES.includes(id));
  }
  function bindPanelModule(button,id){
    if(!button)return;button.dataset.fwPanelModule=id;
    button.classList.toggle('fw-module-unlocked',layoutUnlocked);
    const clear=()=>{for(const item of railElement?.children||[]){item.classList.remove('fw-module-before');item.classList.remove('fw-module-after');item.classList.remove('fw-module-dragging');}};
    const move=event=>{
      const drag=panelModuleDrag;if(!drag||drag.id!==event.pointerId||drag.button!==button)return;
      if(Math.hypot(event.clientX-drag.x,event.clientY-drag.y)<6&&!drag.moved)return;
      drag.moved=true;clear();button.classList.add('fw-module-dragging');
      const target=document.elementFromPoint?.(event.clientX,event.clientY)?.closest?.('[data-fw-panel-module]');
      drag.target=target?.dataset.fwPanelModule;drag.after=false;
      if(!drag.target||drag.target===id)return;
      const rect=target.getBoundingClientRect();drag.after=event.clientY>=rect.top+rect.height/2;
      target.classList.add(drag.after?'fw-module-after':'fw-module-before');
    };
    const finish=(event,cancel=false)=>{
      const drag=panelModuleDrag;if(!drag||drag.id!==event.pointerId||drag.button!==button)return;
      if(!cancel)move(event);
      panelModuleDrag=null;if(drag.moved)panelModuleClickAfter=Date.now()+400;
      clear();button.releasePointerCapture?.(drag.id);releaseRender();
      if(cancel||!drag.moved||!drag.target||drag.target===id)return;
      const order=panelModuleOrder().filter(key=>key!==id),at=order.indexOf(drag.target)+(drag.after?1:0);
      order.splice(at,0,id);request('set_module_order',{order});
    };
    button.addEventListener('pointerdown',event=>{
      if(!layoutUnlocked||event.button!==0)return;
      event.preventDefault();event.stopPropagation();holdRender();
      panelModuleDrag={button,id:event.pointerId,key:id,x:event.clientX,y:event.clientY,moved:false,target:null};
      button.setPointerCapture?.(event.pointerId);
    });
    button.addEventListener('pointermove',move);button.addEventListener('pointerup',event=>finish(event));
    button.addEventListener('pointercancel',event=>finish(event,true));button.addEventListener('lostpointercapture',event=>finish(event,true));
    button.addEventListener('keydown',event=>{
      if(!layoutUnlocked||!event.altKey||!['ArrowUp','ArrowDown'].includes(event.key))return;
      event.preventDefault();const order=panelModuleOrder(),at=order.indexOf(id),next=at+(event.key==='ArrowUp'?-1:1);
      if(next<0||next>=order.length)return;[order[at],order[next]]=[order[next],order[at]];request('set_module_order',{order});
    });
  }
  // ── ui/19-bracer-view.js ──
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
      if (PANEL_MODULE_INFO[panelPage] || panelPage === 'manage') page = panelPage;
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
  // ── ui/20-render.js ──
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
  // ── ui/21-host.js ──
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
  // The wrist's arm buttons: for each module asked for, whether it is enabled and its rail icon
  // as a standalone SVG in the theme's colours (its face left as FWSURFACE for the helper to
  // colour per look).
  const WRIST_ENABLED = {accessibility:() => true,
    ...Object.fromEntries(PANEL_MODULES.map(id => [id, PANEL_MODULE_INFO[id].enabled])), manage:() => true};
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
      return {page:target, enabled:bracerInstant(target)||!WRIST_ENABLED[target]?true:WRIST_ENABLED[target](), svg};
    }));
  }
  // A Steam field's keyboard hands typing to the PC (its Type on key: modules/customization/
  // framework_keyboard.js). FrameWork's own keyboard opens in its place, typing on the PC.
  const keyboardChannel = !window.FrameWorkDesktop && typeof BroadcastChannel === 'function' ?
    new BroadcastChannel('framework-keyboard') : null;
  if (keyboardChannel) keyboardChannel.onmessage = event => {
    if (event.data?.type === 'type_on_pc' && !stopped) request('desktop_keyboard', {on:true});
  };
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
    wristShow:target => { if (!target) { if (visible) hide(); return; } visible = true; openPage(target); },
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

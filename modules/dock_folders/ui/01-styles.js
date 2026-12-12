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

# FrameWork

If you appreciate my efforts, please consider supporting through tips!

[![Support ZoliSoft on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/zolisoft)

## Current State

**Main/Stable** · v1.2.1

**Dev** · v1.2.1

1.2.0 is the first release I'm sharing publicly. The PC App now runs on Windows as well as Linux - Monitors included - and a Setup Guide walks you through your first setup. You can set up every module from your desk, even with the Frame away. See the [release notes](RELEASE_NOTES.md) for everything that changed.

## Summary

I built FrameWork to make the things I use most on Steam Frame easier to get to - I wanted somewhere to keep the apps I actually use, a way to reach quick controls without hunting through menus, and room for my PC screens when I’m in VR. Most of the systems I found online were single applications that solved one problem, but I didn’t want to run multiple apps to get things how I wanted, and I found the built-in Steam options limiting. You can set up as much of it as you like and put each piece where it feels right for you.

Demo Video: https://youtu.be/N-hHe8dA7ME

[Panel and Command Bar](#the-panel-and-command-bar) · [Bracers and Visor](#bracers-and-visor) · [Customization](#customization-options) · [PC App and Monitors](#the-pc-app-and-monitors) · [Get started](#get-started) · [Feedback and issues](#feedback-and-issues) · [User Guide](User_Guide.md)

## The Panel and Command Bar

Press the **FrameWork Portal Button** in Steam’s bar to open the navigation rail. Pick a module to slide the Panel out, then tap its button again to fold it back. Grab the top to move the Panel, grab the corner to resize it, or dock it beside a supported window.

**Apps** is where you build your own custom launcher. In the PC App, **Quick Access** lists the apps you keep outside folders. Use **+** to add an app or make a folder, and open the padlock beside it to drag tiles into place. Hold a tile to rename it, change its icon or remove it. Selecting an open app brings it forward, and programs from Steam’s launch menu can still be launched after you close them. Once your layout is how you want it, **Hide Original Icons** can tuck away the Steam bar icons you’ve already assigned.

The **Command Bar** puts the clock, battery, Wi-Fi, Bluetooth, sound, notifications and streaming controls within reach. Pick the ones you use, then leave the Bar with the Panel or detach it and give it a spot of its own.

![The Apps panel and navigation rail, as the PC App's VR Preview shows them](images/panel.png)

## Bracers and Visor

**Bracers** give you a set of buttons on either wrist. Turn on the Left or Right Bracer (or both), then fill its rails with modules, **Quick Actions** like passthrough, mic mute, media keys, screenshots, recording or recenter, or your own commands. Press the FrameWork button on your wrist to bring the buttons out, then open a module right above your arm - always in the spot you picked. Each Bracer's **Keyboard** button opens or closes the keyboard. Use Steam's handle to move it in the room, and pin it open when you need it to stay available. You can have the Bracer tuck itself away after a delay or when you turn your wrist away. Once one arm is set up, **Copy Primary to Secondary** mirrors its fit onto the other.

The **Visor** is for things you want in your field of view, like the clock, battery, controller levels or frame timing. Choose where each card sits and how visible it is. With eye tracking set up, use **Look** to show a card only when you look toward it - you can tune the area that triggers it, how long you need to look, and how long it stays. Hold the button chord you set in Visor settings when you want to point at and use the Visor itself.

![A Bracer layout and its live 3D preview in the PC App](images/bracer.png)

![The Visor's modules and a map of where they sit in your view](images/visor.png)

## Customization options

- **Customization** Select a built-in theme like Classic, Ember or HEV to apply it immediately. Use **+** to add your own or the pencil to edit the selected theme. The theme can carry over to Steam’s own menus, the SteamVR keyboard and the passthrough tint, and you can set custom startup videos or a splash image - likely more to come.
- **FrameWork Keyboard** Turn on **Use FrameWork Keyboard** under **Customization → Keyboard**. Pick a 40%, 60%, 75%, TKL, 1800 or full-size layout, and it wears your theme and key style. If a Steam update ever breaks it, you get Steam’s keyboard back until FrameWork can take over again, all by itself.
- **Capture** Record what you see in the headset, with the Frame’s sound and your mic if you want it, from the Capture module, the Command Bar or a Bracer button. **Block Passthrough while Recording** keeps your room out of it, and finished recordings can copy over to your PC. Screenshots have their own tab, and each part has its own switch.
- **Controls** Map presses of the aux button, controller knocks and headset taps to actions. Calibrate knocks in the module before using them, and add your own commands for anything that isn't built in.
- **Devices** Lets you check device connections and manage Bluetooth devices.
- **Diagnostics** An area to review temperatures, fan readings, performance and conflicts in a single pane.
- **Cooling** Gives granular fan controls - **Stock** uses Valve’s fan control, and there are a few fan curves built in. Custom fan profiles use the Cooling controller, which installs with FrameWork when you give the installer your Frame password.

Turn the modules you want on or off in **Settings → Systems → Panel** in the headset, or at the top of each page in the PC App's **Modules** tab.

![Customization's themes in the PC App, with the headset view beside them](images/customization.png)

## The PC App and Monitors

The optional **PC App** gives you a bigger view of your setup. **Systems** puts the Panel, Bar, Bracers, Visor and Monitors settings next to a live **VR Preview** of what the headset shows, so you can set things up from your desk. **Modules** has every module's page from the headset, so I can set up folders, fan profiles, Controls, Customization and Capture from my desk, even with the Frame away. The **Dashboard** shows your Frame’s connection and battery, and you can add widgets that put the everyday stuff in one place - switch themes, flip Controls and Capture on or off, start a recording, change the fan profile, or move files between your PC and the Frame. Resize Dashboard cards from their lower corners to fit the space you need. The app keeps your last theme and settings when the Frame is away, and changes you make offline go through once it reconnects.

**Utilities** lets you send clipboard text and files either way. You can cancel a transfer and resume it later, and FrameWork checks each file with SHA-256 before replacing anything. **Pull Logs** collects the PC and Frame logs into one ZIP if something goes wrong, and **Back Up Configuration** under **Settings → PC App** saves a copy of your whole setup.

The first-run **Setup Guide** walks through the Panel, Command Bar, Bracers, Visor and Monitors. You can set them up from scratch, start with my CachyOS layout including the Dashboard, or skip the guide. [Setup Guide](User_Guide.md#set-up-your-interface)

**Monitors** lets you bring your PC’s physical or virtual displays into VR while you stream - move them around, curve them, fade them, stand virtual ones on end, link them together, dock them on your Visor or a Bracer, or dock the Panel and Command Bar to them. It's one switch: turn on **Monitors** in the PC App's **Systems → Monitors** with SteamVR closed, start streaming, then open Monitors in the headset. Monitors needs the PC App on the PC you stream from. **Bring In Front of Me** is handy if a display ends up somewhere you can’t reach. [Monitors requirements](User_Guide.md#monitors)

The PC App runs on Linux and Windows. I’ve done most of my testing with a connected Frame on CachyOS, checked the installer on Ubuntu 22.04, and tested the Windows version on my own Windows PC through the release candidates. Every PC setup is a little different though, so I'll rely on your feedback and logs to see what needs work on yours.

![The PC App's Dashboard, connected to a Steam Frame](images/dashboard.png)

![Monitors settings beside the PC's display arrangement](images/monitors.png)

## Get started

The easiest way in is through the PC App: install it, and the first time it opens it walks you through connecting to your Frame and installing FrameWork on it. You can also install on the Frame by itself if you don't want the PC side. All the files are on the [GitHub releases](https://github.com/ZoliSoft/FrameWork/releases) page - grab `SHA256SUMS` from the same release to check them.

**On Linux.** Download `FrameWork-PC.AppImage`, then verify it, make it executable and run it as your desktop user. It installs the PC App and the Monitors helper in your home folder.

```sh
sha256sum --ignore-missing -c SHA256SUMS &&
chmod +x FrameWork-PC.AppImage &&
./FrameWork-PC.AppImage
```

**On Windows.** Download `FrameWork-PC-Setup.exe` and `SHA256SUMS` from the same GitHub release. Verify the checksum, then right-click the installer and choose **Properties → General → Unblock → Apply** if **Unblock** appears. The installer is unsigned. Windows 11 **Smart App Control** can still block it and has no per-app exception. [Windows install and verification steps](User_Guide.md#install-the-pc-app-on-windows) · [Microsoft’s Smart App Control FAQ](https://support.microsoft.com/en-gb/windows/security/threat-malware-protection/smart-app-control-frequently-asked-questions)

**On Steam Frame by itself.** Turn on Developer Mode, open Desktop Mode and keep SteamVR running. Download `FrameWork-Frame.run`, then run these in Konsole from the download folder as `steamos`, without sudo:

```sh
sha256sum --ignore-missing -c SHA256SUMS &&
bash FrameWork-Frame.run
```

Use **Updates** in the PC App or **Settings → Updates** in the headset to stay current, and pick **Stable** or **Beta** there - Beta gets betas and release candidates before they're finished. Your setup is kept separate from the installed app, so it stays when you update or reinstall. The [User Guide](User_Guide.md#updates) walks through the update steps.

## Feedback and issues

I develop and maintain FrameWork on my own. Use GitHub Issues to report bugs, suggest features, or tell me what was hard to find or understand. The reporting guide explains what to include and when I aim to review issues and ship patches. [Open an issue](https://github.com/ZoliSoft/FrameWork/issues/new/choose) · [Reporting guide](../.github/CONTRIBUTING.md)

FrameWork is an independent project and is unaffiliated with Valve. Copyright © 2026 ZoliSoft. FrameWork is free software under the [GNU General Public License, version 3 or later](../LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)

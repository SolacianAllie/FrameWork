# FrameWork User Guide

For **FrameWork 1.2.0**. See the [release notes](RELEASE_NOTES.md) for what's new.

This guide walks you through getting FrameWork running on your Steam Frame, setting up the optional PC App, and what each part of it does. If you're new, start with [Getting started](#getting-started) - the rest you can dip into when you need it.

The screenshots come from the PC App connected to a real Frame. Personal details like user names and certificate fingerprints have been swapped for placeholders.

**Getting set up**

- [Before you start](#before-you-start)
- [Getting started](#getting-started)
- [Install the PC App on Linux](#install-the-pc-app-on-linux) · [on Windows](#install-the-pc-app-on-windows)
- [Connect the PC App to your Frame](#connect-the-pc-app-to-your-frame)
- [Set up your interface](#set-up-your-interface)
- [Install on the Frame without a PC](#install-on-the-frame-without-a-pc)
- [Your first few minutes in the headset](#your-first-few-minutes-in-the-headset)

**Using FrameWork**

- [Getting around the PC App](#getting-around-the-pc-app)
- [The Panel and Apps](#the-panel-and-apps) · [Command Bar](#command-bar) · [Bracers](#bracers) · [Keyboard](#keyboard) · [Visor](#visor)
- [Modules](#modules) · [Settings](#settings) · [Utilities](#utilities) · [Monitors](#monitors)

**Keeping it running**

- [Updates](#updates) · [Backups and where things live](#backups-and-where-things-live)
- [Troubleshooting](#troubleshooting) · [Uninstall](#uninstall)

## Before you start

You'll need:

- **A Steam Frame** with **Developer Mode** turned on (**Settings → System → Developer Mode**). FrameWork runs in your normal SteamOS session and needs SteamVR running.
- **For the PC App (optional):** a 64-bit Linux PC (glibc 2.35 or newer, with systemd and OpenSSH), or Windows 10 (1809 or newer) or 11, x64. The PC and the Frame need to be on the same network.
- **For Monitors (optional):** SteamVR streaming from that PC. On Linux you also need PipeWire, Vulkan and a desktop portal that supports screen sharing - see [Monitors](#monitors).

Everything comes from the [GitHub releases](https://github.com/ZoliSoft/FrameWork/releases) page. Always download `SHA256SUMS` from the same release and check your download against it before running anything - the steps below show how.

The PC App is optional. It makes setup a lot easier, and it's needed for Monitors, file transfers and the clipboard, but FrameWork runs fine on the Frame without it.

## Getting started

If you have a PC, I'd recommend this route - the PC App installs FrameWork on the Frame for you:

1. Turn on **Developer Mode** on the Frame (**Settings → System → Developer Mode**).
2. Install the PC App on [Linux](#install-the-pc-app-on-linux) or [Windows](#install-the-pc-app-on-windows).
3. Open it. Choose **Connect Frame** in the **Setup Guide** to [pair with your Frame](#connect-the-pc-app-to-your-frame).
4. If FrameWork isn't on the Frame yet, choose **Install FrameWork** when it offers. It checks the Frame is ready, then installs.
5. Put on the headset and [take a quick look around](#your-first-few-minutes-in-the-headset).

No PC? Follow [Install on the Frame without a PC](#install-on-the-frame-without-a-pc) instead, then jump to step 5.

## Install the PC App on Linux

The AppImage brings its own Python, Qt and Monitors helper, and installs everything into your home folder - no sudo needed.

1. Download `FrameWork-PC.AppImage` and `SHA256SUMS` from the same release into one folder.
2. Open a terminal in that folder, then check the download, make it executable and run it as your normal desktop user:

   ```sh
   sha256sum --ignore-missing -c SHA256SUMS &&
   chmod +x FrameWork-PC.AppImage &&
   ./FrameWork-PC.AppImage
   ```

   If your system doesn't have FUSE, run `APPIMAGE_EXTRACT_AND_RUN=1 ./FrameWork-PC.AppImage` instead.

3. Open **FrameWork PC** from your app menu. Choose **Connect Frame** in the **Setup Guide** to [pair with your Frame](#connect-the-pc-app-to-your-frame).

Running it again later, or a newer AppImage, keeps your settings and pairing. **Start on Login** and **Start Minimized** are on after a fresh install, so the app starts in the tray when you sign in - you can change both under **Settings → PC App → This App**.

## Install the PC App on Windows

`FrameWork-PC-Setup.exe` installs FrameWork PC for your account, with its own Python and Qt. It only asks for administrator approval for two optional extras: the firewall rule and virtual monitor support. Everything in the PC App works on Windows, Monitors included.

**Before you run it:** check `ssh -V` in PowerShell. If Windows can't find it, open **Optional features** in Windows Settings and install **OpenSSH Client**. The PC App makes an outbound SSH connection to the Frame.

1. Download `FrameWork-PC-Setup.exe` and `SHA256SUMS` from the same release into one folder.
2. Open PowerShell in that folder and verify the download. Continue only if it prints `OK`.

   ```powershell
   $line = Select-String -Path SHA256SUMS -Pattern ' FrameWork-PC-Setup.exe$'
   $expected = ($line.Line -split '\s+')[0]
   if ((Get-FileHash FrameWork-PC-Setup.exe -Algorithm SHA256).Hash -eq $expected) { 'OK' } else { 'MISMATCH: do not run it' }
   ```

3. If Windows marked the verified installer as downloaded, right-click `FrameWork-PC-Setup.exe` and choose **Properties → General → Unblock → Apply**. You can also remove the download mark for just this file in PowerShell. [Microsoft’s Unblock-File reference](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/unblock-file)

   ```powershell
   Unblock-File -LiteralPath .\FrameWork-PC-Setup.exe
   ```

4. Run the installer. If **Microsoft Defender SmartScreen** shows an unrecognized-app warning and offers **More info → Run anyway**, use that option only after checking the source and checksum. [Microsoft’s App & browser control guide](https://support.microsoft.com/en-gb/windows/security/windows-security/app-browser-control-in-the-windows-security-app)
5. Pick your options:
   - **Start FrameWork PC in the tray when I sign in.** You can change this later under **Settings → PC App → This App → Start on Login**.
   - **Let the Frame reach FrameWork PC on private networks.** Adds an inbound firewall rule for TCP 47621 on private networks. Without it the app still works, but the Frame can't send screenshots, clipboard text or files to the PC. If Windows asks whether to let **Python** through the firewall, allow it on **Private networks** only.
   - **Install virtual monitor support** (off unless you tick it). Installs [Virtual Display Driver](https://github.com/VirtualDrivers/Virtual-Display-Driver) 24.12.24, so Monitors can make virtual displays that only exist in VR. The driver is signed by SignPath Foundation, and the setup only trusts that certificate while the driver installs. Without it, Monitors shows your PC's real displays.
6. Leave **Start FrameWork PC** ticked on the last page. Choose **Connect Frame** in the **Setup Guide** to [pair with your Frame](#connect-the-pc-app-to-your-frame).

FrameWork PC installs to `%LOCALAPPDATA%\Programs\FrameWork PC`. Your settings, pairing and logs are in `%LOCALAPPDATA%\framework-pc`, and your files in `Documents\FrameWork`.

### If Smart App Control blocks the installer

The Windows installer is unsigned. Windows 11 **Smart App Control** can block it even after you verify the checksum and unblock the download. Smart App Control has no per-app exception. You can check its status under **Windows Security → App & browser control → Smart App Control settings**. Turning it off affects the whole PC. Microsoft says recent Windows updates can make it possible to turn it back on without reinstalling Windows. If the PC is managed by your organization, ask your administrator about its installation policy. [Microsoft’s Smart App Control FAQ](https://support.microsoft.com/en-gb/windows/security/threat-malware-protection/smart-app-control-frequently-asked-questions)

## Connect the PC App to your Frame

Choose **Connect Frame** in the **Setup Guide** or open **Settings → PC App → Frame Connection → Connect…** any time.

1. Put on the headset (or have it nearby and awake) and keep it on the same network as the PC.
2. The PC App searches for your Frame. Pick it from the list, or type its address - `steamos@` followed by its network name, like `steamos@frame`.
3. In the headset, open **Settings → Developer → Pair New Host** and leave it open.
4. Choose **Pair** on the PC, then approve the request in the headset.
5. The PC App shows the Frame's identity. If you want to be sure it's really your Frame, run `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` in Konsole on the Frame and compare. Choose **Trust This Frame**.
6. Then one of these:
   - FrameWork isn't on the Frame yet: choose **Install FrameWork**. Keep the Steam dashboard open on the Frame, tick **Developer Mode is enabled on the Frame**, then **Check readiness** and **Install on Frame**. It takes a minute or two. If you want Cooling's own fan and performance profiles, type your Frame password in the optional field first - it's used once for the Cooling controller and not kept.
   - FrameWork is there already: choose **Pair With This PC**. If the Frame was paired with another PC, this one replaces it.
7. Choose **Done**. The badge at the top right of the window should say **Connected**, with the Frame's battery beside it.

**Rather use a password?** Choose **Use a Password** in the dialog. Set one in the headset first under **Settings → Developer → Set User Password**. The PC App uses it once to set up its own key and doesn't keep it.

The pairing is encrypted: the Frame only accepts requests from this PC's certificate. **Pair Again** under **Settings → PC App → Frame Connection** replaces the token and certificate if you ever need a fresh start.

## Set up your interface

The **Setup Guide** opens the first time you use the PC App. Pair your Frame so you can edit its layout, then choose **Customize My Setup**. The guide opens **Panel**, **Command Bar**, **Bracers**, **Visor** and **Monitors** in order. Use each page's regular controls and preview to make changes. **Next** moves to the next page, and **Finish** takes you to the Dashboard.

**Start with Zoli Defaults** applies the portable layout I use on CachyOS and the Frame. It includes my Dashboard cards, their positions and sizes, and which cards are collapsed. It enables both Bracers with the left as primary and sets up the Panel, Command Bar, Visor and Monitors. The preset uses a 120 FPS default for monitors set to Auto, which you can lower on the Monitors page. It leaves your apps, folders, eye calibration and individual display assignments in place. The guide saves copies of your current settings in the **Backups** folders on the PC and Frame before applying the preset on each device.

**Skip Setup** closes the guide at any step. You can reopen it from **Settings → PC App → Frame Connection → Open Setup Guide**. If you close the PC App during the guide, it resumes at the same step next time.

## Install on the Frame without a PC

1. On the Frame, turn on **Developer Mode** (**Settings → System → Developer Mode**), switch to **Desktop Mode**, and keep SteamVR running so the installer can check Steam's interface.
2. Download `FrameWork-Frame.run` and `SHA256SUMS` from the same release.
3. Open Konsole and run these as `steamos`, without sudo:

   ```sh
   cd ~/Downloads
   sha256sum --ignore-missing -c SHA256SUMS &&
   bash FrameWork-Frame.run
   ```

The installer asks for your Frame password once for the Cooling controller, which runs as root - press Enter to skip it and keep Valve's fan control.

The first install builds a few native helpers on the Frame, using the compiler and Qt libraries SteamOS already has. If anything is missing, the installer tells you what. It also checks that Steam's debugger is only reachable from the Frame itself - see [Troubleshooting](#troubleshooting) if it isn't. FrameWork then starts by itself with your SteamOS session from now on.

## Your first few minutes in the headset

1. Look for the **FrameWork Portal Button** (the octagon) in Steam's bar and select it. The **navigation rail** opens - a column of module buttons.
2. Select **Apps** (the grid icon at the top). The Panel slides out beside the rail. Select the same button again, or the **×** in the corner, to fold it back.
3. In Apps, choose **+** to add your first app or folder.
4. Select the gear at the bottom of the rail to open **Settings**. Under **Systems** you'll find the Panel, Bar, Bracers, Visor, Keyboard and Monitors - turn on whichever you want to try.
5. Want buttons on your wrist? Turn on a Bracer under **Settings → Systems → Bracers**, then turn your wrist toward you. See [Bracers](#bracers).

Controller trigger selects things, the thumbstick scrolls, and text fields open the keyboard (Steam's, or FrameWork's own once you turn it on in [Customization](#customization)).

## Getting around the PC App

![The PC App's Dashboard](images/dashboard.png)

The tabs run along the top: **Dashboard**, **Utilities**, **Systems**, **Modules**, **Settings**, **Updates** and **About**. Systems, Modules and Settings show their own sub-tabs on the second row. The badge at the top right shows whether the Frame is connected, and its battery.

- **Rearranging tabs.** Open the padlock at the right end of the tab row (or right-click a tab), drag the tabs into the order you like, then lock it again. It starts locked so you don't drag tabs by accident.
- **The VR Preview.** On the Systems tabs, the right side shows what the headset shows, live. It's a real copy of the headset's view - you can click around in it. To give the settings the whole window, click the slim handle halfway down the preview's left edge. Click it again to bring the preview back. The app remembers which way you left it.
- **The preview's padlock.** Anything you can rearrange - the Panel's modules, a Bracer, the Visor's cards, your display arrangement - has a padlock in the VR Preview's header. Open it to move things, close it when you're done.
- **Modules.** Every module's page from the headset - Apps, Cooling, Diagnostics, Devices, Controls, Customization and Capture - with its own on/off switch at the top. You can set them up with the Frame away or not streaming: the PC App keeps your changes and sends them when the Frame is back. Diagnostics and Devices are live readings, so they need the Frame there.
- **Right-click** works on Dashboard cards, the Bracer's button graph, the VR Preview's Bracer buttons, file lists and the tab row, with short menus of what you can do there.
- **Tooltips.** Hover over a button or setting to see what it does.

**Dashboard.** **Add Widget** adds cards for the things you use most, and each one lets you do the everyday stuff right there instead of opening the module. Each card's switches sit at the top, right under its title:

- **Capture** - the **Recording Capture**, **Screenshot Capture**, **Block Passthrough while Recording** and **Copy Recordings to PC** switches, then **Record** and **Stop** with the time so far.
- **Cooling** - the hottest temperature beside the fan's speed, then pickers for the cooling profile and the performance profile.
- **Customization** - pick the theme, switch **Apply System-Wide** and **Match Tint to Theme**, and **Use FrameWork Keyboard**.
- **Controls** - switch the aux button, knocks and headset taps on or off, and see the last action.
- **Devices** - the Bluetooth switch and a separate row for each headset, controller and paired device. Left and right controllers are named by hand, and rows show connection and battery status when available.
- **Files** - the same file browser as **Utilities**, with both sides and the transfer arrows. While it's on the Dashboard, Utilities shows it again as soon as you switch tabs.
- **Clipboard** - the Frame's clipboard text, wrapped to the card, with **To Frame** and **From Frame**.
- **Diagnostics** shows compact readings for battery, CPU and GPU load and temperature, RAM, disks and fan speed. **Connections**, **Desktop Capture** and **Compatibility** show connection and troubleshooting status.

Drag a card by the grip at its top, resize it from its lower corner, and right-click it to refresh, collapse or remove it. Heights snap in 8-pixel steps, and cards keep the space their contents need at the current width. On the **Connections** card, the **>_** button opens your PC's own terminal already signed in to the Frame over SSH. That's a full shell with your Frame user's rights, so take care with `sudo` there.

**When the Frame is away.** The PC App keeps the Frame's last theme and settings, so you can keep setting things up with the headset off or out of range. Changes you make are queued and sent when the Frame reconnects. Live readings, transfers and actions need the connection.

**The tray.** With **Keep Running in the Tray** on (**Settings → PC App → This App**), closing the window leaves FrameWork PC in the system tray. Opening it from the app menu brings the window back. The background service that talks to the Frame keeps running either way.

## The Panel and Apps

![The Apps module in the PC App, with the headset's view beside it](images/panel.png)

The **Panel** is FrameWork's main window in VR: the navigation rail, the module that's open, and the Command Bar above them.

| To... | Do this |
| --- | --- |
| Open or close it | Select the FrameWork Portal Button in Steam's bar for the rail, then a module's button to slide the Panel out. Select it again, or the module's **×**, to fold the Panel back to the rail. |
| Move or resize it | Grab the top handle to move it, or the corner to resize it. |
| Dock it | Drop the Panel beside a window to dock it there. **Fit → Docking** sets the gap, and **Reset Panel** puts it back where it started. |
| Add an app or folder | In **Apps**, select **+**, then **Add app** or **Create folder**. Pick the app, and optionally give it your own name and icon. |
| Rearrange apps | Open the padlock beside **+** (on the PC, the padlock in the VR Preview's header). Drag tiles to reorder them, or onto a folder to move them in. Close the padlock when you're done. |
| Rename or remove an app | Hold its tile to open its settings, like its name and icon. To remove it, open the padlock and drag it onto the trash target. |
| Reorder the modules on the rail | Open the same padlock, then drag a rail button up or down. |
| Tidy up Steam's bar | **Panel → Behavior → Hide Original Icons** hides Steam bar icons for apps you've already placed on the Panel or in a folder. Turn it off to bring them back. |
| Bring back an ignored app | **Panel → Behavior → Ignored Apps**, then **Restore** beside it. |

In **Modules → Apps** on the PC, apps outside folders appear under **Quick Access**, below the padlock and **+**. Selecting an app that's already open brings it forward. Apps from Steam's launch menu can still be launched after you close them. A tile for a window that only exists while it's open may be unavailable once it's closed.

Panel settings are under **Settings → Systems → Panel** in the headset, or **Systems → Panel** in the PC App. Like the Bar, Bracers and Visor, they're split into three tabs:

- **Buttons** - which modules appear on the rail and in what order (open the lock beside **Modules** and drag them), and the icon size.
- **Fit** - text size, the gap when docked, and **Reset Panel**.
- **Behavior** - **Hide Over PC Tabs** (the Panel steps aside on the PC's tabs while you stream), **Hide Original Icons** and **Ignored Apps**.

While you stream, the PC's own tabs show up in Apps as **PC Library**, **PC Desktop** and **PC Settings** on Beta SteamVR. Stable SteamVR gives each of the PC's monitors its own tab instead - **PC Desktop 1**, **PC Desktop 2** - and **PC Desktop 1** is the same app as **PC Desktop**, so a tile you placed carries over.

![The headset's Settings → Systems → Panel, as the PC App shows it](images/settings.png)

## Command Bar

![Command Bar settings and the Bar in the VR Preview](images/bar.png)

The **Command Bar** sits above the Panel with the clock, battery, Wi-Fi, Bluetooth, airplane mode, audio, Room View, playspace, PC streaming, recording and Steam notifications. What each control can do depends on your devices and whether you're streaming - marking notifications read or stopping a stream changes things in Steam too.

Open **Settings → Systems → Bar** in the headset or **Systems → Bar** in the PC App:

The **Command Bar** switch at the top turns it on or off. Under it:

- **Buttons** - which items the Bar shows, with their icons. **Cards** are the clock and battery that sit on top of the Bar, and **Buttons** are listed in the order they sit on it. Open the lock beside **Command Bar Items** and drag either into a new order.
- **Fit** - the clock and battery sizes, the gap when it's docked, and whether it spans the Panel or the whole window.
- **Behavior** - **Hide Migrated System Tools** hides the icons on Steam's own bar that the Command Bar already gives you.

You can detach the Bar and move or resize it on its own. While it's detached, **Reset Bar Position** (under **Fit**) puts it back on the Panel.

## Bracers

![A Bracer's button layout and its 3D preview](images/bracer.png)

**Bracers** are buttons on your wrist. Each arm has its own Bracer with its own fit and buttons. Open **Settings → Systems → Bracers** in the headset or **Systems → Bracers** in the PC App.

**Set one up**

1. Under **Enable Bracers**, turn on the **Left Bracer**, the **Right Bracer**, or both. Select an arm's tile to choose which one you're editing - it's highlighted and says **Editing**.
2. Open **Fit** to get it sitting right on your arm: **Size and Spacing**, **Body**, **Position on the Arm** and **Movement Handle** (where its keyboard opens is in [Keyboard](#keyboard)). Once it's where you like it, the save icon beside **Default Location** saves it.
3. Select the star on the Bracer whose fit you want to copy. Under **Fit → Mirror Configuration**, **Copy Primary to Secondary** mirrors its fit onto the other arm.
4. Open **Buttons** to lay out the buttons (see below).
5. In the headset, turn your wrist toward you and press the **FrameWork button** to bring the buttons out. A module button opens its module above your arm, and an action button runs straight away. Every module opens in the same spot - wherever you've put the module panel - no matter which button you pressed.

**Laying out buttons**

A Bracer has eight **rails** running along your arm, from elbow to wrist: Top (thumb side), Top Inner, Inner (palm side), Bottom Inner, Bottom (little-finger side), Bottom Outer, Outer and Top Outer. The **Layout** shows them as a grid.

- **FrameWork Button** at the top of the Layout turns the launcher on or off. With it off, the buttons just stay out.
- **Add a button:** select an empty slot (or right-click it → **Add a Button Here**). Choose a **Module**, a **Quick Action**, or one of **Your Own** commands. Hover over a choice to see what it does.
- **Quick Actions** include Edit / Lock Bracer, Reset Bracer, Toggle Panel, Passthrough, Passthrough Style, Mute Mic, VRChat Mute, Play / Pause, Next and Previous Track, Screenshot, Record, Recenter, SteamVR Dashboard, Performance Graph, Brightness, PC Keyboard (your PC's keyboard typing on the Frame), and Visor controls. There's also a **Keyboard** button that opens FrameWork's keyboard.
- **New Command** adds your own: give it a name and the command to run, like an app to start. It's saved with the Controls module's commands, so the aux button can use it too.
- **Move a button:** select it, then select an empty slot - or just drag it there.
- **Button options:** selecting a button opens its options under its rail - its rotation, and the trash can to remove it. Right-click works too.
- **All Button Rotation** turns every button at once. At 0 they stand upright.
- Buttons you haven't placed yourself fill the Top rail first, from the wrist.
- **Reorder the rail list:** with the Bracer unlocked, drag a rail's name up or down. The order applies to both arms.

**Behavior**

- **Buttons** - press with your other controller's tip, its laser, or either; how far a button can turn away and still show; how close you need to get to press; and how fast the buttons animate.
- **Putting Away** - **Retract When Out of View** puts the buttons away when you turn your wrist away, and **Retract After** does it after a while with nothing pressed.
- **Module Panel** - the size, text size and input for modules that open above your wrist.
- **On the PC** (PC App only) - **Mirror in the Headset** makes clicks on the preview act in the headset too, and **Find It → Buzz** buzzes the controller the Bracer is on.

**Moving it by hand in the headset:** open the lock on **Edit Bracer** and grab the Bracer's handle. On the PC, use the padlock in the VR Preview's header. Above the 3D preview, the arrows turn it to face each rail, and **Reset View** puts it back.

## Keyboard

Open **Customization → Keyboard** in the headset or **Modules → Customization → Keyboard** in the PC App. When Customization is off, its PC module still shows the keyboard controls. An active FrameWork keyboard also keeps its Keyboard entry on the headset rail.

**Use FrameWork Keyboard** is at the top. **Off: Steam Defaults** leaves Steam in charge of the keyboard. Turn it on for:

- **Layout** - **40%**, **60%**, **75%**, **TKL**, **1800** or **100%**.
- **Size** - how big the keyboard is, from 50% to 200% of Steam's own.
- **Keep Keyboard Open** keeps a Bracer keyboard available while you click FrameWork controls. Use the keyboard’s hide key or the Bracer button to dismiss it. SteamUI’s **Show/Hide Keyboard** controls Steam’s keyboard.

**Keyboard Appearance** on the same tab sets the key style, roundness, opacity and colours. **Theme Steam's Keyboard** gives Steam's own keyboard the same look, and **Background Opacity** at 0% makes the panel behind the keys fully clear.

**Typing**

- Shift locks if you tap it twice. Ctrl, Alt and Super stay held for the next key, and Num Lock switches the numpad between numbers and arrows.
- On the PC Desktop, keys and shortcuts go to your PC as real keys.
- Games and apps only take letters, numbers, symbols and the arrows from a headset keyboard, so keys like Delete, Home and End do nothing there. In Steam's own text boxes they edit as you'd expect, along with Shift and Ctrl selection and Ctrl+A, Z, Y, C and X.
- If a Steam update stops FrameWork's keyboard from loading, you get Steam's keyboard and a note, and FrameWork keeps trying until it's back.

**In the headset**

- Steam places the keyboard. Grab the handle underneath to move it. It scales with the keyboard.
- **Resize it** with the grip just outside its lower-right corner (two diagonal lines, like the Panel's). Point at it and push the thumbstick up to grow it or down to shrink it, or hold the trigger on it and move the laser - out and down to grow it, in and up to shrink it - then let go. The new size is saved in **Size**.
- The Bracer's **Keyboard** button opens the keyboard, and closes it if it's already open. With FrameWork's keyboard on, it has a **Type on** key beside Space that shows where your keys go - **PC** or **Frame** - and switches between them. It starts on your PC while you're streaming from it, and on the Frame otherwise, where it types into whatever has focus. The keyboard a Steam text box or a game opens has the key too, on **Frame**: while you're streaming, press it to type on your PC instead.
- **No touching while a keyboard is open.** SteamVR hides your controllers from every other app while one of its keyboards is open, so the Bracer can't feel your finger. Use the laser - the Panel, Bracers and monitors still take laser clicks while a keyboard is open.
- The Bracer stays out while the keyboard is open, even with **Retract After** or **Retract When Out of View** on.

**Your PC**

Once the Frame is paired with your PC, the Keyboard tab has a **Your PC** group:

- **Type on PC** opens the keyboard typing on your PC. Clicking a text field on the PC does the same while your PC's keyboard is on the Frame.
- **PC Keyboard to Frame** - while you're streaming, your PC's real keyboard types on the Frame instead. Its hotkey on the PC (Ctrl+Alt+K unless you change it) gives it back, and **Keep on Frame** keeps it there through breaks.
- The Bracer has a **PC Keyboard** button for that one. Type on PC doesn't need a button anymore - it's the keyboard's own **Type on** key - but you can still put it on a controller button in Controls.

## Visor

![The Visor's modules beside a map of your view](images/visor.png)

The **Visor** holds cards that stay in your field of view wherever you look - the clock, battery, a recording timer, controller levels, frame timing, system load, network and more. Open **Settings → Systems → Visor** in the headset or **Systems → Visor** in the PC App, and turn on **Visor**.

**Modules** - pick the cards you want. Each one starts folded: select the chevron beside its name to open its options (placement, opacity and when it shows), and it stays open or folded as you left it. Its **Visible** setting is **Always**, **Interacting** (only while you hold the button chord), or **Look**.

**Arranging cards** - in the headset, open the lock on **Move Modules**, then point at a card, hold the trigger and move it. On the PC, open the padlock in the VR Preview's header and drag cards on the map. The map shows each card as the headset draws it, where the headset puts it:

- A solid outline means the card always shows, dashed means it shows while interacting, and dotted means it shows on a look.
- The dashed lines through the middle mark straight ahead, and the faint grid is every 10°.
- The tags on the edges show how far each edge of the Visor is from the middle of your view, in degrees.
- Drag the side of a Look card's shaded zone to resize the area that triggers it.
- Monitors docked on the Visor show as blue boxes. Drag one to move it in your view.

**Fit** - the Visor's distance and its top, bottom and side edges.

**Behavior** - two things:

- **Button Chord.** Choose **Bind**, press the controller buttons you want together, then let go. Hold that chord to bring up the pointer and use the Visor's controls, and hold it again to turn that off. You can set how long to hold it and when it turns off by itself.
- **Look** (eye tracking). Set a card to **Look** to show it when you look toward it. Turn on eye tracking and calibrate first - the state shows beside **Calibration**. **Calibrate** runs 25 targets (about 45 seconds), and **Quick Check** runs 5, handy after putting the headset back on. **Reset** needs a second press (**Confirm Reset**) before it clears the calibration. **Look For** and **Stays For** set how long you need to look and how long the card stays, and **Show Ring** shows where you're looking.

The Visor's own FrameWork button can open its own Panel - the main Panel, the wrist Panel and the Visor's Panel are separate, so you can use them side by side.

## Modules

Turn modules on and off in **Settings → Systems → Panel → Buttons** in the headset or **Systems → Panel** in the PC App. Modules that are on appear on the Panel's rail, and you can put them on Bracer buttons too.

| Module | What it's for |
| --- | --- |
| **Apps** | Your own launcher: apps, folders and launch targets. See [The Panel and Apps](#the-panel-and-apps). |
| **Cooling** | Fan readings and fan profiles. |
| **Diagnostics** | Temperatures, load, fan readings, performance, network and conflicts in one place. |
| **Devices** | Your controllers, trackers and Bluetooth devices. |
| **Controls** | What the aux button, controller knocks and headset taps do. |
| **Monitors** | Your PC's displays in VR. See [Monitors](#monitors). |
| **Customization** | Themes, the FrameWork Keyboard and its look, passthrough and boundary colours, startup videos and splash images. |
| **Capture** | Recording what you see, and screenshots. See [Capture](#capture). |

### Customization

![Customization's themes](images/customization.png)

Customization has four tabs:

- **Themes** - select a theme to apply and save it immediately. Built in are Classic, Ember, Mint, Nature, Ocean, Moonlight, HEV and High contrast. Use **+** to add a theme or the **pencil** to edit the selected theme. The editor groups colours by what they paint: FrameWork and SteamVR, FrameWork's controls, the keyboard, and the Room View tint. **Apply System-Wide** uses the theme in Steam's own menus too. The PC App follows your theme as well.
- **Keyboard** - the FrameWork Keyboard, its layout, size and look. See [Keyboard](#keyboard).
- **Room** - **Passthrough** (**Match Tint to Theme**, or your own colour) and the **Boundary** style, colour and opacity.
- **Startup** - pick a custom startup video (WebM) or splash image (PNG). Put your files in the `Boot_Videos` or `Splash_Images` folder first (see [Backups and where things live](#backups-and-where-things-live)), then open Startup to refresh the lists. Use the buttons beneath each picker to preview or save your choice.

While the Frame is away, the PC App keeps your theme changes and sends them when it reconnects.

### Controls

![The Controls module's aux button settings](images/controls.png)

Controls turns the Frame's extra inputs into shortcuts.

- **Aux button** - turn on **Use the aux button**, then pick what one to five presses and a hold do: mute the mic, take a screenshot, show SteamVR's performance graph, passthrough while held, and more. **Timing** sets how long a hold is and the gap between presses. **Off: Steam Defaults** leaves the aux button to SteamVR. When the aux button is acting as SteamVR's head pointer, Controls shows this under its title.
- **Knocks** - knock on a controller or tap the headset to trigger an action. **Calibrate** your knocks before relying on them, and add games to **Games without knocks** if a game's own motions set them off.
- **Preferences** - feedback (a buzz or a sound), the **Brightness Steps** a brightness action cycles through, your own **Commands**, **VRChat OSC** (where VRChat's mute action is sent - **Auto** uses the paired PC; turn on OSC in VRChat too), and **Motion recording** for when a knock isn't being picked up the way you'd like.

Test one binding at a time while you set things up. If you used other aux or knock apps before FrameWork, Controls offers to **Take over** - it copies their settings across, stops them and keeps them from starting. Nothing is deleted.

### Cooling

The top of the page says which cooling is running right now - **Stock** or the name of the profile - with that profile's fan curve right under it, then the live fan and temperature readings. On the PC, turning Cooling off shows **Steam Defaults Active** under its title.

Pick a fan profile from the list: **Stock** (Valve's own fan control), **Quiet**, **Balanced**, **Performance** or **Full**, or one of your own. The pencil beside the list edits the profile you've picked: drag the points on the curve, rename it, then **Save** (or **Cancel**). Editing a built-in curve makes your own copy of it, and **+ New Profile** in the list starts a fresh one. The trash button deletes a profile you made. There are also performance profiles that limit CPU and GPU clocks - **Responsive**, **Balanced Battery** and **Battery Saver** - if you'd rather trade a little headroom for battery life.

The fan has 69 speed steps for 31-100%, so one whole percent can't be hit exactly. FrameWork rounds so that it's 51% that never shows up, rather than 75%.

Everything other than **Stock** runs through the **Cooling controller**, which needs root, so it installs with FrameWork when you give the installer your Frame password. Updates that change it leave the one you have running, and Cooling says so - install FrameWork again with your password to bring it up to date. Uninstalling FrameWork puts Valve's fan control back.

If you ever see a fan conflict, switch back to **Stock** first.

### Diagnostics

Live readings from SteamVR and the Frame: CPU and GPU load and temperature, memory, fans, battery, PC streaming and the network route. It also flags apps that conflict with FrameWork (two things fighting over the fans, for example) and keeps a short history of incidents you can view, export or clear. When something goes wrong, use it with **Utilities → Pull Logs**.

### Devices

Shows your controllers, trackers and other devices and whether they're connected. Use the switch at the right of the **Bluetooth** card to turn Bluetooth on or off. **Search for devices** starts pairing, and the **Bluetooth Devices** list lets you connect, disconnect or forget paired devices.

### Capture

Capture records what you see in the headset - the same view you get, games and overlays included - on the Frame's own video encoder, so your PC isn't involved. It has two switches at the top, **Recording Capture** and **Screenshot Capture**, and a tab for each one that's on. With only one on, its tab is open straight away.

- **Recording** - **Record** starts and **Stop** ends it. You can also put **Record** on the Command Bar (**Systems → Bar → Buttons**), on a Bracer button, or on a Controls binding. Pick the **Frame Rate** (30 or 60), **Quality** and **Format** (HEVC is smaller, H.264 plays almost anywhere), and whether to **Record Sound** and **Record Microphone**. **Copy to PC** sends each finished recording to your PC's `Recordings` folder, and picks up where it left off if the connection drops.
- **Privacy** - **Block Passthrough while Recording** (on by default) turns Room View off while you record and keeps it off until you stop: the passthrough button, knocks, taps and SteamVR's own Room View button can't turn it on. If the room ever shows, those frames are blacked out before they're saved. Turn the switch off if you want passthrough while you record.
- **Recording card** - while you record, the Visor shows a red dot and the time so far. Move or hide it in **Systems → Visor**.
- **Save Folder** - where recordings go on the Frame. Blank means the `Recordings` folder in FrameWork's root. Recording stops by itself if the Frame runs low on space, and a recording that gets cut off still plays.
- **Screenshots** (its own tab) - whether to add screenshots to Steam's library or copy them to the PC, and at the bottom the **Save Folder** where the screenshot action saves them on the Frame.

Recordings made with v1.1.2 won't open. To fix one, run `python3 ~/.local/share/framework/current/tools/repair_recording.py FILE.mp4` on the Frame - it writes `FILE_repaired.mp4` beside it and leaves the original alone.

## Settings

**In the headset**, Settings has four tabs:

- **General** - **Interface Sounds**; **Streaming** (Multi-Link, foveated area and sharpening, sharpening before encoding); **Eye Tracking** (on or off, dominant eye, sharing with PC apps); **OSC** (sharing tracking and face tracking with OSC apps on the PC); **SteamVR Compatibility** (**Disable floor reflections** avoids a Linux SteamVR crash when the dashboard or laser appears - it fully applies after SteamVR restarts); **Desktop Capture** (**Capture Protection** stops SteamVR's status window from taking focus, which can hang the PC Desktop capture, plus a fix when it's stuck); **Storage** (the Frame's root folder); and **Backup** (**Back Up Configuration** and **Restore Latest Backup**). Some streaming settings only apply while you're streaming, or from the next stream.
- **Systems** - the Panel, Bar, Bracers, Visor, Keyboard and Monitors, each on its own tab. When a system is turned off, its settings hide until you turn it back on.
- **Updates** - see [Updates](#updates).
- **About** - the installed version, **Exit FrameWork**, the license, third-party notices and where to find the source.

**In the PC App**, the Systems tab has the same five systems, and Settings has two tabs:

- **General** - the same settings as the headset's General tab.
- **PC App** - everything about this PC (below).

![Settings → PC App](images/pc-settings.png)

- **Frame Connection** - the Frame's SSH address, **Connect…** to run the connection wizard again, and **Pair Again**.
- **This App** - **Start on Login**, **Start Minimized** and **Keep Running in the Tray**.
- **Folders** - the root folder on this PC and on the Frame. Transfer, Logs, Boot Videos, Splash Images, Screenshots and Recordings are kept inside them. The save icon saves changes.
- **Backup** - **Back Up Configuration** and **Restore Backup…**. See [Backups and where things live](#backups-and-where-things-live).
- **Compatibility** - **Check Conflicts** looks for other tools that clash with FrameWork.

**About** in the PC App has the license and third-party notices (they open offline), and the repository. The versions and **Exit on Frame** are on the **Updates** tab.

## Utilities

![The PC App's Utilities tab](images/utilities.png)

- **Clipboard** - **Send to Frame** and **Get from Frame** copy text between the PC's clipboard and the Frame's.
- **Logs** - **Pull Logs** collects the PC and Frame logs into one ZIP in your Logs folder, and **Open Folder** shows it. Have a look through it before you share it with anyone.
- **Files** - This PC on the left, the Frame on the right. Each side opens on its FrameWork folder.
  - Select files and use the arrows in the middle to copy them across. **Cancel** keeps the partial transfer, and **Resume** picks it up again. Every file is checked with SHA-256 before it replaces anything.
  - If a file with the same name is already there, choose **Replace**, **Keep Both** or **Skip**.
  - Type any folder into the path bar and press **Go** (or Enter), use the up arrow for the folder above, or the house to go back to that side's FrameWork folder. Double-click a folder to open it.
  - Right-click in a list to open a folder, send files to the other side, **Copy Path**, **Delete**, make a **New Folder** or **Refresh**.
  - On the Frame, new folders and deletes are kept inside your home folder.

## Monitors

![Monitors settings beside the PC's display arrangement](images/monitors.png)

**Monitors** brings your PC's displays into VR while you stream from that PC - real monitors, or virtual ones that only exist in the headset. You can move them, curve them, link them together, dock the Panel and Command Bar to them, and use them with your controllers.

Monitors needs the **FrameWork PC App** on the PC you stream from, paired with your Frame - the PC App is what captures the displays. Until a PC is paired, the **Monitors** switch in the headset is greyed out and says so.

**Turn it on**

1. Close SteamVR on the PC.
2. In the PC App, open **Systems → Monitors** and turn on **Monitors**. That one switch enables the Frame's Monitors module, the PC's capture service and Monitors' start with SteamVR (SteamVR is what launches it, so they always go together). If the module is already on and you see **PC Capture Service**, choose **Start** in that row. **Default Frame Rate** sets the frame rate for monitors set to Auto.
3. Start SteamVR and streaming, then open the **Monitors** module in the headset.
4. On Linux, approve the desktop's screen sharing and input requests for the displays you want.

Turning **Monitors** off stops the capture service and its start with SteamVR too. If the two ever get out of step (after a failed change, for example), a **PC Capture Service** row shows up with **Start** or **Stop** to put it right.

You can turn Monitors on while SteamVR is running: a **Start with SteamVR · Waiting** row shows until you quit SteamVR, and the PC App sets the startup within a few seconds of it closing. If the page shows **SteamVR is running on the PC · waiting for Monitors**, quit SteamVR normally, then start it again. If Monitors is still waiting on Windows, check whether Windows Security blocked `framework_screens.exe`.

**Display Arrangement**

Where the other Systems tabs show the VR Preview, Monitors shows your PC's displays as your desktop's display settings place them, virtual monitors included. Open the padlock in its header, then drag a display beside another - your monitor in the middle with a virtual one on each side, say. Displays snap to each other's edges and middles and never overlap, and the dashed outline shows where one will land. Your mouse crosses from one display to the next where they meet. **Undo** puts back the last change. This works with SteamVR closed and the Frame away. It follows KDE Plasma's and Windows' display settings - on other Linux desktops, arrange your displays in the desktop's own settings.

**All Monitors**

Every monitor gets one line: its resolution (and refresh rate, for a real display) and the frame rate it's sent at in VR.

- The **star** marks the primary monitor, which gets first share of the capture budget. Select another monitor's star to make it primary.
- **Frame rates:** the primary runs at its own frame rate (up to your display's refresh, 144 at most). Every other monitor runs at up to the **Secondary Limit** - 15, 30, 60, 90 or 120 - and they share what's left of the capture budget evenly. A new Monitors helper loads when SteamVR next starts; until then the 90 and 120 limits stay hidden.
- The **trash can** removes a monitor (press it twice to confirm).
- Select a line to set everything else about that monitor under the list: whether it shows, orientation (virtual monitors), resolution, frame rate, size, curve, tilt, opacity, viewing angle, where it's docked, and linking.
- **Add Virtual Monitor** makes another one. **Choose Monitors…** (**Restore Removed Monitors** on Windows) picks your PC's displays again.

With SteamVR closed, the list also shows your PC's own displays, virtual monitors that will be made when SteamVR starts, and displays you've removed (with **Restore**). Changes apply when SteamVR next starts - a virtual monitor's resolution is kept for when it's made, and a real display's changes straight away. Linking needs the monitors in view, but you can still unlink. All of this works from the PC App with the Frame away or not streaming.

**In VR**

Use each monitor's handles and header controls to move, lock, hide, link or curve it. A locked monitor shows only its lock. **Lock Position** on the Monitors page puts that lock in the button row or just inside one of the monitor's corners (linked monitors share one). Monitors go down to 15 cm wide. **Bring In Front of Me** pulls everything back in front of you if a display ends up somewhere you can't reach, and **Lock All** locks them in place. Each playspace remembers where your monitors were in it: switch back to one and they're back where you left them. In a playspace they haven't been in yet, they come along in front of you. **Stop Desktop Sharing** pauses the capture - if Monitors says **Desktop sharing stopped**, choose **Resume Desktop Sharing** to pick up where you left off. Quit SteamVR normally to let Monitors clean up after itself.

**Docking a monitor**

A monitor normally stays where you put it in the room. Docked, it comes with you:

- **On a Bracer:** grab the monitor by its header. Dashed outlines show where it can dock on your arms: standing where the Bracer's module panel opens, or lying along the back of your wrist or the inside of your forearm. Bring it near one (or point the laser that's holding it at one) - it lights up and buzzes - and let go. It moves with that arm from then on.
- **On the Visor:** choose **Dock → Visor** on the Monitors page. It moves with your head. On the PC, the Visor's map (**Systems → Visor**) shows Visor-docked monitors too: open the padlock and drag one to place it - it keeps its distance and turns to face you.

A docked monitor's controls shrink to fit it, and on a Bracer they sit above it, clear of your hand. Move it with its header as usual - while you hold it, it stays put in the room, so turning the arm it's on doesn't swing it around, and it rides the arm again from where you let go. The **Across**, **Up**, **Distance**, **Turn**, **Tilt** and **Roll** steps place it too. The lock works the same, and **Undock** (the arrow beside the lock, or **Dock → None**) puts it back where it stood in the room, at the size it was. Dock it again and it goes back to its last place and size on that Visor or arm. A linked monitor has to be unlinked first.

**Seeing through and around monitors**

- **Opacity** lets you see through any monitor. The half-filled circle at the left of a monitor's header steps it through 100, 80, 60 and 40% in VR.
- **Viewing Angle** hides a monitor when you look at it from too far to the side. Every monitor hides from behind, so you never see its back.
- The eye in the header hides a monitor (or its linked group) until you show it again from the Monitors page.
- A virtual monitor can stand on end: **Orientation → Portrait**. On Windows, portrait sizes need the virtual display driver from this version's installer.

**On Linux**, virtual displays and controller input depend on your compositor, desktop portal and input setup. I test on KDE Plasma. **Choose Monitors…** opens the sharing dialog the next time SteamVR starts.

**On Windows** there's no sharing prompt - Monitors shows every display when SteamVR starts. A display you remove stays away until **Restore Removed Monitors**. **Add Virtual Monitor** needs **Install virtual monitor support** from the setup. Each virtual monitor joins your desktop while Monitors shows it, and leaves when SteamVR quits. Windows doesn't let input reach apps running as administrator, so use the PC directly for those.

## Updates

![The PC App's Updates tab](images/updates.png)

**In the PC App**, open **Updates**:

- **Check for Updates** checks the Frame and this PC separately. **Status** then says **Fully up to date**, or what's available, and **What's New** shows the changes.
- **Update Channel** - **Stable** gets finished releases. **Beta** also offers betas and release candidates. Both the Frame and the PC follow this setting.
- **Versions** shows what the Frame and this PC are running. **Reinstall** puts FrameWork on the Frame again with your settings kept - handy for repairing it. Tick **Clean install** to rebuild everything from scratch and remove older versions. **Exit on Frame** stops FrameWork on the Frame.
- A PC update installs beside the running version, which keeps working until you choose **Restart FrameWork**. If an update fails partway, you keep the version you had.

**In the headset**, open **Settings → Updates**, **Check for Updates**, then download and confirm the install. FrameWork restarts and the Panel comes back when it's ready - SteamVR keeps running.

**Installing over an older version.** Running a newer `FrameWork-PC-Setup.exe` or AppImage over the PC App you have keeps your settings and pairing. **Updates → Versions → Reinstall** then brings the Frame to the same version - it uses the copy of FrameWork that comes with the PC App if GitHub can't be reached. If the Frame can't update itself, you can also download `FrameWork-Frame.run` and run it [the same way you installed it](#install-on-the-frame-without-a-pc).

**Frame password during readiness.** A SteamOS update can turn Steam's network debugger forwarding back on, which FrameWork won't install alongside. If that happens, the PC App asks for your Frame user password, turns the forwarding off over SSH and checks again. Set the password on the Frame under **Settings → Developer → Set User Password**. It's separate from the optional Cooling password and isn't kept.

If you set up a `github-token` file to test the private builds, you can delete it - releases are public now.

## Backups and where things live

**Back Up Configuration** (in the headset under **Settings → General → Backup**, or in the PC App under **Settings → PC App → Backup**) saves your Frame and PC App setup in one ZIP under the `Backups` folder. **Restore Backup…** puts one back, and the PC App saves your current setup first in case you change your mind. You can back up the PC side alone while the Frame is away.

| What | Where |
| --- | --- |
| Your Frame setup: layout, modules, theme | `~/.config/framework/` on the Frame. If the file is ever damaged, FrameWork falls back to the last good copy. |
| PC App settings and pairing | `~/.config/framework-pc/` on Linux, `%LOCALAPPDATA%\framework-pc` on Windows. |
| Your files | `~/Documents/FrameWork` on each device. The PC App also uses this shortcut for your home folder on Windows, such as `C:\Users\User\Documents\FrameWork`. The root contains `Transfer`, `Logs`, `Backups`, `Boot_Videos`, `Splash_Images`, `Screenshots` and `Recordings`. Change the roots under **Settings → PC App → Folders**. |

Keep your pairing files and backups private - they hold what lets your PC talk to your Frame.

**How the PC App talks to the Frame:** it reaches the Frame over SSH to its local FrameWork service, and the Frame checks the paired PC's certificate on every request. FrameWork's Steam integration runs on the Frame itself.

## Troubleshooting

| What's happening | What to try |
| --- | --- |
| The Panel doesn't appear | Make sure SteamVR and its dashboard are running. Run `frameworkctl.py doctor` (below), then check you can open the rail from Steam's bar. |
| The PC App says the Frame is unavailable | Wake the Frame and check it's on the same network. Check the address under **Settings → PC App → Frame Connection**, or run **Connect…** again. |
| The installer fails its checks | Read the reason it gives. Run it from the Frame's logged-in Desktop Mode session as `steamos`, without sudo. |
| The installer says Steam's debugger is exposed beyond loopback | A SteamOS update can turn the forwards back on. Enter your Frame user password when the PC App prompts. If you use the standalone Frame installer, it shows the command for the detected SteamOS forwarding services. Check any other listeners named in the log before retrying. |
| Monitors can't capture or doesn't take input | Check **Monitors** is on (and no **PC Capture Service** row is asking you to start it). On Linux, check the desktop's screen sharing permissions. Make sure you're streaming from this PC. |
| The headset says the PC presented a different certificate | The Frame is paired with a different PC - it pairs with one at a time. On the PC you stream from, choose **Settings → PC App → Pair Again**. |
| A fan conflict is reported | Go back to **Stock**, and check what else is controlling the fans before changing Cooling. |
| Windows: the Frame can't reach the PC | Check Windows Defender Firewall has an inbound rule for TCP 47621 on the **Private** profile, and that your network is set to **Private**. Run the setup again to add the rule. |
| Windows: setup is blocked before it opens | Verify the checksum and follow [the Windows install steps](#install-the-pc-app-on-windows). If the message names Smart App Control, see [its separate settings](#if-smart-app-control-blocks-the-installer). |
| Windows: connecting to the Frame fails straight away | Check `ssh -V` in PowerShell. If the client is installed, run `Test-NetConnection <Frame-IP> -Port 22` using the Frame's IP. If the IP works, enter `steamos@<Frame-IP>` in the app to avoid a hostname lookup problem. |
| Windows: **Add Virtual Monitor** does nothing | Check **Device Manager → Display adapters** lists **Virtual Display Driver**. If not, run the setup again with **Install virtual monitor support** ticked. |
| Windows: a virtual monitor stayed after SteamVR crashed | The next SteamVR session removes it, or turn it off in **Settings → System → Display**. |

On the Frame, these show what FrameWork is up to:

```sh
python3 ~/.local/share/framework/current/frameworkctl.py doctor
systemctl --user status framework.service --no-pager
journalctl --user -u framework.service -b -n 80 --no-pager
```

To stop FrameWork for a while, run `systemctl --user stop framework.service`. Start it again from **FrameWork** in the Frame's app menu, or with `systemctl --user start framework.service`.

On a Linux PC, `systemctl --user status framework-pc.service framework-pc-gui.service` checks the PC App's background service and window. On any PC, **Utilities → Pull Logs** collects the PC and Frame logs into one ZIP. The Windows setup writes its own log to `%TEMP%\Setup Log *.txt`.

For a GitHub issue, include the exact FrameWork versions and the relevant excerpt from **Pull Logs**. Review any attachments for private information first. [Open an issue](https://github.com/ZoliSoft/FrameWork/issues/new/choose) · [Reporting guide](../.github/CONTRIBUTING.md)

## Uninstall

**From the Frame**

1. Download `uninstall.sh` and `SHA256SUMS` from the same release, and check it with `sha256sum --ignore-missing -c SHA256SUMS`.
2. Run `bash uninstall.sh` as `steamos` in Konsole. If the Cooling controller is installed, it asks for your Frame password and puts Valve's fan control back first.

This removes FrameWork's service and files, and keeps your layout and pairing in case you come back.

**From a Linux PC**

1. In the PC App, turn **Monitors** off (if you use it), so it stops starting with SteamVR.
2. Then in a terminal:

   ```sh
   systemctl --user disable --now framework-pc.service framework-pc-gui.service
   rm -f ~/.config/systemd/user/framework-pc.service ~/.config/systemd/user/framework-pc-gui.service
   rm -f ~/.local/share/applications/org.framework.PCCompanion.desktop ~/.local/share/applications/org.framework.Screens*.desktop
   rm -rf ~/.local/share/framework-pc ~/.local/share/framework-pc.previous
   systemctl --user daemon-reload
   ```

Your settings and pairing stay in `~/.config/framework-pc`, and your files in `~/Documents/FrameWork` - delete those too if you want everything gone.

**From a Windows PC**

Open **Settings → Apps → Installed apps → FrameWork PC → Uninstall**. It removes the app and its sign-in entries, and after you approve it, the firewall rule and the virtual monitor driver. It asks whether to remove your settings and pairing too. `Documents\FrameWork` is always kept.

"""What a headset keyboard types for a PC monitor, as the PC's keyboard requests.

SteamVR hands keyboard input over as text. Steam's keyboard writes its arrow keys as terminal
escape sequences (ESC [ D ...), and the FrameWork keyboard writes every key a text field has no
character for the same way, as xterm and kitty terminals do: F-keys, Home/End, Page Up/Down,
Insert/Delete, the numpad, and chords (a modifier parameter: 1 + Shift 1, Alt 2, Ctrl 4, Super 8).
Each piece of text becomes {'text'} to type, or {'key', 'mods'} for the PC to press
(pc/framework_pc.py valid_desktop_key). The keyboard's Type on key (FrameWork's own code, SWITCH_TARGET)
becomes {'switch': 'target'}: the keys go to the PC or to the Frame from then on.

On the Frame, `strokes()` turns a request into key presses for a keyboard plugged into it (evdev codes,
US layout, as SteamOS uses by default).
"""
import re

MODIFIERS = ((1, 'shift'), (2, 'alt'), (4, 'ctrl'), (8, 'super'))
CSI = re.compile(r'\x1b\[([0-9;]*)([A-Za-z~])')
SS3 = re.compile(r'\x1bO([PQRS])')
LETTER_KEYS = {'A': 'Up', 'B': 'Down', 'C': 'Right', 'D': 'Left', 'H': 'Home', 'F': 'End',
               'P': 'F1', 'Q': 'F2', 'R': 'F3', 'S': 'F4'}
TILDE_KEYS = {2: 'Insert', 3: 'Delete', 5: 'PageUp', 6: 'PageDown', 15: 'F5', 17: 'F6', 18: 'F7', 19: 'F8',
              20: 'F9', 21: 'F10', 23: 'F11', 24: 'F12'}
# kitty's codes for keys without a character (CSI code ; modifiers u).
KITTY_KEYS = {57358: 'CapsLock', 57359: 'ScrollLock', 57360: 'NumLock', 57361: 'PrintScreen', 57362: 'Pause',
              57363: 'Menu', **{57399 + n: 'KP_%d' % n for n in range(10)}, 57409: 'KP_Decimal', 57410: 'KP_Divide',
              57411: 'KP_Multiply', 57412: 'KP_Subtract', 57413: 'KP_Add', 57414: 'KP_Enter',
              13: 'Enter', 9: 'Tab', 27: 'Escape', 127: 'Backspace', 8: 'Backspace'}
# FrameWork's code for the keyboard's Type on key (framework_keyboard.js), clear of kitty's own.
SWITCH_TARGET = 57600
CONTROL_KEYS = {'\b': 'Backspace', '\x7f': 'Backspace', '\t': 'Tab', '\n': 'Enter', '\r': 'Enter'}


UNFINISHED = re.compile(r'\x1b(?:\[[0-9;]*|O)?\Z')


def split_unfinished(text):
    """`text` split before an escape sequence still being typed at its end: SteamVR hands keyboard
    text over eight bytes at a time, so a long sequence (a chord, a numpad key) comes in pieces."""
    match = UNFINISHED.search(text)
    return (text[:match.start()], text[match.start():]) if match else (text, '')


def modifiers(value):
    """An xterm modifier parameter (1 + bits) as the PC's modifier names."""
    bits = max(0, value - 1)
    return [name for bit, name in MODIFIERS if bits & bit]


def press(key, mods=()):
    return {'key': key, **({'mods': list(mods)} if mods else {})}


def decode(chunk):
    """The PC keyboard requests for one piece of keyboard text, in order."""
    out, text, i = [], '', 0

    def flush():
        nonlocal text
        while text:
            out.append({'text': text[:32]})
            text = text[32:]

    while i < len(chunk):
        char = chunk[i]
        if char == '\x1b':
            match = CSI.match(chunk, i) or SS3.match(chunk, i)
            flush()
            if match and match.re is SS3:
                out.append(press(LETTER_KEYS[match.group(1)]))
                i = match.end()
                continue
            if match:
                params = [int(p) if p.isdigit() else 0 for p in match.group(1).split(';')] if match.group(1) else []
                final = match.group(2)
                mods = modifiers(params[1]) if len(params) > 1 else []
                if final in LETTER_KEYS:
                    out.append(press(LETTER_KEYS[final], mods))
                elif final == '~' and params and params[0] in TILDE_KEYS:
                    out.append(press(TILDE_KEYS[params[0]], mods))
                elif final == 'Z':
                    out.append(press('Tab', ['shift']))
                elif final == 'u' and params:
                    code = params[0]
                    if code == 0:
                        if mods:
                            out.append(press('', mods))
                    elif code == SWITCH_TARGET:
                        out.append({'switch': 'target'})
                    elif code in KITTY_KEYS:
                        out.append(press(KITTY_KEYS[code], mods))
                    elif 32 <= code <= 0x10ffff and chr(code).isprintable():
                        out.append(press(chr(code), mods) if mods else {'text': chr(code)})
                i = match.end()
                continue
            following = chunk[i + 1] if i + 1 < len(chunk) else ''
            if following and following.isprintable():
                out.append(press(following, ['alt']))  # Alt+character, as terminals send it
                i += 2
            else:
                out.append(press('Escape'))
                i += 1
            continue
        if char in CONTROL_KEYS:
            flush()
            out.append(press(CONTROL_KEYS[char]))
        elif '\x01' <= char <= '\x1a':
            flush()
            out.append(press(chr(ord(char) + 96), ['ctrl']))  # Ctrl+letter
        elif char.isprintable():
            text += char
        i += 1
    flush()
    return out


# evdev key codes (linux/input-event-codes.h) for the keyboard's named keys and modifiers.
EVDEV_KEYS = {'Escape': 1, 'Backspace': 14, 'Tab': 15, 'Enter': 28, 'Space': 57, 'CapsLock': 58,
              **{'F%d' % n: 58 + n for n in range(1, 11)}, 'F11': 87, 'F12': 88, 'NumLock': 69, 'ScrollLock': 70,
              'KP_7': 71, 'KP_8': 72, 'KP_9': 73, 'KP_Subtract': 74, 'KP_4': 75, 'KP_5': 76, 'KP_6': 77, 'KP_Add': 78,
              'KP_1': 79, 'KP_2': 80, 'KP_3': 81, 'KP_0': 82, 'KP_Decimal': 83, 'KP_Enter': 96, 'KP_Divide': 98,
              'KP_Multiply': 55, 'PrintScreen': 99, 'Home': 102, 'Up': 103, 'PageUp': 104, 'Left': 105, 'Right': 106,
              'End': 107, 'Down': 108, 'PageDown': 109, 'Insert': 110, 'Delete': 111, 'Pause': 119, 'Menu': 127}
EVDEV_MODIFIERS = {'shift': 42, 'ctrl': 29, 'alt': 56, 'super': 125}
SHIFT = EVDEV_MODIFIERS['shift']
def _us_characters():
    """Each character a US keyboard types: its key, and whether Shift is held for it."""
    chars = {' ': (57, False), '\n': (28, False), '\t': (15, False), '`': (41, False), '\\': (43, False)}
    for first, keys in ((2, '1234567890-='), (16, 'qwertyuiop[]'), (30, "asdfghjkl;'"), (44, 'zxcvbnm,./')):
        chars.update((char, (first + offset, False)) for offset, char in enumerate(keys))
    for plain, shifted in zip('1234567890-=[];\',./`\\', '!@#$%^&*()_+{}:"<>?~|'):
        chars[shifted] = (chars[plain][0], True)
    chars.update((char.upper(), (chars[char][0], True)) for char in 'abcdefghijklmnopqrstuvwxyz')
    return chars


EVDEV_CHARS = _us_characters()


def _tap(code, held=()):
    """Presses for `code` with the modifier codes `held` down around it."""
    return [*((mod, True) for mod in held), (code, True), (code, False), *((mod, False) for mod in reversed(held))]


def strokes(request):
    """The (evdev code, down) presses that type one decoded request on the Frame. Characters a US
    keyboard has no key for are left out."""
    if 'text' in request:
        out = []
        for char in request['text']:
            if char in EVDEV_CHARS:
                code, shifted = EVDEV_CHARS[char]
                out += _tap(code, (SHIFT,) if shifted else ())
        return out
    key, mods = request.get('key', ''), [EVDEV_MODIFIERS[mod] for mod in request.get('mods', ()) if mod in EVDEV_MODIFIERS]
    if key == '':
        return [*((mod, True) for mod in mods), *((mod, False) for mod in reversed(mods))]
    if key in EVDEV_KEYS:
        return _tap(EVDEV_KEYS[key], mods)
    if key in EVDEV_CHARS:
        code, shifted = EVDEV_CHARS[key]
        return _tap(code, ([SHIFT] if shifted and SHIFT not in mods else []) + mods)
    return []

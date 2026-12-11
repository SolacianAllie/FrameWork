#!/usr/bin/env python3
"""Repairs a Capture recording made before v1.1.3-beta.1, whose MP4 header was written before the
Frame's encoder had given its parameter sets (ffmpeg's empty_moov): players say "Invalid data".

The pictures and sound are all there, in the file's fragments, and the encoder repeats its
parameter sets in the stream itself. This reads each fragment's samples (moof/trun), writes the
video as a raw H.265/H.264 stream and the sound as ADTS AAC, and has ffmpeg put them in a new MP4
beside the original (NAME_repaired.mp4). The original is left as it is.

    python3 tools/repair_recording.py ~/Documents/FrameWork/Recordings/FrameWork_20261201_145552.mp4
"""
import struct
import subprocess
import sys
import tempfile
from pathlib import Path


def boxes(data, start=0, end=None):
    """(type, payload start, box end) for each box between start and end."""
    end = len(data) if end is None else end
    at = start
    while at + 8 <= end:
        size, kind = struct.unpack_from('>I4s', data, at)
        head = 8
        if size == 1:
            size, head = struct.unpack_from('>Q', data, at + 8)[0], 16
        elif size == 0:
            size = end - at
        if size < head or at + size > end:
            break   # cut off here
        yield kind, at + head, at + size
        at += size


def child(data, start, end, kind):
    return next(((s, e) for k, s, e in boxes(data, start, end) if k == kind), None)


def tracks(data, moov):
    """{track id: {'kind': 'vide'|'soun', 'timescale', 'codec', 'asc': AudioSpecificConfig}}"""
    out = {}
    for kind, start, end in boxes(data, *moov):
        if kind != b'trak':
            continue
        tkhd = child(data, start, end, b'tkhd')
        version = data[tkhd[0]]
        track_id = struct.unpack_from('>I', data, tkhd[0] + (20 if version else 12))[0]
        mdia = child(data, start, end, b'mdia')
        hdlr = child(data, *mdia, b'hdlr')
        mdhd = child(data, *mdia, b'mdhd')
        version = data[mdhd[0]]
        timescale = struct.unpack_from('>I', data, mdhd[0] + (20 if version else 12))[0]
        stsd = child(data, *child(data, *child(data, *mdia, b'minf'), b'stbl'), b'stsd')
        entry = stsd[0] + 8
        codec = data[entry + 4:entry + 8].decode('latin-1')
        asc = None
        if codec == 'mp4a':
            esds = data.find(b'esds', entry, stsd[1])
            tag = data.find(b'\x05', esds) if esds > 0 else -1   # DecoderSpecificInfo
            if tag > 0:
                at, length = tag + 1, 0
                for _ in range(4):
                    byte = data[at]
                    at += 1
                    length = (length << 7) | (byte & 0x7f)
                    if not byte & 0x80:
                        break
                asc = data[at:at + length]
        out[track_id] = {'kind': data[hdlr[0] + 8:hdlr[0] + 12].decode('latin-1'), 'timescale': timescale,
                         'codec': codec, 'asc': asc}
    return out


def samples(data, moov):
    """{track id: [(sample bytes, duration)]} from every whole fragment."""
    defaults = {}
    mvex = child(data, *moov, b'mvex')
    for kind, start, end in boxes(data, *mvex) if mvex else ():
        if kind == b'trex':
            track_id, _desc, duration, size, _flags = struct.unpack_from('>IIIII', data, start + 4)
            defaults[track_id] = (duration, size)
    out = {}
    for kind, moof_start, moof_end in boxes(data):
        if kind != b'moof':
            continue
        base_moof = moof_start - 8
        for traf_kind, start, end in boxes(data, moof_start, moof_end):
            if traf_kind != b'traf':
                continue
            tfhd = child(data, start, end, b'tfhd')
            flags = int.from_bytes(data[tfhd[0] + 1:tfhd[0] + 4], 'big')
            track_id = struct.unpack_from('>I', data, tfhd[0] + 4)[0]
            at = tfhd[0] + 8
            base = base_moof
            if flags & 0x1:
                base = struct.unpack_from('>Q', data, at)[0]
                at += 8
            if flags & 0x2:
                at += 4
            duration, size = defaults.get(track_id, (0, 0))
            if flags & 0x8:
                duration = struct.unpack_from('>I', data, at)[0]
                at += 4
            if flags & 0x10:
                size = struct.unpack_from('>I', data, at)[0]
                at += 4
            for run_kind, run, _run_end in boxes(data, start, end):
                if run_kind != b'trun':
                    continue
                run_flags = int.from_bytes(data[run + 1:run + 4], 'big')
                count = struct.unpack_from('>I', data, run + 4)[0]
                at = run + 8
                offset = 0
                if run_flags & 0x1:
                    offset = struct.unpack_from('>i', data, at)[0]
                    at += 4
                if run_flags & 0x4:
                    at += 4
                position = base + offset
                for _ in range(count):
                    d, s = duration, size
                    if run_flags & 0x100:
                        d = struct.unpack_from('>I', data, at)[0]
                        at += 4
                    if run_flags & 0x200:
                        s = struct.unpack_from('>I', data, at)[0]
                        at += 4
                    if run_flags & 0x400:
                        at += 4
                    if run_flags & 0x800:
                        at += 4
                    if position + s > len(data):
                        break   # the recording was cut off inside this fragment
                    out.setdefault(track_id, []).append((data[position:position + s], d))
                    position += s
    return out


def annexb(sample):
    """Length-prefixed NAL units (MP4) as a start-code stream."""
    out, at = bytearray(), 0
    while at + 4 <= len(sample):
        length = struct.unpack_from('>I', sample, at)[0]
        out += b'\x00\x00\x00\x01' + sample[at + 4:at + 4 + length]
        at += 4 + length
    return bytes(out)


def adts(frame, asc):
    """An AAC frame with its ADTS header (from the AudioSpecificConfig: LC, 48 kHz, stereo if unknown)."""
    profile, rate, channels = 2, 3, 2
    if asc and len(asc) >= 2:
        profile = asc[0] >> 3
        rate = ((asc[0] & 0x7) << 1) | (asc[1] >> 7)
        channels = (asc[1] >> 3) & 0xf
    length = len(frame) + 7
    head = bytes([0xff, 0xf1, ((profile - 1) << 6) | (rate << 2) | (channels >> 2),
                  ((channels & 3) << 6) | (length >> 11), (length >> 3) & 0xff, ((length & 7) << 5) | 0x1f, 0xfc])
    return head + frame


def parameter_sets(hevc, width, height, fps, folder):
    """The Frame's encoder's VPS/SPS/PPS (or SPS/PPS) for these settings, from a moment's encode of
    a blank picture: the same encoder gives the same ones, which the broken file lost."""
    reference = Path(folder) / 'reference.mp4'
    codec = 'hevc_v4l2m2m' if hevc else 'h264_v4l2m2m'
    subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin', '-f', 'lavfi', '-i',
                    f'color=black:s={width}x{height}:r={fps}:d=1', '-vf', 'format=nv12', '-c:v', codec, '-b:v', '30M',
                    '-g', str(fps * 2), '-movflags', '+frag_keyframe+default_base_moof', '-y', str(reference)], check=True)
    stream = Path(folder) / 'reference.raw'
    subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin', '-i', str(reference), '-frames:v', '1',
                    '-c:v', 'copy', '-bsf:v', 'hevc_mp4toannexb' if hevc else 'h264_mp4toannexb', '-f',
                    'hevc' if hevc else 'h264', '-y', str(stream)], check=True)
    raw = stream.read_bytes()
    out, units = bytearray(), raw.split(b'\x00\x00\x01')
    for unit in units[1:]:
        unit = unit.rstrip(b'\x00')
        kind = (unit[0] >> 1) & 0x3f if hevc else unit[0] & 0x1f
        if (hevc and kind in (32, 33, 34)) or (not hevc and kind in (7, 8)):
            out += b'\x00\x00\x00\x01' + unit
    return bytes(out)


def has_parameter_sets(stream, hevc):
    for unit in stream[:4096].split(b'\x00\x00\x01')[1:]:
        if unit and ((unit[0] >> 1) & 0x3f == 33 if hevc else unit[0] & 0x1f == 7):
            return True
    return False


def repair(path, width=1920, height=1056):
    path = Path(path)
    data = path.read_bytes()
    moov = child(data, 0, len(data), b'moov')
    if not moov:
        raise ValueError(f'{path.name}: no header at all (nothing was recorded)')
    info = tracks(data, moov)
    found = samples(data, moov)
    video = next((t for t, i in info.items() if i['kind'] == 'vide'), None)
    sound = next((t for t, i in info.items() if i['kind'] == 'soun'), None)
    if not found.get(video):
        raise ValueError(f'{path.name}: no pictures in it')
    frames = found[video]
    seconds = sum(d for _, d in frames) / info[video]['timescale']
    fps = round(len(frames) / seconds) if seconds > 0 else 30
    hevc = info[video]['codec'] in ('hvc1', 'hev1')
    target = path.with_name(path.stem + '_repaired.mp4')
    with tempfile.TemporaryDirectory() as folder:
        raw = Path(folder) / ('video.hevc' if hevc else 'video.h264')
        stream = b''.join(annexb(s) for s, _ in frames)
        if not has_parameter_sets(stream, hevc):
            stream = parameter_sets(hevc, width, height, fps, folder) + stream
        raw.write_bytes(stream)
        command = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin', '-r', str(fps), '-i', str(raw)]
        if found.get(sound):
            aac = Path(folder) / 'sound.aac'
            aac.write_bytes(b''.join(adts(s, info[sound]['asc']) for s, _ in found[sound]))
            command += ['-i', str(aac)]
        # The sound runs on past the picture (Stop used to wait for it); cut at the picture's length.
        # (-shortest would cut it to nothing: the raw video carries no timestamps.)
        command += ['-c', 'copy', '-t', f'{seconds:.3f}'] + (['-tag:v', 'hvc1'] if hevc else []) + ['-movflags', '+faststart', '-y', str(target)]
        subprocess.run(command, check=True)
    return target, len(frames), seconds


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for name in sys.argv[1:]:
        try:
            target, count, seconds = repair(name)
            print(f'{target}: {count} frames, {seconds:.1f} s')
        except (OSError, ValueError, subprocess.CalledProcessError) as exc:
            print(f'{name}: not repaired: {exc}', file=sys.stderr)

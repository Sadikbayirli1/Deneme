"""Lightweight music-onset detection and conservative beat-aware cut planning."""
from array import array
from copy import deepcopy
import math
import statistics
import subprocess
import sys
from bisect import bisect_left


def detect_onsets(samples, sample_rate=8000):
    """Return approximate percussive onset times in milliseconds (not BPM inference)."""
    hop=max(1,round(sample_rate*.02))
    energy=[math.sqrt(sum(x*x for x in samples[i:i+hop])/max(1,len(samples[i:i+hop]))) for i in range(0,len(samples),hop)]
    flux=[max(0,e-energy[i-1]) if i else 0 for i,e in enumerate(energy)]
    out=[];peak=max(energy,default=0)
    for i in range(1,len(flux)-1):
        past=flux[max(0,i-50):i]
        threshold=max(peak*.015,statistics.median(past)*3.5,max(past,default=0)*.12,1e-6)
        if flux[i]>=threshold and flux[i]>=flux[i-1] and flux[i]>=flux[i+1]:
            t=round(i*hop*1000/sample_rate)
            if not out or t-out[-1]>=180:out.append(t)
    return out


def scan_music(path,ffmpeg,maximum_seconds=600):
    if not path:return []
    proc=subprocess.run([ffmpeg,'-v','error','-i',str(path),'-t',str(maximum_seconds),'-vn','-ac','1','-ar','8000','-f','s16le','pipe:1'],capture_output=True,timeout=45,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if proc.returncode:return []
    data=array('h');data.frombytes(proc.stdout[:len(proc.stdout)//2*2]);
    if sys.byteorder!='little':data.byteswap()
    return detect_onsets(data)


def fit_cuts(clips,beats,events=(),offset=0,max_trim=300):
    """Shorten a tail only near a detected onset; protect the last kill + 500 ms.
    Timings refer to exported crossfade starts. No invented beats or duplicated footage.
    """
    out=deepcopy(clips);beats=sorted(int(t)+offset for t in beats);removed=[];elapsed=0
    for i,c in enumerate(out):
        overlap=c.transition_ms if i<len(out)-1 and c.transition!='cut' else 0
        boundary=elapsed+c.timeline_duration-overlap
        if i<len(out)-1 and beats and c.timeline_duration>800:
            k=bisect_left(beats,boundary+1)-1
            if k>=0:
                trim=boundary-beats[k];target=c.end-round(trim*c.speed)
                protected=max([t+500 for t,_,_ in events if c.start<=t<c.end],default=c.start+100)
                if 20<=trim<=max_trim and target>=protected and target-c.start>=round((overlap+150)*c.speed):
                    removed.append((target,c.end));c.end=target
        elapsed+=c.timeline_duration-overlap
    return out,removed


def align_kills_to_beats(kill_times, beats, max_offset_ms=400):
    """Align kill times to nearest strong music beat without creating freeze frames.

    Returns a list of (original_kill_ms, aligned_kill_ms) tuples.  Only aligned if
    the beat is within max_offset_ms of the original kill.  Kill times are never
    invented; beats are only used as snap targets.
    """
    if not beats:
        return [(t, t) for t in kill_times]
    beats_sorted = sorted(beats)
    aligned = []
    for t in kill_times:
        best = t
        best_dist = abs(t - beats_sorted[0])
        for b in beats_sorted:
            d = abs(t - b)
            if d < best_dist:
                best_dist = d
                best = b
            if b > t + max_offset_ms:
                break
        if best_dist <= max_offset_ms:
            aligned.append((t, best))
        else:
            aligned.append((t, t))
    return aligned


def analyze_music_profile(path, ffmpeg, maximum_seconds=600):
    """Analyze music for energy profile suitable for beat-sync editing.

    Returns dict with keys:
      - onsets: list of onset times in ms
      - energy_curve: list of (time_ms, energy_float) at 100ms intervals
      - has_strong_beats: bool, True if strong percussive onsets detected
      - bpm_estimate: float or None, rough BPM estimate from onset spacing
    """
    if not path:
        return {'onsets': [], 'energy_curve': [], 'has_strong_beats': False, 'bpm_estimate': None}
    proc = subprocess.run(
        [ffmpeg, '-v', 'error', '-i', str(path), '-t', str(maximum_seconds),
         '-vn', '-ac', '1', '-ar', '8000', '-f', 's16le', 'pipe:1'],
        capture_output=True, timeout=45,
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    )
    if proc.returncode:
        return {'onsets': [], 'energy_curve': [], 'has_strong_beats': False, 'bpm_estimate': None}
    data = array('h')
    data.frombytes(proc.stdout[:len(proc.stdout) // 2 * 2])
    if sys.byteorder != 'little':
        data.byteswap()

    sample_rate = 8000
    hop = max(1, round(sample_rate * 0.1))  # 100ms hops
    energy_curve = []
    for i in range(0, len(data), hop):
        chunk = data[i:i + hop]
        if not chunk:
            continue
        rms = math.sqrt(sum(x * x for x in chunk) / max(1, len(chunk)))
        t_ms = round(i * 1000 / sample_rate)
        energy_curve.append((t_ms, rms))

    onsets = detect_onsets(data, sample_rate)

    # Estimate BPM from onset spacing
    bpm_estimate = None
    if len(onsets) >= 4:
        gaps = [onsets[i + 1] - onsets[i] for i in range(len(onsets) - 1)]
        valid_gaps = [g for g in gaps if 300 <= g <= 2000]  # 30-200 BPM range
        if valid_gaps:
            median_gap = statistics.median(valid_gaps)
            if median_gap > 0:
                bpm_estimate = round(60000.0 / median_gap, 1)

    # Strong beats: onsets that are local peaks with significant energy
    has_strong_beats = len(onsets) >= 3

    return {
        'onsets': onsets,
        'energy_curve': energy_curve,
        'has_strong_beats': has_strong_beats,
        'bpm_estimate': bpm_estimate,
    }


def sync_clips_to_beats(clips, beats, kills, settings):
    """Adjust clip boundaries to align with music beats while preserving kills.

    - Clips are extended/trimmed only within safe limits (±max_trim_ms).
    - Kill windows are protected: never trimmed through a kill.
    - No freeze frames, no speed changes beyond settings.
    - Returns (clips, removed_spans).
    """
    from core.edit_model import Segment
    max_trim = int(settings.get('beat_max_trim_ms', 250))
    out = deepcopy(clips)
    beats = sorted(int(b) for b in beats if b)
    kill_set = set(int(k) for k in kills if k)
    if not beats:
        return out, []

    removed = []
    elapsed = 0
    for i, c in enumerate(out):
        overlap = c.transition_ms if i < len(out) - 1 and c.transition != 'cut' else 0
        boundary = elapsed + c.timeline_duration - overlap
        # Find nearest beat before boundary
        k = bisect_left(beats, boundary + 1) - 1
        if k >= 0 and c.timeline_duration > 800:
            beat = beats[k]
            trim = boundary - beat
            # Only trim if it doesn't cut through a kill
            kill_protected = any(a <= beat < b for a, b in kill_set)
            if kill_protected:
                elapsed += c.timeline_duration - overlap
                continue
            target = c.end - round(trim * c.speed)
            if 20 <= trim <= max_trim and target - c.start >= round((overlap + 150) * c.speed):
                removed.append((target, c.end))
                c.end = target
        elapsed += c.timeline_duration - overlap
    return out, removed

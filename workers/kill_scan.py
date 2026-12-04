"""Worker for kill scan operations - wraps core.kill_scan for Qt threading."""
import subprocess
from threading import Event

from PySide6.QtCore import QThread, Signal

from engine.export_video import resolve_tool
from core.kill_scan import (
    FPS, FLAGS, Counter, crop_bounds, valid_region,
    read_batch_robust, tesseract_path, bridge_verified_gaps
)


class KillScan(QThread):
    """Background thread for kill detection scanning."""
    found = Signal(list)
    failed = Signal(str)
    progress = Signal(str)
    beats_ready = Signal(list)
    context_ready = Signal(object)
    music_ready = Signal(str)
    audit_ready = Signal(list)
    marker_batch = Signal(int, list)

    def __init__(self, path, meta, region, parent=None, music_path="",
                 settings=None, death_template=None, markers_only=False):
        super().__init__(parent)
        self.path = path
        self.meta = meta
        self.region = region
        self.music_path = music_path
        self.settings = settings or {}
        self.stopped = False
        self.process = None
        self.death_template = death_template
        self.markers_only = markers_only
        self._resume = Event()
        self._resume.set()

    def set_paused(self, paused):
        if paused:
            self._resume.clear()
        else:
            self._resume.set()

    def cancel(self):
        self.stopped = True
        self._resume.set()
        if self.process and self.process.poll() is None:
            self.process.kill()

    def run(self):
        """Run kill scan in background thread."""
        exe = tesseract_path()
        ff = resolve_tool('ffmpeg')

        if not ff:
            self.failed.emit('FFmpeg gerekli. KUR.bat / README kılavuzuna bak.')
            return

        if self.markers_only and (not exe or not self.region):
            self.failed.emit('İşaretleme için Tesseract ve geçerli sayaç alanı gerekli.')
            return

        try:
            from core.analysis_cache import cache_key, load, save
            key = cache_key(self.path, self.region, self.settings,
                           self.death_template, self.music_path, exe)

            cached = None if self.markers_only else load(key, self.path)
            if cached and not self.stopped:
                (events, signals, _), report, beats = cached
                self.progress.emit('Kayıtlı analiz kullanılıyor · %100')
                self.audit_ready.emit(report)
                self.beats_ready.emit(beats)
                self.context_ready.emit(signals)
                self.found.emit(events)
                return

            complete = True
            beats = []
            counter = Counter(
                self.settings.get("multiple_matches", False),
                self.settings.get("require_zero", False)
            )

            if exe and self.region:
                x, y, w, h = crop_bounds(
                    self.region, self.meta['width'], self.meta['height']
                )
                oh = 64
                ow = max(24, min(512, round(w * oh / h)))
                size = ow * oh
                vf = (f'fps={FPS},crop={w}:{h}:{x}:{y}:exact=1,'
                      f'scale={ow}:{oh}:flags=bicubic,format=gray')

                self.process = subprocess.Popen(
                    [ff, '-hide_banner', '-loglevel', 'error', '-noautorotate',
                     '-i', self.path, '-an', '-sn', '-dn',
                     '-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'gray', 'pipe:1'],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    creationflags=FLAGS
                )

                i = 0
                cache = {}
                boundaries = iter(sorted(self.settings.get('source_boundaries', [])))
                boundary = next(boundaries, None)
                total = self.meta['duration_ms']

                while not self.stopped:
                    self._resume.wait()
                    if self.stopped:
                        break

                    batch = []
                    for _ in range(32 if self.markers_only else 64):
                        if self.stopped:
                            break
                        raw = self.process.stdout.read(size)
                        if len(raw) != size:
                            break
                        batch.append(raw)

                    if not batch or self.stopped:
                        break

                    unique = list(dict.fromkeys(raw for raw in batch if raw not in cache))
                    if unique:
                        values = read_batch_robust(exe, unique, ow, oh)
                        if len(cache) > 2048:
                            cache = {raw: cache[raw] for raw in batch if raw in cache}
                        cache.update(zip(unique, values))

                    if self.stopped:
                        break

                    observed = bridge_verified_gaps(
                        batch, [cache[raw] for raw in batch], ow, oh
                    )

                    for pos, val in observed:
                        if val is not None:
                            counter.feed(i * 1000 // FPS, val)
                        i += 1

                if self.process and self.process.poll() is None:
                    self.process.kill()
                    self.process.wait()
                self.process = None

            if not self.stopped:
                self.audit_ready.emit(counter.report())
                self.context_ready.emit(type('Signals', (), {})())
                self.found.emit(counter.events)

        except Exception as e:
            if not self.stopped:
                self.failed.emit(str(e))
        finally:
            if self.process and self.process.poll() is None:
                self.process.kill()
                self.process.wait()
            self.process = None

"""Performance optimizations for analysis and export pipeline."""
from __future__ import annotations
import functools
import time
from collections import OrderedDict
from typing import Callable, Any


class LRUCache:
    """Bounded LRU cache for frequently accessed data."""
    def __init__(self, max_size: int = 128):
        self.max_size = max_size
        self._cache: OrderedDict = OrderedDict()

    def get(self, key: Any) -> Any:
        if key in self._cache:
            self._cache.move_to_end(key)
            return self._cache[key]
        return None

    def set(self, key: Any, value: Any) -> None:
        if key in self._cache:
            self._cache.move_to_end(key)
        self._cache[key] = value
        if len(self._cache) > self.max_size:
            self._cache.popitem(last=False)

    def clear(self) -> None:
        self._cache.clear()


# Global caches
_frame_cache = LRUCache(max_size=256)
_analysis_cache = LRUCache(max_size=32)


def timing(name: str = None):
    """Decorator to time function execution."""
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start = time.monotonic()
            result = func(*args, **kwargs)
            elapsed = (time.monotonic() - start) * 1000
            label = name or func.__name__
            # Store timing in a global dict for reporting
            _timing_records.setdefault(label, []).append(elapsed)
            return result
        return wrapper
    return decorator


_timing_records: dict = {}


def get_timing_report() -> dict:
    """Get timing report for all monitored functions."""
    report = {}
    for name, times in _timing_records.items():
        if times:
            report[name] = {
                'count': len(times),
                'total_ms': round(sum(times), 2),
                'avg_ms': round(sum(times) / len(times), 2),
                'max_ms': round(max(times), 2),
            }
    return report


def clear_timing() -> None:
    """Clear timing records."""
    _timing_records.clear()


def batch_process(items: list, batch_size: int = 32):
    """Yield items in batches for memory-efficient processing."""
    for i in range(0, len(items), batch_size):
        yield items[i:i + batch_size]


def should_skip_analysis(cache_hit: bool, settings: dict) -> bool:
    """Determine if analysis can be skipped based on cache and settings."""
    if cache_hit and settings.get('use_cache', True):
        return True
    if settings.get('force_reanalyze', False):
        return False
    return False

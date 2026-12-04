"""Generate an SRT from an already edited MP4 (its own time axis)."""
import argparse
from core.subtitle_tools import transcribe
p=argparse.ArgumentParser(description='Yerel Whisper ile Türkçe altyazı. Montaj zamanına göre SRT.');p.add_argument('video');p.add_argument('srt');p.add_argument('--model',required=True,help='Yerel faster-whisper model klasörü');p.add_argument('--language',default='tr');a=p.parse_args();print(transcribe(a.video,a.srt,a.model,a.language))

from pathlib import Path
EXTENSIONS={'.mp4','.mov','.mkv','.avi','.webm','.m4v'}
def is_video_path(path):
    return Path(path).is_file() and Path(path).suffix.lower() in EXTENSIONS

def format_time(ms):
    sec=max(0,int(ms)//1000)
    hour,remaining=divmod(sec,3600)
    minute,second=divmod(remaining,60)
    return f'{hour:02d}:{minute:02d}:{second:02d}' if hour else f'{minute:02d}:{second:02d}'

"""Optional local faster-whisper transcription. Source speech is not sent to an API."""
from pathlib import Path

def stamp(seconds):
    ms=max(0,round(seconds*1000));h,r=divmod(ms,3600000);m,r=divmod(r,60000);s,ms=divmod(r,1000);return f'{h:02}:{m:02}:{s:02},{ms:03}'

def write_srt(segments,destination):
    lines=[]
    for start,end,text in segments:
        text=' '.join(str(text).split()).replace('-->','→')
        if not text or end<=start:continue
        lines.extend([str(len(lines)//4+1),f'{stamp(start)} --> {stamp(end)}',text,''])
    with Path(destination).open('x',encoding='utf-8') as f:f.write('\n'.join(lines)+'\n')
    return Path(destination)

def transcribe(video,destination,model='small',language='tr',cancel=lambda:False):
    try:from faster_whisper import WhisperModel
    except ImportError as exc:raise RuntimeError('İsteğe bağlı kurulum: py -3.10 -m pip install -r requirements-whisper.txt') from exc
    # A local model folder can be supplied. No implicit downloads from the editing UI.
    if not Path(model).is_dir():raise ValueError('İndirilmiş yerel Whisper model klasörü seçilmelidir.')
    engine=WhisperModel(model,device='cpu',compute_type='int8',local_files_only=True)
    segments,_=engine.transcribe(str(video),language=language,vad_filter=True,word_timestamps=True)
    result=[]
    for s in segments:
        if cancel():raise InterruptedError('Altyazı iptal edildi.')
        result.append((s.start,s.end,s.text))
    if cancel():raise InterruptedError('Altyazı iptal edildi.')
    return write_srt(result,destination)

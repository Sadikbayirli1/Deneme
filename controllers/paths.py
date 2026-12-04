import os
from pathlib import Path

def session_file():
    base=os.environ.get('LOCALAPPDATA') or str(Path.home()/'.local'/'share')
    return Path(base)/'PUBGEditorStudio'/'autosave.json'

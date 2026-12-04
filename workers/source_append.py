from PySide6.QtCore import QThread, Signal
from core.source_join import append_media

class SourceAppend(QThread):
    progress=Signal(int)
    ready=Signal(object)
    failed=Signal(str)
    def __init__(self,source,paths,directory,parent=None):
        super().__init__(parent);self.source=source;self.paths=paths;self.directory=directory;self.stopped=False
    def run(self):
        try:self.ready.emit(append_media(self.source,self.paths,self.directory,cancel=lambda:self.stopped,progress=self.progress.emit))
        except (OSError,ValueError,RuntimeError,InterruptedError,TimeoutError) as exc:self.failed.emit(str(exc))

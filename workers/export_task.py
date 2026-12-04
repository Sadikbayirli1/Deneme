from PySide6.QtCore import QThread, Signal
from engine.export_video import export_segments

class ExportThread(QThread):
    progress=Signal(int,str)
    finished_ok=Signal(str)
    failed=Signal(str)

    def __init__(self,source,clips,output,options,parent=None):
        super().__init__(parent)
        self.source=source;self.clips=clips;self.output=output;self.options=options
        self.stopped=False

    def run(self):
        try:
            result=export_segments(self.source,self.clips,self.output,
                options=self.options,progress=lambda p,msg:self.progress.emit(int(p),str(msg)),
                cancel=lambda:self.stopped)
            self.finished_ok.emit(str(result))
        except InterruptedError:self.failed.emit('Dışa aktarma iptal edildi. Kaynak dosya korunuyor.')
        except Exception as exc:self.failed.emit(str(exc)[:900])

"""Part 12: birden fazla montajı güvenli sıraya alan pencere."""
from __future__ import annotations
from pathlib import Path
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTableWidget,
    QTableWidgetItem, QPushButton, QLabel, QAbstractItemView, QHeaderView)

STATE_LABELS = {"waiting": "Bekliyor", "running": "Kodlanıyor",
                "done": "Tamamlandı", "failed": "Hata", "stopped": "Durduruldu"}


class BatchDialog(QDialog):
    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self.setWindowTitle('Toplu MP4 Kuyruğu · Part 12')
        self.resize(940, 510)
        layout = QVBoxLayout(self)
        note = QLabel('Mevcut montajı kuyruğa ekle, başka video açıp tekrar ekle. '
                      'İşler birer birer kodlanır; mevcut proje ve kaynak videolar değişmez.')
        note.setWordWrap(True)
        layout.addWidget(note)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(['Kaynak', 'MP4 çıktısı', 'Klip', 'Durum', 'İlerleme'])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        layout.addWidget(self.table, 1)
        self.summary = QLabel()
        layout.addWidget(self.summary)
        rows = [
            [('＋ Mevcut Montajı Ekle', host.batch_add),
             ('▶ Kuyruğu Başlat', host.batch_start),
             ('■ Çalışanı Durdur', host.batch_stop)],
            [('↑ Yukarı', lambda: host.batch_move(-1)),
             ('↓ Aşağı', lambda: host.batch_move(1)),
             ('Seçileni Sil', host.batch_remove),
             ('Hatalı / Duran İşleri Tekrar Dene', host.batch_retry),
             ('Tamamlananları Temizle', host.batch_clear_done)],
        ]
        self.controls = []
        for row in rows:
            bar = QHBoxLayout()
            for title, callback in row:
                b = QPushButton(title)
                b.clicked.connect(callback)
                self.controls.append(b)
                bar.addWidget(b)
            layout.addLayout(bar)
        close = QPushButton('Kapat (işlem devam eder)')
        close.clicked.connect(self.hide)
        layout.addWidget(close)
        self.refresh()

    def selected_id(self) -> str | None:
        row = self.table.currentRow()
        if 0 <= row < len(self.host.batch_queue.jobs):
            return self.host.batch_queue.jobs[row].id
        return None

    def refresh(self):
        selected = self.selected_id()
        jobs = self.host.batch_queue.jobs
        running = self.host.batch_worker is not None and self.host.batch_worker.isRunning()
        self.table.setRowCount(len(jobs))
        for i, job in enumerate(jobs):
            data = [Path(job.source).name, Path(job.destination).name,
                    str(len(job.clips)), STATE_LABELS[job.state], f'%{job.progress}']
            for col, value in enumerate(data):
                cell = QTableWidgetItem(value)
                cell.setToolTip(job.message if col in (3, 4) else
                                (job.source if col == 0 else job.destination))
                self.table.setItem(i, col, cell)
            if job.id == selected:
                self.table.selectRow(i)
        completed = sum(job.state == 'done' for job in jobs)
        failed = sum(job.state == 'failed' for job in jobs)
        self.summary.setText(f'{len(jobs)} iş · {completed} tamamlandı · {failed} hata · '
                             f'{"Kuyruk çalışıyor" if running else "Kuyruk bekliyor"}')
        self.controls[1].setEnabled(not running)
        self.controls[2].setEnabled(running)
        for index in (3, 4, 5, 6, 7):
            self.controls[index].setEnabled(not running)


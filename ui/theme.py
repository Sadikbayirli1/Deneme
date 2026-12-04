"""Single palette for S.b Editör. No stacked legacy style overrides."""
STUDIO_STYLE = r'''
QMainWindow,QDialog,QWidget { background:#0d1117; color:#e6edf3; font-family:"Segoe UI",Arial,sans-serif; font-size:13px; }
QLabel { background:transparent; }
QLabel#brand { font-size:16px; font-weight:700; color:#e6edf3; }
QLabel#title,QLabel#section { font-size:15px; font-weight:600; color:#e6edf3; }
QLabel#subbrand { color:#58a6ff; font-weight:600; }
QLabel#subtle,QLabel#muted { color:#8b949e; }
QLabel#time { font-family:Consolas,monospace; font-weight:600; color:#e6edf3; }
QFrame#header,QFrame#taskbar,QFrame#workspaceBar { background:#161b22; border-bottom:1px solid #30363d; }
QFrame#panel,QFrame#timelinePanel,QFrame#previewPanel,QFrame#directorPanel { background:#161b22; border:1px solid #30363d; border-radius:7px; }
QFrame#monitorOverlay { background:#0d1117; border:1px solid #30363d; border-radius:6px; }
QFrame#directorPanel QLabel { background:transparent; }
QPushButton { background:#21262d; color:#e6edf3; border:1px solid #30363d; border-radius:6px; padding:6px 10px; min-height:20px; font-weight:600; }
QPushButton:hover { background:#30363d; border-color:#58a6ff; }
QPushButton:pressed { background:#0d1117; border-color:#f0883e; }
QPushButton:disabled { background:#161b22; color:#8b949e; border-color:#30363d; }
QPushButton#primary,QPushButton#autoPrimary { background:#2ea043; color:#ffffff; border:1px solid #3fb950; padding:8px 14px; font-weight:700; }
QPushButton#autoPrimary { padding:8px 18px; min-height:24px; font-size:14px; }
QPushButton#primary:hover,QPushButton#autoPrimary:hover { background:#3fb950; }
QPushButton#primary:pressed,QPushButton#autoPrimary:pressed { background:#238636; }
QPushButton#primary:disabled,QPushButton#autoPrimary:disabled { background:#1d3324; border-color:#30363d; color:#8b949e; }
QPushButton#danger { background:#f85149; color:#0d1117; border-color:#f85149; }
QPushButton#danger:hover { background:#ff7b72; }
QPushButton#danger:pressed { background:#da3633; }
QPushButton#ghost { background:transparent; border:1px solid transparent; color:#e6edf3; }
QPushButton#ghost:hover { background:#21262d; border-color:#30363d; }
QPushButton#transition,QPushButton#audio { background:#21262d; border:1px solid #30363d; }
QPushButton#transition { color:#58a6ff; }
QPushButton#audio { color:#3fb950; }
QPushButton#transition:hover,QPushButton#audio:hover { border-color:#58a6ff; background:#30363d; }
QPushButton#workspace:checked,QPushButton#agent:checked { background:#21262d; color:#f0883e; border:1px solid #f0883e; }
QPushButton#agent:hover { border-color:#58a6ff; }
QComboBox,QDoubleSpinBox,QSpinBox,QLineEdit { background:#0d1117; color:#e6edf3; border:1px solid #30363d; border-radius:6px; padding:6px; min-height:20px; selection-background-color:#58a6ff; }
QComboBox:focus,QDoubleSpinBox:focus,QSpinBox:focus,QLineEdit:focus { border-color:#58a6ff; }
QComboBox QAbstractItemView { background:#161b22; color:#e6edf3; selection-background-color:#30363d; }
QSlider::groove:horizontal { background:#30363d; height:5px; border-radius:2px; }
QSlider::sub-page:horizontal { background:#58a6ff; border-radius:2px; }
QSlider::handle:horizontal { background:#e6edf3; border:1px solid #58a6ff; width:12px; margin:-5px 0; border-radius:6px; }
QGroupBox { border:1px solid #30363d; border-radius:6px; margin-top:12px; padding:10px; }
QGroupBox::title { subcontrol-origin:margin; left:10px; padding:0 6px; }
QTabWidget::pane { border:0; background:#161b22; }
QTabBar::tab { background:#161b22; color:#8b949e; border-bottom:2px solid transparent; padding:8px 9px; }
QTabBar::tab:selected { color:#e6edf3; border-bottom:2px solid #f0883e; }
QTabBar::tab:hover { color:#58a6ff; }
QScrollArea,QListWidget,QTableWidget { background:#0d1117; color:#e6edf3; border:1px solid #30363d; border-radius:6px; }
QListWidget::item { padding:5px; border-bottom:1px solid #30363d; }
QListWidget::item:selected,QTableWidget::item:selected { background:#21262d; color:#e6edf3; }
QHeaderView::section { background:#161b22; color:#e6edf3; padding:8px; border:0; }
QCheckBox { spacing:8px; }
QCheckBox::indicator { width:16px; height:16px; }
QProgressBar { border:1px solid #30363d; background:#0d1117; border-radius:5px; min-height:20px; text-align:center; color:#e6edf3; }
QProgressBar::chunk { background:#2ea043; border-radius:4px; }
QScrollBar:vertical { background:#0d1117; width:10px; }
QScrollBar:horizontal { background:#0d1117; height:10px; }
QScrollBar::handle:vertical,QScrollBar::handle:horizontal { background:#30363d; border-radius:5px; min-width:24px; min-height:24px; }
QScrollBar::handle:hover { background:#8b949e; }
QScrollBar::add-line,QScrollBar::sub-line { width:0; height:0; }
QStatusBar { background:#161b22; color:#8b949e; }
QToolTip { background:#161b22; color:#e6edf3; border:1px solid #30363d; padding:6px; }
QMenuBar,QMenu { background:#161b22; color:#e6edf3; }
QMenu::item { padding:8px 20px; }
QMenu::item:selected,QMenuBar::item:selected { background:#30363d; color:#e6edf3; }
QSplitter::handle { background:#30363d; }
QSplitter::handle:hover { background:#58a6ff; }
'''

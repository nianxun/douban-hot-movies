import sys
from pathlib import Path

# 确保直接运行 src/main.py 或 PyInstaller 打包后都能正确解析 src 包
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from PySide6.QtWidgets import QApplication

from src.ui.main_window import MainWindow
from src.ui.styles import APP_QSS


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("DoubanHotMovies")
    app.setDisplayName("豆瓣正在热映")
    app.setStyleSheet(APP_QSS)

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

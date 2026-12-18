from typing import Optional

from PySide6.QtCore import QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLayoutItem,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from src.models.movie import City, MovieSummary


def make_rounded_pixmap(
    raw_bytes: bytes, target_w: int, target_h: int, radius: int = 8
) -> Optional[QPixmap]:
    """将图片字节解码并按填充裁切与圆角处理为 QPixmap。"""
    src = QPixmap()
    if not src.loadFromData(raw_bytes):
        return None

    scaled = src.scaled(
        target_w,
        target_h,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation,
    )
    x_off = max(0, (scaled.width() - target_w) // 2)
    y_off = max(0, (scaled.height() - target_h) // 2)
    cropped = scaled.copy(x_off, y_off, target_w, target_h)

    rounded = QPixmap(target_w, target_h)
    rounded.fill(Qt.GlobalColor.transparent)

    painter = QPainter(rounded)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    path = QPainterPath()
    path.addRoundedRect(0, 0, target_w, target_h, radius, radius)
    painter.setClipPath(path)
    painter.drawPixmap(0, 0, cropped)
    painter.end()
    return rounded


class FlowLayout(QLayout):
    """自适应流式网格布局，随容器宽度自动换行。"""

    def __init__(self, parent: Optional[QWidget] = None, margin: int = 0, spacing: int = 16) -> None:
        super().__init__(parent)
        self._items: list[QLayoutItem] = []
        self.setContentsMargins(margin, margin, margin, margin)
        self.setSpacing(spacing)

    def __del__(self) -> None:
        item = self.takeAt(0)
        while item:
            item = self.takeAt(0)

    def addItem(self, item: QLayoutItem) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> Optional[QLayoutItem]:
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int) -> Optional[QLayoutItem]:
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self) -> Qt.Orientation:
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._do_layout(QRect(0, 0, width, 0), test_only=True)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        size += QSize(m.left() + m.right(), m.top() + m.bottom())
        return size

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        m = self.contentsMargins()
        effective = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x = effective.x()
        y = effective.y()
        line_height = 0
        space = self.spacing()

        for item in self._items:
            hint = item.sizeHint()
            next_x = x + hint.width() + space
            if next_x - space > effective.right() and line_height > 0:
                x = effective.x()
                y = y + line_height + space
                next_x = x + hint.width() + space
                line_height = 0

            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), hint))

            x = next_x
            line_height = max(line_height, hint.height())

        return y + line_height - rect.y() + m.bottom()


class MovieCard(QFrame):
    """电影列表卡片组件。"""

    clicked = Signal(object)

    POSTER_W = 176
    POSTER_H = 246

    def __init__(self, movie: MovieSummary, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.movie = movie
        self.setObjectName("MovieCard")
        self.setFixedSize(196, 338)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(14)
        shadow.setOffset(0, 3)
        shadow.setColor(QColor(15, 23, 42, 18))
        self.setGraphicsEffect(shadow)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        self.poster_label = QLabel()
        self.poster_label.setFixedSize(self.POSTER_W, self.POSTER_H)
        self.poster_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.poster_label.setStyleSheet(
            "background-color: #E5E7EB; border-radius: 8px; color: #6B7280; font-size: 13px;"
        )
        self.poster_label.setText("加载海报...")
        layout.addWidget(self.poster_label)

        top_row = QHBoxLayout()
        top_row.setSpacing(6)

        self.title_label = QLabel(movie.title)
        self.title_label.setObjectName("CardTitle")
        self.title_label.setWordWrap(False)
        fm = self.title_label.fontMetrics()
        elided_title = fm.elidedText(movie.title, Qt.TextElideMode.ElideRight, 134)
        self.title_label.setText(elided_title)
        self.title_label.setToolTip(movie.title)
        top_row.addWidget(self.title_label, 1)

        badge_text = f"{movie.score:.1f}" if movie.score > 0 else "暂无"
        score_badge = QLabel(badge_text)
        score_badge.setToolTip(movie.score_text)
        if movie.score >= 7.5:
            score_badge.setObjectName("ScoreBadgeHigh")
        elif movie.score > 0:
            score_badge.setObjectName("ScoreBadgeNormal")
        else:
            score_badge.setObjectName("ScoreBadgeEmpty")
        score_badge.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        top_row.addWidget(score_badge)
        layout.addLayout(top_row)

        meta_parts = []
        if movie.director:
            meta_parts.append(f"导演: {movie.director}")
        if movie.duration:
            meta_parts.append(movie.duration)
        if not meta_parts and movie.region:
            meta_parts.append(movie.region)
        meta_text = " · ".join(meta_parts) if meta_parts else "点击查看电影详情"

        meta_label = QLabel(meta_text)
        meta_label.setObjectName("CardMeta")
        meta_fm = meta_label.fontMetrics()
        meta_label.setText(
            meta_fm.elidedText(meta_text, Qt.TextElideMode.ElideRight, self.POSTER_W)
        )
        meta_label.setToolTip(meta_text)
        layout.addWidget(meta_label)

    def set_poster_bytes(self, data: Optional[bytes]) -> None:
        if not data:
            self.poster_label.setText(self.movie.title[:8])
            return
        pixmap = make_rounded_pixmap(data, self.POSTER_W, self.POSTER_H, radius=8)
        if pixmap:
            self.poster_label.setPixmap(pixmap)
            self.poster_label.setStyleSheet("background-color: transparent; border-radius: 8px;")
        else:
            self.poster_label.setText(self.movie.title[:8])

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.movie)
        super().mouseReleaseEvent(event)


class CityPickerDialog(QDialog):
    """城市切换弹窗，支持热门城市快捷选择与全部城市搜索。"""

    def __init__(
        self,
        cities: list[City],
        current_uid: str,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.cities = cities
        self.selected_city: Optional[City] = None

        self.setWindowTitle("选择观影城市")
        self.setMinimumSize(460, 520)
        self.setStyleSheet(
            """
            QDialog { background-color: #FFFFFF; }
            QLineEdit {
                border: 1px solid #D1D5DB; border-radius: 8px;
                padding: 8px 12px; font-size: 13px; background: #F9FAFB;
            }
            QLineEdit:focus { border: 1px solid #00B51D; background: #FFFFFF; }
            QPushButton.HotCityBtn {
                background: #F3F4F6; border: 1px solid #E5E7EB; border-radius: 6px;
                padding: 6px 10px; font-size: 13px; color: #1F2937;
            }
            QPushButton.HotCityBtn:hover {
                background: #ECFDF3; border-color: #00B51D; color: #007722;
            }
            QPushButton.HotCityBtn[active="true"] {
                background: #00B51D; border-color: #00B51D; color: #FFFFFF; font-weight: 700;
            }
            QListWidget {
                border: 1px solid #E5E7EB; border-radius: 8px;
                background: #FFFFFF; font-size: 13px; outline: none;
            }
            QListWidget::item {
                padding: 8px 12px; border-bottom: 1px solid #F3F4F6;
            }
            QListWidget::item:hover { background: #F3F4F6; }
            QListWidget::item:selected { background: #ECFDF3; color: #007722; font-weight: 600; }
            """
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(12)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("输入城市名称或拼音搜索（如：成都 / chengdu）...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._filter_cities)
        root.addWidget(self.search_input)

        hot_cities = [c for c in cities if c.is_hot]
        if hot_cities:
            hot_label = QLabel("热门城市")
            hot_label.setStyleSheet("font-size: 13px; font-weight: 700; color: #374151;")
            root.addWidget(hot_label)

            hot_grid = QGridLayout()
            hot_grid.setSpacing(8)
            for idx, city in enumerate(hot_cities[:12]):
                btn = QPushButton(city.name)
                btn.setProperty("class", "HotCityBtn")
                btn.setProperty("active", "true" if city.uid == current_uid else "false")
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.clicked.connect(lambda _=False, c=city: self._choose(c))
                hot_grid.addWidget(btn, idx // 4, idx % 4)
            root.addLayout(hot_grid)

        all_label = QLabel(f"全部城市（共 {len(cities)} 个）")
        all_label.setStyleSheet("font-size: 13px; font-weight: 700; color: #374151; margin-top: 4px;")
        root.addWidget(all_label)

        self.list_widget = QListWidget()
        self.list_widget.itemClicked.connect(self._on_item_clicked)
        root.addWidget(self.list_widget, 1)

        self._populate_list(cities, current_uid)

    def _populate_list(self, cities: list[City], current_uid: str = "") -> None:
        self.list_widget.clear()
        for city in cities:
            item = QListWidgetItem(f"{city.name}   ({city.uid})")
            item.setData(Qt.ItemDataRole.UserRole, city)
            self.list_widget.addItem(item)
            if current_uid and city.uid == current_uid:
                self.list_widget.setCurrentItem(item)

    def _filter_cities(self, text: str) -> None:
        kw = text.strip().lower()
        if not kw:
            filtered = self.cities
        else:
            filtered = [
                c for c in self.cities if kw in c.name.lower() or kw in c.uid.lower()
            ]
        self._populate_list(filtered)

    def _on_item_clicked(self, item: QListWidgetItem) -> None:
        city = item.data(Qt.ItemDataRole.UserRole)
        if city:
            self._choose(city)

    def _choose(self, city: City) -> None:
        self.selected_city = city
        self.accept()

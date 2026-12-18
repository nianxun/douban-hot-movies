from typing import Optional

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from src.models.movie import MovieDetail
from src.ui.widgets import FlowLayout, make_rounded_pixmap


def _render_stars(star_count: float, score: float) -> str:
    if score <= 0:
        return "☆☆☆☆☆"
    stars = star_count if star_count > 0 else round(score / 2.0 * 2) / 2
    full = int(stars)
    half = 1 if (stars - full) >= 0.5 else 0
    empty = max(0, 5 - full - half)
    return "★" * full + ("⯪" if half else "") + "☆" * empty


class MovieDetailView(QWidget):
    """电影详情页面视图。"""

    back_requested = Signal()
    refresh_requested = Signal(str)

    POSTER_W = 220
    POSTER_H = 310

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._current_movie_id: str = ""
        self._current_url: str = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 24)
        root.setSpacing(14)

        # 顶部工具栏
        nav_bar = QHBoxLayout()
        self.back_btn = QPushButton("← 返回热映列表")
        self.back_btn.setObjectName("SecondaryButton")
        self.back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back_btn.clicked.connect(self.back_requested.emit)
        nav_bar.addWidget(self.back_btn)

        nav_bar.addStretch()

        self.refresh_btn = QPushButton("↻ 刷新详情")
        self.refresh_btn.setObjectName("SecondaryButton")
        self.refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_btn.clicked.connect(
            lambda: self.refresh_requested.emit(self._current_movie_id)
        )
        nav_bar.addWidget(self.refresh_btn)

        self.open_web_btn = QPushButton("在豆瓣网页打开 ↗")
        self.open_web_btn.setObjectName("PrimaryButton")
        self.open_web_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_web_btn.clicked.connect(self._open_in_browser)
        nav_bar.addWidget(self.open_web_btn)
        root.addLayout(nav_bar)

        # 滚动区
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        root.addWidget(scroll, 1)

        container = QWidget()
        scroll.setWidget(container)
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 4, 0)
        container_layout.setSpacing(16)

        # 加载提示 / 降级提示
        self.notice_label = QLabel()
        self.notice_label.setVisible(False)
        self.notice_label.setWordWrap(True)
        self.notice_label.setStyleSheet(
            "background-color: #FEF3C7; color: #92400E; border: 1px solid #FDE68A; "
            "border-radius: 8px; padding: 10px 14px; font-size: 13px;"
        )
        container_layout.addWidget(self.notice_label)

        # 主详情卡片
        panel = QFrame()
        panel.setObjectName("DetailPanel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(28, 28, 28, 28)
        panel_layout.setSpacing(24)
        container_layout.addWidget(panel)

        top_section = QHBoxLayout()
        top_section.setSpacing(28)
        panel_layout.addLayout(top_section)

        # 左侧海报
        self.poster_label = QLabel("加载海报...")
        self.poster_label.setFixedSize(self.POSTER_W, self.POSTER_H)
        self.poster_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.poster_label.setStyleSheet(
            "background-color: #E5E7EB; border-radius: 10px; color: #6B7280; font-size: 14px;"
        )
        top_section.addWidget(self.poster_label, 0, Qt.AlignmentFlag.AlignTop)

        # 右侧信息区
        info_col = QVBoxLayout()
        info_col.setSpacing(12)
        top_section.addLayout(info_col, 1)

        self.title_label = QLabel()
        self.title_label.setObjectName("DetailTitle")
        self.title_label.setWordWrap(True)
        self.title_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        info_col.addWidget(self.title_label)

        self.sub_title_label = QLabel()
        self.sub_title_label.setObjectName("DetailSubTitle")
        self.sub_title_label.setWordWrap(True)
        self.sub_title_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        info_col.addWidget(self.sub_title_label)

        # 评分面板
        score_box = QFrame()
        score_box.setObjectName("ScoreBox")
        score_box.setStyleSheet(
            "QFrame#ScoreBox { background-color: #F9FAFB; border: 1px solid #E5E7EB; border-radius: 10px; }"
        )
        score_layout = QHBoxLayout(score_box)
        score_layout.setContentsMargins(16, 12, 16, 12)
        score_layout.setSpacing(14)

        self.score_num_label = QLabel("--")
        self.score_num_label.setObjectName("DetailScoreBig")
        score_layout.addWidget(self.score_num_label)

        star_col = QVBoxLayout()
        star_col.setSpacing(2)
        self.star_label = QLabel("☆☆☆☆☆")
        self.star_label.setStyleSheet("font-size: 16px; color: #F59E0B;")
        self.vote_label = QLabel("")
        self.vote_label.setStyleSheet("font-size: 12px; color: #6B7280;")
        star_col.addWidget(self.star_label)
        star_col.addWidget(self.vote_label)
        score_layout.addLayout(star_col)
        score_layout.addStretch()
        info_col.addWidget(score_box)

        # 类型/标签流式容器
        self.tags_container = QWidget()
        self.tags_layout = FlowLayout(self.tags_container, margin=0, spacing=8)
        info_col.addWidget(self.tags_container)

        # 元数据详情
        self.meta_label = QLabel()
        self.meta_label.setWordWrap(True)
        self.meta_label.setStyleSheet("font-size: 13px; color: #374151; line-height: 1.7;")
        self.meta_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        info_col.addWidget(self.meta_label)
        info_col.addStretch()

        # 分割线
        divider = QFrame()
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setStyleSheet("color: #E5E7EB;")
        panel_layout.addWidget(divider)

        # 剧情简介
        intro_heading = QLabel("剧情简介")
        intro_heading.setObjectName("SectionHeading")
        panel_layout.addWidget(intro_heading)

        self.intro_label = QLabel()
        self.intro_label.setObjectName("DetailIntro")
        self.intro_label.setWordWrap(True)
        self.intro_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        panel_layout.addWidget(self.intro_label)

        container_layout.addStretch()

    def show_loading(self, movie_id: str, title: str) -> None:
        self._current_movie_id = movie_id
        self._current_url = f"https://movie.douban.com/subject/{movie_id}/"
        self.notice_label.setVisible(False)
        self.title_label.setText(title)
        self.sub_title_label.setText("正在加载电影详细信息...")
        self.score_num_label.setText("...")
        self.star_label.setText("☆☆☆☆☆")
        self.vote_label.setText("加载中")
        self.meta_label.setText("")
        self.intro_label.setText("正在从豆瓣获取剧情简介与演职员信息，请稍候...")
        self.poster_label.setPixmap(QPixmap())
        self.poster_label.setText("加载海报...")
        self.poster_label.setStyleSheet(
            "background-color: #E5E7EB; border-radius: 10px; color: #6B7280; font-size: 14px;"
        )
        self._clear_tags()

    def set_detail(self, detail: MovieDetail) -> None:
        self._current_movie_id = detail.id
        self._current_url = detail.douban_url or f"https://movie.douban.com/subject/{detail.id}/"

        if detail.partial:
            self.notice_label.setText(
                "当前仅展示了热映列表中的基础信息，未能获取完整详情。可点击右上角「刷新详情」重试。"
            )
            self.notice_label.setVisible(True)
        else:
            self.notice_label.setVisible(False)

        title_text = f"{detail.title} ({detail.year})" if detail.year else detail.title
        self.title_label.setText(title_text)

        sub_parts = []
        if detail.original_title and detail.original_title != detail.title:
            sub_parts.append(detail.original_title)
        if detail.aka:
            sub_parts.append("又名: " + " / ".join(detail.aka[:3]))
        self.sub_title_label.setText(" · ".join(sub_parts))
        self.sub_title_label.setVisible(bool(sub_parts))

        if detail.score > 0:
            self.score_num_label.setText(f"{detail.score:.1f}")
            self.score_num_label.setStyleSheet("font-size: 32px; font-weight: 800; color: #F59E0B;")
            self.star_label.setText(_render_stars(detail.star_count, detail.score))
            self.vote_label.setText(
                f"{detail.vote_count:,} 人评价" if detail.vote_count else "豆瓣评分"
            )
        else:
            self.score_num_label.setText("暂无")
            self.score_num_label.setStyleSheet("font-size: 22px; font-weight: 700; color: #9CA3AF;")
            self.star_label.setText("☆☆☆☆☆")
            self.vote_label.setText(detail.null_rating_reason or "暂无足够评价人数")

        self._clear_tags()
        for tag in (detail.genres + detail.tags)[:10]:
            pill = QLabel(tag)
            pill.setObjectName("TagPill")
            self.tags_layout.addWidget(pill)

        meta_lines = []
        if detail.directors:
            meta_lines.append(f"<b>导演：</b>{' / '.join(detail.directors)}")
        if detail.actors:
            actors_text = " / ".join(detail.actors[:10])
            if len(detail.actors) > 10:
                actors_text += " 等"
            meta_lines.append(f"<b>主演：</b>{actors_text}")
        if detail.genres:
            meta_lines.append(f"<b>类型：</b>{' / '.join(detail.genres)}")
        if detail.countries:
            meta_lines.append(f"<b>制片国家/地区：</b>{' / '.join(detail.countries)}")
        if detail.languages:
            meta_lines.append(f"<b>语言：</b>{' / '.join(detail.languages)}")
        if detail.pubdates:
            meta_lines.append(f"<b>上映日期：</b>{' / '.join(detail.pubdates)}")
        if detail.durations:
            meta_lines.append(f"<b>片长：</b>{' / '.join(detail.durations)}")

        self.meta_label.setText(
            '<div style="line-height: 1.75;">' + "<br>".join(meta_lines) + "</div>"
        )
        self.intro_label.setText(detail.intro or "暂无剧情简介。")

    def set_poster_bytes(self, movie_id: str, data: Optional[bytes]) -> None:
        if movie_id != self._current_movie_id:
            return
        if not data:
            self.poster_label.setText("暂无海报")
            return
        pixmap = make_rounded_pixmap(data, self.POSTER_W, self.POSTER_H, radius=10)
        if pixmap:
            self.poster_label.setPixmap(pixmap)
            self.poster_label.setStyleSheet("background-color: transparent; border-radius: 10px;")
        else:
            self.poster_label.setText("暂无海报")

    def _clear_tags(self) -> None:
        while self.tags_layout.count():
            item = self.tags_layout.takeAt(0)
            w = item.widget() if item else None
            if w:
                w.deleteLater()

    def _open_in_browser(self) -> None:
        if self._current_url:
            QDesktopServices.openUrl(QUrl(self._current_url))

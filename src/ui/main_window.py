from typing import Optional

from PySide6.QtCore import QThreadPool, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from src.api.douban import DEFAULT_CITIES, DoubanClient
from src.models.movie import City, MovieDetail, MovieSummary
from src.ui.detail_view import MovieDetailView
from src.ui.dialogs import ExportExcelDialog, ProxySettingsDialog
from src.ui.widgets import CityPickerDialog, FlowLayout, MovieCard
from src.ui.workers import FunctionWorker


class MainWindow(QMainWindow):
    """豆瓣正在热映桌面端主窗口。"""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("豆瓣正在热映 - 本地电影小工具")
        self.resize(1120, 760)
        self.setMinimumSize(780, 560)

        self.client = DoubanClient()
        self.thread_pool = QThreadPool.globalInstance()
        self.thread_pool.setMaxThreadCount(6)

        self.current_city = City(uid="beijing", name="北京", is_hot=True)
        self.cities: list[City] = list(DEFAULT_CITIES)
        self.all_movies: list[MovieSummary] = []
        self._movie_cards: dict[str, MovieCard] = {}
        self._list_generation = 0
        self._detail_generation = 0
        self._active_workers: set[FunctionWorker] = set()
        self._state_action_cb = None

        self._init_ui()
        self._setup_shortcuts()
        self.load_nowplaying(self.current_city.uid)

    def _init_ui(self) -> None:
        central = QWidget()
        central.setObjectName("CentralWidget")
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 顶部导航栏
        header = QFrame()
        header.setObjectName("HeaderBar")
        header.setFixedHeight(66)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(24, 0, 24, 0)
        header_layout.setSpacing(10)

        logo_badge = QLabel("豆")
        logo_badge.setObjectName("LogoBadge")
        logo_badge.setFixedSize(32, 32)
        logo_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header_layout.addWidget(logo_badge)

        title_label = QLabel("豆瓣电影 · 正在热映")
        title_label.setObjectName("AppTitle")
        header_layout.addWidget(title_label)

        self.status_badge = QLabel("准备就绪")
        self.status_badge.setObjectName("AppSubTitle")
        self.status_badge.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        header_layout.addWidget(self.status_badge, 0, Qt.AlignmentFlag.AlignVCenter)

        header_layout.addStretch()

        self.city_btn = QPushButton(f"城市：{self.current_city.name} ▾")
        self.city_btn.setObjectName("CityButton")
        self.city_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.city_btn.setToolTip("点击切换观影城市")
        self.city_btn.clicked.connect(self._open_city_picker)
        header_layout.addWidget(self.city_btn)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("SearchInput")
        self.search_input.setPlaceholderText("搜索当前城市电影（片名 / 导演 / 演员）...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._on_search_changed)
        header_layout.addWidget(self.search_input)

        self.proxy_btn = QPushButton("多 IP 代理")
        self.proxy_btn.setObjectName("SecondaryButton")
        self.proxy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.proxy_btn.setToolTip("配置多 IP 代理轮换池")
        self.proxy_btn.clicked.connect(self._open_proxy_settings)
        header_layout.addWidget(self.proxy_btn)

        self.export_btn = QPushButton("导出 Excel")
        self.export_btn.setObjectName("SecondaryButton")
        self.export_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.export_btn.setToolTip("勾选最多 5 个城市分 Sheet 导出 Excel")
        self.export_btn.clicked.connect(self._open_export_dialog)
        header_layout.addWidget(self.export_btn)

        self.refresh_btn = QPushButton("↻ 刷新")
        self.refresh_btn.setObjectName("PrimaryButton")
        self.refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_btn.clicked.connect(
            lambda: self.load_nowplaying(self.current_city.uid, force_refresh=True)
        )
        header_layout.addWidget(self.refresh_btn)

        root.addWidget(header)

        # 页面栈：0 = 列表页，1 = 详情页
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)

        # Page 0: 热映列表页
        self.list_page = QWidget()
        list_layout = QVBoxLayout(self.list_page)
        list_layout.setContentsMargins(0, 0, 0, 0)
        list_layout.setSpacing(0)

        self.list_state_banner = QWidget()
        state_layout = QVBoxLayout(self.list_state_banner)
        state_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        state_layout.setSpacing(12)

        self.state_label = QLabel("正在加载豆瓣正在热映电影...")
        self.state_label.setStyleSheet("font-size: 15px; color: #6B7280;")
        self.state_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        state_layout.addWidget(self.state_label)

        self.state_action_btn = QPushButton("重新加载")
        self.state_action_btn.setObjectName("PrimaryButton")
        self.state_action_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.state_action_btn.setVisible(False)
        self.state_action_btn.clicked.connect(self._on_state_action_clicked)
        state_layout.addWidget(self.state_action_btn, 0, Qt.AlignmentFlag.AlignCenter)

        list_layout.addWidget(self.list_state_banner, 1)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setVisible(False)
        list_layout.addWidget(self.scroll_area, 1)

        self.cards_container = QWidget()
        self.flow_layout = FlowLayout(self.cards_container, margin=24, spacing=18)
        self.scroll_area.setWidget(self.cards_container)

        self.stack.addWidget(self.list_page)

        # Page 1: 详情页
        self.detail_view = MovieDetailView()
        self.detail_view.back_requested.connect(self._go_back_to_list)
        self.detail_view.refresh_requested.connect(self._refresh_detail)
        self.stack.addWidget(self.detail_view)

    def _setup_shortcuts(self) -> None:
        esc = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        esc.activated.connect(self._handle_escape)

        find_sc = QShortcut(QKeySequence.StandardKey.Find, self)
        find_sc.activated.connect(self._focus_search)

    def _handle_escape(self) -> None:
        if self.stack.currentIndex() == 1:
            self._go_back_to_list()
        elif self.search_input.text():
            self.search_input.clear()

    def _focus_search(self) -> None:
        if self.stack.currentIndex() == 1:
            self._go_back_to_list()
        self.search_input.setFocus()
        self.search_input.selectAll()

    def _run_worker(
        self, fn, on_success, on_error=None, *args, **kwargs
    ) -> FunctionWorker:
        worker = FunctionWorker(fn, *args, **kwargs)
        self._active_workers.add(worker)

        def _cleanup():
            self._active_workers.discard(worker)

        worker.signals.finished.connect(lambda res: (_cleanup(), on_success(res)))
        worker.signals.error.connect(
            lambda err: (_cleanup(), on_error(err) if on_error else None)
        )
        self.thread_pool.start(worker)
        return worker

    def load_nowplaying(self, city_uid: str, force_refresh: bool = False) -> None:
        self._list_generation += 1
        gen = self._list_generation

        self.stack.setCurrentIndex(0)
        self.refresh_btn.setEnabled(False)
        self.city_btn.setEnabled(False)
        self.status_badge.setText(f"{self.current_city.name} · 加载中...")
        self._show_state(f"正在获取「{self.current_city.name}」的正在热映电影...")

        def _on_success(result: tuple[list[MovieSummary], list[City]]) -> None:
            if gen != self._list_generation:
                return
            movies, cities = result
            self.refresh_btn.setEnabled(True)
            self.city_btn.setEnabled(True)
            if cities:
                self.cities = cities
                matched = next((c for c in cities if c.uid == city_uid), None)
                if matched:
                    self.current_city = matched
                    self.city_btn.setText(f"城市：{matched.name} ▾")

            self.all_movies = movies
            self._render_filtered_movies()

        def _on_error(err: str) -> None:
            if gen != self._list_generation:
                return
            self.refresh_btn.setEnabled(True)
            self.city_btn.setEnabled(True)
            self.status_badge.setText(f"{self.current_city.name} · 加载失败")
            self._show_state(
                f"获取「{self.current_city.name}」热映数据失败：{err}",
                action_text="重试",
                action_cb=lambda: self.load_nowplaying(city_uid, force_refresh=True),
            )

        self._run_worker(
            self.client.get_nowplaying,
            _on_success,
            _on_error,
            city_uid,
            force_refresh,
        )

    def _on_state_action_clicked(self) -> None:
        if self._state_action_cb:
            self._state_action_cb()

    def _show_state(
        self,
        text: str,
        action_text: Optional[str] = None,
        action_cb=None,
    ) -> None:
        self.scroll_area.setVisible(False)
        self.list_state_banner.setVisible(True)
        self.state_label.setText(text)
        self._state_action_cb = action_cb
        if action_text and action_cb:
            self.state_action_btn.setText(action_text)
            self.state_action_btn.setVisible(True)
        else:
            self.state_action_btn.setVisible(False)

    def _render_filtered_movies(self) -> None:
        keyword = self.search_input.text().strip()
        filtered = [m for m in self.all_movies if m.matches(keyword)]

        if not self.all_movies:
            self.status_badge.setText(f"{self.current_city.name} · 暂无热映")
            self._show_state(
                f"「{self.current_city.name}」当前暂无正在热映的电影数据",
                action_text="切换其他城市",
                action_cb=self._open_city_picker,
            )
            return

        if not filtered:
            self.status_badge.setText(f"{self.current_city.name} · 0 / {len(self.all_movies)} 部")
            self._show_state(
                f"在「{self.current_city.name}」的 {len(self.all_movies)} 部热映电影中，未找到匹配「{keyword}」的结果",
                action_text="清空搜索",
                action_cb=self.search_input.clear,
            )
            return

        if keyword:
            self.status_badge.setText(
                f"{self.current_city.name} · 匹配 {len(filtered)} / {len(self.all_movies)} 部"
            )
        else:
            self.status_badge.setText(f"{self.current_city.name} · {len(filtered)} 部热映")

        self.list_state_banner.setVisible(False)
        self.scroll_area.setVisible(True)
        self._clear_cards()

        gen = self._list_generation
        for movie in filtered:
            card = MovieCard(movie)
            card.clicked.connect(self._open_movie_detail)
            self.flow_layout.addWidget(card)
            self._movie_cards[movie.id] = card

            if movie.poster_url:
                self._run_worker(
                    self.client.fetch_poster_bytes,
                    lambda data, mid=movie.id, g=gen: self._on_card_poster_loaded(mid, g, data),
                    None,
                    movie.poster_url,
                )
            else:
                card.set_poster_bytes(None)

    def _on_card_poster_loaded(self, movie_id: str, gen: int, data: Optional[bytes]) -> None:
        if gen != self._list_generation:
            return
        card = self._movie_cards.get(movie_id)
        if card:
            card.set_poster_bytes(data)

    def _clear_cards(self) -> None:
        self._movie_cards.clear()
        while self.flow_layout.count():
            item = self.flow_layout.takeAt(0)
            widget = item.widget() if item else None
            if widget:
                widget.deleteLater()

    def _on_search_changed(self, _text: str) -> None:
        if self.stack.currentIndex() == 1:
            self.stack.setCurrentIndex(0)
        if self.all_movies:
            self._render_filtered_movies()

    def _open_city_picker(self) -> None:
        dialog = CityPickerDialog(self.cities, self.current_city.uid, self)
        if dialog.exec() and dialog.selected_city:
            chosen = dialog.selected_city
            if chosen.uid != self.current_city.uid:
                self.current_city = chosen
                self.city_btn.setText(f"城市：{chosen.name} ▾")
                self.search_input.clear()
                self.load_nowplaying(chosen.uid)
            elif self.stack.currentIndex() == 1:
                self.stack.setCurrentIndex(0)

    def _sync_proxy_button(self) -> None:
        pool = self.client.proxy_pool
        if pool.enabled and pool.proxies:
            self.proxy_btn.setText(f"多 IP 代理 ({len(pool.proxies)})")
            self.proxy_btn.setObjectName("ProxyActiveButton")
        else:
            self.proxy_btn.setText("多 IP 代理")
            self.proxy_btn.setObjectName("SecondaryButton")
        self.proxy_btn.style().unpolish(self.proxy_btn)
        self.proxy_btn.style().polish(self.proxy_btn)

    def _open_proxy_settings(self) -> None:
        dialog = ProxySettingsDialog(self.client, self)
        if dialog.exec():
            self._sync_proxy_button()

    def _open_export_dialog(self) -> None:
        dialog = ExportExcelDialog(self.client, self.cities, self.current_city, self)
        dialog.exec()
        self._sync_proxy_button()

    def _open_movie_detail(self, movie: MovieSummary) -> None:
        self._detail_generation += 1
        gen = self._detail_generation

        self.stack.setCurrentIndex(1)
        self.detail_view.show_loading(movie.id, movie.title)
        self._fetch_detail_async(movie.id, movie, gen, force_refresh=False)

    def _refresh_detail(self, movie_id: str) -> None:
        if not movie_id:
            return
        self._detail_generation += 1
        gen = self._detail_generation
        fallback = next((m for m in self.all_movies if m.id == movie_id), None)
        self.detail_view.show_loading(movie_id, fallback.title if fallback else "电影详情")
        self._fetch_detail_async(movie_id, fallback, gen, force_refresh=True)

    def _fetch_detail_async(
        self,
        movie_id: str,
        fallback: Optional[MovieSummary],
        gen: int,
        force_refresh: bool,
    ) -> None:
        def _on_detail_loaded(detail: MovieDetail) -> None:
            if gen != self._detail_generation:
                return
            self.detail_view.set_detail(detail)
            if detail.poster_url:
                self._run_worker(
                    self.client.fetch_poster_bytes,
                    lambda data, mid=detail.id, g=gen: (
                        self.detail_view.set_poster_bytes(mid, data)
                        if g == self._detail_generation
                        else None
                    ),
                    None,
                    detail.poster_url,
                )
            else:
                self.detail_view.set_poster_bytes(detail.id, None)

        def _on_detail_error(_err: str) -> None:
            if gen != self._detail_generation:
                return
            if fallback:
                _on_detail_loaded(
                    MovieDetail(
                        id=fallback.id,
                        title=fallback.title,
                        year=fallback.release_year,
                        score=fallback.score,
                        vote_count=fallback.vote_count,
                        poster_url=fallback.poster_url,
                        intro="获取电影详情失败，请检查网络连接后重试。",
                        douban_url=f"https://movie.douban.com/subject/{fallback.id}/",
                        partial=True,
                    )
                )

        self._run_worker(
            self.client.get_movie_detail,
            _on_detail_loaded,
            _on_detail_error,
            movie_id,
            fallback,
            force_refresh,
        )

    def _go_back_to_list(self) -> None:
        self.stack.setCurrentIndex(0)

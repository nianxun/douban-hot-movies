from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QThreadPool, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QFont, QPalette
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from src.api.douban import DoubanClient
from src.api.exporter import MAX_EXPORT_CITIES, ExportResult, export_cities_to_excel
from src.models.movie import City
from src.ui.workers import FunctionWorker


class ProxySettingsDialog(QDialog):
    """多 IP 代理轮换设置弹窗。"""

    def __init__(self, client: DoubanClient, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.client = client
        self.setWindowTitle("多 IP 代理池设置")
        self.setMinimumSize(460, 420)
        self.setStyleSheet(
            """
            QDialog { background-color: #FFFFFF; }
            QLabel { color: #1F2937; font-size: 13px; }
            QPlainTextEdit {
                border: 1px solid #D1D5DB; border-radius: 8px;
                padding: 8px 10px; font-size: 13px; background: #F9FAFB;
                font-family: "Consolas", "Microsoft YaHei UI", monospace;
            }
            QPlainTextEdit:focus { border: 1.5px solid #00B51D; background: #FFFFFF; }
            QCheckBox { font-size: 13px; color: #1F2937; spacing: 6px; }
            """
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(12)

        desc = QLabel(
            "配置多个代理 IP 后，在浏览电影、查看详情及批量导出多城市 Excel 时，"
            "系统将按轮询顺序自动切换代理 IP；若某个代理请求失败将自动尝试下一个。"
        )
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #4B5563; line-height: 1.5;")
        root.addWidget(desc)

        self.enable_cb = QCheckBox("启用多 IP 代理轮换")
        self.enable_cb.setChecked(client.proxy_pool.enabled)
        root.addWidget(self.enable_cb)

        self.fallback_cb = QCheckBox("当所有代理均不可用时，自动回退直连")
        self.fallback_cb.setChecked(client.proxy_pool.fallback_direct)
        root.addWidget(self.fallback_cb)

        list_label = QLabel("代理 IP 列表（每行一个，支持 http:// / https:// / socks5://）：")
        list_label.setStyleSheet("font-weight: 600; margin-top: 4px;")
        root.addWidget(list_label)

        self.proxy_edit = QPlainTextEdit()
        self.proxy_edit.setPlaceholderText(
            "示例：\nhttp://127.0.0.1:7890\nhttp://user:pass@1.2.3.4:8080\n192.168.1.100:8888"
        )
        self.proxy_edit.setPlainText("\n".join(client.proxy_pool.proxies))
        root.addWidget(self.proxy_edit, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()

        cancel_btn = QPushButton("取消")
        cancel_btn.setObjectName("SecondaryButton")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        save_btn = QPushButton("保存配置")
        save_btn.setObjectName("PrimaryButton")
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.clicked.connect(self._save)
        btn_row.addWidget(save_btn)
        root.addLayout(btn_row)

    def _save(self) -> None:
        lines = self.proxy_edit.toPlainText().splitlines()
        enabled = self.enable_cb.isChecked()
        fallback = self.fallback_cb.isChecked()
        self.client.proxy_pool.set_proxies(lines, enabled=enabled, fallback_direct=fallback)
        if enabled and not self.client.proxy_pool.proxies:
            QMessageBox.information(
                self, "提示", "已启用代理，但代理列表为空，当前将暂时保持直连。"
            )
        self.accept()


class ExportExcelDialog(QDialog):
    """多城市分 Sheet 导出 Excel 弹窗（上限 5 个城市）。"""

    def __init__(
        self,
        client: DoubanClient,
        cities: list[City],
        current_city: City,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.client = client
        self.cities = cities
        self._selected_uids: set[str] = {current_city.uid}
        self._updating_checks = False
        self._worker: Optional[FunctionWorker] = None

        self.setWindowTitle(f"导出 Excel（最多选 {MAX_EXPORT_CITIES} 个城市）")
        self.setMinimumSize(500, 580)
        self.setStyleSheet(
            """
            QDialog { background-color: #FFFFFF; }
            QLineEdit {
                border: 1px solid #D1D5DB; border-radius: 8px;
                padding: 7px 12px; font-size: 13px; background: #F9FAFB;
            }
            QLineEdit:focus { border: 1.5px solid #00B51D; background: #FFFFFF; }
            QScrollArea#CityCheckScroll {
                border: 1px solid #E5E7EB; border-radius: 8px; background: #FFFFFF;
            }
            """
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(12)

        top_info = QHBoxLayout()
        title = QLabel(f"勾选需要导出的城市（上限 {MAX_EXPORT_CITIES} 个，按城市分 Sheet）")
        title.setStyleSheet("font-size: 14px; font-weight: 700; color: #111827;")
        top_info.addWidget(title)
        top_info.addStretch()

        self.count_badge = QLabel()
        self.count_badge.setStyleSheet(
            "background: #ECFDF5; color: #047857; border: 1px solid #A7F3D0; "
            "border-radius: 10px; padding: 2px 10px; font-size: 12px; font-weight: 600;"
        )
        top_info.addWidget(self.count_badge)
        root.addLayout(top_info)

        # 网络代理状态栏
        proxy_bar = QFrame()
        proxy_bar.setObjectName("ProxyBar")
        proxy_bar.setStyleSheet(
            "QFrame#ProxyBar { background: #F9FAFB; border: 1px solid #E5E7EB; border-radius: 8px; }"
        )
        proxy_row = QHBoxLayout(proxy_bar)
        proxy_row.setContentsMargins(12, 8, 12, 8)
        self.proxy_status_label = QLabel()
        self.proxy_status_label.setStyleSheet("font-size: 12px; color: #374151;")
        proxy_row.addWidget(self.proxy_status_label)
        proxy_row.addStretch()
        cfg_proxy_btn = QPushButton("配置多 IP 代理")
        cfg_proxy_btn.setObjectName("SecondaryButton")
        cfg_proxy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cfg_proxy_btn.clicked.connect(self._open_proxy_settings)
        proxy_row.addWidget(cfg_proxy_btn)
        root.addWidget(proxy_bar)

        # 搜索与快捷按钮
        filter_row = QHBoxLayout()
        filter_row.setSpacing(8)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("搜索城市名称或拼音...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._populate_list)
        filter_row.addWidget(self.search_input, 1)

        hot5_btn = QPushButton("选热门前5")
        hot5_btn.setObjectName("SecondaryButton")
        hot5_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        hot5_btn.clicked.connect(self._select_hot_five)
        filter_row.addWidget(hot5_btn)

        clear_btn = QPushButton("清空")
        clear_btn.setObjectName("SecondaryButton")
        clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        clear_btn.clicked.connect(self._clear_selection)
        filter_row.addWidget(clear_btn)
        root.addLayout(filter_row)

        # 城市多选滚动列表
        self.scroll_area = QScrollArea()
        self.scroll_area.setObjectName("CityCheckScroll")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_container = QWidget()
        pal = self.scroll_container.palette()
        pal.setColor(QPalette.ColorRole.Window, QColor("#FFFFFF"))
        self.scroll_container.setPalette(pal)
        self.scroll_container.setAutoFillBackground(True)
        self.scroll_layout = QVBoxLayout(self.scroll_container)
        self.scroll_layout.setContentsMargins(14, 10, 14, 10)
        self.scroll_layout.setSpacing(4)
        self.scroll_layout.addStretch()
        self.scroll_area.setWidget(self.scroll_container)
        root.addWidget(self.scroll_area, 1)

        # 进度条与状态
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setTextVisible(True)
        root.addWidget(self.progress_bar)

        self.progress_label = QLabel("")
        self.progress_label.setStyleSheet("font-size: 12px; color: #6B7280;")
        self.progress_label.setVisible(False)
        root.addWidget(self.progress_label)

        # 底部操作按钮
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        self.close_btn = QPushButton("关闭")
        self.close_btn.setObjectName("SecondaryButton")
        self.close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_btn.clicked.connect(self.reject)
        btn_row.addWidget(self.close_btn)

        self.export_btn = QPushButton("选择路径并导出 Excel")
        self.export_btn.setObjectName("PrimaryButton")
        self.export_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.export_btn.clicked.connect(self._start_export)
        btn_row.addWidget(self.export_btn)
        root.addLayout(btn_row)

        self._refresh_proxy_status()
        self._update_count_badge()
        self._populate_list()

    def _refresh_proxy_status(self) -> None:
        self.proxy_status_label.setText(
            f"当前抓取策略：{self.client.proxy_pool.summary_text()}"
        )

    def _open_proxy_settings(self) -> None:
        dlg = ProxySettingsDialog(self.client, self)
        if dlg.exec():
            self._refresh_proxy_status()

    def _update_count_badge(self) -> None:
        self.count_badge.setText(f"已选 {len(self._selected_uids)} / {MAX_EXPORT_CITIES} 个")

    def _populate_list(self) -> None:
        kw = self.search_input.text().strip().lower()
        self._updating_checks = True
        while self.scroll_layout.count() > 1:
            item = self.scroll_layout.takeAt(0)
            w = item.widget() if item else None
            if w:
                w.deleteLater()

        item_font = QFont("Microsoft YaHei UI", 10)
        for city in self.cities:
            if kw and kw not in city.name.lower() and kw not in city.uid.lower():
                continue
            tag = "  [热门]" if city.is_hot else ""
            cb = QCheckBox(f"{city.name} ({city.uid}){tag}")
            cb.setFont(item_font)
            cb.setFixedHeight(30)
            cb.setChecked(city.uid in self._selected_uids)
            cb.setCursor(Qt.CursorShape.PointingHandCursor)
            cb.stateChanged.connect(
                lambda state, c=city, box=cb: self._on_checkbox_changed(c, box, state)
            )
            self.scroll_layout.insertWidget(self.scroll_layout.count() - 1, cb)
        self._updating_checks = False

    def _on_checkbox_changed(self, city: City, box: QCheckBox, state: int) -> None:
        if self._updating_checks:
            return
        checked = state == Qt.CheckState.Checked.value
        if checked:
            if city.uid not in self._selected_uids:
                if len(self._selected_uids) >= MAX_EXPORT_CITIES:
                    self._updating_checks = True
                    box.setChecked(False)
                    self._updating_checks = False
                    QMessageBox.warning(
                        self,
                        "超出上限",
                        f"单次最多勾选 {MAX_EXPORT_CITIES} 个城市进行分 Sheet 导出。",
                    )
                    return
                self._selected_uids.add(city.uid)
        else:
            self._selected_uids.discard(city.uid)
        self._update_count_badge()

    def _select_hot_five(self) -> None:
        hot = [c for c in self.cities if c.is_hot][:MAX_EXPORT_CITIES]
        if len(hot) < MAX_EXPORT_CITIES:
            hot = self.cities[:MAX_EXPORT_CITIES]
        self._selected_uids = {c.uid for c in hot}
        self._update_count_badge()
        self._populate_list()

    def _clear_selection(self) -> None:
        self._selected_uids.clear()
        self._update_count_badge()
        self._populate_list()

    def _start_export(self) -> None:
        chosen = [c for c in self.cities if c.uid in self._selected_uids]
        if not chosen:
            QMessageBox.warning(self, "提示", "请至少勾选 1 个城市后再导出。")
            return
        if len(chosen) > MAX_EXPORT_CITIES:
            QMessageBox.warning(self, "超出上限", f"单次最多导出 {MAX_EXPORT_CITIES} 个城市。")
            return

        default_name = "豆瓣正在热映_" + "_".join(c.name for c in chosen[:3])
        if len(chosen) > 3:
            default_name += f"等{len(chosen)}城"
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "保存 Excel 文件",
            f"{default_name}.xlsx",
            "Excel 文件 (*.xlsx)",
        )
        if not file_path:
            return

        self.export_btn.setEnabled(False)
        self.close_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, len(chosen))
        self.progress_bar.setValue(0)
        self.progress_label.setVisible(True)
        self.progress_label.setText("正在准备抓取并导出...")

        def _do_export() -> ExportResult:
            return export_cities_to_excel(
                self.client,
                chosen,
                Path(file_path),
                progress_cb=None,
            )

        self._worker = FunctionWorker(_do_export)
        self._worker.signals.finished.connect(self._on_export_success)
        self._worker.signals.error.connect(self._on_export_error)
        QThreadPool.globalInstance().start(self._worker)

    def _on_export_success(self, result: ExportResult) -> None:
        self.export_btn.setEnabled(True)
        self.close_btn.setEnabled(True)
        self.progress_bar.setValue(self.progress_bar.maximum())
        self.progress_label.setText("导出完成！")

        summary_lines = [
            f"• {s.city_name}：{s.movie_count} 部（线路：{s.proxy_used}）"
            for s in result.stats
        ]
        msg = (
            f"已成功导出到：\n{result.output_path}\n\n"
            + "\n".join(summary_lines)
        )
        box = QMessageBox(self)
        box.setWindowTitle("导出成功")
        box.setText(msg)
        open_btn = box.addButton("打开 Excel 文件", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("确定", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() == open_btn:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(result.output_path)))
        self.accept()

    def _on_export_error(self, err: str) -> None:
        self.export_btn.setEnabled(True)
        self.close_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.progress_label.setVisible(False)
        QMessageBox.critical(self, "导出失败", f"导出过程中发生错误：\n{err}")

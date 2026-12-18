import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from src.api.douban import DoubanClient
from src.models.movie import City

MAX_EXPORT_CITIES = 5

_INVALID_SHEET_CHARS = re.compile(r"[:\\/*?\[\]]")


def _sanitize_sheet_name(name: str, existing: set[str]) -> str:
    cleaned = _INVALID_SHEET_CHARS.sub("_", name).strip() or "Sheet"
    base = cleaned[:31]
    candidate = base
    idx = 2
    while candidate in existing:
        suffix = f"_{idx}"
        candidate = f"{base[: 31 - len(suffix)]}{suffix}"
        idx += 1
    existing.add(candidate)
    return candidate


@dataclass
class CityExportStat:
    city_name: str
    city_uid: str
    movie_count: int
    proxy_used: str


@dataclass
class ExportResult:
    output_path: Path
    stats: list[CityExportStat] = field(default_factory=list)


def export_cities_to_excel(
    client: DoubanClient,
    cities: list[City],
    output_path: Path,
    progress_cb: Optional[Callable[[int, int, str], None]] = None,
) -> ExportResult:
    """抓取指定城市正在热映数据并按城市分 Sheet 导出到 Excel。"""
    if not cities:
        raise ValueError("请至少选择 1 个城市进行导出。")
    if len(cities) > MAX_EXPORT_CITIES:
        raise ValueError(f"单次最多支持导出 {MAX_EXPORT_CITIES} 个城市。")

    wb = Workbook()
    default_ws = wb.active
    wb.remove(default_ws)

    header_fill = PatternFill(start_color="00B51D", end_color="00B51D", fill_type="solid")
    header_font = Font(name="Microsoft YaHei UI", size=11, bold=True, color="FFFFFF")
    body_font = Font(name="Microsoft YaHei UI", size=10, color="1F2937")
    thin_side = Side(style="thin", color="E5E7EB")
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    headers = [
        "电影ID",
        "片名",
        "豆瓣评分",
        "评价人数",
        "上映年份",
        "片长",
        "制片国家/地区",
        "导演",
        "主演",
        "海报链接",
    ]
    col_widths = [12, 24, 11, 12, 11, 12, 18, 22, 34, 42]

    used_sheet_names: set[str] = set()
    stats: list[CityExportStat] = []
    total = len(cities)

    for idx, city in enumerate(cities, start=1):
        if progress_cb:
            progress_cb(idx, total, f"正在抓取「{city.name}」({idx}/{total})...")

        movies, _ = client.get_nowplaying(city.uid, force_refresh=True)
        proxy_used = client.proxy_pool.last_used_proxy or "直连"

        sheet_title = _sanitize_sheet_name(city.name, used_sheet_names)
        ws = wb.create_sheet(title=sheet_title)
        ws.freeze_panes = "A2"
        ws.views.sheetView[0].showGridLines = True

        # 写入表头
        ws.append(headers)
        ws.row_dimensions[1].height = 26
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.border = cell_border
            cell.alignment = Alignment(horizontal="center", vertical="center")

        # 写入电影数据
        for row_idx, m in enumerate(movies, start=2):
            row_values = [
                m.id,
                m.title,
                m.score if m.score > 0 else "暂无评分",
                m.vote_count,
                m.release_year,
                m.duration,
                m.region,
                m.director,
                m.actors,
                m.poster_url,
            ]
            ws.append(row_values)
            ws.row_dimensions[row_idx].height = 21
            for col_idx in range(1, len(headers) + 1):
                cell = ws.cell(row=row_idx, column=col_idx)
                cell.font = body_font
                cell.border = cell_border
                align_h = "center" if col_idx in (1, 3, 4, 5, 6) else "left"
                cell.alignment = Alignment(horizontal=align_h, vertical="center")

        ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{max(1, len(movies) + 1)}"
        for col_idx, width in enumerate(col_widths, start=1):
            ws.column_dimensions[get_column_letter(col_idx)].width = width

        stats.append(
            CityExportStat(
                city_name=city.name,
                city_uid=city.uid,
                movie_count=len(movies),
                proxy_used=proxy_used,
            )
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    return ExportResult(output_path=output_path, stats=stats)

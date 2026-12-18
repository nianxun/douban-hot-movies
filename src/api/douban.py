import hashlib
import os
import tempfile
from pathlib import Path
from typing import Optional

import requests
from bs4 import BeautifulSoup

from src.api.proxy_pool import ProxyPool
from src.models.movie import City, MovieDetail, MovieSummary

HOT_CITY_UIDS = [
    "beijing",
    "shanghai",
    "guangzhou",
    "shenzhen",
    "chengdu",
    "hangzhou",
    "wuhan",
    "nanjing",
    "chongqing",
    "xian",
    "suzhou",
    "tianjin",
]

DEFAULT_CITIES = [
    City(uid="beijing", name="北京", is_hot=True),
    City(uid="shanghai", name="上海", is_hot=True),
    City(uid="guangzhou", name="广州", is_hot=True),
    City(uid="shenzhen", name="深圳", is_hot=True),
    City(uid="chengdu", name="成都", is_hot=True),
    City(uid="hangzhou", name="杭州", is_hot=True),
    City(uid="wuhan", name="武汉", is_hot=True),
    City(uid="nanjing", name="南京", is_hot=True),
    City(uid="chongqing", name="重庆", is_hot=True),
    City(uid="xian", name="西安", is_hot=True),
    City(uid="suzhou", name="苏州", is_hot=True),
    City(uid="tianjin", name="天津", is_hot=True),
]

PC_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Referer": "https://movie.douban.com/",
}

MOBILE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Referer": "https://m.douban.com/",
}


def _safe_float(val: str | float | int | None, default: float = 0.0) -> float:
    try:
        return float(val) if val not in (None, "") else default
    except (ValueError, TypeError):
        return default


def _safe_int(val: str | int | None, default: int = 0) -> int:
    try:
        return int(val) if val not in (None, "") else default
    except (ValueError, TypeError):
        return default


class DoubanClient:
    """豆瓣电影数据客户端，负责热映列表、城市列表、电影详情及海报缓存。"""

    def __init__(
        self,
        cache_dir: Optional[Path] = None,
        timeout: int = 12,
        proxy_pool: Optional[ProxyPool] = None,
    ) -> None:
        self.timeout = timeout
        self.session = requests.Session()
        self.proxy_pool = proxy_pool or ProxyPool()
        base_cache = cache_dir or Path(
            os.getenv("LOCALAPPDATA") or tempfile.gettempdir()
        ) / "DoubanHotMovies" / "cache"
        self.poster_cache_dir = base_cache / "posters"
        self.poster_cache_dir.mkdir(parents=True, exist_ok=True)

        self._cities_cache: list[City] = []
        self._nowplaying_cache: dict[str, list[MovieSummary]] = {}
        self._detail_cache: dict[str, MovieDetail] = {}

    def _request_with_proxy(self, url: str, headers: dict) -> requests.Response:
        """按代理池轮换顺序发起 GET 请求，失败自动尝试下一个代理或直连。"""
        candidates = self.proxy_pool.iter_candidates()
        last_exc: Optional[Exception] = None
        for proxy in candidates:
            proxies = {"http": proxy, "https": proxy} if proxy else None
            try:
                resp = self.session.get(
                    url, headers=headers, proxies=proxies, timeout=self.timeout
                )
                resp.raise_for_status()
                self.proxy_pool.mark_used(proxy)
                return resp
            except Exception as exc:
                last_exc = exc
                continue
        if last_exc:
            raise last_exc
        raise RuntimeError("网络请求失败")

    def get_nowplaying(
        self, city_uid: str = "beijing", force_refresh: bool = False
    ) -> tuple[list[MovieSummary], list[City]]:
        """获取指定城市的正在热映电影列表和全量城市列表。"""
        if not force_refresh and city_uid in self._nowplaying_cache and self._cities_cache:
            return self._nowplaying_cache[city_uid], self._cities_cache

        url = f"https://movie.douban.com/cinema/nowplaying/{city_uid}/"
        resp = self._request_with_proxy(url, headers=PC_HEADERS)

        soup = BeautifulSoup(resp.text, "html.parser")
        cities = self._parse_cities(soup)
        if cities:
            self._cities_cache = cities
        elif not self._cities_cache:
            self._cities_cache = list(DEFAULT_CITIES)

        movies = self._parse_nowplaying(soup)
        self._nowplaying_cache[city_uid] = movies
        return movies, self._cities_cache

    def _parse_cities(self, soup: BeautifulSoup) -> list[City]:
        cities: list[City] = []
        seen_uids: set[str] = set()
        hot_set = set(HOT_CITY_UIDS)

        for a in soup.select("a.city-item"):
            uid = (a.get("uid") or "").strip()
            name = a.get_text(strip=True)
            if not uid or not name or uid in seen_uids:
                continue
            seen_uids.add(uid)
            cities.append(
                City(
                    uid=uid,
                    name=name,
                    city_id=(a.get("id") or "").strip(),
                    is_hot=uid in hot_set,
                )
            )

        # 按热门城市优先排序，其余保持原序
        hot_order = {uid: idx for idx, uid in enumerate(HOT_CITY_UIDS)}
        cities.sort(key=lambda c: (0, hot_order[c.uid]) if c.uid in hot_order else (1, c.name))
        return cities

    def _parse_nowplaying(self, soup: BeautifulSoup) -> list[MovieSummary]:
        nowplaying_div = soup.find("div", id="nowplaying")
        if not nowplaying_div:
            return []

        movies: list[MovieSummary] = []
        for item in nowplaying_div.select("li.list-item"):
            movie_id = (item.get("data-subject") or item.get("id") or "").strip()
            title = (item.get("data-title") or "").strip()
            if not movie_id or not title:
                continue

            img = item.select_one("li.poster img")
            poster_url = (img.get("src") or "").strip() if img else ""

            movies.append(
                MovieSummary(
                    id=movie_id,
                    title=title,
                    score=_safe_float(item.get("data-score")),
                    star=_safe_int(item.get("data-star")),
                    vote_count=_safe_int(item.get("data-votecount")),
                    release_year=(item.get("data-release") or "").strip(),
                    duration=(item.get("data-duration") or "").strip(),
                    region=(item.get("data-region") or "").strip(),
                    director=(item.get("data-director") or "").strip(),
                    actors=(item.get("data-actors") or "").strip(),
                    poster_url=poster_url,
                )
            )
        return movies

    def get_movie_detail(
        self,
        movie_id: str,
        fallback: Optional[MovieSummary] = None,
        force_refresh: bool = False,
    ) -> MovieDetail:
        """获取电影详细信息，优先使用 Rexxar API，失败时降级返回列表基础信息。"""
        if not force_refresh and movie_id in self._detail_cache:
            return self._detail_cache[movie_id]

        url = f"https://m.douban.com/rexxar/api/v2/movie/{movie_id}"
        try:
            resp = self._request_with_proxy(url, headers=MOBILE_HEADERS)
            data = resp.json()

            rating = data.get("rating") or {}
            pic = data.get("pic") or {}
            poster_url = (
                pic.get("large")
                or data.get("cover_url")
                or pic.get("normal")
                or (fallback.poster_url if fallback else "")
            )

            directors = [d.get("name", "") for d in (data.get("directors") or []) if d.get("name")]
            actors = [a.get("name", "") for a in (data.get("actors") or []) if a.get("name")]
            tags = [
                t.get("name", "") if isinstance(t, dict) else str(t)
                for t in (data.get("tags") or [])
            ]
            tags = [t for t in tags if t][:10]

            detail = MovieDetail(
                id=str(data.get("id") or movie_id),
                title=data.get("title") or (fallback.title if fallback else ""),
                original_title=data.get("original_title") or "",
                year=str(data.get("year") or (fallback.release_year if fallback else "")),
                score=_safe_float(rating.get("value")),
                star_count=_safe_float(rating.get("star_count")),
                vote_count=_safe_int(rating.get("count")),
                null_rating_reason=data.get("null_rating_reason") or "",
                poster_url=poster_url,
                genres=list(data.get("genres") or []),
                countries=list(data.get("countries") or []),
                languages=list(data.get("languages") or []),
                pubdates=list(data.get("pubdate") or []),
                durations=list(data.get("durations") or []),
                directors=directors,
                actors=actors,
                aka=list(data.get("aka") or []),
                intro=(data.get("intro") or "").strip(),
                tags=tags,
                douban_url=data.get("url") or f"https://movie.douban.com/subject/{movie_id}/",
                partial=False,
            )
            self._detail_cache[movie_id] = detail
            return detail
        except Exception:
            if fallback:
                return MovieDetail(
                    id=fallback.id,
                    title=fallback.title,
                    year=fallback.release_year,
                    score=fallback.score,
                    star_count=fallback.star / 10.0 if fallback.star else 0.0,
                    vote_count=fallback.vote_count,
                    poster_url=fallback.poster_url,
                    countries=[fallback.region] if fallback.region else [],
                    durations=[fallback.duration] if fallback.duration else [],
                    directors=fallback.director.split() if fallback.director else [],
                    actors=[a.strip() for a in fallback.actors.split("/") if a.strip()],
                    intro="暂未获取到完整剧情简介，请检查网络后点击重试或前往豆瓣网页查看。",
                    douban_url=f"https://movie.douban.com/subject/{fallback.id}/",
                    partial=True,
                )
            raise

    def fetch_poster_bytes(self, url: str) -> Optional[bytes]:
        """下载或从本地磁盘缓存读取海报图片字节数据。"""
        if not url:
            return None
        key = hashlib.md5(url.encode("utf-8")).hexdigest()
        cache_path = self.poster_cache_dir / f"{key}.img"
        if cache_path.exists() and cache_path.stat().st_size > 1024:
            try:
                cached = cache_path.read_bytes()
                if not cached.lstrip().startswith(b"<"):
                    return cached
            except OSError:
                pass

        candidates = [url]
        if "img9.doubanio.com" in url:
            for alt_host in ("img1.doubanio.com", "img2.doubanio.com", "img3.doubanio.com"):
                candidates.append(url.replace("img9.doubanio.com", alt_host))

        for target_url in candidates:
            try:
                resp = self._request_with_proxy(target_url, headers=MOBILE_HEADERS)
                content_type = (resp.headers.get("Content-Type") or "").lower()
                content = resp.content
                if (
                    content
                    and content_type.startswith("image/")
                    and not content.lstrip().startswith(b"<")
                ):
                    try:
                        cache_path.write_bytes(content)
                    except OSError:
                        pass
                    return content
            except Exception:
                continue
        return None

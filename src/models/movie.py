from dataclasses import dataclass, field


@dataclass(frozen=True)
class City:
    """豆瓣城市数据模型。"""

    uid: str
    name: str
    city_id: str = ""
    is_hot: bool = False


@dataclass
class MovieSummary:
    """正在热映电影列表项数据模型。"""

    id: str
    title: str
    score: float = 0.0
    star: int = 0
    vote_count: int = 0
    release_year: str = ""
    duration: str = ""
    region: str = ""
    director: str = ""
    actors: str = ""
    poster_url: str = ""

    @property
    def score_text(self) -> str:
        return f"{self.score:.1f}" if self.score > 0 else "暂无评分"

    def matches(self, keyword: str) -> bool:
        """判断电影是否匹配搜索关键字（支持片名、导演、主演、地区）。"""
        kw = keyword.strip().lower()
        if not kw:
            return True
        haystack = " ".join(
            [self.title, self.director, self.actors, self.region]
        ).lower()
        return kw in haystack


@dataclass
class MovieDetail:
    """豆瓣电影详情数据模型。"""

    id: str
    title: str
    original_title: str = ""
    year: str = ""
    score: float = 0.0
    star_count: float = 0.0
    vote_count: int = 0
    null_rating_reason: str = ""
    poster_url: str = ""
    genres: list[str] = field(default_factory=list)
    countries: list[str] = field(default_factory=list)
    languages: list[str] = field(default_factory=list)
    pubdates: list[str] = field(default_factory=list)
    durations: list[str] = field(default_factory=list)
    directors: list[str] = field(default_factory=list)
    actors: list[str] = field(default_factory=list)
    aka: list[str] = field(default_factory=list)
    intro: str = ""
    tags: list[str] = field(default_factory=list)
    douban_url: str = ""
    partial: bool = False

    @property
    def score_text(self) -> str:
        return f"{self.score:.1f}" if self.score > 0 else "暂无评分"

import threading
from typing import Optional


def normalize_proxy(raw: str) -> str:
    """规范化代理地址，无协议前缀时默认补充 http://。"""
    item = raw.strip()
    if not item:
        return ""
    if "://" not in item:
        item = f"http://{item}"
    return item


class ProxyPool:
    """线程安全的多 IP 代理轮换池。"""

    def __init__(
        self,
        proxies: Optional[list[str]] = None,
        enabled: bool = False,
        fallback_direct: bool = True,
    ) -> None:
        self._lock = threading.Lock()
        self._proxies: list[str] = []
        self._index: int = 0
        self.enabled = enabled
        self.fallback_direct = fallback_direct
        self.last_used_proxy: Optional[str] = None
        if proxies:
            self.set_proxies(proxies, enabled=enabled, fallback_direct=fallback_direct)

    @property
    def proxies(self) -> list[str]:
        with self._lock:
            return list(self._proxies)

    def set_proxies(
        self,
        raw_items: list[str],
        enabled: bool,
        fallback_direct: bool = True,
    ) -> None:
        cleaned: list[str] = []
        seen: set[str] = set()
        for raw in raw_items:
            norm = normalize_proxy(raw)
            if norm and norm not in seen:
                seen.add(norm)
                cleaned.append(norm)
        with self._lock:
            self._proxies = cleaned
            self._index = 0
            self.enabled = enabled
            self.fallback_direct = fallback_direct

    def iter_candidates(self) -> list[Optional[str]]:
        """按轮询顺序返回本次请求可用的代理候选列表，None 表示直连。"""
        with self._lock:
            if not self.enabled or not self._proxies:
                return [None]
            n = len(self._proxies)
            start = self._index % n
            self._index = (self._index + 1) % n
            ordered: list[Optional[str]] = [
                self._proxies[(start + i) % n] for i in range(n)
            ]
            if self.fallback_direct:
                ordered.append(None)
            return ordered

    def mark_used(self, proxy: Optional[str]) -> None:
        with self._lock:
            self.last_used_proxy = proxy

    def summary_text(self) -> str:
        with self._lock:
            if not self.enabled or not self._proxies:
                return "直连"
            return f"代理池 ({len(self._proxies)} IP 轮换)"

"""Client for the local NeteaseCloudMusicApi service (http://localhost:3000)."""
from __future__ import annotations

import difflib
import os
import random
import re
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional

import requests

API_BASE = os.environ.get("NETEASE_API_BASE", "http://localhost:3000")
COOKIE_FILE = Path(__file__).parent / "cookie.txt"
QR_PNG = Path(__file__).parent / "login_qr.png"

_PUNCT_RE = re.compile(r"[\s\-_·.,'\"()\[\]【】「」《》!?！？~]")


def _norm_text(text: str) -> str:
    text = text.lower().replace("（", "(").replace("）", ")").replace("，", ",").replace("－", "-")
    return _PUNCT_RE.sub("", text)


def _title_score(query: str, candidate: str) -> int:
    a, b = _norm_text(query), _norm_text(candidate)
    if not a or not b:
        return 0
    if a == b:
        return 100
    if a in b or b in a:
        return 80
    return int(difflib.SequenceMatcher(None, a, b).ratio() * 70)


def _artist_score(query_artist: str, candidate_artists: List[str]) -> int:
    if not query_artist:
        return 0
    tokens = [t.strip().lower() for t in re.split(r"[,，/&、]", query_artist) if t.strip()]
    names = [n.lower() for n in candidate_artists]
    best = 0
    for t in tokens:
        for n in names:
            if t == n:
                best = max(best, 30)
            elif t in n or n in t:
                best = max(best, 20)
    return best


class NeteaseClient:
    def __init__(self, base_url: str = API_BASE):
        self.base = base_url.rstrip("/")
        self.cookie = self._load_cookie()

    # ---------- cookie persistence ----------

    def _load_cookie(self) -> str:
        if COOKIE_FILE.exists():
            return COOKIE_FILE.read_text(encoding="utf-8").strip()
        return ""

    def _save_cookie(self, cookie: str) -> None:
        self.cookie = cookie
        COOKIE_FILE.write_text(cookie, encoding="utf-8")

    # ---------- low-level request ----------

    def _get(self, path: str, **params) -> Dict:
        params["timestamp"] = int(time.time() * 1000)
        if self.cookie:
            params["cookie"] = self.cookie
        for attempt in range(4):
            params["realIP"] = f"112.{random.randint(0, 63)}.{random.randint(1, 254)}.{random.randint(1, 254)}"
            try:
                resp = requests.get(self.base + path, params=params, timeout=20)
            except requests.RequestException as exc:
                if attempt == 3:
                    raise RuntimeError(
                        f"无法连接 NeteaseCloudMusicApi ({self.base}),请确认已启动该服务: {exc}"
                    ) from exc
                time.sleep(2 ** (attempt + 1))
                continue
            if resp.status_code in (405, 429) and attempt < 3:
                time.sleep(10 * (attempt + 1))
                continue
            resp.raise_for_status()
            data = resp.json()
            if isinstance(data, dict) and data.get("cookie"):
                self._save_cookie(data["cookie"])
            return data
        raise RuntimeError(f"请求失败: {path}")

    # ---------- auth ----------

    def get_profile(self) -> Optional[Dict]:
        data = self._get("/login/status")
        inner = data.get("data") or {}
        profile = inner.get("profile") if isinstance(inner, dict) else None
        if profile and profile.get("userId"):
            return profile
        return None

    def login_qr(self, timeout: int = 180) -> Dict:
        print("正在生成登录二维码...")
        key_resp = self._get("/login/qr/key")
        key = key_resp["data"]["unikey"]
        qr_resp = self._get("/login/qr/create", key=key, qrcode="true")
        qr_url = qr_resp["data"]["qrurl"]

        self._show_qr(qr_url)
        print("请用手机网易云音乐 App 扫码并确认登录(180 秒内有效)...")

        deadline = time.time() + timeout
        while time.time() < deadline:
            check = self._get("/login/qr/check", key=key)
            code = check.get("code")
            if code == 800:
                raise RuntimeError("二维码已过期,请重新运行")
            if code == 802:
                print("已扫码,请在手机上点击【确认登录】...")
                time.sleep(2)
                continue
            if code == 803:
                print("登录成功!")
                return self.get_profile() or {}
            time.sleep(2)
        raise TimeoutError("等待扫码超时,请重新运行")

    def _show_qr(self, qr_url: str) -> None:
        try:
            import qrcode

            img = qrcode.make(qr_url)
            with open(QR_PNG, "wb") as f:
                img.save(f)
            print(f"二维码图片已保存: {QR_PNG}")
            if sys.platform.startswith("win"):
                try:
                    os.startfile(str(QR_PNG))  # type: ignore[attr-defined]
                except OSError:
                    pass
        except ImportError:
            pass
        print(f"若二维码未弹出,请手动打开以下链接生成二维码: {qr_url}")

    def ensure_login(self) -> Dict:
        profile = self.get_profile()
        if profile:
            print(f"已登录: {profile.get('nickname', '')} (id={profile.get('userId')})")
            return profile
        profile = self.login_qr()
        print(f"已登录: {profile.get('nickname', '')} (id={profile.get('userId')})")
        return profile

    # ---------- playlist ops ----------

    def search_song(self, title: str, artist: str = "") -> Optional[Dict]:
        keywords = f"{title} {artist}".strip()
        songs = self._cloudsearch(keywords)
        if not songs and artist:
            songs = self._cloudsearch(title)

        best: Optional[Dict] = None
        best_score = 0
        for s in songs:
            d = self._song_dict(s)
            t_score = _title_score(title, d["name"])
            if t_score < 50:
                continue
            score = t_score + _artist_score(artist, d["artists"])
            if score > best_score:
                best, best_score = d, score
        return best

    def _cloudsearch(self, keywords: str) -> List[Dict]:
        data = self._get("/cloudsearch", keywords=keywords, type=1, limit=10)
        return (data.get("result") or {}).get("songs") or []

    @staticmethod
    def _song_dict(song: Dict) -> Dict:
        return {
            "id": song["id"],
            "name": song.get("name", ""),
            "artists": [a.get("name", "") for a in song.get("ar", [])],
        }

    def create_playlist(self, name: str) -> int:
        data = self._get("/playlist/create", name=name)
        playlist = data.get("playlist") or {}
        playlist_id = playlist.get("id") or data.get("id")
        if not playlist_id:
            raise RuntimeError(f"创建歌单失败: {data}")
        return int(playlist_id)

    def add_tracks(self, playlist_id: int, track_ids: List[int], batch_size: int = 100) -> None:
        for i in range(0, len(track_ids), batch_size):
            chunk = track_ids[i : i + batch_size]
            tracks = ",".join(str(t) for t in chunk)
            data = self._get("/playlist/tracks", op="add", pid=playlist_id, tracks=tracks)
            code = data.get("code", data.get("status"))
            if code not in (200, None):
                raise RuntimeError(f"添加歌曲失败: {data}")

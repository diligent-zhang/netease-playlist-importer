"""CLI: import a playlist document and create it in NetEase Cloud Music."""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import List

from netease_client import NeteaseClient
from parser import parse_playlist_file


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="从文档(Excel/Word/Markdown)创建网易云音乐歌单并自动添加歌曲"
    )
    p.add_argument("file", help="歌单文件路径 (.xlsx / .docx / .md / .txt)")
    p.add_argument("-n", "--name", help="新歌单名称(默认使用文件名)")
    p.add_argument("--dry-run", action="store_true", help="只搜索并打印匹配结果,不实际创建歌单")
    p.add_argument("--login", action="store_true", help="强制重新扫码登录")
    return p


def main(argv: List[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    path = Path(args.file)
    if not path.exists():
        print(f"文件不存在: {path}")
        return 1

    songs = parse_playlist_file(path)
    if not songs:
        print("文档中没有解析到任何歌曲,请检查格式")
        return 1
    print(f"从 {path.name} 解析到 {len(songs)} 首歌曲")

    playlist_name = args.name or path.stem

    client = NeteaseClient()
    if args.login:
        from netease_client import COOKIE_FILE

        COOKIE_FILE.unlink(missing_ok=True)
        client.cookie = ""
    client.ensure_login()

    matched: List[dict] = []
    unmatched: List[tuple] = []
    seen_ids = set()

    for i, (title, artist) in enumerate(songs, 1):
        label = f"{title} - {artist}" if artist else title
        if i > 1:
            time.sleep(2.5)
        result = client.search_song(title, artist)
        if result:
            status = "重复跳过" if result["id"] in seen_ids else "匹配"
            print(f"[{i}/{len(songs)}] {label}  =>  {result['name']} - {'/'.join(result['artists'])} ({status})")
            if result["id"] not in seen_ids:
                seen_ids.add(result["id"])
                matched.append(result)
        else:
            print(f"[{i}/{len(songs)}] {label}  =>  [未找到]")
            unmatched.append((title, artist))

    print(f"\n匹配成功 {len(matched)} 首,未找到 {len(unmatched)} 首")

    if args.dry_run:
        print("--dry-run 模式,未创建歌单")
        return 0

    if not matched:
        print("没有可添加的歌曲,已取消创建歌单")
        return 1

    playlist_id = client.create_playlist(playlist_name)
    print(f"已创建歌单「{playlist_name}」(id={playlist_id})")

    client.add_tracks(playlist_id, [s["id"] for s in matched])
    print(f"已添加 {len(matched)} 首歌曲")

    if unmatched:
        print("以下歌曲未找到,请手动处理:")
        for title, artist in unmatched:
            print(f"  - {title}{(' - ' + artist) if artist else ''}")

    print("\n完成!打开网易云音乐电脑端,若歌单未出现,请重启客户端或稍等同步。")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, TimeoutError) as exc:
        print(f"\n错误: {exc}")
        sys.exit(1)

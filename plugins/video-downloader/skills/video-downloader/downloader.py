#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Video Downloader
支持抖音、快手、小红书、Bilibili 视频下载。

用法:
    python downloader.py <share-link> [-o <output-dir>] [--cookies-from-browser chrome|edge|firefox]

示例:
    python downloader.py "https://v.douyin.com/xxxx/"
    python downloader.py "https://www.bilibili.com/video/BVxxxx" --cookies-from-browser chrome
    python downloader.py "https://v.kuaishou.com/xxxx" -o D:\\videos
"""

import argparse
import os
import re
import sys
import json
import tempfile
import subprocess
import shutil


USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/125.0.0.0 Safari/537.36"
)


# ============================================================
# 依赖检测
# ============================================================
def check_dependencies():
    missing = []
    if shutil.which("yt-dlp") is None:
        try:
            import yt_dlp  # noqa: F401
        except ImportError:
            missing.append("yt-dlp")
    try:
        import requests  # noqa: F401
    except ImportError:
        missing.append("requests")
    # curl_cffi 推荐用于抖音/小红书（Chrome TLS 指纹）
    curl_cffi_ok = False
    try:
        from curl_cffi import requests as crequests  # noqa: F401
        curl_cffi_ok = True
    except ImportError:
        pass
    # 检查ffmpeg
    ffmpeg_path = None
    if shutil.which("ffmpeg"):
        ffmpeg_path = shutil.which("ffmpeg")
    else:
        try:
            import imageio_ffmpeg
            ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
        except ImportError:
            pass
    if missing:
        print("缺少依赖: " + ", ".join(missing))
        print("请运行以下命令安装:")
        print("    pip install " + " ".join(missing))
        sys.exit(2)
    return curl_cffi_ok, ffmpeg_path


# ============================================================
# 平台识别
# ============================================================
def detect_platform(url: str) -> str:
    u = url.lower()
    if "douyin.com" in u or "iesdouyin.com" in u:
        return "douyin"
    if "kuaishou.com" in u or "gifshow.com" in u or "chenzhongtech.com" in u:
        return "kuaishou"
    if "xiaohongshu.com" in u or "xhslink.com" in u:
        return "xiaohongshu"
    if "bilibili.com" in u or "b23.tv" in u:
        return "bilibili"
    return "unknown"


PLATFORM_NAMES = {
    "douyin": "抖音",
    "kuaishou": "快手",
    "xiaohongshu": "小红书",
    "bilibili": "哔哩哔哩",
}


# ============================================================
# HTTP 工具 - 优先 curl_cffi（模拟 Chrome TLS 指纹），回退 requests
# ============================================================
class HttpClient:
    """统一 HTTP 客户端，优先使用 curl_cffi 模拟 Chrome。"""

    def __init__(self, impersonate="chrome"):
        self.curl_cffi_ok = False
        self.impersonate = impersonate
        try:
            from curl_cffi import requests as cr
            self._cr = cr
            self._session = cr.Session(impersonate=impersonate)
            self.curl_cffi_ok = True
        except ImportError:
            import requests as rq
            self._rq = rq
            self._session = rq.Session()
            self._session.headers["User-Agent"] = USER_AGENT

    def get(self, url, **kwargs):
        if self.curl_cffi_ok:
            return self._session.get(url, **kwargs)
        return self._session.get(url, **kwargs)

    @property
    def cookies(self):
        if self.curl_cffi_ok:
            return self._session.cookies
        return self._session.cookies

    def cookies_dict(self):
        d = {}
        for c in self.cookies:
            try:
                d[c.name] = c.value
            except AttributeError:
                pass
        return d


def download_stream(url: str, filepath: str, client: HttpClient = None, headers=None):
    """流式下载文件，带进度显示。"""
    import requests as rq
    if client and client.curl_cffi_ok:
        resp = client.get(url, stream=True, timeout=60, headers=headers)
    else:
        resp = rq.get(url, headers=headers or {"User-Agent": USER_AGENT}, stream=True, timeout=60)
    resp.raise_for_status()
    total = int(resp.headers.get("Content-Length", 0))
    downloaded = 0
    with open(filepath, "wb") as f:
        for chunk in resp.iter_content(chunk_size=8192):
            if chunk:
                f.write(chunk)
                downloaded += len(chunk)
                if total:
                    pct = downloaded * 100 // total
                    sys.stdout.write(f"\r下载中: {pct}% ({downloaded}/{total})")
                    sys.stdout.flush()
    sys.stdout.write("\n")


# ============================================================
# 自定义下载（curl_cffi 模拟浏览器，处理反爬）
# ============================================================
def resolve_short_url(client: HttpClient, url: str) -> str:
    """跟随短链接重定向，返回最终 URL。"""
    try:
        resp = client.get(url, allow_redirects=True, timeout=20)
        return resp.url
    except Exception:
        return url


def download_douyin_direct(url: str, output_dir: str, curl_cffi_ok: bool) -> str:
    """用 curl_cffi 模拟 Chrome 直接下载抖音视频。"""
    client = HttpClient(impersonate="chrome")
    if not client.curl_cffi_ok:
        print("警告: 未安装 curl_cffi，抖音可能无法解析。建议 pip install curl_cffi")

    # 1. 跟随短链接重定向
    print("正在跟随重定向...")
    final_url = resolve_short_url(client, url)
    print(f"最终 URL: {final_url}")
    cookies = client.cookies_dict()
    print(f"获取到 cookie: {', '.join(cookies.keys())}")

    # 2. 提取视频 ID
    match = re.search(r"/video/(\d+)", final_url)
    if not match:
        match = re.search(r"/note/(\d+)", final_url)
    if not match:
        raise RuntimeError("无法从抖音链接中提取视频 ID")
    aweme_id = match.group(1)
    print(f"视频 ID: {aweme_id}")

    # 3. 请求视频详情页（用 curl_cffi 模拟 Chrome）
    headers_extra = {
        "Referer": "https://www.douyin.com/",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9",
    }
    page_resp = client.get(final_url, headers=headers_extra, timeout=30)
    html = page_resp.text

    # 4. 从页面中提取 RENDER_DATA / _ROUTER_DATA
    play_url = None
    desc = aweme_id

    # 尝试 _ROUTER_DATA
    state_match = re.search(r"_ROUTER_DATA\s*=\s*(\{.*?\})\s*</script>", html, re.DOTALL)
    if state_match:
        try:
            router = json.loads(state_match.group(1))
            loader = router.get("loaderData", {})
            for key, val in loader.items():
                if "video" in key.lower() or "note" in key.lower():
                    video_info = val.get("videoInfoRes", {}) or val.get("videoInfo", {})
                    item_list = video_info.get("item_list", [])
                    if item_list:
                        item = item_list[0]
                        video = item.get("video", {})
                        play_addr = video.get("play_addr") or video.get("download_addr") or {}
                        url_list = play_addr.get("url_list") or []
                        if url_list:
                            play_url = url_list[0].replace("playwm", "play")
                        desc = item.get("desc", "") or aweme_id
                        break
        except (json.JSONDecodeError, Exception) as e:
            print(f"解析 _ROUTER_DATA 失败: {e}")

    # 尝试 RENDER_DATA
    if not play_url:
        render_match = re.search(r"RENDER_DATA[\"']?\s*[:=]\s*[\"']([^\"']+)[\"']", html)
        if render_match:
            try:
                from urllib.parse import unquote
                decoded = unquote(render_match.group(1))
                data = json.loads(decoded)
                # 递归搜索视频地址
                def find_video_url(obj, depth=0):
                    if depth > 10:
                        return None, None
                    if isinstance(obj, dict):
                        if "playAddr" in obj or "play_addr" in obj:
                            pa = obj.get("playAddr") or obj.get("play_addr") or {}
                            ul = pa.get("url_list", pa.get("urls", []))
                            if ul:
                                return ul[0].replace("playwm", "play"), obj.get("desc")
                        for v in obj.values():
                            r = find_video_url(v, depth+1)
                            if r and r[0]:
                                return r
                    elif isinstance(obj, list):
                        for item in obj:
                            r = find_video_url(item, depth+1)
                            if r and r[0]:
                                return r
                    return None, None
                pu, d = find_video_url(data)
                if pu:
                    play_url = pu
                    if d:
                        desc = d
            except Exception as e:
                print(f"解析 RENDER_DATA 失败: {e}")

    # 尝试从 __NEXT_DATA__ 提取
    if not play_url:
        next_match = re.search(r'<script id="__NEXT_DATA__"[^>]*>(\{.*?\})</script>', html, re.DOTALL)
        if next_match:
            try:
                next_data = json.loads(next_match.group(1))
                props = next_data.get("props", {}).get("pageProps", {})
                for key in ["itemInfo", "videoInfo", "aweme"]:
                    item = props.get(key, {})
                    if item:
                        video = item.get("video", {}) or item.get("item", {}).get("video", {})
                        pa = video.get("playAddr", {}) or video.get("play_addr", {})
                        ul = pa.get("url_list", [])
                        if ul:
                            play_url = ul[0].replace("playwm", "play")
                            desc = item.get("desc", "") or aweme_id
                            break
            except Exception as e:
                print(f"解析 __NEXT_DATA__ 失败: {e}")

    # 尝试直接在 HTML 中找 video src
    if not play_url:
        src_match = re.search(r'<video[^>]+src=["\']([^"\']+)["\']', html)
        if src_match:
            play_url = src_match.group(1)

    if not play_url:
        # 调试：保存 HTML 片段
        print(f"HTML 长度: {len(html)}, 前 500 字符: {html[:500]}")
        raise RuntimeError(
            "抖音解析失败: 未能从页面提取视频地址。\n"
            "可能原因: 1) 链接无效 2) 需要登录cookie 3) 抖音反爬升级。\n"
            "尝试在浏览器中打开抖音并登录后，用 --cookies-from-browser chrome"
        )

    # 5. 下载
    filename = safe_filename(desc)[:80] + ".mp4"
    filepath = os.path.join(output_dir, filename)
    print(f"开始下载: {filename}")
    download_headers = {
        "Referer": "https://www.douyin.com/",
        "User-Agent": USER_AGENT,
    }
    download_stream(play_url, filepath, client=client, headers=download_headers)
    return filepath


def download_xiaohongshu_direct(url: str, output_dir: str) -> str:
    """用 curl_cffi 下载小红书视频。"""
    client = HttpClient(impersonate="chrome")

    print("正在跟随重定向...")
    final_url = resolve_short_url(client, url)
    print(f"最终 URL: {final_url}")

    headers_extra = {
        "Referer": "https://www.xiaohongshu.com/",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
    page_resp = client.get(final_url, headers=headers_extra, timeout=30)
    html = page_resp.text

    video_url = None
    title = "xhs_video"

    match = re.search(r"/explore/([A-Za-z0-9]+)", final_url)
    if not match:
        match = re.search(r"/discovery/item/([A-Za-z0-9]+)", final_url)
    note_id = match.group(1) if match else None

    # 提取 __INITIAL_STATE__
    state_match = re.search(r"window\.__INITIAL_STATE__\s*=\s*(\{.*?\})\s*</script>", html, re.DOTALL)
    if state_match and note_id:
        try:
            state = json.loads(state_match.group(1))
            note_data = (
                state.get("note", {})
                .get("noteDetailMap", {})
                .get(note_id, {})
                .get("note", {})
            )
            video = note_data.get("video", {})
            media = video.get("media", {})
            stream = media.get("stream", {})
            for fmt_key in ["h264", "h265", "h266", "av1"]:
                fmt = stream.get(fmt_key) or {}
                streams = fmt.get("streams") or []
                if streams:
                    video_url = streams[0].get("master_url") or streams[0].get("backup_urls", [None])[0]
                    if video_url:
                        break
            title = note_data.get("title", "") or note_id
        except Exception as e:
            print(f"解析 __INITIAL_STATE__ 失败: {e}")

    if not video_url:
        raise RuntimeError("小红书解析失败: 未获取到视频地址，可能需要登录cookie")

    filename = safe_filename(title)[:80] + ".mp4"
    filepath = os.path.join(output_dir, filename)
    print(f"开始下载: {filename}")
    download_stream(video_url, filepath, client=client, headers={"Referer": "https://www.xiaohongshu.com/"})
    return filepath


def download_kuaishou_direct(url: str, output_dir: str) -> str:
    """用 curl_cffi 下载快手视频。"""
    client = HttpClient(impersonate="chrome")

    print("正在跟随重定向...")
    final_url = resolve_short_url(client, url)
    print(f"最终 URL: {final_url}")

    match = re.search(r"/short-video/([A-Za-z0-9_-]+)", final_url)
    if not match:
        match = re.search(r"photoId=([A-Za-z0-9_-]+)", final_url)
    if not match:
        match = re.search(r"/fw/photo/([A-Za-z0-9_-]+)", final_url)
    if not match:
        raise RuntimeError("无法从快手链接中提取 photoId")
    photo_id = match.group(1)
    print(f"photoId: {photo_id}")

    graphql_url = "https://www.kuaishou.com/graphql"
    payload = {
        "operationName": "visionVideoDetail",
        "query": (
            "query visionVideoDetail($photoId: String) {\n"
            "  visionVideoDetail(photoId: $photoId, page: \"detail\") {\n"
            "    photo {\n"
            "      id\n"
            "      caption\n"
            "      photoUrl\n"
            "      photoH265Url\n"
            "    }\n"
            "  }\n"
            "}"
        ),
        "variables": {"photoId": photo_id},
    }
    api_resp = client.post(
        graphql_url,
        json=payload,
        headers={
            "Content-Type": "application/json",
            "Referer": f"https://www.kuaishou.com/short-video/{photo_id}",
        },
        timeout=30,
    )
    data = api_resp.json()
    photo = data.get("data", {}).get("visionVideoDetail", {}).get("photo", {})
    play_url = photo.get("photoUrl") or photo.get("photoH265Url")
    if not play_url:
        raise RuntimeError("快手解析失败: 未获取到视频地址")

    caption = photo.get("caption", "") or photo_id
    filename = safe_filename(caption)[:80] + ".mp4"
    filepath = os.path.join(output_dir, filename)
    print(f"开始下载: {filename}")
    download_stream(play_url, filepath, client=client, headers={"Referer": "https://www.kuaishou.com/"})
    return filepath


def download_bilibili_direct(url: str, output_dir: str, ffmpeg_path: str = None) -> str:
    """用 curl_cffi 下载B站视频（绕过412反爬）。"""
    from urllib.parse import urlparse, parse_qs
    import subprocess
    
    client = HttpClient(impersonate="chrome")

    print("正在跟随重定向...")
    try:
        resp = client.get(url, allow_redirects=True, timeout=30)
        final_url = resp.url
    except Exception:
        final_url = url
    print(f"最终 URL: {final_url}")

    bv_match = re.search(r"BV([A-Za-z0-9]+)", final_url)
    if not bv_match:
        raise RuntimeError("无法提取BV号")
    bvid = "BV" + bv_match.group(1)
    print(f"BV号: {bvid}")

    parsed = urlparse(final_url)
    qs = parse_qs(parsed.query)
    p = int(qs.get("p", [1])[0])

    print("正在获取视频信息...")
    api_url = f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}"
    resp = client.get(api_url, headers={
        "Referer": "https://www.bilibili.com",
    }, timeout=30)
    data = resp.json()

    if data.get("code") != 0:
        raise RuntimeError(f"B站API错误: {data.get('message')}")

    video_data = data["data"]
    title = safe_filename(video_data["title"])[:80]
    cid = video_data["pages"][p-1]["cid"]
    print(f"标题: {title}")

    print("正在获取播放地址...")
    play_url = f"https://api.bilibili.com/x/player/playurl?bvid={bvid}&cid={cid}&qn=80&fnval=16&fourk=1"
    resp = client.get(play_url, headers={
        "Referer": f"https://www.bilibili.com/video/{bvid}",
    }, timeout=30)
    play_data = resp.json()

    if play_data.get("code") != 0:
        raise RuntimeError(f"播放地址获取失败: {play_data.get('message')}")

    dash = play_data["data"].get("dash")
    if not dash:
        raise RuntimeError("不支持DASH格式")

    video_url = None
    audio_url = None
    for v in dash.get("video", []):
        if v.get("codecid") == 7:
            video_url = v["baseUrl"]
            break
    if not video_url and dash.get("video"):
        video_url = dash["video"][0]["baseUrl"]
    if dash.get("audio"):
        audio_url = dash["audio"][0]["baseUrl"]

    video_path = os.path.join(output_dir, f"{title}_video_temp.mp4")
    audio_path = os.path.join(output_dir, f"{title}_audio_temp.m4a")
    output_path = os.path.join(output_dir, f"{title}.mp4")

    print("正在下载视频流...")
    resp = client.get(video_url, stream=True, headers={
        "Referer": "https://www.bilibili.com",
    }, timeout=300)
    total = int(resp.headers.get("Content-Length", 0))
    downloaded = 0
    with open(video_path, "wb") as f:
        for chunk in resp.iter_content(chunk_size=8192):
            if chunk:
                f.write(chunk)
                downloaded += len(chunk)
                if total:
                    pct = downloaded * 100 // total
                    sys.stdout.write(f"\r视频: {pct}% ({downloaded//1024//1024}MB/{total//1024//1024}MB)")
                    sys.stdout.flush()
    sys.stdout.write("\n")

    if audio_url:
        print("正在下载音频流...")
        resp = client.get(audio_url, stream=True, headers={
            "Referer": "https://www.bilibili.com",
        }, timeout=300)
        total = int(resp.headers.get("Content-Length", 0))
        downloaded = 0
        with open(audio_path, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total:
                        pct = downloaded * 100 // total
                        sys.stdout.write(f"\r音频: {pct}% ({downloaded//1024//1024}MB/{total//1024//1024}MB)")
                        sys.stdout.flush()
        sys.stdout.write("\n")

    if ffmpeg_path and audio_url and os.path.exists(video_path) and os.path.exists(audio_path):
        merge_av(video_path, audio_path, output_path, ffmpeg_path)
    else:
        if os.path.exists(video_path):
            import shutil
            shutil.move(video_path, output_path)
            if os.path.exists(audio_path):
                print(f"提示: 音频已保存到 {audio_path}，安装FFmpeg后可合并")

    return output_path


def safe_filename(name: str) -> str:
    name = re.sub(r'[\\/:*?"<>|\r\n\t]', "_", name)
    return name.strip().strip(".") or "video"


def merge_av(video_path: str, audio_path: str, output_path: str, ffmpeg_path: str) -> bool:
    """使用ffmpeg合并音视频。"""
    if not ffmpeg_path:
        print("警告: 未找到FFmpeg，无法合并音视频")
        return False
    try:
        print("正在合并音视频...")
        cmd = [
            ffmpeg_path,
            "-i", video_path,
            "-i", audio_path,
            "-c:v", "copy",
            "-c:a", "aac",
            "-y",
            output_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            os.remove(video_path)
            os.remove(audio_path)
            print("音视频合并完成")
            return True
        else:
            print(f"合并失败: {result.stderr[:200]}")
            return False
    except Exception as e:
        print(f"合并出错: {e}")
        return False


# ============================================================
# yt-dlp 下载（Bilibili 使用，以及其他平台回退）
# ============================================================
def download_with_ytdlp(url: str, output_dir: str, cookies_browser: str = None, ffmpeg_path: str = None) -> str:
    yt_dlp_bin = shutil.which("yt-dlp")
    cmd = [yt_dlp_bin] if yt_dlp_bin else [sys.executable, "-m", "yt_dlp"]

    cmd += [
        "-f", "bestvideo+bestaudio/best",
        "--merge-output-format", "mp4",
        "--no-warnings",
        "--no-check-certificates",
        "--user-agent", USER_AGENT,
        "-o", os.path.join(output_dir, "%(title)s.%(ext)s"),
    ]

    if ffmpeg_path:
        cmd += ["--ffmpeg-location", os.path.dirname(ffmpeg_path)]

    if cookies_browser:
        cmd += ["--cookies-from-browser", cookies_browser]
        print(f"从浏览器 {cookies_browser} 读取 cookie")

    cmd.append(url)
    print(f"使用 yt-dlp 下载: {url}")
    result = subprocess.run(cmd)
    if result.returncode != 0:
        raise RuntimeError(f"yt-dlp 下载失败（退出码 {result.returncode}）")
    print("下载完成")
    return output_dir


# ============================================================
# Cookie 文件（给 yt-dlp 用）
# ============================================================
def cookies_to_netscape(cookies: dict, filepath: str, domain: str):
    with open(filepath, "w", encoding="utf-8") as f:
        f.write("# Netscape HTTP Cookie File\n")
        for name, value in cookies.items():
            secure = "TRUE" if name.lower() in (
                "ttwid", "mstoken", "passport_csrf_token",
                "web_session", "sessdata", "bili_jct",
            ) else "FALSE"
            f.write(f".{domain}\tTRUE\t/\t{secure}\t0\t{name}\t{value}\n")


# ============================================================
# 主入口
# ============================================================
def extract_url(text: str) -> str:
    match = re.search(r"https?://[^\s，。、<>\"']+", text)
    return match.group(0) if match else text.strip()


def main():
    parser = argparse.ArgumentParser(
        description="下载抖音/快手/小红书/Bilibili 视频（自动获取 cookie）"
    )
    parser.add_argument("url", help="平台分享链接（可包含分享文字）")
    parser.add_argument(
        "-o", "--output",
        default="./downloads",
        help="输出目录，默认 ./downloads",
    )
    parser.add_argument(
        "--cookies-from-browser",
        choices=["chrome", "edge", "firefox", "brave", "opera", "safari", "vivaldi"],
        help="从指定浏览器读取 cookie（需要浏览器已关闭且已登录）",
    )
    parser.add_argument(
        "--engine",
        choices=["auto", "direct", "ytdlp"],
        default="auto",
        help="下载引擎: auto(默认)/direct(curl_cffi)/ytdlp",
    )
    args = parser.parse_args()

    curl_cffi_ok, ffmpeg_path = check_dependencies()
    if ffmpeg_path:
        print(f"FFmpeg: {ffmpeg_path}")
    else:
        print("提示: 安装 imageio-ffmpeg 或系统FFmpeg可自动合并DASH音视频")

    url = extract_url(args.url)
    output_dir = os.path.abspath(args.output)
    os.makedirs(output_dir, exist_ok=True)
    print(f"输出目录: {output_dir}")

    platform = detect_platform(url)
    if platform == "unknown":
        print(f"警告: 未识别为常见平台，将使用 yt-dlp 尝试下载: {url}")
        platform = "ytdlp"
    else:
        print(f"识别平台: {PLATFORM_NAMES.get(platform, platform)}")

    try:
        if args.engine == "ytdlp" or platform == "ytdlp":
            download_with_ytdlp(url, output_dir, cookies_browser=args.cookies_from_browser, ffmpeg_path=ffmpeg_path)
        elif args.engine == "direct":
            if platform == "douyin":
                download_douyin_direct(url, output_dir, curl_cffi_ok)
            elif platform == "kuaishou":
                download_kuaishou_direct(url, output_dir)
            elif platform == "xiaohongshu":
                download_xiaohongshu_direct(url, output_dir)
            elif platform == "bilibili":
                download_bilibili_direct(url, output_dir, ffmpeg_path=ffmpeg_path)
        else:
            # auto: 先尝试 direct（curl_cffi），失败回退 ytdlp
            try:
                if platform == "douyin":
                    download_douyin_direct(url, output_dir, curl_cffi_ok)
                elif platform == "kuaishou":
                    download_kuaishou_direct(url, output_dir)
                elif platform == "xiaohongshu":
                    download_xiaohongshu_direct(url, output_dir)
                elif platform == "bilibili":
                    download_bilibili_direct(url, output_dir, ffmpeg_path=ffmpeg_path)
            except Exception as e:
                print(f"直接下载失败: {e}")
                print("回退到 yt-dlp...")
                download_with_ytdlp(url, output_dir, cookies_browser=args.cookies_from_browser, ffmpeg_path=ffmpeg_path)

        print(f"文件已保存到: {output_dir}")
    except Exception as e:
        print(f"下载失败: {e}")
        if not args.cookies_from_browser:
            print("\n提示: 如果视频需要登录或遇到反爬，请关闭浏览器后加 --cookies-from-browser chrome")
        sys.exit(1)


if __name__ == "__main__":
    main()

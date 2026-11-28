"""从网址取图：直链图片，或网页里的 og:image。只接受 http(s)，限制大小，且必须能被 PIL 解码。"""
import html
import ipaddress
import re
import socket
from urllib.parse import urljoin, urlparse

import httpx

MAX_BYTES = 40 * 1024 * 1024


class FetchError(RuntimeError):
    pass


def _check_host(url):
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise FetchError("只支持 http/https 网址")
    try:
        for info in socket.getaddrinfo(p.hostname, None):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local:
                raise FetchError("不允许访问内网/本机地址，本地图片请直接上传或用文件夹导入")
    except socket.gaierror:
        raise FetchError("域名解析失败")


def _get(client, url):
    _check_host(url)
    with client.stream("GET", url) as r:
        if r.status_code != 200:
            raise FetchError(f"下载失败：HTTP {r.status_code}")
        ctype = r.headers.get("content-type", "")
        buf = bytearray()
        for chunk in r.iter_bytes():
            buf += chunk
            if len(buf) > MAX_BYTES:
                raise FetchError("文件超过 40MB")
        return bytes(buf), ctype, str(r.url)


TOOL_UA = "AestheticJudge/1.0 (local desktop image critique tool) httpx"


def fetch_image(url: str) -> tuple[bytes, str]:
    try:
        return _fetch(url, TOOL_UA)
    except FetchError as e:
        if "HTTP 403" in str(e) or "HTTP 401" in str(e):
            raise FetchError(str(e) + "：该网站拒绝程序下载。请在浏览器里把图片另存到本地，或直接拖进来/复制粘贴")
        raise


def _fetch(url: str, ua: str) -> tuple[bytes, str]:
    with httpx.Client(follow_redirects=True, timeout=30, headers={"User-Agent": ua}) as client:
        data, ctype, final = _get(client, url)
        if "html" in ctype or data[:200].lstrip().lower().startswith((b"<!doctype", b"<html")):
            text = data.decode("utf-8", "ignore")
            m = (re.search(r'<meta[^>]+property=["\']og:image(?::url)?["\'][^>]+content=["\']([^"\']+)', text, re.I)
                 or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image', text, re.I)
                 or re.search(r'<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)', text, re.I))
            if not m:
                raise FetchError("这是网页而不是图片，且页面里没找到主图（og:image）。请右键图片“复制图片地址”再粘贴")
            img_url = urljoin(final, html.unescape(m.group(1)))
            data, ctype, final = _get(client, img_url)
        return data, final

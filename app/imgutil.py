"""图像读取、缩放、分块和客观指标测量。"""
import hashlib
import io

import numpy as np
from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = 250_000_000


def open_image(data: bytes) -> Image.Image:
    im = Image.open(io.BytesIO(data))
    im.load()
    im = ImageOps.exif_transpose(im)
    if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, (128, 128, 128))  # 中性灰垫底，避免白底误导明暗判断
        bg.paste(im, mask=im.split()[-1])
        return bg
    return im.convert("RGB")


def sha1(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


def fit(im: Image.Image, max_side: int) -> Image.Image:
    w, h = im.size
    s = max(w, h)
    if s <= max_side:
        return im
    r = max_side / s
    return im.resize((max(1, round(w * r)), max(1, round(h * r))), Image.LANCZOS)


def to_jpeg(im: Image.Image, max_side: int = 2048, quality: int = 92) -> bytes:
    buf = io.BytesIO()
    fit(im, max_side).save(buf, "JPEG", quality=quality)
    return buf.getvalue()


REGION_NAMES = {
    (0, 0): "左上", (1, 0): "右上", (0, 1): "左下", (1, 1): "右下",
}


def tiles(im: Image.Image, overlap: float = 0.12):
    """2x2 带重叠分块，用于局部放大检查。"""
    w, h = im.size
    tw, th = w / 2, h / 2
    ox, oy = tw * overlap, th * overlap
    out = []
    for gy in range(2):
        for gx in range(2):
            l = max(0, gx * tw - ox)
            t = max(0, gy * th - oy)
            r = min(w, (gx + 1) * tw + ox)
            b = min(h, (gy + 1) * th + oy)
            out.append((REGION_NAMES[(gx, gy)], im.crop((int(l), int(t), int(r), int(b)))))
    return out


def stats(im: Image.Image) -> dict:
    """机器测量的客观指标，作为裁判的参考锚点（不是美学结论）。"""
    w, h = im.size
    small = fit(im, 1024)
    a = np.asarray(small, dtype=np.float32) / 255.0
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    Y = 0.2126 * R + 0.7152 * G + 0.0722 * B
    hsv = np.asarray(small.convert("HSV"), dtype=np.float32) / 255.0
    rg = (R - G) * 255
    yb = (0.5 * (R + G) - B) * 255
    colorfulness = float(np.sqrt(rg.std() ** 2 + yb.std() ** 2) + 0.3 * np.sqrt(rg.mean() ** 2 + yb.mean() ** 2))
    g = Y * 255
    lap = (-4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:])
    hist, _ = np.histogram(Y, bins=32, range=(0, 1))
    hist = hist / hist.sum()
    return {
        "width": w,
        "height": h,
        "megapixels": round(w * h / 1e6, 2),
        "aspect": round(w / h, 3),
        "brightness_mean": round(float(Y.mean()), 3),
        "contrast_std": round(float(Y.std()), 3),
        "highlight_clip_pct": round(float((Y > 0.98).mean() * 100), 2),
        "shadow_clip_pct": round(float((Y < 0.02).mean() * 100), 2),
        "saturation_mean": round(float(hsv[..., 1].mean()), 3),
        "colorfulness": round(colorfulness, 1),
        "warm_cool_bias": round(float((R - B).mean()), 3),
        "sharpness_laplacian_var": round(float(lap.var()), 1),
        "tonal_range_used_pct": round(float((hist > 0.002).mean() * 100), 1),
    }


def stats_text(s: dict) -> str:
    def note(cond, txt):
        return f"（{txt}）" if cond else ""
    return "\n".join([
        f"- 分辨率：{s['width']}x{s['height']}（{s['megapixels']} MP，宽高比 {s['aspect']}）"
        + note(s["megapixels"] < 0.5, "分辨率偏低，细节判断受限"),
        f"- 平均亮度：{s['brightness_mean']}（0~1）"
        + note(s["brightness_mean"] < 0.22, "整体偏暗") + note(s["brightness_mean"] > 0.78, "整体偏亮"),
        f"- 明暗对比（亮度标准差）：{s['contrast_std']}"
        + note(s["contrast_std"] < 0.12, "对比偏弱，可能发灰") + note(s["contrast_std"] > 0.32, "对比很强"),
        f"- 高光溢出像素：{s['highlight_clip_pct']}%" + note(s["highlight_clip_pct"] > 3, "超过3%，可能有过曝"),
        f"- 暗部死黑像素：{s['shadow_clip_pct']}%" + note(s["shadow_clip_pct"] > 5, "超过5%，可能有暗部细节丢失"),
        f"- 色调范围利用率：{s['tonal_range_used_pct']}%" + note(s["tonal_range_used_pct"] < 60, "影调范围窄"),
        f"- 平均饱和度：{s['saturation_mean']}" + note(s["saturation_mean"] > 0.6, "饱和度很高，注意是否刺眼"),
        f"- 色彩丰富度（Hasler）：{s['colorfulness']}",
        f"- 冷暖倾向（R-B 均值）：{s['warm_cool_bias']}（正=偏暖，负=偏冷）",
        f"- 清晰度（拉普拉斯方差）：{s['sharpness_laplacian_var']}"
        + note(s["sharpness_laplacian_var"] < 60, "整体偏软/可能失焦或过度平滑"),
    ])

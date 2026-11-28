"""配置读写。config.json 放在项目根目录，API Key 也存这里（仅本机）。
环境变量 DEEPSEEK_API_KEY 优先于 config.json。"""
import json
import os
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
MODELS_DIR = ROOT / "models"
IMAGES_DIR = DATA_DIR / "images"
CONFIG_PATH = ROOT / "config.json"

for d in (DATA_DIR, MODELS_DIR, IMAGES_DIR):
    d.mkdir(parents=True, exist_ok=True)

DEFAULTS = {
    "engine": "local",                       # local | deepseek
    "ollama_url": "http://127.0.0.1:11434",
    "ollama_model": "qwen3.8:27b",           # 本机已有、支持看图；显存不够可换 qwen2.5vl:7b
    "deepseek_base_url": "https://api.deepseek.com",
    "deepseek_model": "deepseek-flash",
    "deepseek_api_key": "",
    "temperature": 0.3,
    "taste_notes": "",                       # 用户手写的审美偏好说明
    "port": 7860,
}

_lock = threading.Lock()


def load() -> dict:
    cfg = dict(DEFAULTS)
    if CONFIG_PATH.exists():
        try:
            cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
        except Exception:
            pass
    return cfg


def save(updates: dict) -> dict:
    with _lock:
        cfg = load()
        for k, v in updates.items():
            if k in DEFAULTS:
                cfg[k] = v
        CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        return cfg


def deepseek_key(cfg: dict) -> str:
    return os.environ.get("DEEPSEEK_API_KEY") or cfg.get("deepseek_api_key", "")


def public_view(cfg: dict) -> dict:
    """返回给前端的配置，不回传 Key 明文。"""
    out = {k: v for k, v in cfg.items() if k != "deepseek_api_key"}
    out["deepseek_key_set"] = bool(deepseek_key(cfg))
    return out

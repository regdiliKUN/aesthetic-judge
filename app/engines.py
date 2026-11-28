"""两种分析引擎：本地 Ollama 视觉模型 / DeepSeek API。统一接口：chat_json()。"""
import base64
import json
import re

import httpx

from . import config


class EngineError(RuntimeError):
    pass


def parse_json(text: str) -> dict:
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.S)
    try:
        return json.loads(t)
    except Exception:
        pass
    s, e = t.find("{"), t.rfind("}")
    if s >= 0 and e > s:
        try:
            return json.loads(t[s:e + 1])
        except Exception:
            pass
    raise EngineError("模型输出不是合法 JSON：" + t[:300])


class OllamaEngine:
    name = "local"
    parallel = 1

    def __init__(self, cfg):
        self.url = cfg["ollama_url"].rstrip("/")
        self.model = cfg["ollama_model"]
        self.temp = float(cfg["temperature"])
        self.max_side = 1344

    def status(self) -> dict:
        try:
            r = httpx.get(self.url + "/api/tags", timeout=5)
            names = [m["name"] for m in r.json().get("models", [])]
            ok = self.model in names or (self.model + ":latest") in names
            return {"ok": ok, "detail": "已就绪" if ok else f"Ollama 中没有模型 {self.model}，请先 ollama pull {self.model}"}
        except Exception as e:
            return {"ok": False, "detail": f"无法连接 Ollama（{e.__class__.__name__}），请确认 Ollama 已启动"}

    def chat_json(self, system: str, user: str, images: list, schema: dict | None = None) -> dict:
        body = {
            "model": self.model,
            "stream": False,
            "format": schema or "json",
            "keep_alive": "15m",
            "think": False,  # 思考型模型关掉思考链，直接出 JSON
            "options": {"temperature": self.temp, "num_ctx": 16384},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user,
                 "images": [base64.b64encode(b).decode() for b in images]},
            ],
        }
        last = None
        for _ in range(3):
            try:
                r = httpx.post(self.url + "/api/chat", json=body, timeout=600)
            except httpx.HTTPError as e:
                raise EngineError(f"Ollama 请求失败：{e}")
            if r.status_code == 400 and "think" in r.text and "think" in body:
                body.pop("think")  # 非思考型模型不认这个参数
                continue
            if r.status_code != 200:
                raise EngineError(f"Ollama 返回 {r.status_code}: {r.text[:300]}")
            try:
                return parse_json(r.json()["message"]["content"])
            except EngineError as e:
                last = e
        raise last


class DeepSeekEngine:
    name = "deepseek"
    parallel = 4

    def __init__(self, cfg):
        self.base = cfg["deepseek_base_url"].rstrip("/")
        self.model = cfg["deepseek_model"]
        self.key = config.deepseek_key(cfg)
        self.temp = float(cfg["temperature"])
        self.max_side = 2048
        self.max_tokens = int(cfg.get("deepseek_max_tokens", 32768))
        self._json_mode = True

    def status(self) -> dict:
        if not self.key:
            return {"ok": False, "detail": "未设置 DeepSeek API Key"}
        return {"ok": True, "detail": f"Key 已设置，模型 {self.model}"}

    def chat_json(self, system: str, user: str, images: list, schema: dict | None = None) -> dict:
        if not self.key:
            raise EngineError("未设置 DeepSeek API Key（设置页填写，或设环境变量 DEEPSEEK_API_KEY）")
        content = [{"type": "text", "text": user}]
        for b in images:
            content.append({"type": "image_url", "image_url": {
                "url": "data:image/jpeg;base64," + base64.b64encode(b).decode(), "detail": "high"}})
        body = {
            "model": self.model,
            "temperature": self.temp,
            # 思考型模型的思考过程也占输出额度：给足空间，否则可能想完了却没写答案
            "max_tokens": self.max_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}],
        }
        headers = {"Authorization": f"Bearer {self.key}"}
        last = None
        for attempt in range(4):
            if self._json_mode:
                body["response_format"] = {"type": "json_object"}
            else:
                body.pop("response_format", None)
            try:
                r = httpx.post(self.base + "/chat/completions", json=body, headers=headers, timeout=600)
            except httpx.HTTPError as e:
                raise EngineError(f"DeepSeek 请求失败：{e}")
            if r.status_code == 400 and self._json_mode and "response_format" in r.text:
                self._json_mode = False  # 该模型不支持 JSON 模式，改为纯文本解析
                continue
            if r.status_code == 400 and "max_tokens" in r.text and body["max_tokens"] > 8192:
                body["max_tokens"] = 8192  # 该接口不接受这么大的额度
                continue
            if r.status_code == 401:
                raise EngineError("DeepSeek API Key 无效（401）")
            if r.status_code != 200:
                raise EngineError(f"DeepSeek 返回 {r.status_code}: {r.text[:300]}")
            choice = r.json()["choices"][0]
            text = choice["message"].get("content") or ""
            if not text.strip() and choice.get("finish_reason") == "length" and "thinking" not in body:
                # 思考把额度用光、没写出答案：关掉思考直接作答
                body["thinking"] = {"type": "disabled"}
                last = EngineError("模型思考过长，输出被截断")
                continue
            try:
                return parse_json(text)
            except EngineError as e:
                last = e
        raise last or EngineError("DeepSeek 调用失败")


def get_engine(cfg: dict, override: str | None = None):
    name = override or cfg.get("engine", "local")
    return DeepSeekEngine(cfg) if name == "deepseek" else OllamaEngine(cfg)

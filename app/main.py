"""本地网页服务：python -m app.main 然后打开 http://127.0.0.1:7860"""
import json
import os
import random
import threading
import webbrowser

import numpy as np
import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from . import config, judge, store
from .config import ROOT
from .engines import EngineError, get_engine
from .fetch import FetchError, fetch_image
from .scorer import scorer

app = FastAPI(title="审美裁判")
STATIC = ROOT / "static"


def ndjson(gen):
    def run():
        try:
            for ev in gen:
                yield json.dumps(ev, ensure_ascii=False) + "\n"
        except (EngineError, FetchError, ValueError, OSError) as e:
            yield json.dumps({"type": "error", "msg": str(e)}, ensure_ascii=False) + "\n"
        except Exception as e:
            yield json.dumps({"type": "error", "msg": f"{e.__class__.__name__}: {e}"}, ensure_ascii=False) + "\n"
    return StreamingResponse(run(), media_type="application/x-ndjson")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/favicon.ico")
def favicon():
    return FileResponse(STATIC / "favicon.ico")


@app.get("/logo.png")
def logo():
    return FileResponse(STATIC / "logo.png")


@app.get("/logo_small.png")
def logo_small():
    return FileResponse(STATIC / "logo_small.png")


@app.get("/api/status")
def status():
    cfg = config.load()
    return {
        "config": config.public_view(cfg),
        "local": get_engine(cfg, "local").status(),
        "deepseek": get_engine(cfg, "deepseek").status(),
        "scorer": {"loaded": scorer._loaded, "error": scorer.error},
        "head": None if scorer.head is None else {"n_ratings": scorer.head["n_ratings"], "n_pairs": scorer.head["n_pairs"]},
        "counts": store.counts(),
        "calibration": store.calibration(),
    }


class ConfigIn(BaseModel):
    engine: str | None = None
    ollama_url: str | None = None
    ollama_model: str | None = None
    deepseek_base_url: str | None = None
    deepseek_model: str | None = None
    deepseek_api_key: str | None = None
    temperature: float | None = None
    taste_notes: str | None = None


@app.post("/api/config")
def set_config(c: ConfigIn):
    upd = {k: v for k, v in c.model_dump().items() if v is not None}
    if upd.get("deepseek_api_key") == "":
        upd.pop("deepseek_api_key")
    return config.public_view(config.save(upd))


@app.post("/api/analyze")
def analyze(mode: str = Form("brief"), engine: str = Form(""), url: str = Form(""), context: str = Form(""),
            file: UploadFile | None = File(None)):
    if file is not None and file.filename:
        data, source = file.file.read(), "上传:" + file.filename
    elif url.strip():
        data, source = None, url.strip()
    else:
        raise HTTPException(400, "请上传图片或填写网址")

    def gen():
        nonlocal data, source
        if data is None:
            yield {"type": "progress", "msg": "下载网络图片…"}
            data, source = fetch_image(source)
        yield from judge.analyze(data, source, "detailed" if mode == "detailed" else "brief", engine or None, context)
    return ndjson(gen())


@app.post("/api/reanalyze/{img_id}")
def reanalyze(img_id: str, mode: str = Form("brief"), engine: str = Form(""), context: str = Form("")):
    img = store.get_image(img_id)
    if not img:
        raise HTTPException(404)
    from pathlib import Path
    data = Path(img["path"]).read_bytes()
    return ndjson(judge.analyze(data, img["source"], "detailed" if mode == "detailed" else "brief", engine or None,
                                context))


class FolderIn(BaseModel):
    folder: str
    recursive: bool = True


@app.post("/api/import_folder")
def import_folder(f: FolderIn):
    return ndjson(judge.import_folder(f.folder, f.recursive))


@app.get("/api/image/{img_id}")
def image(img_id: str):
    img = store.get_image(img_id)
    if not img:
        raise HTTPException(404)
    return FileResponse(img["path"])


@app.get("/api/library")
def library(sort: str = "created"):
    out = []
    for r in store.library(sort):
        out.append({"id": r["id"], "source": r["source"], "laion": r["laion"], "user": r["user_score"],
                    "judge": r["llm"], "personal": scorer.personal(r["emb"], r["laion"])})
    if sort == "personal":
        out.sort(key=lambda o: o["personal"] if o["personal"] is not None else -1, reverse=True)
    return out


@app.get("/api/critique/{img_id}")
def critique(img_id: str):
    c = store.latest_critique(img_id)
    if not c:
        return {"data": None, "rating": store.get_rating(img_id)}
    d = c["data"]
    d["critique_id"] = c["id"]
    return {"data": d, "rating": store.get_rating(img_id), "feedback": store.get_item_feedback(c["id"])}


class RateIn(BaseModel):
    image_id: str
    score: float
    comment: str = ""


@app.post("/api/rate")
def rate(r: RateIn):
    store.rate(r.image_id, max(1.0, min(10.0, r.score)), r.comment)
    return _auto_train()


class ItemFb(BaseModel):
    id: str
    kind: str = ""
    text: str = ""
    verdict: str = ""
    note: str = ""


class FeedbackIn(BaseModel):
    critique_id: int
    image_id: str
    items: list[ItemFb]


@app.post("/api/item_feedback")
def item_feedback(f: FeedbackIn):
    store.item_feedback(f.critique_id, f.image_id, [i.model_dump() for i in f.items])
    return {"ok": True}


@app.get("/api/pair")
def pair():
    """主动学习：优先挑“个人模型最拿不准”的两张（预测分最接近）。"""
    lib = [r for r in store.library() if r["emb"] is not None and r["laion"] is not None]
    if len(lib) < 2:
        raise HTTPException(400, "图库里至少要有 2 张图，先分析几张或导入文件夹")
    if random.random() < 0.3 or len(lib) < 6:
        a, b = random.sample(lib, 2)
    else:
        pool = random.sample(lib, min(40, len(lib)))
        sc = [scorer.personal(r["emb"], r["laion"]) or r["laion"] for r in pool]
        best, pairab = 1e9, None
        for i in range(len(pool)):
            for j in range(i + 1, len(pool)):
                sim = float(pool[i]["emb"] @ pool[j]["emb"])
                cost = abs(sc[i] - sc[j])
                if sim < 0.97 and cost < best:  # 跳过几乎同一张图
                    best, pairab = cost, (pool[i], pool[j])
        a, b = pairab or random.sample(lib, 2)
    return {"a": a["id"], "b": b["id"]}


class PairIn(BaseModel):
    win: str
    lose: str


@app.post("/api/pair")
def pair_vote(p: PairIn):
    store.add_pair(p.win, p.lose)
    return _auto_train()


_train_lock = threading.Lock()


def _auto_train():
    ratings, pairs = store.training_data()
    n = len(ratings) + len(pairs)
    if n >= 3 and _train_lock.acquire(blocking=False):
        try:
            rep = scorer.train(ratings, pairs)
        finally:
            _train_lock.release()
        return {"ok": True, "trained": rep}
    return {"ok": True, "trained": None, "n": n}


@app.post("/api/train")
def train():
    ratings, pairs = store.training_data()
    with _train_lock:
        return scorer.train(ratings, pairs)


def _watch_parent(pid: int):
    """exe 启动器退出（包括被强制结束）时，服务随之退出。"""
    import ctypes
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
    if not h:
        return
    k32.WaitForSingleObject(h, 0xFFFFFFFF)
    os._exit(0)


def run():
    cfg = config.load()
    if os.environ.get("AJ_PARENT_PID", "").isdigit():
        threading.Thread(target=_watch_parent, args=(int(os.environ["AJ_PARENT_PID"]),), daemon=True).start()
    port = int(cfg.get("port", 7860))
    threading.Thread(target=scorer.ensure, daemon=True).start()  # 后台预加载 CLIP
    if not os.environ.get("AJ_NO_BROWSER"):
        threading.Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    run()

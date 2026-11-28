"""SQLite 存储：图库、评语、你的打分、逐条同意/不同意、二选一对比。"""
import json
import sqlite3
import threading
import time

import numpy as np

from .config import DATA_DIR

DB_PATH = DATA_DIR / "judge.db"
_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS images(
  id TEXT PRIMARY KEY, path TEXT, source TEXT, created REAL,
  emb BLOB, laion REAL, stats TEXT);
CREATE TABLE IF NOT EXISTS critiques(
  id INTEGER PRIMARY KEY AUTOINCREMENT, image_id TEXT, mode TEXT, engine TEXT, model TEXT,
  data TEXT, llm_score REAL, created REAL);
CREATE TABLE IF NOT EXISTS ratings(
  image_id TEXT PRIMARY KEY, score REAL, comment TEXT, created REAL);
CREATE TABLE IF NOT EXISTS item_feedback(
  id INTEGER PRIMARY KEY AUTOINCREMENT, critique_id INTEGER, image_id TEXT, item_id TEXT,
  kind TEXT, text TEXT, verdict TEXT, note TEXT, created REAL,
  UNIQUE(critique_id, item_id));
CREATE TABLE IF NOT EXISTS pairs(
  id INTEGER PRIMARY KEY AUTOINCREMENT, win TEXT, lose TEXT, created REAL);
"""


def conn():
    c = sqlite3.connect(DB_PATH, timeout=30)
    c.row_factory = sqlite3.Row
    return c


with conn() as _c:
    _c.executescript(SCHEMA)


def _emb(blob):
    return None if blob is None else np.frombuffer(blob, dtype=np.float32)


def upsert_image(img_id, path, source, emb, laion, stats):
    with _lock, conn() as c:
        c.execute("""INSERT INTO images(id,path,source,created,emb,laion,stats) VALUES(?,?,?,?,?,?,?)
                     ON CONFLICT(id) DO UPDATE SET
                       emb=COALESCE(excluded.emb, images.emb),
                       laion=COALESCE(excluded.laion, images.laion),
                       stats=COALESCE(excluded.stats, images.stats)""",
                  (img_id, str(path), source, time.time(),
                   None if emb is None else emb.astype(np.float32).tobytes(), laion,
                   json.dumps(stats, ensure_ascii=False) if stats else None))


def get_image(img_id):
    with conn() as c:
        r = c.execute("SELECT * FROM images WHERE id=?", (img_id,)).fetchone()
    if not r:
        return None
    d = dict(r)
    d["emb"] = _emb(r["emb"])
    return d


def save_critique(img_id, mode, engine, model, data, llm_score):
    with _lock, conn() as c:
        cur = c.execute("INSERT INTO critiques(image_id,mode,engine,model,data,llm_score,created) VALUES(?,?,?,?,?,?,?)",
                        (img_id, mode, engine, model, json.dumps(data, ensure_ascii=False), llm_score, time.time()))
        return cur.lastrowid


def latest_critique(img_id):
    with conn() as c:
        r = c.execute("SELECT * FROM critiques WHERE image_id=? ORDER BY id DESC LIMIT 1", (img_id,)).fetchone()
    if not r:
        return None
    d = dict(r)
    d["data"] = json.loads(d["data"])
    return d


def rate(img_id, score, comment):
    with _lock, conn() as c:
        c.execute("""INSERT INTO ratings(image_id,score,comment,created) VALUES(?,?,?,?)
                     ON CONFLICT(image_id) DO UPDATE SET score=excluded.score, comment=excluded.comment,
                     created=excluded.created""", (img_id, score, comment, time.time()))


def get_rating(img_id):
    with conn() as c:
        r = c.execute("SELECT * FROM ratings WHERE image_id=?", (img_id,)).fetchone()
    return dict(r) if r else None


def item_feedback(critique_id, img_id, items):
    with _lock, conn() as c:
        for it in items:
            c.execute("""INSERT INTO item_feedback(critique_id,image_id,item_id,kind,text,verdict,note,created)
                         VALUES(?,?,?,?,?,?,?,?)
                         ON CONFLICT(critique_id,item_id) DO UPDATE SET verdict=excluded.verdict,
                         note=excluded.note, created=excluded.created""",
                      (critique_id, img_id, it["id"], it.get("kind", ""), it.get("text", ""),
                       it.get("verdict", ""), it.get("note", ""), time.time()))


def get_item_feedback(critique_id):
    with conn() as c:
        rows = c.execute("SELECT item_id,verdict,note FROM item_feedback WHERE critique_id=?", (critique_id,)).fetchall()
    return {r["item_id"]: {"verdict": r["verdict"], "note": r["note"]} for r in rows}


def add_pair(win, lose):
    with _lock, conn() as c:
        c.execute("INSERT INTO pairs(win,lose,created) VALUES(?,?,?)", (win, lose, time.time()))


def library(sort="created"):
    order = {"created": "i.created DESC", "laion": "i.laion DESC", "user": "r.score DESC",
             "judge": "llm DESC"}.get(sort, "i.created DESC")
    with conn() as c:
        rows = c.execute(f"""
          SELECT i.id, i.source, i.laion, i.emb, r.score AS user_score,
                 (SELECT llm_score FROM critiques WHERE image_id=i.id ORDER BY id DESC LIMIT 1) AS llm
          FROM images i LEFT JOIN ratings r ON r.image_id=i.id ORDER BY {order}""").fetchall()
    return [dict(r, emb=_emb(r["emb"])) for r in rows]


def training_data():
    with conn() as c:
        ratings = c.execute("""SELECT i.emb, i.laion, r.score FROM ratings r JOIN images i ON i.id=r.image_id
                               WHERE i.emb IS NOT NULL AND i.laion IS NOT NULL""").fetchall()
        pairs = c.execute("""SELECT a.emb AS ea, a.laion AS la, b.emb AS eb, b.laion AS lb FROM pairs p
                             JOIN images a ON a.id=p.win JOIN images b ON b.id=p.lose
                             WHERE a.emb IS NOT NULL AND b.emb IS NOT NULL
                               AND a.laion IS NOT NULL AND b.laion IS NOT NULL""").fetchall()
    return ([(_emb(r["emb"]), r["laion"], r["score"]) for r in ratings],
            [(_emb(p["ea"]), p["la"], _emb(p["eb"]), p["lb"]) for p in pairs])


def calibration():
    """裁判分 vs 你的分 的系统偏差（正数=裁判比你打得高）。"""
    with conn() as c:
        rows = c.execute("""
          SELECT r.score AS u, (SELECT llm_score FROM critiques WHERE image_id=r.image_id
                                AND llm_score IS NOT NULL ORDER BY id DESC LIMIT 1) AS j
          FROM ratings r""").fetchall()
    d = [row["j"] - row["u"] for row in rows if row["j"] is not None]
    if len(d) < 3:
        return None
    return {"bias": round(float(np.mean(d)), 2), "mae": round(float(np.mean(np.abs(d))), 2), "n": len(d)}


def similar_feedback(emb, exclude_id, k=3, min_sim=0.72):
    """找相似图片上你留下的反馈，作为裁判的“个人口味记忆”。"""
    if emb is None:
        return []
    with conn() as c:
        rows = c.execute("""
          SELECT i.id, i.emb, r.score, r.comment FROM images i
          LEFT JOIN ratings r ON r.image_id=i.id
          WHERE i.emb IS NOT NULL AND i.id != ? AND (r.image_id IS NOT NULL OR
                EXISTS(SELECT 1 FROM item_feedback f WHERE f.image_id=i.id))""", (exclude_id,)).fetchall()
        scored = sorted(((float(_emb(r["emb"]) @ emb), r) for r in rows), key=lambda t: -t[0])
        out = []
        for sim, r in scored[:k]:
            if sim < min_sim:
                break
            fb = c.execute("""SELECT kind,text,verdict,note FROM item_feedback WHERE image_id=?
                              AND (verdict='disagree' OR note!='') ORDER BY id DESC LIMIT 6""", (r["id"],)).fetchall()
            out.append({"sim": round(sim, 3), "score": r["score"], "comment": r["comment"],
                        "items": [dict(f) for f in fb]})
    return out


def counts():
    with conn() as c:
        return {k: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                for k, t in (("images", "images"), ("ratings", "ratings"), ("pairs", "pairs"),
                             ("critiques", "critiques"), ("item_feedback", "item_feedback"))}

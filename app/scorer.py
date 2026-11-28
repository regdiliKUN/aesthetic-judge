"""数值打分器：
1) CLIP ViT-L/14 图像向量 + LAION 美学预测器 → “大众美学分”（参考锚点）
2) 个人口味头：在 CLIP 向量上学一个线性修正，用你的打分(回归) + 二选一对比(Bradley-Terry 偏好学习)训练。
   这就是奖励模型(reward model)那一套，样本越多越像你。"""
import threading
import urllib.request

import numpy as np

from .config import DATA_DIR, MODELS_DIR

LAION_URL = ("https://github.com/christophschuhmann/improved-aesthetic-predictor/raw/main/"
             "sac+logos+ava1-l14-linearMSE.pth")
LAION_PATH = MODELS_DIR / "sac+logos+ava1-l14-linearMSE.pth"
HEAD_PATH = DATA_DIR / "personal_head.npz"


class Scorer:
    def __init__(self):
        self._lock = threading.Lock()
        self._loaded = False
        self.error = None
        self.head = None
        self._load_head()

    # ---------- 模型加载 ----------
    def ensure(self) -> bool:
        if self._loaded:
            return True
        with self._lock:
            if self._loaded:
                return True
            try:
                import torch
                import torch.nn as nn
                import open_clip

                self.torch = torch
                self.device = "cuda" if torch.cuda.is_available() else "cpu"
                model, _, preprocess = open_clip.create_model_and_transforms(
                    "ViT-L-14-quickgelu", pretrained="openai", cache_dir=str(MODELS_DIR))
                model.eval().to(self.device)
                if self.device == "cuda":
                    model.half()
                self.clip, self.preprocess = model, preprocess

                if not LAION_PATH.exists():
                    tmp = LAION_PATH.with_suffix(".part")
                    urllib.request.urlretrieve(LAION_URL, tmp)
                    tmp.replace(LAION_PATH)
                mlp = nn.Sequential(
                    nn.Linear(768, 1024), nn.Dropout(0.2), nn.Linear(1024, 128), nn.Dropout(0.2),
                    nn.Linear(128, 64), nn.Dropout(0.1), nn.Linear(64, 16), nn.Linear(16, 1))
                sd = torch.load(LAION_PATH, map_location="cpu", weights_only=True)
                sd = {k.replace("layers.", ""): v for k, v in sd.items()}
                mlp.load_state_dict(sd)
                self.mlp = mlp.eval().to(self.device)
                self._loaded = True
                self.error = None
            except Exception as e:  # 没装 torch 或下载失败时，裁判仍可用，只是没有数值锚点
                self.error = f"{e.__class__.__name__}: {e}"
                return False
        return True

    def embed(self, pil) -> np.ndarray | None:
        if not self.ensure():
            return None
        torch = self.torch
        with torch.no_grad():
            x = self.preprocess(pil).unsqueeze(0).to(self.device)
            if self.device == "cuda":
                x = x.half()
            f = self.clip.encode_image(x).float()
            f = f / f.norm(dim=-1, keepdim=True)
        return f[0].cpu().numpy().astype(np.float32)

    def laion(self, emb: np.ndarray) -> float | None:
        if emb is None or not self.ensure():
            return None
        torch = self.torch
        with torch.no_grad():
            v = self.mlp(torch.from_numpy(emb).to(self.device).unsqueeze(0))
        return round(float(v[0, 0]), 2)

    # ---------- 个人口味头 ----------
    def _load_head(self):
        if HEAD_PATH.exists():
            d = np.load(HEAD_PATH)
            self.head = {"w": d["w"], "b": float(d["b"]), "n_ratings": int(d["n_ratings"]),
                         "n_pairs": int(d["n_pairs"])}

    def personal(self, emb, base) -> float | None:
        if self.head is None or emb is None or base is None:
            return None
        return round(float(np.clip(base + emb @ self.head["w"] + self.head["b"], 1, 10)), 2)

    @staticmethod
    def _fit(X, base, y, Pw, Pwb, Pl, Plb, alpha=0.05, steps=500):
        import torch
        X = torch.tensor(X); base = torch.tensor(base); y = torch.tensor(y)
        Pw = torch.tensor(Pw); Pl = torch.tensor(Pl); Pwb = torch.tensor(Pwb); Plb = torch.tensor(Plb)
        w = torch.zeros(768, requires_grad=True)
        b = torch.zeros(1, requires_grad=True)
        opt = torch.optim.Adam([w, b], lr=0.05)
        for _ in range(steps):
            opt.zero_grad()
            loss = alpha * (w * w).sum()
            if len(y):
                loss = loss + ((base + X @ w + b - y) ** 2).mean()
            if len(Pw):
                diff = (Pwb + Pw @ w) - (Plb + Pl @ w)
                loss = loss + torch.nn.functional.softplus(-diff).mean() * 2.0
            loss.backward()
            opt.step()
        return w.detach().numpy().astype(np.float32), float(b.detach()[0])

    def train(self, ratings, pairs) -> dict:
        """ratings: [(emb, base, user_score)]；pairs: [(emb_win, base_win, emb_lose, base_lose)]"""
        if len(ratings) + len(pairs) < 3:
            return {"ok": False, "msg": "至少需要 3 条反馈（打分或二选一）才能训练"}
        z = np.zeros((0, 768), np.float32)
        X = np.stack([r[0] for r in ratings]) if ratings else z
        base = np.array([r[1] for r in ratings], np.float32)
        y = np.array([r[2] for r in ratings], np.float32)
        Pw = np.stack([p[0] for p in pairs]) if pairs else z
        Pwb = np.array([p[1] for p in pairs], np.float32)
        Pl = np.stack([p[2] for p in pairs]) if pairs else z
        Plb = np.array([p[3] for p in pairs], np.float32)

        report = {"ok": True, "n_ratings": len(ratings), "n_pairs": len(pairs)}
        # 诚实的效果评估：5 折交叉验证，对比“只用大众美学分+平均偏移”的基线
        if len(ratings) >= 10:
            idx = np.random.default_rng(0).permutation(len(ratings))
            folds = np.array_split(idx, 5)
            err_m, err_b = [], []
            for f in folds:
                tr = np.setdiff1d(idx, f)
                w, b = self._fit(X[tr], base[tr], y[tr], Pw, Pwb, Pl, Plb, steps=300)
                pred = np.clip(base[f] + X[f] @ w + b, 1, 10)
                err_m += list(np.abs(pred - y[f]))
                off = (y[tr] - base[tr]).mean()
                err_b += list(np.abs(base[f] + off - y[f]))
            report["cv_mae_model"] = round(float(np.mean(err_m)), 2)
            report["cv_mae_baseline"] = round(float(np.mean(err_b)), 2)
        if len(pairs) >= 10:
            idx = np.random.default_rng(1).permutation(len(pairs))
            folds = np.array_split(idx, 5)
            hit = []
            for f in folds:
                tr = np.setdiff1d(idx, f)
                w, b = self._fit(X, base, y, Pw[tr], Pwb[tr], Pl[tr], Plb[tr], steps=300)
                hit += list((Pwb[f] + Pw[f] @ w) > (Plb[f] + Pl[f] @ w))
            report["cv_pair_accuracy"] = round(float(np.mean(hit)), 3)
            report["pair_accuracy_baseline"] = round(float(np.mean(Pwb > Plb)), 3)

        w, b = self._fit(X, base, y, Pw, Pwb, Pl, Plb)
        np.savez(HEAD_PATH, w=w, b=b, n_ratings=len(ratings), n_pairs=len(pairs))
        self.head = {"w": w, "b": b, "n_ratings": len(ratings), "n_pairs": len(pairs)}
        return report


scorer = Scorer()

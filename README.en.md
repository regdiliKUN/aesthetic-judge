[简体中文](README.md) | **English** | [日本語](README.ja.md)

<p align="center"><img src="launcher/icon_512.png" width="140" alt="Aesthetic Judge"></p>

<h1 align="center">Aesthetic Judge</h1>

<p align="center">A local image-aesthetics reviewer that <b>doesn't flatter</b>: feed it an image and it gives as detailed a strengths-and-weaknesses analysis as it can, and gradually learns your taste.</p>

<p align="center"><img src="docs/screenshot_result.png" alt="Review result screen"></p>

> **Note:** the interface and the reviews are currently in **Chinese**.

## What it does

- **Two depths**
  - **Brief**: a dozen seconds; catches the 3–6 most important problems and 1–3 real strengths.
  - **Detailed**: first an objective observation of the image → a deep dive into 8 dimensions one by one (composition / colour / light and shadow / form and structure / detail and texture / technical execution / style and originality / expression and impact) → the image is split 2×2 and enlarged for local checks → an **anti-flattery reviewer** verifies each comment, rejects ones that don't hold, corrects understated severity, adds what was missed, and finally scores.
- **Two engines, one-click switch**
  - **Local, offline**: Ollama + any vision-capable model (27B class recommended, e.g. Qwen-series vision models); free, and images never leave your machine.
  - **DeepSeek API**: OpenAI-compatible endpoint, default `https://api.deepseek.com` + `deepseek-flash`; can be changed to any compatible endpoint and vision model.
- **Ways to feed images**: drag in, Ctrl+V paste, image URL / web page URL (main image fetched automatically), batch import a whole folder.
- **Learns your taste**: rate images and, in "pick-one training", intuitively click the better of two; the system trains a personal taste model that understands you better the more you use it (see below).

## How it avoids flattery

The biggest problem with AI image reviews is "praise everything". Several layers of constraints are used here:

1. **Blind review**: the model only sees the image; it doesn't know who made it or what you expect.
2. **Anchored scale**: 5 = the ordinary level you see everywhere online; most images should be 4–6; giving 7 or more requires saying exactly why.
3. **Evidence rule**: every strength must state a location in the image and verifiable evidence; strengths without evidence are struck out automatically, and "strengths" that are actually weaknesses are struck out too.
4. **Wording detection**: empty praise words like "perfect, stunning, masterful" are flagged; using "slightly, a little" to downplay medium-or-worse problems is flagged as well.
5. **Independent final review** (detailed mode): another round dedicated to finding faults in the earlier comments, which also rejects problems invented just to look strict.
6. **Score consistency check**: a "fatal" problem with a high score, or a judge score more than 2 points above the numeric anchor, raises an alert.
7. **Flattery risk index**: the signals above are combined into 0–100 and shown at the top of the result.
8. **It doesn't flatter you either**: your preferences only affect weighting and the order of improvements; they can't make it hide flaws or raise scores. The systematic difference between the judge and you is shown separately as a "calibrated score", instead of making the judge cater to you.

## How "learning your taste" works

It uses preference learning (the reward-model step of RLHF), not fine-tuning a large model:

- Each image gets a CLIP ViT-L/14 vector + a LAION aesthetic predictor score as the general-public baseline.
- Your ratings use regression and pick-one choices use a Bradley-Terry preference loss to train a linear **personal taste head** on the CLIP vectors. The pick-one page actively picks the two images the model is least sure about.
- Each training run reports results with cross-validation and compares them with the "public score only" baseline, so you can see at a glance whether it learned anything.
- When you click "disagree" on a comment or add a note, it becomes a "taste memory" that is given to the judge when reviewing similar images.

## Installation (Windows 10/11)

Requires: Python 3.10–3.12, an NVIDIA GPU (recommended; without one the numeric scoring can run on CPU), Edge WebView2 runtime (usually built into Win10/11).

```powershell
git clone https://github.com/regdiliKUN/aesthetic-judge.git
cd aesthetic-judge
powershell -ExecutionPolicy Bypass -File setup.ps1          # create the virtual env and install dependencies (add -Cpu without an NVIDIA GPU)
powershell -ExecutionPolicy Bypass -File build.ps1 -Shortcut # build the desktop program and create a desktop shortcut
```

Then double-click "审美裁判" (Aesthetic Judge) on the desktop. The first start automatically downloads the CLIP and LAION weights (about 1.7 GB).

**Local engine**: install [Ollama](https://ollama.com), pull a vision-capable model and enter the model name in the program's "Settings".
**DeepSeek engine**: enter your API key in "Settings" (stored only in the local `config.json`, which is excluded by `.gitignore`), or set the environment variable `DEEPSEEK_API_KEY`.

If you don't want to build the exe, you can also run `.venv\Scripts\python.exe run_server.py` and open http://127.0.0.1:7860 in a browser.

## Project layout

```
app/          back end: review pipeline, prompts, both engines, CLIP scoring and taste learning, SQLite storage
static/       UI (single-page HTML, no external dependencies, works offline)
launcher/     desktop program source (C# WinForms + WebView2) and icon generation script
setup.ps1     installs the Python environment
build.ps1     builds the desktop program
```

Run-time data all lives in `data/` (image library, comments, ratings, taste model) and stays on your machine.

## Privacy

- The service only listens on `127.0.0.1` and is not exposed externally.
- With the local engine, images never leave your machine; with the DeepSeek engine, images are sent to the endpoint you configured.
- Fetching images from URLs only accepts http/https, refuses internal network addresses and honestly identifies the program; if a site refuses downloads by programs, save the image locally and drag it in.

## Acknowledgements

- [OpenCLIP](https://github.com/mlfoundations/open_clip)
- [LAION Improved Aesthetic Predictor](https://github.com/christophschuhmann/improved-aesthetic-predictor)
- [Ollama](https://ollama.com)
- [Microsoft Edge WebView2](https://developer.microsoft.com/microsoft-edge/webview2/)

## License

[AGPL-3.0](LICENSE)

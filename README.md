# SCANF – Smart Document Scanner & Image Enhancement System

> **Transform Your Documents Into Digital Scans.**

| | |
|---|---|
| **Project** | SCANF – Smart Document Scanner & Image Enhancement System |
| **Subject** | Digital Image Processing |
| **Type** | Web-Based Application (Flask + OpenCV) |
| **Group** | Group 11 |
| **Student** | Munna Hardev Choudhary |

SCANF is a responsive website that converts an ordinary photo of a document into a clean,
straight, readable scan using **classical image processing only** (no AI or ML models).

---

## 1. Run it on your computer

### Step 0: Install Python (one time only)
Install **Python 3.10 or newer** from https://www.python.org/downloads/
*(Windows: tick **“Add Python to PATH”** during installation.)*

### Option A: One-click scripts (easiest)
- **Windows:** double-click `run_windows.bat`
- **macOS / Linux:** open Terminal in this folder and run `./run_mac_linux.sh`

The first run installs everything (needs internet, about 1–2 minutes). Then open
**http://127.0.0.1:5000** in your browser.

### Option B: Manual commands

**Windows (Command Prompt / VS Code terminal)**
```bat
cd SCANF
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

**macOS / Linux**
```bash
cd SCANF
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:5000**. Press `Ctrl + C` in the terminal to stop.

### Open it on your phone (same Wi-Fi)
While `python app.py` is running, find your computer's IP address
(`ipconfig` on Windows, `ipconfig getifaddr en0` on macOS) and open
`http://<that-ip>:5000` on your phone, e.g. `http://192.168.1.5:5000`.

### Try it quickly
Use `sample_images/tilted_document.jpg`: a tilted, shadowed test page.

---

## 2. Deploy to a public URL (Render, free)

1. Create a GitHub repository and push this folder:
   ```bash
   git init
   git add .
   git commit -m "SCANF initial version"
   git branch -M main
   git remote add origin https://github.com/<your-username>/scanf.git
   git push -u origin main
   ```
2. Go to https://render.com → sign in with GitHub → **New → Blueprint** → select the repo.
   Render reads `render.yaml` automatically. *(Or **New → Web Service** with:
   Build `pip install -r requirements.txt`, Start `gunicorn app:app --bind 0.0.0.0:$PORT`.)*
3. Wait for the build to finish. Your site is live at `https://scanf-xxxx.onrender.com`.

> On Render's free plan the site sleeps when idle; the first visit after a pause takes ~30–50 seconds.

---

## 3. Project structure

```
SCANF/
├── app.py                     Flask app: pages + API routes
├── backend/
│   ├── preprocessing.py       Module 1: validation, resize, RGB/BGR, grayscale, blur, noise reduction
│   ├── edge_detection.py      Module 2: Canny edge detection (adjustable thresholds)
│   ├── document_detection.py  Module 3: contours, area, sorting, approxPolyDP, 4-corner scoring
│   ├── perspective.py         Module 4: point ordering, width/height, warpPerspective
│   ├── enhancement.py         Module 5: brightness/contrast, shadow removal, adaptive threshold
│   ├── export.py              Module 6: PNG / A4 PDF export, file naming, temp cleanup
│   └── pipeline.py            Runs all modules in the required order
├── templates/                 HTML pages (Jinja2 + Bootstrap 5)
│   ├── base.html  index.html  scanner.html  how_it_works.html  about.html  contact.html  error.html
├── static/
│   ├── css/style.css          Design system
│   ├── js/scanner.js          Upload, fetch() calls, sliders, manual corner editor
│   └── img/logo-mark.svg      SCANF logo
├── sample_images/             Test photo
├── instance/                  Contact-form messages are saved here (messages.jsonl)
├── requirements.txt  Procfile  render.yaml  .python-version
└── run_windows.bat  run_mac_linux.sh
```

## 4. Routes

| Method | Route | Purpose |
|---|---|---|
| GET | `/` | Homepage |
| GET | `/scanner` | Scanner interface |
| GET | `/how-it-works` | Workflow explanation |
| GET | `/about` | About the project |
| GET/POST | `/contact` | Contact form |
| POST | `/upload` | Upload + validate image |
| POST | `/process` | Run full pipeline (optional manual corners) |
| POST | `/enhance` | Re-apply brightness / contrast / threshold |
| POST | `/reset` | Clear processed results |
| GET | `/download/png` | Download final PNG |
| GET | `/download/pdf` | Download final PDF (A4) |

## 5. Processing pipeline

```
INPUT → VALIDATION → RESIZING → GRAYSCALE → GAUSSIAN BLUR → CANNY EDGES
      → CONTOURS → FOUR CORNERS → PERSPECTIVE TRANSFORM → ENHANCEMENT
      → ADAPTIVE THRESHOLD → FINAL SCAN → PNG / PDF
```

If the four corners can't be found automatically, SCANF shows a warning, processes the
full image without perspective correction, and lets the user **drag the four corners
manually** (mouse or touch). The app never crashes on bad input.

## 6. Tips for best results
- Place the document on a contrasting (darker) background.
- Keep all four corners inside the photo.
- Avoid strong glare. Uneven shadows are corrected automatically.
- iPhone users: HEIC photos aren't supported. Set *Settings → Camera → Formats → Most Compatible*.

## 7. Contact form messages
Messages are saved to `instance/messages.jsonl` (one JSON line per message). On Render's
free plan this file resets on each redeploy.

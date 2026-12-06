"""
SCANF - Smart Document Scanner & Image Enhancement System
Flask web application (Digital Image Processing project - Group 11)

Run locally:   python app.py          -> http://127.0.0.1:5000
Production:    gunicorn app:app
"""
import base64
import json
import os
import re
import tempfile
import uuid
from datetime import datetime

import cv2
import numpy as np
from flask import (
    Flask, abort, flash, jsonify, redirect, render_template, request,
    send_file, session, url_for,
)
from werkzeug.exceptions import RequestEntityTooLarge

from backend import export as exporter
from backend import pipeline
from backend import preprocessing as pre

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WORK_ROOT = os.environ.get("SCANF_WORK_DIR", os.path.join(tempfile.gettempdir(), "scanf_sessions"))
MESSAGES_FILE = os.path.join(BASE_DIR, "instance", "messages.jsonl")
PREVIEW_MAX_DIM = 1100       # previews sent to the browser are downscaled
SESSION_MAX_AGE = 60 * 60    # temporary files are deleted after 1 hour

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "scanf-dev-key-change-me")
app.config["MAX_CONTENT_LENGTH"] = pre.MAX_FILE_SIZE + 512 * 1024
os.makedirs(WORK_ROOT, exist_ok=True)


# ------------------------------------------------------------------ #
# Helpers
# ------------------------------------------------------------------ #
def session_dir(create: bool = True) -> str:
    sid = session.get("sid")
    if not sid or not re.fullmatch(r"[0-9a-f]{32}", sid):
        sid = uuid.uuid4().hex
        session["sid"] = sid
    path = os.path.join(WORK_ROOT, sid)
    if create:
        os.makedirs(path, exist_ok=True)
    return path


def file_in_session(name: str) -> str:
    return os.path.join(session_dir(), name)


def read_image(name: str):
    path = file_in_session(name)
    if not os.path.exists(path):
        return None
    return cv2.imread(path, cv2.IMREAD_UNCHANGED)


def write_image(name: str, image) -> None:
    cv2.imwrite(file_in_session(name), image)


def to_data_url(image, max_dim: int = PREVIEW_MAX_DIM) -> str:
    preview, _ = pre.resize_image(image, max_dim)
    ok, buf = cv2.imencode(".jpg", preview, [cv2.IMWRITE_JPEG_QUALITY, 88])
    if not ok:
        raise IOError("Could not encode preview image.")
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii")


def error(message: str, status: int = 400):
    return jsonify({"success": False, "error": message}), status


def save_meta(meta: dict) -> None:
    with open(file_in_session("meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f)


def load_meta() -> dict:
    path = file_in_session("meta.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {}


def parse_corners(raw):
    if raw is None:
        return None
    try:
        pts = np.asarray(raw, dtype="float32").reshape(4, 2)
    except (ValueError, TypeError):
        raise ValueError("Manual corners must be four [x, y] points.")
    if not np.all(np.isfinite(pts)):
        raise ValueError("Manual corners contain invalid numbers.")
    return pts


@app.before_request
def periodic_cleanup():
    # Cheap probabilistic cleanup of old temporary session folders
    if np.random.random() < 0.05:
        exporter.cleanup_old_dirs(WORK_ROOT, SESSION_MAX_AGE)


@app.context_processor
def inject_globals():
    return {"current_year": datetime.now().year}


# ------------------------------------------------------------------ #
# Pages
# ------------------------------------------------------------------ #
@app.route("/")
def home():
    return render_template("index.html", active="home")


@app.route("/scanner")
def scanner():
    return render_template("scanner.html", active="scanner")


@app.route("/how-it-works")
def how_it_works():
    return render_template("how_it_works.html", active="how")


@app.route("/about")
def about():
    return render_template("about.html", active="about")


@app.route("/contact", methods=["GET", "POST"])
def contact():
    form = {"name": "", "email": "", "subject": "", "message": ""}
    errors = {}
    if request.method == "POST":
        form = {k: (request.form.get(k) or "").strip() for k in form}
        if len(form["name"]) < 2:
            errors["name"] = "Please enter your name."
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", form["email"]):
            errors["email"] = "Please enter a valid email address."
        if len(form["message"]) < 10:
            errors["message"] = "Message should be at least 10 characters."
        if len(form["message"]) > 3000:
            errors["message"] = "Message is too long (max 3000 characters)."
        if not errors:
            os.makedirs(os.path.dirname(MESSAGES_FILE), exist_ok=True)
            record = dict(form, received_at=datetime.now().isoformat(timespec="seconds"))
            with open(MESSAGES_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
            flash("Thank you! Your message has been received.", "success")
            return redirect(url_for("contact"))
    return render_template("contact.html", active="contact", form=form, errors=errors)


# ------------------------------------------------------------------ #
# API
# ------------------------------------------------------------------ #
@app.route("/upload", methods=["POST"])
def upload():
    file = request.files.get("image")
    if file is None or file.filename == "":
        return error("Please choose an image to upload.")
    data = file.read()
    try:
        pre.validate_image(data, file.filename)
        image = pre.load_image(data)
    except pre.ImageValidationError as exc:
        return error(str(exc))
    except Exception:
        app.logger.exception("Upload failed")
        return error("The image could not be processed. Please try another file.")

    image, _ = pre.resize_image(image, pre.DEFAULT_MAX_DIMENSION)
    folder = session_dir()
    for old in ("warped.png", "final.png"):
        p = os.path.join(folder, old)
        if os.path.exists(p):
            os.remove(p)
    write_image("original.png", image)
    h, w = image.shape[:2]
    save_meta({"filename": file.filename, "width": w, "height": h})
    return jsonify({
        "success": True,
        "message": "Image uploaded successfully.",
        "filename": file.filename,
        "width": w,
        "height": h,
        "preview": to_data_url(image),
    })


@app.route("/process", methods=["POST"])
def process():
    original = read_image("original.png")
    if original is None:
        return error("Please upload an image first.")
    payload = request.get_json(silent=True) or {}
    settings = pipeline.merge_settings(payload.get("settings"))
    try:
        corners = parse_corners(payload.get("corners"))
    except ValueError as exc:
        return error(str(exc))
    try:
        result = pipeline.run_pipeline(pre.ensure_bgr(original), settings, corners)
    except Exception:
        app.logger.exception("Processing failed")
        return error("Something went wrong while processing the image. "
                     "Try adjusting the settings or uploading a clearer photo.", 500)

    stages = result["stages"]
    write_image("warped.png", stages["warped"])
    write_image("final.png", stages["final"])
    meta = load_meta()
    meta.update({"corners": result["corners"], "settings": settings})
    save_meta(meta)

    fh, fw = stages["final"].shape[:2]
    return jsonify({
        "success": True,
        "corners": result["corners"],
        "detection_method": result["detection_method"],
        "detected": result["corners"] is not None,
        "warnings": result["warnings"],
        "final_size": [fw, fh],
        "images": {name: to_data_url(img) for name, img in stages.items()},
    })


@app.route("/enhance", methods=["POST"])
def enhance():
    warped = read_image("warped.png")
    if warped is None:
        return error("Please run the scan first.")
    payload = request.get_json(silent=True) or {}
    settings = pipeline.merge_settings(payload.get("settings"))
    try:
        final = pipeline.enhance_only(pre.ensure_bgr(warped), settings)
    except Exception:
        app.logger.exception("Enhancement failed")
        return error("Enhancement failed. Please try different values.", 500)
    write_image("final.png", final)
    meta = load_meta()
    meta["settings"] = settings
    save_meta(meta)
    return jsonify({"success": True, "image": to_data_url(final)})


@app.route("/reset", methods=["POST"])
def reset():
    """Discard processed results but keep the uploaded original."""
    folder = session_dir()
    for name in ("warped.png", "final.png"):
        p = os.path.join(folder, name)
        if os.path.exists(p):
            os.remove(p)
    original = read_image("original.png")
    return jsonify({
        "success": True,
        "has_image": original is not None,
        "settings": pipeline.default_settings(),
    })


def _final_or_404():
    final = read_image("final.png")
    if final is None:
        abort(404, description="No processed document found. Please scan an image first.")
    return final


@app.route("/download/png")
def download_png():
    final = _final_or_404()
    name = exporter.timestamped_name("png")
    path = exporter.save_png(final, file_in_session(name))
    return send_file(path, mimetype="image/png", as_attachment=True, download_name=name)


@app.route("/download/pdf")
def download_pdf():
    final = _final_or_404()
    name = exporter.timestamped_name("pdf")
    path = exporter.save_pdf(final, file_in_session(name))
    return send_file(path, mimetype="application/pdf", as_attachment=True, download_name=name)


# ------------------------------------------------------------------ #
# Errors
# ------------------------------------------------------------------ #
@app.errorhandler(RequestEntityTooLarge)
def too_large(_):
    return error(f"File is too large. Maximum size is {pre.MAX_FILE_SIZE // (1024 * 1024)} MB.", 413)


@app.errorhandler(404)
def not_found(exc):
    if request.path.startswith("/download"):
        return render_template("error.html", code=404,
                               message=getattr(exc, "description", "Not found")), 404
    return render_template("error.html", code=404,
                           message="The page you are looking for does not exist."), 404


@app.errorhandler(500)
def server_error(_):
    return render_template("error.html", code=500,
                           message="Something went wrong on our side. Please try again."), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "1") == "1"
    print(f"\n  SCANF is running at  http://127.0.0.1:{port}\n")
    app.run(host="0.0.0.0", port=port, debug=debug)

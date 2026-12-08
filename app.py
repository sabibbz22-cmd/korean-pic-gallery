from flask import Flask, request, session, jsonify, send_from_directory
from werkzeug.utils import secure_filename
from uuid import uuid4
from getpass import getpass
import os
import secrets

app = Flask(__name__)

app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")
if not ADMIN_PASSWORD:
    if os.isatty(0):
        ADMIN_PASSWORD = getpass("Admin password: ")
    else:
        raise RuntimeError("Set ADMIN_PASSWORD in hosting environment")

UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ALLOWED = {"jpg", "jpeg", "png", "webp"}

app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = (
    os.environ.get("COOKIE_SECURE", "false").lower() == "true"
)

@app.route("/")
def home():
    return send_from_directory(".", "index.html")

@app.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    if secrets.compare_digest(
        str(data.get("password", "")), ADMIN_PASSWORD
    ):
        session.clear()
        session["admin"] = True
        return jsonify(success=True)
    return jsonify(success=False), 401

@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify(success=True)

@app.route("/photos")
def photos():
    result = []
    for name in os.listdir(UPLOAD_FOLDER):
        if "." not in name:
            continue
        ext = name.rsplit(".", 1)[1].lower()
        if ext in ALLOWED:
            title = name.split("__", 1)[-1].rsplit(".", 1)[0]
            result.append({"name": name, "title": title})
    return jsonify(sorted(result, key=lambda x: x["title"].lower()))

@app.route("/upload", methods=["POST"])
def upload():
    if not session.get("admin"):
        return "Unauthorized", 401

    saved = []
    for file in request.files.getlist("photos"):
        if not file or not file.filename:
            continue

        original = secure_filename(file.filename)
        if "." not in original:
            continue

        ext = original.rsplit(".", 1)[1].lower()
        if ext not in ALLOWED:
            continue

        title = secure_filename(original.rsplit(".", 1)[0]) or "Photo"
        name = f"{uuid4().hex}__{title}.{ext}"
        file.save(os.path.join(UPLOAD_FOLDER, name))
        saved.append(name)

    return jsonify(success=True, saved=saved)

@app.route("/delete", methods=["POST"])
def delete():
    if not session.get("admin"):
        return "Unauthorized", 401

    data = request.get_json(silent=True) or {}
    name = data.get("name", "")

    if not name or os.path.basename(name) != name:
        return "Invalid name", 400

    path = os.path.join(UPLOAD_FOLDER, name)
    if not os.path.isfile(path):
        return "Not found", 404

    os.remove(path)
    return jsonify(success=True)

@app.route("/rename", methods=["POST"])
def rename():
    if not session.get("admin"):
        return "Unauthorized", 401

    data = request.get_json(silent=True) or {}
    name = data.get("name", "")
    title = secure_filename(data.get("title", "").strip())

    if not name or os.path.basename(name) != name or not title:
        return "Invalid name", 400

    old_path = os.path.join(UPLOAD_FOLDER, name)
    if not os.path.isfile(old_path):
        return "Not found", 404

    prefix, ext = name.rsplit(".", 1)
    new_name = prefix.split("__", 1)[0] + "__" + title + "." + ext
    new_path = os.path.join(UPLOAD_FOLDER, new_name)

    if os.path.exists(new_path):
        return "Name already exists", 409

    os.rename(old_path, new_path)
    return jsonify(success=True, name=new_name)

@app.route("/uploads/<filename>")
def get_photo(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))o


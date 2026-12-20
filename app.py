import os
import sqlite3
import uuid
import cloudinary
import cloudinary.uploader
from flask import Flask, request, redirect, session, render_template_string, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "mytube-secret-key-2026")
from datetime import timedelta
app.permanent_session_lifetime = timedelta(days=30)
app.config.update(SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=True)
os.makedirs("uploads", exist_ok=True)

cloudinary.config(
    cloud_name=os.environ.get("CLOUDINARY_CLOUD_NAME"),
    api_key=os.environ.get("CLOUDINARY_API_KEY"),
    api_secret=os.environ.get("CLOUDINARY_API_SECRET"),
    secure=True
)

def media_url(val):
    if not val:
        return ""
    if val.startswith("http://") or val.startswith("https://"):
        return val
    return f"/uploads/{val}"

app.jinja_env.globals.update(media_url=media_url)

def upload_to_cloud(file_storage, resource_type="auto"):
    if os.environ.get("CLOUDINARY_CLOUD_NAME") and os.environ.get("CLOUDINARY_API_KEY"):
        res = cloudinary.uploader.upload(file_storage, resource_type=resource_type, folder="mytube")
        return res["secure_url"]
    ext = os.path.splitext(secure_filename(file_storage.filename))[1].lower()
    name = uuid.uuid4().hex + ext
    file_storage.save(os.path.join("uploads", name))
    return name

def db():
    return sqlite3.connect("mytube.db")

with db() as c:
    c.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS videos(id INTEGER PRIMARY KEY, title TEXT, filename TEXT, user_id INTEGER)")
    c.execute("CREATE TABLE IF NOT EXISTS likes(user_id INTEGER, video_id INTEGER, UNIQUE(user_id,video_id))")
    c.execute("CREATE TABLE IF NOT EXISTS subs(user_id INTEGER, channel_id INTEGER, UNIQUE(user_id,channel_id))")
    c.execute("CREATE TABLE IF NOT EXISTS comments(id INTEGER PRIMARY KEY, video_id INTEGER, user_id INTEGER, text TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, user_id INTEGER, video_id INTEGER)")
    c.execute("CREATE TABLE IF NOT EXISTS saved(id INTEGER PRIMARY KEY, user_id INTEGER, video_id INTEGER)")

with db() as c:
    for col_sql in [
        "ALTER TABLE videos ADD COLUMN category TEXT DEFAULT 'All'",
        "ALTER TABLE videos ADD COLUMN thumbnail TEXT DEFAULT ''",
        "ALTER TABLE videos ADD COLUMN description TEXT DEFAULT ''",
        "ALTER TABLE videos ADD COLUMN views INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN bio TEXT DEFAULT ''",
        "ALTER TABLE users ADD COLUMN avatar TEXT DEFAULT ''"
    ]:
        try:
            c.execute(col_sql)
        except Exception:
            pass

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0">
<title>MyTube</title>
<style>
  :root {
    --bg: #0f0f0f;
    --surface: #181818;
    --card: #1f1f1f;
    --border: #2c2c2c;
    --text: #f1f1f1;
    --muted: #aaaaaa;
    --accent: #ff0033;
    --accent-hover: #cc0029;
  }
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  body {
    background: var(--bg);
    color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
    margin: 0;
    padding-bottom: 70px;
  }
  header {
    position: sticky;
    top: 0;
    z-index: 100;
    background: rgba(15, 15, 15, 0.95);
    backdrop-filter: blur(8px);
    padding: 12px 16px;
    border-bottom: 1px solid var(--border);
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 20px;
    font-weight: 700;
    color: var(--text);
  }
  header a { text-decoration: none; color: inherit; }
  .logo { display: flex; align-items: center; gap: 6px; letter-spacing: -0.5px; }
  .logo-badge {
    background: var(--accent);
    color: #fff;
    padding: 2px 8px;
    border-radius: 6px;
    font-size: 14px;
  }
  .card {
    background: var(--card);
    padding: 14px;
    margin: 12px 12px;
    border-radius: 14px;
    border: 1px solid var(--border);
  }
  input, select, textarea {
    width: 100%;
    padding: 11px 14px;
    margin: 6px 0;
    background: #121212;
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 10px;
    font-size: 15px;
    outline: none;
  }
  input:focus { border-color: var(--accent); }
  button, .btn {
    background: var(--accent);
    color: #fff;
    padding: 10px 18px;
    border: none;
    border-radius: 20px;
    font-size: 14px;
    font-weight: 600;
    cursor: pointer;
    margin-top: 6px;
    display: inline-block;
    text-decoration: none;
  }
  button:active { background: var(--accent-hover); transform: scale(0.98); }
  video {
    width: 100%;
    border-radius: 12px;
    background: #000;
    display: block;
    margin-bottom: 10px;
  }
  a { color: #3ea6ff; text-decoration: none; font-weight: 500; }
  .search-form { display:flex; gap:8px; margin:12px 12px 0; }
  .search-form input { margin:0; flex:1; border-radius:20px; padding:10px 16px; }
  .search-form button { margin:0; padding:10px 18px; }
  .chips { display:flex; gap:8px; overflow-x:auto; padding:10px 12px; scrollbar-width:none; }
  .chips::-webkit-scrollbar { display:none; }
  .chip {
    background:#272727; color:#f1f1f1; padding:7px 14px; border-radius:16px;
    font-size:13px; white-space:nowrap; border:1px solid #333;
  }
  .chip.active { background:#f1f1f1; color:#0f0f0f; font-weight:600; }
  .comments { margin-top:12px; padding-top:10px; border-top:1px solid var(--border); }
  .comment-item { background:#161616; padding:8px 12px; border-radius:8px; margin-top:6px; font-size:13px; }
  .comment-item b { color:#3ea6ff; }
  .comment-form { display:flex; gap:6px; margin-top:8px; }
  .comment-form input { margin:0; flex:1; padding:8px 12px; font-size:13px; border-radius:16px; }
  .comment-form button { margin:0; padding:8px 14px; font-size:13px; }
  .bnav{position:fixed;bottom:0;left:0;right:0;background:#0f0f0f;border-top:1px solid #2c2c2c;display:flex;justify-content:space-around;padding:8px 0;z-index:999}
  .bnav a{color:#aaa;text-decoration:none;font-size:11px;display:flex;flex-direction:column;align-items:center}
  .bnav a span{font-size:18px}
</style>
</head>
<body>
<header>
  <a href="/" class="logo"><span class="logo-badge">▶</span> MyTube</a>
  {% if user %}
    <span style="font-size:13px; color:var(--muted);"><a href="/channel/{{user}}" style="color:#fff; text-decoration:none;">@{{user}}</a></span>
  {% endif %}
</header>
<div class="card">
{% if user %}
  <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
    <span>Welcome <b>{{user}}</b></span>
    <div>
      <a href="/profile" class="btn" style="background:#2c2c2c; margin:0 4px 0 0; padding:6px 14px;">Profile</a>
      <a href="/logout" class="btn" style="background:#2c2c2c; margin:0; padding:6px 14px;">Logout</a>
    </div>
  </div>
<form action="/upload" method="post" enctype="multipart/form-data">
<h3>Upload Video</h3>
<input name="title" placeholder="Video title" required>
<select name="category">
  <option value="Vlog">Vlog</option>
  <option value="Shorts">Shorts</option>
  <option value="Gaming">Gaming</option>
  <option value="Music">Music</option>
  <option value="Study">Study</option>
  <option value="Comedy">Comedy</option>
</select>
<textarea name="description" rows="2" placeholder="Video description (optional)..."></textarea>
<label style="font-size:13px; color:#aaa; display:block; margin-top:6px;">Thumbnail Image (optional)</label>
<input type="file" name="thumbnail" accept="image/*">
<label style="font-size:13px; color:#aaa; display:block; margin-top:6px;">Video File (.mp4)</label>
<input type="file" name="video" accept="video/*" required>
<button>Upload</button>
</form>
{% else %}
<h3>Signup</h3>
<form action="/signup" method="post">
<input name="username" placeholder="Username" required>
<input name="password" type="password" placeholder="Password" required>
<button>Create Account</button>
</form>
<h3>Login</h3>
<form action="/login" method="post">
<input name="username" placeholder="Username" required>
<input name="password" type="password" placeholder="Password" required>
<button>Login</button>
</form>
{% endif %}
</div>

<form class="search-form" method="GET" action="/">
  <input type="text" name="q" placeholder="Search videos..." value="{{ q or '' }}">
  <button type="submit">Search</button>
</form>
<div class="chips">
  <a href="/liked" class="chip" style="background:#272727;color:#fff;border:1px solid #444;">👍 Liked</a>
  <a href="/saved" class="chip" style="background:#272727;color:#fff;border:1px solid #444;">🔖 Saved</a>
  <a href="/history" class="chip" style="background:#272727;color:#fff;border:1px solid #444;">🕒 History</a>
  <a href="/subscriptions" class="chip" style="background:#3ea6ff; color:#0f0f0f; font-weight:600; border:none;">📺 Subs</a>
  <a href="/shorts" class="chip" style="background:#ff0033; color:#fff; font-weight:600; border:none;">⚡ Shorts</a>
  {% for cat in ['All', 'Vlog', 'Gaming', 'Music', 'Study', 'Comedy'] %}
    <a href="/?cat={{cat}}{% if q %}&q={{q}}{% endif %}" class="chip {% if (active_cat or 'All') == cat %}active{% endif %}">{{cat}}</a>
  {% endfor %}
</div>

<h2 style="margin:15px">Videos</h2>
{% for v in videos %}
<div class="card">
<video controls preload="metadata" {% if v[6] %}poster="{{media_url(v[6])}}"{% endif %}><source src="{{media_url(v[2])}}"></video>
<h3><a href="/watch/{{v[0]}}" style="color:inherit; text-decoration:none;">{{v[1]}}</a></h3>
<div style="font-size:12px; color:#aaa; margin:2px 0 6px;">{{v[8]}} views • <a href="/watch/{{v[0]}}">Watch Full →</a></div>
{% if v[7] %}<p style="color:#aaa; font-size:14px; margin:6px 0 10px;">{{v[7]}}</p>{% endif %}
<p>Channel: <a href="/channel/{{v[3]}}" style="color:#3ea6ff; text-decoration:none;">{{v[3]}}</a> | Likes: {{v[4]}}</p>
{% if user %}
<form action="/like/{{v[0]}}" method="post" style="display:inline;"><button>👍 Like</button></form>
<form action="/subscribe/{{v[5]}}" method="post" style="display:inline;"><button>Subscribe</button></form>
{% endif %}
{% if user == v[3] %}
<form method="POST" action="/delete/{{v[0]}}" style="display:inline;" onsubmit="return confirm('Delete this video?');">
  <button type="submit" style="background:#3a3a3a; margin-left:6px;">🗑 Delete</button>
</form>
{% endif %}
<div class="comments">
  <div style="font-size:13px; color:#aaa; margin-bottom:4px;">Comments ({{ comments_map.get(v[0], [])|length }})</div>
  {% for cm in comments_map.get(v[0], []) %}
    <div class="comment-item"><b>@{{cm[0]}}</b> {{cm[1]}}</div>
  {% endfor %}
  {% if user %}
  <form class="comment-form" method="POST" action="/comment/{{v[0]}}">
    <input type="text" name="text" placeholder="Add a comment..." required>
    <button type="submit">Post</button>
  </form>
  {% endif %}
</div>
</div>
{% endfor %}
<nav class="bnav"><a href="/"><span>🏠</span>Home</a><a href="/shorts"><span>⚡</span>Shorts</a><a href="/subscriptions"><span>📺</span>Subs</a><a href="/history"><span>🕒</span>History</a><a href="/saved"><span>🔖</span>Saved</a></nav>
</body>
</html>
"""

def uid():
    with db() as c:
        r = c.execute("SELECT id FROM users WHERE username=?", (session.get("user"),)).fetchone()
    if r:
        session["uid"] = r[0]
        return r[0]
    return None

@app.route("/")
def home():
    uid()
    q = request.args.get("q", "").strip()
    active_cat = request.args.get("cat", "All").strip()
    with db() as c:
        videos = c.execute("""
        SELECT v.id, v.title, v.filename, u.username,
           (SELECT COUNT(*) FROM likes WHERE video_id=v.id),
           v.user_id, COALESCE(v.thumbnail, ''), COALESCE(v.description, ''), COALESCE(v.views, 0)
           FROM videos v JOIN users u ON v.user_id=u.id
           WHERE (? = '' OR v.title LIKE '%' || ? || '%')
             AND (? = 'All' OR v.category = ?)
           ORDER BY v.id DESC
        """, (q, q, active_cat, active_cat)).fetchall()
        cm_rows = c.execute("SELECT cm.video_id, u.username, cm.text FROM comments cm JOIN users u ON cm.user_id=u.id ORDER BY cm.id ASC").fetchall()
    comments_map = {}
    for vid, uname, ctext in cm_rows:
        comments_map.setdefault(vid, []).append((uname, ctext))
    return render_template_string(HTML, comments_map=comments_map, q=q, active_cat=active_cat, user=session.get("user"), videos=videos)

@app.route("/signup", methods=["POST"])
def signup():
    username = request.form["username"].strip()
    password = request.form["password"]
    if len(username) < 3 or len(password) < 6:
        return "Username minimum 3 aur password minimum 6 characters"
    try:
        with db() as c:
            cur = c.execute("INSERT INTO users(username,password) VALUES(?,?)", (username, generate_password_hash(password)))
            session.permanent = True
            session["uid"] = cur.lastrowid
        session["user"] = username
    except sqlite3.IntegrityError:
        return "Username already exists"
    return redirect("/")

@app.route("/login", methods=["POST"])
def login():
    with db() as c:
        u = c.execute("SELECT id, username, password FROM users WHERE username=?", (request.form["username"].strip(),)).fetchone()
    if u and check_password_hash(u[2], request.form["password"]):
        session.permanent = True
        session["uid"] = u[0]
        session["user"] = u[1]
        return redirect("/")
    return "Incorrect username or password"

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

@app.route("/upload", methods=["POST"])
def upload():
    user_id = uid()
    if not user_id:
        return redirect("/")
    f = request.files.get("video")
    thumb = request.files.get("thumbnail")
    title = request.form.get("title", "").strip()
    category = request.form.get("category", "All").strip() or "All"
    description = request.form.get("description", "").strip()
    if not f or not f.filename or not title:
        return "Select video and enter title"
    ext = os.path.splitext(secure_filename(f.filename))[1].lower()
    if ext not in [".mp4", ".webm", ".mov"]:
        return "Only MP4, WEBM and MOV allowed"
    video_val = upload_to_cloud(f, resource_type="video")
    thumb_val = ""
    if thumb and thumb.filename:
        thumb_val = upload_to_cloud(thumb, resource_type="image")
    with db() as c:
        c.execute(
            "INSERT INTO videos(title, filename, user_id, category, thumbnail, description) VALUES(?,?,?,?,?,?)",
            (title, video_val, user_id, category, thumb_val, description)
        )
    return redirect("/")

@app.route("/like/<int:vid>", methods=["GET", "POST"])
def like(vid):
    user_id = uid()
    if user_id:
        with db() as c:
            c.execute("INSERT OR IGNORE INTO likes VALUES(?,?)", (user_id, vid))
    return redirect(request.referrer or "/")

@app.route("/subscribe/<int:cid>", methods=["GET", "POST"])
@app.route("/sub/<int:cid>", methods=["GET", "POST"])
def subscribe(cid):
    user_id = uid()
    if user_id and user_id != cid:
        with db() as c:
            c.execute("INSERT OR IGNORE INTO subs VALUES(?,?)", (user_id, cid))
    return redirect(request.referrer or "/")

@app.route("/profile")
def profile():
    user_id = uid()
    if not user_id:
        return redirect("/")
    with db() as c:
        n = c.execute("SELECT COUNT(*) FROM videos WHERE user_id=?", (user_id,)).fetchone()[0]
        s = c.execute("SELECT COUNT(*) FROM subs WHERE channel_id=?", (user_id,)).fetchone()[0]
    return f"<h1>MyTube Profile</h1><h2>{session['user']}</h2><p>Videos: {n}</p><p>Subscribers: {s}</p><a href='/'>Home</a>"

@app.route("/uploads/<name>")
def play(name):
    return send_from_directory("uploads", name)

@app.route("/comment/<int:vid>", methods=["POST"])
def add_comment(vid):
    user_id = uid()
    if not user_id:
        return redirect("/")
    text = request.form.get("text", "").strip()
    if text:
        with db() as c:
            c.execute("INSERT INTO comments(video_id, user_id, text) VALUES(?,?,?)", (vid, user_id, text))
    return redirect(request.referrer or "/")

WATCH_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{{v[1]}} - MyTube</title>
<style>
  body { background:#0f0f0f; color:#f1f1f1; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif; margin:0; padding-bottom:68px; }
  header { position:sticky; top:0; background:rgba(15,15,15,0.95); padding:12px 16px; border-bottom:1px solid #2c2c2c; display:flex; align-items:center; justify-content:space-between; }
  header a { color:#f1f1f1; text-decoration:none; font-weight:700; font-size:18px; }
  .logo-badge { background:#ff0033; color:#fff; padding:2px 8px; border-radius:6px; font-size:13px; margin-right:4px; }
  .wrap { padding:12px; max-width:800px; margin:0 auto; }
  video { width:100%; border-radius:12px; background:#000; display:block; }
  .card { background:#1f1f1f; border:1px solid #2c2c2c; border-radius:14px; padding:14px; margin-top:12px; }
  .btn { background:#ff0033; color:#fff; padding:8px 16px; border:none; border-radius:20px; font-size:14px; font-weight:600; text-decoration:none; display:inline-block; cursor:pointer; }
  .btn-dark { background:#2c2c2c; }
  .comment-item { background:#161616; padding:8px 12px; border-radius:8px; margin-top:6px; font-size:13px; }
  .comment-item b { color:#3ea6ff; }
  form.cform { display:flex; gap:6px; margin-top:10px; }
  form.cform input { flex:1; background:#121212; color:#fff; border:1px solid #2c2c2c; border-radius:16px; padding:9px 14px; outline:none; }
  .bnav{position:fixed;bottom:0;left:0;right:0;background:#0f0f0f;border-top:1px solid #2c2c2c;display:flex;justify-content:space-around;padding:8px 0;z-index:999}
  .bnav a{color:#aaa;text-decoration:none;font-size:11px;display:flex;flex-direction:column;align-items:center}
  .bnav a span{font-size:18px}
</style>
</head>
<body>
<header>
  <a href="/"><span class="logo-badge">▶</span> MyTube</a>
  <a href="/" class="btn btn-dark" style="padding:5px 12px; font-size:13px;">← Back</a>
</header>
<div class="wrap">
  <video controls autoplay {% if v[5] %}poster="{{media_url(v[5])}}"{% endif %} src="{{media_url(v[2])}}"></video>
  <div class="card">
    <h2 style="margin:0 0 6px; font-size:19px;">{{v[1]}}</h2>
    <div style="color:#aaa; font-size:13px; margin-bottom:10px;">
      Channel: <b style="color:#fff;">@{{v[3]}}</b> • {{v[7]}} views • {{v[4]}} likes
    </div>
    {% if v[6] %}
      <p style="color:#ddd; font-size:14px; margin:8px 0 12px; line-height:1.4;">{{v[6]}}</p>
    {% endif %}
    <div style="display:flex; gap:8px; flex-wrap:wrap;">
      <a href="/like/{{v[0]}}" class="btn">👍 Like ({{v[4]}})</a>
      <a href="/save/{{v[0]}}" class="btn btn-dark">🔖 Save</a>
      {% if user == v[3] %}<a href="/edit/{{v[0]}}" class="btn btn-dark">✏️ Edit</a>{% endif %}
      <a href="/sub/{{v[8]}}" class="btn btn-dark">Subscribe</a>
      <button type="button" onclick="shareVid()" class="btn btn-dark" id="shareBtn">🔗 Share</button>
      <script>function shareVid(){const u=window.location.href;if(navigator.clipboard){navigator.clipboard.writeText(u).then(()=>{document.getElementById("shareBtn").innerText="✅ Copied!";setTimeout(()=>document.getElementById("shareBtn").innerText="🔗 Share",2000)});}else{prompt("Copy this link:",u);}}</script>
    </div>
  </div>
  <div class="card">
    <h3 style="margin:0 0 8px; font-size:15px;">Comments ({{comments|length}})</h3>
    {% for cm in comments %}
      <div class="comment-item"><b>@{{cm[0]}}</b> {{cm[1]}}</div>
    {% endfor %}
    {% if user %}
    <form class="cform" method="POST" action="/comment/{{v[0]}}">
      <input type="text" name="text" placeholder="Add a comment..." required>
      <button type="submit" class="btn">Post</button>
    </form>
    {% endif %}
  </div>
</div>
<nav class="bnav"><a href="/"><span>🏠</span>Home</a><a href="/shorts"><span>⚡</span>Shorts</a><a href="/subscriptions"><span>📺</span>Subs</a><a href="/history"><span>🕒</span>History</a><a href="/saved"><span>🔖</span>Saved</a></nav>
</body>
</html>"""

@app.route("/watch/<int:vid>")
def watch(vid):
    user_id = uid()
    with db() as c:
        c.execute("UPDATE videos SET views = COALESCE(views, 0) + 1 WHERE id=?", (vid,))
        if user_id:
            c.execute("DELETE FROM history WHERE user_id=? AND video_id=?", (user_id, vid))
            c.execute("INSERT INTO history(user_id, video_id) VALUES(?,?)", (user_id, vid))
        v = c.execute("""
            SELECT v.id, v.title, v.filename, u.username,
                   (SELECT COUNT(*) FROM likes WHERE video_id=v.id),
                   COALESCE(v.thumbnail, ''), COALESCE(v.description, ''),
                   COALESCE(v.views, 0), v.user_id
            FROM videos v JOIN users u ON v.user_id=u.id
            WHERE v.id=?
        """, (vid,)).fetchone()
        if not v:
            return redirect("/")
        comments = c.execute(
            "SELECT u.username, cm.text FROM comments cm JOIN users u ON cm.user_id=u.id WHERE cm.video_id=? ORDER BY cm.id ASC",
            (vid,)
        ).fetchall()
    return render_template_string(WATCH_HTML, v=v, comments=comments, user=session.get("user"))

@app.route("/delete/<int:vid>", methods=["POST"])
def delete_video(vid):
    user_id = uid()
    if not user_id:
        return redirect("/")
    with db() as c:
        row = c.execute("SELECT filename, COALESCE(thumbnail, ''), user_id FROM videos WHERE id=?", (vid,)).fetchone()
        if not row or row[2] != user_id:
            return redirect("/")
        fname, tname = row[0], row[1]
        c.execute("DELETE FROM likes WHERE video_id=?", (vid,))
        c.execute("DELETE FROM comments WHERE video_id=?", (vid,))
        c.execute("DELETE FROM videos WHERE id=?", (vid,))
    for f_del in (fname, tname):
        if f_del and not f_del.startswith("http"):
            fpath = os.path.join("uploads", f_del)
            if os.path.exists(fpath):
                try:
                    os.remove(fpath)
                except Exception:
                    pass
    return redirect("/")

SHORTS_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>MyTube Shorts</title>
<style>
  * { box-sizing:border-box; margin:0; padding:0; }
  body { background:#000; color:#fff; font-family:sans-serif; overflow:hidden; padding-bottom:68px; }
  .top-bar { position:fixed; top:0; left:0; right:0; z-index:20; display:flex; justify-content:space-between; padding:12px 16px; }
  .top-bar a { color:#fff; text-decoration:none; font-weight:700; background:rgba(30,30,30,0.75); padding:6px 14px; border-radius:20px; }
  .feed { height:100vh; overflow-y:scroll; scroll-snap-type:y mandatory; scrollbar-width:none; }
  .short-item { position:relative; height:100vh; width:100vw; scroll-snap-align:start; background:#000; }
  .short-item video { height:100%; width:100%; object-fit:cover; }
  .overlay { position:absolute; bottom:84px; left:14px; right:72px; z-index:10; text-shadow:0 1px 6px #000; }
  .actions { position:absolute; bottom:88px; right:12px; z-index:10; display:flex; flex-direction:column; gap:12px; align-items:center; }
  .act-btn { background:rgba(30,30,30,0.75); color:#fff; text-decoration:none; width:44px; height:44px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-size:18px; }
  .bnav{position:fixed;bottom:0;left:0;right:0;background:#0f0f0f;border-top:1px solid #2c2c2c;display:flex;justify-content:space-around;padding:8px 0;z-index:999}
  .bnav a{color:#aaa;text-decoration:none;font-size:11px;display:flex;flex-direction:column;align-items:center}
  .bnav a span{font-size:18px}
</style>
</head>
<body>
<div class="top-bar"><a href="/">← Home</a><span style="font-weight:700;">⚡ Shorts</span></div>
<div class="feed">
  {% for s in shorts %}
  <div class="short-item">
    <video src="{{media_url(s[2])}}" {% if s[5] %}poster="{{media_url(s[5])}}"{% endif %} loop controls playsinline></video>
    <div class="overlay"><b>@{{s[3]}}</b><h3>{{s[1]}}</h3>{% if s[6] %}<p>{{s[6]}}</p>{% endif %}</div>
    <div class="actions">
      <a href="/like/{{s[0]}}" class="act-btn">👍</a><small>{{s[4]}}</small>
      <a href="/watch/{{s[0]}}" class="act-btn">💬</a><small>Watch</small>
    </div>
  </div>
  {% endfor %}
</div>
<nav class="bnav"><a href="/"><span>🏠</span>Home</a><a href="/shorts"><span>⚡</span>Shorts</a><a href="/subscriptions"><span>📺</span>Subs</a><a href="/history"><span>🕒</span>History</a><a href="/saved"><span>🔖</span>Saved</a></nav>
</body>
</html>"""

@app.route("/shorts")
def shorts_feed():
    with db() as c:
        shorts = c.execute("SELECT v.id, v.title, v.filename, u.username, (SELECT COUNT(*) FROM likes WHERE video_id=v.id), COALESCE(v.thumbnail, ''), COALESCE(v.description, '') FROM videos v JOIN users u ON v.user_id=u.id WHERE v.category='Shorts' ORDER BY v.id DESC").fetchall()
        if not shorts:
            shorts = c.execute("SELECT v.id, v.title, v.filename, u.username, (SELECT COUNT(*) FROM likes WHERE video_id=v.id), COALESCE(v.thumbnail, ''), COALESCE(v.description, '') FROM videos v JOIN users u ON v.user_id=u.id ORDER BY v.id DESC").fetchall()
    return render_template_string(SHORTS_HTML, shorts=shorts)

CHANNEL_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>@{{uname}} - MyTube</title>
<style>
  body { background:#0f0f0f; color:#f1f1f1; font-family:sans-serif; margin:0; padding-bottom:68px; }
  header { position:sticky; top:0; background:#0f0f0f; padding:12px 16px; border-bottom:1px solid #2c2c2c; display:flex; justify-content:space-between; align-items:center; }
  header a { color:#fff; text-decoration:none; font-weight:700; }
  .banner { background:linear-gradient(135deg, #ff0033, #3a0010); padding:24px 16px; display:flex; align-items:center; gap:14px; }
  .avatar { width:64px; height:64px; border-radius:50%; background:#1f1f1f; display:flex; align-items:center; justify-content:center; font-size:26px; font-weight:700; border:2px solid #fff; }
  .stats { font-size:13px; color:#ddd; margin-top:4px; }
  .wrap { padding:12px; max-width:800px; margin:0 auto; }
  .card { background:#1f1f1f; border:1px solid #2c2c2c; border-radius:12px; padding:12px; margin-bottom:12px; }
  .card video { width:100%; border-radius:8px; background:#000; }
  .btn { background:#ff0033; color:#fff; padding:6px 14px; border-radius:18px; text-decoration:none; font-size:13px; font-weight:600; display:inline-block; margin-top:8px; }
  .bnav{position:fixed;bottom:0;left:0;right:0;background:#0f0f0f;border-top:1px solid #2c2c2c;display:flex;justify-content:space-around;padding:8px 0;z-index:999}
  .bnav a{color:#aaa;text-decoration:none;font-size:11px;display:flex;flex-direction:column;align-items:center}
  .bnav a span{font-size:18px}
</style>
</head>
<body>
<header>
  <a href="/">← MyTube</a>
  <span>@{{uname}}</span>
</header>
<div class="banner">
  {% if avatar %}<img src="{{media_url(avatar)}}" class="avatar" style="object-fit:cover;padding:0;">{% else %}<div class="avatar">{{uname[0]|upper}}</div>{% endif %}
  <div>
    <h2 style="margin:0;">@{{uname}}</h2>
    <div class="stats">{{subs}} subscribers • {{videos|length}} videos • {{total_views}} total views</div>
    {% if bio %}<div style="font-size:13px;color:#eee;margin-top:6px;">{{bio}}</div>{% endif %}
    <a href="/sub/{{ch_id}}" class="btn">Subscribe</a>
    {% if user == uname %}<a href="/edit_channel" class="btn" style="background:#2c2c2c;margin-left:6px;">⚙️ Edit Channel</a>{% endif %}
  </div>
</div>
<div class="wrap">
  <h3 style="margin:8px 0 12px;">Uploads</h3>
  {% for v in videos %}
  <div class="card">
    <video controls {% if v[4] %}poster="{{media_url(v[4])}}"{% endif %} src="{{media_url(v[2])}}"></video>
    <h3 style="margin:8px 0 4px;"><a href="/watch/{{v[0]}}" style="color:#fff; text-decoration:none;">{{v[1]}}</a></h3>
    <div style="font-size:12px; color:#aaa;">{{v[5]}} views • {{v[3]}} likes</div>
  </div>
  {% else %}
  <p style="color:#aaa;">Abhi is channel par koi video nahi hai.</p>
  {% endfor %}
</div>
<nav class="bnav"><a href="/"><span>🏠</span>Home</a><a href="/shorts"><span>⚡</span>Shorts</a><a href="/subscriptions"><span>📺</span>Subs</a><a href="/history"><span>🕒</span>History</a><a href="/saved"><span>🔖</span>Saved</a></nav>
</body>
</html>"""

@app.route("/channel/<uname>")
def channel_page(uname):
    with db() as c:
        u = c.execute("SELECT id, username, COALESCE(bio,''), COALESCE(avatar,'') FROM users WHERE username=?", (uname,)).fetchone()
        if not u:
            return redirect("/")
        ch_id = u[0]
        subs = c.execute("SELECT COUNT(*) FROM subs WHERE channel_id=?", (ch_id,)).fetchone()[0]
        videos = c.execute("""
            SELECT v.id, v.title, v.filename,
                   (SELECT COUNT(*) FROM likes WHERE video_id=v.id),
                   COALESCE(v.thumbnail, ''), COALESCE(v.views, 0)
            FROM videos v WHERE v.user_id=? ORDER BY v.id DESC
        """, (ch_id,)).fetchall()
        total_views = sum(v[5] for v in videos)
    return render_template_string(CHANNEL_HTML, ch_id=ch_id, uname=u[1], bio=u[2], avatar=u[3], user=session.get("user"), subs=subs, videos=videos, total_views=total_views)

SUBS_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Subscriptions - MyTube</title>
<style>
  body { background:#0f0f0f; color:#f1f1f1; font-family:sans-serif; margin:0; padding-bottom:68px; }
  header { position:sticky; top:0; background:#0f0f0f; padding:12px 16px; border-bottom:1px solid #2c2c2c; display:flex; justify-content:space-between; align-items:center; }
  header a { color:#fff; text-decoration:none; font-weight:700; }
  .wrap { padding:12px; max-width:800px; margin:0 auto; }
  .card { background:#1f1f1f; border:1px solid #2c2c2c; border-radius:12px; padding:12px; margin-bottom:12px; }
  .card video { width:100%; border-radius:8px; background:#000; }
  .empty { text-align:center; padding:40px 20px; color:#aaa; }
  .btn { background:#ff0033; color:#fff; padding:8px 18px; border-radius:20px; text-decoration:none; font-size:14px; font-weight:600; display:inline-block; margin-top:12px; }
  .bnav{position:fixed;bottom:0;left:0;right:0;background:#0f0f0f;border-top:1px solid #2c2c2c;display:flex;justify-content:space-around;padding:8px 0;z-index:999}
  .bnav a{color:#aaa;text-decoration:none;font-size:11px;display:flex;flex-direction:column;align-items:center}
  .bnav a span{font-size:18px}
</style>
</head>
<body>
<header>
  <a href="/">← MyTube</a>
  <span style="font-weight:700;">📺 Subscriptions</span>
</header>
<div class="wrap">
  {% if not logged_in %}
    <div class="empty">
      <div style="font-size:36px;">🔒</div>
      <p>Apne subscribed channels ke videos dekhne ke liye pehle login karo.</p>
      <a href="/" class="btn">Login / Signup</a>
    </div>
  {% elif videos %}
    {% for v in videos %}
    <div class="card">
      <video controls {% if v[4] %}poster="{{media_url(v[4])}}"{% endif %} src="{{media_url(v[2])}}"></video>
      <h3 style="margin:8px 0 4px;"><a href="/watch/{{v[0]}}" style="color:#fff; text-decoration:none;">{{v[1]}}</a></h3>
      <div style="font-size:12px; color:#aaa;">
        <a href="/channel/{{v[3]}}" style="color:#3ea6ff; text-decoration:none;">@{{v[3]}}</a> • {{v[5]}} views • {{v[6]}} likes
      </div>
    </div>
    {% endfor %}
  {% else %}
    <div class="empty">
      <div style="font-size:36px;">📺</div>
      <p>Abhi tumne kisi channel ko subscribe nahi kiya hai ya unhone koi video upload nahi kiya hai.</p>
      <a href="/" class="btn">Explore Videos</a>
    </div>
  {% endif %}
</div>
<nav class="bnav"><a href="/"><span>🏠</span>Home</a><a href="/shorts"><span>⚡</span>Shorts</a><a href="/subscriptions"><span>📺</span>Subs</a><a href="/history"><span>🕒</span>History</a><a href="/saved"><span>🔖</span>Saved</a></nav>
</body>
</html>"""

@app.route("/subscriptions")
def subscriptions_feed():
    user_id = uid()
    if not user_id:
        return render_template_string(SUBS_HTML, logged_in=False, videos=[])
    with db() as c:
        videos = c.execute("""
            SELECT v.id, v.title, v.filename, u.username,
                   COALESCE(v.thumbnail, ''), COALESCE(v.views, 0),
                   (SELECT COUNT(*) FROM likes WHERE video_id=v.id)
            FROM videos v
            JOIN users u ON v.user_id=u.id
            JOIN subs s ON s.channel_id=v.user_id
            WHERE s.user_id=?
            ORDER BY v.id DESC
        """, (user_id,)).fetchall()
    return render_template_string(SUBS_HTML, logged_in=True, videos=videos)

HISTORY_HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>History</title>
<style>body{background:#0f0f0f;color:#fff;font-family:sans-serif;margin:0;padding-bottom:68px}header{background:#0f0f0f;padding:12px 16px;border-bottom:1px solid #2c2c2c;display:flex;justify-content:space-between;align-items:center}a{color:#3ea6ff;text-decoration:none}.wrap{padding:12px;max-width:800px;margin:auto}.card{background:#1f1f1f;border:1px solid #2c2c2c;border-radius:12px;padding:12px;margin-bottom:12px}video{width:100%;border-radius:8px;background:#000}.btn{background:#2c2c2c;color:#fff;padding:6px 12px;border:none;border-radius:16px}.bnav{position:fixed;bottom:0;left:0;right:0;background:#0f0f0f;border-top:1px solid #2c2c2c;display:flex;justify-content:space-around;padding:8px 0;z-index:999}.bnav a{color:#aaa;text-decoration:none;font-size:11px;display:flex;flex-direction:column;align-items:center}.bnav a span{font-size:18px}</style></head>
<body><header><a href="/" style="color:#fff;font-weight:700">← MyTube</a><b>🕒 History</b>{% if logged_in and videos %}<form method="POST" action="/clear_history"><button class="btn">Clear</button></form>{% endif %}</header>
<div class="wrap">{% if not logged_in %}<p style="text-align:center;color:#aaa">Pehle login karo.</p>{% elif videos %}{% for v in videos %}<div class="card"><video controls {% if v[4] %}poster="{{media_url(v[4])}}"{% endif %} src="{{media_url(v[2])}}"></video><h3 style="margin:8px 0 4px"><a href="/watch/{{v[0]}}" style="color:#fff">{{v[1]}}</a></h3><small style="color:#aaa">@{{v[3]}} • {{v[5]}} views</small></div>{% endfor %}{% else %}<p style="text-align:center;color:#aaa">Watch history abhi khali hai.</p>{% endif %}</div><nav class="bnav"><a href="/"><span>🏠</span>Home</a><a href="/shorts"><span>⚡</span>Shorts</a><a href="/subscriptions"><span>📺</span>Subs</a><a href="/history"><span>🕒</span>History</a><a href="/saved"><span>🔖</span>Saved</a></nav></body></html>"""

@app.route("/history")
def watch_history():
    user_id = uid()
    if not user_id:
        return render_template_string(HISTORY_HTML, logged_in=False, videos=[])
    with db() as c:
        videos = c.execute("SELECT v.id,v.title,v.filename,u.username,COALESCE(v.thumbnail,''),COALESCE(v.views,0) FROM history h JOIN videos v ON h.video_id=v.id JOIN users u ON v.user_id=u.id WHERE h.user_id=? ORDER BY h.id DESC", (user_id,)).fetchall()
    return render_template_string(HISTORY_HTML, logged_in=True, videos=videos)

@app.route("/clear_history", methods=["POST"])
def clear_history():
    user_id = uid()
    if user_id:
        with db() as c:
            c.execute("DELETE FROM history WHERE user_id=?", (user_id,))
    return redirect("/history")

SAVED_HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Saved</title>
<style>body{background:#0f0f0f;color:#fff;font-family:sans-serif;margin:0;padding-bottom:68px}header{background:#0f0f0f;padding:12px 16px;border-bottom:1px solid #2c2c2c;display:flex;justify-content:space-between;align-items:center}a{color:#3ea6ff;text-decoration:none}.wrap{padding:12px;max-width:800px;margin:auto}.card{background:#1f1f1f;border:1px solid #2c2c2c;border-radius:12px;padding:12px;margin-bottom:12px}video{width:100%;border-radius:8px;background:#000}.btn{background:#2c2c2c;color:#fff;padding:6px 12px;border-radius:16px;font-size:12px}.bnav{position:fixed;bottom:0;left:0;right:0;background:#0f0f0f;border-top:1px solid #2c2c2c;display:flex;justify-content:space-around;padding:8px 0;z-index:999}.bnav a{color:#aaa;text-decoration:none;font-size:11px;display:flex;flex-direction:column;align-items:center}.bnav a span{font-size:18px}</style></head>
<body><header><a href="/" style="color:#fff;font-weight:700">← MyTube</a><b>🔖 Watch Later</b></header>
<div class="wrap">{% if not logged_in %}<p style="text-align:center;color:#aaa">Pehle login karo.</p>{% elif videos %}{% for v in videos %}<div class="card"><video controls {% if v[4] %}poster="{{media_url(v[4])}}"{% endif %} src="{{media_url(v[2])}}"></video><h3 style="margin:8px 0 4px"><a href="/watch/{{v[0]}}" style="color:#fff">{{v[1]}}</a></h3><div style="display:flex;justify-content:space-between;align-items:center"><small style="color:#aaa">@{{v[3]}} • {{v[5]}} views</small><a href="/save/{{v[0]}}" class="btn">Remove</a></div></div>{% endfor %}{% else %}<p style="text-align:center;color:#aaa">Abhi koi video save nahi hai.<br>Watch Page par <b>🔖 Save</b> dabao!</p>{% endif %}</div><nav class="bnav"><a href="/"><span>🏠</span>Home</a><a href="/shorts"><span>⚡</span>Shorts</a><a href="/subscriptions"><span>📺</span>Subs</a><a href="/history"><span>🕒</span>History</a><a href="/saved"><span>🔖</span>Saved</a></nav></body></html>"""

@app.route("/save/<int:vid>")
def toggle_save(vid):
    user_id = uid()
    if not user_id:
        return redirect("/")
    with db() as c:
        row = c.execute("SELECT id FROM saved WHERE user_id=? AND video_id=?", (user_id, vid)).fetchone()
        if row:
            c.execute("DELETE FROM saved WHERE id=?", (row[0],))
        else:
            c.execute("INSERT INTO saved(user_id, video_id) VALUES(?,?)", (user_id, vid))
    return redirect(request.referrer or "/saved")

@app.route("/saved")
def saved_videos():
    user_id = uid()
    if not user_id:
        return render_template_string(SAVED_HTML, logged_in=False, videos=[])
    with db() as c:
        videos = c.execute("SELECT v.id,v.title,v.filename,u.username,COALESCE(v.thumbnail,''),COALESCE(v.views,0) FROM saved s JOIN videos v ON s.video_id=v.id JOIN users u ON v.user_id=u.id WHERE s.user_id=? ORDER BY s.id DESC", (user_id,)).fetchall()
    return render_template_string(SAVED_HTML, logged_in=True, videos=videos)

EDIT_HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Edit Video</title>
<style>body{background:#0f0f0f;color:#fff;font-family:sans-serif;margin:0;padding:16px 16px 68px}header{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #2c2c2c;padding-bottom:12px;margin-bottom:16px}a{color:#fff;text-decoration:none;font-weight:700}.card{background:#1f1f1f;border:1px solid #2c2c2c;border-radius:12px;padding:16px;max-width:600px;margin:auto}label{display:block;font-size:13px;color:#aaa;margin:10px 0 4px}input,textarea,select{width:100%;box-sizing:border-box;background:#121212;color:#fff;border:1px solid #333;border-radius:8px;padding:10px;font-size:14px}.btn{background:#ff0033;color:#fff;border:none;border-radius:20px;padding:10px 20px;font-size:14px;font-weight:600;margin-top:14px;width:100%;cursor:pointer}.bnav{position:fixed;bottom:0;left:0;right:0;background:#0f0f0f;border-top:1px solid #2c2c2c;display:flex;justify-content:space-around;padding:8px 0;z-index:999}.bnav a{color:#aaa;text-decoration:none;font-size:11px;display:flex;flex-direction:column;align-items:center}.bnav a span{font-size:18px}</style></head>
<body><header><a href="/watch/{{v[0]}}">← Back</a><b>✏️ Edit Video</b></header>
<div class="card"><form method="POST">
<label>Title</label><input type="text" name="title" value="{{v[1]}}" required>
<label>Description</label><textarea name="description" rows="4">{{v[2]}}</textarea>
<label>Category</label><select name="category">
{% for cat in ['All','Vlog','Shorts','Gaming','Music','Study','Comedy'] %}
<option value="{{cat}}" {% if v[3]==cat %}selected{% endif %}>{{cat}}</option>
{% endfor %}
</select>
<button type="submit" class="btn">Save Changes</button>
</form></div><nav class="bnav"><a href="/"><span>🏠</span>Home</a><a href="/shorts"><span>⚡</span>Shorts</a><a href="/subscriptions"><span>📺</span>Subs</a><a href="/history"><span>🕒</span>History</a><a href="/saved"><span>🔖</span>Saved</a></nav></body></html>"""

@app.route("/edit/<int:vid>", methods=["GET", "POST"])
def edit_video(vid):
    user_id = uid()
    if not user_id:
        return redirect("/")
    with db() as c:
        row = c.execute("SELECT id, title, COALESCE(description,''), COALESCE(category,'All'), user_id FROM videos WHERE id=?", (vid,)).fetchone()
        if not row or row[4] != user_id:
            return redirect("/")
        if request.method == "POST":
            t = request.form.get("title", "").strip()
            d = request.form.get("description", "").strip()
            cat = request.form.get("category", "All").strip()
            if t:
                c.execute("UPDATE videos SET title=?, description=?, category=? WHERE id=?", (t, d, cat, vid))
            return redirect(f"/watch/{vid}")
    return render_template_string(EDIT_HTML, v=row)

LIKED_HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Liked Videos</title>
<style>body{background:#0f0f0f;color:#fff;font-family:sans-serif;margin:0;padding-bottom:68px}header{background:#0f0f0f;padding:12px 16px;border-bottom:1px solid #2c2c2c;display:flex;justify-content:space-between;align-items:center}a{color:#3ea6ff;text-decoration:none}.wrap{padding:12px;max-width:800px;margin:auto}.card{background:#1f1f1f;border:1px solid #2c2c2c;border-radius:12px;padding:12px;margin-bottom:12px}video{width:100%;border-radius:8px;background:#000}.bnav{position:fixed;bottom:0;left:0;right:0;background:#0f0f0f;border-top:1px solid #2c2c2c;display:flex;justify-content:space-around;padding:8px 0;z-index:999}.bnav a{color:#aaa;text-decoration:none;font-size:11px;display:flex;flex-direction:column;align-items:center}.bnav a span{font-size:18px}</style></head>
<body><header><a href="/" style="color:#fff;font-weight:700">← MyTube</a><b>👍 Liked Videos</b></header>
<div class="wrap">{% if not logged_in %}<p style="text-align:center;color:#aaa">Pehle login karo.</p>{% elif videos %}{% for v in videos %}<div class="card"><video controls {% if v[4] %}poster="{{media_url(v[4])}}"{% endif %} src="{{media_url(v[2])}}"></video><h3 style="margin:8px 0 4px"><a href="/watch/{{v[0]}}" style="color:#fff">{{v[1]}}</a></h3><small style="color:#aaa">@{{v[3]}} • {{v[5]}} views</small></div>{% endfor %}{% else %}<p style="text-align:center;color:#aaa">Abhi tumne koi video like nahi kiya hai.</p>{% endif %}</div><nav class="bnav"><a href="/"><span>🏠</span>Home</a><a href="/shorts"><span>⚡</span>Shorts</a><a href="/subscriptions"><span>📺</span>Subs</a><a href="/history"><span>🕒</span>History</a><a href="/saved"><span>🔖</span>Saved</a></nav></body></html>"""

@app.route("/liked")
def liked_videos():
    user_id = uid()
    if not user_id:
        return render_template_string(LIKED_HTML, logged_in=False, videos=[])
    with db() as c:
        videos = c.execute("SELECT v.id,v.title,v.filename,u.username,COALESCE(v.thumbnail,''),COALESCE(v.views,0) FROM likes l JOIN videos v ON l.video_id=v.id JOIN users u ON v.user_id=u.id WHERE l.user_id=? ORDER BY l.rowid DESC", (user_id,)).fetchall()
    return render_template_string(LIKED_HTML, logged_in=True, videos=videos)

EDIT_CH_HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Edit Channel</title>
<style>body{background:#0f0f0f;color:#fff;font-family:sans-serif;margin:0;padding:16px 16px 68px}header{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #2c2c2c;padding-bottom:12px;margin-bottom:16px}a{color:#fff;text-decoration:none;font-weight:700}.card{background:#1f1f1f;border:1px solid #2c2c2c;border-radius:12px;padding:16px;max-width:600px;margin:auto}label{display:block;font-size:13px;color:#aaa;margin:10px 0 4px}input,textarea{width:100%;box-sizing:border-box;background:#121212;color:#fff;border:1px solid #333;border-radius:8px;padding:10px;font-size:14px}.btn{background:#ff0033;color:#fff;border:none;border-radius:20px;padding:10px 20px;font-size:14px;font-weight:600;margin-top:14px;width:100%;cursor:pointer}.bnav{position:fixed;bottom:0;left:0;right:0;background:#0f0f0f;border-top:1px solid #2c2c2c;display:flex;justify-content:space-around;padding:8px 0;z-index:999}.bnav a{color:#aaa;text-decoration:none;font-size:11px;display:flex;flex-direction:column;align-items:center}.bnav a span{font-size:18px}</style></head>
<body><header><a href="/channel/{{uname}}">← Back</a><b>⚙️ Edit Channel</b></header>
<div class="card"><form method="POST" enctype="multipart/form-data">
<label>Profile Photo (DP)</label><input type="file" name="avatar" accept="image/*">
<label>Channel Bio</label><textarea name="bio" rows="3" placeholder="Apne channel ke baare mein likho...">{{bio}}</textarea>
<button type="submit" class="btn">Save Profile</button>
</form></div><nav class="bnav"><a href="/"><span>🏠</span>Home</a><a href="/shorts"><span>⚡</span>Shorts</a><a href="/subscriptions"><span>📺</span>Subs</a><a href="/history"><span>🕒</span>History</a><a href="/saved"><span>🔖</span>Saved</a></nav></body></html>"""

@app.route("/edit_channel", methods=["GET", "POST"])
def edit_channel():
    user_id = uid()
    if not user_id:
        return redirect("/")
    uname = session.get("user", "")
    with db() as c:
        row = c.execute("SELECT COALESCE(bio,''), COALESCE(avatar,'') FROM users WHERE id=?", (user_id,)).fetchone()
        bio, av = (row[0], row[1]) if row else ("", "")
        if request.method == "POST":
            new_bio = request.form.get("bio", "").strip()
            f = request.files.get("avatar")
            if f and f.filename:
                av = upload_to_cloud(f, resource_type="image")
            c.execute("UPDATE users SET bio=?, avatar=? WHERE id=?", (new_bio, av, user_id))
            return redirect(f"/channel/{uname}")
    return render_template_string(EDIT_CH_HTML, uname=uname, bio=bio)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))

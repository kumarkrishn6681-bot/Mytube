from flask import Flask, request, redirect, session, render_template_string
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import sqlite3, os, uuid

app = Flask(__name__)
app.secret_key = "mytube-secret-key"
os.makedirs("uploads", exist_ok=True)

def db():
    return sqlite3.connect("mytube.db")

with db() as c:
    c.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS videos(id INTEGER PRIMARY KEY, title TEXT, filename TEXT, user_id INTEGER)")
    c.execute("CREATE TABLE IF NOT EXISTS likes(user_id INTEGER, video_id INTEGER, UNIQUE(user_id,video_id))")
    c.execute("CREATE TABLE IF NOT EXISTS subs(user_id INTEGER, channel_id INTEGER, UNIQUE(user_id,channel_id))")

HTML = """
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body{background:#111;color:white;font-family:Arial;margin:0}
header{background:#222;padding:20px;color:red;font-size:28px;font-weight:bold}
.card{background:#222;padding:16px;margin:15px;border-radius:12px}
input{padding:12px;margin:6px;background:#333;color:white;border:1px solid #555;border-radius:8px}
button{background:#ff0033;color:white;padding:12px;border:0;border-radius:8px}
video{width:100%;border-radius:10px}
a{color:#ff4466}
</style>
<header>▶ MyTube</header>
<div class="card">
{% if user %}
Welcome {{user}} | <a href="/profile">Profile</a> | <a href="/logout">Logout</a>
<form action="/upload" method="post" enctype="multipart/form-data">
<h3>Upload Video</h3>
<input name="title" placeholder="Video title" required>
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
<h2 style="margin:15px">Videos</h2>
{% for v in videos %}
<div class="card">
<video controls preload="metadata"><source src="/uploads/{{v[2]}}"></video>
<h3>{{v[1]}}</h3>
<p>Channel: {{v[3]}} | Likes: {{v[4]}}</p>
{% if user %}
<form action="/like/{{v[0]}}" method="post"><button>👍 Like</button></form>
<form action="/subscribe/{{v[5]}}" method="post"><button>Subscribe</button></form>
{% endif %}
</div>
{% endfor %}
"""

def uid():
    with db() as c:
        r=c.execute("SELECT id FROM users WHERE username=?",(session.get("user"),)).fetchone()
    return r[0] if r else None

@app.route("/")
def home():
    with db() as c:
        videos=c.execute("""
        SELECT v.id,v.title,v.filename,u.username,
        (SELECT COUNT(*) FROM likes WHERE video_id=v.id),v.user_id
        FROM videos v JOIN users u ON u.id=v.user_id ORDER BY v.id DESC
        """).fetchall()
    return render_template_string(HTML,user=session.get("user"),videos=videos)

@app.route("/signup",methods=["POST"])
def signup():
    username=request.form["username"].strip()
    password=request.form["password"]
    if len(username)<3 or len(password)<6:
        return "Username minimum 3 aur password minimum 6 characters"
    try:
        with db() as c:
            c.execute("INSERT INTO users(username,password) VALUES(?,?)",(username,generate_password_hash(password)))
        session["user"]=username
    except sqlite3.IntegrityError:
        return "Username already exists"
    return redirect("/")

@app.route("/login",methods=["POST"])
def login():
    with db() as c:
        u=c.execute("SELECT username,password FROM users WHERE username=?",(request.form["username"],)).fetchone()
    if u and check_password_hash(u[1],request.form["password"]):
        session["user"]=u[0]
        return redirect("/")
    return "Incorrect username or password"

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

@app.route("/upload",methods=["POST"])
def upload():
    if not uid():
        return redirect("/")
    f=request.files.get("video")
    title=request.form.get("title","").strip()
    if not f or not f.filename or not title:
        return "Select video and enter title"
    ext=os.path.splitext(secure_filename(f.filename))[1].lower()
    if ext not in [".mp4",".webm",".mov"]:
        return "Only MP4, WEBM and MOV allowed"
    name=uuid.uuid4().hex+ext
    f.save(os.path.join("uploads",name))
    with db() as c:
        c.execute("INSERT INTO videos(title,filename,user_id) VALUES(?,?,?)",(title,name,uid()))
    return redirect("/")

@app.route("/like/<int:vid>",methods=["POST"])
def like(vid):
    if uid():
        with db() as c:
            c.execute("INSERT OR IGNORE INTO likes VALUES(?,?)",(uid(),vid))
    return redirect("/")

@app.route("/subscribe/<int:cid>",methods=["POST"])
def subscribe(cid):
    if uid() and uid()!=cid:
        with db() as c:
            c.execute("INSERT OR IGNORE INTO subs VALUES(?,?)",(uid(),cid))
    return redirect("/")

@app.route("/profile")
def profile():
    if not uid():
        return redirect("/")
    with db() as c:
        n=c.execute("SELECT COUNT(*) FROM videos WHERE user_id=?",(uid(),)).fetchone()[0]
        s=c.execute("SELECT COUNT(*) FROM subs WHERE channel_id=?",(uid(),)).fetchone()[0]
    return f"<h1>MyTube Profile</h1><h2>{session['user']}</h2><p>Videos: {n}</p><p>Subscribers: {s}</p><a href='/'>Home</a>"

@app.route("/uploads/<name>")
def play(name):
    return app.send_static_file("../uploads/"+name)

if __name__=="__main__":
    app.run(host="127.0.0.1",port=5000)

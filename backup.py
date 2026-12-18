
from flask import Flask, request, render_template_string, send_from_directory
from werkzeug.utils import secure_filename
import os

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024

os.makedirs("uploads", exist_ok=True)

HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>MyTube</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#0f0f0f;color:white;font-family:Arial}
header{background:#181818;padding:15px;display:flex;
align-items:center;justify-content:space-between;
position:sticky;top:0}
.logo{color:red;font-size:24px;font-weight:bold}
input{padding:10px;border-radius:20px;border:1px solid #444;
background:#222;color:white}
button{padding:10px 15px;border:0;border-radius:20px;
background:#ff0033;color:white;font-weight:bold}
.search{width:45%}
h2{padding:15px}
.card{margin:12px;background:#202020;padding:12px;border-radius:12px}
video{width:100%;border-radius:10px}
.title{font-size:18px;font-weight:bold;margin:10px 0}
.upload{padding:15px;background:#202020;margin:12px;border-radius:12px}
.actions{display:flex;gap:10px;margin-top:10px}
</style>
</head>
<body>

<header>
<div class="logo">▶ MyTube</div>
<input class="search" id="search" placeholder="Search videos...">
</header>

<h2>Home</h2>

<div class="upload">
<h3>Upload Video</h3>
<form method="POST" enctype="multipart/form-data">
<input name="title" placeholder="Video title" required>
<br><br>
<input type="file" name="video" accept="video/*" required>
<br><br>
<button>Upload</button>
</form>
</div>

<h2>Recommended Videos</h2>

<div id="feed">
{% for video in videos %}
<div class="card">
<video controls preload="metadata">
<source src="/uploads/{{ video }}">
</video>
<div class="title">{{ video }}</div>
<div class="actions">
<button onclick="like(this)">👍 Like</button>
<button onclick="subscribe(this)">Subscribe</button>
</div>
</div>
{% endfor %}
</div>

<script>
function like(btn){
btn.innerText = btn.innerText.includes("Liked") ?
"👍 Like" : "👍 Liked";
}
function subscribe(btn){
btn.innerText = btn.innerText.includes("Subscribed") ?
"Subscribe" : "Subscribed ✓";
}
document.getElementById("search").addEventListener("input",function(){
let q=this.value.toLowerCase();
document.querySelectorAll(".card").forEach(card=>{
card.style.display=card.innerText.toLowerCase().includes(q)?"block":"none";
});
});
</script>
</body>
</html>
"""

@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST":
        file = request.files.get("video")
        title = secure_filename(request.form.get("title", "video"))

        if file and file.filename:
            ext = os.path.splitext(file.filename)[1].lower()
            if ext in [".mp4", ".webm", ".mov"]:
                file.save(os.path.join("uploads", title + ext))

    videos = sorted(os.listdir("uploads"), reverse=True)
    return render_template_string(HTML, videos=videos)

@app.route("/uploads/<name>")
def play(name):
    return send_from_directory("uploads", name)

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
py

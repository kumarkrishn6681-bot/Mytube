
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
body {
 background:#111;color:white;
 font-family:Arial;margin:0;
}
header {
 background:#202020;padding:18px;
 font-size:25px;font-weight:bold;
 color:#ff3333;
}
form {padding:15px}
button {
 background:red;color:white;
 padding:12px;border:0;border-radius:8px;
}
video {width:100%;border-radius:12px}
.card {padding:12px;margin:10px;background:#222;border-radius:12px}
</style>
</head>
<body>

<header>▶ MyTube</header>

<form method="POST" enctype="multipart/form-data">
<h3>Upload your video</h3>
<input type="file" name="video" accept="video/*" required>
<br><br>
<button>Upload Video</button>
</form>

<h3 style="padding:15px">Latest Videos</h3>

{% for video in videos %}
<div class="card">
<video controls preload="metadata">
<source src="/uploads/{{ video }}">
</video>
<p>{{ video }}</p>
</div>
{% endfor %}

</body>
</html>
"""

@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST":
        file = request.files.get("video")

        if file and file.filename:
            name = secure_filename(file.filename)

            if name.lower().endswith((".mp4", ".webm", ".mov")):
                file.save(os.path.join("uploads", name))

    videos = sorted(os.listdir("uploads"), reverse=True)
    return render_template_string(HTML, videos=videos)

@app.route("/uploads/<name>")
def play(name):
    return send_from_directory("uploads", name)

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)0

import ipaddress, os, shutil, socket, tempfile
from urllib.parse import urlparse

from flask import Flask, jsonify, render_template_string, request, send_file
import yt_dlp

app = Flask(__name__)

PAGE = open(os.path.join(os.path.dirname(__file__), "page.html"), encoding="utf-8").read()


def safe_url(url):
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise ValueError("Enlace no válido")
    for info in socket.getaddrinfo(p.hostname, None):
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ValueError("Dirección no permitida")
    return url


@app.get("/")
def index():
    return render_template_string(PAGE)


@app.get("/api/info")
def info():
    try:
        url = safe_url(request.args.get("url", ""))
        with yt_dlp.YoutubeDL({"quiet": True, "noplaylist": True}) as y:
            d = y.extract_info(url, download=False)
        hs = sorted({f["height"] for f in d.get("formats", []) if f.get("height")}, reverse=True)
        return jsonify(title=d.get("title", ""), heights=hs)
    except Exception as e:
        return jsonify(error=str(e)[:300]), 400


@app.get("/api/download")
def download():
    q = request.args.get("q", "best")
    tmp = tempfile.mkdtemp()
    try:
        url = safe_url(request.args.get("url", ""))
        o = {"outtmpl": f"{tmp}/%(title).100B.%(ext)s", "noplaylist": True, "quiet": True,
             "merge_output_format": "mp4", "max_filesize": 2 * 1024**3}
        if q == "audio":
            o["format"] = "bestaudio/best"
            o["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}]
        elif q.isdigit():
            o["format"] = f"bestvideo[height<={q}]+bestaudio/best[height<={q}]/best"
        else:
            o["format"] = "bestvideo+bestaudio/best"
        with yt_dlp.YoutubeDL(o) as y:
            y.download([url])
        path = os.path.join(tmp, os.listdir(tmp)[0])
        resp = send_file(path, as_attachment=True)
        resp.call_on_close(lambda: shutil.rmtree(tmp, ignore_errors=True))
        return resp
    except Exception as e:
        shutil.rmtree(tmp, ignore_errors=True)
        return f"Error: {str(e)[:300]}", 400


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))

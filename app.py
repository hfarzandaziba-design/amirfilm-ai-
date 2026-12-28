import os
import json
import base64
import uuid
import subprocess
from pathlib import Path
from flask import Flask, request, jsonify, render_template_string, send_from_directory
from PIL import Image, ImageOps
import imageio_ffmpeg

app = Flask(__name__)

VIDEO_DIR = Path("/tmp/amirfilm_videos")
VIDEO_DIR.mkdir(parents=True, exist_ok=True)

HTML = r"""
<!doctype html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AmirFilm AI</title>
<style>
*{box-sizing:border-box} body{margin:0;background:#0b1020;color:#f5f7ff;font-family:Tahoma,Arial,sans-serif}
.wrap{max-width:760px;margin:28px auto;padding:16px}
header{text-align:center;padding:22px 10px}
.logo{font-size:38px} h1{margin:8px 0;font-size:28px} .sub{color:#aab4d0;line-height:1.9}
.panel{background:#151d33;border:1px solid #293653;border-radius:20px;padding:20px;margin:14px 0;box-shadow:0 12px 35px #0004}
label{display:block;margin:12px 0 8px;font-weight:bold}
textarea,select{width:100%;border:1px solid #394866;background:#0d1528;color:#fff;border-radius:12px;padding:14px;font:inherit}
textarea{min-height:120px;resize:vertical}
.actions{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:14px}
button{border:0;border-radius:12px;padding:14px;font:inherit;font-weight:bold;cursor:pointer;background:#7357ff;color:white}
button.secondary{background:#1b9a82} button:disabled{opacity:.55;cursor:wait}
.note{font-size:13px;color:#aab4d0;line-height:1.9;margin-top:12px}
#status{margin-top:14px;line-height:1.9;color:#b8c6e8}
.result{margin-top:18px;text-align:center}.result img,.result video{width:100%;border-radius:14px;background:#050914}
a{color:#9bc6ff} footer{text-align:center;color:#8390ad;font-size:12px;padding:20px}
@media(max-width:520px){.actions{grid-template-columns:1fr}.wrap{margin:8px auto}}
</style>
</head>
<body>
<div class="wrap">
<header><div class="logo">🎬</div><h1>AmirFilm AI</h1>
<div class="sub">استودیوی هوش مصنوعی تصویر و ویدئو<br>توضیحت را به فارسی بنویس و نتیجه را بساز.</div></header>
<section class="panel">
<label for="prompt">توضیح صحنه</label>
<textarea id="prompt" placeholder="مثلاً: یک اسب سفید در جنگل سبز می‌دود و نور خورشید از میان درختان می‌تابد."></textarea>
<label for="style">سبک تصویر</label>
<select id="style">
<option value="photorealistic">واقع‌گرایانه و سینمایی</option>
<option value="cartoon">کارتونی</option>
<option value="anime">انیمه</option>
<option value="3D render">سه‌بعدی</option>
<option value="digital painting">نقاشی دیجیتال</option>
</select>
<div class="actions">
<button id="imageBtn" onclick="generate('image')">🎨 ساخت تصویر</button>
<button id="videoBtn" class="secondary" onclick="generate('video')">🎥 ساخت کلیپ متحرک</button>
</div>
<div class="note">نسخه آزمایشی: ساخت تصویر با هوش مصنوعی انجام می‌شود. ساخت کلیپ فعلاً با حرکت سینمایی دوربین روی تصویر تولیدشده انجام می‌شود؛ حرکت واقعی سوژه مثل دویدن اسب هنوز به مدل ویدئوساز جداگانه نیاز دارد.</div>
<div id="status" role="status"></div>
<div class="result" id="result"></div>
</section>
<footer>AmirFilm AI © 2026</footer>
</div>
<script>
async function generate(type){
 const prompt=document.getElementById('prompt').value.trim();
 const style=document.getElementById('style').value;
 const status=document.getElementById('status');
 const result=document.getElementById('result');
 const buttons=[document.getElementById('imageBtn'),document.getElementById('videoBtn')];
 if(!prompt){status.textContent='لطفاً توضیح صحنه را بنویس.';return;}
 buttons.forEach(b=>b.disabled=true); result.innerHTML='';
 status.textContent=type==='video'?'در حال ساخت تصویر و تبدیل آن به کلیپ… ممکن است چند دقیقه طول بکشد.':'در حال ساخت تصویر…';
 try{
  const response=await fetch(type==='video'?'/generate-video':'/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt,style})});
  const data=await response.json();
  if(!response.ok) throw new Error(data.message||'ساخت خروجی ناموفق بود.');
  if(type==='image'){
   result.innerHTML='<img alt="تصویر ساخته‌شده" src="data:image/png;base64,'+data.image+'">';
  }else{
   result.innerHTML='<video controls playsinline autoplay src="'+data.video_url+'"></video><p><a href="'+data.video_url+'" download>دانلود ویدئو</a></p>';
  }
  status.textContent='آماده شد.';
 }catch(e){status.textContent='خطا: '+e.message;}
 finally{buttons.forEach(b=>b.disabled=false);}
}
</script>
</body></html>
"""

def cloudflare_request(model, payload, account_id, api_token, timeout=180):
    import urllib.request
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}"
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=body,
        headers={"Authorization": f"Bearer {api_token}", "Content-Type": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read(), response.headers.get("Content-Type", "")

def translate_prompt(prompt, account_id, api_token):
    messages = [
        {"role": "system", "content":
         "Translate this Persian scene description faithfully into English for an image generator. "
         "Preserve all subjects, species, colors, counts, actions and setting. Do not invent details. "
         "Return only the translation."},
        {"role": "user", "content": prompt}
    ]
    content, _ = cloudflare_request(
        "@cf/meta/llama-3.1-8b-instruct",
        {"messages": messages, "max_tokens": 400, "temperature": 0.2},
        account_id, api_token, timeout=90
    )
    result = json.loads(content.decode("utf-8"))
    translated = result.get("result", {}).get("response", "")
    if not translated.strip():
        raise ValueError("ترجمه توضیحات انجام نشد.")
    return translated.strip()

def make_image(prompt, style):
    account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    api_token = os.environ.get("CLOUDFLARE_API_TOKEN")
    if not account_id or not api_token:
        raise RuntimeError("تنظیمات اتصال Cloudflare در Render کامل نیست.")
    style_map = {
        "photorealistic": "photorealistic, cinematic lighting, professional photography",
        "cartoon": "colorful cartoon illustration",
        "anime": "Japanese anime art style",
        "3D render": "high quality 3D rendered image",
        "digital painting": "detailed digital painting"
    }
    translated = translate_prompt(prompt, account_id, api_token)
    final_prompt = translated + ", " + style_map.get(style, style_map["photorealistic"])
    raw, content_type = cloudflare_request(
        "@cf/black-forest-labs/flux-1-schnell",
        {"prompt": final_prompt},
        account_id, api_token, timeout=180
    )
    if content_type.startswith("image/"):
        return raw
    payload = json.loads(raw.decode("utf-8"))
    encoded = payload.get("result", {}).get("image")
    if not encoded:
        raise RuntimeError("مدل تصویری خروجی نداد.")
    if encoded.startswith("data:"):
        encoded = encoded.split(",", 1)[1]
    return base64.b64decode(encoded)

def render_motion_video(image_bytes, output_path, seconds=5, fps=24, width=720, height=1280):
    import io
    source = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    # Fit image to portrait video canvas, then create a gentle cinematic push-in.
    base = ImageOps.fit(source, (width, height), method=Image.Resampling.LANCZOS)
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    command = [
        ffmpeg, "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{width}x{height}", "-pix_fmt", "rgb24", "-r", str(fps),
        "-i", "-", "-an", "-c:v", "libx264", "-preset", "ultrafast",
        "-crf", "24", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(output_path)
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    total = seconds * fps
    try:
        for i in range(total):
            t = i / max(total - 1, 1)
            zoom = 1.0 + 0.10 * t
            crop_w = int(width / zoom)
            crop_h = int(height / zoom)
            # Gentle horizontal camera drift.
            max_x = max(0, width - crop_w)
            left = int(max_x * t)
            top = (height - crop_h) // 2
            frame = base.crop((left, top, left + crop_w, top + crop_h))
            frame = frame.resize((width, height), Image.Resampling.LANCZOS)
            process.stdin.write(frame.tobytes())
        process.stdin.close()
        error = process.stderr.read().decode("utf-8", "ignore")
        code = process.wait()
        if code != 0:
            raise RuntimeError("ساخت فایل ویدئو ناموفق بود: " + error[-500:])
    except Exception:
        if process.poll() is None:
            process.kill()
        raise

@app.route("/")
def home():
    return render_template_string(HTML)

@app.route("/generate", methods=["POST"])
def generate_image():
    data = request.get_json(silent=True) or {}
    prompt = str(data.get("prompt", "")).strip()
    if not prompt:
        return jsonify(message="توضیحات خالی است."), 400
    try:
        image_bytes = make_image(prompt, data.get("style", "photorealistic"))
        return jsonify(image=base64.b64encode(image_bytes).decode("ascii"))
    except Exception as exc:
        app.logger.exception("Image generation failed")
        return jsonify(message=str(exc) if isinstance(exc, (RuntimeError, ValueError)) else "خطا هنگام ساخت تصویر."), 502

@app.route("/generate-video", methods=["POST"])
def generate_video():
    data = request.get_json(silent=True) or {}
    prompt = str(data.get("prompt", "")).strip()
    if not prompt:
        return jsonify(message="توضیحات خالی است."), 400
    try:
        image_bytes = make_image(prompt, data.get("style", "photorealistic"))
        filename = f"{uuid.uuid4().hex}.mp4"
        output_path = VIDEO_DIR / filename
        render_motion_video(image_bytes, output_path)
        return jsonify(video_url=f"/videos/{filename}")
    except Exception:
        app.logger.exception("Video generation failed")
        return jsonify(message="ساخت کلیپ ناموفق بود. تنظیمات Cloudflare و گزارش خطای Render را بررسی کنید."), 502

@app.route("/videos/<path:filename>")
def videos(filename):
    return send_from_directory(VIDEO_DIR, filename, as_attachment=False)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

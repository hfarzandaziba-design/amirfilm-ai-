import os
import io
import uuid
import base64
import logging
import subprocess
import tempfile
from pathlib import Path

import requests
import imageio_ffmpeg
from PIL import Image, ImageOps
from flask import Flask, request, jsonify, render_template_string, send_from_directory, url_for
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "static" / "outputs"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MODEL = os.getenv("CLOUDFLARE_IMAGE_MODEL", "@cf/black-forest-labs/flux-2-klein-4b")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

PAGE = r"""
<!doctype html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#111827">
<title>AmirFilm AI | استودیوی هوش مصنوعی</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#0f172a;color:#f8fafc;font-family:Tahoma,Arial,sans-serif}
main{max-width:760px;margin:24px auto;padding:18px}
.panel{background:#1e293b;border:1px solid #334155;border-radius:18px;padding:20px}
h1{text-align:center;font-size:25px;margin:5px 0 10px}
.sub{text-align:center;color:#cbd5e1;line-height:1.9}
label{display:block;margin:16px 0 8px;font-weight:bold}
input,textarea,select{width:100%;padding:13px;border-radius:10px;border:1px solid #475569;background:#0f172a;color:white;font:inherit}
textarea{min-height:105px;resize:vertical}
button{width:100%;padding:14px;border:0;border-radius:11px;background:#7c3aed;color:white;font-size:16px;font-weight:bold;margin-top:12px}
button:disabled{opacity:.55}
.secondary{background:#0e7490}
.hint{font-size:12px;color:#cbd5e1;line-height:1.8}
#preview,#result{display:block;max-width:100%;max-height:520px;margin:14px auto;border-radius:12px}
#status{padding:12px;margin-top:14px;border-radius:10px;background:#334155;line-height:1.8;white-space:pre-wrap}
a{color:#67e8f9}
.hidden{display:none}
video#result{width:100%;background:#000}
</style>
</head>
<body>
<main><section class="panel">
<h1>🎬 AmirFilm AI</h1>
<div class="sub">استودیوی هوش مصنوعی تصویر و ویدئو</div>

<label for="photo">انتخاب عکس (برای ویرایش واقعی)</label>
<input id="photo" type="file" accept="image/png,image/jpeg,image/webp">
<img id="preview" class="hidden" alt="پیش‌نمایش عکس">

<label for="prompt">توضیح تغییر موردنظر</label>
<textarea id="prompt" maxlength="1800" placeholder="مثلاً پس‌زمینه را به یک باغ زیبا تغییر بده..."></textarea>

<label for="style">سبک تصویر</label>
<select id="style">
<option value="photorealistic, cinematic">واقع‌گرایانه و سینمایی</option>
<option value="cartoon illustration">کارتونی</option>
<option value="anime illustration">انیمه</option>
<option value="3D rendered style">سه‌بعدی</option>
<option value="digital painting">نقاشی دیجیتال</option>
</select>

<button id="imageBtn" type="button" onclick="makeImage()">🎨 ساخت تصویر</button>
<button id="videoBtn" class="secondary" type="button" onclick="makeVideo()">🎥 ساخت کلیپ متحرک</button>

<div class="hint">
حداکثر حجم عکس ۸ مگابایت است. بدون عکس، تصویر از روی توضیح ساخته می‌شود.
کلیپ فعلی حرکت دوربین روی تصویر است و حرکت واقعی بدن یا چهره ایجاد نمی‌کند.
</div>

<div id="status" role="status" aria-live="polite">آماده</div>
<img id="result" class="hidden" alt="نتیجه">
<div id="download"></div>
</section></main>

<script>
const photo = document.getElementById('photo');
const preview = document.getElementById('preview');
let currentImageUrl = '';

photo.addEventListener('change', () => {
  const file = photo.files && photo.files[0];
  currentImageUrl = '';

  if (!file) {
    preview.classList.add('hidden');
    preview.removeAttribute('src');
    return;
  }

  if (file.size > 8 * 1024 * 1024) {
    photo.value = '';
    preview.classList.add('hidden');
    preview.removeAttribute('src');
    setStatus('حجم عکس باید کمتر از ۸ مگابایت باشد.');
    return;
  }

  preview.src = URL.createObjectURL(file);
  preview.classList.remove('hidden');
});

function setStatus(message) {
  document.getElementById('status').textContent = message;
}

function busy(value) {
  document.getElementById('imageBtn').disabled = value;
  document.getElementById('videoBtn').disabled = value;
}

async function readResponse(response) {
  let data;
  try {
    data = await response.json();
  } catch (_) {
    throw new Error('پاسخ سرور قابل خواندن نیست. دوباره تلاش کنید.');
  }

  if (!response.ok) {
    throw new Error(data.error || 'عملیات ناموفق بود.');
  }
  if (!data.url || typeof data.url !== 'string') {
    throw new Error('آدرس فایل از سرور دریافت نشد.');
  }
  return data;
}

async function makeImage() {
  const file = photo.files && photo.files[0];
  const prompt = document.getElementById('prompt').value.trim();
  const style = document.getElementById('style').value;

  if (!prompt) {
    setStatus('لطفاً توضیح تصویر را بنویسید.');
    return;
  }

  const form = new FormData();
  form.append('prompt', prompt);
  form.append('style', style);
  if (file) form.append('image', file);

  busy(true);
  setStatus('در حال ساخت تصویر... لطفاً صبر کنید.');

  try {
    const response = await fetch('/generate', {
      method: 'POST',
      body: form,
      cache: 'no-store'
    });
    const data = await readResponse(response);
    currentImageUrl = data.url;
    showResult(data.url, 'image');
    setStatus('تصویر آماده شد. اکنون می‌توانید کلیپ بسازید.');
  } catch (error) {
    setStatus('خطا در ساخت تصویر: ' + (error.message || 'ارتباط با سرور برقرار نشد.'));
  } finally {
    busy(false);
  }
}

async function makeVideo() {
  const file = photo.files && photo.files[0];
  const form = new FormData();

  if (currentImageUrl) {
    form.append('image_url', currentImageUrl);
  } else if (file) {
    form.append('image', file);
  } else {
    setStatus('ابتدا یک عکس انتخاب کنید یا تصویر بسازید.');
    return;
  }

  busy(true);
  setStatus('در حال ساخت کلیپ... لطفاً صبر کنید.');

  try {
    const response = await fetch('/generate-video', {
      method: 'POST',
      body: form,
      cache: 'no-store'
    });
    const data = await readResponse(response);
    showResult(data.url, 'video');
    setStatus('کلیپ آماده شد. برای پخش، دکمه ▶ را بزنید.');
  } catch (error) {
    setStatus('خطا در ساخت کلیپ: ' + (error.message || 'ارتباط با سرور برقرار نشد.'));
  } finally {
    busy(false);
  }
}

function showResult(url, type) {
  const oldElement = document.getElementById('result');
  const downloadArea = document.getElementById('download');
  const fullUrl = new URL(url, window.location.origin).href;
  let media;

  if (type === 'video') {
    media = document.createElement('video');
    media.controls = true;
    media.playsInline = true;
    media.preload = 'metadata';
  } else {
    media = document.createElement('img');
    media.alt = 'نتیجه';
  }

  media.id = 'result';
  media.dataset.url = url;
  media.src = fullUrl;
  media.style.cssText =
    'display:block;width:100%;max-width:100%;max-height:520px;margin:14px auto;border-radius:12px';

  if (type === 'video') {
    media.style.background = '#000';
  }

  oldElement.replaceWith(media);

  downloadArea.replaceChildren();
  const paragraph = document.createElement('p');
  const link = document.createElement('a');
  link.href = fullUrl;
  link.textContent = 'دریافت فایل';
  link.setAttribute('download', '');
  paragraph.appendChild(link);
  downloadArea.appendChild(paragraph);
}
</script>
</body>
</html>
"""


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def cloudflare_generate(prompt, style, image_bytes=None):
    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()

    if not account_id or not token:
        raise RuntimeError(
            "تنظیمات CLOUDFLARE_ACCOUNT_ID و CLOUDFLARE_API_TOKEN در Render کامل نیست."
        )

    api_url = (
        f"https://api.cloudflare.com/client/v4/accounts/{account_id}"
        f"/ai/run/{MODEL}"
    )
    headers = {"Authorization": f"Bearer {token}"}
    data = {
        "prompt": f"{prompt}. Style: {style}",
        "width": "768",
        "height": "1024",
    }
    files = None

    if image_bytes:
        data["prompt"] = (
            "Edit the provided image according to this instruction while "
            "preserving the main subject and identity: "
            f"{prompt}. Style: {style}"
        )
        files = {
            "input_image_0": ("source.jpg", image_bytes, "image/jpeg")
        }

    response = requests.post(
        api_url,
        headers=headers,
        data=data,
        files=files,
        timeout=180,
    )

    try:
        payload = response.json()
    except Exception as exc:
        raise RuntimeError(
            f"پاسخ نامعتبر از Cloudflare (HTTP {response.status_code})."
        ) from exc

    if not response.ok or not payload.get("success", False):
        errors = payload.get("errors") or []
        message = "; ".join(
            str(item.get("message", item)) for item in errors
        ) or f"HTTP {response.status_code}"
        raise RuntimeError(message)

    result = payload.get("result") or {}
    encoded = result.get("image")
    if not encoded:
        raise RuntimeError("Cloudflare تصویری برنگرداند.")

    try:
        return base64.b64decode(encoded)
    except Exception as exc:
        raise RuntimeError("فایل تصویر دریافتی از Cloudflare معتبر نیست.") from exc


def render_motion_video(image_bytes, output_path, seconds=4, fps=12,
                        width=360, height=640):
    try:
        with Image.open(io.BytesIO(image_bytes)) as source_image:
            source = ImageOps.exif_transpose(source_image).convert("RGB")
            base = ImageOps.fit(
                source,
                (width, height),
                method=Image.Resampling.BILINEAR,
            )
    except Exception as exc:
        raise RuntimeError("تصویر برای ساخت ویدئو قابل پردازش نیست.") from exc

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    command = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{width}x{height}", "-pix_fmt", "rgb24",
        "-r", str(fps), "-i", "-", "-an",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(output_path),
    ]

    with tempfile.TemporaryFile() as error_file:
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=error_file,
        )
        try:
            total_frames = seconds * fps
            for index in range(total_frames):
                progress = index / max(total_frames - 1, 1)
                zoom = 1.0 + 0.06 * progress
                crop_width = max(1, int(width / zoom))
                crop_height = max(1, int(height / zoom))
                left = int((width - crop_width) * progress)
                top = int((height - crop_height) / 2)

                frame = base.crop((
                    left,
                    top,
                    left + crop_width,
                    top + crop_height,
                ))
                frame = frame.resize(
                    (width, height),
                    Image.Resampling.BILINEAR,
                )
                process.stdin.write(frame.tobytes())

            process.stdin.close()
            return_code = process.wait(timeout=90)

            if return_code != 0:
                error_file.seek(0)
                detail = error_file.read().decode(
                    "utf-8", "replace"
                )[-800:]
                raise RuntimeError("ساخت ویدئو ناموفق بود: " + detail)

        except Exception:
            if process.poll() is None:
                process.kill()
                process.wait()
            raise

    if not output_path.exists() or output_path.stat().st_size < 1000:
        raise RuntimeError("فایل ویدئو ساخته نشد.")


@app.get("/")
def home():
    return render_template_string(PAGE)


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


@app.post("/generate")
def generate():
    try:
        prompt = request.form.get("prompt", "").strip()
        style = request.form.get("style", "photorealistic, cinematic")

        if not prompt:
            return jsonify(error="لطفاً توضیح تصویر را وارد کنید."), 400

        image_bytes = None
        uploaded = request.files.get("image")

        if uploaded and uploaded.filename:
            if not allowed_file(uploaded.filename):
                return jsonify(
                    error="فرمت عکس باید JPG، PNG یا WEBP باشد."
                ), 400

            original_bytes = uploaded.read()
            if not original_bytes:
                return jsonify(error="فایل عکس خالی است."), 400

            try:
                with Image.open(io.BytesIO(original_bytes)) as image:
                    image = ImageOps.exif_transpose(image).convert("RGB")
                    image.thumbnail((480, 480))
                    buffer = io.BytesIO()
                    image.save(buffer, format="JPEG", quality=88)
                    image_bytes = buffer.getvalue()
            except Exception:
                return jsonify(error="فایل انتخاب‌شده تصویر معتبر نیست."), 400

        output = cloudflare_generate(prompt, style, image_bytes)
        filename = f"{uuid.uuid4().hex}.png"
        (OUTPUT_DIR / filename).write_bytes(output)

        return jsonify(url=url_for("outputs", filename=filename))

    except Exception as exc:
        logging.exception("Image generation failed")
        return jsonify(error=str(exc)), 500


@app.post("/generate-video")
def generate_video():
    try:
        image_bytes = None
        image_url = request.form.get("image_url", "").strip()

        if image_url.startswith("/static/outputs/"):
            filename = secure_filename(Path(image_url).name)
            candidate = OUTPUT_DIR / filename
            if candidate.is_file():
                image_bytes = candidate.read_bytes()

        uploaded = request.files.get("image")
        if uploaded and uploaded.filename:
            if not allowed_file(uploaded.filename):
                return jsonify(
                    error="فرمت عکس باید JPG، PNG یا WEBP باشد."
                ), 400
            image_bytes = uploaded.read()

        if not image_bytes:
            return jsonify(
                error="ابتدا یک عکس انتخاب کنید یا تصویر بسازید."
            ), 400

        filename = f"{uuid.uuid4().hex}.mp4"
        output_path = OUTPUT_DIR / filename
        render_motion_video(image_bytes, output_path)

        return jsonify(url=url_for("outputs", filename=filename))

    except Exception as exc:
        logging.exception("Video generation failed")
        return jsonify(error=str(exc)), 500


@app.get("/static/outputs/<path:filename>")
def outputs(filename):
    return send_from_directory(OUTPUT_DIR, filename)


@app.errorhandler(413)
def too_large(_error):
    return jsonify(error="حجم فایل بیشتر از ۸ مگابایت است."), 413


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "10000")),
    )

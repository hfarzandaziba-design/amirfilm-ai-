import os
import io
import json
import base64
import uuid
import logging
import subprocess
import tempfile
from pathlib import Path

from flask import Flask, request, jsonify, render_template_string, send_from_directory
from PIL import Image, ImageOps, UnidentifiedImageError
import imageio_ffmpeg

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024  # 8 MB upload limit

VIDEO_DIR = Path("/tmp/amirfilm_videos")
VIDEO_DIR.mkdir(parents=True, exist_ok=True)

MAX_PROMPT_LENGTH = 1800
ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp"}

HTML = r"""
<!doctype html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#0b1020">
<title>AmirFilm AI</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#0b1020;color:#f5f7ff;font-family:Tahoma,Arial,sans-serif}
.wrap{max-width:760px;margin:20px auto;padding:14px}
header{text-align:center;padding:18px 8px}
.logo{font-size:38px}h1{margin:8px 0;font-size:27px}
.sub,.note{color:#aab4d0;line-height:1.9}
.panel{background:#151d33;border:1px solid #293653;border-radius:18px;padding:18px;margin:14px 0}
label{display:block;margin:13px 0 8px;font-weight:bold}
textarea,select,input[type=file]{width:100%;border:1px solid #394866;background:#0d1528;color:#fff;border-radius:12px;padding:13px;font:inherit}
textarea{min-height:110px;resize:vertical}
input[type=file]{padding:10px}
.actions{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:14px}
button{border:0;border-radius:12px;padding:14px;font:inherit;font-weight:bold;cursor:pointer;background:#7357ff;color:white}
button.secondary{background:#1b9a82}
button:disabled{opacity:.55;cursor:wait}
.note{font-size:12px;margin-top:12px}
#status{margin-top:14px;line-height:1.9;overflow-wrap:anywhere}
.preview,.result{margin-top:14px;text-align:center}
.preview img,.result img,.result video{max-width:100%;width:100%;border-radius:14px;background:#050914}
.preview img{max-height:360px;object-fit:contain}
.result a{color:#9bc6ff}
.small{font-size:12px;color:#aab4d0}
footer{text-align:center;color:#8390ad;font-size:12px;padding:18px}
@media(max-width:520px){.actions{grid-template-columns:1fr}.wrap{margin:4px auto;padding:10px}.panel{padding:14px}}
</style>
</head>
<body>
<div class="wrap">
<header><div class="logo">🎬</div><h1>AmirFilm AI</h1>
<div class="sub">استودیوی هوش مصنوعی تصویر و ویدئو<br>توضیحت را بنویس و نتیجه را بساز.</div></header>
<section class="panel">
<label for="photo">انتخاب عکس (اختیاری)</label>
<input id="photo" type="file" accept="image/jpeg,image/png,image/webp">
<div class="preview" id="preview"></div>
<div class="small">حداکثر حجم عکس: ۸ مگابایت. فرمت‌های مجاز: JPG، PNG و WEBP.</div>

<label for="prompt">توضیح صحنه یا تغییر موردنظر</label>
<textarea id="prompt" maxlength="1800" placeholder="مثلاً: یک اسب سفید در جنگل سبز می‌دود و نور خورشید از میان درختان می‌تابد."></textarea>
<label for="style">سبک تصویر</label>
<select id="style">
<option value="photorealistic">واقع‌گرایانه و سینمایی</option>
<option value="cartoon">کارتونی</option>
<option value="anime">انیمه</option>
<option value="3D render">سه‌بعدی</option>
<option value="digital painting">نقاشی دیجیتال</option>
</select>
<div class="actions">
<button id="imageBtn" type="button" onclick="generate('image')">🎨 ساخت تصویر</button>
<button id="videoBtn" class="secondary" type="button" onclick="generate('video')">🎥 ساخت کلیپ متحرک</button>
</div>
<div class="note">
مدل تصویرساز جدید توضیحات فارسی را مستقیماً دریافت می‌کند تا خطای ترجمه کمتر شود. انتخاب عکس فعلاً برای پیش‌نمایش است و هنوز در ساخت تصویر استفاده نمی‌شود.
کلیپ فعلی حرکت سینمایی دوربین روی تصویر است، نه حرکت واقعی سوژه.
</div>
<div id="status" role="status" aria-live="polite"></div>
<div class="result" id="result"></div>
</section>
<footer>AmirFilm AI © 2026</footer>
</div>
<script>
const photoInput = document.getElementById('photo');
photoInput.addEventListener('change', () => {
  const preview = document.getElementById('preview');
  preview.replaceChildren();
  const file = photoInput.files && photoInput.files[0];
  if (!file) return;
  if (!['image/jpeg','image/png','image/webp'].includes(file.type)) {
    photoInput.value = '';
    document.getElementById('status').textContent = 'فرمت عکس پشتیبانی نمی‌شود.';
    return;
  }
  if (file.size > 8 * 1024 * 1024) {
    photoInput.value = '';
    document.getElementById('status').textContent = 'حجم عکس باید کمتر از ۸ مگابایت باشد.';
    return;
  }
  const img = document.createElement('img');
  img.alt = 'پیش‌نمایش عکس انتخاب‌شده';
  img.src = URL.createObjectURL(file);
  img.onload = () => URL.revokeObjectURL(img.src);
  preview.appendChild(img);
  document.getElementById('status').textContent = 'عکس انتخاب شد.';
});

async function generate(type) {
  const prompt = document.getElementById('prompt').value.trim();
  const style = document.getElementById('style').value;
  const file = photoInput.files && photoInput.files[0];
  const status = document.getElementById('status');
  const result = document.getElementById('result');
  const buttons = [document.getElementById('imageBtn'), document.getElementById('videoBtn')];

  if (!prompt) { status.textContent = 'لطفاً توضیح صحنه را بنویس.'; return; }
  if (prompt.length > 1800) { status.textContent = 'توضیحات بیش از حد طولانی است.'; return; }
  if (file && file.size > 8 * 1024 * 1024) { status.textContent = 'حجم عکس بیشتر از ۸ مگابایت است.'; return; }

  buttons.forEach(b => b.disabled = true);
  result.replaceChildren();
  status.textContent = type === 'video' ? 'در حال ساخت تصویر و کلیپ…' : 'در حال ساخت تصویر…';

  try {
    const form = new FormData();
    form.append('prompt', prompt);
    form.append('style', style);
    if (file) form.append('photo', file);

    const response = await fetch(type === 'video' ? '/generate-video' : '/generate', {
      method: 'POST',
      body: form
    });
    let data;
    try { data = await response.json(); }
    catch (_) { throw new Error('پاسخ سرور قابل خواندن نیست. گزارش Render را بررسی کنید.'); }

    if (!response.ok) throw new Error(data.message || `خطای سرور (${response.status})`);

    if (type === 'image') {
      const img = document.createElement('img');
      img.alt = 'تصویر ساخته‌شده';
      img.src = 'data:' + (data.mime_type || 'image/jpeg') + ';base64,' + data.image;
      result.appendChild(img);
    } else {
      const video = document.createElement('video');
      video.controls = true;
      video.playsInline = true;
      video.src = data.video_url;
      result.appendChild(video);
      const p = document.createElement('p');
      const a = document.createElement('a');
      a.href = data.video_url;
      a.download = 'amirfilm-video.mp4';
      a.textContent = 'دانلود ویدئو';
      p.appendChild(a);
      result.appendChild(p);
    }
    status.textContent = 'عملیات با موفقیت انجام شد.';
  } catch (e) {
    status.textContent = 'خطا: ' + (e.message || 'خطای نامشخص');
  } finally {
    buttons.forEach(b => b.disabled = false);
  }
}
</script>
</body></html>
"""

STYLE_MAP = {
    "photorealistic": "photorealistic, cinematic lighting, professional photography",
    "cartoon": "colorful cartoon illustration",
    "anime": "Japanese anime art style",
    "3D render": "high quality 3D rendered image",
    "digital painting": "detailed digital painting",
}


def get_cloudflare_settings():
    account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    api_token = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
    if not account_id or not api_token:
        raise RuntimeError(
            "تنظیمات Cloudflare در Render کامل نیست. "
            "مقادیر CLOUDFLARE_ACCOUNT_ID و CLOUDFLARE_API_TOKEN را بررسی کنید."
        )
    return account_id, api_token


def cloudflare_multipart_request(model, fields, timeout=240):
    """
    Send multipart/form-data to Cloudflare Workers AI.
    FLUX.2 [dev] requires multipart input, even for text-only prompts.
    """
    import urllib.request
    import urllib.error

    account_id, api_token = get_cloudflare_settings()
    boundary = "----AmirFilmBoundary" + uuid.uuid4().hex
    chunks = []

    for field_name, field_value in fields.items():
        chunks.append(f"--{boundary}\r\n".encode("utf-8"))
        chunks.append(
            f'Content-Disposition: form-data; name="{field_name}"\r\n\r\n'.encode("utf-8")
        )
        if isinstance(field_value, bytes):
            chunks.append(field_value)
        else:
            chunks.append(str(field_value).encode("utf-8"))
        chunks.append(b"\r\n")

    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(chunks)

    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}"
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Authorization": f"Bearer {api_token}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Accept": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.read(), response.headers.get("Content-Type", "")
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", "replace")
        app.logger.error("Cloudflare HTTP %s: %s", exc.code, error_body[:2500])
        try:
            parsed = json.loads(error_body)
            errors = parsed.get("errors") or []
            detail = "; ".join(
                str(item.get("message", "")) for item in errors if item.get("message")
            )
        except Exception:
            detail = ""
        if exc.code in (401, 403):
            raise RuntimeError(
                "دسترسی Cloudflare رد شد؛ API Token و مجوز Workers AI را بررسی کنید."
            )
        if exc.code == 429:
            raise RuntimeError(
                "محدودیت درخواست یا اعتبار Cloudflare تمام شده است. وضعیت مصرف و پرداخت را بررسی کنید."
            )
        if exc.code == 404:
            raise RuntimeError(
                "مدل FLUX.2 [dev] برای حساب شما در دسترس نیست یا شناسه مدل اشتباه است."
            )
        raise RuntimeError(detail or f"سرویس Cloudflare خطای HTTP {exc.code} برگرداند.")
    except Exception as exc:
        if isinstance(exc, RuntimeError):
            raise
        raise RuntimeError(
            "ارتباط با Cloudflare برقرار نشد؛ اتصال اینترنت یا وضعیت سرویس را بررسی کنید."
        ) from exc


def extract_flux2_image(raw):
    try:
        data = json.loads(raw.decode("utf-8"))
        encoded = data.get("image") or data.get("result", {}).get("image")
        if not encoded:
            errors = data.get("errors") or []
            detail = "; ".join(
                str(item.get("message", "")) for item in errors if item.get("message")
            )
            raise RuntimeError(detail or "مدل FLUX.2 تصویر تولید نکرد.")
        if encoded.startswith("data:"):
            encoded = encoded.split(",", 1)[1]
        return base64.b64decode(encoded, validate=True), "image/png"
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("پاسخ مدل تصویرساز قابل خواندن نیست.") from exc



def validate_uploaded_image(file_storage):
    if not file_storage or not file_storage.filename:
        return None
    if file_storage.mimetype not in ALLOWED_MIME:
        raise ValueError("فرمت عکس باید JPG، PNG یا WEBP باشد.")
    raw = file_storage.read(8 * 1024 * 1024 + 1)
    if not raw:
        raise ValueError("فایل عکس خالی است.")
    if len(raw) > 8 * 1024 * 1024:
        raise ValueError("حجم عکس نباید بیشتر از ۸ مگابایت باشد.")
    try:
        with Image.open(io.BytesIO(raw)) as img:
            img.verify()
        with Image.open(io.BytesIO(raw)) as img:
            if img.width > 6000 or img.height > 6000:
                raise ValueError("ابعاد عکس بیش از حد بزرگ است.")
            # Normalize uploaded content to a safe JPEG byte stream.
            normalized = ImageOps.exif_transpose(img).convert("RGB")
            out = io.BytesIO()
            normalized.save(out, format="JPEG", quality=92, optimize=True)
            return out.getvalue()
    except UnidentifiedImageError as exc:
        raise ValueError("فایل انتخاب‌شده یک تصویر معتبر نیست.") from exc


def make_image(prompt, style):
    """
    FLUX.2 [dev] supports common non-Latin languages.
    Send the user's original Persian wording directly to avoid translation drift.
    Guidance is raised moderately to improve prompt adherence without over-constraining.
    """
    model = os.environ.get(
        "CLOUDFLARE_IMAGE_MODEL",
        "@cf/black-forest-labs/flux-2-dev"
    ).strip()

    style_map = {
        "photorealistic": "Photorealistic cinematic photography.",
        "cartoon": "Colorful cartoon illustration.",
        "anime": "Japanese anime illustration.",
        "3D render": "High-quality 3D rendered image.",
        "digital painting": "Detailed digital painting.",
    }

    # Keep the user's original request intact and explicitly prohibit unrequested additions.
    final_prompt = (
        "Create one image that follows the user's description as faithfully as possible. "
        "Preserve the exact subject, number of subjects, colors, actions, objects, "
        "relationships, and setting stated by the user. Do not replace, omit, or add "
        "main subjects or events. If a detail is not specified, keep it simple and neutral. "
        "Do not add text, logos, watermarks, borders, or captions. "
        f"User's original description in Persian: {prompt}\n"
        f"Visual style: {style_map.get(style, style_map['photorealistic'])}"
    )

    raw, _content_type = cloudflare_multipart_request(
        model,
        {
            "prompt": final_prompt,
            "steps": 20,
            "guidance": 4.5,
            "width": 1024,
            "height": 1024,
        },
        timeout=300,
    )
    return extract_flux2_image(raw)


def render_motion_video(image_bytes, output_path, seconds=5, fps=24, width=720, height=1280):
    try:
        with Image.open(io.BytesIO(image_bytes)) as source_image:
            source = ImageOps.exif_transpose(source_image).convert("RGB")
            base = ImageOps.fit(
                source, (width, height), method=Image.Resampling.LANCZOS
            )
    except Exception as exc:
        raise RuntimeError("تصویر برای ساخت ویدئو قابل پردازش نیست.") from exc

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    command = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{width}x{height}", "-pix_fmt", "rgb24", "-r", str(fps),
        "-i", "-", "-an", "-c:v", "libx264", "-preset", "ultrafast",
        "-crf", "24", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(output_path),
    ]

    # Use a temporary file for stderr to prevent pipe deadlocks during encoding.
    with tempfile.TemporaryFile() as err_file:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=err_file)
        try:
            total = seconds * fps
            for i in range(total):
                t = i / max(total - 1, 1)
                zoom = 1.0 + 0.10 * t
                crop_w = max(1, int(width / zoom))
                crop_h = max(1, int(height / zoom))
                max_x = max(0, width - crop_w)
                left = int(max_x * t)
                top = max(0, (height - crop_h) // 2)
                frame = base.crop((left, top, left + crop_w, top + crop_h))
                frame = frame.resize((width, height), Image.Resampling.LANCZOS)
                process.stdin.write(frame.tobytes())
            process.stdin.close()
            code = process.wait(timeout=120)
            if code != 0:
                err_file.seek(0)
                detail = err_file.read().decode("utf-8", "replace")[-800:]
                raise RuntimeError("تبدیل تصویر به ویدئو ناموفق بود. " + detail)
        except Exception:
            if process.poll() is None:
                process.kill()
                process.wait()
            raise

    if not output_path.exists() or output_path.stat().st_size < 1000:
        raise RuntimeError("فایل ویدئو ساخته نشد یا خالی است.")


def read_request_data():
    prompt = (request.form.get("prompt") or "").strip()
    style = (request.form.get("style") or "photorealistic").strip()
    if not prompt:
        raise ValueError("لطفاً توضیحات صحنه را بنویسید.")
    if len(prompt) > MAX_PROMPT_LENGTH:
        raise ValueError("توضیحات بیش از حد طولانی است.")
    if style not in STYLE_MAP:
        style = "photorealistic"
    uploaded_image = validate_uploaded_image(request.files.get("photo"))
    return prompt, style, uploaded_image


@app.errorhandler(413)
def too_large(_error):
    return jsonify(message="حجم درخواست بیش از حد مجاز است. عکس باید حداکثر ۸ مگابایت باشد."), 413


@app.route("/", methods=["GET"])
def home():
    return render_template_string(HTML)


@app.route("/health", methods=["GET"])
def health():
    return jsonify(status="ok", app="AmirFilm AI")


@app.route("/generate", methods=["POST"])
def generate_image():
    try:
        prompt, style, uploaded_image = read_request_data()
        # The current free FLUX Schnell model is text-to-image. The uploaded
        # image is validated and previewed, but not silently passed to a model
        # that does not support image editing.
        if uploaded_image:
            app.logger.info("A valid source image was uploaded; text-to-image generation requested.")
        image_bytes, mime_type = make_image(prompt, style)
        return jsonify(
            image=base64.b64encode(image_bytes).decode("ascii"),
            mime_type=mime_type,
        )
    except ValueError as exc:
        return jsonify(message=str(exc)), 400
    except Exception as exc:
        app.logger.exception("Image generation failed")
        return jsonify(message=str(exc) if isinstance(exc, RuntimeError) else "خطای غیرمنتظره هنگام ساخت تصویر."), 502


@app.route("/generate-video", methods=["POST"])
def generate_video():
    output_path = None
    try:
        prompt, style, uploaded_image = read_request_data()
        if uploaded_image:
            app.logger.info("A valid source image was uploaded; video is generated from a newly generated image.")
        image_bytes, _mime_type = make_image(prompt, style)
        filename = f"{uuid.uuid4().hex}.mp4"
        output_path = VIDEO_DIR / filename
        render_motion_video(image_bytes, output_path)
        return jsonify(video_url=f"/videos/{filename}")
    except ValueError as exc:
        return jsonify(message=str(exc)), 400
    except Exception as exc:
        app.logger.exception("Video generation failed")
        if output_path and output_path.exists():
            try:
                output_path.unlink()
            except OSError:
                pass
        return jsonify(message=str(exc) if isinstance(exc, RuntimeError) else "ساخت کلیپ ناموفق بود؛ گزارش Render را بررسی کنید."), 502


@app.route("/videos/<path:filename>", methods=["GET"])
def videos(filename):
    # send_from_directory safely prevents path traversal.
    return send_from_directory(VIDEO_DIR, filename, as_attachment=False, mimetype="video/mp4")


if __name__ == "__main__":
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
    port = int(os.environ.get("PORT", "10000"))
    app.run(host="0.0.0.0", port=port)

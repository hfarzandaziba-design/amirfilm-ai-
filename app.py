import os
import uuid
import json
import urllib.request
import urllib.error

from flask import (
    Flask,
    request,
    jsonify,
    render_template_string,
    send_from_directory,
    make_response,
)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024

HTML = """
<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AmirFilm AI</title>
<meta name="theme-color" content="#13102b">
<link rel="manifest" href="/static/manifest.json">
<style>
*{box-sizing:border-box}
body{margin:0;padding:20px;background:#10121b;color:white;font-family:Tahoma,Arial,sans-serif}
.container{max-width:520px;margin:20px auto;background:#1b1e2b;padding:22px;border-radius:18px;border:1px solid #34394d}
h1{text-align:center;color:#a78bfa}
p{text-align:center;color:#c5c7d4}
label{display:block;margin:18px 0 8px}
input,textarea,select{width:100%;padding:13px;border-radius:10px;border:1px solid #444b60;background:#10121b;color:white;font-size:15px}
textarea{min-height:100px;resize:vertical}
button{width:100%;padding:15px;margin-top:16px;border:0;border-radius:10px;background:#7655e8;color:white;font-size:17px;font-weight:bold}
button:disabled{opacity:.5}
#preview,#result{display:block;max-width:100%;margin:15px auto;border-radius:12px}
#status{text-align:center;margin-top:15px;color:#facc15;overflow-wrap:anywhere}
.small{font-size:12px;color:#aaa}
a{display:block;text-align:center;margin-top:15px;color:#a78bfa}
</style>
</head>
<body>
<div class="container">
<h1>🎬 AmirFilm AI</h1>
<p>به استودیوی هوش مصنوعی خوش آمدید</p>

<label>۱. عکس خود را انتخاب کن:</label>
<input id="photo" type="file" accept="image/*">
<img id="preview" style="display:none" alt="پیش‌نمایش عکس">

<label>۲. تغییر موردنظرت را توضیح بده:</label>
<textarea id="prompt" placeholder="مثلاً پس‌زمینه را زیبا کن و عکس را واقعی و حرفه‌ای کن..."></textarea>

<label>۳. سبک تصویر:</label>
<select id="style">
<option value="photorealistic">عکس واقعی</option>
<option value="cartoon">کارتونی</option>
<option value="anime">انیمه</option>
<option value="3D">سه‌بعدی</option>
<option value="digital painting">نقاشی دیجیتال</option>
</select>

<button id="generate" onclick="generateImage()">🎨 ساخت تصویر</button>
<button type="button" onclick="videoMessage()">🎥 ساخت ویدئو</button>

<div id="status"></div>
<img id="result" style="display:none" alt="تصویر ساخته‌شده">
<a id="download" style="display:none" download="AmirFilm-AI.png">دانلود تصویر ساخته‌شده</a>
<p class="small">AmirFilm AI ©</p>
</div>

<script>
if ("serviceWorker" in navigator) {
  window.addEventListener("load", function() {
    navigator.serviceWorker.register("/sw.js").catch(function(error) {
      console.log("Service Worker error:", error);
    });
  });
}

const photo = document.getElementById("photo");
const preview = document.getElementById("preview");

photo.addEventListener("change", function() {
  const file = this.files[0];
  if (!file) return;

  if (!file.type.startsWith("image/")) {
    document.getElementById("status").textContent = "لطفاً یک فایل تصویری انتخاب کن.";
    this.value = "";
    return;
  }

  preview.src = URL.createObjectURL(file);
  preview.style.display = "block";
  document.getElementById("result").style.display = "none";
  document.getElementById("download").style.display = "none";
  document.getElementById("status").textContent = "";
});

function videoMessage() {
  alert("قابلیت ساخت ویدئو هنوز فعال نشده است.");
}

async function generateImage() {
  const file = photo.files[0];
  const prompt = document.getElementById("prompt").value.trim();
  const style = document.getElementById("style").value;
  const status = document.getElementById("status");
  const button = document.getElementById("generate");

  if (!file) {
    status.textContent = "لطفاً اول یک عکس انتخاب کن.";
    return;
  }
  if (!prompt) {
    status.textContent = "لطفاً توضیحات عکس را بنویس.";
    return;
  }

  button.disabled = true;

  try {
    status.textContent = "در حال آماده‌سازی عکس...";

    const bitmap = await createImageBitmap(file);
    // Cloudflare FLUX.2 klein accepts reference images smaller than 512x512.
    const scale = Math.min(500 / bitmap.width, 500 / bitmap.height, 1);
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(bitmap.width * scale));
    canvas.height = Math.max(1, Math.round(bitmap.height * scale));

    const context = canvas.getContext("2d");
    if (!context) throw new Error("آماده‌سازی عکس در مرورگر ممکن نشد.");

    context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    bitmap.close();

    const blob = await new Promise(resolve =>
      canvas.toBlob(resolve, "image/jpeg", 0.85)
    );
    if (!blob) throw new Error("آماده‌سازی عکس ناموفق بود.");

    const form = new FormData();
    form.append("photo", blob, "photo.jpg");
    form.append("prompt", prompt);
    form.append("style", style);

    status.textContent = "هوش مصنوعی در حال ساخت تصویر است...";
    const response = await fetch("/generate", {
      method: "POST",
      body: form
    });

    let data;
    try {
      data = await response.json();
    } catch (_) {
      throw new Error("پاسخ سرور قابل خواندن نیست. لطفاً دوباره تلاش کن.");
    }

    if (!response.ok || !data.image) {
      throw new Error(data.error || "ساخت تصویر ناموفق بود.");
    }

    const imageUrl = "data:image/png;base64," + data.image;
    const result = document.getElementById("result");
    result.src = imageUrl;
    result.style.display = "block";

    const download = document.getElementById("download");
    download.href = imageUrl;
    download.style.display = "block";

    status.textContent = "تصویر با موفقیت ساخته شد.";
  } catch (error) {
    status.textContent = "خطا: " + (error.message || "مشکل نامشخص");
  } finally {
    button.disabled = false;
  }
}
</script>
</body>
</html>
"""


def cloudflare_image_request(prompt, image_data, width, height):
    account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    token = os.environ.get("CLOUDFLARE_API_TOKEN")

    if not account_id or not token:
        raise Exception("کلیدهای Cloudflare در تنظیمات Render وارد نشده‌اند.")

    model = "@cf/black-forest-labs/flux-2-klein-4b"
    url = (
        "https://api.cloudflare.com/client/v4/accounts/"
        + account_id
        + "/ai/run/"
        + model
    )

    # Build a real multipart/form-data body. The CRLF characters below
    # are actual line endings required by the multipart specification.
    boundary = "----AmirFilm" + uuid.uuid4().hex
    body = bytearray()

    fields = {
        "prompt": prompt,
        "width": str(width),
        "height": str(height),
    }

    for name, value in fields.items():
        body.extend(("--" + boundary + "\r\n").encode("utf-8"))
        body.extend(
            (
                'Content-Disposition: form-data; name="'
                + name
                + '"\r\n\r\n'
            ).encode("utf-8")
        )
        body.extend(value.encode("utf-8"))
        body.extend(b"\r\n")

    body.extend(("--" + boundary + "\r\n").encode("utf-8"))
    body.extend(
        b'Content-Disposition: form-data; name="input_image_0"; filename="photo.jpg"\r\n'
    )
    body.extend(b"Content-Type: image/jpeg\r\n\r\n")
    body.extend(image_data)
    body.extend(b"\r\n")
    body.extend(("--" + boundary + "--\r\n").encode("utf-8"))

    headers = {
        "Authorization": "Bearer " + token,
        "Content-Type": "multipart/form-data; boundary=" + boundary,
        "Accept": "application/json",
    }

    req = urllib.request.Request(
        url,
        data=bytes(body),
        headers=headers,
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=180) as response:
            result = json.loads(response.read().decode("utf-8"))

    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise Exception("خطای Cloudflare: " + detail[:1000])

    except urllib.error.URLError as error:
        raise Exception("خطای اتصال به Cloudflare: " + str(error.reason))

    if not result.get("success"):
        errors = result.get("errors") or result.get("messages") or []
        raise Exception("Cloudflare درخواست را نپذیرفت: " + str(errors)[:1000])

    image = (result.get("result") or {}).get("image")
    if not image:
        raise Exception("Cloudflare پاسخ داد، اما تصویر خروجی دریافت نشد.")

    return image


@app.route("/")
def home():
    return render_template_string(HTML)


@app.route("/sw.js")
def service_worker():
    static_folder = os.path.join(app.root_path, "static")
    response = make_response(send_from_directory(static_folder, "sw.js"))
    response.headers["Service-Worker-Allowed"] = "/"
    response.headers["Cache-Control"] = "no-cache"
    return response


@app.route("/generate", methods=["POST"])
def generate():
    try:
        if "photo" not in request.files:
            return jsonify({"error": "عکسی دریافت نشد."}), 400

        photo = request.files["photo"]
        image_data = photo.read()

        if not image_data:
            return jsonify({"error": "فایل عکس خالی است."}), 400

        if len(image_data) > 5 * 1024 * 1024:
            return jsonify({"error": "حجم عکس بیش از حد مجاز است."}), 400

        if not (photo.mimetype or "").startswith("image/"):
            return jsonify({"error": "فایل انتخاب‌شده تصویر معتبر نیست."}), 400

        prompt = request.form.get("prompt", "").strip()
        style = request.form.get("style", "photorealistic")

        if not prompt:
            return jsonify({"error": "توضیحات عکس را وارد کن."}), 400

        allowed_styles = [
            "photorealistic",
            "cartoon",
            "anime",
            "3D",
            "digital painting",
        ]
        if style not in allowed_styles:
            style = "photorealistic"

        final_prompt = (
            "Edit the provided reference image. Follow this instruction: "
            + prompt
            + ". Visual style: "
            + style
            + ". Preserve the main subject's identity, face, and important "
            "features. Create a high quality image."
        )

        image = cloudflare_image_request(
            final_prompt,
            image_data,
            1024,
            1024,
        )
        return jsonify({"image": image})

    except Exception as error:
        print("GENERATION ERROR:", str(error))
        return jsonify({"error": str(error)}), 500


@app.errorhandler(413)
def request_too_large(_error):
    return jsonify({"error": "حجم درخواست بیش از حد مجاز است."}), 413


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

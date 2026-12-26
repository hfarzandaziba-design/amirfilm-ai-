
import os
import json
import base64
import uuid
import urllib.request
import urllib.error

from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

HTML = """
<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AmirFilm AI</title>
<style>
*{box-sizing:border-box}
body{
 margin:0;background:#101426;color:white;
 font-family:Tahoma,sans-serif;text-align:center
}
header{
 padding:22px;background:#202b49;
 font-size:25px;font-weight:bold
}
main{max-width:650px;margin:20px auto;padding:18px}
textarea,select{
 width:100%;padding:14px;border:0;border-radius:10px;
 font-family:Tahoma;font-size:16px;margin:8px 0 16px
}
textarea{min-height:110px;direction:rtl}
button{
 background:#6558ee;color:white;border:0;
 padding:14px 22px;margin:8px;border-radius:10px;
 font-size:17px;cursor:pointer
}
button:disabled{opacity:.5}
#preview,#output{
 max-width:100%;height:auto;border-radius:12px;
 margin:12px auto;display:block
}
#result{
 background:#202b49;padding:16px;border-radius:12px;
 margin-top:20px;overflow-wrap:anywhere
}
#photo{display:none}
.upload{
 display:block;background:#34466c;padding:15px;
 border-radius:10px;margin:12px 0;cursor:pointer
}
footer{color:#aaa;padding:25px}
</style>
</head>
<body>
<header>🎬 AmirFilm AI</header>
<main>
<h2>به استودیو هوش مصنوعی خوش آمدید</h2>

<p>۱. عکس خود را انتخاب کن:</p>
<label class="upload" for="photo">📷 انتخاب عکس از گالری</label>
<input id="photo" type="file" accept="image/*">

<img id="preview" style="display:none">

<p>۲. تغییر موردنظرت را توضیح بده:</p>
<textarea id="prompt"
placeholder="مثلاً: این شخص را کنار دریا قرار بده و چهره‌اش را حفظ کن."></textarea>

<p>۳. سبک تصویر:</p>
<select id="style">
<option value="photorealistic">عکس واقعی</option>
<option value="cartoon">کارتونی</option>
<option value="anime">انیمه</option>
<option value="3D render">سه‌بعدی</option>
<option value="digital painting">نقاشی دیجیتال</option>
</select>

<button id="imageButton" onclick="generateImage()">
🎨 ساخت تصویر
</button>

<button onclick="showVideoMessage()">🎥 ساخت ویدئو</button>

<div id="result">آماده دریافت عکس و توضیحات شما هستیم.</div>
</main>
<footer>AmirFilm AI © 2026</footer>

<script>
const photo = document.getElementById("photo");
const preview = document.getElementById("preview");
const result = document.getElementById("result");

photo.addEventListener("change", function(){
 const file = photo.files[0];
 if(!file) return;

 preview.src = URL.createObjectURL(file);
 preview.style.display = "block";
 result.textContent = "عکس انتخاب شد. حالا توضیحات را بنویس.";
});

async function generateImage(){
 const prompt = document.getElementById("prompt").value.trim();
 const style = document.getElementById("style").value;
 const file = photo.files[0];
 const button = document.getElementById("imageButton");

 if(!file){
  result.textContent = "لطفاً اول یک عکس از گالری انتخاب کن.";
  return;
 }

 if(!prompt){
  result.textContent = "لطفاً توضیحات تغییر عکس را بنویس.";
  return;
 }

 button.disabled = true;
 result.textContent = "در حال ساخت تصویر... لطفاً صبر کن.";

 try{
  const bitmap = await createImageBitmap(file);

  // کوچک کردن عکس برای سازگاری با مدل
  const scale = Math.min(1, 500 / Math.max(bitmap.width, bitmap.height));

  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(bitmap.width * scale));
  canvas.height = Math.max(1, Math.round(bitmap.height * scale));

  const ctx = canvas.getContext("2d");
  ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  bitmap.close();

  const blob = await new Promise(resolve =>
   canvas.toBlob(resolve, "image/jpeg", 0.85)
  );

  if(!blob){
   throw new Error("آماده‌سازی عکس ناموفق بود.");
  }

  const form = new FormData();
  form.append("prompt", prompt);
  form.append("style", style);
  form.append("photo", blob, "input.jpg");

  const response = await fetch("/generate", {
   method:"POST",
   body:form
  });

  const data = await response.json();

  if(!response.ok){
   throw new Error(data.message || "ساخت تصویر ناموفق بود.");
  }

  if(!data.image){
   throw new Error("تصویری از سرور دریافت نشد.");
  }

  result.innerHTML = "";
  result.appendChild(document.createTextNode("تصویر جدید آماده شد!"));

  const img = document.createElement("img");
  img.id = "output";
  img.src = "data:" + (data.mime || "image/png") + ";base64," + data.image;
  result.appendChild(img);

  const download = document.createElement("a");
  download.href = img.src;
  download.download = "AmirFilm-AI.png";
  download.textContent = "⬇️ ذخیره تصویر";
  download.style.display = "block";
  download.style.color = "white";
  download.style.margin = "15px";
  result.appendChild(download);

 }catch(error){
  result.textContent = "خطا: " + error.message;
 }finally{
  button.disabled = false;
 }
}

function showVideoMessage(){
 result.textContent = "ساخت ویدئوی واقعی هنوز فعال نشده است.";
}
</script>
</body>
</html>
"""


def cloudflare_request(model, fields, account_id, token):
    boundary = "----AmirFilm" + uuid.uuid4().hex
    body = bytearray()

    for name, value in fields:
        body.extend(("--" + boundary + "\\r\\n").encode())

        if isinstance(value, tuple):
            filename, content, content_type = value

            body.extend((
                f'Content-Disposition: form-data; name="{name}"; '
                f'filename="{filename}"\\r\\n'
            ).encode())

            body.extend(
                f"Content-Type: {content_type}\\r\\n\\r\\n".encode()
            )
            body.extend(content)
            body.extend(b"\\r\\n")

        else:
            body.extend(
                f'Content-Disposition: form-data; name="{name}"\\r\\n\\r\\n'
                .encode()
            )
            body.extend(str(value).encode("utf-8"))
            body.extend(b"\\r\\n")

    body.extend(("--" + boundary + "--\\r\\n").encode())

    url = (
        "https://api.cloudflare.com/client/v4/accounts/"
        + account_id + "/ai/run/" + model
    )

    req = urllib.request.Request(
        url,
        data=bytes(body),
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "multipart/form-data; boundary=" + boundary
        },
        method="POST"
    )

    with urllib.request.urlopen(req, timeout=240) as response:
        return response.read(), response.headers.get("Content-Type", "")


def translate_prompt(prompt, account_id, token):
    url = (
        "https://api.cloudflare.com/client/v4/accounts/"
        + account_id
        + "/ai/run/@cf/meta/llama-3.1-8b-instruct"
    )

    payload = {
        "messages": [
            {
                "role": "system",
                "content": (
                    "Translate the user's Persian image editing instruction "
                    "faithfully into English. Preserve all requested details. "
                    "Return only the translation."
                )
            },
            {"role": "user", "content": prompt}
        ],
        "max_tokens": 400,
        "temperature": 0.2
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json"
        },
        method="POST"
    )

    with urllib.request.urlopen(req, timeout=90) as response:
        data = json.loads(response.read().decode("utf-8"))

    translated = data.get("result", {}).get("response", "")

    if not translated.strip():
        raise ValueError("ترجمه توضیحات انجام نشد.")

    return translated.strip()


@app.route("/")
def home():
    return render_template_string(HTML)


@app.route("/generate", methods=["POST"])
def generate():
    prompt = request.form.get("prompt", "").strip()
    style = request.form.get("style", "photorealistic")
    photo = request.files.get("photo")

    if not prompt:
        return jsonify({"message": "توضیحات را بنویسید."}), 400

    if not photo or not photo.filename:
        return jsonify({"message": "لطفاً یک عکس انتخاب کنید."}), 400

    image_data = photo.read()

    if not image_data:
        return jsonify({"message": "فایل عکس خالی است."}), 400

    if len(image_data) > 8 * 1024 * 1024:
        return jsonify({"message": "حجم عکس بیش از حد مجاز است."}), 400

    account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    token = os.environ.get("CLOUDFLARE_API_TOKEN")

    if not account_id or not token:
        return jsonify({
            "message": "تنظیمات اتصال هوش مصنوعی کامل نیست."
        }), 500

    styles = {
        "photorealistic": "photorealistic realistic photography",
        "cartoon": "cartoon illustration",
        "anime": "anime art style",
        "3D render": "high quality 3D render",
        "digital painting": "digital painting"
    }

    try:
        english_prompt = translate_prompt(prompt, account_id, token)

        final_prompt = (
            "Edit the provided reference image according to this instruction: "
            + english_prompt
            + ". Preserve the original subject and identity unless the user "
            "explicitly asks to change them. "
            + styles.get(style, styles["photorealistic"])
        )

        model = "@cf/black-forest-labs/flux-2-klein-4b"

        content, content_type = cloudflare_request(
            model,
            [
                ("prompt", final_prompt),
                ("input_image_0", (
                    "input.jpg",
                    image_data,
                    "image/jpeg"
                )),
                ("width", "1024"),
                ("height", "1024")
            ],
            account_id,
            token
        )

        if content_type.startswith("image/"):
            encoded = base64.b64encode(content).decode("utf-8")
            return jsonify({
                "image": encoded,
                "mime": content_type.split(";")[0]
            })

        result = json.loads(content.decode("utf-8"))

        if result.get("success") is False:
            app.logger.error("Cloudflare response: %s", result)
            return jsonify({
                "message": "سرویس تصویر درخواست را نپذیرفت. تنظیمات حساب را بررسی کنید."
            }), 502

        output = result.get("result", {}).get("image")

        if output:
            if output.startswith("data:"):
                header, output = output.split(",", 1)
                mime = header.split(";")[0].replace("data:", "")
            else:
                mime = "image/png"

            return jsonify({
                "image": output,
                "mime": mime
            })

        app.logger.error("Unexpected Cloudflare response: %s", result)

        return jsonify({
            "message": "سرویس تصویر خروجی قابل استفاده نداد."
        }), 502

    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        app.logger.error("Cloudflare error: %s", detail)

        return jsonify({
            "message": "سرویس هوش مصنوعی خطا داد. دسترسی حساب یا تنظیمات را بررسی کنید."
        }), 502

    except Exception:
        app.logger.exception("Image editing failed")

        return jsonify({
            "message": "هنگام ساخت تصویر خطایی رخ داد."
        }), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)


import os
import json
import base64
import urllib.request
import urllib.error
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AmirFilm AI</title>
<style>
* { box-sizing: border-box; }

body {
    margin: 0;
    background: #101426;
    color: white;
    font-family: Tahoma, sans-serif;
    text-align: center;
}

header {
    padding: 25px 12px;
    background: #202b49;
    font-size: 25px;
    font-weight: bold;
}

main {
    max-width: 650px;
    margin: 25px auto;
    padding: 18px;
}

textarea, select {
    width: 100%;
    padding: 13px;
    border: 0;
    border-radius: 10px;
    font-family: Tahoma, sans-serif;
    font-size: 16px;
    margin: 8px 0 16px;
}

textarea {
    min-height: 120px;
    direction: rtl;
}

button {
    background: #6558ee;
    color: white;
    border: 0;
    padding: 14px 22px;
    margin: 8px;
    border-radius: 10px;
    font-size: 16px;
    cursor: pointer;
}

button:disabled {
    opacity: .6;
}

.upload-box {
    background: #202b49;
    border: 2px dashed #6558ee;
    border-radius: 15px;
    padding: 20px;
    margin: 20px 0;
}

#photoInput {
    display: none;
}

#preview {
    display: none;
    max-width: 100%;
    max-height: 350px;
    margin: 15px auto;
    border-radius: 12px;
}

#result {
    background: #202b49;
    padding: 18px;
    border-radius: 12px;
    margin-top: 20px;
    overflow-wrap: anywhere;
    white-space: pre-wrap;
}

#result img {
    display: block;
    max-width: 100%;
    height: auto;
    border-radius: 12px;
    margin: 15px auto;
}

footer {
    color: #aaa;
    padding: 25px;
}
</style>
</head>

<body>

<header>🎬 AmirFilm AI</header>

<main>

<h2>به استودیو هوش مصنوعی خوش آمدید</h2>

<p>عکس بساز یا عکس دلخواهت را از گالری انتخاب کن.</p>

<div class="upload-box">

<label for="photoInput">
📷 انتخاب عکس از گالری گوشی
</label>

<input
type="file"
id="photoInput"
accept="image/*"
>

<img id="preview" alt="پیش‌نمایش عکس">

<div>
<button type="button" id="removeButton">
🗑 حذف عکس
</button>
</div>

<p id="photoStatus">هنوز عکسی انتخاب نشده است.</p>

</div>

<p>توضیحات تصویر موردنظرت را بنویس:</p>

<textarea
id="prompt"
placeholder="مثلاً: یک خانه زیبا کنار دریا هنگام غروب"
></textarea>

<p>سبک تصویر را انتخاب کن:</p>

<select id="style">
<option value="photorealistic">عکس واقعی</option>
<option value="cartoon">کارتونی</option>
<option value="anime">انیمه</option>
<option value="3D render">سه‌بعدی</option>
<option value="digital painting">نقاشی دیجیتال</option>
</select>

<div>
<button id="imageButton" type="button">
🎨 ساخت تصویر
</button>

<button id="videoButton" type="button">
🎥 ساخت ویدئو
</button>
</div>

<div id="result">
آماده دریافت درخواست شما هستیم.
</div>

</main>

<footer>AmirFilm AI © 2026</footer>

<script>

const photoInput = document.getElementById('photoInput');
const preview = document.getElementById('preview');
const photoStatus = document.getElementById('photoStatus');
const removeButton = document.getElementById('removeButton');

let selectedPhoto = null;

photoInput.addEventListener('change', function() {

    const file = this.files[0];

    if (!file) return;

    if (!file.type.startsWith('image/')) {
        photoStatus.textContent = 'فایل انتخاب شده عکس نیست.';
        this.value = '';
        return;
    }

    if (file.size > 10 * 1024 * 1024) {
        photoStatus.textContent = 'حجم عکس باید کمتر از ۱۰ مگابایت باشد.';
        this.value = '';
        return;
    }

    selectedPhoto = file;

    const reader = new FileReader();

    reader.onload = function(event) {
        preview.src = event.target.result;
        preview.style.display = 'block';
        photoStatus.textContent = 'عکس با موفقیت انتخاب شد.';
    };

    reader.onerror = function() {
        photoStatus.textContent = 'خواندن عکس ناموفق بود.';
    };

    reader.readAsDataURL(file);
});

removeButton.addEventListener('click', function() {

    selectedPhoto = null;
    photoInput.value = '';
    preview.src = '';
    preview.style.display = 'none';

    photoStatus.textContent = 'عکس حذف شد.';

});

async function generateImage() {

    const prompt = document.getElementById('prompt').value.trim();
    const style = document.getElementById('style').value;
    const result = document.getElementById('result');
    const button = document.getElementById('imageButton');

    if (!prompt) {
        result.textContent = 'لطفاً توضیحات تصویر را بنویسید.';
        return;
    }

    button.disabled = true;

    result.textContent =
        'در حال ترجمه و ساخت تصویر هستیم...';

    try {

        const response = await fetch('/generate', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                type: 'image',
                prompt: prompt,
                style: style
            })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.message || 'ساخت تصویر ناموفق بود.');
        }

        if (!data.image) {
            throw new Error('تصویری دریافت نشد.');
        }

        result.textContent = 'تصویر شما آماده شد!';

        if (data.translated_prompt) {

            const translation = document.createElement('p');

            translation.textContent =
                'ترجمه انگلیسی: ' + data.translated_prompt;

            result.appendChild(translation);
        }

        const img = document.createElement('img');

        img.src = 'data:image/png;base64,' + data.image;

        img.alt = 'تصویر ساخته شده توسط AmirFilm AI';

        result.appendChild(img);

    } catch (error) {

        result.textContent = error.message ||
            'خطا در ارتباط با سرور.';

    } finally {

        button.disabled = false;

    }
}

function showVideoMessage() {

    document.getElementById('result').textContent =
        'ساخت ویدئو هنوز به سرویس تولید ویدئو متصل نشده است.';

}

document.getElementById('imageButton')
    .addEventListener('click', generateImage);

document.getElementById('videoButton')
    .addEventListener('click', showVideoMessage);

</script>

</body>
</html>
"""


def cloudflare_request(model, payload, account_id, api_token, timeout=180):

    url = (
        "https://api.cloudflare.com/client/v4/accounts/"
        f"{account_id}/ai/run/{model}"
    )

    body = json.dumps(payload).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json"
        },
        method="POST"
    )

    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read(), response.headers.get("Content-Type", "")


def translate_prompt(prompt, account_id, api_token):

    model = "@cf/meta/llama-3.1-8b-instruct"

    messages = [
        {
            "role": "system",
            "content": (
                "Translate the Persian text faithfully into English. "
                "Do not add details. Preserve all objects, animals, "
                "colors, actions and relationships. Return only translation."
            )
        },
        {
            "role": "user",
            "content": prompt
        }
    ]

    content, _ = cloudflare_request(
        model,
        {
            "messages": messages,
            "max_tokens": 400,
            "temperature": 0.2
        },
        account_id,
        api_token,
        timeout=90
    )

    result = json.loads(content.decode("utf-8"))

    translated = result.get("result", {}).get("response", "")

    if not translated or not translated.strip():
        raise ValueError("ترجمه توضیحات انجام نشد.")

    return translated.strip()


@app.route("/")
def home():
    return render_template_string(HTML)


@app.route("/generate", methods=["POST"])
def generate():

    data = request.get_json(silent=True) or {}

    prompt = str(data.get("prompt", "")).strip()
    kind = data.get("type", "")
    style = data.get("style", "photorealistic")

    if not prompt:
        return jsonify({
            "message": "توضیحات خالی است."
        }), 400

    if kind != "image":
        return jsonify({
            "message": "فعلاً فقط ساخت تصویر فعال است."
        }), 400

    style_prompts = {
        "photorealistic": "photorealistic professional photography",
        "cartoon": "colorful cartoon illustration",
        "anime": "Japanese anime art style",
        "3D render": "high quality 3D render",
        "digital painting": "detailed digital painting"
    }

    style_prompt = style_prompts.get(
        style,
        style_prompts["photorealistic"]
    )

    account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    api_token = os.environ.get("CLOUDFLARE_API_TOKEN")

    if not account_id or not api_token:
        return jsonify({
            "message": "تنظیمات اتصال هوش مصنوعی کامل نیست."
        }), 500

    try:

        english_prompt = translate_prompt(
            prompt,
            account_id,
            api_token
        )

        final_prompt = english_prompt + ", " + style_prompt

        image_model = "@cf/black-forest-labs/flux-1-schnell"

        content, content_type = cloudflare_request(
            image_model,
            {"prompt": final_prompt},
            account_id,
            api_token,
            timeout=180
        )

        if "image/" in content_type:

            image_data = base64.b64encode(content).decode("utf-8")

        else:

            result = json.loads(content.decode("utf-8"))

            image_data = result.get(
                "result", {}
            ).get("image")

            if not image_data:
                return jsonify({
                    "message": "تصویر دریافت نشد."
                }), 502

            if image_data.startswith("data:"):
                image_data = image_data.split(",", 1)[1]

        return jsonify({
            "image": image_data,
            "translated_prompt": english_prompt
        })

    except urllib.error.HTTPError as error:

        try:
            detail = error.read().decode("utf-8")
            info = json.loads(detail)

            message = info.get(
                "errors", [{}]
            )[0].get(
                "message",
                "خطا در سرویس Cloudflare"
            )

        except Exception:
            message = "خطا در ارتباط با سرویس هوش مصنوعی."

        app.logger.error("Cloudflare error: %s", message)

        return jsonify({
            "message": "خطا در ساخت تصویر: " + message
        }), 502

    except Exception:

        app.logger.exception("Image generation failed")

        return jsonify({
            "message": "خطایی هنگام ساخت تصویر رخ داد."
        }), 500


if __name__ == "__main__":

    port = int(os.environ.get("PORT", 10000))

    app.run(
        host="0.0.0.0",
        port=port
    )

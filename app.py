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
select { background: white; }
button {
    background: #6558ee;
    color: white;
    border: 0;
    padding: 14px 22px;
    margin: 8px;
    border-radius: 10px;
    font-size: 17px;
    cursor: pointer;
}
button:disabled { opacity: .6; cursor: wait; }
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
    margin: 15px auto 0;
}
footer { color: #aaa; padding: 25px; }
</style>
</head>
<body>
<header>🎬 AmirFilm AI</header>
<main>
    <h2>به استودیو هوش مصنوعی خوش آمدید</h2>
    <p>توضیحات تصویر موردنظرت را به فارسی بنویس.</p>

    <textarea id="prompt" placeholder="مثلاً: یک خانه زیبا کنار دریا هنگام غروب"></textarea>

    <p>سبک تصویر را انتخاب کن:</p>
    <select id="style">
        <option value="photorealistic">عکس واقعی</option>
        <option value="cartoon">کارتونی</option>
        <option value="anime">انیمه</option>
        <option value="3D render">سه‌بعدی</option>
        <option value="digital painting">نقاشی دیجیتال</option>
    </select>

    <div>
        <button id="imageButton" type="button">🎨 ساخت تصویر</button>
        <button id="videoButton" type="button">🎥 ساخت ویدئو</button>
    </div>

    <div id="result">آماده دریافت درخواست شما هستیم.</div>
</main>
<footer>AmirFilm AI © 2026</footer>

<script>
document.addEventListener('DOMContentLoaded', function () {
    const imageButton = document.getElementById('imageButton');
    const videoButton = document.getElementById('videoButton');

    imageButton.addEventListener('click', generateImage);
    videoButton.addEventListener('click', showVideoMessage);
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
    result.textContent = 'در حال ترجمه و ساخت تصویر هستیم... لطفاً صبر کنید.';

    try {
        const response = await fetch('/generate', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                type: 'image',
                prompt: prompt,
                style: style
            })
        });

        const responseText = await response.text();
        let data;

        try {
            data = JSON.parse(responseText);
        } catch (parseError) {
            throw new Error('پاسخ سرور قابل خواندن نیست. صفحه را تازه‌سازی کنید.');
        }

        if (!response.ok) {
            result.textContent = data.message || 'ساخت تصویر ناموفق بود.';
            return;
        }

        if (!data.image) {
            result.textContent = data.message || 'تصویری از سرور دریافت نشد.';
            return;
        }

        result.textContent = 'تصویر شما آماده شد!';

        if (data.translated_prompt) {
            const translation = document.createElement('p');
            translation.textContent = 'ترجمه انگلیسی: ' + data.translated_prompt;
            result.appendChild(translation);
        }

        const img = document.createElement('img');
        img.src = 'data:image/png;base64,' + data.image;
        img.alt = 'تصویر ساخته شده توسط AmirFilm AI';
        result.appendChild(img);

    } catch (error) {
        result.textContent = error.message || 'خطا در ارتباط با سرور. دوباره تلاش کنید.';
    } finally {
        button.disabled = false;
    }
}

function showVideoMessage() {
    document.getElementById('result').textContent =
        'قابلیت ساخت ویدئو هنوز فعال نشده است.';
}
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
                "You are a literal Persian-to-English translator for image prompts. "
                "Translate the user's text faithfully into English. Do not summarize, "
                "rewrite creatively, infer, embellish, or replace any noun. Preserve "
                "the exact identity and species of every animal, person, and object. "
                "For example, 'گربه' means 'cat' and must never become 'tiger'; "
                "'سگ' means 'dog'. Preserve colors, counts, actions, locations, and "
                "relationships exactly. Do not add details that are not in the source. "
                "Return only the English translation."
            )
        },
        {"role": "user", "content": prompt}
    ]

    content, _ = cloudflare_request(
        model,
        {"messages": messages, "max_tokens": 400, "temperature": 0.2},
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
        return jsonify({"message": "توضیحات خالی است."}), 400

    if kind != "image":
        return jsonify({
            "message": "فعلاً فقط ساخت تصویر فعال است."
        }), 400

    style_prompts = {
        "photorealistic": "photorealistic, realistic professional photography",
        "cartoon": "colorful cartoon illustration",
        "anime": "Japanese anime art style",
        "3D render": "high quality 3D rendered image",
        "digital painting": "detailed digital painting"
    }
    style_prompt = style_prompts.get(
        style, style_prompts["photorealistic"]
    )

    account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    api_token = os.environ.get("CLOUDFLARE_API_TOKEN")

    if not account_id or not api_token:
        return jsonify({
            "message": "تنظیمات اتصال به هوش مصنوعی کامل نیست."
        }), 500

    try:
        english_prompt = translate_prompt(prompt, account_id, api_token)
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
            return jsonify({
                "image": image_data,
                "translated_prompt": english_prompt
            })

        result = json.loads(content.decode("utf-8"))
        image_data = result.get("result", {}).get("image")

        if not image_data:
            return jsonify({
                "message": "تصویر دریافت نشد. دوباره تلاش کنید."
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
            message = info.get("errors", [{}])[0].get(
                "message", "خطا در سرویس Cloudflare"
            )
        except Exception:
            message = "خطا در ارتباط با سرویس هوش مصنوعی."

        app.logger.error("Cloudflare API error: %s", message)
        return jsonify({
            "message": "خطا در ترجمه یا ساخت تصویر: " + message
        }), 502

    except Exception:
        app.logger.exception("Image generation failed")
        return jsonify({
            "message": "خطایی هنگام ترجمه یا ساخت تصویر رخ داد."
        }), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

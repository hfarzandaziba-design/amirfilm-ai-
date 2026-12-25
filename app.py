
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
body {
    margin: 0;
    background: #101426;
    color: white;
    font-family: Tahoma, sans-serif;
    text-align: center;
}
header {
    padding: 28px;
    background: #202b49;
    font-size: 25px;
    font-weight: bold;
}
main {
    max-width: 600px;
    margin: 35px auto;
    padding: 20px;
}
textarea {
    width: 90%;
    height: 110px;
    padding: 12px;
    border-radius: 12px;
    font-size: 16px;
    direction: rtl;
}
button {
    background: #6558ee;
    color: white;
    border: 0;
    padding: 14px 25px;
    margin: 12px;
    border-radius: 10px;
    font-size: 17px;
}
#result {
    background: #202b49;
    padding: 18px;
    border-radius: 12px;
    margin-top: 20px;
}
#result img {
    max-width: 100%;
    border-radius: 12px;
    margin-top: 15px;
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
<p>توضیحات تصویر یا ویدئوی موردنظرت را بنویس.</p>
<textarea id="prompt" placeholder="اینجا فارسی بنویس..."></textarea>
<div>
<button onclick="generate('image')">🎨 ساخت تصویر</button>
<button onclick="generate('video')">🎥 ساخت ویدئو</button>
</div>
<div id="result">آماده دریافت درخواست شما هستیم.</div>
</main>
<footer>AmirFilm AI © 2026</footer>

<script>
async function generate(type) {
    const prompt = document.getElementById('prompt').value.trim();
    const result = document.getElementById('result');

    if (!prompt) {
        result.innerText = 'لطفاً توضیحات را بنویسید.';
        return;
    }

    if (type === 'video') {
        result.innerText = 'ساخت ویدئو هنوز فعال نشده است.';
        return;
    }

    result.innerText = 'در حال ترجمه فارسی و ساخت تصویر... لطفاً صبر کنید.';

    try {
        const response = await fetch('/generate', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({type: type, prompt: prompt})
        });

        const data = await response.json();

        if (!response.ok) {
            result.innerText = data.message || 'ساخت تصویر ناموفق بود.';
            return;
        }

        if (data.image) {
            result.innerText = 'تصویر شما آماده شد!';
            const img = document.createElement('img');
            img.src = 'data:image/png;base64,' + data.image;
            img.alt = 'تصویر ساخته شده';
            result.appendChild(img);
        } else {
            result.innerText = data.message || 'پاسخی دریافت نشد.';
        }

    } catch (error) {
        result.innerText = 'خطا در ارتباط با سرور. دوباره تلاش کنید.';
    }
}
</script>
</body>
</html>
"""


def cloudflare_request(model, payload, account_id, api_token):
    url = (
        f"https://api.cloudflare.com/client/v4/accounts/"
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

    with urllib.request.urlopen(req, timeout=180) as response:
        return response.read(), response.headers.get("Content-Type", "")


def translate_prompt(prompt, account_id, api_token):
    model = "@cf/qwen/qwen3.8-27b"

    payload = {
        "messages": [
            {
                "role": "system",
                "content": (
                    "Translate the user's Persian image description "
                    "into clear, detailed English for an image generator. "
                    "Preserve every object, color, action, location and "
                    "style. Do not add new objects or explanations. "
                    "Return only the English translation."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        "temperature": 0.2,
        "max_tokens": 400
    }

    content, content_type = cloudflare_request(
        model, payload, account_id, api_token
    )

    result = json.loads(content.decode("utf-8"))
    output = result.get("result", {})

    translated = output.get("response")

    if not translated and output.get("choices"):
        translated = (
            output["choices"][0]
            .get("message", {})
            .get("content")
        )

    if not translated:
        raise Exception("متن ترجمه‌شده دریافت نشد.")

    return translated.strip()


@app.route("/")
def home():
    return render_template_string(HTML)


@app.route("/generate", methods=["POST"])
def generate():
    data = request.get_json() or {}

    prompt = data.get("prompt", "").strip()
    kind = data.get("type", "")

    if not prompt:
        return jsonify({"message": "توضیحات خالی است."}), 400

    if kind != "image":
        return jsonify({
            "message": "فعلاً فقط ساخت تصویر فعال است."
        }), 400

    account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    api_token = os.environ.get("CLOUDFLARE_API_TOKEN")

    if not account_id or not api_token:
        return jsonify({
            "message": "تنظیمات اتصال به هوش مصنوعی کامل نیست."
        }), 500

    try:
        # ترجمه توضیحات فارسی به انگلیسی
        english_prompt = translate_prompt(
            prompt, account_id, api_token
        )

        app.logger.info("Prompt translation completed.")

        # ساخت تصویر با متن انگلیسی
        model = "@cf/black-forest-labs/flux-1-schnell"

        content, content_type = cloudflare_request(
            model,
            {"prompt": english_prompt},
            account_id,
            api_token
        )

        if "image/" in content_type:
            image_data = base64.b64encode(content).decode("utf-8")
            return jsonify({"image": image_data})

        result = json.loads(content.decode("utf-8"))
        image_data = result.get("result", {}).get("image")

        if not image_data:
            return jsonify({
                "message": "تصویر دریافت نشد. دوباره تلاش کنید."
            }), 502

        if image_data.startswith("data:"):
            image_data = image_data.split(",", 1)[1]

        return jsonify({"image": image_data})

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

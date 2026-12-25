
import os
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

<textarea id="prompt" placeholder="اینجا بنویس..."></textarea>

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

    result.innerText = 'در حال ارسال درخواست...';

    try {
        const response = await fetch('/generate', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({type: type, prompt: prompt})
        });

        const data = await response.json();
        result.innerText = data.message;
    } catch (error) {
        result.innerText = 'خطا در ارتباط با سرور.';
    }
}
</script>
</body>
</html>
"""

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

    if kind not in ["image", "video"]:
        return jsonify({"message": "نوع درخواست نامعتبر است."}), 400

    return jsonify({
        "message": "درخواست دریافت شد؛ موتور هوش مصنوعی هنوز متصل نشده است."
    })

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

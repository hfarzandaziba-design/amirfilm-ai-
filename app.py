
import os
import json
import base64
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
 margin:0;background:#101322;color:white;
 font-family:Tahoma,Arial,sans-serif;
 padding:18px;
}
.container{max-width:650px;margin:auto}
header{text-align:center;padding:20px 5px}
h1{color:#a78bfa;font-size:30px;margin:5px}
.subtitle{color:#b9bdd0;font-size:14px}
.card{
 background:#1b2034;border:1px solid #343b57;
 border-radius:18px;padding:18px;margin:15px 0;
}
label{display:block;margin:12px 0 8px}
textarea,input[type=text]{
 width:100%;padding:14px;border-radius:12px;
 border:1px solid #414969;background:#111729;
 color:white;font-size:15px;
}
textarea{height:110px;resize:vertical}
input[type=file]{width:100%;padding:12px;background:#111729;
 border-radius:12px;color:white}
button{
 width:100%;padding:15px;border:0;border-radius:12px;
 background:#805ad5;color:white;font-size:17px;
 font-weight:bold;margin-top:15px;cursor:pointer
}
button:disabled{opacity:.5}
#preview,#result{
 display:none;width:100%;border-radius:14px;
 margin-top:15px
}
#status{color:#f6d88b;text-align:center;margin-top:15px}
.small{color:#aeb5cc;font-size:12px;line-height:2}
footer{text-align:center;color:#8189a5;font-size:12px;padding:20px}
</style>
</head>
<body>
<div class="container">
<header>
<h1>AmirFilm AI</h1>
<div class="subtitle">استودیوی هوش مصنوعی تصویر</div>
</header>

<div class="card">
<h3>ساخت تصویر با هوش مصنوعی</h3>

<label>توضیح تصویر موردنظر</label>
<textarea id="prompt" placeholder="مثلاً: یک منظره طبیعی زیبا با نور سینمایی و کیفیت بالا"></textarea>

<label>انتخاب عکس از گالری (اختیاری)</label>
<input id="photo" type="file" accept="image/*">
<img id="preview">

<button id="generate" onclick="generateImage()">ساخت تصویر</button>
<div id="status"></div>
<img id="result">
<p class="small">
توجه: عکس انتخابی فعلاً برای پیش‌نمایش است و به مدل تولید تصویر ارسال نمی‌شود.
</p>
</div>

<div class="card">
<h3>تولید ویدئو</h3>
<p class="small">
بخش ویدئو در انتظار اتصال به سرویس تخصصی تولید ویدئو است.
در این نسخه تولید ویدئوی واقعی هنوز فعال نیست.
</p>
</div>

<footer>AmirFilm AI © 2026</footer>
</div>

<script>
const photo=document.getElementById("photo");
const preview=document.getElementById("preview");
photo.addEventListener("change",()=>{
 const file=photo.files[0];
 if(!file)return;
 preview.src=URL.createObjectURL(file);
 preview.style.display="block";
});

async function generateImage(){
 const prompt=document.getElementById("prompt").value.trim();
 const button=document.getElementById("generate");
 const status=document.getElementById("status");
 const result=document.getElementById("result");

 if(!prompt){
  status.textContent="لطفاً توضیح تصویر را بنویس.";
  return;
 }

 button.disabled=true;
 status.textContent="در حال ساخت تصویر... لطفاً صبر کن.";
 result.style.display="none";

 try{
  const response=await fetch("/generate",{
   method:"POST",
   headers:{"Content-Type":"application/json"},
   body:JSON.stringify({prompt})
  });

  const data=await response.json();

  if(!response.ok)throw new Error(data.error||"ساخت تصویر ناموفق بود.");

  result.src="data:image/png;base64,"+data.image;
  result.style.display="block";
  status.textContent="تصویر با موفقیت ساخته شد.";
 }catch(error){
  status.textContent="خطا: "+error.message;
 }finally{
  button.disabled=false;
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
    account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    api_token = os.environ.get("CLOUDFLARE_API_TOKEN")

    if not account_id or not api_token:
        return jsonify({
            "error": "کلیدهای Cloudflare در تنظیمات Render ثبت نشده‌اند."
        }), 500

    data = request.get_json(silent=True) or {}
    prompt = str(data.get("prompt", "")).strip()

    if not prompt:
        return jsonify({"error": "توضیح تصویر خالی است."}), 400

    url = (
        "https://api.cloudflare.com/client/v4/accounts/"
        + account_id
        + "/ai/run/@cf/black-forest-labs/flux-1-schnell"
    )

    payload = json.dumps({
        "prompt": prompt
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Authorization": "Bearer " + api_token,
            "Content-Type": "application/json"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=120) as response:
            result = json.loads(response.read().decode("utf-8"))

        image_data = result.get("result", {}).get("image")

        if not image_data:
            return jsonify({
                "error": "سرویس تصویر خروجی قابل استفاده برنگرداند."
            }), 502

        return jsonify({"image": image_data})

    except urllib.error.HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        return jsonify({
            "error": "خطای سرویس Cloudflare: " + details[:500]
        }), 502

    except Exception as error:
        return jsonify({
            "error": "ارتباط با سرویس برقرار نشد: " + str(error)
        }), 502

@app.errorhandler(413)
def too_large(error):
    return jsonify({"error": "حجم فایل بیش از حد مجاز است."}), 413

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

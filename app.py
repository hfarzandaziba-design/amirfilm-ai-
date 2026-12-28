def cloudflare_image_request(prompt, image_data, width, height):
    account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    token = os.environ.get("CLOUDFLARE_API_TOKEN")

    if not account_id or not token:
        raise Exception("کلیدهای Cloudflare در تنظیمات Render وارد نشده‌اند.")

    model = "@cf/black-forest-labs/flux-2-klein-4b"
    url = (
        "https://api.cloudflare.com/client/v4/accounts/"
        + account_id + "/ai/run/" + model
    )

    boundary = "----AmirFilm" + uuid.uuid4().hex
    body = bytearray()

    fields = {
        "prompt": prompt,
        "width": str(width),
        "height": str(height)
    }

    for name, value in fields.items():
        body.extend(("--" + boundary + "\r\n").encode("utf-8"))
        body.extend(
            ('Content-Disposition: form-data; name="' + name + '"\r\n\r\n')
            .encode("utf-8")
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
        "Content-Type": "multipart/form-data; boundary=" + boundary
    }

    req = urllib.request.Request(
        url,
        data=bytes(body),
        headers=headers,
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=180) as response:
            result = json.loads(response.read().decode("utf-8"))

    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise Exception("خطای Cloudflare: " + detail[:700])

    except urllib.error.URLError as error:
        raise Exception("خطای اتصال: " + str(error.reason))

    if not result.get("success"):
        raise Exception(str(result.get("errors", "خطای سرویس هوش مصنوعی")))

    image = result.get("result", {}).get("image")

    if not image:
        raise Exception("سرویس تصویری برنگرداند.")

    return image

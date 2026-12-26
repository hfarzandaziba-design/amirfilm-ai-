
def cloudflare_request(model, fields, account_id, token):
    boundary = "----AmirFilm" + uuid.uuid4().hex
    body = bytearray()

    for name, value in fields:
        body.extend(("--" + boundary + "\r\n").encode("utf-8"))

        if isinstance(value, tuple):
            filename, content, content_type = value

            body.extend(
                (
                    f'Content-Disposition: form-data; name="{name}"; '
                    f'filename="{filename}"\r\n'
                ).encode("utf-8")
            )

            body.extend(
                f"Content-Type: {content_type}\r\n\r\n".encode("utf-8")
            )
            body.extend(content)
            body.extend(b"\r\n")

        else:
            body.extend(
                f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
                .encode("utf-8")
            )
            body.extend(str(value).encode("utf-8"))
            body.extend(b"\r\n")

    body.extend(("--" + boundary + "--\r\n").encode("utf-8"))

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

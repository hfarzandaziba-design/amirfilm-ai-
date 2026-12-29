
def cloudflare_multipart_request(model, fields, timeout=300):
    import urllib.request
    import urllib.error

    account_id, api_token = get_cloudflare_settings()
    boundary = "----AmirFilmBoundary" + uuid.uuid4().hex
    chunks = []

    for field_name, field_value in fields.items():
        chunks.append(f"--{boundary}\r\n".encode())

        if isinstance(field_value, tuple):
            filename, file_bytes, mime_type = field_value
            chunks.append(
                (
                    f'Content-Disposition: form-data; name="{field_name}"; '
                    f'filename="{filename}"\r\n'
                    f'Content-Type: {mime_type}\r\n\r\n'
                ).encode()
            )
            chunks.append(file_bytes)
        else:
            chunks.append(
                f'Content-Disposition: form-data; name="{field_name}"\r\n\r\n'.encode()
            )
            chunks.append(str(field_value).encode("utf-8"))

        chunks.append(b"\r\n")

    chunks.append(f"--{boundary}--\r\n".encode())
    body = b"".join(chunks)

    url = (
        f"https://api.cloudflare.com/client/v4/accounts/"
        f"{account_id}/ai/run/{model}"
    )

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
            return response.read()

    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", "replace")
        app.logger.error(
            "Cloudflare HTTP %s: %s", exc.code, error_body[:2500]
        )

        try:
            parsed = json.loads(error_body)
            errors = parsed.get("errors") or []
            details = [
                f'{item.get("code", "")}: {item.get("message", "")}'
                for item in errors
            ]
            detail = " | ".join(details)
        except Exception:
            detail = error_body[:500]

        if exc.code in (401, 403):
            raise RuntimeError(
                "دسترسی Cloudflare رد شد؛ توکن و مجوز Workers AI را بررسی کنید. "
                + detail
            )

        if exc.code == 429:
            raise RuntimeError(
                "Cloudflare درخواست را محدود کرده است. "
                "سهمیه، محدودیت نرخ درخواست و ظرفیت سرویس را بررسی کنید. "
                + detail
            )

        if exc.code == 404:
            raise RuntimeError("مدل تصویرساز پیدا نشد. " + detail)

        raise RuntimeError(
            detail or f"خطای Cloudflare با کد HTTP {exc.code}"
        )

    except Exception as exc:
        if isinstance(exc, RuntimeError):
            raise
        app.logger.exception("Cloudflare connection error")
        raise RuntimeError(
            "ارتباط با Cloudflare برقرار نشد؛ اتصال و سرویس را بررسی کنید."
        ) from exc

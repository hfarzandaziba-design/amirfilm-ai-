def render_motion_video(image_bytes, output_path, seconds=4, fps=12, width=360, height=640):
    try:
        with Image.open(io.BytesIO(image_bytes)) as source_image:
            source = ImageOps.exif_transpose(source_image).convert("RGB")
            base = ImageOps.fit(
                source,
                (width, height),
                method=Image.Resampling.BILINEAR
            )

    except Exception as exc:
        raise RuntimeError("تصویر برای ساخت ویدئو قابل پردازش نیست.") from exc

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()

    command = [
        ffmpeg,
        "-y",
        "-hide_banner",
        "-loglevel", "error",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-s", f"{width}x{height}",
        "-pix_fmt", "rgb24",
        "-r", str(fps),
        "-i", "-",
        "-an",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "28",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(output_path)
    ]

    with tempfile.TemporaryFile() as err_file:
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=err_file
        )

        try:
            total = seconds * fps

            for i in range(total):
                t = i / max(total - 1, 1)
                zoom = 1.0 + 0.06 * t

                crop_w = max(1, int(width / zoom))
                crop_h = max(1, int(height / zoom))

                left = int((width - crop_w) * t)
                top = int((height - crop_h) / 2)

                frame = base.crop((
                    left,
                    top,
                    left + crop_w,
                    top + crop_h
                ))

                frame = frame.resize(
                    (width, height),
                    Image.Resampling.BILINEAR
                )

                process.stdin.write(frame.tobytes())

            process.stdin.close()
            code = process.wait(timeout=90)

            if code != 0:
                err_file.seek(0)
                detail = err_file.read().decode("utf-8", "replace")[-800:]
                raise RuntimeError("ساخت ویدئو ناموفق بود: " + detail)

        except Exception:
            if process.poll() is None:
                process.kill()
                process.wait()
            raise

    if not output_path.exists() or output_path.stat().st_size < 1000:
        raise RuntimeError("فایل ویدئو ساخته نشد.")

from pathlib import Path
import yt_dlp


def download_tiktok(url: str, output_dir: str) -> str:
    output_template = str(Path(output_dir) / "%(id)s.%(ext)s")
    options = {
        "outtmpl": output_template,
        "format": "best[ext=mp4]/best",
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "retries": 2,
        "fragment_retries": 2,
        "socket_timeout": 25,
    }

    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=True)
        requested = info.get("requested_downloads") or []
        candidates = [item.get("filepath") for item in requested if item.get("filepath")]
        if not candidates and info.get("_filename"):
            candidates.append(info["_filename"])

        for candidate in candidates:
            path = Path(candidate)
            if path.is_file():
                return str(path)

        # Fallback: find the downloaded media file in the temporary directory.
        files = [p for p in Path(output_dir).iterdir() if p.is_file()]
        if files:
            return str(max(files, key=lambda p: p.stat().st_size))

    raise RuntimeError("لم يتم العثور على ملف فيديو بعد التنزيل.")

import argparse
import json
import subprocess
import hashlib
from pathlib import Path

def inspect_video(path):
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams",
         "-show_format", "-of", "json", str(path)],
        capture_output=True, text=True, check=True
    )
    data = json.loads(result.stdout)
    streams = data.get("streams", [])
    video = next((s for s in streams
                  if s["codec_type"] == "video"), {})
    audio = any(s["codec_type"] == "audio" for s in streams)
    width = video.get("width", 0)
    height = video.get("height", 0)
    duration = float(data["format"].get("duration", 0))
    checks = {
        "vertical_1080p_or_higher": width >= 1080 and height >= 1920 and height > width,
        "audio_present": audio,
        "valid_duration": 0 < duration <= 180
    }
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            digest.update(chunk)

    return {
        "resolution": f"{width}x{height}",
        "duration_seconds": duration,
        "sha256": digest.hexdigest(),
        "checks": checks,
        "technical_status": "PASS" if all(checks.values()) else "FAIL",
        "copyright_status": "REVIEW_REQUIRED",
        "publishing_approved": False
    }

parser = argparse.ArgumentParser()
parser.add_argument("video", type=Path)
args = parser.parse_args()

if not args.video.is_file():
    parser.error("Video file not found")

print(json.dumps(inspect_video(args.video), indent=2))

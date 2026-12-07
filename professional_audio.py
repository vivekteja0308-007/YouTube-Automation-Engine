import json
import wave
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ID = "2856c47a4deb"
AUDIO = ROOT / ("dialogue_" + ID + "_voice_cfeb3ebf")
FILM = ROOT / "TECH_UNLOCKED_FIRST_FILM.mp4"
OUTPUT = ROOT / "TECH_UNLOCKED_AUDIO_FIXED.mp4"
MASTER = ROOT / "master_dialogue.wav"

story = json.loads(
    (ROOT / ("story_" + ID + ".json")).read_text(
        encoding="utf-8-sig"
    )
)
report = json.loads(
    (AUDIO / "timing_report.json").read_text(
        encoding="utf-8-sig"
    )
)

rate = 24000
timeline = bytearray(30 * rate * 2)

for scene, record in zip(story["scenes"], report):
    position = round((scene["start"] + 0.4) * rate) * 2
    limit = round(scene["end"] * rate) * 2

    for track in record["tracks"]:
        with wave.open(str(AUDIO / track["file"]), "rb") as w:
            if (w.getframerate(), w.getnchannels(),
                w.getsampwidth()) != (rate, 1, 2):
                raise RuntimeError("Unexpected audio format")

            data = w.readframes(w.getnframes())

        if position + len(data) > limit:
            raise RuntimeError("Dialogue exceeds scene duration")

        timeline[position:position + len(data)] = data
        position += len(data) + int(0.15 * rate) * 2

with wave.open(str(MASTER), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(rate)
    w.writeframes(timeline)

subprocess.run([
    "ffmpeg", "-hide_banner", "-nostdin", "-n",
    "-i", str(MASTER),
    "-af", "aresample=44100",
    "-ac", "2", "-c:a", "aac",
    "-b:a", "128k", "-threads", "1",
    str(ROOT / "master_dialogue.m4a")
], check=True, timeout=30)

subprocess.run([
    "ffmpeg", "-hide_banner", "-nostdin", "-n",
    "-i", str(FILM),
    "-i", str(ROOT / "master_dialogue.m4a"),
    "-map", "0:v:0", "-map", "1:a:0",
    "-c", "copy", "-t", "30",
    "-movflags", "+faststart", str(OUTPUT)
], check=True, timeout=30)

print("AUDIO REBUILD COMPLETED:", OUTPUT)

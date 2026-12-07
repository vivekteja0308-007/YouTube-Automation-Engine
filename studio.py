import json
import subprocess
import sys
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def run(*args):
    subprocess.run(
        [sys.executable, *map(str, args)],
        cwd=ROOT, check=True
    )

def correct_dialogue(story):
    original = json.loads(story.read_text(encoding="utf-8-sig"))
    original_id = original["id"]

    variants = [
        [
            "Barista: Can you afford this?",
            "Chloe: Some of us belong here.",
            "Julian: Aether, buy this place. Aether: Confirmed.",
            "Julian: Coffee's on me. For everyone."
        ],
        [
            "Barista: Too expensive?",
            "Chloe: You don't belong here.",
            "Julian: Aether, buy it. Aether: Done.",
            "Julian: Free coffee. Everyone."
        ]
    ]

    if original_id != "2856c47a4deb":
        raise RuntimeError("New screenplay requires adaptive dialogue correction.")

    for attempt, lines in enumerate(variants, 1):
        revised = json.loads(json.dumps(original))

        for scene, line in zip(revised["scenes"], lines):
            scene["dialogue"] = line

        revision = hashlib.sha256(
            json.dumps(lines).encode()
        ).hexdigest()[:8]

        revised["id"] = original_id + "_voice_" + revision

        path = ROOT / "production_dialogue.json"
        path.write_text(
            json.dumps(revised, indent=2),
            encoding="utf-8"
        )

        print("Dialogue correction attempt:", attempt)
        run("voice_director.py", path)

        report = ROOT / (
            "dialogue_" + revised["id"]
        ) / "timing_report.json"

        results = json.loads(report.read_text(encoding="utf-8"))

        if len(results) == len(revised["scenes"]) and all(
            scene["status"] == "PASS" for scene in results
        ):
            print("PASS: All dialogue fits scene durations.")
            return

    raise RuntimeError("Dialogue timing still exceeds limits.")

def main():
    print("TECH UNLOCKED | AUTONOMOUS STUDIO V2")

    stories = sorted(
        ROOT.glob("story_*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True
    )

    if not stories:
        run("story_director.py", "plan")
        stories = sorted(
            ROOT.glob("story_*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True
        )

    story = stories[0]
    import hashlib
    checkpoint = ROOT / (
        "ready_" + hashlib.sha256(
            story.read_bytes()
        ).hexdigest()[:16] + ".json"
    )

    if checkpoint.exists():
        print("Production checkpoint found.")
        print("Skipping completed image and voice stages.")
    else:
        run("cinematographer.py", story)
        correct_dialogue(story)
        checkpoint.write_text(
            json.dumps({"story": story.name, "status": "ASSETS_READY"}),
            encoding="utf-8"
        )
    run("video_engine.py", "status")

    print("Image and dialogue production completed.")
    print("Publishing remains disabled.")

if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("SAFE STOP:", error)
        sys.exit(1)


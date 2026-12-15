from pathlib import Path
import yaml
from find_clips.twitch_clips import load_creators
from db import get_connection, ROOT
import subprocess

# CREATORS_FILE = ROOT / "config" / "creators.yaml"
CLIPS_DIR = ROOT / "data" / "clips"
CLIPS_DIR.mkdir(parents=True, exist_ok=True)

def get_clips_to_render(conn, limit=5):
    to_render_clips_sql = """
        SELECT id, creator, file_path from clips
        WHERE status = 'downloaded'
        ORDER BY view_count DESC
        LIMIT ?
    """

    clips = conn.execute(to_render_clips_sql, (limit,)).fetchall()

    return clips

def build_filter(creator_cfg):
    layout = creator_cfg.get("layout", "center")

    if layout == "center":
        return "crop=ih*9/16:ih,scale=1080:1920"

    elif layout == "stacked":
        cam = creator_cfg["cam"]
        game = creator_cfg["game"]

        # top height keeps the webcam's shape, rounded to an even number
        top_h = round(1080 * cam["h"] / cam["w"] / 2) * 2
        bottom_h = 1920 - top_h

        return (
            f"[0:v]split=2[cam][game];"
            f"[cam]crop={cam['w']}:{cam['h']}:{cam['x']}:{cam['y']},"
            f"scale=1080:{top_h}[top];"
            f"[game]crop={game['w']}:{game['h']}:{game['x']}:{game['y']},"
            f"scale=1080:{bottom_h}:force_original_aspect_ratio=increase,"
            f"crop=1080:{bottom_h}[bottom];"
            f"[top][bottom]vstack[out]"
        )

    else:
        raise ValueError(f"Unknown layout: {layout}")


def render_clip(input_path, output_path, filter_str, layout):
    cmd = ["ffmpeg", "-y", "-i", str(input_path)]

    if layout == "center":
        cmd += ["-vf", filter_str]
    elif layout == "stacked":
        cmd += ["-filter_complex", filter_str, "-map", "[out]", "-map", "0:a"]
    else:
        raise ValueError(f"Unknown layout: {layout}")
    
    cmd += ["-c:a", "copy"]
    cmd += [str(output_path)]

    subprocess.run(cmd, check=True, capture_output=True, text=True)

    return output_path

def mark_rendered(conn, clip_id, status, edited_path=None):
    update_clip_status_sql = """
        UPDATE clips SET status = ?, edited_path = ?
        WHERE id = ?
    """

    conn.execute(update_clip_status_sql, (status, str(edited_path), clip_id))
    conn.commit()

def render_clips(conn, limit=5):
    creators = {c["name"]: c for c in load_creators()}
    done = 0

    for clip_id, creator, file_path in get_clips_to_render(conn, limit):
        cfg = creators.get(creator)
        if cfg is None:
            print(f"No settings for {creator}, skipping {clip_id}")
            continue

        try:
            layout = cfg.get("layout", "center")
            filter_str = build_filter(cfg)
            output = render_clip(file_path, CLIPS_DIR / f"{clip_id}.mp4", filter_str, layout)
            mark_rendered(conn, clip_id, "edited", output)
            done += 1
        except subprocess.CalledProcessError as err:
            print(f"Render failed for {clip_id}:\n{err.stderr[-1000:]}")
            mark_rendered(conn, clip_id, "failed")

    print(f"Rendered {done} clips")
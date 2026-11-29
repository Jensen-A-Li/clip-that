from pathlib import Path
import yaml
from find_clips.twitch_clips import load_creators
from db import get_connection, ROOT
CREATORS_FILE = ROOT / "config" / "creators.yaml"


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
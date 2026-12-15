from dotenv import load_dotenv
load_dotenv()

from db import get_connection, init_db
from find_clips.twitch_clips import get_token, find_clips
from download import download_clips
from render import render_clips


def main():
    conn = get_connection()
    init_db(conn)
    try:
        print("== Finding clips ==")
        find_clips(conn, get_token())

        print("\n== Downloading ==")
        download_clips(conn)

        print("\n== Rendering ==")
        render_clips(conn)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
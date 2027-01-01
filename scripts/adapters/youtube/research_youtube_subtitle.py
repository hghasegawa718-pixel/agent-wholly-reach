"""Compatibility CLI for one public YouTube caption track.

The previous session, mirror and proxy options are parsed but rejected before
network access. Use research_youtube_video.py --action subtitle for new calls.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import research_youtube_video as video

SCHEMA = 'research-youtube-subtitle-v1'
video_id = video.video_id
vtt_to_text = video.vtt_to_text
vtt_segments = video.vtt_segments


def build_parser():
    return video.build_parser(legacy=True)


def run(args):
    return video.run(args, legacy=True)


def main(argv=None):
    return run(build_parser().parse_args(argv))


if __name__ == '__main__':
    raise SystemExit(main())

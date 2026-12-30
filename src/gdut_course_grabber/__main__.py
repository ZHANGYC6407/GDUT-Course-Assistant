# 课序 · Modified 2026-12-31 from GDUTMeow/gdut-course-grabber v3.5.1
"""Local Windows launcher, also usable with python -m."""
import argparse
import logging

from gdut_course_grabber import application, __version__


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    for name in ("httpx", "httpcore", "gduter"):
        logging.getLogger(name).setLevel(logging.WARNING)
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--port", "-p", type=int, default=0)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--self-test", action="store_true", help="offline package check")
    args = parser.parse_args()
    if args.self_test:
        import asyncio
        asyncio.run(application.self_test())
        return
    application.run(args.port, not args.no_browser)


if __name__ == "__main__":
    main()

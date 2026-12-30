# 课序 · Modified 2026-12-31 from GDUTMeow/gdut-course-grabber v3.5.1
from pathlib import Path
from gdut_course_grabber.utils.path import search_path

static_path = search_path(Path(__file__).parent.parent, "static", max_depth=2)

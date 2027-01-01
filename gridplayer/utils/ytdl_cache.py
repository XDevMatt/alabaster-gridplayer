"""Where yt-dlp keeps its cache.

When the data folder was moved or the app is portable, the cache stays
inside that folder. Otherwise yt-dlp keeps its own default.
"""

from gridplayer.utils.app_dir import (
    get_app_cache_dir,
    get_user_data_dir_override,
    is_portable,
)

YTDLP_CACHE_DIR_NAME = "yt-dlp"


def ytdl_cache_opts() -> dict:
    if get_user_data_dir_override() is None and not is_portable():
        return {}

    cache_dir = get_app_cache_dir() / YTDLP_CACHE_DIR_NAME
    cache_dir.mkdir(parents=True, exist_ok=True)

    return {"cachedir": str(cache_dir)}

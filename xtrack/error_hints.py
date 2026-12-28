"""Map gallery-dl / watermark log lines to actionable UI hint keys."""

from __future__ import annotations

from typing import Iterable, List, Set


def classify_download_line(line: str) -> Set[str]:
    """Return hint flags found in one log line."""
    low = (line or "").lower()
    hits: Set[str] = set()
    if not low:
        return hits

    if any(
        token in low
        for token in (
            "authrequired",
            "authenticated cookies needed",
            "could not authenticate you",
            "update your login session cookies",
            "http redirect to login page",
        )
    ):
        hits.add("auth")

    if any(
        token in low
        for token in (
            "ondemand.s",
            "failed to extract 'ondemand",
            'failed to extract "ondemand',
            "failed to extract 'twitter-site-verification",
            "failed to extract key_byte",
            "failed to extract animation frame",
        )
    ):
        hits.add("ondemand")

    if any(
        token in low
        for token in (
            "sslerror",
            "unexpected_eof",
            "eof occurred in violation",
            "certificate verify failed",
            "ssl: ",
            "ssleoferror",
        )
    ):
        hits.add("ssl")

    if "requested user could not be found" in low or (
        "notfounderror" in low and "user" in low
    ):
        hits.add("user_missing")

    if any(
        token in low
        for token in (
            "http error 429",
            "too many requests",
            "rate limit",
            "'429",
            " 429 ",
        )
    ):
        hits.add("rate_limit")

    if "directoryformaterror" in low or "invalid directory format" in low:
        hits.add("directory")

    if "403 forbidden" in low or "http error 403" in low or "'403" in low:
        hits.add("forbidden")

    if any(
        token in low
        for token in (
            "tweet is unavailable",
            "this post is unavailable",
            "requested tweet could not be found",
            "requested tweet is unavailable",
        )
    ):
        hits.add("unavailable")

    if "watermark error" in low or ("ffmpeg" in low and "not found" in low):
        hits.add("watermark")

    return hits


class DownloadHintTracker:
    """Accumulate classified failures across a gallery-dl run."""

    def __init__(self) -> None:
        self.flags: Set[str] = set()

    def feed(self, line: str) -> None:
        self.flags.update(classify_download_line(line))

    def hint_keys(self, *, used_bundled_gallery_dl: bool) -> List[str]:
        keys: List[str] = []
        flags = self.flags

        if "ssl" in flags:
            keys.append(
                "ssl_tls_failed_tip"
                if used_bundled_gallery_dl
                else "ssl_unbundled_gdl_tip"
            )
        if "auth" in flags:
            keys.append("cookies_auth_failed_tip")
        if "ondemand" in flags:
            keys.append("twitter_ondemand_failed_tip")
        if "user_missing" in flags and "ssl" not in flags and "auth" not in flags:
            keys.append("user_not_found_tip")
        elif "user_missing" in flags:
            keys.append("user_not_found_after_network_tip")
        if "rate_limit" in flags:
            keys.append("rate_limit_failed_tip")
        if "directory" in flags:
            keys.append("directory_format_failed_tip")
        if "forbidden" in flags:
            keys.append("forbidden_failed_tip")
        if "unavailable" in flags:
            keys.append("content_unavailable_tip")
        if "watermark" in flags:
            keys.append("watermark_failed_tip")
        if not keys:
            keys.append("download_failed_generic_tip")
        return keys


def hint_keys_for_lines(
    lines: Iterable[str],
    *,
    used_bundled_gallery_dl: bool = True,
) -> List[str]:
    tracker = DownloadHintTracker()
    for line in lines:
        tracker.feed(line)
    return tracker.hint_keys(used_bundled_gallery_dl=used_bundled_gallery_dl)

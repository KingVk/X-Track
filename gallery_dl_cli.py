"""Console entry for the companion gallery-dl.exe shipped next to X-Track.exe."""

from __future__ import annotations

import sys

import gallery_dl

from xtrack.chrome_tls import apply_chrome_tls_patch


def main() -> None:
    # X/Cloudflare often resets plain OpenSSL ClientHellos; impersonate Chrome.
    apply_chrome_tls_patch()
    sys.argv[0] = "gallery-dl"
    raise SystemExit(gallery_dl.main())


if __name__ == "__main__":
    main()

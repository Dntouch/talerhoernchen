"""Install the optional product ID at image build time, outside the web root."""

import re
from pathlib import Path

PRODUCT_FILE = Path(__file__).with_name(".fints-product-id")


def valid_id(value):
    # HKVVB3 allows up to 25 characters.
    return isinstance(value, str) and re.fullmatch(r"[!-~]{1,25}", value) is not None


def bundled_id():
    try:
        return PRODUCT_FILE.read_text(encoding="ascii")
    except FileNotFoundError:
        return ""


def install(source):
    if not source.exists():
        return
    value = source.read_bytes().decode("ascii", errors="replace").rstrip("\r\n")
    if not valid_id(value):
        raise SystemExit("Ungültiges FINTS_PRODUCT_ID-Secret.")
    PRODUCT_FILE.write_text(value, encoding="ascii")
    PRODUCT_FILE.chmod(0o400)


if __name__ == "__main__":
    install(Path("/run/secrets/fints_product_id"))

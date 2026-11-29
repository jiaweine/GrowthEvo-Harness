from __future__ import annotations

from pathlib import Path


_README = Path(__file__).resolve().parents[1] / "README.md"


def test_readme_uses_balanced_github_math_fences_when_present() -> None:
    text = _README.read_text(encoding="utf-8")

    # Avoid the display-dollar rendering bug that previously affected the README.
    # The product-first landing page does not require mathematical sections, but if
    # fenced GitHub math is introduced again it must remain balanced and non-empty.
    assert "$$" not in text

    lines = text.splitlines()
    index = 0
    while index < len(lines):
        if lines[index].strip() != "```math":
            index += 1
            continue
        index += 1
        body_lines = 0
        while index < len(lines) and lines[index].strip() != "```":
            body_lines += 1
            index += 1
        assert index < len(lines), "README contains an unclosed fenced math block"
        assert body_lines > 0, "README contains an empty fenced math block"
        index += 1


def test_readme_current_screenshots_have_real_capture_and_cjk_glyph_evidence() -> None:
    import json
    import re
    import struct

    root = _README.parent
    text = _README.read_text(encoding="utf-8")
    images = re.findall(r'<img\s+src="([^"]+)"', text)
    for image in images:
        assert (root / image).is_file(), f"README image does not exist: {image}"
    current = [image for image in images if image.startswith("docs/assets/product/current/")]
    assert current, "README must include the current product gallery"
    metadata = json.loads((root / "docs/assets/product/current/capture.json").read_text(encoding="utf-8"))
    assert metadata["mode"] == "api"
    assert re.fullmatch(r"[0-9a-f]{40}", metadata["source_commit"])
    assert {Path(image).stem for image in current} == set(metadata["pages"])
    for image in current:
        payload = (root / image).read_bytes()
        assert payload[:8] == b"\x89PNG\r\n\x1a\n"
        assert struct.unpack(">II", payload[16:24]) == tuple(metadata["viewport"])
        fonts = metadata["rendered_chinese_fonts"][Path(image).stem]
        assert any("Noto Sans CJK" in font["familyName"] and font["glyphCount"] >= 5 for font in fonts)

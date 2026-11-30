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
    # Each screenshot group has its own verified capture, rather than assigning
    # newer screenshots to the older browser run's provenance.
    galleries = {
        "docs/assets/product/current/": {"mode": "api", "required": {"agent"}},
        "docs/assets/product/customer360-review/": {
            "mode": "api and explicit demo",
            "required": {"customer360-desktop", "customer360-mobile-directory",
                         "customer360-mobile-detail", "customer360-mobile-demo"},
        },
    }
    for prefix, contract in galleries.items():
        referenced = [image for image in images if image.startswith(prefix)]
        assert {Path(image).stem for image in referenced} == contract["required"]
        metadata = json.loads((root / prefix / "capture.json").read_text(encoding="utf-8"))
        assert metadata["mode"] == contract["mode"]
        assert re.fullmatch(r"[0-9a-f]{40}", metadata["source_commit"])
        for image in referenced:
            name = Path(image).stem
            payload = (root / image).read_bytes()
            assert payload[:8] == b"\x89PNG\r\n\x1a\n"
            if "viewport" in metadata:
                expected = metadata["viewport"]
                assert name in metadata["pages"]
            else:
                expected = metadata["viewports"]["mobile_web" if "-mobile-" in name else "desktop"]
            assert struct.unpack(">II", payload[16:24]) == tuple(expected)
            fonts = metadata["rendered_chinese_fonts"][name]
            assert any("Noto Sans CJK" in font["familyName"] and font["glyphCount"] >= 5 for font in fonts)


def test_product_screenshots_keep_one_active_gallery_per_capture() -> None:
    # Replaced screenshots remain available through Git history, not duplicated
    # in the active product asset root.
    product = _README.parent / "docs" / "assets" / "product"
    assert not list(product.glob("*.png"))


def test_readme_connects_research_to_code_and_locked_evidence() -> None:
    import re
    from urllib.parse import unquote, urlsplit

    root = _README.parent
    text = _README.read_text(encoding="utf-8")
    research = (root / "docs" / "FRONTIER_2026.md").read_text(encoding="utf-8")
    for heading in ("## 快速开始", "## 产品体验", "## 系统架构", "## 实证结果", "## 研究基础"):
        assert heading in text
    assert text.index("## 快速开始") < text.index("## 产品体验")
    for venue in ("Econometrica", "PNAS", "ICML", "ICLR", "NeurIPS", "ACL 2026", "Neural Networks"):
        assert venue in text and venue in research
    assert "AdKDD 2018 Workshop" in text and "非 KDD 主会" in text
    assert "arXiv preprint (2026)" in research
    assert "not a main-track experimental paper" in research
    assert "9.20045%" in text and "+0.93791 pp" in text
    for document in (_README, root / "docs" / "FRONTIER_2026.md"):
        for target in re.findall(r"\]\(([^)\s]+)\)", document.read_text(encoding="utf-8")):
            url = urlsplit(target)
            if url.scheme or url.netloc or not url.path:
                continue
            assert (document.parent / unquote(url.path)).is_file(), (document, target)

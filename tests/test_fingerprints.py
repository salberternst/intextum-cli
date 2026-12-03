from pathlib import Path

import pytest

from intextum_cli import fingerprints
from intextum_cli.groups import Group
from intextum_cli.processing import Options
from intextum_cli.schema import DocumentClass


@pytest.mark.parametrize(
    "module, invalidates",
    [
        ("conversion_readers", True),
        ("conversion_recovery", True),
        ("conversion_tables", True),
        ("document_model", True),
        ("extraction_prompt", True),
        ("external_fields", True),
        ("group_processing", True),
        ("processing", True),
        ("schema", True),
        ("llm_types", True),
        ("llm_endpoints", True),
        ("review_sidebar", False),
        ("review_batch", False),
    ],
)
def test_code_changes_invalidate_only_processing_results(
    tmp_path, monkeypatch, module, invalidates
):
    path = tmp_path / "invoice.txt"
    path.write_text("Invoice with readable source text")
    group = Group("invoice", tmp_path, [path])
    options = Options(classes=[DocumentClass(name="Invoice")], model="test")
    read_bytes = Path.read_bytes

    def changed_code(path):
        content = read_bytes(path)
        return (
            content + b"\n# changed processing behavior"
            if path.name == f"{module}.py"
            else content
        )

    fingerprints._code_digest.cache_clear()
    try:
        previous = fingerprints.fingerprint(group, options)
        monkeypatch.setattr(Path, "read_bytes", changed_code)
        fingerprints._code_digest.cache_clear()
        assert (fingerprints.fingerprint(group, options) != previous) is invalidates
    finally:
        fingerprints._code_digest.cache_clear()


@pytest.mark.parametrize(
    "settings",
    [
        {"ocr_engine": "tesseract"},
        {"ocr_languages": ["deu"]},
        {"table_mode": "docling"},
        {"table_model": "tableformer-v2"},
        {"detect_marks": True},
    ],
)
def test_ocr_settings_invalidate_extraction(tmp_path, settings):
    path = tmp_path / "register.txt"
    path.write_text("Readable register text")
    group = Group("register", tmp_path, [path])
    initial = Options(classes=[], model="test")
    changed = Options(classes=[], model="test", **settings)
    assert fingerprints.fingerprint(group, initial) != fingerprints.fingerprint(
        group, changed
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"ocr_dpi": 300},
        {"page_model": "granite_docling_v2_2b"},
        {
            "page_model": "granite_docling_v2_500m",
            "page_detail": "fine",
            "page_content": "table",
        },
    ],
)
def test_pdf_recognition_settings_invalidate_extraction(tmp_path, changes):
    path = tmp_path / "example.pdf"
    path.write_bytes(b"Example")
    group = Group("Example", tmp_path, [path])
    options = Options(classes=[], model="test", ocr_engine="ocrmac")
    initial = fingerprints.fingerprint(group, options)
    for key, value in changes.items():
        setattr(options, key, value)
    assert fingerprints.fingerprint(group, options) != initial


def test_native_group_invalidated_when_attachment_recognition_changes(tmp_path):
    schema = DocumentClass.model_validate(
        {
            "class": "Example",
            "fields": [{"name": "item", "external": {"classes": ["Appendix"]}}],
        }
    )
    path = tmp_path / "example.txt"
    path.write_text("Example with a separate attachment")
    group = Group("Example", tmp_path, [path])
    options = Options(
        classes=[schema], model="test", page_model="granite_docling_v2_500m"
    )
    before = fingerprints.fingerprint(group, options)
    options.page_content = "table"
    assert fingerprints.fingerprint(group, options) != before


def test_from_path_fingerprint_follows_captured_values_not_location(tmp_path):
    options = Options(
        classes=[
            DocumentClass.model_validate(
                {
                    "class": "Project file",
                    "fields": [
                        {"name": "project", "from_path": {"pattern": r"/(P-\d+)/"}}
                    ],
                }
            )
        ],
        model="test",
    )

    def fingerprint_at(*parts):
        root = tmp_path.joinpath(*parts)
        root.mkdir(parents=True)
        path = root / "letter.txt"
        path.write_text("Example letter")
        return fingerprints.fingerprint(Group("g", root, [path]), options)

    original = fingerprint_at("archive", "P-1")
    assert fingerprint_at("moved", "P-1") == original
    assert fingerprint_at("archive", "P-2") != original

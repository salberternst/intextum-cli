"""Recognition controls shared by group and list re-extraction dialogs."""

from __future__ import annotations

import math

from nicegui import ui

from .config import (
    DEFAULT_OCR_DPI,
    OCR_DPI_VALUES,
    OCR_ENGINES,
    TABLE_MODES,
    V2_PAGE_MODELS,
    RecognitionSettings,
)
from .reextraction import recorded_recognition
from .view import Library


class RecognitionForm:
    def __init__(self, library: Library, result: dict | None = None):
        self.recorded = recorded_recognition(library, result)
        ui.label(
            "Starts with this group’s last recognition settings."
            if result is not None
            else "The last CLI run supplies the defaults for this batch."
        ).classes("text-sm muted")
        self.page_model = (
            ui.select(
                {
                    "standard": "Standard (OCR and table model)",
                    "granite_docling": "Granite Docling 258M",
                    "granite_docling_v2_500m": "Granite Docling V2 500M",
                    "granite_docling_v2_2b": "Granite Docling V2 2B",
                },
                label="Page model (PDF and images)",
                value=self.recorded.page_model,
            )
            .props("outlined dense")
            .classes("w-full")
        )
        with (
            ui.column()
            .classes("w-full gap-3")
            .bind_visibility_from(
                self.page_model, "value", lambda value: value == "standard"
            )
        ):
            self._standard_controls()
        self.page_content = (
            ui.select(
                {
                    "full": "Full page",
                    "full-text-retry": "Full page + retry sparse pages as Text",
                    "table": "Tables",
                    "ocr": "Text",
                    "formula": "Formulas",
                },
                label="Page content",
                value=self.recorded.page_content,
            )
            .props("outlined dense")
            .bind_visibility_from(
                self.page_model, "value", lambda value: value in V2_PAGE_MODELS
            )
        )
        self.page_detail = (
            ui.select(
                {"auto": "Automatic per page", "coarse": "Coarse", "fine": "Fine"},
                label="Page detail",
                value=self.recorded.page_detail,
            )
            .props("outlined dense")
            .bind_visibility_from(
                self.page_model,
                "value",
                lambda value: value == "granite_docling_v2_500m",
            )
        )
        ui.label("The first run downloads the selected page model.").classes(
            "text-sm muted"
        ).bind_visibility_from(
            self.page_model, "value", lambda value: value != "standard"
        )
        self.timeout = ui.number(
            "Document timeout (seconds)",
            value=self.recorded.document_timeout,
            validation={
                "Enter a positive timeout": lambda v: (
                    v is not None and math.isfinite(v) and v > 0
                )
            },
        ).props("outlined dense")

    def _standard_controls(self):
        with ui.grid(columns=2).classes("w-full gap-3"):
            self.tables = (
                ui.select(
                    list(TABLE_MODES),
                    label="Table mode",
                    value=self.recorded.table_mode,
                )
                .props("outlined dense")
                .mark("table-mode")
            )
            self.table_model = ui.select(
                {
                    "tableformer": "TableFormer V1",
                    "tableformer-v2": "TableFormer V2",
                    "granite-vision-4.1-4b": "IBM Granite Vision 4.1 4B",
                },
                label="Table model",
                value=self.recorded.table_model,
            ).props("outlined dense")
            self.engine = ui.select(
                list(OCR_ENGINES),
                label="OCR engine",
                value=self.recorded.ocr_engine,
            ).props("outlined dense")
            self.languages = ui.input(
                "OCR languages",
                value=", ".join(self.recorded.ocr_languages),
                placeholder="Engine defaults",
            ).props('outlined dense hint="For German across engines, enter iso:de"')
            self.dpi = ui.select(
                {dpi: f"{dpi} DPI" for dpi in OCR_DPI_VALUES},
                label="OCR resolution",
                value=self.recorded.ocr_dpi,
            ).props("outlined dense")

            def update_resolution():
                automatic = self.engine.value == "auto"
                if automatic:
                    self.dpi.set_value(DEFAULT_OCR_DPI)
                self.dpi.set_enabled(not automatic)
                self.dpi.props["hint"] = (
                    "Choose an OCR engine to adjust DPI"
                    if automatic
                    else "Higher DPI takes more time and memory"
                )

            def change_engine():
                # Common native German and English codes in recorded CLI settings.
                # Keep custom codes editable when switching recognizers.
                portable = {
                    "de-DE": "iso:de",
                    "deu": "iso:de",
                    "de": "iso:de",
                    "en-US": "iso:en",
                    "eng": "iso:en",
                    "en": "iso:en",
                }
                codes = (code.strip() for code in self.languages.value.split(","))
                self.languages.set_value(", ".join(portable.get(c, c) for c in codes))
                update_resolution()

            self.engine.on_value_change(change_engine)
            update_resolution()
        ui.label(
            "Choose docling to keep Granite’s table cells. "
            "The first run downloads the model weights."
        ).classes("text-sm muted").bind_visibility_from(
            self.table_model,
            "value",
            lambda value: value == "granite-vision-4.1-4b",
        )
        self.force = ui.checkbox("OCR every page", value=self.recorded.force_ocr)
        self.marks = ui.checkbox(
            "Detect drawn marks in ruled forms", value=self.recorded.detect_marks
        )

    def read(self) -> RecognitionSettings | None:
        if not self.timeout.validate():
            return None
        values = {
            "page_model": self.page_model.value,
            "document_timeout": self.timeout.value,
        }
        if self.page_model.value == "standard":
            values.update(
                {
                    "table_mode": self.tables.value,
                    "table_model": self.table_model.value,
                    "ocr_engine": self.engine.value,
                    "ocr_dpi": self.dpi.value,
                    "ocr_languages": [
                        code.strip()
                        for code in self.languages.value.split(",")
                        if code.strip()
                    ],
                    "force_ocr": self.force.value,
                    "detect_marks": self.marks.value,
                }
            )
        if self.page_model.value in V2_PAGE_MODELS:
            values["page_content"] = self.page_content.value
        if self.page_model.value == "granite_docling_v2_500m":
            values["page_detail"] = self.page_detail.value
        return RecognitionSettings.model_validate(
            {
                key: value
                for key, value in values.items()
                if value != getattr(self.recorded, key)
            }
        )

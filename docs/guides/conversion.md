# Document conversion

## Supported files

- **Docling formats:** PDF and scans (`png jpg tif bmp webp`), `docx xlsx pptx`,
  OpenDocument (`odt ods odp`), `html mhtml`, email (`eml msg`), `epub`,
  `md csv adoc tex vtt`.
- **Plain text:** `txt json xml log`.

## Empty and legacy files

- **Empty files** (0 bytes) are reported as such.
- **Legacy formats** (`doc rtf xls ppt`): as in the
  [Docling docs](https://docling-project.github.io/docling/usage/supported_formats/),
  these require LibreOffice (`brew install --cask libreoffice`).

## Inspecting OCR

Inspect conversion before extracting:

```bash
intextum convert "inbox/register.pdf"
```

If recognition is incomplete, try full-page OCR and an explicitly selected
engine and language, and use the same options on `extract` (or put them in the
folder's `.env`):

```bash
intextum convert "inbox/register.pdf" --force-ocr --ocr-engine tesseract --ocr-language deu
```

`tesseract` selects Docling's Tesseract CLI engine. Tesseract must be installed
and the requested language must appear in `tesseract --list-langs`.

`ocrmac` selects Docling's Apple Vision engine, which runs on macOS only. Install
it with `pip install "intextum-cli[ocrmac]"` and name languages as macOS reports
them, for example `--ocr-engine ocrmac --ocr-language de-DE`.
`--ocr-language` can be repeated, for example `--ocr-language deu --ocr-language eng`;
codes follow the selected engine. Without these options, Docling chooses its OCR
engine and default languages.

`rapidocr` uses Docling's RapidOCR integration with PyTorch. `easyocr` uses
EasyOCR and can be installed from this checkout with
`python -m pip install -e ".[easyocr]"`. Both process documents locally and
may download model weights on first use. To compare engines for German, set
`--ocr-language iso:de`. RapidOCR uses the first language when several are
specified. [Docling OCR engines](https://docling-project.github.io/docling/concepts/OCR/)

For small print, try `--ocr-dpi 300` with any explicit engine. This renders
the page at 300 DPI before recognition. The default is 216 DPI. Try 400 DPI
if the original has fine detail and 300 DPI still misses characters. Higher
resolutions use more memory and can take longer. Enlarging a blurry scan can
also enlarge its artifacts. Compare the recognized source text for a known
word or number before applying the setting to a batch.

Resolution applies wherever OCR runs, including with `--force-ocr`. The
`ocrmac` engine already uses Apple Vision's accurate recognition mode. Choose
an explicit engine to set the resolution. [Docling OCR options](https://docling-project.github.io/docling/reference/pipeline_options/#docling.datamodel.pipeline_options.OcrOptions)

Engine, resolution, language, table model, table mode, and mark-detection changes invalidate conversion
and extraction caches. The viewer remembers each group's settings for its next
[re-extraction](review.md#re-extraction-settings). Rebuilding a document
view uses the OCR and table settings of its cached conversion.

## Table modes

`--table-mode` is available on `convert` and `extract`:

| Mode | Behavior |
| --- | --- |
| `ruled` (default) | Use Docling's tables and reconstruct large forms with clear black rules from the page image and positioned text. |
| `docling` | Match Docling's table cells to text from the page, including OCR. |
| `predicted` | Use the predicted cell boundaries to retrieve text directly from the document. Cells can be empty in image-only scans. |

Reconstruction keeps adjacent columns separate even when the PDF originally
grouped their text together. Red cancellation lines do not count as table rules.
Original page images remain available for review.

Use `--table-model tableformer` (V1, default) or `--table-model tableformer-v2`
to select the structure model independently. V2 is a preview and downloads its
weights on first use. Compare the models with `--table-mode docling` and the
same OCR settings so that ruled-form reconstruction does not replace their
tables. Set `INTEXTUM_TABLE_MODEL` and `INTEXTUM_TABLE_MODE` in the folder's
`.env` to reuse a combination. [TableFormer V2 model card](https://huggingface.co/docling-project/TableFormerV2)

For IBM Granite Vision 4.1 4B, use `--table-model granite-vision-4.1-4b`
with `--table-mode docling`. Granite reads each detected table image and
generates the cell contents along with the rows and columns. With Granite,
`predicted` produces the same cells as `docling`. Use `ruled` if you also
want ruled-form reconstruction. The page OCR engine remains selectable.
Docling downloads the weights on first use and runs this table model locally.
[IBM Granite Vision model card](https://huggingface.co/ibm-granite/granite-vision-4.1-4b)

## Whole-page models

`--page-model` selects how PDFs and images are read. The default `standard`
uses the OCR, table and drawn-mark settings above. The Granite Docling models
read each rendered page locally, using a single model for its text, layout
and tables. Other file formats continue to use their native readers.
Install the page-model dependencies with `python -m pip install -e ".[ui,granite]"`
from this checkout. Docling downloads each selected checkpoint on first use.
On Apple Silicon the `granite` extra installs `mlx-vlm`. Docling automatically
selects MLX when Metal is available. The V2 models use the same weights with
MLX and Transformers. Installing MLX gives whole-page conversions a new cache
key, so a previous CPU run can be repeated from the viewer.
[Docling model catalog](https://docling-project.github.io/docling/usage/model_catalog/)

| Page model | Controls |
| --- | --- |
| `granite_docling` | Granite Docling 258M reads the full page. |
| `granite_docling_v2_500m` | V2 500M selects detail per page by default. Choose `--page-detail fine` for every page or `coarse` for lower visual detail. |
| `granite_docling_v2_2b` | V2 2B reads the page at its native detail level. |

Both V2 models return DocLang, which Docling converts into the structured
document used for the viewer, source text and evidence links. The default
`--page-content full` reads the whole page. Choose `table`, `ocr`, or `formula`
to extract only that content with layout positions. This also limits the
source text available to subsequent field extraction.

Use `--page-content full-text-retry` when a scan has a readable table but
another page came back blank or with only a logo. This mode starts with the
full-page conversion, reusing the matching cached document when available.
On pages with very little recognized text and no detected table, it runs
Granite in Text mode and adds any new text with its page positions. Conversion
notes list the pages retried.

```bash
intextum convert example.pdf --page-model granite_docling_v2_500m --page-detail fine --page-content table
```

The same options apply to `intextum extract` and viewer re-extraction.
[IBM’s Granite Docling V2 release](https://huggingface.co/blog/ibm-granite/granite-docling-v2-compact-vision-language-models)

## Detecting drawn marks

`--detect-marks` tags text inside large ruled forms that a line underlines,
strikes through, or crosses: `[underlined]`, `[struck through]`, `[crossed out]`.
Lines are found in the page image regardless of colour and, for PDFs, in drawn
vector paths. Lines in a scanned page image only tag scanned text, not digital
text placed over the scan later; drawn PDF lines tag both. Headers above the
form's header rule and pages without a ruled grid are left alone.

The tags describe what is drawn; [schema rules](schemas.md#source-consistency-rules)
decide what a mark means. Detection is off by default. Set
`INTEXTUM_DETECT_MARKS=true` in `.env` or pass `--detect-marks`; use
`--no-detect-marks` to override an enabled setting.

Marks outside ruled forms, faint lines, and lines that merely pass through a later
entry still need visual review. Printed row rules are not treated as underlines,
so a cancellation line drawn on a rule also goes undetected.

## Registers and evidence

For registers with historical entries, combine `source_pages_matching` with a
required `verbatim` status quote that uses `quote_for`: each entry list then reads
only its own section, and a status needs a literal quote that names the affected
entry. When the model cannot justify a status, a missing quote flags the entry
for review. Extraction receives text: with `--detect-marks`, lines drawn over
entries in ruled forms reach the model as tags, so schema instructions can say
what a mark means in that register, e.g. that underlined entries are cancelled.

See [quoted evidence](schemas.md#quoted-evidence) and
[source consistency rules](schemas.md#source-consistency-rules) for schema options.

## Conversion fallbacks

Conversion uses direct readers and OCR fallbacks when Docling cannot read usable
text, and recovers recognized text omitted during layout assembly.

- CSV files Docling cannot read, e.g. with Windows encoding, are read directly:
  UTF-8 or Windows-1252, with Latin-1 as a final fallback. The delimiter is
  detected automatically.
- Outlook `.msg` files that Docling mistakes for Excel files are read directly
  (subject, sender, recipients, date, body). Attachment names are listed, but
  their content is not converted.
- PDFs and images with fewer than 20 letters of text, such as scans without OCR
  text or broken font layers, are converted again with full-page OCR.
- Recognized text omitted by Docling's picture or table assembly is retained
  with its original page and position. This also helps mixed scanned/digital
  PDFs whose text layer covers only newer entries. Text inside picture elements
  and headers/footers is included, so dates and references remain available;
  other layers, such as hidden text and speaker notes, are not. Headers and
  footers alone do not count as text when deciding on the OCR fallback.

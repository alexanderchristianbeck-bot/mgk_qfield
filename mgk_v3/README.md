# Marine Grunnkart QField prototype v3

One GeoPackage: one editable LineString layer (EPSG:4326), two read-only
reference tables, no parent/child survey or sample tables. The six Kobo form
sections are implemented as native QGIS form tabs.

## Build

Run in QGIS Python Console using the QGIS-bundled Python/GDAL environment.
No additional packages or Python form callbacks are needed.
The scripts and generated files live together in this directory.

```python
from pathlib import Path
import runpy

folder = Path(r"C:\path\to\mgk_qfield\mgk_v3")
runpy.run_path(str(folder / "01_create_schema.py"), run_name="__main__")
```

Execute each script individually by changing the filename:

1. `01_create_schema.py` — create the empty GeoPackage; existing file is protected.
2. `02_populate_references.py` — populate references and generate a Kobo code crosswalk.
3. `03_create_project.py` — create `mgk_v3.qgz`; existing project is protected.
4. `04_configure_widgets.py` — widgets, cascading lists, date/media fields, defaults.
5. `05_configure_forms.py` — six native form sections and conditional visibility.
6. `06_configure_validation.py` — hard native form constraints; draft and finalization.
7. `07_validate_project.py` — non-destructive tests using in-memory features.

Keep the saved project closed while running batches 03–07; open it only
after PASS 07. Stop at the first failure. If the GeoPackage already exists
from a successful batch 01 in this folder, skip batch 01. If the project
exists from a successful batch 03, skip batch 03. Batches 04–06 update the
saved project, not the currently open GUI project. When updating the helper
module `mgk_common.py`, restart QGIS before running subsequent scripts.

## Field workflow

Create a line in Draft status. UUID is generated automatically, and selected
cruise metadata is reused by QGIS where supported. Scientific fields start
empty. The two taxon selectors use the same reference list. Finish collecting
and reviewing data, then choose Finalized; mandatory and conditional fields
are checked. Finalized records can still be corrected. No database triggers
are installed for these form rules; imports bypass the form and need validation.

Store seabed elevation as zero or negative metres. Start/end positions are
derived from the first/last line vertices. The image field stores a relative
path. Keep the project, database and attachments together; generated files are
ignored by Git. The public repository is for code only.

## Known limitations and next test

- Tested in QGIS 3.40.6 / GDAL 3.10, including a full clean build, project
  relocation, actual native form checkbox selections, cascade reset and
  real draft feature insertion. Windows QGIS 3.44 and QField device behavior
  still require verification.
- The Kobo crosswalk is generated from the supplied screenshots. "prefix"
  and "unverified" entries are not safe exact matches. Obtain the current
  XLSForm before importing historical data. The grouping of taxa is for
  form usability, not an official taxonomic framework.
- Combined "Intermediate/don't know" classes are preserved as in Kobo. The
  proposed conditional finalization rules should be reviewed by scientists.
- Test a new line, both cascades, multiple selections, photos, draft/finalize,
  and transfer to QField with QFieldSync. No basemap is bundled.
- If reference values change, rerun 06 then 07; validation uses the catalog
  at build time. QGIS and QField form behavior can differ.

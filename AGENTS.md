# AGENTS.md: aiodpc

Guidance for AI coding agents and contributors working on this repository.
`CLAUDE.md` imports this file.

aiodpc is an async Python client (asyncio, aiohttp) for the open data of the
Italian Civil Protection Department (DPC): the criticality bulletin (alert
levels for hydraulic, hydrogeological and thunderstorm risk) and the weather
vigilance bulletin (precipitation and phenomena). It is fully typed, has no
Home Assistant dependency and is published to PyPI. The territory of ISTAT
(the province and region of a location, their outlines) comes from
[aioistat](https://github.com/webysther/aio-istat), by the same maintainer,
always offline: its bundled files, never SITUAS.

Its main user is the Home Assistant integration
[DPC Alert](https://github.com/caiosweet/Home-Assistant-custom-components-DPC-Alert),
which pins an exact version. DPC parsing and HTTP fixes belong here;
Home Assistant code belongs in the integration.

## Ground rules

- **Do not commit, amend, push, tag, publish or move branches** (`reset`,
  `branch -f`, `rebase`). Leave every change uncommitted in the working tree;
  the maintainer reviews and commits it. Read-only git commands are fine.
- Ask before anything that leaves the machine: releases, PRs, issues,
  comments.
- Reply in the language the person writes in. Code, comments, docstrings,
  docs, the changelog and commit messages are in English.
- Check instead of guessing: answer data questions by measuring the live DPC
  data with a throwaway script outside the repository, and write the
  measurement in the docstring of the constant it sets.

## Layout: a layered API

From the simplest to the rawest. Keep the lower levels and add higher-level
methods that answer the caller's real question ("is there a risk here?",
"which one?"), rather than making callers combine low-level calls.

```text
src/aiodpc/
  monitor.py         MonitoredLocation, from DpcClient.location(): has_risk(), risk()
  client.py          DpcClient: bulletins of a location, maps, get_alert_zone(),
                     is_location_covered(), raw files
  maps.py            CriticalityMap, VigilanceMap: one download, .at(location)
                     for any number of places, without I/O; .compact()
  compact.py         a whole bulletin as numeric codes and a zone table
  parsers.py         pure parsing of the decoded GeoJSON, without I/O
  previews.py        the preview images of the maps: is_blank_preview(), without I/O
  drawing.py         the maps of a day drawn as SVG, as DPC draws the previews,
                     without I/O: a MapDrawing records what it shows, so that
                     its legend lists only that
  shapes.py          the shape of each zone of a bulletin, once for all its days
  sketches.py        CriticalitySketch, VigilanceSketch: a bulletin as its maps
                     need it (about 2 MB), from CriticalityMap.sketch() and
                     VigilanceMap.sketch(); draw() draws from it
  pictograms.py      the pictogram of each phenomenon as SVG, after the legend
                     of DPC
  legends.py         the layout of a legend: swatches and texts in columns
  raster.py          a map as PNG (resvg, aiodpc[png]), with fonts/: Noto cut
                     to the texts of the legends (scripts/fonts.py), and
                     fonts/widths.json, the width of each of its characters,
                     which the legends are measured with (scripts/widths.py)
  models.py          frozen dataclasses and enums; exceptions.py
  discovery.py       the latest bulletin ID, from the DPC map pages
  urls.py, geo.py, const.py
  municipalities.py  other names of municipalities (South Tyrol, misspellings)
  areas.py           the province and region of a location, and their outline,
                     from the territory of ISTAT bundled with aioistat (offline)
  schema.py          optional strict DTOs of the raw files (extra "schema", msgspec)
  i18n/              a text for every value of the models in each Language:
                     translation.py (Language, Translation), one module per
                     language, Translator in __init__.py
tests/               pytest; tests/server.py is a local HTTPS server standing in for DPC
examples/            tutorial.ipynb, the README tutorial with maps, saved with its
                     outputs; it writes alert-map.png, the map of the README;
                     maps.py draws the other images of the README (the preview
                     of DPC beside the drawn map, every pictogram, the frames
                     of Lucca in frames/)
assets/              the pictograms and the legends in every language as SVG,
                     written by scripts/assets.py and checked by
                     tests/test_assets.py: write them again after changing a
                     pictogram or a text; the release workflow attaches them
scripts/             assets.py; fonts.py cuts the fonts of the PNG from Noto
                     (again when a legend gains a character: tests/test_raster.py),
                     then widths.py writes their widths (tests/test_widths.py)
docs/                data_dictionary.py writes data-dictionary.xlsx, the DPC data
                     model with numeric codes, from the tables of aiodpc
docs/study/          the study of the DPC data (en.md, it.md) and measure.py,
                     which makes every number it cites (results.json, figures)
docs/paper/          the study as a research article (LaTeX, elsarticle) for
                     Government Information Quarterly: manuscript.tex
                     (anonymized), title-page.tex, highlights.txt, references.bib,
                     CHANGELOG.md (its revisions); built by .github/workflows/paper.yml
data/                the bulletins of a quarter as compact JSON Lines (2026-Q3),
                     written by data/build.py; README.md documents the format;
                     watch.py reads the latest bulletins for what aiodpc does
                     not expect, and opens an issue for each (watch.yml)
CITATION.cff         how to cite aiodpc and the study (author: Webysther Sperandio)
```

The public API is what `aiodpc/__init__.py` exports in `__all__`, plus the
documented modules: `parsers`, `urls`, `geo`, `municipalities`, `discovery`,
`schema`, `i18n`, `compact`, `previews`, `drawing`, `shapes`, `pictograms`,
`raster`.

## Checks

```bash
python -m venv .venv && . .venv/bin/activate
pip install --editable . --group dev   # pip >= 25.1
ruff format --check . && ruff check .  # every rule ("ALL"), see pyproject.toml
mypy                                   # strict, src and tests
pytest --cov
npx prettier --check .                 # the YAML of the workflows
```

The dotfiles say how each file is written: `.editorconfig` (LF, UTF-8,
indentation), `.prettierrc` (Prettier for the YAML, `printWidth` 100;
`.prettierignore` leaves out the Markdown, the JSON and the notebook),
`.gitattributes` (LF; `tests/fixtures/real` byte for byte; the generated data
collapsed in diffs) and `.python-version` (3.14, the newest version CI tests).

CI runs the same on Python 3.13 and 3.14. Warnings are errors in pytest.
The coverage gate is 95% with branches; keep it at 100%.

## Tests

- Never reach DPC: `tests/server.py` answers for the DPC hosts over HTTPS
  (certificates from trustme), serving `tests/fixtures`.
- `tests/fixtures/real` holds unmodified excerpts of real bulletins that guard
  the data format: never edit them. The other fixtures are small and
  hand-made: their zones are coarse rectangles, so pick test locations that
  are realistic against those rectangles.
- Never depend on the current date: pass `now=` or use fixed dates.
  `.today` in a test breaks the day after the fixture's date.
- The live data is watched instead (`data/watch.py`, a few times a day): an
  issue labeled `watch` is a change of DPC to handle here, with a fixture of
  the real data that shows it. Close it once a release handles it; a problem
  that is still there opens it again. A new zone set the census has not seen
  is added to it by running `data/build.py` for its quarter.

## Documentation

- The README is also the PyPI page: link the repository files with absolute
  GitHub URLs.
- Every Python example of the README is a complete script (imports,
  `async def main()`, `asyncio.run(main())`) that works when copied and
  pasted. Run each one against the live DPC data before changing it, and
  show its real output. Secondary examples go in `<details>`.
- The study (`docs/study/en.md`, `it.md`) says the same in both languages.
  Every number it cites comes from `results.json`, written by `measure.py`;
  every claim of method cites its source in the References.
- The paper (`docs/paper/`) follows the study: a number changed in the study
  changes in `manuscript.tex` too. The manuscript stays anonymized (no author
  name, no link to this repository) while `\anonymoustrue`; every DOI of
  `references.bib` is checked against Crossref.
- The paper has revisions, listed in `docs/paper/CHANGELOG.md` (`## rN -
  DATE`, newest first). A change to its content (`manuscript.tex`,
  `title-page.tex`, `highlights.txt`, `references.bib`, or the figures and
  numbers of `docs/study` it uses) after the latest revision was committed
  opens a new revision, with what changed; further changes before the next
  commit stay in that revision. The build, the README and the changelog of the
  paper are not its content.
  `.github/workflows/paper.yml` builds the PDFs, and `./publish.sh paper`
  downloads them to `paper-rN.pdf` (ignored by git).
- The tutorial grows from one question about one place to the whole country;
  `examples/tutorial.ipynb` tells the same story with maps. Keep them in step.

## Translations

- Every value of the models is an enum, and every enum has a text in every
  `Language`: `tests/test_i18n.py` fails on a missing one. A new enum or member
  needs its text in every language, and its table in `Translation`.
- The Italian texts are those DPC writes (its legends, `"Ordinaria"`,
  `"Deboli"`). DPC Alert takes its texts from here, so that the library and
  the integration say the same.
- A template whose language declines nouns after a preposition joins the
  level and the risk with a dash ("Жовте попередження — гідрогеологічний
  ризик"), since the risk types are in the nominative.
- Risk types are written as within a sentence ("hydrogeological risk");
  every other text as a label. The templates hold the grammar of a language.
- A DPC text aiodpc does not recognise is returned as it is, never dropped.
- To add a language: a member of `Language`, a module in `i18n/`, its entry in
  `TRANSLATIONS`; the tests list what is missing.
- After changing a table, write the data dictionary again
  (`python docs/data_dictionary.py`).
- Every value has a numeric `code` and `from_code()`. A released code never
  changes and is never reused: a new value gets a new code. The codes DPC
  publishes (`id_fenomeno`, `id_classificazione`) are kept as they are.
- The columns of the compact records are a format: a change of column needs
  a new `compact.SCHEMA_VERSION`.

## DPC data

Facts that are easy to get wrong:

- The criticality and vigilance files spell properties differently:
  `"Nome zona"`/`"Comuni"` and `"Nome_Zona"`/`"comuni"`.
- Days are Italian days (Europe/Rome). The assessment of a day is valid until
  the midnight that ends it.
- Zones list municipalities by name only, without province or region.
  - South Tyrol is written `"Bolzano/Bozen"` in the criticality bulletin,
    `"Bolzano"` in the vigilance bulletin, and a few names differently
    (`"Rasun Anterselva"`, old names like `"Salorno"`).
    `municipalities.municipality_names()` groups the names of each
    municipality. It leaves out German names that are also another
    municipality: "Corvara" is also a municipality of Abruzzo.
  - A few names belong to two municipalities far apart: Peglio, Livo,
    Samone, Castro, San Teodoro, Calliano, Valverde. A municipality only
    matches the zones within `MUNICIPALITY_RADIUS_KM` (60 km) of the
    location. Measured: every point of Rome is within 47 km of its zones,
    while the nearest homonyms are about 90 km from each other's zones.
  - Large municipalities span several zones (Rome: five). The highest
    level wins, and the zone is named after the one containing the
    coordinates.
- A bulletin is about 18 MB: check its features once (`GeoJsonFeatures`) and
  read it at every place.
- The previews of the maps (`image_url`) are often published blank, a white
  PNG, and sometimes replaced later at the same address: 40% of the
  criticality previews and 5% of the vigilance previews from August to
  November 2026 (`aiodpc.previews`). `get_preview()` returns `None` for them.

## Versioning and releases

- Semantic Versioning: before 1.0 a minor version may change the API; a patch
  fixes behaviour, and may add a helper the fix needs.
- Changes go under `## [Unreleased]` in `CHANGELOG.md`
  ([Keep a Changelog](https://keepachangelog.com/en/1.1.0/): Added, Changed,
  Fixed, Removed), written for the users of the library, with its compare
  link (`[Unreleased]: .../compare/vA.B.C...HEAD`) at the end of the file.
- The maintainer commits and runs `./publish.sh X.Y.Z [--dry-run]`. It turns
  `## [Unreleased]` into `## [X.Y.Z] - DATE`, with its compare link, under a
  new empty `## [Unreleased]`, sets `__version__` in `src/aiodpc/__init__.py`
  (the version of the package, which `pyproject.toml` reads) and commits them
  as `Release X.Y.Z`; then it
  creates the GitHub release with the notes of that section, and the release
  workflow tests, builds and publishes to PyPI. A `## [X.Y.Z] - Unreleased`
  section, with `__version__` already X.Y.Z, is only dated.
  `./publish.sh list` shows the releases on GitHub and `./publish.sh next`
  the next patch, minor and major version, marking the one in `__version__`.
- DPC Alert then pins the new version, once it is on PyPI.

## Code style

- Readable, descriptive code over clever code: descriptive names, typed models
  and enums instead of raw dicts, small focused helpers, docstrings that say
  what and why.
- No magic numbers: a `Final` constant whose docstring says where its value
  comes from (see `MUNICIPALITY_RADIUS_KM`).
- Parsing stays pure and I/O stays in the client: no network in `parsers`,
  `maps`, `geo`, `municipalities`, `areas`, `previews`, `drawing`, `shapes`,
  `sketches`, `pictograms`, `legends` or `raster`. `areas` reads the files bundled with
  aioistat once (about 0.2 s), and never creates an online `IstatClient`.
- mypy strict, ruff with every rule. A `# noqa` or `# type: ignore[code]`
  needs a reason.
- Comments explain why, not what.

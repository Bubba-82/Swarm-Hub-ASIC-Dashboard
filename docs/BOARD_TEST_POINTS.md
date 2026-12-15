# Board test points and troubleshooting data (v1.18.1.9)

What the **Troubleshoot** button, **Details → Board test points** and the AI helper's test-point answers read, and how the data is kept.

## Files

| File | What it is |
|---|---|
| `nk_tpdata.py` | Generated. Boards, test points, readings, sources, disagreements, "no public data" list. **Link-only for Bitmain material.** |
| `nk_tpguides.py` | Generated. The troubleshooting guides: steps, the live data each reads, which test-point *roles* each needs. |
| `nk_tpconfig.py` | The one build-time switch, `BITMAIN_VALUES` (default `False`). |
| `nk_testpoints.py` | Code: loads the data, picks a machine's board, evaluates guides against the live snapshot, renders answers, post-checks AI text. |
| `nk_ui11819.py` | Dashboard: Troubleshoot button and drawer, Board test points tab, chat chip. |
| `nk_tpdata_bitmain.py` | **Not in this source tree.** The optional overlay with the Bitmain-guide-derived values. |

## Data format (`nk_tpdata.DATA`)

- `boards[]`: `board_id`, `name`, `revision`, `app_device_types`, `chip`, `chip_count`, `input`, `topology`, `safety[]`, `sources[]`, `test_points[]`.
- `test_points[]`: `id` (`<board_id>:<short id>`), `test_point`, `location`, `net`, `mode` (`dc_volts_powered`, `resistance_unpowered`, `diode_mode_unpowered`, ...), `reference`, `abnormal[]` (what an abnormal reading means), `roles[]`, `sources[]`, `readings[]`.
- `readings[]`: one per source. `origin` (`design`, `community` or `bitmain`), `expected {nominal, min, max, unit}` or `None`, `expected_text`, `tolerance`, `confidence`, `derivation`, `extra`, `sources[]` (source id + the file / page / net the value was read from). A reading with no published value has `expected = None` and says "no verified value". Where sources disagree there are several readings and a `conflicts[]` entry; the app shows all of them.
- `sources`: title, URL, kind, licence note for every cited document.
- Every number has a citation and a confidence; tests enforce it.

## Bundled open-source schematics (v1.19.0)

The `schematics/` folder holds unchanged copies of published open-source schematics, shown offline in **Details -> Board test points -> View schematic** (an inline PDF viewer, plus **Open schematic in new tab**; the author, upstream repository + commit and licence are shown under it):

| Board | Id(s) | Licence |
| --- | --- | --- |
| Bitaxe Gamma 601 | `bitaxe-gamma-601` | CERN-OHL-S-2.0 |
| Bitaxe Hex v300-v304 | `bitaxe-hex-300` ... `bitaxe-hex-304` (v302 is the repo's working version; v304 the newest layout) | CERN-OHL-S-2.0 |
| Lucky Miner LV07 | `luckyminer-lv07` | GPL-3.0 |

- Files, upstream links, SHA-256 and licence texts: `schematics/ATTRIBUTIONS.md`. The program checks each file's SHA-256 before serving it.
- `GET /api/nk/schematics` lists them; `GET /api/nk/schematics/<id>` serves one PDF (`application/pdf`, `Content-Disposition: inline`). Only the ids in `nk_schematics.SCHEMATICS` work; anything else is a 404, never a file path.
- Bitaxe Supra / Ultra, NerdQAxe+ / ++ and NerdOCTAXE-gamma are published as KiCad source only (no PDF), so nothing is bundled; the tab says so. The NerdOCTAXE test points come from the Rev 3.0 / Rev 3.4 design files (there is no published Rev 3.1).
- **Bitmain (Antminer S19, APW12) is never bundled**: those boards keep only the link to Bitmain's guide.
- A live-update zip can't carry PDFs; after a live update the tab shows an online link instead of the offline viewer.

## Bitmain material: link-only by default

Bitmain's repair guides are copyrighted. In the shipped data every Bitmain-derived reading is a **stub**: `hidden = True`, no value, no text, only the guide id and the **page reference** (the link to the guide comes from `sources`). The numbers, ranges, pin lists and quoted figures that came from Bitmain's guides are not in `nk_tpdata.py` at all. Free text on Bitmain-bearing test points (net descriptions, "if abnormal" text) is worded without figures; part references (C69, U6, ...) and net names (1V8, 0V8, ...) stay because they identify the test point.

What the user sees: the test point, its mode, "the value is in Bitmain's guide (page ...), not copied here" with a link, and the community values (Zeus Mining, D-Central, Thanos) in full, labelled **community**.

### The switch

`nk_tpconfig.BITMAIN_VALUES = False` is the setting for every build. It only changes anything when the overlay module `nk_tpdata_bitmain` is also importable.

- **Keep the values:** generate the overlay with the maintainer's data generator (kept outside this repository, because it contains the Bitmain figures), put `nk_tpdata_bitmain.py` next to `nk_testpoints.py`, set `BITMAIN_VALUES = True`. `nk_testpoints.merge_overlay` restores every hidden reading, board detail, text and disagreement value. The generator's own check proves that link-only data plus the overlay equals the full data.
- **Drop the values (the default):** do nothing, or delete `nk_tpdata_bitmain.py`. With the overlay missing the app falls back to link-only by itself, whatever the switch says.
- **Builds:** the PyInstaller spec excludes the overlay unless the switch is `True`; the Dockerfile deletes it unless built with `--build-arg BITMAIN_VALUES=1`; `tools/make_update.py` leaves it out of update packages unless the switch is `True`. A link-only build therefore never carries the figures even if a copy of the overlay is lying around.

## Regenerating the data

`nk_tpdata.py` and `nk_tpguides.py` are generated from the staged research data (`testpoints.json`, `troubleshooting_guides.json`) by the maintainer's exporter; do not edit them by hand. Each reading's source and page are in the data. To add a board: add it to the staged data with sources, run the exporter, run the tests.

## How the AI uses it

- Questions about test points or troubleshooting are answered **by code** (`nk_testpoints.answer_question`) from this table and the live snapshot, with the confidence and source of every value.
- The AI (if on) only explains the finished result in plain words. `AIManager.explain_code_answer` drops the explanation if it states a voltage or resistance that is not in the result or the table.
- **Post-check** (`nk_testpoints.postcheck`, called from `AIManager.postprocess`): in any AI answer, a measurement sentence (it mentions a test point, probe, multimeter, "to ground", a hashboard ...) that states a value in V / mV / Ω / kΩ / MΩ which is not in the table is replaced by a notice naming the value. Ranges are checked at both ends.

## Guide fields

Guides read logical fields (`hashrate_ratio`, `asic_over_limit`, `reject_pct`, `no_share_alert`, `node_behind_blocks`, ...), resolved in code from the machine's snapshot by `nk_testpoints.FIELDS`. A field the machine doesn't report gives **NO DATA**, never a guess. A test (`GuideTests`) checks that every field, UI place, fault id and test-point role a guide names exists.

## Repair library (v1.19.1)

`nk_repairkb.py` holds a second, wider data set: repair and troubleshooting knowledge per machine / PSU family (`FAMILIES`), fault codes (`FAULT_CODES`) and reference links (`SOURCES`). `nk_ui_repairkb.py` shows it (Repair library dialog); `GET /api/nk/repairkb` serves it read-only.

- **Wording:** all summaries, steps and code meanings are Swarm Hub's own, written from the facts in public repair references (mainly Zeus Mining's free library). Nothing is copied verbatim and no images, diagrams or PDFs are bundled; each family links to the full documents.
- **Values:** Antminer families carry structure and steps only (`bitmain: True`); a test makes sure they contain no voltage or resistance while `BITMAIN_VALUES` is off. Other families carry a few nominal values, each with `confidence: community` and a source id.
- **Links:** the library's own sources are `https://www.zeusbtc.com/` or `https://blog.zeusmining.co/` URLs; the S19 sensor-circuit sources (`nk_s19sensor.SOURCES`) also use public datasheet, open-source and community hosts listed in `nk_repairkb.SENSOR_HOSTS`. `nk_repairkb.link_problems()` checks the references, and each URL was checked to load when the library was written.
- **AI:** `nk_repairkb.answer_question` answers fault-code and family questions before the board guides (unless the question names one of your machines); `nk_testpoints.allowed_numbers` includes the library's values so the post-check accepts them.
- To add a family: add an entry to `FAMILIES` (and its `SOURCES` / `FAULT_CODES`), keep the wording original, run the tests.

### S19-family temperature sensors (v1.19.1)
`nk_s19sensor.py` holds the confidence-labelled research (sensor ICs, bus path, supply, firmware behaviour, per-model layout, symptoms, workflow, conflicts, gaps). `nk_s19temp_tp.py` adds the matching test points to `nk_tpdata.DATA` (the hook at the end of `nk_tpdata.py` calls `apply()`; the generated part of that file is untouched, so re-add the hook if the file is regenerated).

- **Values:** figures are public IC-datasheet figures (supply range, address range) or labelled community figures; the S19 Pro `TEMP` point keeps its hidden Bitmain reading (link-only). The structured supply value is the part's datasheet range, not a board pass/fail limit.
- **Designators** (U5, U7, U8, U9 ...) are identifiers read from public pages (some host a copy of the repair guides), not measurements; they differ between board revisions and the XP / k Pro designators are not public.
- **Unverified / conflicting** items are shown as such (sensor addresses, sensor part, whether the S19k Pro has a PIC, level shifting, whether sensor traffic passes through the ASICs).

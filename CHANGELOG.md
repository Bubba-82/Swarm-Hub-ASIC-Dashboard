# Changelog

All notable changes, newest first. Swarm Hub was called **Miner Hearth** from v1.17.0 to v1.18.1.9, **Nonce Keeper** up to v1.16.3 (and Miner Autotune before v1.8); older entries keep the name the program had at the time.

## v1.19.1 (2026-12-14)
- **Built-in Repair library** (new `nk_repairkb.py`, `nk_ui_repairkb.py`). Browse or search repair and troubleshooting knowledge for 17 machine / PSU families without leaving Swarm Hub: Antminer S19 / S19 Pro / S19+, S19j / S19j Pro, S19 XP / S19k Pro, S21 / T21 / S21 Pro / S21 XP / S21 Hydro, L7 / L9, D7, KA3 / HS3 / KS3 / KS5 and the APW3-APW17 PSUs; Whatsminer M20S-M32, M34S+ / M50 / M60 and the Gospower P21D / P221B / P222B / P221C / P222C PSUs; IceRiver KS0-KS3L; ElphaPex DG1 with the FP102 / FP103 PSU; Avalon A10-A12 with the Avalon PSU, and the Nano 3; Innosilicon A10 / A11 / T1 (with Ebang notes); Lucky Miner LV05-LV08.
  - Each family has an architecture summary, safety notes, reference facts with confidence and source, the signal chain, symptom → likely causes → steps, a numbered fault-isolation workflow and links to the full manuals / schematic PDFs. 66 fault-code entries (Whatsminer 1xx-8xxx and PSU bit codes, Antminer kernel-log messages, Innosilicon codes, Avalon ECHU / ECMM) with a lookup that understands ranges (`530`, `5031`, `0x0040`…). 92 reference links, all to Zeus Mining's free repair library, each checked to load.
  - **Own words, no copies:** every description, step and code meaning is written by Swarm Hub from the facts in public repair references (mainly Zeus Mining). No prose, tables, images, diagrams or PDFs are copied or bundled; the full documents stay on the publisher's site. Antminer families stay **link-only** for values (`nk_tpconfig.BITMAIN_VALUES` off): structure and steps only, figures in the linked guide. Other brands show a few nominal values labelled *community* with their source.
  - Where: a **Repair library** button in the Troubleshoot drawer and in Details → Board test points (opens the machine's family), and a **Repair library** quick question in the AI helper. API: `GET /api/nk/repairkb` (`?family=`, `?q=`, `?code=&brand=`, `?device=`; read-only).
  - **AI helper:** fault-code questions ("Whatsminer error 531?", "ERROR_FAN_LOST") and repair questions about a model in the library are answered by code from the library, with sources; the AI only explains. Questions that name one of your machines still go to that machine's board guides. The test-point post-check also accepts the library's published values (and still removes invented ones). The UI map lists the new button and chip.
  - Tests: `test_v1190_repairkb.py`.
- **S19-family temperature-sensor circuit** (new `nk_s19sensor.py`, `nk_s19temp_tp.py`; extends the Repair library and the board test-point data). Researched from public IC datasheets (NXP LM75A, TI TMP75 / TMP1075 / TMP451, onsemi NCT218), open-source tools and firmware docs (an Amlogic control-board tool, Braiins and LuxOS documentation, the open-source bmminer sensor code) and community repair pages (Zeus Mining, D-Central, Peak Asic, a Bitcointalk thread). Every statement carries a confidence label (`datasheet`, `corroborated`, `community`, `inferred`, `conflicting`, `unverified`) and sources; nothing is copied.
- **Repair library: every Zeus Mining machine** (new `nk_repairkb_more.py` and generated `nk_repairkb_index.py`): 54 families across 16 brand groups (Antminer S9 / S11-S15 / S17 / L3 / D3-DR5 / D9 / E3-E9 / Z / K7-AL1 / older models / Hydro / control boards / firmware-network / AntSpace HK3; Whatsminer M1-M21, control boards, hydro; Avalon A6-A9, A13-A15, PSUs, controllers; IceRiver KS3M / KS5; Innosilicon T2-T3, A4-A9; Ebang; Goldshell; Bitaxe / NerdAxe; Jasminer, iPollo, iBeLink, Bluestar, Dragonball; general power, network, cooling / maintenance, repair tools, farm operation), 113 fault codes and log messages (40 new, searchable, quoted log lines answered by code in chat), and an index of 1027 Zeus Mining pages (troubleshooting, maintenance, repair manuals, user manuals, repair-guide PDFs, tools, firmware and repair blog posts) attached to each family and searchable. The library window groups families by brand, lists matching Zeus pages in search, shows each family's extra pages and data gaps; long chat answers switch to a short form under the chat limit. Swarm Hub wording only (8-word overlap check against all fetched pages: 0 shared); Antminer entries carry no Bitmain values. Tests: `test_v1190_zeuskb.py`.
- **Repair library: Revolve Labs resources** (new `nk_repairkb_revolve.py`; the generated `nk_repairkb_index.py` now also carries a Revolve Labs section, built by an extended generator). Revolve Labs (revolvelabs.ai/repairs/resources, 21 pages) is a catalogue of downloadable files for 202 model listings (1438 file rows: firmware, SD recovery images, PIC, EEPROM, schematics, bills of materials, test jigs, API documents, tools, 141 distinct user / repair / troubleshooting / product guides; 150 rows are locked premium and 150 say "coming soon"). It covers Antminer S1 to S21 XP, L / D / Z / KS / KA / E / K series, Whatsminer M10 to M66, Avalon A741 to A1466, Teraflux AT1500 / AT2880 and ElphaPex DG1 / DG1+. The site publishes no terms of use (footer: all rights reserved; the intro invites free use), and most hosted files belong to Bitmain, MicroBT, Canaan and ElphaPex, so Swarm Hub links them and writes only its own summaries.
  - **Searchable index section:** 343 pages labelled Revolve Labs (a resource listing per model plus every published guide, manual, API document and tool, linking the Revolve page or its public file link), grouped by their own publisher in search and in each family; the Zeus section is unchanged (1027 pages).
  - **New families (3):** Auradine Teraflux AT1500 / AT2880 (says plainly that only locked bill-of-materials entries exist), Whatsminer immersion-cooled M36S / M36S+ / M36S++, and Firmware, recovery images, PIC / EEPROM files, jigs and tools (what each file type is for, when to use it). Now 57 families, 17 brand groups.
  - **Merged into existing families:** fixture, pattern-test, fixed-chip, endless-scan and partial-hash-rate symptoms for the S19 / S17 / S11-S15 boards; S9 fin, domain-balance and "J:4" symptoms; control-board bricking after an interrupted recovery; Whatsminer hydro loop care (filtration, flush, relief valve, air, connectors, condensation, draining) and the alternating-LED alarm rule; Avalon log-field reading order, restart reasons, disassembly order and a power-supply repair flow (staged no-output check, ripple, data link); ElphaPex DG1 operating limits and firmware package types. Values from non-Bitmain documents are labelled *community* with their source; Antminer entries stay link-only (`BITMAIN_VALUES` off).
  - **17 new fault codes / log values:** Whatsminer 326, 329, 5030-5112 series, 8000, 8010, 8020, 8400, 100001-100003 and Avalon restart-reason and status flags. Now 130 codes, 1496 sources.
  - Swarm Hub wording only (8-word overlap check against 1179 source texts: 0 shared). Generator: `gen_revolve.py`, `write_index.py` in the build folder. Tests: `test_v1190_revolvekb.py`.
  - **What it says:** the S19-family sensors are local sensors of the LM75A type (some boards TMP75-class) that read their own die, not an ASIC diode; I2C address range, pinout and supply range come from the datasheets; PIC boards read them through the PIC, no-PIC boards (S19j Pro NoPIC, S19 XP, S19k Pro) very likely over the control board's own bus; per-model count and designators (S19, S19+, S19 Pro, S19a, S19 BHB42831, S19j Pro, S19 XP, S19k Pro); how stock firmware, Braiins OS+ (T5) and LuxOS react; an 11-step sensor workflow and 5 sensor symptoms; 7 new log lines / codes. Conflicts (addresses, parts, S19k Pro PIC) and gaps (level shifting, XP / k Pro designators) are listed, not guessed.
  - **Where:** Repair library → the three S19 families get a "Temperature-sensor circuit" section; the S19 Pro `TEMP` test point is expanded (part, supply and address range, bus idle level, compare-with-good-board), with a new `TEMP-I2C` point, and the S19j Pro and S19 boards gain `TEMP` points; one new conflict entry. The AI answers sensor questions from the library (chat form) and from the board guide when a machine is named; the post-check accepts only the datasheet / community figures above.
  - **Policy unchanged:** `BITMAIN_VALUES` stays off, the Bitmain readings stay hidden and link-only, and no figure from a Bitmain guide was added. Reference designators are identifiers read from public pages, not measurements.
  - Tests: `test_v1190_s19sensor.py`.
- Version 1.19.1 everywhere; live update `SwarmHub-update-v1.19.1-for-1.18.0.zip` (`tools/build_v1191_update.py`, replaces the v1.19.0 builder; needs 1.18.0 or newer).

## v1.19.0 (2026-12-11)
- **New name: Swarm Hub** (was Miner Hearth). Title, header, footer, AI helper, docs, installers and download names all say Swarm Hub. New installs use `SwarmHub.exe`; a live update from 1.18.x keeps the existing exe file name.
  - **Settings move automatically:** on first start, if `userdata/swarm_hub.json` is missing, Swarm Hub copies `userdata/miner_hearth.json` (or the older `nonce_keeper.json`) to it. The old file is kept as a fallback. Backups made by Miner Hearth restore fine; new backups are named `swarm-hub-backup-*`.
  - The Windows installer upgrades a Miner Hearth install in place (same uninstall entry); it removes the old `MinerHearth.exe`, its shortcuts and moves the sign-in entry to `SwarmHub`.
  - Kept on purpose for compatibility: module file names, the update package format id `miner-hearth-update`, export format ids, the Docker image path, the Umbrel app id, the systemd unit and the `MINER_HEARTH_*` environment variables.
- **Wallet balances panel.** Type a coin and an amount to see its live fiat value, the price, 24 h change and the total. No addresses: coin + amount (+ an optional short note) only, for personal tracking, not trading.
  - Coins: BTC, BCH, BSV, XEC, ZEC, LTC, DOGE, ETH, ETC, SOL, KAS, XMR, DGB, RVN, ERG, ALPH, XRP, ADA, BNB, USDT, USDC and more.
  - Prices come from the existing coin price feed (CoinGecko, every 10 minutes). The whole coin list is always asked for, so the request does not reveal which coins you hold.
  - Saved in `userdata/swarm_hub.json` (`wallet_balances`, default empty) and in backups. API: `GET/POST /api/nk/wallet`. LAN viewers can't see or change balances.
  - It's a normal layout panel: collapsible, movable, Full/Half width, hide/show in Edit layout; collapsed it shows the total and the coin count.
- **Minimal machine cards by default.** A new install shows only hashrate, best difficulty (session / all-time) with the share count, every temperature, last share, session time (uptime), and power with efficiency. Every other card field (fans, frequency, voltage, error rate, Wi-Fi, ASIC domains, sparklines, pool info, profit, block odds, boards, tuner, action log, chip health, firmware badge…) is off but can be turned on in Settings → Display fields or Edit layout → Fields. **Reset** restores the minimal set. Existing users keep their saved choices.
  - The fault badge, Details and Troubleshoot buttons and the safety guard line stay on.
  - The per-card profit and block-odds tiles have their own switches now (`card_profit`, `card_block_odds`), so the Profit and Block odds panels are not affected.
- **Help & support spot:** "Help & support: Discord **bubba_82**" with a Copy button in the dashboard header, a line in the footer, and in the README.
- **Installers for more systems:** Linux `.deb`, `.tar.gz` and `.AppImage` (`tools/build_linux.sh`), macOS `.app` + `.dmg` (`tools/build_macos.sh`, Apple Silicon and Intel), and a GitHub Actions release workflow (`.github/workflows/release.yml`) that builds Windows, Linux and macOS packages and makes a draft release. Update zip: `tools/build_v1190_update.py` (needs 1.18.0 or newer).
- **Open-source schematics, offline.** Details → Board test points → **View schematic** shows the board's schematic in the page (and **Open schematic in new tab**), with the author, upstream repository and licence under it. Bundled, unchanged: Bitaxe Gamma 601, Bitaxe Hex v300–v304 (CERN-OHL-S-2.0) and Lucky Miner LV07 (GPL-3.0), 4.0 MB in the `schematics` folder with the licence texts and `ATTRIBUTIONS.md`. Served read-only at `GET /api/nk/schematics/<id>` (fixed list of ids; each file's SHA-256 is checked first). Bitmain Antminer guides stay link-only. Boards whose repository has only KiCad files (Supra, Ultra, NerdQAxe+/++, NerdOCTAXE-γ) show a note instead. A live-update zip can't carry PDFs, so it shows an online link.
- Sample screenshots made with synthetic demo miners in `docs/screenshots/`.
## v1.18.1.9 (2026-12-08, test build)
- **Collapse / expand every dashboard panel.** Each of the 17 panels in Edit layout has a chevron button at the left of its header, always visible (not only in edit mode). The chevron has `aria-expanded` and a label such as "Collapse Fleet health" / "Expand Fleet health", and works with Enter / Space. Clicking the panel's title toggles it too (not the header's other buttons, links or inputs).
  - Collapsed = only the header bar with the title. The panels without a header of their own (network stats & coin prices bar, time-of-use bar, fleet summary bar, power cost & odds bar, machine cards) get a small generated header, shown as a header bar only while collapsed, with a short summary where it is cheap (machines online, block height, node count, pool accounts). While expanded the chevron sits at their left end; their layout is not changed.
  - **Saved:** the collapsed state is the existing `layout.panels[key].collapsed` in the settings (`userdata/miner_hearth.json`), with this browser's `nk_layout_v1` copy as the fallback. v1.18.1.8 kept "opened" only until the next reload; that session-only override and its separate "▸ Title (collapsed; press to show)" bar are gone.
  - **One setting:** the header chevron, the title click, the editor's tick box (renamed from "Start collapsed" to **Collapsed**) and the new **Collapse all** / **Expand all** buttons (top toolbar and Edit layout editor) all set the same saved flag.
  - A collapsed panel stays in the page and keeps updating in the background, like a hidden panel.
  - **Reset to default layout** expands every panel, as before.
  - Fix: a network stats / time-of-use bar that is switched off (`hidden`) is no longer shown when a layout rule sets its display.
  - The AI helper's UI map lists the panel chevron and Collapse all / Expand all; `nk_uimap_gen.py` regenerated.
- **Board test points and guided troubleshooting (data and code, no AI needed).**
  - **Troubleshoot button** on every machine card (next to Details; show / hide it under Settings → Visible Data Fields → *Troubleshoot Button*, or in Edit layout). It opens a drawer with 14 guides (offline, hashrate dropped, overheating, rejected / stale shares, no shares, pool stats empty, power capped, node out of sync, app update / startup, AI helper (Ollama) not connecting, no chips, Antminer chain missing, ASIC count low, core rail short). The guides the machine's live readings or active faults point at are marked *suggested* and opened first.
  - **Steps that don't apply are skipped** from the live snapshot: a step for another machine type (for example an Antminer chain check on a Bitaxe), a live-reading step on an offline machine, a node step when no node is set up, an Ollama step when the helper uses an online API. Skipped steps are listed, with the reason, under the steps.
  - Every step is FOUND / OK / NO DATA (the machine doesn't report it) / CHECK (a manual step). Hardware steps quote the machine's board table (see below) and say which readings need power on and which need it off. Safety banners come first.
  - **Board test points** tab in Details (also the Antminer hashboards and the APW12 PSU): for each test point the mode (powered / unpowered), expected value, tolerance, what an abnormal reading means, confidence and the source link. A selector shows any board by device type. 12 boards, 107 test points: Bitaxe Gamma, Supra, Ultra, Hex, NerdOCTAxe, NerdQAxe+, NerdQAxe++, Lucky Miner LV07, Antminer S19, S19 Pro, S19j Pro and the APW12 PSU.
  - **Nothing is invented.** A test point with no published value says "no verified value". Values come from published design files, firmware, datasheets and named community references, each with a source and a confidence (design file / firmware / datasheet / derived / official guide / community). Community values are labelled and are guides, not pass/fail limits.
  - **Where sources disagree, both values are shown**, with who said which (for example the ESP-Miner and HexOS self-test windows for the Gamma core voltage, or two pages of the same Antminer guide that give different domain voltages).
  - **Bitmain material is link-only** (the maintainer's decision): the entry, the page reference and the link to the guide are shown, and no figure copied from a Bitmain guide. The community values for the same test point are shown in full. 28 numeric Bitmain readings (30 with the 2 text-only ones), 14 Bitmain figures in the disagreement lists, 13 hidden text details and 10 board-level details are link-only; 26 of the 107 test points are touched and 14 of those have no visible value (they show page + link). One build-time switch, `nk_tpconfig.BITMAIN_VALUES` (default `False`), plus a separate overlay module that is not in this source tree, can put the Bitmain values back; see docs/BOARD_TEST_POINTS.md.
  - **NerdOCTAxe:** the view says there is no "Rev 3.1" design file, that the data comes from the Rev 3.0 and Rev 3.4 design files, and to compare part numbers before trusting a value.
  - **AI helper:** test-point and troubleshooting questions ("what should the core test point read on X?", "troubleshoot X, no chips") are answered by code from the table and the live snapshot, with the confidence and source of every value. When the AI is on it only explains the finished result in plain words (it never supplies values); if its explanation states a test-point voltage or resistance that isn't in the table, the explanation is dropped. New quick-question chip **Troubleshoot a machine** (works with the AI off).
  - **New post-check:** any AI answer that states a test-point voltage or resistance (a measurement sentence with V / mV / Ω / kΩ / MΩ) that is not in the shipped table has that sentence replaced by a notice naming the value. Both ends of a range are checked. Prompt rule 15 tells the model not to quote test-point values.
  - Routes: `GET /api/nk/testpoints[?device=NAME]` and `GET /api/nk/troubleshoot?device=NAME[&guide=ID[&explain=1]]` (read-only; the AI explanation only on this computer unless "allow other devices" is on).
  - Data lives in generated modules (`nk_tpdata.py`, `nk_tpguides.py`) so live updates, the Docker image and the Windows program carry it like any other module. The AI helper's UI map lists the Troubleshoot button, the Board test points tab and the chip; `nk_uimap_gen.py` regenerated.
  - Packaging: the spec lists the new modules and excludes the Bitmain overlay unless the switch is on; the Docker image deletes it unless built with `--build-arg BITMAIN_VALUES=1`; `tools/make_update.py` skips it unless the switch is on.
- The 60 s step-up interval is unchanged. `config.json` still ships with `"devices": []`.
- Tests: `test_v11819.py`, `test_v11819b.py` (45 tests: data shape, citations, link-only leak checks, the switch, guides and the evaluator, the chat answers, the post-check, the AI explain-only flow, the routes, the UI and packaging).

## v1.18.1.8 (2026-12-08, test build)
- **The AI helper no longer names the wrong firmware.** Asked "What firmware is on <Bitaxe Gamma>?", it answered Braiins OS and pointed to places that don't exist. Cause: in the short context for small local models, a Bitaxe line had its device type and model but not the firmware or version the miner reports (the version string, e.g. `v2.13.1-hexos.1`, is what the Fleet health panel shows), while the Antminer line did say Braiins OS. The prompt also listed "Antminers with Braiins OS+" as an example.
  - Every machine's live-status line now ends with its type and the firmware **as the miner reports it**, e.g. `Gamma-1: ONLINE, …; Bitaxe Gamma 601, firmware HexOS v2.13.1-hexos.1`. No firmware name is tied to a device family. When the miner reports no firmware, the line says "unknown (not reported)".
  - **"What firmware is on X / what version is X running / is X up to date"** (and "please check that again" after such a question) is answered by Miner Hearth's own code from the reported firmware and the release check, not by the model.
  - **Post-check:** an AI answer that gives a machine the wrong firmware or device family is replaced by the reported values, with a note.
  - The prompt has a rule: firmware is only what the machine's line says after "firmware"; never guess it from the machine type; Miner Hearth never updates firmware.
- **Invented sub-items are caught.** The check for made-up places only looked at the first name after "Settings", so "Settings sections → Global Caps & Targets → Firmware Update" passed, and so did the machine card's "Type" / "Model" fields. Paths are now checked segment by segment, and quoted card fields are checked against the card. A firmware answer that names such a place gets the note that Miner Hearth never updates firmware and that the Fleet health panel shows versions and "update available".
- **Simple one-fact questions about one machine** (model, chip, pool, coin, hashrate, temperature, power) are answered in code from the same checked readings.
- **No false "update available" for HexOS.** Every Bitaxe Gamma / AxeOS-type device was compared with the stock bitaxeorg/ESP-Miner latest release, so a HexOS Bitaxe (e.g. `v2.13.1-hexos.1`) was flagged. Now a version or firmware string that names a non-stock fork (HexOS, Lucky Miner) or carries another unknown fork suffix (anything after the version number that isn't a stock pre-release / build label such as b4, -rc.1, -LTS, -plus, -dirty, git describe) gets no release source. Fleet health shows "update check not available for HexOS" (or "… (unknown firmware fork)") instead of a badge, and the AI firmware answers use the same result. Stock ESP-Miner Bitaxes and NerdQAxe / NerdOCTAxe devices are checked as before. No HexOS release source was added.
- **Coins to track (prices):** Settings → Network Stats & Firmware Notices has **Coins to track (prices)**, a multi-select. Default is BTC only, so the network-stats bar looks as before. With more coins selected, the bar shows each tracked coin's price and 24 h change (and market cap if **Also show market cap** is ticked), in the currency from Settings → Power Cost & Profit. The list is the mined HeliosPool coins (BTC, BCH, XEC, ZEC, DGB, CHTA, GRLC, FIX, WJK) plus the ten highest-priced coins **by price per coin**, not by market cap. Prices come from CoinGecko's public API (no key), refreshed at most every 10 min and cached in `userdata/coin_prices_cache.json`. CHTA and WJK are not listed by CoinGecko and show "unavailable". The AI helper gets the tracked prices when more than BTC is tracked.
- **Edit layout: a customizable dashboard.** The new **Edit layout** button in the top toolbar (also in Settings → Layout) opens an editor that covers every top-level panel, found from the page itself: Nodes, Daily report & AI helper, This PC, Fleet health, Pool user stats, the network stats & coin prices bar, the time-of-use bar, the fleet summary bar, the power cost & odds bar, Block odds per coin, History charts, Fleet comparison, Pool comparison, Machine cards, Tuning log, Fault history and Recent log. For each panel: **Show** (tick / untick), **move up / down** (▲ ▼ buttons, or drag the handle), **Width** (Full / Half; two Half panels next to each other share a row, and Half is Full on a narrow window) and **Start collapsed** (a one-line bar you press to open). **Fields (n/m)** opens the list of what is inside the panel: the machine card metrics (the same switches as Settings → Visible Data Fields: hashrate, temperatures, fans, power and efficiency, best share, firmware badge, pool and so on), the fleet summary stats, the network bar items, the power cost items, Fleet health rows, This PC tiles, Pool user stats rows and worker list, Nodes rows, AI helper blocks (report, quick buttons, chat, diagnostics) and the columns of the two comparison tables. The lists are built from the page, so a new field or column appears in them by itself. **Reset to default layout** puts everything back.
  - **Display only.** A hidden panel or field is only not shown: it keeps updating, alerts, the tuner, the AI helper's settings and every setting still work. The defaults look exactly like the old page. (The newer panels, such as Fleet health, were already shown above the network bar in the old page; the default keeps them there and Edit layout can move them.)
  - **Stored** in Settings → `layout` (`userdata/miner_hearth.json`), so it survives restarts and update packages, and is part of the scheduled backups and Backup & Restore (it holds no secrets). This browser keeps a copy and sends it again if saving failed. Panels that no longer exist are ignored; a panel that is new in an update is shown, in its default place, full width and expanded.
  - Works from the keyboard (every control is a button, tick box or list; Esc closes the editor), and the AI helper knows where Edit layout is.
- The 60 s step-up interval is unchanged. `config.json` still ships with `"devices": []`.
- Tests: `test_v11818.py`, `test_v11818b.py` (synthetic machine names only).

## v1.18.1.7 (2026-12-08, test build)
- **The AI helper no longer says online machines are offline.** A small local model (3B) read old offline alerts and an old note ("… were offline for repair") as the current state. Fixed in several layers:
  - **One explicit status line per machine** at the top of what the AI sees: `Rig: ONLINE, hashing 95.00 TH/s` / `Rig: OFFLINE (not answering)`, plus `Offline machines right now: none` (or the names). Many machines: two short lines. The old `online=yes` field is now `status=ONLINE`, and the check lines say ONLINE / OFFLINE.
  - **Alerts and notes are marked as past.** Alert lines say they are past events and `[PAST - Rig ONLINE now]`; a note that says a machine was off / unplugged while Miner Hearth sees it online is tagged "may be out of date". The daily report lists past offline alerts with their time and "(earlier - it is online now)". The prompt has a rule: only the live status lines say whether a machine is up now.
  - **"What should I check today?" is built by Miner Hearth, not the AI**: Offline machines right now, Flagged readings, Faults, What to check ("Nothing needs doing." when empty) and your notes. Questions like "Why did you flag X as offline?" / "Is X down?" are answered from the live status and the recent alerts, without the model.
  - **Post-check:** an AI answer that says a machine is offline when it is online (or online when it is offline) is replaced by the live status, with a note. Pasting the same wording back ("flagged as offline") is accepted only when Miner Hearth really raised an offline alert in the last 24 h. Past-tense statements, "not offline", "check that X is online" and "if X goes offline" are not touched.
  - **Invented buttons:** "click the online status" now gets the honest answer that the online / offline state on a card is not a button (Details lists every reading; past alerts are in the Recent log and Settings → Full Event Log).
  - **Daily report:** *Flagged* and *What to check* are always Miner Hearth's own text. The AI only writes the short *What changed* part, and it is dropped when it contradicts the checks, the live online / offline state or names places that don't exist.
- **Installed Ollama models appear in a real dropdown.** Settings → AI helper reads the models from Ollama (`/api/tags`) when you open the settings, when you switch to Ollama or change its address, and when you press Refresh — you no longer have to press Test connection and type a name (the old suggestions list also hid names that didn't match what was already in the box, so a newly pulled model such as qwen2.5:7b could be missed). Each row shows the name and size; the saved model stays in the list and is marked "not installed" if Ollama doesn't report it; Other… reveals a box for typing a name by hand. If Ollama isn't running at that address, the list falls back to the text box with a clear message and an `ollama pull` hint. The small-model hint still follows the selected name. The OpenAI-compatible provider stays a text field (its /v1/models list can fill the suggestions if a key is already saved; the key never leaves this computer).
- **Small-model hint:** Settings → AI helper shows a gentle note when the local model is about 3B or smaller (including a plain `llama3.2`), suggesting a larger one such as llama3.1:8b or qwen2.5:7b if the computer has the memory (7-8B models run on the CPU, slowly, without a big graphics card). No setting is changed.
- **Fleet health panel** (main page): everything below in one place, computed by Miner Hearth's own code; nothing in it changes a machine.
  - **Nodes:** sync %, height vs headers, peers in / out and a "behind" warning for every node in Settings → Node Monitoring (its RPC login stays on this computer, server-side). **Solo pool work:** Miner Hearth remembers ckpool's last "Block hash changed" log line and when the node's height last changed; when the node moves on and the pool doesn't switch to new work within the limit (default 15 min), or the pool's status file stops updating, you get "Solo pool not getting new work" (stale block template). **Disk space** (off by default): the folders that hold node data and the system drive, with % and GB thresholds (defaults 10 % / 20 GB), alerting once when low and once when OK again.
  - **Early hardware warnings** (labelled "Early warning", shown on the card and the panel; notifications off by default): the last 24 h are compared with the week before at the same clock, with time-of-use / quiet-capped hours, the first 30 min after a start and pool switches / restarts left out: chip / board temperature creeping up (allowing for the room temperature when the miner reports it), fans faster for the same work, error or pool-reject rate rising, one hashboard losing hashrate while the others are normal, VR temperature on Axes. Trends are kept as hourly buckets for 8 days (`userdata/trends.json`); about two days of readings are needed first. Thresholds in Settings → Fleet health & extras.
  - **Power cost per machine** for the last 24 h from the measured power: the flat rate, or **peak / off-peak prices** (empty by default) with peak hours typed in ("Mon-Fri 16:00-21:00") or taken from the Time-of-Use Schedule windows.
  - **Solo odds** (expected time to a block, chance per day / year) per machine and per coin. With "Use HeliosPool's network difficulty" on (off by default) the difficulty comes from HeliosPool's public pool-wide `pool.status` (one GET per coin every 15 min; never a per-wallet or per-user page). **Coin suggestions for Bitaxes** (off by default) compare the SHA-256 HeliosPool coins (BTC, BCH, DGB, CHTA, WJK, FIX, XEC) by network difficulty; suggestion only, nothing is switched, and the text says coin value and rewards differ.
  - **Firmware:** each machine's firmware / version from its API, with the existing release check (Settings → Network Stats & Firmware Notices) flagging "update available". Nothing is ever updated automatically.
  - **This week:** the weekly summary (below).
- **Internet vs pool outage** (off by default): every 30 s Miner Hearth checks the router (found automatically or typed in) and a few public hosts (default 1.1.1.1, 8.8.8.8, 9.9.9.9 on port 443; changeable). After 3 failed checks you get one **Internet down** (or **Local network down** when the router doesn't answer either) event, and the pool-type alerts (no shares, fallback pool, pool rejects, hashrate drop, node and pool-stats alerts; offline too when the router is down) are held back. **Internet back** says how long it was down and lists the held alerts once.
- **Repair log per machine:** Details → Repair log, dated entries (repair, part swap, firmware change, note) stored in `userdata/repair_log.json` (ships empty, included in backups). The AI helper sees them, scrubbed, as history ("NOT the current state").
- **Weekly summary:** uptime, average hashrate, kWh and cost per machine, blocks found (and orphaned) and alert counts, all computed in code; shown on the panel, optionally sent as a notification (day and time, off by default). With "Let the AI helper add one short line" on, the AI may add one sentence, which is dropped if it brings any number that isn't in the summary.
- **Scheduled settings backups** (off by default): every N days (default 7), keep the newest N (default 8), in `userdata/backups/`, never with passwords, API keys, PINs or webhook tokens; Back up now, and download any of them from Settings → Fleet health & extras (restore with Backup & Restore, which now also restores the repair log).
- **Braiins Pool account stats:** Settings → Pool user stats → Braiins Pool takes a read-only access-profile token. It is kept in `userdata/pool_accounts.json` (file mode 0600 where supported), sent only to pool.braiins.com in the `Pool-Auth-Token` header, never shown again, never in exports, backups, logs or diagnostics (scrubbed from error messages). Machines on `*.braiins.com` are matched automatically; at most one check a minute (Braiins asks for at most one request per 5 s).
- **eCash Avalanche note:** Block Found alerts for eCash say a block is final once Avalanche finalizes it; an orphaned or unconfirmed eCash block explains that Avalanche picked another block (normal on eCash now and then, not a fault).
- Webhook types for Internet down / back, Early warnings and Weekly summary (each is only sent when its feature is on). The AI's map of the dashboard knows the new panel, settings, card tag and Details tab.
- The 60 s step-up interval is unchanged. `config.json` still ships with `"devices": []`.
- Tests: `test_v11817.py`, `test_v11817b.py` (synthetic machine names, addresses and numbers only).

## v1.18.1.6 (2026-12-07, test build)
- **The AI helper knows the dashboard.** A built-in map of every toolbar button, panel, Settings section, card button and setting (`nk_uimap.py`; the field / button list `nk_uimap_gen.py` is generated from the dashboard HTML by `tools/gen_uimap.py`, and a test fails when it is stale or when a setting has no map entry). The helper gets the map, a snapshot of the current settings with no secrets (time-of-use windows and caps, alert thresholds, global caps & targets, which features are on) and the rule to name only places in the map. Every answer is post-checked: a made-up name (for example a per-machine "Time Of Use tab" or an "Alerts during Time Of Use" setting) gets an honest note with the real alternative (Settings → Time-of-Use Schedule, the window's Machines field, "Pause hashrate-drop alerts during TOU"). When something isn't in the facts the helper is told to say "I don't have that data" and how to get it; the context lists what Miner Hearth does not know.
- **Time-of-use aware hashrate alerts.** While a time-of-use window limits a machine, and for the ramp grace after it (Settings → Alerts → "Time-of-use settle / ramp grace", default 15 min), the hashrate-drop alert compares with the hashrate expected at the limit: the machine's own level from earlier windows with the same cap, or its normal hashrate scaled by cap ÷ normal clock (or power target ÷ normal power). Well below that, or offline, still alerts. Machine cards show a **TOU limited** tag (cap, until when, expected hashrate) and the AI facts and the diagnostics verdicts use the capped level. New setting Settings → Time-of-Use Schedule → **Pause hashrate-drop alerts during TOU** (off by default; offline alerts keep working).
- **AI helper upgrades** (work with Ollama and with your own OpenAI-compatible key):
  - 24 h / 7 day history per machine (from Miner Hearth's own bounded history) and a bounded 7-day alert tally (`userdata/ai_alert_tally.json`, at most 64 machines × 168 hours).
  - The tuner's decisions explained in plain words from the tuning log.
  - Links in answers (`[[set.schedule]]`, `[[card:<machine>]]`) become buttons that open the Settings section or scroll to the card; links to places that don't exist are removed.
  - **Suggestion cards (off by default):** with Settings → AI helper → "Let the helper suggest changes" on, the helper can propose an alert setting or a machine's caps & targets as an Apply / Cancel card. Nothing changes without Apply; Apply is local-only, re-validated and goes through the same path as a manual change (settings normaliser; the tuner's per-machine override checks with hard limits and the NerdOCTAxe 800 MHz opt-in; overclock opt-in, voltage control and reset are never suggested). The tuner keeps its 60 s step interval, temperature gates and the time-of-use cap. Applies and cancels are written to the event log (machine changes also to the tuning timeline).
  - Quick-question buttons: Run diagnostics, Why did my hashrate drop?, Explain TOU, How's my pool luck?, What did the tuner do?, What should I check today? With the AI off, Miner Hearth answers from its own facts.
  - Pool & block knowledge: the pool's stats as it reports them (workers exactly as the pool names them), recent blocks without any machine guessed, time-based round effort and the odds explained simply.
  - Notes it remembers ("Gamma 3 is unplugged for repair"): said in the chat or added in Settings → AI helper; stored in `userdata/ai_notes.json` (scrubbed), editable and deletable, used in answers and the daily report.
  - Thumbs up / down on each answer, saved to `userdata/ai_feedback.jsonl` (secrets scrubbed, size-limited) with an **Export feedback** button.
  - Smarter daily report: **What changed / Flagged / What to check** (and your notes), built by code from the verdicts and history; an AI-written report that contradicts the checks, or names places that don't exist is not used, and Miner Hearth adds the three sections when the AI leaves them out.
  - Bare API keys (`sk-…`, `xai-…` and similar) are now hidden in everything sent to the AI and in saved notes / feedback.
  - Small local models get a trimmed context (section budgets, short UI map unless the question is about where something is, shorter chat history, `num_ctx` 8192).
- The 60 s step-up interval is unchanged. `config.json` still ships with `"devices": []`. API keys stay on the server.
- Tests: `test_v11816.py` (synthetic names and addresses only).

## v1.18.1.5 (2026-12-07, test build)
- **Pool user stats: "Other pool" links that answered "the pool's answer is not JSON."** The stats reader now accepts **NDJSON** (several JSON objects, one per line, as ckpool / HeliosPool `pool.status` and `/users/<address>` send them) and several JSON objects one after the other, and it strips a **BOM**. JSON sent with a `text/html` or `text/plain` content type is read as JSON. When the pasted link opens a **web page** (HTML), Miner Hearth looks for the pool's JSON data instead:
  - **HeliosPool stats site** `https://stats-<coin>.heliospool.com/users/<address>` (also `%3A` for `:` and `?address=`), the **HeliosPool website** `https://heliospool.com/...?...address=<address>` (coin from `?coin=` or the `ecash:` / `bitcoincash:` prefix) and `api-<coin>-<region>` links are read from the stats site's own JSON, `https://stats-<coin>.heliospool.com/api/users/<address>` (the same data the page shows), or else from the four regional JSON APIs `https://api-<coin>-{us-west,us-east,eu-west,au-south}.heliospool.com/users/<address>` (combined).
  - **ckpool solo** (`solo` / `eusolo` / `ausolo.ckpool.org`) pages with `?address=` → `/users/<address>`.
  - **Public Pool** `https://web.public-pool.io/app/<address>` → `https://public-pool.io:40557/api/client/<address>`.
  - Any other page: JSON / `pool.status` links written in the page (same site) are tried.
  - When it reads a different link, the Test button says so ("The pasted link is a web page; Miner Hearth read … instead."). Otherwise the error names the links that were tried and says which JSON link to paste. When every server answers 404 it says the pool has no stats for that address yet.
- **Block-found notifications show no machine, only the worker.** Block Found, Block Confirmed, the hourly block summary, orphaned / not-confirmed notes, the Settings → Block "Recent triggers" list and the test block notification no longer have a "Machine:" line and no longer carry a machine name. The worker is **exactly the worker name the pool lists for the block**. Before, a block found through the pool's user stats by a worker Miner Hearth does not know (a hashrate rental has its own worker name) could be tied to the only machine on that payout address, and that machine's name was shown. That guess is gone: a pool worker is only matched to a machine internally when the names are identical (to merge it with the miner's own report), and it is never shown. If the pool lists no worker, the alert says "Worker: not reported by the pool".
- The 60 s step-up interval is unchanged. `config.json` still ships with `"devices": []`.
- Tests: `test_v11815.py` (synthetic addresses and data only).

## v1.18.1.4 (2026-12-06, test build)
- **This PC card** (new `nk_hostpc.py`; off by default, Settings → This PC): shows the computer Miner Hearth runs on. **NVIDIA GPU** temperature, fan, power / power limit, load and clock read with `nvidia-smi` (comes with the NVIDIA driver; no administrator rights needed; "unavailable" when it isn't installed). Optional **CPU temperature** (off by default) through the bundled LibreHardwareMonitor 0.9.6 library (`hostpc\lhm`, MPL-2.0, portable zip only): Windows only gives CPU sensors to programs started as administrator and the library needs the separately installed PawnIO driver, otherwise the card says "unavailable" and why. **A miner on this PC**: nheqminer's API (start it with `-a <port>` and enter that port; off / empty until you do) gives Sol/s and accepted / rejected shares. Alerts (through the usual banner, sounds, toasts and webhooks): **GPU hot** (default 83 °C, once per GPU, "cooled down" note 5 °C lower) and **local miner offline** (after 120 s by default, "back online" when it answers again). No addresses, worker names or paths are preset.
- **Global targets up to 1000 MHz and 1300 mV** (by hand, Settings → Global caps & targets, per-machine overrides and Manual control). Defaults stay **850 MHz / 1250 mV**; existing settings are not changed. A clear warning shows when a value is above the machine's stock settings (Bitaxe Gamma / NerdOCTAxe stock 525 MHz / 1150 mV) and a red one above the safe range (850 MHz / 1250 mV); the red one also appears on the machine card. The NerdOCTAxe still needs its opt-in above 800 MHz. Old configs from before v1.7 keep their 1250 mV clamp. The 60 s step-up interval, emergency drops and Braiins cooldowns are unchanged.
- **AI diagnostics fixed** (new `nk_verdicts.py`): Miner Hearth now judges every reading itself (OK / warm / hot, low / very low, high) against **that machine's own limits** (its ASIC / VR / chip targets, Braiins' own chip targets when Braiins power management is on, its power limit, its normal hashrate) or against **other machines of the same model** (at least two). A Bitaxe is never compared with an Antminer. The AI gets these verdicts instead of raw numbers and may only call a reading a problem when it is in the flagged list. **Run diagnostics** (AI panel and Settings → AI helper) builds the report by code; the AI only adds the explanation (Miner Hearth's own explanation is used when the AI is off). A post-check catches answers that get the facts wrong ("64 °C is above 72 °C", calling an OK machine a problem, comparing different kinds of machines): a chat answer gets a correction note, and a daily report / diagnostics explanation that fails the check is replaced by the code-built one. The "hottest machine" fact across different kinds of machines was removed.
- **Live update:** the v1.18.1.4 package installs on v1.18.0 and newer. The CPU-temperature library is not in the live update (packages carry program files only); use the portable zip for CPU temperature.
- Tests: `test_v11814.py` (synthetic names and data only, no network), including the original wrong AI answer as a regression test.

## v1.18.1.3 (2026-12-04, test build)
- **Best share (Antminers):** the card shows only **Session** and **All-time**. "Since boot (all pools)" and the extra best-share chip under Efficiency are gone. Session = best since the later of the miner's last boot and its last pool switch. A switch is detected from a change of the active pool URL / user (Braiins POOLS, AxeOS stratumURL), and the switch time is saved, so it survives a Miner Hearth restart. A failback to a pool already used since boot keeps the miner's own per-pool value ("since boot"); a pool used for the first time gives "since the pool switch". A miner reboot that happened while Miner Hearth was closed is detected too. All-time is never lower than the session or the since-boot value. The same rules apply to Bitaxe / NerdAxe.
- **Braiins power target, what Braiins really says:** when the miner holds less power than Miner Hearth asked for, Miner Hearth reads Braiins' own state (read-only gRPC: tuner state and current target, saved target, Dynamic Power Scaling settings, cooling target / Hot temperatures, the hottest sensor Braiins regulates on, and the allowed power range). The card then names the reason in plain words: DPS lowered it, the tuner is still profiling, a cooling limit, above Braiins' maximum (model/PSU), or Braiins' saved target is lower. It also says when Braiins' target temperature is below Miner Hearth's chip target. If the target was changed on the miner itself, Miner Hearth adopts that value instead of reporting a cap. A Dynamic Power Scaling *setting* in TUNERSTATUS is no longer mistaken for the live power limit. SetPowerTarget stays SAVE_AND_APPLY (saved to the miner's config).
- **After a time-of-use window ends (Antminers):** the power target goes back to the pre-window value (or the configured maximum if Miner Hearth started inside the window) in **one** SetPowerTarget instead of 50 W steps from the window value. Braiins gets 10 minutes to ramp and the cap counters are reset. After every power-target change Braiins gets 3 minutes before any cap check. A chain that is still "Tuning" / "Testing performance profile" is not counted as a cap. The card shows "ramping" during the grace. Hot chips still win (the power steps down). The step interval is unchanged.
- **Pool user stats workers list:** it stays open across refreshes once clicked and closes on a second click. Inactive workers are hidden behind a small "show N inactive" toggle.
- **AI helper:** a coaching system prompt (plain words first, cause then fix, numbers in context, no raw log lines unless asked). The model gets pre-digested **Key facts**: machines online, total hashrate / power / W/TH, offline machines, the highest share difficulty by any connected miner (which machine and when), the best share of the current session, the hottest machine, and Braiins power reasons. Numbers are formatted the dashboard way (3.89G, 98.00 TH/s; never 3.89e+09). Alerts and tuning are grouped instead of pasted as raw lines. A small built-in beginner knowledge base (new `nk_ai_kb.py`) covers hashrate units, shares / difficulty, best share, blocks, solo vs pool, odds / expected time, W/TH, electricity cost, temps / cooling, nodes, orphaned / Avalanche-invalidated blocks, payouts / wallets, Braiins power / DPS, pool failover and common errors. Only the topics matching the question are sent, so small Ollama models cope.
- **Card header:** Rename / Restart / Remove (and the move arrows) stay together on one line.
- Tests: `test_v11813.py` (synthetic data only, no network).

## v1.18.1.2 (2026-11-30, test build)
- **Pool user stats on Windows (fix):** HTTPS requests from the Windows program only trusted the root certificates already in the Windows certificate store. Windows adds some roots only when a browser first needs them (and Chrome / Firefox bring their own), so on many PCs the Let's Encrypt roots (ISRG Root X1 / X2) used by HeliosPool and solo.ckpool.org were missing and every request failed with "certificate verify failed" (mempool.space, on another authority, kept working). Miner Hearth now bundles Mozilla's list of trusted root authorities (`nk_cacerts.py`, 113 roots, from certifi) in addition to the system store, for pool user stats, explorers, the pool block feed and update checks (new `nk_tls.py`; certificate checking stays on). The fix is in the live update, so v1.18.0 / v1.18.1 programs get it too.
- **Pool user stats errors are visible:** each pool card shows what went wrong ("SSL certificate error: …", "HTTP 404: the pool has no stats for this address yet", "timed out after 10 s", "DNS lookup failed", …) with the number of tries and when it tries next, plus a hint; Settings → Pool user stats lists each account's state. A new or changed error is logged once as a warning (repeats at info level, "working again" when it recovers). **Test pool connections** (Settings → Pool user stats) opens every known pool's stats server over HTTPS without your address and shows the result and the certificate store in use. Pool user stats and the daily report now run on their own short loop, so a slow or failing step elsewhere (explorers, pool feed) can't hold them up. All-capitals CashAddr / bech32 addresses are lower-cased for the pool.
- **Restart button** on each machine card (after "Are you sure?"): AxeOS (Bitaxe / NerdAxe) via `POST /api/system/restart`; Braiins OS+ via the public API (gRPC `ActionsService/Reboot` on port 50051 with the login saved on the card; REST fallback). Logged in the event log, fault history and tuning log; respects dry-run. Greyed out with an explanation on stock or other firmware (those keep their own Reboot control where Miner Hearth has one).
- **Machine IP is a link** to the miner's own web page; in the desktop app it opens in your default browser (not inside the Miner Hearth window).
- **Best share in calm blue** (#5aa9e6 on dark, #1d6fb8 in the Light theme; not bold): card, session / all-time, since boot, fleet summary, node pool and pool user stats.
- **Braiins power target held lower by the miner:** if Braiins OS+ keeps a lower power limit than Miner Hearth asked for (TUNERSTATUS `PowerLimit`, or Dynamic Power Scaling's `ScaledPowerLimit`) for 3 polls, Miner Hearth stops nudging the target up, shows "Miner is holding X W (Miner Hearth asked for Y W); Braiins Dynamic Power Scaling or cooling settings may be capping it" on the card, logs it once, and shows the limit the miner really holds. Your step interval and other settings are unchanged; it resumes when the miner follows the target again.
- **AI helper and daily report** (new `nk_ai.py`, `nk_ui11812.py`; off by default, Settings → AI helper & daily report): a read-only chat about your machines and a short morning report (default 07:00) on the dashboard, optionally also sent through your notification / webhook channels. Providers: a local **Ollama** model (default `http://localhost:11434`; Test connection lists the installed models) or any **OpenAI-compatible API** with your own key. The key is stored on this computer only (`userdata/ai_secret.json`), never sent to the browser, logged, or put in diagnostics or backups. The model gets a compact summary (statuses, alerts, tuning, faults, nodes) with wallet addresses, passwords, tokens, MACs and e-mail addresses removed and IP addresses masked (optional). When the helper is off or doesn't answer in time the report is a plain summary. AI settings, the key and Test connection only work on this computer; the chat from other devices is off unless allowed.
- **Live update:** the v1.18.1.2 package installs on v1.18.0 and newer (it carries every program file changed since v1.18.0).
- Tests: `test_v11812.py` (synthetic data and public test vectors only, no network).

## v1.18.1.1 (2026-11-29, test build)
- **Test build numbering:** a fourth number marks a test build (v1.18.1.1 comes after v1.18.1 and before v1.19.0). Version comparisons (live updates, "needs Miner Hearth X or newer") handle four numbers, and the version is no longer masked like an IP address in diagnostics and compatibility captures.
- **Pool user stats** (new `nk_userstats.py`, `nk_ui11811.py`; off by default, Settings → Pool user stats): Miner Hearth reads your account stats from the pool each machine is mining on (the active pool; the backup pool while the miner uses it) and shows them in a new **Pool user stats** section: hashrate the pool sees (5 min / 1 h / 1 day, as the pool reports), workers online, shares, best share (session / ever), unpaid balance, estimated next-block reward, last payout, blocks found and last share, with a worker list. Each machine card gets a **"Pool sees X vs miner Y"** line (difference in %), matched by worker name.
- **No-setup pools:** HeliosPool (every region is asked and the results added up), solo.ckpool.org / eusolo / ausolo, solo.cat, OCEAN (statsnap, hashrate, payouts; blocks from the pool's recent block list), solopool.org (all coins, also XEC; region hosts pick the coin from the port or address) and public-pool.io (plus self-hosted Public Pool on your network: the API port is probed once and the pool is marked "no stats link" if none answers).
- **Other pool (paste a stats link):** paste the pool's JSON stats link with `{address}`, `{user}` or `{worker}` placeholders and the stratum host it belongs to. **Test** detects the format (ckpool, Public Pool, open-ethereum-pool / solopool, Miningcore, NOMP or plain JSON) and suggests a field mapping for plain JSON, which you can edit; the detected format and mapping are saved (`userdata/pool_user_stats.json`, not in backups). Adding, changing and testing these entries works only on this computer.
- **Polite fetching:** requests are made by Miner Hearth (not the browser), one per pool account however many machines use it, every 5 minutes by default (60 s minimum). Errors back off (doubling, up to 30 minutes; 15 minutes after "rate limited" or "not found"); the last good values stay on screen with their age.
- **Privacy:** payout addresses are shortened on screen and in logs, and left out of diagnostics (which list each pool and its status only) and backups; error messages never include the link or address. Braiins Pool (needs an access token) is planned for a later build; the adapter list already has a place for pools that need a token.
- Tests: `test_v11811.py` (synthetic and public test addresses only, no network).

## v1.18.1 (2026-11-29)
- **Hashrate-drop alerts and time-of-use windows:** when a time-of-use window (or quiet hours) lowers a machine's frequency cap (AxeOS machines Miner Hearth tunes) or Braiins power target (Antminers with power control on), the hashrate baseline is scaled down to that limit, and no drop alert fires for 15 minutes after a window starts or ends (`alerts.hashrate_drop.tou_grace_min`). A real drop below the scaled expectation is still reported ("baseline scaled to the time-of-use limit").
- **Session best share on Braiins OS / CGMiner Antminers:** the session best is now the active pool's POOLS "Best Share", the same value the miner shows, also after a failback to a pool used earlier since boot (it was reset and could show a much smaller later share). The miner's summary Best Share (all pools since boot) is shown next to it ("Since boot (all pools)"), and the diagnostics export includes the session-best tracker (pool user names left out).
- **Live updates:** the "needs Miner Hearth X or newer" check uses the running version (program + applied update), not only the installed program. A package made for a newer program than the installed one keeps the applied update's files it doesn't replace (merge). Before applying, every module a package imports must be in the package, the kept files or the installed program; otherwise it is refused with a message to install the full version. `tools/make_update.py build --baseline <source of the target program>` checks a package holds every program file changed since that program and that its imports exist. These updater fixes take effect with the v1.18.1 portable zip (the updater itself can't be live-updated).
- **Start-up crashes** (for example a live update that can't load) are written to `logs\autotune.log` even before logging has started.
- Tests: the fake Docker container names in test_v118 are generic.

## v1.18.0 (2026-11-28)
- **Node cards show the mining on each node** (new `nk_poolstats.py`, `nk_ui118.py`). Connect a Bitcoin-style node in Settings → Node Monitoring and Miner Hearth finds the **ckpool** (solo or pooled) that gets its work from that node: connected workers (active / idle / disconnected), total hashrate (5 min, 1 h, 1 day), users, shares per second, accepted / rejected shares, best share, round progress (% of network difficulty), blocks the pool solved, when the pool last updated, and a list of workers with their hashrate and last share.
- **Found automatically:** running Docker containers that look like ckpool are inspected read-only (`docker ps`, `docker inspect`, `docker cp … -`; or the Docker Engine socket on Linux): the container's `ckpool.conf` gives the node address(es) (`btcd`) and log folder, and a pool whose node port (and host: 127.0.0.1, localhost, host.docker.internal, the Docker bridge, this computer's own addresses or the node's address) matches the node's RPC port is shown on that node. Log files are read from the host folder of the container's mount, or through `docker cp` when they only exist inside the container. Without Docker, usual ckpool folders are checked (`~/ckpool/logs`, `/opt/ckpool/logs`, `/var/log/ckpool`, `C:\ckpool\logs`, …). Detection runs every 10 minutes (and on **Test connection** / **Check now**); the stats are read on every node check.
- **Pool log folder** per node (Settings → Node Monitoring → node form), for when detection can't find the pool: the `logs` folder, its `pool` folder or `pool.status` itself. **Find the mining pool (ckpool) on this node** turns detection off for one node; **Show the mining pool on each node** turns the feature off. Each card says how the pool was found ("Auto-detected from container …", "From the folder set on this node …") or why it wasn't ("Not found: … Set the pool log folder on this node").
- **Node debug.log:** for a node on this computer, the log path from `getrpcinfo` is read when possible (log size, last UpdateTip, cache size, recent warnings).
- **Privacy:** ckpool's RPC `auth` / `pass`, the pool signature and payout address in `ckpool.conf` and container environment variables are never read into what the dashboard sees or logged; payout addresses used as ckpool user names are shortened. Node monitoring stays off by default.

## v1.17.1 (2026-11-27)
- **Dashboard background:** a firelit stone wall behind the dashboard (`assets/dashboard-bg.jpg`, 1280×720, 61 KB), fixed and scaled to cover the window, under a dark overlay (a light one in the Light theme) with slightly see-through panels so every number stays readable. Never used in the High contrast theme.
- **Settings → Appearance → "Dashboard background"** (on by default, saved with your other settings as `ui.background`). Turn it off for the plain background.
- **Footer** at the bottom of the dashboard shows the running version ("Miner Hearth v1.17.1").
- **Fix:** after a Quick restart, Settings → Live Updates kept saying "A quick restart is needed" and kept showing the Quick restart button. The saved flag is now cleared when the program starts and just before a Quick restart.
- **Shipped as a live update for v1.17.0:** the background is a dashboard stylesheet (`ui/mh-background.css`, image embedded) that loads at once; the setting and footer are program files and need Quick restart. Roll back returns to v1.17.0 (no footer). The program now knows its own version (`PROGRAM_VERSION`), so a live update reports the right version while the installed build's version is still used for "Roll back goes to …".

## v1.17.0 (2026-11-26)
- **Renamed: Nonce Keeper is now Miner Hearth.** In British English "nonce" is slang for a sex offender, so the old name read very badly to UK users. The program, window, tray, notifications, dashboard, installer, shortcuts, install folder (`%LOCALAPPDATA%\Programs\Miner Hearth`), Apps entry, sign-in entry, update packages, backups, saved-pool exports and docs all use the new name: `MinerHearth.exe`, `MinerHearth-Setup-vX.exe`, `userdata\miner_hearth.json`, update format `miner-hearth-update`. The word "nonce" now appears only where it means the mining nonce. Internal module names keep their `nk_` prefix.
- **Your data moves with you** (new `nk_legacy.py`): on the first start, if the Miner Hearth folder has no data yet, `userdata\`, `logs\` and a customised `config.json` are **copied** from the old install (installed or portable). Nothing is overwritten, the old folder is never changed, `userdata\updates\` is skipped, and the result is recorded in `userdata\migration.json`. Old backups, saved-pool exports, update packages and the old LAN request header are still accepted; old sign-in entries are moved.
- **Installer:** new component *Move from the old name (Nonce Keeper)*, ticked when an old install is found: closes the old program (asks first), removes the old program files, shortcuts, sign-in entry and Apps entry, keeps the old data for the copy above.
- **Live updates:** an old v1.16.x program can't live-update to v1.17.0 (the program itself was renamed): install v1.17.0 once with the installer or zip. Program files in an installed live update that are older than the running program are now ignored, so leftovers can never replace newer modules.
- **Node monitoring** (new `nk_nodes.py`, `nk_ui117.py`; Settings → Node Monitoring; off by default): Bitcoin Core / Knots RPC (sync %, height vs. headers / network, peers, mempool, size on disk; down / falling-behind / no-peers alerts with recoveries), other coins' nodes with the same RPC (eCash, CHTA, ...), LND (REST + macaroon) and Core Lightning (clnrest + rune): synced to chain and channels; Electrum servers (Fulcrum / Electrs): tip vs. your node or the network; host CPU, temperature, memory and low-disk alerts. Credentials stay in `userdata\nodes.json` (owner-only permissions) and never reach a browser; nodes can only be added or changed from the Miner Hearth computer. New webhook type "Node alerts". A Nodes panel on the dashboard.
- **Headless Linux edition:** `miner_dashboard.py --headless` (or `MINER_HEARTH_HEADLESS=1`; automatic on Linux without a display) serves only the web dashboard and runs until SIGTERM. `--host`, `MINER_HEARTH_PORT`, `MINER_HEARTH_HOME`, and `--trusted-networks` / `MINER_HEARTH_TRUSTED_NETWORKS` (browsers on those networks get full control, e.g. behind Umbrel's login proxy; everyone else keeps the LAN read-only / PIN rules). `MINER_HEARTH_RESTART_BY_EXIT=1` makes Quick restart exit with code 75 for a service manager or container to restart.
- **Docker:** `Dockerfile` (python:3.12-slim pinned by digest, non-root user 1000, data volume `/data`, health check), `.dockerignore`, `deploy/docker-compose.yml`, `deploy/miner-hearth.service` (systemd) and a GitHub Actions workflow that builds linux/amd64 + linux/arm64 and pushes `ghcr.io/<owner>/miner-hearth`.
- **Umbrel:** a community app store (`umbrel/store/`, app `minerhearth-miner-hearth`) using Umbrel's `app_proxy` and a persistent data folder; picks up Umbrel's Bitcoin node and Electrs when Umbrel provides them.
- **5tratumOS:** an Umbrel-format store for 5tratumOS Custom Stores, a GLOBAL-catalogue submission folder in 5tratStore format, and plain docker-compose instructions (`5tratumos/README.md`, with sources).

## v1.16.3 (2026-11-26)
- **Fix: a blank console window flashed every 2–3 seconds while Nonce Keeper was open** on PCs without Tailscale. The dashboard's 3-second status refresh asks for the PC's Tailscale address; when Windows didn't list one, Nonce Keeper ran `ipconfig` to look for it, and because NonceKeeper.exe has no console, Windows opened a new (empty) console window for `ipconfig` each time. `ipconfig` now runs hidden and at most once every 2 minutes (the answer is cached).
- **Every child process now starts hidden** through one helper (new `nk_proc.py`: `CREATE_NO_WINDOW` plus a hidden `STARTUPINFO` on Windows): the `ipconfig` fallback, the Windows notification (PowerShell), and Quick restart (detached, keeps its own window). A test fails if any module starts a process without it.
- The dashboard still opens exactly one window; alerts, sounds and notifications never create extra windows.

## v1.16.2 (2026-11-25)
- **Saved pools** (new `nk_pools.py`, `nk_ui1162.py`): a pool library in `userdata\saved_pools.json` (survives updates and restarts; ships empty). Entries: name, stratum address (`stratum+tcp://`, `stratum+ssl://`, or `host:port`, validated), username (`{worker}` = the machine's name when applied), password (default `x`, stored locally, never sent to the dashboard or LAN clients, shown masked), optional coin (auto-detected from the host). Add, edit (blank password keeps the saved one), delete, reorder; duplicates (same address + username) are refused. Up to 200 pools.
- **Save this pool** on each machine's pool info for the primary and fallback pool, and on each row of an Antminer / Braiins pool list; URL and username come from what the miner's adapter reports (the password isn't readable from miners, so it is saved as `x`; edit it if your pool needs one).
- **Pool editor picker**: choose a saved pool for the primary and the fallback (AxeOS / hexOS / NerdQAxe); fields are filled in, the saved password is used only while the address still matches the saved pool, and "Use this machine's name as the worker" swaps the worker part of the username. Manual entry works as before. Changes go through the same pool-change path, so the v1.15.5 pool-switch grace still opens.
- **Export / Import JSON** (Settings → Saved Pools); passwords are only exported on this PC and only when "include passwords" is ticked. LAN read-only mode blocks every change.

## v1.16.1 (2026-11-25)
- **Block alerts show the difficulty of the share that found the block**, no longer the machine's best / session-best difficulty. Sources, in this order: (a) the pool's block-list entry (HeliosPool `diff`); (b) the miner's last-share difficulty (AxeOS / hexOS / NerdQAxe `lastSubmittedDiff`) from the poll where the block trigger fired, only when that share is new and meets the network difficulty; (c) the block hash from the coin's explorer (the winning share hashes to the block hash, so its difficulty is the diff-1 target ÷ hash; SHA-256d coins). If none is available it says "unknown"; best difficulties are never used. CGMiner / Antminer / Braiins "Last Share Difficulty" is the pool's share target, not the share's own difficulty, so it is never used.
- Block Found and Block Confirmed show the same value for the same block (a value is fixed once shown; an "unknown" can be filled in by Block Confirmed from the block hash). The hourly summary lists each block's share difficulty.
- The pool block feed is read before the blockchain check, so a block the pool lists carries the pool's height and share difficulty in its first alert.
- Block candidates saved by v1.16.0 (whose stored value was a best difficulty) show "unknown" or the block-hash value instead.

## v1.16.0 (2026-11-25)
- **Live updates** (new `nk_update.py`, `nk_ui116.py`, `tools/make_update.py`), opt-in and off by default: apply an update package from a file or a URL you enter. Every file is checked against the package's SHA-256 manifest; optional Ed25519 signatures (pure-Python, checked against keys you trust), optional "require signature" and expected package SHA-256, app version limits, zip-safety checks (no path tricks, size/file limits, allowed paths only, Python files must compile, coin data validated). Coin data and adapter plugins hot-reload through `userdata\updates\`; dashboard CSS/JS reload in the page. **Quick restart** for program-file updates saves tuner/autotune state, pauses safely and resumes. **Roll back** to the previous set, **Remove all** to the shipped version, crash guard after two failed starts. Local-only management; no update server.
- **Simpler block alerts** on Discord, Telegram and ntfy: **Block Found #height** (Machine, Coin, Payout address from the pool username, Worker, Share difficulty, Network difficulty) and **Block Confirmed #height** with the same fields, sent only when the coin's own blockchain / explorer confirms. HeliosPool's "confirmed" list is a hint only and never called Confirmed. The "possible block" wording is gone. Difficulties are shown like the best share (2,345,678 → 2.35M; K/M/G/T/P). The block number is left off when unknown, never guessed; on HeliosPool the first alert waits up to 150 s for the pool's block height. Dedupe, hourly batching ("N more Blocks Found in the last hour") and the test button (new format) are kept.
- Adapter plugins (`plugins/*.py` in an update) are probed after the built-in specific adapters and before the generic one.

## v1.15.5 (2026-11-25)
- **Pool switches and restarts no longer raise fault alerts** (new `nk_grace.py`, on by default):
  - Detects a change of the *configured* pools for every family (AxeOS / NerdQAxe primary + fallback URL / port / user; CGMiner-style pool lists for Braiins OS+, Antminer, LuxOS, VNish, Avalon, Whatsminer and the rest), including changes made in the miner's own web page. Which pool is *active* is not part of this, so a real failover still raises the fallback-pool alert.
  - Nonce Keeper's own pool changes, fault-card restarts, scheduled maintenance restarts and restart-after-tuning-change open the same window before the command is sent.
  - Reboots are detected from uptime (also across Nonce Keeper restarts); a reboot within an hour of a pool change counts as part of it.
  - During the window (default 10 min, 1 to 60): no offline / hashrate-drop / no-shares / fallback-pool / pool-reject alerts. Start-up readings (sensor <= 0 °C, pool not connected, 0 or low hashrate, dead / missing chips or chains while initialising, fallback stratum, Wi-Fi not connected, the Braiins "starting" states) are shown as information instead of faults, so they do not alert, do not reach webhooks and do not hold tuning. These start-up readings are also ignored for the first 3 min after *any* reboot (configurable).
  - The window ends early after two healthy polls: online, hashing at least half the expected rate, not on the fallback pool, and a share accepted since the restart. Then the hashrate-drop and no-share baselines restart from the new pool.
  - If it has not recovered when the window ends, one alert of the usual kind says so with context, e.g. *"did not recover after the pool switch: still offline (timed out)"*. Your existing per-kind alert and webhook switches apply.
  - Overheat, VR temperature, power and hardware faults that are not start-up readings always alert, even during the window or a manual pause.
  - Card: blue info note ("Pool switch detected, restarting; restart alerts paused up to N min"), and **Pause alerts / Resume alerts** per machine for planned work (up to 12 h; survives restarts).
  - Event log: `pool_change_detected` (what changed, never the pool user), `maintenance_grace_start` / `_end` (recovered / expired), `maintenance_reboot_seen`, `maintenance_pause_start` / `_end`, and `alert_suppressed` for every alert or fault that was held back.
  - Settings → Pool Switches & Restarts: on/off, window length, start-up settle on/off and seconds.
- **Fix: block-found notifications never reached Discord / Telegram / ntfy** (error alerts did). Causes and fixes:
  - **Only a rising best share counted as a block.** After a machine's session or all-time best share is above network difficulty (after its first block, or on a long Braiins session), the best share never rises again, so later blocks were never seen. Nonce Keeper now also reads the firmware's own found-block counter (AxeOS `blockFound`, NerdQAxe `foundBlocks`, Braiins / CGMiner `Found Blocks`) as a trigger.
  - **A manual coin setting that does not match the pool hid every block.** Example: a machine set to BTC but mining on an `xec.` pool. Its shares were compared with Bitcoin's difficulty, which is 20,000× higher. Nonce Keeper now also watches the chain named by the pool host (and the miner's own job difficulty), and logs `coin_override_mismatch`.
  - **Nothing was sent until the explorer confirmed the block.** If confirmation failed for any reason, there was no notification at all. A **"Possible XEC block found by …"** message now goes to every webhook as soon as the share or counter is seen, followed by one **BLOCK FOUND** message (with an explorer link) once the coinbase is confirmed.
  - **Blocks found while Nonce Keeper was closed or the PC slept** were searched for only from the current chain tip forward, so they were rejected silently. The search now goes back over the whole gap.
  - **A manual payout address replaced the pool-username address.** Solo pools pay the pool-username address, so the block was rejected. Both are now checked.
  - Dedupe: one *possible* and one *confirmed* message per block, kept across restarts.
  - Every webhook delivery is written to the event log (`webhook_result`: service, status code, error, attempts; URLs and tokens are never logged).
  - A 429 rate limit (or a network or 5xx error) gets one retry.
  - Block messages are never paused by the pool-switch / maintenance grace.
  - New **Send test block notification** button next to *Send test* under Webhooks.
- **New: CheetahCoin (CHTA) and other low-difficulty coins**
  - CHTA is detected from the pool host (`chta.` / `cheetah`) or a `C…` address (Base58, version 0x1C); network difficulty and tip come from the CHTA Iquidus explorer (`chtaexplorer.mooo.com:3002`, plain HTTP). CHTA's difficulty changes wildly from block to block, so the miner's own job difficulty is used for the share check, and chain matching ignores difficulty for CHTA.
  - More block triggers: the AxeOS / hexOS **showNewBlock** banner flag (its `blockFound` is only 0/1 per boot), and a new last-submitted share at or above the job's network difficulty.
  - On fast chains every new winning share or counter step is its own block (no 30-min dedupe there). The same block is never counted twice: explorer confirmations can't claim a block another candidate already has, and a miner trigger plus a pool report of the same block merge into one.
  - **Pool block feed (HeliosPool, any of its coins):** for machines on `*.heliospool.com`, Nonce Keeper reads the pool's public block lists (pending, the last 128 KB of confirmed, orphaned) every 90 s and matches the machine's own pool address and worker locally (nothing is sent to the pool). Pool *pending* gives "Possible CHTA block found by …", pool *confirmed* gives **BLOCK FOUND** with an explorer link, *orphaned* gives a banner note. Blocks older than 2 h on first start are remembered silently. Settings → Block → "Ask the pool which blocks my machines found".
  - **Hourly limit:** at most N blocks per machine and coin are announced one by one per hour (default 6, Settings → Block). Further blocks are summed up in one "N more CHTA blocks found by … in the last hour" message.
  - **Coins Nonce Keeper doesn't know:** when the found-block counter goes up (or a share meets the job's own difficulty) on an unrecognised coin, a **"Block found (unconfirmed, coin unknown) by …"** message goes out, naming the pool host. It is no longer checked against the Bitcoin explorer unless the share was Bitcoin-sized. Settings → Block → can be turned off.
  - Coins with no reachable explorer still get the "possible" message, marked *unverified*.
- **Fix: AxeOS faults stopped updating** when the miner reported ASIC error counts (an internal error in the fault check). The last fault list then stayed on the card, and the tuner stayed in "fault hold". A fault seen once at boot could stay frozen for hours, such as a -1 °C sensor reading or a fan reading at start-up.
- **Fix: no frequency step-down for normal VR warm-up after a reboot.** The VR rapid-rise guard is skipped in the first 5 min of uptime while the VR is still 5 °C or more below its target. The target / max / emergency limits still apply.

## v1.15.4 (2026-11-25)
- **Full event & telemetry log** (new `nk_eventlog.py`, on by default because it stays on this PC and is redacted before it is written):
  - Daily JSON Lines files in `userdata\logs\` (`nk-events-YYYY-MM-DD.jsonl`; earlier days compressed to `.jsonl.gz`). Each line has a local ISO timestamp (`ts`), epoch time (`t`), `type`, `level` and `device`.
  - **Survives restarts and alert clearing.** Dismissing a banner or using Clear/Reset never deletes anything; the dismiss / clear action is logged too (`user_alert_dismissed`, `user_clear_fault`).
  - **Connection diagnostics:** `comm_lost` (exact error text, e.g. `CGMiner … summary failed: timed out`, exception class, API latency), `comm_still_failing` (every 20 failed polls or when the error changes), `comm_restored` (failure count, outage length, and whether the miner **kept running** or **rebooted** during the outage, from its uptime), `multi_device_comm_loss` when several machines drop within 90 s (points at a shared switch / cable / router), `poll_slow`.
  - **Miner reboots:** `device_rebooted` when uptime goes backwards, also across Nonce Keeper restarts.
  - Alerts (`alert`, `alert_raised`, `alert_recovered` for offline, hashrate drop, fallback pool, no shares, pool rejects, chip wear, hardware faults), `fault_appeared` / `fault_cleared` with the firmware's text, `tuning` (every frequency / voltage / power-target / fan / restart / reset change with reason and source), `setting_observed_change` (changes made outside Nonce Keeper), `pool_switch`, `pool_failover` / `pool_failback`, `pool_status_change`, `session_best_reset`, `tou_window_enter` / `_exit`, `quiet_window_enter` / `_exit`, `firmware_check`, `settings_changed` (diff, secrets removed), `app_start` / `app_stop` / `unclean_shutdown_detected`, `heartbeat` and `nk_gap_detected` (PC sleep / freeze), `uncaught_exception` and every INFO+ app log line (`log`, repeats de-duplicated for 10 min, tracebacks included).
  - **Snapshots** per machine every 5 min (configurable): hashrate (now / 1m / 5m / 15m / 1h / 24h), power and power limit, chip / board / VR / ambient temps, fans, frequency and voltage, accepted / rejected / stale shares, HW errors, best and session best, active pool and every pool's status, uptime, API polls / failures / latency, Wi-Fi RSSI (AxeOS), CGMiner counters such as Get Failures / Remote Failures (Braiins OS+), tuner state, active faults and alerts. All raw API fields hourly (configurable, 0 = off).
  - **Privacy:** same redaction as the diagnostics export (pool users / wallets, Wi-Fi names, MAC addresses, tokens, passwords, PINs, e-mail; IP addresses masked to `a.b.c.x`) plus Windows account names in paths and any value seen under a personal key, scrubbed again on export. Optional *Replace machine names with Machine 1, 2, …* on export.
  - **Size management:** daily rotation, kept 14 days and at most 200 MB (oldest first); thread-safe; a logging failure never affects mining or tuning.
  - **Settings → Full Event Log:** on/off, snapshot interval, raw-field interval, days kept, size cap, and **Export full log** (one zip with `nk-events.jsonl`, `manifest.json`, `diagnostics.json`, `log_status.json`).
- Windows installer `NonceKeeper-Setup-v1.15.4.exe` (per-user, no admin) alongside the portable zip; see `INSTALL.txt`.

## v1.15.3 (2026-11-24)
- **Antminer / Braiins OS+ session best matches active pool (`POOLS[i]["Best Share"]`)**:
  - Uses the active enabled pool's (`Stratum Active: true`) `POOLS` `Best Share` as the primary `session_best` value instead of miner-wide `SUMMARY["Best Share"]` (which counts from BOSminer boot), so Nonce Keeper matches Braiins' per-pool counter and HashBoard while keeping `SUMMARY["Best Share"]` for `Best` / all-time tracking.
  - Preserves failback protection in `SessionBestTracker` by tracking pool keys seen during the current miner boot (`seen_pools`): switching to a brand-new pool key starts at baseline `0` so any existing active-pool `Best Share` shows immediately, while failing back to a pool already seen in the same boot uses the saved pre-failover baseline.
  - Ignores disabled CGMiner pools (`Status: "Disabled"` or `Enabled: false`) when selecting the active pool and reading `Best Share`.

## v1.15.2 (2026-11-24)
- **TOU `All Machines` filter & live match note**:
  - Normalized common `"all"` filter tokens (empty, `all`, `all machines`, `all devices`, `*`, case-insensitive) across Time-of-Use windows, Quiet Hours, and Scheduled Restarts, and shared one filter helper across Braiins and AxeOS paths.
  - Replaced the literal `"All Machines"` default input value with placeholder text and added a live `Applies to: N machines (...)` readout on each TOU window card.
- **Session best difficulty resets on pool switches**:
  - Antminer (Braiins OS+ / CGMiner) and AxeOS devices now reset **session best** share tracking whenever the active pool changes (URL, user/worker, or active pool index, including failover and failback), instead of continuing to show the miner's power-on `Best Share`.
  - Post-switch session best state (`session_best.json`) is persisted across Nonce Keeper restarts so restarting the app does not revert to the miner's pre-switch power-on `Best Share`; all-time best remains preserved across pool switches and reboots.
- **Braiins OS+ diagnostics & tuning polish**:
  - `write_enabled`, `last_action`, `last_reason`, `voltage_reason`, and `firmware_note` now accurately reflect active Braiins power-target management instead of `monitor-only` wording.
  - Fixed per-chain `PowerLimitWatt` parsing from Braiins `tunerstatus`.
  - Capped `bos_cool_polls` at `bos_cool_polls_required` during cooldown so poll streaks do not inflate while waiting for cooldown expiry.

## v1.15 update (2026-11-24)
- **Bitaxe Gamma / AxeOS Time-of-Use (TOU) enforcement fixes:**
  - Enforced AxeOS TOU frequency caps (`axe_max_freq_mhz`) even when global or per-machine autotune is **OFF** (the v1.15 default), logging actions with source `schedule`, respecting dry-run and safety bounds, and safely restoring the pre-peak frequency when the window ends (while leaving post-window ramp-up to the autotuner when autotune is ON).
  - Hardened `apply_schedule_cap()` with autotune **ON** so an active TOU frequency cap always enforces `<= cap` on the next poll (bypassing cooldown) regardless of whether `decide()` returned `voltage_up`, `voltage_down`, `hold`, `step_up`, `step_down`, `fault_hold` (powered), or `emergency_down` (clamping emergency step-down to `<= cap`), and even if `cfg.max_freq` already equaled the cap while the miner was running higher.
  - Added fallback matching against the miner's AxeOS `hostname` and IP in TOU device filters, numeric coercion for string window cap values, and a clear UI warning if an enabled TOU window leaves the Axe frequency cap blank.
- **Removed TOU temperature-cap field:**
  - Removed the per-window TOU `ASIC target` (`axe_asic_target_c`) field from the UI, settings, and tuner logic; normal global or per-machine temperature targets and emergency limits always continue to apply during TOU windows. Existing saved settings migrate cleanly (dropping the obsolete key).

## v1.15 (2026-11-24)
- **Time-of-Use (TOU) Schedule fix & live dashboard status:**
  - Saving TOU schedules now shows an inline `"Saved."` confirmation inside the TOU Settings box (`#nkScheduleNote`) plus a floating toast notification, and syncs unblurred DOM inputs (`HH:MM` and `12h AM/PM`) cleanly before posting.
  - Active TOU windows apply **immediately on save**: saving TOU or Quiet settings wakes the tuner loop right away, AxeOS frequency caps bypass step cooldown (`180s`) and jump straight to the capped MHz on the next poll, Braiins OS+ watt caps bypass `bos_cooldown_sec` when above target, and device-name filters match case-insensitively.
  - Dashboard header banner (`#nkTouBar`) and machine card badges now display live TOU state (`TOU: <window> · cap X MHz until HH:MM`, or `TOU: off-peak` with next scheduled window).
- **Autotune OFF by default & persistent state:**
  - Both global autotune (`Autotune: OFF`) and every newly added machine (LAN scan, manual add, Tier-2 custom add) default to **OFF** on a fresh install.
  - Global and per-machine autotune on/off states persist across closing and reopening Nonce Keeper (`userdata\devices.json` + `autotune-state.json`). Existing users upgrading keep their previously saved state.
- **Tailscale remote access:**
  - Added a **Remote & Tailscale Access** guide and an optional **Tailscale only (`100.x` tailnet IP)** bind mode alongside `0.0.0.0` in Settings → Phone / LAN / Tailscale Access (`tailscale serve` proxying to localhost remains the recommended default; a PIN is strongly recommended).
- **Header & UI polish:**
  - Renamed header label to **Donate BTC**, removed legacy `"formerly miner-autotune"` / `"formerly Miner Autotune"` subtitles from the UI and README heading, and cleaned up responsive card/settings alignment, wrapping badges, and header button spacing.

## v1.14 (2026-11-24)
- **Manual removal of machines:** Every machine card now has a **Remove** button (with a confirmation dialog) so disconnected, offline, or retired miners can be removed directly from the dashboard. Removing a machine deletes it from `config.json` / `userdata\devices.json`, cleans its saved overrides, state, history, fault buffers/records, alerts, and block-odds caches, and safely skips any in-flight poll without crashing or resurrecting stale cards.
- **Full paste support & webhook URL UX (`nk_ui114.py`, `nk_ui19.py`, `nk_extras.py`):**
  - `Ctrl+V`, `Shift+Insert`, and a right-click context menu (**Cut**, **Copy**, **Paste**, **Select All**) now work across every text and URL input in the dashboard (including Windows `pywebview`), backed by a localhost-only clipboard bridge (`GET /api/clipboard` + `window.pywebview.api.read_clipboard`).
  - Discord and ntfy webhook URL fields now render as unmasked plain text inputs so the full URL is visible locally.
  - Pasted URLs automatically trim surrounding whitespace and newlines; Discord webhook URLs validate `https://discord.com/api/webhooks/` or `https://discordapp.com/api/webhooks/` with a clear error message; and **Test** webhook alerts now report the exact HTTP status and Discord JSON error body (e.g. `401 Invalid Webhook Token`, `404 Unknown Webhook`) in the UI.
- **Tier 2 & Generic compatibility (`nk_adapters/`):**
  - **MicroBT Whatsminer (`nk_adapters/whatsminer.py`):** `btminer` v2 (`:4028`) and v3 (`:4433`) monitoring, plus opt-in SHA-256 salted v3 write commands (`power_mode`, `power_pct`, `suspend`/`resume`, `reboot`).
  - **Goldshell (`nk_adapters/goldshell.py`):** HTTP `:80 /user/login` JWT Bearer auth + `/mcb/status`, `/mcb/pools`, `/mcb/setting` monitoring across Scrypt/kHeavyHash/BLAKE3, plus opt-in workmode & restart.
  - **Elphapex (`nk_adapters/elphapex.py`):** HTTP Basic Auth `/cgi-bin/stats.cgi`, `/cgi-bin/pools.cgi`, `/cgi-bin/luci/getworkmode.cgi` monitoring (`DG-Home1`/`DG1`), plus opt-in workmode & reboot.
  - **IceRiver (`nk_adapters/iceriver.py`):** Stock HTTP `:80 POST /user/userpanel` (`post=4`) and IceRiver-OC (`:4028` + HTTPS `:443 /api/overview` Bearer) monitoring (`KS0`–`KS5L`, `AL0`), plus opt-in OC settings & reboot.
  - **Bitdeer Sealminer (`nk_adapters/sealminer.py`):** Fixed non-closing BDMiner `:4028` TCP reads (`json.JSONDecoder().raw_decode` incremental parsing without waiting for EOF/`\x00` timeout) for `A2`/`A3`/`A4` read-only monitoring.
  - **Generic fallbacks (`nk_adapters/generic.py`):** Read-only `generic-cgminer` (`:4028`), `generic-prometheus` (`/metrics` with custom metric-name mapping), and `generic-http-json` (custom URL + dotted-key mapping), plus manual **Add Tier-2 / Generic Miner** form and Tier-2 detection/redaction in Compatibility Capture.
  - *Note on Tier 2 verification:* All Tier 2 and generic adapters were tested against mock servers built from documented vendor/community API specifications; they have **not** been tested against physical Tier 2 hardware. All Tier 2 families default to **monitor-only** until **Allow write controls** is explicitly ticked per device.
- **Bitaxe Gamma 601 error-rate & voltage-floor fix (v1.14 update):**
  - Prevents rolling-window dilution from lowering voltage during an error spike: `decide()` now refuses `voltage_down` whenever the latest `errorPercentage` is `>= error_low_pct` (`0.5%`), resets the low-error streak, and triggers `voltage_up` (or `step_down` at the `1250 mV` cap) immediately on `max(rolling, latest) > error_high_pct` (`1.0%`), including `+20 mV` / `60 s` severe recovery at the `850 MHz` cap.
  - Adds a per-frequency learned stability floor (`bad_voltage_by_freq`, persisted in `userdata\tuner_safety.json` across restarts and cleared on per-device override reset) so once a voltage produces out-of-tolerance hardware errors at a given frequency, autotune never re-descends back into that unstable voltage.
  - Restricts `voltage_down` to verified hardware `errorPercentage` readings after warmup (`uptimeSeconds >= 90` when reported, `hashrate > 0`) with a full `error_window_polls` window, never on `sharesRejected` / `hashrateGap` fallbacks or missing (`None`) readings (which no longer return stale cached averages).
  - Dashboard cards now display the active error metric source (`errorPercentage` or fallback) under Error Rate and any active `learned floor <mV> mV` in the Voltage reason bar.

## v1.13 (2026-11-23)
- **Pluggable Tier-1 adapter layer (`nk_adapters/`):** Canonical capability flags (`AdapterCapabilities`) and unified hashrate scaling (`H/s`..`EH/s` and `Sol/s`..`GSol/s`) across all Tier-1 families while keeping existing AxeOS, NerdQAxe+/NerdOCTAxe, Stock Bitmain, and Braiins OS+ behavior regression-free.
- **Canaan Avalon (`nk_adapters/avalon.py`):** Monitors `Nano 3`/`3S`, `Avalon Q`, `Mini 3`, and `Avalon Home` over CGMiner `:4028` (`summary`/`stats`/`litestats` + `MM ID0[...]` key-value parser). Optional opt-in `ascset` controls (`workmode` Eco/Standard/Super, `soft_off`/`soft_on`, `reboot`) are **off by default** per device.
- **VNish & LuxOS (`nk_adapters/vnish.py`, `nk_adapters/luxos.py`):** VNish `:80 /api/v1/*` + `:4028` monitoring with opt-in `POST /api/v1/unlock` throttle (`20–100%` in 5% steps), preset, pause/resume/reboot; LuxOS `:4028`/`:8080` monitoring with opt-in `logon` -> `profileset` -> guaranteed `logoff` in `finally`. Both monitor-only by default.
- **Bitmain Stock Modern & Legacy (`nk_adapters/bitmain.py`):** Monitors `S21`, `T21`, `S19*`, `L7`, `L9`, `KS3`/`KS5`, `Z15`, and `E9` with automatic algorithm/unit inference (`sha256d`, `scrypt`, `kheavyhash`, `equihash` `Sol/s`, `etchash`) and **user-supplied HTTP Digest credentials only** (never auto-tries default passwords).
- **Home Miners:** Added **FutureBit Apollo** (`BTC`/`II`) `:4028` monitoring, **Bitaxe fork** ASIC whitelist (`BM1362`–`BM1398` for `hexOS`, `LV06`–`LV08`, `Bitaxe Touch`, `QAxe`), and **Braiins Mini Miner (`BMM 100/101`)** support with dynamic `GetConstraints` power floors (`>= 1 W`) and `:8081/metrics` Prometheus fallback.
- **Multi-algorithm coins, odds & explorers (`nk_coins.py`, `nk_math.py`):** Added `LTC+DOGE` (merged AuxPoW), `KAS`, `ALPH`, `CKB`, `ETC` (without `2^32`), `ZEC` (`Sol/s`), `DASH`, and `HNS`, with graceful `"unknown"` fallback.
- **Dual-side chart Y-axis range labels (`nk_ui113.py`):** Low/high range labels now render on **both left and right sides** of every chart (24h card sparklines and history panel charts), computed dynamically from visible data (updating on time-range, zoom sliders, and series toggles), with dual-unit left/right labels when Hashrate + Power (W) share a chart.
- **Compatibility capture (`nk_compat.py`):** One-click **Compatibility capture** button on every device card and in the Network Scan bar for any arbitrary IP/unknown miner. Collects read-only API probes into a `.zip` in `userdata/compat-captures/`, automatically redacts passwords, tokens, cookies, auth headers, all wallet address formats, pool usernames/workers, SSIDs, MAC addresses, serial numbers, public IPs, emails, and `.local` hostnames, runs a post-save scan over every zip entry, and displays a redaction summary modal with counts by type before download.

- **Bitaxe Gamma 601 voltage-tuning fix (v1.13 update):** Recognizes single-ASIC `boardVersion` `600`–`609` Bitaxe Gamma boards even with custom hostnames/missing `deviceModel` (instead of misclassifying as `axeos-generic` with voltage control disabled), auto-promotes previously saved misclassified Gamma 601s on the first poll, adds an **Auto voltage control** toggle in per-machine **Overrides** (`gamma` / `axeos-generic` only; NerdOCTAxe remains locked frequency-only), falls back to `coreVoltageActual` if `coreVoltage` is absent, and accelerates high-error (`>= 4%`) voltage recovery at the frequency cap (`+20 mV` step, `60s` settle cooldown, strictly clamped to the `1250 mV` hard cap).

## v1.12 (2026-11-23)
- **Pool-username payout address extraction:** When you don't set a manual payout address for a coin, Nonce Keeper extracts valid payout addresses (`bc1`/`1`/`3`, `ecash:`/`bitcoincash:` CashAddr, raw `[qp]...` CashAddr, legacy BCH/BSV) from each machine's stratum `pool_user` (stripping `.worker`), ignoring non-address pool account usernames with a note in Settings → Coins. Manual payout addresses still override, and diagnostics keep addresses redacted.
- **False fan-stall fix for Bitaxe Gamma 601s without a tachometer:** Suppresses `axeos:fan_stalled` when `fanrpm` has always been `0` since boot / model has no tach sensor, showing `"speed % only (no RPM sensor)"` on cards and in Details. If a machine previously reported nonzero RPM and then drops to `0`, `axeos:fan_stalled` still fires.
- **OCTAxe rail-off root-cause detection (`axeos:chip_power_rail_off`):** Detects when `coreVoltageActual == 0` (with `coreVoltage > 0`) or `power <= 1.0 W` and `currentA <= 0.1 A` while input voltage is present and mining isn't paused — even when firmware v1.0.37.1 clears `shutdown=false` and `boardError=0` after a watchdog reboot. Treats all-zero `asicTemps` + `0 W` as supporting evidence and attaches Nonce Keeper's last remembered VR overheat (`userdata/fault_context.json`) as the likely cause.
- **Automatic 12-hour pre-fault high-resolution captures:** Keeps a bounded rolling buffer (`userdata/fault_buffers/<device>.json.gz`, persisted across restarts) of every poll (~15 s, full telemetry + `raw_fields`). Whenever any fault appears, Nonce Keeper automatically saves the preceding 12 hours (configurable 1–72 h via `faults.record_hours`) to `userdata/fault_records/<device>_<timestamp>.json.gz`, deduping/extending if a fault re-fires within the window. Records stay until you delete them and can be viewed in-app, exported (redacted), or deleted from **Details → Diagnostics**.
- **In-app Diagnostics viewer:** Clicking **Diagnostics** on any fault box opens a readable **Details → Diagnostics** panel showing Safety/Guard state, Active Faults with component attribution & timestamped causes, Pre-Fault Snapshot vs Current Readings, Fault History, Tuning Log, and an optional **Download redacted JSON** button.
- **Timestamped cause + component attribution + pre-fault snapshot:** Every fault shows `cause_iso`, `cause_summary`, exact component (`vrTemp` vs `vrTempInt`, `asicTemps` slot(s), `hashrateMonitor` chip errors, Antminer `chain_acsN` 1-based `x`/`-` chip positions, `DEVS[id]`, `TEMPS`), and matching firmware log line when available. Pre-fault healthy snapshots (`userdata/fault_snapshots.json`) are saved automatically before faults or `0 GH/s`.
- **Autotuner safety hardening:**
  - **`fault_hold`:** Holds autotune (no step-up) while `0 GH/s`, `0 W` / `coreVoltageActual == 0`, `shutdown`/`boardError`/`overheat_mode`/`power_fault`/`miningPaused`, or any active `problem` fault.
  - **NerdOCTAxe 800 MHz default cap + `overclock_opt_in`:** Caps Nerd/OCTAxe `max_freq` at firmware normal max (**800 MHz**) unless you explicitly tick per-device **Allow >800 MHz overclock (up to 850 MHz)** (with VR thermal warning).
  - **Post-emergency lockout & rollback:** Persisted in `userdata/tuner_safety.json` — emergency thermal drops roll back to `last_stable_freq` and lock upward steps for 3 hours by default (`tuner.emergency_lockout_min` = `180`, configurable in Settings).
  - **Electrical, rate-of-rise & sensor plausibility guards:** VR rate-of-rise guard (`>= +4 °C` in `<= 65 s` above `52 °C`), power/current `>= 85 %` hold-up / `>= 95 %` step-down, input voltage sag (`< 11.6 V` / `< 11.3 V` on 12 V boards; `< 4.85 V` / `< 4.65 V` on 5 V Bitaxe), `30 s` settle on thermal `step_down` (bypasses `180 s` upward cooldown), and `tuner:sensor_suspect` guard (`> 25 °C` single-poll jump or `VR > 105 °C` while `ASIC < 45 °C`).
- **Migration:** Device schema `3` (`userdata/devices.json.v2.bak` created once) caps existing Nerd/OCTAxe saved `max_freq > 800` to `800 MHz` unless `overclock_opt_in` is set; settings schema `4` (`userdata/nonce_keeper.json.v3.bak`) adds `tuner.emergency_lockout_min = 180`.
- **Limits:** Pool-username payout extraction only works when the stratum username is an actual address (not an account name); raw CashAddr requires valid checksum. Gamma no-tach heuristic assumes a fan with no tach never reports nonzero RPM; if a fan actually stalls before ever being seen spinning on first boot, a sensor-less Gamma cannot distinguish 0 RPM from a missing tach. Pre-fault snapshots require at least one healthy poll before the fault.

## v1.11 (2026-11-23)
- **Full firmware-alert mirroring across AxeOS, NerdQAxe+/NerdOCTAxe, Stock Bitmain Antminer, and Braiins OS+:**
  - **AxeOS (ESP-Miner):** added detection for UI banners and inline alerts — high ASIC temp (`>= 70 °C`), high VR temp (`>= 105 °C` / warn `>= 94 °C`), stalled fan (`0 RPM` while `fanspeed >= 20 %`), temperature sensor error (`<= 0 °C` while active), input voltage sag even when `nominalVoltage` is absent, `poolConnectionInfo = "Not Connected"`, `isUsingFallbackStratum` + `primaryPoolError`, `poolDifficulty < asicDifficulty`, `coinbasePayoutStatus = "not_found"`, `frequency` below `min(frequencyOptions)`, disconnected/weak Wi-Fi (`wifiStatus` / `wifiRSSI <= -85`), 0 GH/s online, `< 50 %` of `expectedHashrate`, dead ASICs in `hashrateMonitor`, and `errorPercentage >= 5 %`.
  - **NerdQAxe+ / NerdOCTAxe:** immediate first-poll `/api/v2/dashboard` probing (even if added as `gamma` or `axeos-generic` whenever `deviceModel`/`version` matches NerdQAxe), preserving `0 RPM` entries in `thermal.fans`, stalled fan (`0 RPM` at `>= 35 %` speed) & low-duty fan hint, red Stratum tile flags (`connected = false`, `verifyBlocked`, `poolDiffErr`), input voltage outside `[minVoltage, maxVoltage]`, high `currentA` / `power`, VR & ASIC temp limits, and single dead `asicTemps` sensor (while keeping v1.0.37.1 all-zero `asicTemps` clean).
  - **Stock Bitmain Antminer (CGMiner + web UI):** fixed `antminer_fault_fields` handling of `miner_count` / `chain_num` / AML `chain[]` arrays and baseline chain-count drops across polls; added slow-fan detection (`< 35 %` of sibling median RPM), 0 GH/s online after boot warmup, `< 75 %` of nominal `rate_ideal`, high chip (`>= 85 °C`) / PCB (`>= 75 °C`) temp, temp sensor errors (`0` / negative / `>= 125 °C`), high `Device Hardware%` (`>= 2 %`), `DEVS[].Status` Dead/Sick, all `POOLS[]` Dead, CGMiner `STATUS = E/W/F` error messages, plus background probing of Bitmain `/cgi-bin/warning.cgi`, `/cgi-bin/summary.cgi` (`status[]`), and port `6060` `/warning` (when reachable / web password saved).
  - **Braiins OS+:** fixed `braiins_api._status_text` unwrapping nested protobuf-JSON `detailed_status` (`stopped:thermal_pause`, `dead_pools`, `missing_license`, `hardware_error`, `tuner_error`, `unsupported_hardware`, `application_unavailable`, `dps_cooldown`, `user_pause`, `starting:*`), added gRPC `MinerService/GetErrors` + `GetMinerDetails` fallback when REST is unavailable, and wired CGMiner-only (no `bos_password` needed) detection of `FANS[]` lost/slow, `TUNERSTATUS` Error/Disabled/Restricted, `DEVS` Dead/Sick, `TEMPS` sensor/overheat, and `POOLS` Dead.
  - **Repeated reboot loop:** detects `>= 3` unexpected uptime drops within 2 hours (`reset:loop`).
- **Tests:** added full fault-simulation matrix across all 4 firmware families (`V111FaultSimulationTests`).

## v1.10 (2026-11-23)
- **Fault flags + per-card error badge.** AxeOS (`overheat_mode`, `power_fault`, `hardware_fault`, `miningPaused`, `resetReason`; low input voltage when the firmware reports a nominal voltage), NerdQAxe+ (`boardError` 1–6, `shutdown`, `lastResetReason`, read from `/api/v2/dashboard` + `/api/v2/system` every 2 min), stock Antminer over CGMiner (`chain_acnN` = 0 chips, `chain_acsN` with `x`/`-` chips, fan at 0 RPM = fan lost), Braiins OS+ (error codes U1…H2 and paused / thermal-pause status via the saved login). Reset reasons (brownout, watchdog, panic) are shown as info for 6 h after a reboot.
- **Explainer catalog** (`nk_faults.py`, `nk_fault_codes.py`): 74 entries incl. all 37 Braiins OS error codes, each with meaning, likely cause, first checks and a guide link (bitaxe.de, OSMU wiki, D-Central, Braiins Academy, Bitmain support, GitHub). Only documented codes are mapped; everything else is shown verbatim as "Unmapped: …".
- **Fault history** timeline (dashboard section + Details → Faults): appeared / cleared (with duration) / user reset / auto-restart, in `userdata\fault_history.json` (last 2000). In-app alert when a fault appears (cooldown per fault); optional **Hardware fault** webhook type, off by default.
- **Manual Clear / Reset** per fault: AxeOS `PATCH /api/system {"overheat_mode":0}` or `POST /api/system/resume`, restart for a power/hardware fault; NerdQAxe+ restart (OTP-protected miners ask for the code); Braiins OS+ Resume after a pause, otherwise Restart — **never factory reset**; stock Bitmain `GET /cgi-bin/reboot.cgi` with HTTP Digest **only** when you saved the miner's web password. Always asks for confirmation; disabled while offline, while hot (clear/resume and overheat restarts wait until chip < 45 °C and VR < 65 °C; other actions are blocked at your max temps), at most one per 10 min and 4 per day per machine (configurable); dry-run only logs; every action is written to the fault history and the tuning timeline. **No auto-clear.**
- **Capture log**: manual snapshot of AxeOS `/api/system/logs`, Braiins OS+ `/api/v1/miner/log/errors` and stock Bitmain `/cgi-bin/log.cgi` (saved login), kept in `userdata\log_snapshots\` (256 KB cap) and scanned for known lines (ASIC not found, chip-ID mismatch, fan lost, find 0 asic, PIC/EEPROM errors, PSU errors, temperature protection…).
- **Diagnostics export**: one JSON per machine (or all) with settings, readings, faults, history and the tuning log, with pool users/wallets, payout addresses, Wi-Fi names, MAC addresses, tokens, passwords and host names removed and IP addresses masked (`192.168.1.x`).
- **Details button** on every card: Components tab (all temps, voltages/currents/power, every fan, chains/chips, frequency, firmware, uptime, reset reason, Wi-Fi RSSI) and an **All fields** tab listing everything else the API returns under its API name (grouped, with a filter; personal fields left out). Read-only; °C/°F and themes respected.
- **Migration:** settings schema 3 with a one-time `nonce_keeper.json.v2.bak`. 15 new tests (127 total) using mock fault scenarios (`python mock_server.py --faults` starts the mocks with example faults).
- **Limits:** Braiins OS+ errors/status use its REST API (`/api/v1/miner/errors`, `/details`) and need the saved login; the detailed status is best-effort and depends on the Braiins version. NerdQAxe+ firmware has no log endpoint, so *Capture log* is not offered for it. AxeOS `/api/system/logs` exists only on firmware that offers it. Stock Bitmain reboot/log need your web login (stock firmware cannot clear a fault any other way). Codes outside the catalog are shown as "Unmapped". The badge shows what the firmware reports; a hardware problem that the firmware does not flag cannot be detected. Fault Clear/Reset is never automatic.

## v1.9 (2026-11-22)
- **Per-coin block odds & confirmation:** each machine's SHA-256 coin (BTC, BCH, BSV, XEC, DGB-SHA256, Fractal Bitcoin) is detected from the miner's stratum job (block height / network difficulty vs. each chain's live tip), the payout-address format and pool host hints; "unknown" when unsure, with a per-machine override. A **Block odds per coin** panel uses each coin's own difficulty. Block confirmation checks that coin's explorer (mempool.space/blockstream for BTC, Haskoin for BCH, WhatsOnChain for BSV, Chronik for XEC, digiexplorer for DGB, mempool.fractalbitcoin.io for FB) against payout addresses set per coin; addresses are compared as output scripts (legacy, bech32/bech32m and cashaddr). Other chains are only queried when a machine may be mining them. Unknown-coin machines keep v1.8 behaviour (BTC).
- **Session best share** for Antminer / Braiins OS+, next to the all-time best, persisted in `userdata\session_best.json`.
- **Pool health:** rejected/stale shares, reject rate, ping and ping loss per machine; new **Pool rejecting shares** alert (default 5% over 30 min, at least 10 shares). **Pool comparison** panel: per-pool accepted/rejected, latency (TCP connect from this PC every 2 min) and uptime, 24 h and 7 days (`userdata\pool_stats.json`).
- **Ambient / intake temperature** where miners report it.
- **Chip health:** best stable frequency/voltage per day (`userdata\chip_health.json`) and an optional **chip wear** notice when the same frequency needs ≥ 20 mV more than its early baseline (≥ 14 days apart; both configurable).
- **Quiet mode:** scheduled fan cap windows for AxeOS machines with autotune on; the window can also cap frequency. Emergency temperatures release the fan to automatic at once and suspend quiet mode for 15 min; turning autotune off or closing the app also restores automatic fan. Changes go to the tuning log (source *quiet* / *emergency*).
- **Maintenance restarts:** weekly restart (day + time) and hung-miner restart (hashrate 0 while the API answers for N min, default 15). Max per 24 h (default 2), minimum gap (default 60 min), 15-min grace after a restart, never when offline; dry-run only logs. AxeOS via its restart API, Antminer via Braiins OS+ only. Off by default (`userdata\restarts.json`).
- **Fleet comparison** table (sortable) and a dashed **24 h average** line + label on the fleet hashrate chart. No daily recap.
- **Webhooks:** Discord, Telegram, ntfy; per-alert-type toggles, **Send test**, off by default. Secrets are hidden from LAN clients and excluded from backups unless "Include passwords" is ticked; restoring a backup without them keeps the current ones.
- **Themes** (dark, light, high contrast) and **°C/°F** display.
- **Layout:** reorder card fields, summary-bar items and dashboard sections by drag-and-drop or ▲/▼ in Settings → Layout; persisted in `userdata\nonce_keeper.json`, works with the existing visible-field toggles, *Reset layout to default*.
- **Migration:** settings schema 2 with a one-time `nonce_keeper.json.v1.bak`. 23 new tests (112 total).
- **Limits (scoped down):** coin detection uses the block height / network difficulty the miner reports (stock AxeOS / CGMiner APIs do not expose the raw stratum prevhash or coinbase); quiet mode is AxeOS-only (S19s keep using the schedule's power-target ceiling); automatic Antminer restarts need Braiins OS+; earnings estimates stay BTC-only (alt coins get odds, not earnings); pool latency is measured from this PC; BSV and XEC confirmation rely on one public explorer each.

## v1.8 (2026-11-22) — Nonce Keeper
- **Rebrand to Nonce Keeper:** header, window title, `NonceKeeper.exe`, version info, PyInstaller spec (`packaging\NonceKeeper.spec`), README. Header shows `Donate BTC: bc1q3m8usp6mffv4txhwcltq9lu9jltx02eyukgrvf` right of the name and version, with a **Copy** button (Clipboard API → pywebview/Win32 clipboard → `execCommand` fallback) and "Copied" feedback, in the app window and in a browser.
- **Upgrade safety:** existing `userdata\devices.json`, `history\`, `last_share.json` are untouched; new v1.8 settings live in `userdata\nonce_keeper.json` (created with defaults). Legacy autostart is moved to the new exe; same single-instance lock as v1.7.
- **Block-found notification that can't false-alarm:** trigger on share/best-session difficulty ≥ network difficulty (only on a new, higher value; first sighting after start is a baseline). Confirmation looks up blocks around the trigger time on mempool.space (fallback blockstream.info, or your own mempool/Esplora base URL) and requires a coinbase output paying a configured payout address. Gives up after 6 blocks ("rejected": stale share, pool payout, other miner) or 48 h without the explorer ("unverified"). Only a confirmed block gets the banner, sound and Windows toast.
- **Problem alerts:** offline (default 3 min), hashrate drop (default 30% vs 30-min baseline, sustained 5 min), fallback pool (AxeOS flag or S19 active pool priority), no shares (default 30 min). Toggles, thresholds and a shared cooldown (default 30 min) in Settings. Recovery shows a quiet "back online" banner.
- **Sounds:** seven original 8-bit sounds synthesized in code (`nk_sounds.py`, no audio files copied from anywhere), a picker per alert type with preview, master mute, volume, and "load your own .wav/.mp3" (stored in `userdata\sounds\`, max 5 MB).
- **Notifications:** banner in every open dashboard, sound in the window (or through the PC speaker when no window is open), Windows toast via built-in PowerShell (no extra dependencies), and "Test problem/block alert" buttons.
- **Power cost & profit:** rate per kWh + currency; cost/day per machine and fleet; expected sats/day from hashrate ÷ (difficulty × 2³²) × (subsidy + optional average fees of the last 144 blocks), labeled as an estimate; BTC price (mempool.space, fallback Coinbase); break-even electricity rate.
- **Time-of-use scheduling:** day/hour windows (overnight supported) with per-window Axe frequency cap and Braiins power-target ceiling, optional per-machine list. Implemented as tighter limits for the tuner, so it keeps tuning inside them and emergency handling always wins.
- **Block odds:** per machine and fleet, chance per day/month/year and expected time to block.
- **Longer history:** 7-day and 30-day downsampled storage (`userdata\history_long\`), charts with 24h/7d/30d switch per machine or fleet, CSV export.
- **Tuning log:** timeline panel of every change with reason and source, persisted to `userdata\tuning_log.jsonl` with rotation.
- **Phone access:** opt-in LAN listener on its own port (default 8081), optional PIN (cookie, lockout after 10 wrong tries), read-only mode (default on) that blocks all write endpoints for LAN clients; writes also need a custom header (blocks cross-site form posts). This PC's window is never locked. LAN URL shown in Settings. Mobile layout.
- **Settings backup/restore:** export/import one JSON file; Braiins passwords, OTP secrets and the LAN PIN only with "Include passwords" (never for LAN clients). Restoring a password-less backup keeps the existing secrets of same-named machines.
- **Firmware update notices:** daily, cached in `userdata\firmware_cache.json`; badge on the card links to the release.
- **Network stats** in the header: height, difficulty, next adjustment % and ETA (mempool.space endpoint, or estimated from the epoch's block times on Esplora).
- New display-field toggles for all of the above. 25 new tests (89 total).

## v1.7 (2026-11-22)
- **Versioning (`VERSION` = `1.7`):** Release zip `miner-autotune-v1.7.zip` (and refreshed `miner-autotune.zip`), updated `MinerDashboard.exe`.
- **Customizable Dashboard Card Order:** Reorder machine cards using `◀` / `▶` buttons on card headers, drag-and-drop, or the **Settings -> Machine Card Order** list; saved in `userdata/devices.json`.
- **Settings — Toggleable Display Fields:** Every displayable metric/panel (Fleet Summary, Hashrate, ASIC/VR temps, Fans, Frequency, Core Voltage, Power & Efficiency, HW Error Rate, Last Share, Shares & Best Diff, WiFi & System, ASIC Domains, Sparklines, Voltage Banner, Manual Control, Pool Editor, S19 Hashboards, S19 Power Target, Action Log, Recent Logs) can be toggled on/off individually in **Settings**, persisted in `userdata/devices.json`.
- **Settings — Global Caps & Targets + Per-Machine Overrides:**
  - Global tunable defaults: **850 MHz** cap, **1150–1250 mV** core voltage, **62.5 °C** ASIC emergency, **65.0 °C** VR emergency, **50 MHz** emergency frequency drop, **1210 mV** emergency voltage reset, **0%** error target with **0.5–1.0%** acceptable band.
  - Optional per-machine override panel on each tunable card (leave blank to inherit globals, or **Reset to Global**).
  - `config.json` remains shareable (`"devices": []`); upgrading from v1.3–v1.6 automatically preserves devices, history, and last-share state while migrating settings.
- **Updated Axe Autotune Logic (by device capability, never by IP/hostname):**
  - **Normal (voltage-tunable):** Steps frequency up while cool until error rate leaves tolerance (`> 1.0%`), raises core voltage (`+10 mV`, max `1250 mV`) until back in tolerance (`<= 1.0%`), and trims voltage down when `< 0.5%` to find the lowest stable voltage without chasing `0%` with high voltage.
  - **Emergency (`ASIC >= 62.5 °C` or `VR >= 65.0 °C`):** Drops frequency by `50 MHz` (bypassing cooldown) and sets voltage to `1210 mV` (leaving it unchanged if already below `1210 mV`) until normal tuning resumes.
  - **Frequency-only + VR-relief (OCTAxe):** Holds `1210 mV`, tunes with frequency only, and lowers voltage only when VR temperature is too high.
- **Optional Braiins OS+ S19 Power-Target Management (per-device toggle, default OFF):**
  - Pure-stdlib Braiins OS+ Public API client (`braiins_api.py`): gRPC (`braiins.bos.v1` over HTTP/2 `h2c` on TCP `:50051`) with automatic REST (`/api/v1/...` on `:80`) fallback — zero heavy `grpcio`/`protobuf` dependencies in `MinerDashboard.exe`.
  - Works *with* Braiins' own per-chip tuner by gently nudging `SetPowerTarget` down when chips run hot and up slowly with thermal headroom, bounded by user-settable min/max watts and step and rate-limited by cooldown (`300s` default).
  - Includes a read-only **Test connection** button (`AuthenticationService/Login` + `GetTunerState` + `GetConstraints` + `GetMinerConfiguration`) reporting transport, current target, power constraints, and whether power-target writes are supported.


## v1.6 (2026-11-22)
- **Single-file desktop app `MinerDashboard.exe`** (Windows 10/11 x64, built with PyInstaller `--onefile`, windowed, no console):
  - Starts the autotune loop in a background thread and the dashboard server on `127.0.0.1` (port `8080` from `config.json`; if it is busy, a free port is chosen automatically).
  - Shows the dashboard in a native app window (pywebview + Microsoft Edge WebView2) instead of a browser. If WebView2 (or .NET Framework 4.7.2+) is missing, a message box explains it and the dashboard opens in your default browser instead; clicking **OK** in that message stops the app.
  - Closing the window stops autotune and the server cleanly.
  - Only one copy runs at a time: launching it again brings the existing window to the front. `run.bat` also refuses to start while the app is running, so two copies never tune the same miners.
  - Logs go to `logs\autotune.log` (plus `logs\app-errors.log` for unexpected errors) because there is no console.
  - `config.json`, `userdata\` and `logs\` live **next to the .exe** (never in a temp folder). Dropping the exe into your existing v1.3–v1.5 folder picks up your saved machines, names, history and last-share tracking. If `config.json` is missing, the shipped default is created.
  - App icon and version info; `enable-autostart.bat` / `disable-autostart.bat` (or `MinerDashboard.exe --autostart on|off`) start the app at Windows sign-in.
  - Other options: `--dry-run`, `--port N`, `--browser` (force browser mode), `--config PATH`.
- **Source build files:** `build-exe.bat`, `packaging\MinerDashboard.spec`, `packaging\requirements-build.txt` (PyInstaller 6.11.1 + pywebview 5.3.2, build-time only) to rebuild the exe yourself.
- No changes to tuning rules, limits, or the dashboard data.

## v1.5 (2026-11-22)
- **Versioning (`VERSION` = `1.5`):** Release zip `miner-autotune-v1.5.zip` (and refreshed `miner-autotune.zip`).
- **Derived Last Share for firmware without `lastSubmittedDiff` / `lastShareSeconds` (NerdOCTAxe / NerdQAxePlus v1.0.37.1):**
  - Tracks `sharesAccepted` (or the summed `stratum.pools[].accepted`) per device across polls and records the wall-clock time whenever the count increases.
  - Displays difficulty as `≥ <poolDifficulty>` (every accepted share is at least the pool difficulty) plus the time ago, e.g. `≥ 12,173 · 15s ago`.
  - Before the first observed increase, the card shows `waiting for share…` instead of an empty Last Share.
  - Tracking state is persisted in `userdata/last_share.json` so it survives dashboard restarts and device renames; a miner reboot (accepted-count decrease) resets cleanly.
  - Firmware that already reports `lastSubmittedDiff` / `lastShareSeconds` (hexOS / some AxeOS builds, Braiins OS+) is unchanged and still preferred.
- **Richer NerdOCTAxe v1.0.37.1 telemetry:**
  - Second fan from `fanrpm2` / `fanspeed2` or `fans[]` (`rpm`, `speedPerc`, `label`).
  - `hashRate_1d` shown as the 1d hashrate on the card.
  - Ping RTT and loss (`lastpingrtt` / `recentpingloss`, or the connected pool's `pingRtt` / `pingLoss`).
  - `FALLBACK` badge from `stratum.usingFallback` as well as `isUsingFallbackStratum`.
  - `bestDiff` / `bestSessionDiff` (and `stratum.totalBestDiff` / pool `bestDiff` fallbacks).
  - `currentA` preferred for input current; `maxPower` used as the power limit when present.
  - Still does **not** display misleading `foundBlocks` / `totalFoundBlocks`.
- **Unchanged safety rules:** NerdOCTAxe autotune remains frequency-only (never changes voltage automatically), the frequency cap is **850 MHz**, and VR temperature is `max(vrTemp, vrTempInt)`.

## v1.4 (2026-11-22)
- **Versioning (`VERSION` = `1.4`):** Release zip `miner-autotune-v1.4.zip` (and refreshed `miner-autotune.zip`).
- **Fleet Summary Bar:** Live aggregate header showing machines online/total, total fleet hashrate, total power (W), fleet efficiency (`J/TH`), hottest chip temp + device, hottest VR temp + device, and best share ever + device.
- **Braiins OS+ (`bosminer-plus-tuner` / `BOSer`) full monitoring for Antminer S19:**
  - Automatically detects Braiins OS+ from `STATUS.Description` (`BOSer` / `bosminer`) while keeping stock BMMiner / VNish / LuxOS CGMiner fallback intact (monitor-only; no S19 auto-adjustments).
  - Queries `summary`, `devs`, `temps`, `fans`, `tunerstatus`, and `pools` on separate CGMiner TCP `:4028` connections:
    - Per-board table (5s/15m/avg hashrate, nominal MHS, chip & board temps from `TEMPS[]`, ignoring `DEVS[].Temperature = 0`, HW errors, board status / `TunerChainStatus`).
    - All 4 fans (RPM and Speed %), power vs `PowerLimit`, `J/TH`, `TunerMode`, uptime, accepted/rejected (`Pool Rejected%`)/stale/HW errors, and best share (explicitly omits misleading `Found Blocks`).
    - Priority-ordered pool list (all 7 pools, active pool highlighted).
- **hexOS v2.13.1-hexos.1 (AxeOS-compatible) rich telemetry (with graceful degradation for NerdOCTAxe v1.0.37.1 & stock AxeOS):**
  - Live/1m/10m/1h hashrate vs expected (`%`), watts & `J/TH`, chip/VR/board temps (`temp2 = -1` ignored), fan RPM & `%`, frequency, set & actual mV, HW error %, per-ASIC domain mini bars (`hashrateMonitor.asics[].domains[]`), accepted/rejected shares with `sharesRejectedReasons[]`, session & all-time best difficulty, WiFi RSSI + quality label, uptime, disconnects, block height, and `FALLBACK` stratum badge.
- **Last Share on every card:** Displays last share difficulty and relative age (`2,160 · 15s ago`) using `lastSubmittedDiff`/`lastShareSeconds` on AxeOS/hexOS and active pool/board `Last Share Difficulty`/`Last Share Time` vs `STATUS.When` on S19.
- **24h Trend Sparklines (`userdata/history/`):** Bounded per-device 24-hour hashrate and temperature history persisted under `userdata/history/` (atomic writes, survives updates and renames), rendered with inline SVG sparklines (no external CDN).

## v1.3 (2026-11-21)
- **Versioning (`VERSION` = `1.3`):** Displayed in the console startup banner, dashboard header (`Miner Autotune v1.3`), `/api/status`, and release zip name (`miner-autotune-v1.3.zip`). Future releases increment the minor version (`1.4`, `1.5`, ...).
- **Empty shipped `config.json`:** Removed all preconfigured/hardcoded miners from `config.json`. Add miners exclusively via **Scan network** → **Add** (newly added devices still default to autotune **OFF**).
- **Separate persistent user data (`userdata/devices.json`):** Discovered devices, custom names, enabled flags, manual frequency/voltage settings, and dashboard prefs (`dry_run`, `scan_subnet`) are stored in `userdata/devices.json` (with atomic writes and automatic `.bak` backups) — **never included in release zips**.
- **Automatic v1.2 → v1.3 migration:** On first start of v1.3, any existing devices in `config.json` and flags in `autotune-state.json` are automatically migrated into `userdata/devices.json` once, and future updates will never erase your saved miners.
- **Manual Frequency & Core Voltage control (when autotune is OFF):**
  - Editable **Frequency (MHz)** and **Core Voltage (mV)** inputs + **Apply** button on tunable cards (`gamma`, `nerdoctaxe`, `axeos-generic`) when autotune is stopped; locked/disabled while autotune is running.
  - Validated against limits (`freq <= 850 MHz`, `min_voltage_mv <= voltage <= 1250 mV` hard cap).
  - **NerdOCTAxe:** manual core voltage is allowed while autotune is OFF (clamped to the **1250 mV** hard cap with a warning); automatic tuning remains strictly frequency-only and never alters NerdOCTAxe voltage.
  - **Antminer:** remains monitor-only on stock firmware (no manual freq/voltage).
- **Resume autotune from manual settings:** Clicking **Start autotune** reads the current device frequency/voltage (falling back to saved manual values), resets cooldown and poll streaks, and starts tuning from those values instead of snapping back to prior tuner state.
- **Per-device Pool Editor:**
  - AxeOS / NerdOCTAxe: edit primary & fallback stratum URL, port, worker/user, and password (passwords are never displayed back and blank passwords leave stored passwords untouched) via `PATCH /api/system` + confirmed miner restart (`POST /api/system/restart`).
  - Antminer: attempts CGMiner `privileged` / `addpool` / `switchpool`; if stock Bitmain firmware rejects writes (`Access denied`), displays a clear explanation (`--api-allow W:<PC-IP>` or change pools in the Antminer web UI).

## v1.2
- HW error-driven Gamma core voltage (`1210 mV` start, `±10 mV`, `1150 mV` floor, `1250 mV` hard cap), frequency up to `850 MHz`.
- NerdOCTAxe v1.0.37.1 hardening (`/api/system/info` priority, ignores `0`-valued `asicTemps[]`, `vr = max(vrTemp, vrTempInt)`, `--probe` / `probe.bat`, unparsed card state).
- Antminer S19 Pro CGMiner `:4028` monitoring, inline device renaming, LAN `/24` discovery with newly added miners defaulting to autotune **OFF**.

---

## Updating from v1.2 (and future v1.4+ updates)

## Upgrading from v1.2 to v1.3 (preserving your existing miners)
1. **Stop** `run.bat` (Ctrl+C) or the scheduled task (`Stop-ScheduledTask -TaskName MinerAutotune`).
2. Extract the new files **except** keep your existing `config.json` and `autotune-state.json` in place for the first launch (or simply overwrite the `.py` / `.bat` / `.ps1` / `VERSION` / `README.md` files without deleting your old `config.json` yet).
3. Start `run.bat` (or `run-dry.bat`) once: v1.3 automatically reads your existing `config.json` + `autotune-state.json` and writes **`userdata/devices.json`** (plus `userdata/devices.json.bak` on subsequent edits).
4. Once `userdata/devices.json` exists, you can replace `config.json` with the clean shipped `config.json` (`"devices": []`) at any time — `miner-autotune` reads your devices from `userdata/devices.json`.

## Upgrading from v1.3 to v1.4+ (source / run.bat)
1. Stop `run.bat` / the scheduled task.
2. Extract `miner-autotune-v1.X.zip` directly over your `miner-autotune` folder. Because `userdata/` is **not** inside the zip, your `userdata/devices.json` (miners, names, enabled flags, manual settings, prefs) and `logs/` are **untouched**.
3. Start `run.bat` / the scheduled task again.

---

## Desktop app (NonceKeeper.exe)

## First launch: Windows SmartScreen
The exe is not code-signed, so Windows may show **"Windows protected your PC"**. Click **More info → Run anyway** (only needed once). Some antivirus tools flag unsigned PyInstaller programs; if yours quarantines it, allow `NonceKeeper.exe`, or keep using `run.bat`.

## Requirements
- Windows 10/11 64-bit. The app window uses the **Microsoft Edge WebView2 Runtime**, already installed on up-to-date Windows 10/11. If it is missing, the app tells you and uses your browser; install WebView2 from <https://go.microsoft.com/fwlink/p/?LinkId=2124703>.
- No Python install is needed for the exe. Internet access is optional (network stats, price, block confirmation, firmware notices); without it those panels just stay empty.

## Where things are
- `NonceKeeper.exe`, `config.json`, `userdata\`, `logs\` all in the same folder.
- `logs\autotune.log`: the app log (open it if something looks wrong).
- `userdata\nonce_keeper.json`: app settings (alerts, sounds, power, schedules, LAN, block watch, coins, quiet mode, restarts, webhooks, theme, layout). `nonce_keeper.json.v1.bak` is the pre-v1.9 copy.
- `userdata\session_best.json`, `pool_stats.json`, `chip_health.json`, `restarts.json`: v1.9 trackers (safe to delete; they start over).
- `userdata\fault_records\<device>_<timestamp>.json.gz` and `userdata\fault_buffers\`: automatic 12 h pre-fault captures (kept until manually deleted) and rolling per-device poll buffers.
- `userdata\fault_history.json`, `userdata\fault_context.json`, `userdata\fault_snapshots.json`, `userdata\tuner_safety.json`, and `userdata\log_snapshots\`: fault timeline (last 2,000 events), remembered VR overheat context, pre-fault snapshots, post-emergency lockout state, and captured miner logs (256 KB cap per snapshot). `nonce_keeper.json.v3.bak` and `devices.json.v2.bak` are automatic pre-v1.12 backups.
- **Data log retention:** `logs\autotune.log` rotates at 5 MB × 5 backups (no day-based expiry); `userdata\history\` keeps 24 h raw samples, 7 days at 5-min buckets, and 30 days at 30-min buckets; `userdata\tuning_log.json` keeps the last 2,000 events; `userdata\fault_history.json` keeps the last 2,000 fault events.
- Closing the window stops everything. To stop an autostarted app, close its window.

## Phone / LAN access
Settings → **Phone / LAN Access** → tick *Allow other devices*, pick a port (default 8081), set a PIN, and decide whether LAN devices are read-only (default). The settings box shows the URL to open on your phone (e.g. `http://192.168.1.20:8081`). Windows Firewall may ask the first time: allow **Private networks** only.

## Block-found confirmation
Settings → **Block-Found Confirmation** → paste the BTC address your solo pool pays the coinbase to; for other coins use Settings → **Coins** (one list per coin). When a share reaches that coin's network difficulty, Nonce Keeper checks the coin's explorer and only celebrates when a new block's coinbase pays one of your addresses. If you mine on a regular (non-solo) pool, the coinbase pays the pool, so a "block" will never confirm — that is intended.

## Rebuilding the exe (optional)
Install 64-bit Python 3.11 or 3.12, then double-click `build-exe.bat`. It creates a private `.venv-build` folder, installs PyInstaller and pywebview there, and writes a new `NonceKeeper.exe` next to it.

## Still prefer the browser or a headless service?
`run.bat`, `run-dry.bat`, `probe.bat` and `install-task.ps1` still work (all features included). Use either the exe or `run.bat` / the scheduled task, not both at the same time.

## Upgrading from v1.5 or older
Extract the zip over your folder exactly as above; `userdata\` (v1.3+) or your old `config.json` + `autotune-state.json` (v1.2) are migrated automatically on first start.

---

## 1. Install Python on Windows 10

1. Download the latest **Python 3** Windows installer from <https://www.python.org/downloads/>
2. Run it.
3. On the first screen, tick **Add python.exe to PATH**.
4. Click **Install Now**.
5. Open a new Command Prompt and check:

```bat
py -3 --version
```

You want 3.9 or newer. No `pip` packages are required.

Extract `miner-autotune-v1.6.zip` onto that PC, for example:

```
C:\Users\<you>\miner-autotune\
```

Keep `autotune.py`, `dashboard.py`, `scanner.py`, `VERSION`, `config.json`, and the `.bat` / `.ps1` files in the same folder.

---

## 2. First run & adding miners via LAN Scan

1. In File Explorer, open the `miner-autotune` folder.
2. Double-click `run-dry.bat` (recommended first) or `run.bat`.
3. Open **http://localhost:8080** in your browser.
4. On a fresh install, no miners are preconfigured. Click **Scan network** at the top right, optionally enter your subnet (or leave blank to auto-detect your local `/24`), and click **Run scan**.
5. Click **Add (autotune OFF)** on each discovered miner (Bitaxe Gamma 601, NerdOCTAxe, or Antminer S19 Pro). Every added miner is saved to `userdata/devices.json` and starts with autotune **OFF**.
6. Click **Rename** on any card to customize its label, **Apply** under Manual Control while autotune is OFF to test or set custom MHz / mV, or **Edit pool** to change stratum pool settings.
7. Click **Start autotune** when ready to hand control back to autotune (resumes directly from the miner's current / manually set frequency & voltage).

Logs are written under `logs\` next to the script:
- `logs\autotune.log` — human-readable log
- `logs\autotune.csv` — one row per poll, easy to open in Excel

The dashboard is served only on this PC (`127.0.0.1:8080` by default). Never expose it directly to the public internet.

## Remote Access with Tailscale
1. **Preferred — `tailscale serve` (keeps Nonce Keeper localhost-only):**
   - Keep **Phone / LAN / Tailscale Access** turned **off** in Settings so Nonce Keeper only listens on `127.0.0.1:8080`.
   - On the PC running Nonce Keeper, run:
     ```powershell
     tailscale serve --bg 8080
     ```
     (Replace `8080` if you use a custom port.) Your dashboard is then available over HTTPS at your machine's Tailscale MagicDNS URL, restricted to your tailnet. Set a PIN in Settings if you also want a PIN prompt over `tailscale serve`.
2. **Alternative — Built-in Tailscale / LAN listener:**
   - Open **Settings → Phone / LAN / Tailscale Access**, enable the remote access listener, choose **Tailscale only (`100.x` tailnet IP)** (or **All LAN & Tailscale (`0.0.0.0`)**), set a **4–12 digit PIN** (strongly recommended), and optionally untick **Read-only** if you want to make changes remotely.

---

## 3. Start automatically at boot (Task Scheduler)

1. Close `run.bat` if running (Ctrl+C).
2. Open PowerShell **as administrator** and `cd` into your `miner-autotune` folder.
3. Allow the script in this window:
   ```powershell
   Set-ExecutionPolicy -Scope Process Bypass
   ```
4. Run:
   ```powershell
   .\install-task.ps1
   ```
5. Enter your Windows sign-in password when prompted, then optionally start immediately:
   ```powershell
   Start-ScheduledTask -TaskName MinerAutotune
   ```

Useful commands:
```powershell
Get-ScheduledTask -TaskName MinerAutotune | Get-ScheduledTaskInfo
Start-ScheduledTask -TaskName MinerAutotune
Stop-ScheduledTask  -TaskName MinerAutotune
.\uninstall-task.ps1
```

---

## How autotune decides

Every `poll_interval_sec` (default 15 s) the script polls each device and computes a rolling HW error rate window (default 5 polls) on tunable miners.

| Priority | Condition | Action |
|---|---|---|
| 1 | ASIC >= max (`65 °C`) or VR >= max (`70 °C`) | **Emergency frequency step-down** (`50 MHz`). Bypasses cooldown. **Never raises voltage.** |
| 2 | ASIC > target (`60 °C`) or VR > target (`65 °C`) | **Frequency step-down** (`25 MHz`), respecting cooldown. **Never raises voltage.** |
| 3 | Gamma only: rolling HW error > upper threshold (`2.0%`) and temps <= target | Raise voltage `+10 mV` up to **1250 mV hard cap**; if already at `1250 mV`, step frequency down `25 MHz`. |
| 4 | Both temps <= target − hysteresis (`57 °C` ASIC / `62 °C` VR) for `N` cool polls **AND** HW error <= `2.0%` | **Frequency step-up** (`25 MHz`), up to **`850 MHz`**. |
| 5 | Gamma only: rolling HW error < lower threshold (`0.5%`) for `N` polls (default `5`) | Lower voltage `−10 mV` down to `min_voltage_mv` (`1150 mV`). |
| 6 | Antminer (`type: "antminer"`) | **Monitor only** — CGMiner TCP `:4028` telemetry. |

---

## Command line & NerdOCTAxe probe

```bat
run.bat
run.bat --dry-run
run.bat --dry-run --once
run.bat --once
run.bat --no-dashboard
run.bat --dashboard-port 8081
run.bat --dashboard-host 0.0.0.0
run.bat --open-browser
run.bat --config C:\path\to\config.json
run.bat --log-dir D:\miner-logs
probe.bat
run.bat --probe 192.168.1.100
```

---

## Safety

- Frequency is clamped to `min_freq`–`max_freq` (`850 MHz` max for Gamma; **800 MHz** normal max for NerdOCTAxe unless `overclock_opt_in` is enabled per machine).
- Gamma core voltage is clamped between `min_voltage_mv` (`1150 mV`) and the **1250 mV hard cap**, and autotune never raises voltage when ASIC or VR temp is above target.
- NerdOCTAxe core voltage is **never changed by autotune**; manual voltage changes while autotune is stopped are clamped to **1250 mV** with a warning.
- Antminers are strictly monitor-only for frequency/voltage; remote CGMiner pool writes only work if the miner's firmware enables `--api-allow W:<your-PC-IP>`.
- **Fault Clear/Reset (v1.10)** is manual only and asks first. It is blocked while the miner is offline, while it is hot (cooldown limits for clear/resume/overheat restarts, your max temps for any other action) and by a rate limit (default one per 10 min, 4 per day per machine). Dry-run only logs. Braiins OS+ is never factory-reset; stock Bitmain reboot requires a web password you saved yourself (no default credentials are tried). Web logins can only be changed from this PC, and LAN read-only mode blocks Clear/Reset.

| Firmware | Fault | Clear/Reset action | Waits for cooldown |
| --- | --- | --- | --- |
| AxeOS | `overheat_mode` | `PATCH /api/system {"overheat_mode":0}` | yes |
| AxeOS | `miningPaused` | `POST /api/system/resume` | yes |
| AxeOS | `power_fault` / `hardware_fault` | `POST /api/system/restart` | no (max temps) |
| NerdQAxe+ | `boardError` 1–2 (overheat) | restart | yes |
| NerdQAxe+ | other `boardError` / `shutdown` | restart (OTP code if enabled) | no (max temps) |
| Braiins OS+ | paused / thermal pause | Resume mining | yes |
| Braiins OS+ | error code | Restart (never factory reset) | no (max temps) |
| Stock Bitmain | chain / fan / log errors | `GET /cgi-bin/reboot.cgi` (HTTP Digest, saved login only) | no (max temps) |

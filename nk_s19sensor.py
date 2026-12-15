"""v1.19.1: the Antminer S19-family hashboard temperature-sensor circuit, as far as public sources go.

Everything here is Swarm Hub's own wording, written from facts found in public IC datasheets, open-source tools and
firmware documentation, community repair pages and Zeus Mining's free repair library. No prose, tables, diagrams or images
are copied. Every claim carries a confidence label and source ids (see ``SOURCES``):

- ``datasheet``      a public IC datasheet states it (pinout, address options, supply range)
- ``corroborated``   two or more independent public sources agree
- ``community``      one public community / repair-shop source says it
- ``inferred``       we derived it from the above; no source states it outright
- ``conflicting``    sources disagree (both sides are shown)
- ``unverified``     only seen on pages we could not cross-check, or on pages that look machine-written

Values policy: ``nk_tpconfig.BITMAIN_VALUES`` stays off. Nothing here comes from a Bitmain guide as a number: the figures are
IC-datasheet figures or labelled community figures. Reference designators (U5, U7 ...) are identifiers read from public
pages that host or summarise the repair guides; they are not measurements and vary by board revision.
"""
from __future__ import annotations

from typing import Any

Z = "https://www.zeusbtc.com"
ZC = "https://course.zeusbtc.com"

# ---------------------------------------------------------------------------
# sources added for the sensor circuit (merged into nk_repairkb.SOURCES)
# ---------------------------------------------------------------------------
SOURCES: dict[str, dict[str, str]] = {
    # datasheets
    "ds_lm75a": {"title": "NXP LM75A datasheet (Rev. 4): digital temperature sensor and thermal watchdog", "url": "https://www.nxp.com/docs/en/data-sheet/LM75A.pdf", "kind": "datasheet", "publisher": "NXP"},
    "ds_tmp75": {"title": "TI TMP75 / TMP175 datasheet (SBOS288M)", "url": "https://www.ti.com/lit/ds/symlink/tmp75.pdf", "kind": "datasheet", "publisher": "Texas Instruments"},
    "ds_tmp1075": {"title": "TI TMP1075 datasheet", "url": "https://www.ti.com/lit/ds/symlink/tmp1075.pdf", "kind": "datasheet", "publisher": "Texas Instruments"},
    "ds_tmp451": {"title": "TI TMP451 datasheet (remote-diode sensor)", "url": "https://www.ti.com/lit/ds/symlink/tmp451.pdf", "kind": "datasheet", "publisher": "Texas Instruments"},
    "ds_nct218": {"title": "onsemi NCT218 datasheet (remote-diode sensor)", "url": "https://www.onsemi.com/pdf/datasheet/nct218-d.pdf", "kind": "datasheet", "publisher": "onsemi"},
    # Zeus Mining (course videos have a short text summary only)
    "z_s19chips": {"title": "Zeus Mining: common chips on the Antminer S19 hash board (names the LM75A)", "url": Z + "/articles/asic-miner-troubleshooting/3598-introduction-of-common-chips-for-antminer-s19-hash-board", "kind": "article", "publisher": "Zeus Mining (zeusbtc.com)"},
    "z_s19plus_chips": {"title": "Zeus Mining: Antminer S19+ hash board chip types (LM75A at U8)", "url": Z + "/articles/asic-miner-troubleshooting/3597-antminer-s19-plus-hash-board-chip-type-introduction", "kind": "article", "publisher": "Zeus Mining (zeusbtc.com)"},
    "z_lm75a_swap": {"title": "Zeus Mining: replacement steps for the 19-series LM75A temperature sensor chip", "url": Z + "/blog/details/5125-replacement-steps-for-antminer-19-series-lm75a-temperature-sensor-chip", "kind": "article", "publisher": "Zeus Mining (zeusbtc.com)"},
    "z_s19pro_temphigh": {"title": "Zeus Mining: Antminer S19 Pro temp too high (kernel log)", "url": Z + "/articles/asic-miner-troubleshooting/3152-antminer-s19-pro-temp-too-high-s19-pro-kernel-log", "kind": "article", "publisher": "Zeus Mining (zeusbtc.com)"},
    "z_s19jpro_temphigh": {"title": "Zeus Mining: Antminer S19j Pro ERROR_TEMP_TOO_HIGH (kernel log)", "url": Z + "/articles/asic-miner-troubleshooting/4290-antminer-s19j-pro-error-temp-too-high-s19j-pro-kernel-log", "kind": "article", "publisher": "Zeus Mining (zeusbtc.com)"},
    "z_s17_readtemp": {"title": "Zeus Mining: Read Temp Sensor Failed (Antminer kernel log)", "url": Z + "/ASIC-Miner-Repair/Parts-Tools-Details.asp?ID=2749", "kind": "article", "publisher": "Zeus Mining (zeusbtc.com)"},
    "zc_s19pro_temp": {"title": "Zeus repair course: S19 Pro hash board temperature-sensing circuit", "url": ZC + "/course-detail-118/Antminer-S19-Pro-hash-board-troubleshooting-for-temperature-sensing-circuit", "kind": "course", "publisher": "Zeus Mining (course)"},
    "zc_s19plus_temp": {"title": "Zeus repair course: S19+ hash board temperature-sensing circuit", "url": ZC + "/course-detail-137/Antminer-S19-plus-hash-board-troubleshooting-for-temperature-sensing-circuit", "kind": "course", "publisher": "Zeus Mining (course)"},
    "zc_s19xp_temp": {"title": "Zeus repair course: S19 XP hash board temperature-sensing circuit", "url": ZC + "/course-detail-194/Temperature-sensing-circuit-of-Antminer-S19XP-hashboard", "kind": "course", "publisher": "Zeus Mining (course)"},
    "zc_s19kpro_temp": {"title": "Zeus repair course: S19k Pro hash board temperature-sensing circuit", "url": ZC + "/course-detail-289/Antminer-S19K-PRO-hash-board-temperature-sensing-circuit", "kind": "course", "publisher": "Zeus Mining (course)"},
    "zc_s19kpro_principle": {"title": "Zeus repair course: temperature-sensing principle, S19k Pro BHB56903", "url": ZC + "/course-detail-335/Working-principle-of-the-tempe-sensing-circuit-on-S19kpro-BHB56903-hash-board", "kind": "course", "publisher": "Zeus Mining (course)"},
    "zc_s19kpro_fault": {"title": "Zeus repair course: repair an S19k Pro BHB56903 temperature-sensor fault", "url": ZC + "/course-detail-480/Repair-S19k-pro-BHB56903-temperature-sensor-fault", "kind": "course", "publisher": "Zeus Mining (course)"},
    "z_s19_bhb42831": {"title": "Zeus Mining: Antminer S19 BHB42831 hash board repair guide", "url": Z + "/manuals/5965-antminer-s19-bhb42831-hash-board-repair-guide", "kind": "manual", "publisher": "Zeus Mining (zeusbtc.com)"},
    "z_s19a_pro": {"title": "Zeus Mining: Antminer S19a Pro hash board repair guide", "url": Z + "/manuals/4934-antminer-s19a-pro-hash-board-repair-guide", "kind": "manual", "publisher": "Zeus Mining (zeusbtc.com)"},
    # repair shops / community
    "dc_s19_tempsensor": {"title": "D-Central: Antminer S19 temp sensor failure (ERR_TEMP_SENSOR)", "url": "https://d-central.tech/asic-troubleshooting/antminer-s19-temp-sensor-failure/", "kind": "community", "publisher": "D-Central"},
    "dc_parts": {"title": "D-Central: ASIC repair parts and common-failure components", "url": "https://d-central.tech/asic-repair-parts/", "kind": "community", "publisher": "D-Central"},
    "dc_cheatsheet": {"title": "D-Central: ASIC troubleshooting cheat sheet", "url": "https://d-central.tech/asic-troubleshooting-cheat-sheet/", "kind": "community", "publisher": "D-Central"},
    "peak_fix_v3": {"title": "Peak Asic: Antminer temperature sensor fix V3 installation guide", "url": "https://www.peakasic.com/antminer-temperature-sensor-hashboard-repair-guide-asic-repair-guide-v3.html", "kind": "community", "publisher": "Peak Asic"},
    "peak_fix_v1": {"title": "Peak Asic: Antminer temperature sensor fix installation guide", "url": "https://www.peakasic.com/antminer-temperature-sensor-hashboard-repair-guide-asic-repair-guide.html", "kind": "community", "publisher": "Peak Asic"},
    "peak_s19kpro": {"title": "Peak Asic: Antminer S19K Pro hashboard repair guide", "url": "https://www.peakasic.com/antminer-s19kpro-hashboard-repair-guide-asic-repair-guide-520661.html", "kind": "community", "publisher": "Peak Asic"},
    "ph_tempfail": {"title": "Project Hash: Antminer temp sensor read failed (error-code page)", "url": "https://projecthash.net/support/error-codes/bitmain/antminer-temp-sensor-read-failed/", "kind": "community", "publisher": "Project Hash"},
    "lys_hydro": {"title": "LYS Shenzhen: S19 Hydro HHB28601 hashboard repair guide and parts list", "url": "https://lys-sz.com/blogs/news/antminer-s19-hydro-hhb28601-hashboard-components-list-repair-guide", "kind": "community", "publisher": "LYS Shenzhen"},
    "bt_s17_temp": {"title": "Bitcointalk: Antminer 17-series temperature sensor failure (TMP451 / NCT218)", "url": "https://bitcointalk.org/index.php?topic=5461503.0", "kind": "forum", "publisher": "Bitcointalk"},
    # open source / firmware docs
    "gh_amlogic_tools": {"title": "GitHub skot/amlogic-cb-tools: Amlogic control-board notes and tools (S19j Pro hashboard bus map)", "url": "https://github.com/skot/amlogic-cb-tools", "kind": "open-source", "publisher": "GitHub (skot)"},
    "gh_bmminer_sensors": {"title": "GitHub braiins/bmminer sensors.c (open-source sensor probing, S9/S17 era)", "url": "https://github.com/braiins/bmminer/blob/bos-release/sensors.c", "kind": "open-source", "publisher": "GitHub (Braiins)"},
    "braiins_tech": {"title": "Braiins Academy: technical resources (error T5, supported hashboards, NoPIC list)", "url": "https://academy.braiins.com/braiins-os/technical-resources", "kind": "firmware-docs", "publisher": "Braiins"},
    "lux_critical": {"title": "LuxOS docs: critical temperature sensor behavior", "url": "https://docs.luxor.tech/firmware/features/criticaltempsensorbehavior", "kind": "firmware-docs", "publisher": "Luxor"},
    "lux_events": {"title": "LuxOS docs: events code troubleshooting", "url": "https://docs.luxor.tech/firmware/kb/eventstroubleshooting", "kind": "firmware-docs", "publisher": "Luxor"},
}

CONFIDENCE = {
    "datasheet": "A public IC datasheet states it",
    "corroborated": "Two or more independent public sources agree",
    "community": "One public community or repair-shop source says it",
    "inferred": "Derived by Swarm Hub from other facts; no source states it outright",
    "conflicting": "Public sources disagree; both sides are shown",
    "unverified": "Seen only on pages we could not cross-check; treat as a lead",
}

NOTE = ("Sensor-circuit facts come from public IC datasheets, open-source tools, firmware documentation and community repair pages. "
        "Part numbers, addresses and designators differ between board revisions, so confirm on your own board before ordering parts. "
        "IC-datasheet figures are public; no figure here comes from a Bitmain guide.")

# ---------------------------------------------------------------------------
# the sensor ICs
# ---------------------------------------------------------------------------
SENSOR_ICS: list[dict[str, Any]] = [
    {"part": "LM75A (NXP), a pin-for-pin replacement for the industry-standard LM75", "measures": "local: its own die, which tracks the board temperature (no remote diode input)",
     "pins": "8-pin SO8 / TSSOP8: 1 SDA, 2 SCL, 3 OS (open-drain over-temperature output), 4 GND, 5 A2, 6 A1, 7 A0, 8 supply",
     "address": "7-bit 1001 followed by A2 A1 A0, so 0x48 to 0x4F; the address pins are not internally biased and must not float",
     "supply": "2.8 V to 5.5 V", "used_on": "Named for the 19 series by Zeus Mining: S19, S19+, S19 Pro, S19j Pro, S19 XP (Zeus calls the XP parts '8-pin LM75A')",
     "confidence": "corroborated", "sources": ["ds_lm75a", "z_s19chips", "z_s19plus_chips", "z_lm75a_swap", "zc_s19xp_temp", "dc_parts"]},
    {"part": "TMP75 (TI), pin-compatible with the LM75 footprint", "measures": "local: its own die (board temperature)",
     "pins": "8-pin SOIC / VSSOP: 1 SDA, 2 SCL, 3 ALERT (open-drain), 4 GND, 5 A2, 6 A1, 7 A0, 8 supply",
     "address": "7-bit 1001 followed by A2 A1 A0 (0x48 to 0x4F); pins are tied to ground or the supply",
     "supply": "2.7 V to 5.5 V (this datasheet revision)", "used_on": "Labelled TMP75 for the two onboard sensors of an Amlogic-controlled S19j Pro (no-PIC) hashboard in an open-source tool; D-Central lists it as a replacement; Peak Asic's guide shows the TMP75 pinout",
     "confidence": "community", "sources": ["ds_tmp75", "gh_amlogic_tools", "dc_parts", "peak_fix_v1"]},
    {"part": "TMP1075 (TI), LM75-compatible, newer", "measures": "local: its own die",
     "pins": "SOIC / VSSOP / WSON 8-pin and a 6-pin SOT563 version; see the datasheet for the pin table of the package you hold",
     "address": "address-pin selectable; check the datasheet table for your package",
     "supply": "1.7 V to 5.5 V (8-pin packages); 1.62 V to 3.6 V (SOT563 version)", "used_on": "D-Central lists it as a newer sensor in some boards; not confirmed for any specific S19 model",
     "confidence": "unverified", "sources": ["ds_tmp1075", "dc_parts", "dc_cheatsheet"]},
    {"part": "NCT218 (onsemi) and TMP451 (TI)", "measures": "remote-diode sensors: one local reading plus one remote reading taken from a diode (the S17-era design reads an ASIC's diode)",
     "pins": "NCT218 DFN-8: 1 supply, 2 D+, 3 D-, 4 THERM, 5 GND, 6 ALERT/THERM2, 7 SDA, 8 SCL",
     "address": "NCT218: single address 0x4C; TMP451: 0x4C in the datasheet's example",
     "supply": "NCT218 1.4 V to 2.75 V (cannot run from a 3.3 V rail); TMP451 1.7 V to 3.6 V",
     "used_on": "Seen on S17-series boards (forum reports, open-source firmware) and an S19 Hydro board (a repair shop); no source places them on an air-cooled S19-family board",
     "confidence": "conflicting", "sources": ["ds_nct218", "ds_tmp451", "bt_s17_temp", "gh_bmminer_sensors", "lys_hydro", "dc_parts"]},
]

# ---------------------------------------------------------------------------
# how the sensors reach the control board
# ---------------------------------------------------------------------------
SENSOR_PATHS: list[dict[str, Any]] = [
    {"name": "Boards with a PIC (older S19 / S19+ / S19 Pro and PIC revisions of the S19j Pro)",
     "text": "The sensors share a two-wire I2C bus with the board's PIC16F1704. The PIC owns the bus and the control board reads temperatures through the PIC over the data cable. "
             "The test fixture shows this as 'PIC sensor NG' and the miner log as 'fail to read pic temp'. A third-party sensor-replacement board is sold that solders its SDA, SCL, supply and ground pads straight onto the PIC's pins, which agrees with this layout.",
     "confidence": "corroborated", "sources": ["zc_s19pro_temp", "zc_s19plus_temp", "peak_fix_v3", "ph_tempfail", "dc_s19_tempsensor"]},
    {"name": "Boards without a PIC (S19j Pro 'NoPIC' revisions, S19 XP, S19k Pro)",
     "text": "Braiins lists these as NoPIC boards. An open-source tool for an Amlogic control board reads the S19j Pro NoPIC sensors and EEPROMs directly on the control board's own I2C bus, with a fixed address block per hashboard slot, and no PIC in between. "
             "Zeus describes the S19k Pro (BHB56902) sensors as running over SCL/SDA to a board connector, which fits the direct path. For the XP and k Pro the direct path is our inference; only the S19j Pro NoPIC is shown by code.",
     "confidence": "inferred", "sources": ["gh_amlogic_tools", "braiins_tech", "zc_s19kpro_temp", "peak_s19kpro"]},
    {"name": "Older S9 / S17 path (not the S19)",
     "text": "On S9 and S17 boards, open-source firmware reaches the sensors through an I2C bridge in an ASIC chip, and a chip with bad solder next to a sensor can make the sensor read fail. Zeus says the same pattern (a bad chip, not the sensor) is common for 'read temp sensor failed' and mentions it for the S19 Pro as well; whether S19 sensor traffic really passes through ASICs is not shown by any source we found.",
     "confidence": "unverified", "sources": ["gh_bmminer_sensors", "z_s17_readtemp", "z_s19pro_temphigh"]},
    {"name": "Level shifting",
     "text": "No public source describes a level shifter on the sensor bus. Sources name one supply rail for the PIC and sensors, so none should be needed on PIC boards; for no-PIC boards the connector-to-control-board levels are not documented. Treat this as a gap.",
     "confidence": "unverified", "sources": ["zc_s19pro_temp", "peak_fix_v3"]},
]

SENSOR_SUPPLY = [
    {"text": "Community pages name a 3.3 V sensor rail (the same rail as the PIC) for the S19 family; that sits inside the LM75A and TMP75 supply ranges. "
             "Zeus says to check the sensor's bus supply and VCC on a board with an abnormal inlet sensor. Measure it on the powered board at the sensor's supply pin and compare with a good board; do not rely on a single absolute number.",
     "confidence": "community", "sources": ["z_s19jpro_temphigh", "dc_s19_tempsensor", "peak_fix_v3", "ds_lm75a", "ds_tmp75"]},
]

# ---------------------------------------------------------------------------
# how firmware reads and reacts
# ---------------------------------------------------------------------------
SENSOR_FIRMWARE: list[dict[str, Any]] = [
    {"who": "Stock Bitmain firmware", "text": "Closed source. The kernel log shows 'fail to read pic temp' when the board's temperature path does not answer, and ERROR_TEMP_TOO_HIGH once a reading passes the board limit; a board whose sensors cannot be read is not started, and a running board is shut down.",
     "confidence": "community", "sources": ["z_s19pro_temphigh", "z_s19jpro_temphigh", "ph_tempfail"]},
    {"who": "Braiins OS+", "text": "Reports error T5 (hashboard temperature sensor outage) when it cannot read the temperature of a running chain. Braiins suggests fully draining the miner's power so a hung I2C bus resets, or re-seating the board's data cables, before any board repair.",
     "confidence": "community", "sources": ["braiins_tech"]},
    {"who": "LuxOS", "text": "Raises BOARD_CRITICAL_SENSOR_FAILURE when every hot-side sensor of a board is bad and BOARD_NOT_ENOUGH_SENSORS_FAILURE when fewer sensors work than the configured per-board minimum. Its documentation lists the S19j, S19j Pro and S19k Pro among air-cooled classes with no ASIC die-temperature fallback, so the board sensors are the only thermal protection there.",
     "confidence": "community", "sources": ["lux_critical", "lux_events"]},
    {"who": "Open-source tools", "text": "An Amlogic control-board tool reads both onboard sensors of an S19j Pro hashboard directly over Linux I2C, which is a quick way to prove whether a sensor answers at all, but the miner firmware must be stopped first so two programs do not use the bus at once.",
     "confidence": "community", "sources": ["gh_amlogic_tools"]},
    {"who": "S17-era firmware (context only)", "text": "Forum analysis of S17 firmware says it reads the sensor's type register first and falls back to a default type when that read fails, which then produces wrong readings or 'wrong temp sensor type' errors. This is S17 behaviour; no source shows the same on the S19.",
     "confidence": "unverified", "sources": ["bt_s17_temp", "gh_bmminer_sensors"]},
]

# ---------------------------------------------------------------------------
# per-model layout
# ---------------------------------------------------------------------------
SENSOR_VARIANTS: list[dict[str, Any]] = [
    {"family": "antminer-s19", "model": "S19 (BM1398, 76 chips)", "count": "4", "where": "back of the board",
     "ic": "LM75A (Zeus)", "designators": "U4, U6, U7, U8", "bus": "PIC",
     "confidence": "corroborated", "note": "The designators are read from a page hosting the S19 repair guide and agree with D-Central's parts table.",
     "sources": ["am_s19", "z_s19chips", "dc_parts"]},
    {"family": "antminer-s19", "model": "S19+ (BM1398, 80 chips)", "count": "4", "where": "back of the board",
     "ic": "LM75A (Zeus names U8)", "designators": "U7, U8, U9, U11", "bus": "PIC",
     "confidence": "community", "note": "Zeus's course says the four sensors are powered and controlled by the PIC.",
     "sources": ["am_s19plus", "z_s19plus_chips", "zc_s19plus_temp"]},
    {"family": "antminer-s19", "model": "S19 Pro (BM1398, 114 chips)", "count": "4", "where": "back of the board, on the chip side; supporting parts on both faces",
     "ic": "LM75A (Zeus)", "designators": "U5, U7, U8, U9 (PIC U6, EEPROM U10; related parts R217, R218, C22, C23)", "bus": "PIC",
     "confidence": "community", "note": "Zeus says the PIC controls the sensors through the sensors' pins 1 and 2 (SDA and SCL) and that the resistors on those pins matter.",
     "sources": ["am_s19pro", "zc_s19pro_temp", "z_s19chips"]},
    {"family": "antminer-s19", "model": "S19a / S19a Pro", "count": "4", "where": "see the repair guide figure",
     "ic": "not stated", "designators": "U136, U145, U137, U142", "bus": "not stated",
     "confidence": "community", "note": "Same four designators in the Zeus-hosted S19a and S19a Pro guides; the part and bus are not stated.",
     "sources": ["z_s19a_pro"]},
    {"family": "antminer-s19", "model": "S19 BHB42831", "count": "2", "where": "U7 at the air inlet, U10 at the air outlet",
     "ic": "not stated", "designators": "U7 (inlet), U10 (outlet)", "bus": "not stated",
     "confidence": "community", "note": "A two-sensor revision: only one inlet and one outlet sensor, so one bad sensor leaves no spare.",
     "sources": ["z_s19_bhb42831"]},
    {"family": "antminer-s19j", "model": "S19j Pro, four-sensor revisions (BM1362, 126 chips)", "count": "4", "where": "back of the board; the two at the air inlet corrode most easily",
     "ic": "LM75A (Zeus's S19j Pro replacement article)", "designators": "U5, U7, U8, U9", "bus": "PIC",
     "confidence": "community", "note": "Zeus's fault article says the fixture test log names the failed sensor, that the inlet pair needs cleaning with board-wash fluid, and to check the sensor's bus supply and VCC.",
     "sources": ["am_s19jpro", "z_s19jpro_temphigh", "z_lm75a_swap"]},
    {"family": "antminer-s19j", "model": "S19j Pro BHB42611", "count": "2", "where": "not stated",
     "ic": "not stated", "designators": "not stated", "bus": "not stated",
     "confidence": "community", "note": "Zeus's guide for this revision says it has only two temperature sensors.",
     "sources": ["am_s19jpro_42611"]},
    {"family": "antminer-s19j", "model": "S19j Pro no-PIC (Amlogic control board)", "count": "2 per board", "where": "not stated",
     "ic": "TMP75 (label used by the open-source tool)", "designators": "not stated", "bus": "control-board I2C, direct",
     "confidence": "community", "note": "Observed sensor addresses by hashboard slot: slot 0 uses 0x48 and 0x4C, slot 1 uses 0x4D and 0x49, slot 2 uses 0x4E and 0x4A. These are one author's findings for one control-board type.",
     "sources": ["gh_amlogic_tools"]},
    {"family": "antminer-s19xp", "model": "S19 XP (BM1366, 110 chips)", "count": "2", "where": "one on the intake side and one on the exhaust side; each sits beside the chips",
     "ic": "LM75A, 8-pin (Zeus)", "designators": "not stated in the pages we could read", "bus": "no PIC (Braiins); direct bus is our inference",
     "confidence": "community", "note": "Zeus's repair step says to check the sensor's soldering, the resistors next to it and its supply, and the large heatsink's contact with the chips beside it.",
     "sources": ["zc_s19xp_temp", "am_s19xp", "braiins_tech"]},
    {"family": "antminer-s19xp", "model": "S19k Pro (BM1366, 77 chips; BHB56902 / BHB56903)", "count": "2", "where": "bottom side of the board, one on the intake side and one on the exhaust side",
     "ic": "not stated", "designators": "not stated in the pages we could read", "bus": "SCL/SDA to a board connector; no PIC in the Braiins NoPIC list (LuxOS lists S19k Pro with a PIC class)",
     "confidence": "conflicting", "note": "Peak Asic and Zeus describe two sensors on the bottom side on the sensor rail. Whether a given S19k Pro has a PIC depends on revision: Braiins has an S19k Pro NoPIC entry while LuxOS lists the S19k Pro among PIC-on-hashboard classes.",
     "sources": ["am_s19kpro", "peak_s19kpro", "zc_s19kpro_temp", "zc_s19kpro_principle", "zc_s19kpro_fault", "braiins_tech", "lux_critical"]},
]

SENSOR_XP_VS_KPRO = ("Do the S19 XP and S19k Pro sensor layouts differ? Every public description we found gives both the same shape: two sensors, one on the intake side and one on the exhaust side, on the BM1366 chip. "
                     "No source states reference designators for either, so a difference in position or part cannot be shown from public data. The S19k Pro exists in several board revisions "
                     "(BHB56902, BHB56903, aluminium and non-aluminium heatsink versions) and Zeus has separate sensor videos for the BHB56903, so check your board code before following a guide.")

SENSOR_CONFLICTS: list[dict[str, Any]] = [
    {"topic": "Sensor I2C addresses",
     "text": "A repair-parts seller says the two sensors nearest the fan intake answer at 0x48 and 0x49 on the S19, S19 Pro and S19j Pro. The open-source Amlogic tool shows a different per-slot block (0x48/0x4C, 0x4D/0x49, 0x4E/0x4A) on a no-PIC S19j Pro. "
             "Both fit the datasheet's 0x48 to 0x4F range. Addresses are therefore revision- and slot-dependent; a scan of 0x48 to 0x4F is the safe approach.",
     "sources": ["peak_fix_v3", "gh_amlogic_tools", "ds_lm75a", "ds_tmp75"]},
    {"topic": "Sensor part on the S19 family",
     "text": "Zeus names the LM75A; the open-source tool and D-Central also name the TMP75 and (for newer boards) TMP1075. The parts are pin-compatible at the 8-pin footprint but not identical in supply range or package. Read the marking on your board.",
     "sources": ["z_s19chips", "gh_amlogic_tools", "dc_parts"]},
    {"topic": "Does the S19k Pro have a PIC?",
     "text": "Braiins lists an S19k Pro NoPIC; LuxOS lists the S19k Pro among classes with a PIC on the hashboard. Board revisions probably differ.",
     "sources": ["braiins_tech", "lux_critical"]},
    {"topic": "Designators for the same model",
     "text": "A parts seller gives S19 sensors as U4, U6, U7, U8 and the S21 as U5 (inlet) and U7 (outlet), but also says designators vary by board revision. The S19 Pro and S19j Pro designator sets (U5, U7, U8, U9) come from pages hosting the repair guides, not from a second independent source.",
     "sources": ["dc_parts", "am_s19pro", "am_s19jpro"]},
]

SENSOR_UNVERIFIED = [
    "Whether S19 sensor traffic ever passes through an ASIC chip (as on the S9 and S17). Zeus says a bad chip on the sensor path can look like a sensor fault on the S19 Pro, but gives no mechanism.",
    "Any level shifter on the sensor bus, and the exact PIC pins used.",
    "Reference designators for the S19 XP and S19k Pro sensors, and the S19j Pro BHB42611 sensors.",
    "Pass/fail voltage or resistance readings at the sensor pins: Bitmain's guides have them but they are link-only here, and no community page gives a number we could cross-check.",
    "D-Central's and Project Hash's pages (cold-boot race, 'get_temperature: i2c read timeout', 'pic_read_temp error') read as partly machine-written; the log lines are listed as unverified leads.",
    "Whether the OS output of the LM75A (or ALERT of the TMP75) is wired to anything on these boards.",
]

# ---------------------------------------------------------------------------
# symptoms and workflow (written without voltage / resistance figures)
# ---------------------------------------------------------------------------
SENSOR_SYMPTOMS: list[dict[str, Any]] = [
    {"symptom": "One board shows no temperature, or a fixed absurd one, and the fixture says 'PIC sensor NG'",
     "causes": ["poor solder on a sensor pin (the most reported cause)", "damaged or corroded resistor next to a sensor pin", "missing sensor supply", "failed sensor chip", "stuck I2C bus (shorted sensor or PIC)"],
     "steps": ["Let the fixture's test log name the failing sensor.", "Clean and inspect that sensor and its resistors under magnification; reflow the pins.",
               "On the powered board compare the sensor's supply pin and the bus pins with a known-good board of the same model.",
               "Replace the sensor if the bus or supply is fine but it still does not answer."],
     "codes": ["fail to read pic temp", "PIC sensor NG"]},
    {"symptom": "Temperatures on one board are far from its sisters, or jump around",
     "causes": ["bad solder or corrosion on an inlet-side sensor", "lifted or dirty heatsink contact over the chip beside the sensor", "a sensor that answers at the wrong address"],
     "steps": ["Compare the PCB readings of all boards at the same fan speed.", "Clean the inlet-side sensors with board-wash fluid and check their pins.", "Re-seat the large heatsink and re-apply thermal gel where it has dried.",
               "If the reading is steady but wrong, replace the sensor with the same part and the same address-pin strapping."],
     "codes": ["ERROR_TEMP_TOO_HIGH"]},
    {"symptom": "Sensor errors on a board and 'EEPROM error' together",
     "causes": ["a shared I2C bus fault (cable or PIC)", "damaged data cable"],
     "steps": ["Swap the data cable first.", "Move the board to another slot: if the fault follows the board, look at the PIC and the bus; if it stays in the slot, look at the control board connector.", "Read the EEPROM; if that also fails, suspect the bus rather than both parts."],
     "codes": ["EEPROM error", "fail to read pic temp"]},
    {"symptom": "Every board reports bad temperatures at once",
     "causes": ["PSU or its sensor supply path", "control-board fault", "firmware problem"],
     "steps": ["Unplug two boards and run the third; a PSU fault follows the unit, not one board.", "Re-flash the firmware, then test the PSU.", "Only then go back to board-level sensor work."],
     "codes": []},
    {"symptom": "Sensor read fails only on cold starts (unverified lead)",
     "causes": ["marginal I2C or PIC start-up timing", "corroded connector"],
     "steps": ["Power-drain the miner for a minute and retry after the board warms.", "Clean and reseat the data cable ends."], "codes": []},
]

SENSOR_WORKFLOW: list[str] = [
    "Name the failing sensor: a fixture log, the per-chain temperatures on the miner's page, or a log line tells you the board and, on a fixture, the sensor.",
    "Rule out the cheap parts: power-drain the miner, reseat and swap the data cable, then move the board to another slot. A fault that follows the board is on the hashboard; one that stays in the slot is the cable or control board.",
    "Inspect the sensors under magnification. The pair at the air inlet corrodes first: clean with board-wash fluid and replace parts with eaten pins.",
    "Reflow the sensor pins and the small resistors beside them; poor solder is the most reported cause. Test the board twice before moving on.",
    "On the powered board measure the sensor rail at the sensor's supply pin and compare with a good board of the same model, under load as well as idle. No rail means the board's regulator or a shorted sensor.",
    "Check the bus: SDA and SCL should rest high at the sensor rail. A line stuck low means a shorted sensor or PIC; a floating line means a missing pull-up or broken trace. Address pins must be tied, never floating.",
    "If 'EEPROM error' appears too, suspect the shared bus (cable, PIC) before replacing sensors.",
    "If sensors and bus are fine, check the chip beside the sensor and the heatsink contact; on older Antminers a weak chip there was the real cause (unverified for the S19).",
    "Replace the sensor with hot air and flux: same package, same address-pin strapping, and a supply range that covers the sensor rail. An LM75-family part works only if its address is the one the firmware expects; a 1.4 V to 2.75 V part (NCT218) does not.",
    "Verify with two clean fixture runs, then a burn-in comparing the PCB temperature with the sister boards.",
    "Never run a miner with a dead sensor or sensor protection switched off: on the S19j Pro, S19j and S19k Pro the board sensors are the only thermal protection (LuxOS lists no ASIC die-temperature fallback for them).",
]

SENSOR_LOG: list[dict[str, str]] = [
    {"line": "fail to read pic temp", "meaning": "The temperature path through the PIC did not answer for a chain. Check the cable, then the sensors, then the PIC.", "confidence": "community", "source": "ph_tempfail"},
    {"line": "ERROR_TEMP_TOO_HIGH", "meaning": "A reading went over the board limit. It can be real heat, a lying sensor or a weak chip next to the sensor.", "confidence": "community", "source": "z_s19pro_temphigh"},
    {"line": "read temp sensor failed", "meaning": "The sensor read returned an error. Zeus says this is rarely the sensor itself on older machines; a bad chip or the PSU can cause it.", "confidence": "community", "source": "z_s17_readtemp"},
    {"line": "pic_read_temp error / get_temperature: i2c read timeout", "meaning": "Reported only on pages we could not cross-check; both point to the PIC / I2C path. Treat as unverified leads.", "confidence": "unverified", "source": "dc_s19_tempsensor"},
    {"line": "Braiins OS+ error T5", "meaning": "Temperature sensor outage on a running chain: drain the power, re-seat the data cables, then repair or replace the board.", "confidence": "community", "source": "braiins_tech"},
    {"line": "LuxOS BOARD_CRITICAL_SENSOR_FAILURE / BOARD_NOT_ENOUGH_SENSORS_FAILURE", "meaning": "All hot-side sensors failed, or fewer sensors work than the configured minimum. Inspect the board's sensors; do not lower the minimum to hide it.", "confidence": "community", "source": "lux_events"},
]

FAMILY_IDS = ("antminer-s19", "antminer-s19j", "antminer-s19xp")


def variants_for(fid: str) -> list[dict[str, Any]]:
    return [v for v in SENSOR_VARIANTS if v["family"] == fid]


def circuit_for(fid: str) -> dict[str, Any] | None:
    """The sensor-circuit section for an S19-family repair-library family, or None."""
    if fid not in FAMILY_IDS:
        return None
    return {"note": NOTE, "confidence_levels": CONFIDENCE, "ics": SENSOR_ICS, "paths": SENSOR_PATHS, "supply": SENSOR_SUPPLY, "firmware": SENSOR_FIRMWARE,
            "variants": variants_for(fid), "xp_vs_kpro": SENSOR_XP_VS_KPRO if fid == "antminer-s19xp" else "", "conflicts": SENSOR_CONFLICTS,
            "unverified": SENSOR_UNVERIFIED, "symptoms": SENSOR_SYMPTOMS, "workflow": SENSOR_WORKFLOW, "log": SENSOR_LOG}


def all_text() -> str:
    """Every sentence in the section (the AI post-check treats these as published figures)."""
    out: list[str] = [NOTE, SENSOR_XP_VS_KPRO]
    for i in SENSOR_ICS:
        out += [i["part"], i["measures"], i["pins"], i["address"], i["supply"], i["used_on"]]
    for p in SENSOR_PATHS + SENSOR_SUPPLY:
        out += [p.get("name", ""), p["text"]]
    out += [f["who"] + " " + f["text"] for f in SENSOR_FIRMWARE]
    for v in SENSOR_VARIANTS:
        out += [v["model"], v["count"], v["where"], v["ic"], v["designators"], v["bus"], v["note"]]
    out += [c["topic"] + " " + c["text"] for c in SENSOR_CONFLICTS] + SENSOR_UNVERIFIED + SENSOR_WORKFLOW
    for s in SENSOR_SYMPTOMS:
        out += [s["symptom"]] + s["causes"] + s["steps"]
    out += [x["line"] + " " + x["meaning"] for x in SENSOR_LOG]
    return "\n".join(out)


def source_ids() -> set[str]:
    ids: set[str] = set()
    for grp in (SENSOR_ICS, SENSOR_PATHS, SENSOR_SUPPLY, SENSOR_FIRMWARE, SENSOR_VARIANTS, SENSOR_CONFLICTS):
        for x in grp:
            ids |= set(x["sources"])
    ids |= {x["source"] for x in SENSOR_LOG}
    return ids

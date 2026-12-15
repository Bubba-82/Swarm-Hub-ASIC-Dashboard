"""v1.19.1: S19-family temperature-sensor additions to the board test-point data (applied by the hook at the end of nk_tpdata.py).

Kept in its own file because nk_tpdata.py is exported by a generator that lives outside this repository. Everything here is in
Swarm Hub's own wording. Figures are public IC-datasheet figures or labelled community figures; nothing comes from a Bitmain
guide (those readings stay hidden and link-only while ``nk_tpconfig.BITMAIN_VALUES`` is off). Reference designators are
identifiers read from public pages, not measurements. The full, confidence-labelled write-up is in the Repair library
(``nk_s19sensor``)."""
from __future__ import annotations

from typing import Any

_C = "community"
SOURCES: dict[str, dict[str, str]] = {
    "ds_lm75a": {"title": "NXP LM75A datasheet (Rev. 4)", "url": "https://www.nxp.com/docs/en/data-sheet/LM75A.pdf", "kind": "datasheet", "license": "NXP copyright; facts cited"},
    "ds_tmp75": {"title": "TI TMP75 / TMP175 datasheet (SBOS288M)", "url": "https://www.ti.com/lit/ds/symlink/tmp75.pdf", "kind": "datasheet", "license": "TI copyright; facts cited"},
    "zeus_s19pro_temp": {"title": "Zeus repair course: S19 Pro hash board temperature-sensing circuit",
                         "url": "https://course.zeusbtc.com/course-detail-118/Antminer-S19-Pro-hash-board-troubleshooting-for-temperature-sensing-circuit", "kind": _C, "license": "Zeus Mining copyright; facts cited"},
    "zeus_s19_chips": {"title": "Zeus Mining: common chips on the Antminer S19 hash board",
                       "url": "https://www.zeusbtc.com/articles/asic-miner-troubleshooting/3598-introduction-of-common-chips-for-antminer-s19-hash-board", "kind": _C, "license": "Zeus Mining copyright; facts cited"},
    "zeus_s19pro_temphigh": {"title": "Zeus Mining: Antminer S19 Pro temp too high (kernel log)",
                             "url": "https://www.zeusbtc.com/articles/asic-miner-troubleshooting/3152-antminer-s19-pro-temp-too-high-s19-pro-kernel-log", "kind": _C, "license": "Zeus Mining copyright; facts cited"},
    "zeus_s19jpro_temphigh": {"title": "Zeus Mining: Antminer S19j Pro ERROR_TEMP_TOO_HIGH (kernel log)",
                              "url": "https://www.zeusbtc.com/articles/asic-miner-troubleshooting/4290-antminer-s19j-pro-error-temp-too-high-s19j-pro-kernel-log", "kind": _C, "license": "Zeus Mining copyright; facts cited"},
    "zeus_lm75a_swap": {"title": "Zeus Mining: replacement steps for the 19-series LM75A temperature sensor chip",
                        "url": "https://www.zeusbtc.com/blog/details/5125-replacement-steps-for-antminer-19-series-lm75a-temperature-sensor-chip", "kind": _C, "license": "Zeus Mining copyright; facts cited"},
    "zeus_s19_guide_copy": {"title": "Zeus Mining page hosting an S19 hash board repair guide (used only for the sensor designators)",
                            "url": "https://www.zeusbtc.com/manuals/Antminer-S19-Hash-Board-Repair-Guide.asp", "kind": _C,
                            "license": "Hosts a copy of a Bitmain guide. Only part designators are cited; no text or figures are reproduced."},
    "zeus_s19jpro_guide_copy": {"title": "Zeus Mining page hosting the S19j Pro hash board repair guide (used only for the sensor designators)",
                                "url": "https://www.zeusbtc.com/manuals/3530-antminer-s19j-pro-hash-board-repair-guide", "kind": _C,
                                "license": "Hosts a copy of a Bitmain guide. Only part designators are cited; no text or figures are reproduced."},
    "dcentral_parts": {"title": "D-Central: ASIC repair parts and common-failure components", "url": "https://d-central.tech/asic-repair-parts/", "kind": _C, "license": "D-Central copyright; facts cited"},
    "dcentral_s19_temp": {"title": "D-Central: Antminer S19 temp sensor failure (ERR_TEMP_SENSOR)", "url": "https://d-central.tech/asic-troubleshooting/antminer-s19-temp-sensor-failure/", "kind": _C,
                          "license": "D-Central copyright; facts cited. The page reads as partly machine-written: treat as a lead."},
    "peakasic_fix_v3": {"title": "Peak Asic: Antminer temperature sensor fix V3 installation guide",
                        "url": "https://www.peakasic.com/antminer-temperature-sensor-hashboard-repair-guide-asic-repair-guide-v3.html", "kind": _C, "license": "Peak Asic copyright; facts cited"},
    "skot_amlogic_tools": {"title": "GitHub skot/amlogic-cb-tools: Amlogic control-board notes (S19j Pro hashboard bus map)", "url": "https://github.com/skot/amlogic-cb-tools", "kind": _C,
                           "license": "Open-source repository; facts cited"},
}

_NO = "no verified value"


def _rd(rid: str, label: str, text: str, srcs: list[tuple[str, str]]) -> dict[str, Any]:
    return {"rid": rid, "origin": "community", "hidden": False, "label": label, "expected": None, "expected_text": text, "tolerance": _NO, "confidence": "community",
            "derivation": None, "extra": None, "sources": [{"source_id": s, "ref": r} for s, r in srcs]}


def _part(rid: str, board_srcs: list[tuple[str, str]]) -> dict[str, Any]:
    return _rd(rid, "Sensor part (community)",
               "Local sensors of the LM75A type (Zeus names the LM75A for the 19 series). They read their own die, i.e. the board temperature, not an ASIC diode. "
               "TMP75 is a pin-compatible part reported on other S19j Pro boards, so read the marking on your board.",
               board_srcs + [("ds_lm75a", "features and pinning"), ("ds_tmp75", "pin configuration")])


def _supply(rid: str) -> dict[str, Any]:
    r = _rd(rid, "Sensor supply and address range (IC datasheets)",
               "LM75A: supply 2.8-5.5 V; TMP75: supply 2.7-5.5 V. Both: address 0x48-0x4F set by the A2/A1/A0 pins (never left floating). "
               "Community pages name a 3.3 V sensor rail for the S19 family; compare it with a good board rather than treating it as a limit.",
               [("ds_lm75a", "supply range, slave address"), ("ds_tmp75", "supply, address table"), ("peakasic_fix_v3", "sensor supply wording")])
    # the structured value is the part's datasheet supply range (a limit of the IC, not a pass/fail limit for the board)
    r["expected"] = {"nominal": None, "min": 2.8, "max": 5.5, "unit": "V"}
    r["tolerance"] = "the part's allowed supply range (LM75A datasheet), not a board limit; a good board's rail sits inside it"
    return r


def _tp(tid: str, name: str, loc: str, notes: str, abnormal: list[str], readings: list[dict[str, Any]], srcs: list[tuple[str, str]]) -> dict[str, Any]:
    return {"id": tid, "test_point": name, "location": loc, "net": "Sensor supply and I2C", "mode": "dc_volts_powered", "reference": "Board GND", "abnormal": abnormal,
            "roles": ["temp_sensor"], "notes": notes, "readings": readings, "sources": [{"source_id": s, "ref": r} for s, r in srcs]}


def apply(data: dict[str, Any]) -> dict[str, Any]:
    """Merge the additions into ``nk_tpdata.DATA`` (idempotent)."""
    if "ds_lm75a" in data["sources"]:
        return data
    data["sources"].update(SOURCES)
    boards = {b["board_id"]: b for b in data["boards"]}

    # ---- S19 Pro: expand the existing TEMP point and add the bus point ----
    b = boards["antminer-s19pro-bm1398"]
    t = next(x for x in b["test_points"] if x["id"] == "antminer-s19pro-bm1398:TEMP")
    t["notes"] = ("Which sensor part, address and bus path you have depends on the board revision; the Repair library has the full, confidence-labelled "
                  "temperature-sensor section for the S19 family. The sensors share a two-wire bus controlled by the PIC.")
    t["abnormal"] += ["Fixture log names the failing sensor: clean it and its resistors, reflow the pins, then check its supply and the bus before replacing it.",
                      "Only one board reads wrongly: swap the data cable and slot first. If the fault follows the board it is on the hashboard.",
                      "Every board reads wrongly at once: suspect the PSU, control board or firmware before board-level sensor work."]
    n = len(t["readings"])
    t["readings"] += [_part(f"antminer-s19pro-bm1398:TEMP#{n}", [("zeus_s19pro_temp", "four sensors, PIC-controlled"), ("zeus_s19_chips", "LM75A on the S19 hash board")]),
                      _supply(f"antminer-s19pro-bm1398:TEMP#{n + 1}"),
                      _rd(f"antminer-s19pro-bm1398:TEMP#{n + 2}", "Bus idle level (community)",
                          "With the board powered, SDA and SCL rest high at the sensor rail. A line stuck low points to a shorted sensor or PIC; a floating line points to a missing pull-up. No verified resistor value.",
                          [("dcentral_s19_temp", "I2C bus probe step (lead; page reads partly machine-written)")]),
                      _rd(f"antminer-s19pro-bm1398:TEMP#{n + 3}", "Compare with a good board (Zeus)",
                          "Measure the sensor pins' voltage and resistance and compare with another board of the same model; Zeus publishes no absolute figure. Also check the ASIC chips along the sensor path if the sensor itself is fine (mechanism unverified).",
                          [("zeus_s19pro_temphigh", "check method")])]
    t["sources"] += [{"source_id": s, "ref": r} for s, r in [("zeus_s19pro_temp", "temperature-sensing circuit"), ("zeus_s19_chips", "LM75A"), ("zeus_s19pro_temphigh", "check method"),
                                                              ("ds_lm75a", "pinning, supply, address"), ("ds_tmp75", "pinning, supply, address"), ("dcentral_parts", "sensor part and designators")]]
    bus = _tp("antminer-s19pro-bm1398:TEMP-I2C", "Temperature bus (SDA / SCL) at the sensors and the PIC",
              "Between the PIC (U6) and the four back-side sensors. Test-pad designators for the bus are not stated in public sources.",
              "Peak Asic's replacement sensor board solders its SDA, SCL, supply and ground pads to the PIC's pins, which agrees with the PIC owning this bus. Pin-level detail is not published.",
              ["Bus stuck low: remove the sensors one at a time to find a shorted part, then check the PIC.",
               "Bus floats: check the pull-up resistors beside the sensors and the traces to the PIC.",
               "Sensor errors together with 'EEPROM NG': suspect the shared bus or the data cable before replacing sensors."],
              [_rd("antminer-s19pro-bm1398:TEMP-I2C#0", "SDA / SCL idle level (community)",
                   "Both lines rest high at the sensor rail when the board is powered and idle; confirm with a scope if the multimeter shows a sag. No verified voltage or resistor value.",
                   [("dcentral_s19_temp", "I2C bus probe step (lead)")]),
               _rd("antminer-s19pro-bm1398:TEMP-I2C#1", "Address pins (IC datasheets)",
                   "A2/A1/A0 on each sensor are tied to ground or the supply and must not float; together they give each sensor its address in 0x48-0x4F. Two inlet-side sensors are reported at 0x48 and 0x49 (Peak Asic); addresses differ between revisions.",
                   [("ds_lm75a", "slave address"), ("ds_tmp75", "address table"), ("peakasic_fix_v3", "addresses of the two inlet sensors")])],
              [("zeus_s19pro_temp", "PIC controls the sensors through pins 1 and 2"), ("peakasic_fix_v3", "replacement board attaches to the PIC"), ("ds_lm75a", "pinning")])
    b["test_points"].insert(next(i for i, x in enumerate(b["test_points"]) if x["id"] == "antminer-s19pro-bm1398:TEMP") + 1, bus)
    for sid in ("ds_lm75a", "ds_tmp75", "zeus_s19pro_temp", "zeus_s19_chips", "zeus_s19pro_temphigh", "dcentral_s19_temp", "dcentral_parts", "peakasic_fix_v3"):
        if sid not in b["sources"]:
            b["sources"].append(sid)

    # ---- S19j Pro ----
    b = boards["antminer-s19jpro-bm1362"]
    b["test_points"].append(_tp(
        "antminer-s19jpro-bm1362:TEMP", "Temperature sensors U5, U7, U8, U9 (four-sensor revisions)",
        "Back of the hashboard; the two at the air inlet corrode first. The BHB42611 revision has only two sensors and its designators are not published.",
        "Designators come from a page hosting the S19j Pro repair guide, not from a second source; confirm on your board. No-PIC boards on an Amlogic control board are read over the control board's own I2C bus.",
        ["Fixture log names the failing sensor: clean it and its resistors with board-wash fluid, then check its bus supply and VCC; replace the sensor if either is bad (Zeus).",
         "Sensor error with a healthy sensor: check the bus, the data cable and the PIC."],
        [_part("antminer-s19jpro-bm1362:TEMP#0", [("zeus_s19jpro_temphigh", "four sensors, inlet pair corrodes"), ("zeus_lm75a_swap", "LM75A replacement on an S19j Pro")]),
         _supply("antminer-s19jpro-bm1362:TEMP#1"),
         _rd("antminer-s19jpro-bm1362:TEMP#2", "No-PIC board on an Amlogic control board (community)",
             "Two sensors per board, labelled TMP75 by the open-source tool, read directly over the control board's I2C bus. Observed addresses by slot: slot 0 0x48 and 0x4C, slot 1 0x4D and 0x49, slot 2 0x4E and 0x4A. One author's finding for one control-board type.",
             [("skot_amlogic_tools", "hashboard sensor and EEPROM bus")])],
        [("zeus_s19jpro_temphigh", "fault article"), ("zeus_s19jpro_guide_copy", "sensor designators only"), ("zeus_lm75a_swap", "replacement steps"), ("skot_amlogic_tools", "no-PIC bus map")]))
    for sid in ("ds_lm75a", "ds_tmp75", "zeus_s19jpro_temphigh", "zeus_s19jpro_guide_copy", "zeus_lm75a_swap", "skot_amlogic_tools"):
        if sid not in b["sources"]:
            b["sources"].append(sid)

    # ---- S19 ----
    b = boards["antminer-s19-bm1398"]
    b["test_points"].append(_tp(
        "antminer-s19-bm1398:TEMP", "Temperature sensors U4, U6, U7, U8 (back of the board)",
        "Back of the hashboard. Four sensors; the designators are given by a page hosting the S19 repair guide and by D-Central's parts table.",
        "Designators vary by board revision; confirm on your board.",
        ["Fixture log names the failing sensor: clean and reflow it and its resistors, check its supply and the bus, then replace it."],
        [_part("antminer-s19-bm1398:TEMP#0", [("zeus_s19_chips", "four LM75A sensors on the back of the board")]), _supply("antminer-s19-bm1398:TEMP#1")],
        [("zeus_s19_chips", "LM75A"), ("zeus_s19_guide_copy", "sensor designators only"), ("dcentral_parts", "S19 sensor designators")]))
    for sid in ("ds_lm75a", "ds_tmp75", "zeus_s19_chips", "zeus_s19_guide_copy", "dcentral_parts", "peakasic_fix_v3"):
        if sid not in b["sources"]:
            b["sources"].append(sid)

    data["conflicts"].append({
        "id": "s19-sensor-address", "topic": "S19 family: temperature sensor I2C addresses", "boards": ["antminer-s19pro-bm1398", "antminer-s19jpro-bm1362", "antminer-s19-bm1398"],
        "values": [{"origin": "community", "text": "The two sensors nearest the fan intake answer at 0x48 and 0x49 on the S19, S19 Pro and S19j Pro (Peak Asic)", "source_id": "peakasic_fix_v3", "hidden": False},
                   {"origin": "community", "text": "No-PIC S19j Pro on an Amlogic board: slot 0 0x48/0x4C, slot 1 0x4D/0x49, slot 2 0x4E/0x4A (open-source tool)", "source_id": "skot_amlogic_tools", "hidden": False},
                   {"origin": "community", "text": "LM75A and TMP75: any address 0x48-0x4F, chosen by the A2/A1/A0 pins (datasheets). Scan the whole range", "source_id": "ds_lm75a", "hidden": False}]})
    data["no_public_data"].append({
        "board": "Antminer S19 XP / S19k Pro / S19+ / S19a hashboards",
        "status": "no test-point table loaded. Sensor-circuit notes only (two sensors on the XP and k Pro; four on the S19+ and S19a): see the Repair library. No public source gives designators for the XP or k Pro sensors",
        "app_device_types": ["antminer"]})
    return data

"""v1.19.1: the Revolve Labs section of the Repair library (https://www.revolvelabs.ai/repairs/resources).

Revolve Labs publishes a catalogue of downloadable resources per miner model (user guides, repair guides, error-code and log guides,
firmware, recovery images, PIC and EEPROM files, schematics, test jigs, API documents, tools). It has no articles of its own. The files
are the manufacturers' documents (Bitmain, MicroBT, Canaan, ElphaPex) and the site shows no terms of use, only "All rights reserved",
so this module keeps everything in Swarm Hub's own words: short summaries and process steps that point back to the linked document.
Source ids ``rv_<first 10 characters of the file id>`` and ``rvm_<n>`` resolve through ``nk_repairkb_index`` (generated); every link is
labelled Revolve Labs. Antminer / Bitmain voltages and resistances are not copied (``nk_tpconfig.BITMAIN_VALUES`` stays off); values from
non-Bitmain documents are marked "community" with their source.
"""
from __future__ import annotations

from typing import Any, Optional

import nk_repairkb_index

PUBLISHER = "Revolve Labs"
HOST_PAGE = "https://www.revolvelabs.ai/repairs/resources"
SOURCES: dict[str, dict[str, str]] = {
    "rv_resources": {"title": "Revolve Labs: repair resources (all models)", "url": HOST_PAGE, "kind": "index", "publisher": PUBLISHER},
}


def _rid(file_id: str) -> str:
    return "rv_" + file_id[:10]


# the published files this module summarises (public file ids from the Revolve Labs listing)
ERR = _rid("1H76J_pWGa8Q7Si09_-owKDnobi6SfOw-")      # MicroBT error-code guide
LOG = _rid("1dUc1FGqZiKqmgl7IAzdpRD2XuvF1Uv-7")      # Canaan miner-log guide
PSU = _rid("1e7Xt_cDcZHg0wIkGB0l0yS7otA0A-zNe")      # Canaan PSU repair guide
DIS = _rid("1PvOBbsQm7mExEWmltkm_ZTKFQ_7o0TjT")      # Canaan disassembly guide
BUDDY = _rid("1xJB4jKvRQawsy7NLfXMUFTFhwKghevtZ")    # Canaan fault-inspection tool (zip)
WMMAN = _rid("1Fmp2xM8KyvEZp05xePrfeFzcokb0ZxN4")    # MicroBT product manual
WMHYD = _rid("15RW0j_62Q18ubFwclm3BW0ApZJKv-KF5")    # MicroBT hydro cooling guide
WMTOOL = _rid("1ZVDrKmCout5RxFIsdhWsFxwldveGyn5b")   # WhatsMiner Tool user guide
WMAPI = _rid("1oaP7BLONFEpS7wR1y4coXiA_OTIo0Dy4")    # WhatsMiner API document
AV1346 = _rid("1a6Uc1AcajDkfcxjrvOILExCyk1KANz3k")   # Avalon A1346 / A1366 user guide
DG1 = _rid("1tPE3IWKUPniUvM6mwfasjsT92Bwiq5wU")      # ElphaPex DG1 user guide
DG1P = _rid("15AivaUgs2FR772-FuBUI2NSft1ST1yNS")     # ElphaPex DG1+ user guide
S21IMM = _rid("1hb1gv2jJhqrCKVQ_EtN0pfg43FViE4ZV")   # Antminer S21 Immersion user guide
RG_S19 = _rid("1J5ps6r259qkwuw_Ei0MpiOPqVMi7aqTr")
RG_S19PRO = _rid("1wUnSD_LlEICwtWPcCFKuMu6IzOGeyX6N")
RG_S19J = _rid("1YAXV5EWSyNG3e284vJ1GSMThJzsBqt6D")
RG_S19XP = _rid("1BQoVu-QDRD2Td57T9jSSBDnz881_iQh1")
RG_S17 = _rid("1xDy5nky05TahRBBvR1sRIId4W7N7DV9Q")
RG_S17P = _rid("1Mqv7BWf3oNr5MKvrN9LpBwSzYcFIw65O")
RG_S15 = _rid("19mslIi_VEgFynWYz7s4kb1xvJGej-Hn6")
RG_S11 = _rid("1xY9Yzqnar0oFmqYPlgykG3zVabl7Eg8L")
RG_S9 = _rid("15e68teKkOM_VevfienWMv380DyGC3hhY")
RG_S9K = _rid("1uJbAwNZZLh9hv3Lba1WAqqNAgTTLb4uk")
RG_S9HYD = _rid("1pxvTedcqcmgQEOSWAKn5Fe_I0yglXcRk")
RG_T9 = _rid("1w4AnjKk0iT04aHsZazdpCIlzIzdfvitd")
RG_L3 = _rid("13t2e_EkTAUekRcfHMg8JynGOpGWAn6hV")
RG_D3 = _rid("1iiKoAk-gXqU1MBfUaEYekIfjdleSkksr")
RG_Z11 = _rid("18_U_xvDFPS2G-WuljSTY1oybp_w-wVOG")

_BY_ID = {a["id"]: a for a in nk_repairkb_index.ARTICLES if a["id"].startswith("rv")}


def _listing(*words: str) -> str:
    """Id of the first generated resource listing whose title has all the words (e.g. the Teraflux AT1500 page)."""
    for a in nk_repairkb_index.ARTICLES:
        if a["id"].startswith("rvm_") and all(w.lower() in a["title"].lower() for w in words):
            return a["id"]
    raise KeyError(words)


def _s(symptom: str, causes: list[str], steps: list[str], codes: Optional[list[str]] = None) -> dict[str, Any]:
    return {"symptom": symptom, "causes": causes, "steps": steps, "codes": codes or []}


def _f(item: str, value: str, src: str) -> dict[str, str]:
    return {"item": item, "value": value, "source": src, "confidence": "community"}


def _c(brand: str, code: str, meaning: str, action: str, family: str, src: str) -> dict[str, str]:
    return {"brand": brand, "code": code, "meaning": meaning, "action": action, "family": family, "source": src}


SAFETY_BOARD = [
    "Unplug the PSU and wait for the capacitors to discharge before resistance or diode-mode checks.",
    "Keep a fan on the board while it is powered on a test fixture.",
]
SAFETY_COOLANT = [
    "Shut the miner and the pump down and let pressure fall before opening any coolant joint.",
    "Keep coolant away from the PSU and control board; dry any spill before powering up.",
]

# ---------------------------------------------------------------------------------------------------------------------------
# inventory of what the Revolve Labs resources page holds (counted when it was crawled, 2026-12-14)
# ---------------------------------------------------------------------------------------------------------------------------
INVENTORY: dict[str, Any] = {
    "crawled": "2026-12-14", "pages": 21, "model_sections": 202, "file_rows": 1438, "downloadable": 1138, "premium_locked": 150, "coming_soon": 150,
    "file_types": {"Firmware": 285, "User Guide": 225, "Firmware Recovery": 169, "API Documentation": 144, "Management Tool": 108, "PIC": 87,
                   "Repair Guide": 86, "Troubleshooting": 75, "EEPROM": 61, "Schematic": 58, "Bill of Materials": 38, "Test Jig": 38,
                   "Product Manual": 30, "HD Photos": 28, "Diagram": 6},
    "unique_guides": 141,
    "brands": ["Antminer (S1 to S21 XP and S21 Immersion; L, D, Z, KS, KA, E, K, A, B, C, U, X series)", "Whatsminer (M10, M20 to M66, D1)",
               "AvalonMiner (A741 to A1466)", "Teraflux (AT1500, AT2880)", "ElphaPex (DG1, DG1+)"],
    "terms": "No terms-of-use page is published (the privacy page mentions one). The footer says all rights reserved; the intro invites people to use the "
             "information. Most hosted documents belong to the manufacturers, so Swarm Hub links them and writes its own summaries.",
    "note": "The resources page is a catalogue of files, not articles: Swarm Hub indexes each model's listing and every published guide, and adds "
            "its own summaries where the guides hold process knowledge. Firmware, PIC, EEPROM, schematic and test-jig files are listed but not summarised.",
}

# ---------------------------------------------------------------------------------------------------------------------------
# new families
# ---------------------------------------------------------------------------------------------------------------------------
FAMILIES: list[dict[str, Any]] = [
    {"id": "auradine-teraflux", "brand": "Auradine", "name": "Auradine Teraflux AT1500 / AT2880", "kind": "hashboard", "models": ["AT1500", "AT2880"],
     "match": r"teraflux|auradine|\bat1500\b|\bat2880\b", "bitmain": False,
     "overview": "Auradine's Teraflux air-cooled SHA-256 miners. Revolve Labs lists both models, but only with a bill-of-materials entry that is locked, "
                 "so there is no public troubleshooting material to summarise here. The steps below are general ones that apply to any ASIC miner.",
     "facts": [], "signal_flow": [],
     "workflow": ["Read the miner's own web page or log first: note which boards are reported, any temperature or power message and the pool state.",
                  "Check the mains feed, the power cords and the fans before anything inside the case.",
                  "Compare the network cable, port and pool settings with a miner that works.",
                  "If a board or the PSU is the likely fault, stop and use the vendor's service route: no public repair guide is linked for these models."],
     "symptoms": [_s("Miner does not hash, or a board is missing", ["power feed or cords", "network or pool settings", "a failed board or PSU"],
                     ["Check power and network first, then read the miner's log for the board that is missing, then contact the seller or the maker."])],
     "links": ["rv_resources", _listing("AT1500"), _listing("AT2880")], "safety": SAFETY_BOARD, "app_types": [], "topics": [],
     "gaps": ["No public repair or troubleshooting document is linked for Teraflux on Revolve Labs (only locked bill-of-materials entries)."]},
    {"id": "whatsminer-immersion", "brand": "Whatsminer", "name": "Whatsminer immersion-cooled (M36S / M36S+ / M36S++)", "kind": "hashboard",
     "models": ["M36S", "M36S+", "M36S++"], "match": r"\bm36s?\+{0,2}(?![a-z0-9])|whatsminer.{0,20}immersion|immersion.{0,20}whatsminer", "bitmain": False,
     "overview": "Whatsminer models made to run submerged in an insulating liquid. Most faults are about the liquid loop (flow, temperature, cleanliness) "
                 "or the usual Whatsminer power, hash-board and control-board faults; read the error code first. MicroBT's product manual states the "
                 "liquid requirements and the numbers (its figures are obscured in the public PDF, so none are copied here).",
     "facts": [], "signal_flow": [],
     "workflow": ["Read the error code on the miner page and use the Whatsminer code table (temperature, fan, hash-board and PSU codes work the same).",
                  "Check the liquid loop first: pump running, flow reaching the tank, inlet temperature inside the range in the product manual.",
                  "Check the liquid itself: clean, of the type the manual allows, free of debris and water, and not older than its service interval.",
                  "Keep the inlet temperature steady; large swings show up as temperature codes and as hash-rate changes.",
                  "Before pulling a miner out, let it drain and drip over the tank, and handle the cables and connectors dry.",
                  "For board or PSU faults, remove the miner, clean the liquid off and follow the normal Whatsminer board or PSU steps."],
     "symptoms": [_s("Temperature protection or hash rate falls", ["inlet liquid too warm", "low or blocked flow", "dirty or aged liquid"],
                     ["Check inlet temperature and flow against the product manual; clean filters; test the liquid and replace it when it fails the checks."]),
                  _s("Liquid in connectors, error on a board or the PSU", ["incomplete drying after removal", "liquid attacking a cable or seal"],
                     ["Power off, remove, clean and dry the connectors; check cable insulation for hardening or cracks before refitting."])],
     "links": [WMMAN, ERR, _listing("M36S+"), "rv_resources"],
     "safety": ["Insulating liquids can be slippery and are hard to clean from floors; use the handling guidance from the liquid's supplier.",
                "Shut down and disconnect power before lifting a miner out of the tank."],
     "app_types": ["whatsminer"], "topics": ["immersion", "coolant"],
     "gaps": ["The liquid limits in the product manual are obscured in the public PDF; read them in the original manual or ask MicroBT."]},
    {"id": "general-firmware-recovery", "brand": "General", "name": "Firmware, recovery images, PIC / EEPROM files, jigs and tools (Revolve Labs)", "kind": "general",
     "models": ["firmware", "SD recovery", "PIC", "EEPROM", "test jig", "API"],
     "match": r"\.bmu|sd(?: card)? recovery|recovery (?:image|card)|firmware recovery|\bpic (?:hex|file|firmware)|eeprom (?:file|backup)|test jig|whatsminer ?tool|api documentation", "bitmain": False,
     "overview": "Revolve Labs also lists the files you need around a repair: miner firmware, SD-card recovery images per control-board type, PIC firmware, "
                 "EEPROM files, test-jig software, schematics and bills of materials, plus API documents and management tools. Swarm Hub links the "
                 "listing for each model; this page explains what each file type is for and when to reach for it.",
     "facts": [], "signal_flow": [],
     "workflow": ["Match the file to the exact board code or control-board type before downloading; the wrong image can leave a board unusable.",
                  "Firmware upgrade packages go through the miner's own update page; keep the current settings option unless you want a factory reset.",
                  "A recovery image is written to an SD card, the card is inserted, the control board is booted from it and the card is removed when the miner reports success.",
                  "PIC firmware is flashed with a programmer and the vendor's development tool; it sets how the board's supply and sensors behave, so flash only the file for that board code.",
                  "EEPROM files describe one board's chips and settings; back up the board's own EEPROM before changing anything, and use a file only from the same board type.",
                  "Test-jig software and its upgrades go with the jig and board code; update the jig software before concluding a board is bad.",
                  "API documents describe the miner's remote commands; management tools (WhatsMiner Tool, AvalonMiner tools) scan, configure and update many miners at once."],
     "symptoms": [_s("Control board will not boot or lost its firmware", ["interrupted update", "damaged flash", "wrong image"],
                     ["Write the recovery image for that control-board type to an SD card, boot from it, wait for it to finish before removing it or power-cycling."]),
                  _s("Premium or 'coming soon' entries in the listing", ["file is locked or not yet published"], ["Use the vendor, or another published document for the same board family."])],
     "links": ["rv_resources", WMTOOL, WMAPI, BUDDY], "safety": SAFETY_BOARD, "app_types": [], "topics": ["firmware", "recovery", "pic", "eeprom"],
     "gaps": ["Firmware, recovery, PIC, EEPROM, schematic and test-jig files are listed by model but were not opened; open the listing of the exact model.",
              "About 150 entries are premium (locked) and 150 more say 'coming soon'; neither has a public link."]},
]

# ---------------------------------------------------------------------------------------------------------------------------
# additions to existing families (extra symptoms, workflow steps, facts, links, gaps)
# ---------------------------------------------------------------------------------------------------------------------------
_S19_SYMS = [
    _s("Fixture reports a chip count that is a round multiple (10, 20, 30 ...)", ["a small level-shifter board on the fixture or board", "a signal fault at the next chip in the string"],
       ["Reseat or swap the level-shifter board first, then compare the clock and data lines at the chip after the reported count with a good neighbour."]),
    _s("Pattern test fails on one chip or domain (weak nonce return)", ["weak chip", "poor return path"],
       ["Swap the weak chip with a chip from a good domain: if the fault moves with the chip, replace it; if it stays, look at the signal path."]),
    _s("Fixed 'ASIC NG' at the same chip position", ["damaged series part on clock, command or output line", "bad solder joint"],
       ["Check the small series resistors on the clock, command-input and output lines at that chip, then reflow."]),
    _s("Serial log never finishes while scanning", ["a chip that holds the return line", "open or shorted return path"],
       ["Work along the chain: connect the return line to the domain's logic rail one chip at a time to find where the log stops, then inspect that chip."]),
    _s("Whole board or whole machine: missing chain, 1/3 or 2/3 of the hash rate, or hash rate gone after a few minutes",
       ["loose or damaged data cable", "a chain with a broken return signal", "heat building up"],
       ["Swap cable and port; run the board with the fan high and the frequency lower to see if heat is the trigger; if it still stalls, look for the broken return signal along the chain."]),
]
_S9_SYMS = [
    _s("Cooling fins shifted or fallen, or touching across domains", ["mechanical damage during handling", "fins bridging two domains"],
       ["Reseat or replace the fins; check that no fin touches two domains before powering up."]),
    _s("One domain's resistance or voltage is out of balance with the others", ["clock or reset line fault", "shorted LDO"],
       ["Compare the domains with each other (not with a book value); suspect the clock and reset lines first; find a shorted LDO by splitting the chain."]),
    _s("Board shows 'J:4' or a temperature-position error on the fixture", ["sensor position not stored"], ["Retest the board on the fixture so the position is stored."]),
]
MERGE: dict[str, dict[str, Any]] = {
    "antminer-s19": {"symptoms": _S19_SYMS, "links": [RG_S19, RG_S19PRO], "workflow": [
        "Use the fixture's test modes in order: chip detection, then the function test, then the full test; fix what the first one reports before moving on."]},
    "antminer-s19j": {"symptoms": _S19_SYMS, "links": [RG_S19J]},
    "antminer-s19xp": {"symptoms": _S19_SYMS, "links": [RG_S19XP]},
    "antminer-s17": {"symptoms": _S19_SYMS, "links": [RG_S17, RG_S17P]},
    "antminer-s11-s15": {"symptoms": _S19_SYMS, "links": [RG_S11, RG_S15]},
    "antminer-s9": {"symptoms": _S9_SYMS + _S19_SYMS[:2], "links": [RG_S9, RG_S9K, RG_S9HYD, RG_T9], "workflow": [
        "S9 Hydro boards are repaired like the T9+ board; fit fans while the cold plate is off the board so it can be tested."]},
    "antminer-l3": {"links": [RG_L3]}, "antminer-d3-dr5": {"links": [RG_D3]}, "antminer-z": {"links": [RG_Z11]},
    "antminer-control-board": {
        "symptoms": [_s("Control board bricked after an SD-card recovery", ["power removed while the one-time programming step was running", "SoC locked to a series"],
                        ["After recovery, wait about half a minute after repowering before touching anything. A board interrupted during that step needs a new main SoC; "
                         "a locked SoC cannot be moved to another series, and a replacement SoC cannot be reused elsewhere."])],
        "links": ["rv_resources"]},
    "antminer-hydro": {"links": [S21IMM, _listing("S21 Immersion")], "gaps": [
        "The S21 Immersion manual publishes the inlet-oil temperature range and flow; those figures are Bitmain's and stay in the linked manual."]},
    "general-repair-tools": {"workflow": [
        "Fixture first: when a board's result looks odd, re-run it after swapping the cable, the level-shifter board and the fixture port before touching the board."]},
    "whatsminer-hydro": {
        "facts": [
            _f("Main-line filter", "mesh finer than 100, plus a 10 micron side filter is recommended", WMHYD),
            _f("Loop components rated for", "85 C or more", WMHYD),
            _f("Flush water before connecting racks", "deionised, conductivity 5 microsiemens/cm or less; flush for at most 8 hours, then drain fully before filling coolant", WMHYD),
            _f("Pressure relief valve", "4 bar safety valve on the loop; inlet pressure above 400 kPa cannot be relieved without it", WMHYD),
            _f("Drain when idle", "drain a miner that is stored or shipped for more than 2 hours", WMHYD),
        ],
        "workflow": [
            "Before power-up confirm the loop is circulating and the air has been purged; air in the pump is a common cause of damage.",
            "Fit and seat the quick connectors fully (tug the hose to check); a half-seated connector leaks and also disables the over-temperature safeguard.",
            "Bring miners onto the loop one at a time, so the system is not suddenly starved of water and does not pull in air.",
            "Check for condensation before power-up when a cold miner is moved into a warm room; dry it by gentle warming first.",
            "After removing a miner from the loop, drain it by pushing air through one connector so no liquid is left in the cold plate."],
        "symptoms": [_s("Temperature protection, pump noise or low flow after adding miners", ["air in the loop", "loop short of water", "blocked cold plate from debris or corrosion"],
                        ["Purge air with the high-point valves, check the make-up water device, clean the filters and flush the loop; check pump material (stainless is recommended)."]),
                     _s("Leak at a connector or over-temperature with no loop fault", ["half-seated quick connector"], ["Seat the connector fully, dry the area and inspect the board for liquid damage before powering."])],
        "links": [WMHYD, WMMAN]},
    "whatsminer-m2x-m3x": {"links": [ERR, WMTOOL, WMAPI], "workflow": [
        "A green and red LED flashing alternately means an alarm: read the error code on the miner page or in WhatsMiner Tool, then use the code table."]},
    "whatsminer-m34-m5x": {"links": [ERR, WMMAN]},
    "whatsminer-control-board": {"links": [ERR, WMTOOL, WMAPI]},
    "whatsminer-psu": {"links": [ERR]},
    "whatsminer-legacy": {"links": [ERR]},
    "elphapex-dg1": {
        "facts": [
            _f("Operating ambient", "0 to 40 C; above about 900 m the maximum drops 1 C per 300 m (to 2000 m)", DG1),
            _f("Power inputs", "two cords must both be connected, about 10 A typical per cord", DG1),
            _f("Outlet temperature protection", "mining stops when the outlet reaches 85 C", DG1),
            _f("Firmware files", "web update accepts .img or .zip packages", DG1)],
        "workflow": ["Use both power cords at the same time; one cord is not enough to run the server.",
                     "On the dashboard, compare the chip count and board temperatures: an outlet reaching its limit stops mining, so check airflow and ambient first."],
        "links": [DG1, DG1P, _listing("DG1+")]},
    "avalon-a13-a15": {
        "facts": [_f("Maximum chip temperature (TMax)", "should stay below 105 C", AV1346),
                  _f("PS item 1 (status code)", "0 means normal, any other value means a power fault", AV1346)],
        "workflow": ["Read the miner's status page: state should say working; 'overheat' means look at ambient temperature and airflow first.",
                     "If the network or pool is unstable, check DHCP, the cable and the pool address, or try another pool; reset to defaults if the page is unreachable."],
        "links": [AV1346]},
    "avalon-a10-a12": {
        "links": [LOG, DIS, BUDDY], "workflow": [
            "Read the log fields in this order: BOOTBY (why it last restarted), NETFAIL (pool drops), PS (power), ECHU / ECMM (board and controller), then MH / DH / CRC (errors).",
            "To open an A-series case: switch off, disconnect fans 3 and 4, remove the lid screws and lid, unplug the hash-board and controller links, then the PSU, temperature and fan connectors; wear anti-static gear throughout.",
            "AvalonBuddy is a vendor fault-inspection tool distributed as a zip; Swarm Hub only links it and does not run it."],
        "symptoms": [_s("Miner keeps restarting", ["overheating", "pool or network drops", "no hash rate for several minutes", "low hash rate"],
                        ["Read BOOTBY: it names the last restart reason (power-on, overheat, network failure, web or API request, no shares, low hash rate, soft reboot); fix the named cause."]),
                     _s("PS field shows all zeros", ["control board cannot talk to the PSU"], ["Check the PSU control cable and connector, then the PSU; the control board may be at fault if the cable is good."]),
                     _s("CRC count climbs steadily", ["communication errors on the board link"], ["Reseat or replace the board cable; test the board on another slot."])],
        "facts": [_f("ECHU normal values", "0 or 512 is normal; 513 abnormal; 128 overheated", LOG),
                  _f("DH (error rate) normal range", "about 0.6 to 1.6 %", LOG),
                  _f("MH (per-board errors) normal", "below 0.02 %", LOG),
                  _f("PS item 5 (power to boards)", "normal about 3000 to 3200 as logged", LOG)]},
    "avalon-psu": {
        "links": [PSU, DIS], "workflow": [
            "Always power a suspect PSU first through a protective switch: an air switch with a 220 V lamp in series limits current so a fault does not blow up.",
            "Enable the main stage for the no-load test by bridging the enable pins on the output side's header (per the PSU manual), then measure the output at the terminals.",
            "Output about 11.9 V or higher with no load: the hardware is probably fine, test it on a miner; lower: work through the stages below.",
            "Stages in order: input and fuse, PFC bulk-capacitor voltage (should sit near 390 V), the 12-14 V auxiliary rail, the main output switches, the output cap bank, then the small controller board and fan.",
            "If no hash rate, low hash or odd PS data persists with the PSU hardware good, suspect the PSU's controller side: the data lines, the small MCU board and its program.",
            "Replace parts with the same model and specification, wear an anti-static strap, and log the PSU's serial number, symptom, cause and fix."],
        "symptoms": [_s("No output, PFC bulk voltage low", ["input stage or PFC section fault", "bulk capacitor failure"], ["Check the input switch, fuse and PFC parts; measure bulk voltage, which should be near 390 V."]),
                     _s("No output, bulk voltage normal", ["auxiliary rail missing", "output switches shorted", "driver chip fault"], ["Check the auxiliary rail, then each output switch for short circuits, then the driver circuit."]),
                     _s("High ripple on the output", ["aged output capacitors"], ["Measure and replace the capacitors on the main output bank."]),
                     _s("PSU reports fail or does not talk to the control board", ["data line fault", "controller board program lost"], ["Check the 6-pin cable and its order, the data and clock lines to ground, then the controller chips and supply."]),
                     _s("No output with no sign of a fault", ["fan seized or corroded", "on/off switch", "damaged output cable"], ["Try the fan, switch and output cable before opening the PSU further."])],
        "facts": [_f("No-load output test", "12 V rail at or above 11.9 V after enabling = hardware OK", PSU),
                  _f("PFC bulk capacitor", "about 390 V (manual gives 380 to 420 V in places)", PSU),
                  _f("Soldering iron", "about 380 to 420 C", PSU)]},
}

# ---------------------------------------------------------------------------------------------------------------------------
# new fault codes
# ---------------------------------------------------------------------------------------------------------------------------
FAULT_CODES: list[dict[str, str]] = [
    _c("Whatsminer", "326", "Liquid-cooling temperature sensor communication error", "The guide says replace the power supply; confirm with the PSU codes first.", "whatsminer-m34-m5x", ERR),
    _c("Whatsminer", "329", "Control-board temperature sensor communication error", "Same advice as 326: check PSU and its link, then the control board.", "whatsminer-m34-m5x", ERR),
    _c("Whatsminer", "5030-5032", "Large spread between the hottest and coolest chip on one hash board (SM0-SM2)", "Check airflow, fans and the heat-sink contact on that board.", "whatsminer-m34-m5x", ERR),
    _c("Whatsminer", "5040-5042", "Large gap between this board's hottest chip and the others", "Check cooling, then test the board's temperature sensing.", "whatsminer-m34-m5x", ERR),
    _c("Whatsminer", "5050-5052", "Chip temperature protection on a board", "Check ambient temperature, fans, filters and airflow.", "whatsminer-m34-m5x", ERR),
    _c("Whatsminer", "5070-5073", "Liquid velocity abnormal on a board (hydro / immersion)", "Check that the coolant flows: pump, valves, filters, quick connectors.", "whatsminer-hydro", ERR),
    _c("Whatsminer", "5080-5083", "Chip temperature calibration failed on a board", "Reset; stop the miner for a while and restart.", "whatsminer-m34-m5x", ERR),
    _c("Whatsminer", "5090", "Chip temperature calibration abnormal", "Restart, restore factory settings or check the board's cooling.", "whatsminer-m34-m5x", ERR),
    _c("Whatsminer", "5110-5112", "A board's frequency-up step timed out", "Reboot the miner.", "whatsminer-m34-m5x", ERR),
    _c("Whatsminer", "8000", "WhatsMiner Tool version is too old for the miner", "Download the newest WhatsMiner Tool.", "whatsminer-control-board", ERR),
    _c("Whatsminer", "8010", "Frequency below the expected level", "Update firmware or reset the miner.", "whatsminer-control-board", ERR),
    _c("Whatsminer", "8020", "Hash rate below the expected level", "Update firmware or reset the miner.", "whatsminer-control-board", ERR),
    _c("Whatsminer", "8400", "Unofficial or wrong firmware version installed", "Install the correct official firmware.", "whatsminer-control-board", ERR),
    _c("Whatsminer", "100001-100003", "Anti-virus signature check failed (system files illegal)", "Update to the newest firmware or re-write the SD card.", "whatsminer-control-board", ERR),
    _c("Avalon", "BOOTBY 0x01-0x05", "Last restart reason: power-on or unknown (1), overheat (2), network failure (3), web request (4), API request (5)", "Fix the named cause: power, cooling, network or the admin request.", "avalon-a10-a12", LOG),
    _c("Avalon", "BOOTBY 0x11 / 0x12 / 0x21", "Last restart reason: no shares for five minutes (0x11), hash rate under about 70 % (0x12), soft reboot (0x21)", "Check the pool link, then the boards and PSU for the hash-rate loss.", "avalon-a10-a12", LOG),
    _c("Avalon", "POWS[1] / HASHS[1] / POOLS[1]", "Status flags: power supply, hash boards or pool connection reported faulty", "Open the matching section of the log (PS, ECHU / ECMM, NETFAIL) to find the cause.", "avalon-a10-a12", LOG),
]


def register(sources: dict[str, dict[str, str]]) -> None:
    """Add the Revolve Labs sources: the index entries (generated) with their own publisher label, and the root listing."""
    for a in nk_repairkb_index.ARTICLES:
        if a["id"].startswith("rv"):
            sources.setdefault(a["id"], {"title": a["title"], "url": a["url"], "kind": a["kind"], "publisher": a.get("publisher", PUBLISHER)})
    for sid, s in SOURCES.items():
        sources.setdefault(sid, dict(s))


def apply(families: list[dict[str, Any]]) -> None:
    """Merge MERGE into existing families (without duplicates) and append the new ones."""
    by_id = {f["id"]: f for f in families}
    for fid, add in MERGE.items():
        f = by_id[fid]
        for key in ("symptoms", "workflow", "facts", "gaps"):
            have = {x["symptom"] if key == "symptoms" else (x["item"] if key == "facts" else x) for x in f.get(key, [])}
            for x in add.get(key, []):
                k = x["symptom"] if key == "symptoms" else (x["item"] if key == "facts" else x)
                if k not in have:
                    f.setdefault(key, []).append(x)
        for sid in add.get("links", []):
            if sid not in f["links"]:
                f["links"].append(sid)
    for nf in FAMILIES:
        families.append(dict(nf))

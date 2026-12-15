"""v1.19.1: built-in repair & troubleshooting library (Antminer, Whatsminer, IceRiver, ElphaPex, Avalon, Innosilicon,
Lucky Miner and their power supplies).

All wording here is Swarm Hub's own: architecture summaries, fault-isolation workflows, symptom -> cause tables and
fault-code meanings are written from the facts in public repair references, chiefly Zeus Mining's free repair library
(zeusbtc.com). Nothing is copied verbatim; no tables, images, diagrams or PDFs are bundled. Each family links to the
Zeus Mining page with the full manual and diagrams (every link was checked to load).

Values policy (same rules as the board test-point tables):
- Antminer (Bitmain) families: structure only (chip model / count / domains, signal order). No voltages or resistances
  taken from Bitmain's guides while ``nk_tpconfig.BITMAIN_VALUES`` is off; those live in the linked guide.
- Other brands: a few nominal reference values, each labelled ``community`` with its source; they are guides for
  comparison with a known-good board, not pass/fail limits.
- Fault codes are short meanings and actions in our own words.
"""
from __future__ import annotations

import re
from typing import Any, Iterable, Optional

import nk_repairkb_index
import nk_repairkb_more
import nk_repairkb_revolve
import nk_s19sensor

KB_VERSION = 1
Z = "https://www.zeusbtc.com"
PUBLISHER = "Zeus Mining (zeusbtc.com)"

# ---------------------------------------------------------------------------
# reference links (each one loaded with HTTP 200 when this library was written, 2026-12-12)
# ---------------------------------------------------------------------------
SOURCES: dict[str, dict[str, str]] = {
    "z_manuals": {"title": "Zeus Mining: ASIC miner manuals index", "url": Z + "/Support-Manuals.asp", "kind": "index"},
    "z_trouble": {"title": "Zeus Mining: ASIC miner troubleshooting articles", "url": Z + "/asic-miner-troubleshooting/", "kind": "index"},
    "z_trouble_antminer": {"title": "Zeus Mining: Antminer troubleshooting", "url": Z + "/asic-miner-troubleshooting/antminer/", "kind": "index"},
    "z_trouble_whatsminer": {"title": "Zeus Mining: Whatsminer troubleshooting", "url": Z + "/asic-miner-troubleshooting/whatsminer/", "kind": "index"},
    "z_trouble_avalon": {"title": "Zeus Mining: Avalon troubleshooting", "url": Z + "/asic-miner-troubleshooting/avalon/", "kind": "index"},
    "z_trouble_iceriver": {"title": "Zeus Mining: IceRiver troubleshooting", "url": Z + "/asic-miner-troubleshooting/iceriver/", "kind": "index"},
    "z_trouble_lucky": {"title": "Zeus Mining: Lucky Miner troubleshooting", "url": Z + "/asic-miner-troubleshooting/lucky-miner/", "kind": "index"},
    "z_maint": {"title": "Zeus Mining: maintenance & operation", "url": Z + "/maintenance-and-operation/", "kind": "index"},
    "z_tools": {"title": "Zeus Mining: tools download", "url": Z + "/tools-download/", "kind": "index"},
    "z_firmware": {"title": "Zeus Mining: firmware download", "url": Z + "/firmware-download/", "kind": "index"},
    # Antminer hash boards
    "am_s19": {"title": "Antminer S19 hash board repair guide", "url": Z + "/manuals/Antminer-S19-Hash-Board-Repair-Guide.asp", "kind": "manual"},
    "am_s19pro": {"title": "Antminer S19 Pro hash board repair guide", "url": Z + "/manuals/Antminer-S19-Pro-Hash-Board-Repair-Guide.asp", "kind": "manual"},
    "am_s19plus": {"title": "Antminer S19+ hash board repair guide", "url": Z + "/manuals/3529-antminer-s19-plus-hash-board-repair-guide", "kind": "manual"},
    "am_s19jpro": {"title": "Antminer S19j Pro hash board repair guide", "url": Z + "/manuals/3530-antminer-s19j-pro-hash-board-repair-guide", "kind": "manual"},
    "am_s19jpro_42611": {"title": "Antminer S19j Pro (BHB42611) hash board repair guide", "url": Z + "/manuals/4909-antminer-s19j-pro-bhb42611-hash-board-repair-guide", "kind": "manual"},
    "am_s19xp": {"title": "Antminer S19 XP hash board repair guide", "url": Z + "/manuals/4675-antminer-s19-xp-hash-board-repair-guide", "kind": "manual"},
    "am_s19kpro": {"title": "Antminer S19k Pro (BHB56902) hash board repair guide", "url": Z + "/manuals/4961-antminer-s19k-pro-bhb56902-hash-board-repair-guide", "kind": "manual"},
    "am_s21": {"title": "Antminer S21 / T21 hash board repair guide", "url": Z + "/manuals/5042-antminer-s21-t21-hash-board-repair-guide", "kind": "manual"},
    "am_s21pro": {"title": "Antminer S21 Pro hash board repair guide", "url": Z + "/manuals/5557-antminer-s21-pro-hash-board-repair-guide", "kind": "manual"},
    "am_s21xp": {"title": "Antminer S21 XP (A3HB70501) hash board repair guide", "url": Z + "/manuals/5773-antminer-s21-xp-a3hb70501-hash-board-repair-guide", "kind": "manual"},
    "am_s21hyd": {"title": "Antminer S21 Hydro hash board repair guide", "url": Z + "/manuals/5538-antminer-s21-hydro-hash-board-repair-guide", "kind": "manual"},
    "am_l7": {"title": "Antminer L7 hash board repair guide", "url": Z + "/manuals/3654-antminer-l7-hash-board-repair-guide", "kind": "manual"},
    "am_l9": {"title": "Antminer L9 hash board repair guide", "url": Z + "/manuals/5618-antminer-l9-hash-board-repair-guide", "kind": "manual"},
    "am_d7": {"title": "Antminer D7 hash board repair guide", "url": Z + "/manuals/3665-antminer-d7-hash-board-repair-guide", "kind": "manual"},
    "am_ka3": {"title": "Antminer HS3 / KA3 hash board repair guide", "url": Z + "/manuals/4849-antminer-hs3-ka3-hash-board-repair-guide", "kind": "manual"},
    # Antminer articles
    "am_klog19": {"title": "Antminer 19 series: common kernel-log problems", "url": Z + "/articles/asic-miner-troubleshooting/2290-19-series-common-problems-and-solutions-for-miners-kernel-logs", "kind": "article"},
    "am_0asic": {"title": "Antminer S19 Pro: chain only finds 0 ASIC", "url": Z + "/articles/asic-miner-troubleshooting/3153-antminer-s19-pro-chain-0-only-find-0-asic-s19-pro-kernel-log", "kind": "article"},
    "am_eeprom": {"title": "Antminer S19 Pro: EEPROM error", "url": Z + "/articles/asic-miner-troubleshooting/3556-antminer-s19-pro-eeprom-error-s19-pro-kernel-log", "kind": "article"},
    "am_pic": {"title": "Antminer S19j Pro: pic_disable_dc_dc_common failed", "url": Z + "/articles/asic-miner-troubleshooting/4297-antminer-s19j-pro-pic-disable-dc-dc-common-failed-s19j-pro-kernel-log", "kind": "article"},
    "am_crc": {"title": "Antminer S19j Pro: nonce CRC error", "url": Z + "/articles/asic-miner-troubleshooting/4296-antminer-s19j-pro-nonce-crc-error-s19j-pro-kernel-log", "kind": "article"},
    "am_pwrver": {"title": "Antminer S19 Pro: get power type version failed", "url": Z + "/articles/asic-miner-troubleshooting/3555-antminer-s19-pro-get-power-type-version-failed-s19-pro-kernel-log", "kind": "article"},
    "am_volt": {"title": "Antminer S19j: power voltage can not meet the target", "url": Z + "/articles/asic-miner-troubleshooting/3173-antminer-s19j-power-voltage-can-not-meet-the-target-s19j-kernel-log", "kind": "article"},
    "am_s21chips": {"title": "Antminer S21: not finding all ASIC chips", "url": Z + "/articles/asic-miner-troubleshooting/5767-how-to-repair-the-antminer-s21-not-finding-all-asic-chips-issue", "kind": "article"},
    "am_s21hot": {"title": "Antminer S21: overheating fault", "url": Z + "/articles/asic-miner-troubleshooting/5687-antminer-s21-overheating-fault-solution", "kind": "article"},
    "am_t21psu": {"title": "Antminer T21: power supply version read failure", "url": Z + "/articles/asic-miner-troubleshooting/5693-antminer-t21-power-supply-version-read-failure-troubleshooting", "kind": "article"},
    "am_l7psu": {"title": "Antminer L7: PSU output voltage troubleshooting", "url": Z + "/articles/asic-miner-troubleshooting/5653-antminer-l7-psu-output-voltage-troubleshooting", "kind": "article"},
    "am_ks3": {"title": "Antminer KS3: ASIC number less than design", "url": Z + "/articles/asic-miner-troubleshooting/5750-troubleshooting-ideas-for-antminer-ks3-asic-num-less-than-design", "kind": "article"},
    "am_ks5": {"title": "Antminer KS5: log reports 0 ASIC", "url": Z + "/articles/asic-miner-troubleshooting/5753-antminer-ks5-log-reports-0-asic-fault-diagnosis-tutorial", "kind": "article"},
    "z_diode": {"title": "Zeus Mining blog: Antminer 17 & 19 series diode-mode reference values (measured with a Fluke 15B+)",
                "url": "https://blog.zeusmining.co/2021/12/Antminer-17-and-19-series-diode-resistance-and-voltage-values-for-reference.html", "kind": "article"},
    # Antminer PSUs
    "apw12_manual": {"title": "Antminer APW12 power supply manual", "url": Z + "/manuals/4876-antminer-apw12-12v-15v-power-supply-manual", "kind": "manual"},
    "apw12_repair": {"title": "Antminer APW12 power supply repair guide", "url": Z + "/manuals/Antminer-APW12-Power-Supply-Repair-Guide.asp", "kind": "manual"},
    "apw121215a": {"title": "Antminer APW121215a power supply repair manual", "url": Z + "/manuals/5869-antminer-apw121215a-miner-power-supply-repair-manual", "kind": "manual"},
    "apw17": {"title": "Antminer APW17 power supply repair guide", "url": Z + "/manuals/5654-antminer-apw17-power-supply-repair-guide", "kind": "manual"},
    "apw11": {"title": "Antminer APW11 Hydro power supply repair guide", "url": Z + "/manuals/5610-antminer-apw11-hydro-power-supply-repair-guide", "kind": "manual"},
    "apw9": {"title": "Antminer APW9 power supply repair guide", "url": Z + "/manuals/Antminer-APW9-power-supply-repair-guide.asp", "kind": "manual"},
    "apw8": {"title": "Antminer APW8 power supply repair guide", "url": Z + "/manuals/Antminer-APW8-Power-Supply-Repair-Guide.asp", "kind": "manual"},
    "apw7": {"title": "Antminer APW7 power supply repair guide", "url": Z + "/manuals/Antminer-APW7-Power-Supply-Repair-Guide.asp", "kind": "manual"},
    "apw3": {"title": "Antminer APW3 power supply repair guide (PDF)", "url": Z + "/manuals/repair-guide/Antminer-APW3-Power-Supply-Repair-Guide.pdf", "kind": "pdf"},
    "apw_psu_faq": {"title": "Miner PSU problems and solutions (APW9 / APW12)", "url": Z + "/articles/asic-miner-troubleshooting/2794-miner-psu-problems-and-solutions-applicable-to-apw9-apw12", "kind": "article"},
    "psu_multimeter": {"title": "How to use a multimeter to test the power supply", "url": Z + "/articles/asic-miner-troubleshooting/1042-how-to-use-a-multimeter-to-test-the-power-supply", "kind": "article"},
    # Whatsminer
    "wm_codes": {"title": "Whatsminer fault codes and how to deal with them", "url": Z + "/articles/asic-miner-troubleshooting/1688-how-to-deal-with-fault-codes-of-whatsminer-series", "kind": "article"},
    "wm_trouble": {"title": "Whatsminer troubleshooting and solutions", "url": Z + "/articles/asic-miner-troubleshooting/1683-whatsminer-troubleshooting-and-solutions", "kind": "article"},
    "wm_m20s": {"title": "Whatsminer M20S hash board repair guide", "url": Z + "/manuals/Whatsminer-M20S-Hash-board-Repair-Guide.asp", "kind": "manual"},
    "wm_m20s_faults": {"title": "Whatsminer M20S hash board common faults", "url": Z + "/articles/asic-miner-troubleshooting/3844-whatsminer-m20s-hash-board-common-fault-repair-method", "kind": "article"},
    "wm_m3x": {"title": "Whatsminer M31S / M30S / M32 hash board repair guide", "url": Z + "/manuals/3703-whatsminer-m31s-m30s-m32-series-hash-board-repair-guide", "kind": "manual"},
    "wm_m30s_chips": {"title": "Whatsminer M30S chip report is incomplete", "url": Z + "/articles/asic-miner-troubleshooting/3806-whatsminer-m30s-chip-report-is-incomplete", "kind": "article"},
    "wm_m34s": {"title": "Whatsminer M34S+ water-cooling miner repair manual", "url": Z + "/manuals/5909-whatsminer-m34s-plus-water-cooling-miner-repair-manual", "kind": "manual"},
    "wm_imbalance": {"title": "Whatsminer hash rate imbalance", "url": Z + "/articles/asic-miner-troubleshooting/2291-how-to-deal-with-whatsminer-hash-rate-imbalance", "kind": "article"},
    "wm_m50psu": {"title": "Whatsminer M50: power supply failed", "url": Z + "/articles/asic-miner-troubleshooting/4959-whatsminer-m50-series-repair-and-troubleshooting-power-supply-failed-solution", "kind": "article"},
    "wm_m50hot": {"title": "Whatsminer M50: overheating", "url": Z + "/articles/asic-miner-troubleshooting/5258-whatsminer-m50-miner-overheating-troubleshooting-and-solutions", "kind": "article"},
    "wm_psu_repair": {"title": "How to repair a Whatsminer power supply", "url": Z + "/articles/asic-miner-troubleshooting/1686-how-to-repair-whatsminer-power-supply", "kind": "article"},
    "gp_p221b": {"title": "Gospower P221B / P222B maintenance manual", "url": Z + "/manuals/5776-gospower-p221b-and-p222b-maintenance-manual", "kind": "manual"},
    "gp_p221c": {"title": "Gospower P221C / P222C repair manual", "url": Z + "/manuals/5908-gospower-p221c-and-p222c-repair-manual", "kind": "manual"},
    "gp_p221": {"title": "P221 power supply series repair manual v1.2", "url": Z + "/manuals/5774-p221-power-supply-series-repair-manual-v1-2", "kind": "manual"},
    "gp_p221b_sch": {"title": "Whatsminer P221B / P222B PSU schematic (PDF)", "url": Z + "/manuals/user-manuals/Whatsminer-P221B-P222B-PSU-Schematic.pdf", "kind": "pdf"},
    "gp_p21d_sch": {"title": "Whatsminer P21D power supply schematic (PDF)", "url": Z + "/manuals/user-manuals/Whatsminer-P21D-Power-Supply-Schematic.pdf", "kind": "pdf"},
    # IceRiver
    "ir_ks0": {"title": "IceRiver KS0 hash board repair guide", "url": Z + "/manuals/5207-iceriver-ks0-hash-board-repair-guide", "kind": "manual"},
    "ir_ks12": {"title": "IceRiver KS1 / KS2 hash board repair guide", "url": Z + "/manuals/5164-iceriver-ks1-ks2-hash-board-repair-guide", "kind": "manual"},
    "ir_ks3": {"title": "IceRiver KS3 / KS3L hash board repair guide", "url": Z + "/manuals/5149-iceriver-ks3-ks3l-hash-board-repair-guide", "kind": "manual"},
    "ir_ks0_ops": {"title": "IceRiver KS0 / KS0 Pro operation and troubleshooting", "url": Z + "/articles/asic-miner-troubleshooting/4716-iceriver-ks0-operation-manual-and-troubleshooting", "kind": "article"},
    "ir_cb": {"title": "IceRiver KS series control board troubleshooting", "url": Z + "/articles/asic-miner-troubleshooting/5626-how-to-troubleshoot-iceriver-ks-series-control-board", "kind": "article"},
    # ElphaPex
    "ep_dg1_tech": {"title": "ElphaPex DG1+ hash board technical repair manual", "url": Z + "/manuals/5820-dg1-repair-hash-board-technical-manual", "kind": "manual"},
    "ep_dg1_maint": {"title": "ElphaPex DG1 hash board repair and maintenance guide", "url": Z + "/manuals/5822-dg1-miner-hash-board-repair-and-maintenance-guide", "kind": "manual"},
    "ep_fp10x": {"title": "ElphaPex DG1+ FP102 / FP103 power supply maintenance guide", "url": Z + "/manuals/5841-elphapex-dg1-fp102-fp103-power-supply-maintenance-guide", "kind": "manual"},
    # Avalon
    "av_a10": {"title": "Avalon A10 series hash board repair guide", "url": Z + "/manuals/3522-avalon-a10-series-hash-board-repair-guide", "kind": "manual"},
    "av_a1112": {"title": "Avalon A11 / A12 series hash board repair guide", "url": Z + "/manuals/4848-avalon-a11-a12-series-hash-board-repair-guide", "kind": "manual"},
    "av_psu": {"title": "Avalon miner power supply repair guide", "url": Z + "/manuals/5647-avalon-miner-power-supply-repair-guide", "kind": "manual"},
    "av_a10_trouble": {"title": "Avalon A10 series troubleshooting guide", "url": Z + "/articles/asic-miner-troubleshooting/1677-avalon-a10-series-troubleshooting-guide", "kind": "article"},
    "av_leds": {"title": "Self-check an Avalon miner by its indicator lights", "url": Z + "/articles/asic-miner-troubleshooting/1263-self-check-avalon-miner-failure-according-to-the-indicator-light", "kind": "article"},
    "av_log": {"title": "Avalon miner backstage log description", "url": Z + "/articles/asic-miner-troubleshooting/2731-avalon-miner-backstage-log-description", "kind": "article"},
    "av_a1246": {"title": "How to troubleshoot the Avalon A1246", "url": Z + "/articles/asic-miner-troubleshooting/2634-how-to-troubleshoot-the-avalon-a1246", "kind": "article"},
    "av_nano3": {"title": "Avalon Nano 3 recovery tool download", "url": Z + "/tools-download/details/5609-avalon-nano-3-miner-recovery-tool-download", "kind": "tool"},
    # Innosilicon
    "in_a10": {"title": "Innosilicon A10 hash board repair guide", "url": Z + "/manuals/3678-innosilicon-a10-hash-board-repair-guide", "kind": "manual"},
    "in_a11": {"title": "Innosilicon A11 series repair guide", "url": Z + "/manuals/3666-innosilicon-a11-series-miner-repair-guide", "kind": "manual"},
    "in_t1": {"title": "Innosilicon T1 hash board repair guide (PDF)", "url": Z + "/manuals/repair-guide/Innosilicon-T1-Hash-Board-Repair-Guide.pdf", "kind": "pdf"},
    "in_general": {"title": "Innosilicon miner hash board repair guide", "url": Z + "/manuals/Innosilicon-Miner-Hash-Board-Repair-Guide.asp", "kind": "manual"},
    "in_codes": {"title": "Locate the faulty part by the miner's error code (Innosilicon)", "url": Z + "/articles/asic-miner-troubleshooting/1280-how-to-locate-the-fault-part-by-the-error-code-of-the-miner", "kind": "article"},
    "am_e3": {"title": "Antminer E3 hash board repair guide", "url": Z + "/manuals/antminer-e3-hash-board-repair-guide-en.asp", "kind": "manual"},
    "eb_simple": {"title": "How to troubleshoot simple failures of Ebit miners", "url": Z + "/articles/asic-miner-troubleshooting/2843-how-to-troubleshoot-simple-failures-of-ebit-miners", "kind": "article"},
    # Lucky Miner
    "lm_lv0x": {"title": "Lucky Miner LV07 / LV06 / LV05 troubleshooting tutorial", "url": Z + "/articles/asic-miner-troubleshooting/5465-lucky-miner-lv07-lv06-lv05-troubleshooting-tutorial", "kind": "article"},
    "lm_lv06": {"title": "Lucky Miner LV06 troubleshooting and solutions", "url": Z + "/articles/asic-miner-troubleshooting/5323-lucky-miner-lv06-troubleshooting-and-solutions", "kind": "article"},
    "lm_lv08": {"title": "Lucky Miner LV08 troubleshooting tutorial", "url": Z + "/articles/asic-miner-troubleshooting/5662-tutorial-for-lucky-miner-lv08-troubleshooting", "kind": "article"},
}
for _sid, _s in SOURCES.items():
    _s["publisher"] = "Zeus Mining blog" if "blog.zeusmining.co" in _s["url"] else PUBLISHER
# v1.19.1 S19 temperature-sensor circuit: datasheets, open-source tools, firmware docs and community pages (each carries its own publisher)
for _sid, _s in nk_s19sensor.SOURCES.items():
    SOURCES.setdefault(_sid, dict(_s))

LINK_NOTE = ("Full manuals, photos and diagrams stay on the publisher's site (linked). Swarm Hub's text is its own summary; "
             "community values are for comparison with a known-good board, not pass/fail limits.")
BITMAIN_NOTE = ("Antminer voltages and resistances come from Bitmain's guides, which Swarm Hub shows link-only: open the linked guide "
                "for the figures. The steps below are Swarm Hub's own.")

SAFETY_HASHBOARD = [
    "Unplug the PSU and wait for the capacitors to discharge before resistance or diode-mode checks.",
    "Connect the board's negative lead first, then positive, then the data cable; remove them in the reverse order.",
    "Keep a fan on the board while it is powered on a test fixture; a bare board overheats in seconds.",
    "Never short or bridge pins with power on unless the procedure says so (signal-short tests use a probe on the named test points only).",
]
SAFETY_PSU = [
    "Mains voltage and a charged bulk capacitor (around 400 V DC when the PFC runs) are lethal. Only trained people should open a PSU.",
    "Discharge the bulk capacitor before measuring inside; power a repaired unit first through a variac or a series lamp.",
    "Do not connect or disconnect the DC output while the PSU is on.",
]

# helpers for compact data -------------------------------------------------
def _f(item: str, value: str, src: str, conf: str = "community") -> dict[str, str]:
    return {"item": item, "value": value, "source": src, "confidence": conf}


def _s(symptom: str, causes: list[str], steps: list[str], codes: Optional[list[str]] = None) -> dict[str, Any]:
    return {"symptom": symptom, "causes": causes, "steps": steps, "codes": codes or []}


ANTMINER_SIGNAL_FLOW = [
    "Signals pass chip to chip: CLK (from the crystal), CO/CI (commands, TX) and RST travel from the first chip to the last; "
    "RI/RO (replies, RX) travel back from the last chip to the first; BO/BI is the busy line.",
    "A board that finds N chips usually has a fault at chip N+1 or on the line feeding it.",
    "Check in this order: domain voltage and boost/LDO rails first, then RST, CLK, CO and RI at the suspect chip, comparing each with the same pin on a neighbouring good chip.",
]

ANTMINER_WORKFLOW = [
    "Read the kernel log (miner web page → log). Note the chain number and the message: 'find 0 asic', a lower chip count, EEPROM, PIC/temperature or power.",
    "Swap the data cable of the failing board with a working board's cable at the control-board end. If the fault follows the cable or port, fix that first.",
    "Run the board alone on a test fixture (PicoBT or Bitmain-style fixture) with a fan on it; the fixture reports the chip count and the failing step.",
    "No chips at all: check the domain voltage and the boost circuit, then the PIC/DC-DC enable, then RST and CLK at the first chip.",
    "Some chips missing: shorting the RO/RI test point at a chip to its 1V8 point tells the fixture to count up to there; halve the range until the first bad chip is found.",
    "At the suspect chip compare the CLK, CO, RST and RI voltages, and their diode-mode readings to ground, with a neighbour in the same domain. A different reading points at that chip or its series resistors.",
    "Reflow the suspect chip first (flux, hot plate, gentle pressure); replace it with the same chip model only if reflow does not help.",
    "After a repair test the board at least twice on the fixture, then in the miner, before calling it fixed.",
]

ANTMINER_SYMPTOMS = [
    _s("Chain N only finds 0 ASIC / board shuts off", ["data cable or control-board port", "no domain voltage (PSU, PIC, MOSFET, boost)", "break in the RI chain or first-chip fault"],
       ["Swap the data cable with another board's.", "Check the PSU output and the board's total domain voltage under load.",
        "Check the PIC (or DC-DC enable) and the boost output.", "Follow the RI line from the middle domain outwards to find where it stops."], ["find 0 asic"]),
    _s("Fewer chips than design (e.g. 'find 84 asic' on a 108-chip board)", ["poor solder joint at the first missing chip", "a bad chip or series resistor"],
       ["Note the reported count N; inspect and reflow chip N+1.", "Use the signal-short test to confirm where the chain stops.",
        "Replace the chip only after reflow fails."], ["asic num less", "lacks chips"]),
    _s("Fan lost / fan speed error", ["fan plug loose or cable broken", "worn fan", "control-board fan circuit"],
       ["Reseat and inspect each fan plug.", "Swap in a known-good fan.", "If several fans fail at once, factory-reset, then suspect the control board."], ["ERROR_FAN_LOST"]),
    _s("Temperature too high / sensor read failure", ["dust-blocked heatsinks or hot inlet air", "slow fans", "temperature sensor chip or its supply"],
       ["Clean the heatsinks and check the inlet air temperature and exhaust path.", "Check fan speeds.",
        "If one board reads very differently from the others, test its sensor chips and their power/bus pins on the fixture."], ["ERROR_TEMP_TOO_HIGH", "asic temp too high", "read temp sensor failed", "fail to read pic temp"]),
    _s("EEPROM error", ["corrupt hash-board EEPROM data", "loose data cable"],
       ["Reseat the data cable.", "Read and rewrite the board's EEPROM with a hash-board code editor / programmer (power off first)."], ["EEPROM error", "ERROR_EEPROM_INFO", "load EEPROM error"]),
    _s("PIC / DC-DC enable failed", ["PIC firmware", "PIC chip or its supply", "hash-board cable"],
       ["Check the hash-board cable.", "Reprogram the PIC.", "Check the PIC's supply; replace the PIC if it has none."], ["pic_disable_dc_dc_common failed", "PIC"]),
    _s("Nonce CRC errors / board stops after init", ["RI signal fault at one chip"], ["Run the boards one at a time to find the failing board.", "Test it on a fixture and look for the chip with an abnormal RI reading; reflow or replace it."], ["nonce crc error"]),
    _s("Get power type/version failed", ["wrong or incompatible PSU model", "control-board firmware", "PSU voltage-control (4-pin / I2C) cable"],
       ["Use the PSU model the miner expects.", "Reflash the control-board firmware (SD card).", "Replace the PSU control cable.", "Measure the PSU DC output at the copper bars."], ["get power type version failed", "power version"]),
    _s("Power voltage can not meet the target / power lost", ["loose power cable or copper bar", "weak PSU or low mains voltage", "poor grounding"],
       ["Reseat the power cables and tighten the copper bars.", "Measure the PSU output; replace a PSU that cannot hold it.", "Check the frame is properly earthed."], ["power voltage can not meet the target", "ERROR_POWER_LOST"]),
    _s("Network problem / not found on the LAN", ["network cable", "DHCP", "control board"], ["Check the cable and link lights.", "Check the router's DHCP list or use the vendor IP-scan tool.", "Factory-reset, then try another control board."]),
]


def _am(fid: str, name: str, models: list[str], match: str, chip: str, structure: str, links: list[str], extra_facts: Optional[list[dict]] = None) -> dict[str, Any]:
    facts = [_f("ASIC chip", chip, links[0], "community"), _f("Hash board structure", structure, links[0], "community")] + (extra_facts or [])
    return {"id": fid, "brand": "Antminer", "name": name, "kind": "hashboard", "models": models, "match": match, "bitmain": True,
            "overview": f"{name}: three hash boards in series-powered voltage domains, a control board, and an APW-family PSU set by the control board. " + structure,
            "facts": facts, "signal_flow": ANTMINER_SIGNAL_FLOW, "workflow": ANTMINER_WORKFLOW, "symptoms": ANTMINER_SYMPTOMS,
            "links": links + ["am_klog19", "z_diode", "z_trouble_antminer"], "safety": SAFETY_HASHBOARD, "app_types": ["bitmain", "braiins", "vnish", "luxos"]}


FAMILIES: list[dict[str, Any]] = [
    _am("antminer-s19", "Antminer S19 / S19 Pro / S19+ / S19a", ["S19", "S19 Pro", "S19+", "S19a", "S19a Pro", "T19"], r"\b[st]19(?!j|k| ?xp)\b|\bs19 ?pro\b(?!\+)|\bs19\+|\bs19a\b",
        "BM1398 family", "Chips are grouped into voltage domains powered in series; the S19 Pro board carries 114 chips (38 domains of 3).",
        ["am_s19pro", "am_s19", "am_s19plus", "am_0asic", "am_eeprom", "am_pwrver"]),
    _am("antminer-s19j", "Antminer S19j / S19j Pro", ["S19j", "S19j Pro", "S19j Pro (BHB42611)"], r"\bs19 ?j\b|\bs19j",
        "BM1362 family", "Series-powered voltage domains with a boost circuit for the top domains; chip count depends on the board revision (check the board code).",
        ["am_s19jpro", "am_s19jpro_42611", "am_pic", "am_crc", "am_volt"]),
    _am("antminer-s19xp", "Antminer S19 XP / S19k Pro", ["S19 XP", "S19k Pro"], r"\bs19 ?xp\b|\bs19 ?k ?pro\b",
        "BM1366 family", "Series-powered voltage domains; check the board code (for example BHB56902 on the S19k Pro) before comparing with a guide.",
        ["am_s19xp", "am_s19kpro"]),
    _am("antminer-s21", "Antminer S21 / T21 / S21 Pro / S21 XP / S21 Hydro", ["S21", "T21", "S21 Pro", "S21 XP", "S21+", "S21 Hydro"], r"\b[st]21\b|\bs21 ?(?:pro|xp|hydro|\+)",
        "BM1368 (S21/T21), BM1370 (S21 Pro / XP)", "The S21/T21 board (BHB68xxx) carries 108 BM1368 chips in 12 domains of 9; the S21 Hydro board carries 216 chips. Boards are tested on a fixture in PT1 (chip detection) and PT3 (sweep) modes.",
        ["am_s21", "am_s21pro", "am_s21xp", "am_s21hyd", "am_s21chips", "am_s21hot", "am_t21psu"]),
    _am("antminer-l7l9", "Antminer L7 / L9 (Scrypt)", ["L7", "L9"], r"\bl[79]\b", "BM1489 family (L7)", "Series-powered voltage domains with a boost circuit; L7 boards report 'lacks hash board', 'read temp error' and 'load EEPROM error' in the kernel log.",
        ["am_l7", "am_l9", "am_l7psu"]),
    _am("antminer-d7", "Antminer D7 (X11)", ["D7"], r"\bd7\b", "BM1734 family", "Series-powered voltage domains; same fixture-based workflow as the SHA-256 boards.", ["am_d7"]),
    _am("antminer-ka3-ks", "Antminer KA3 / HS3 / KS3 / KS5", ["KA3", "HS3", "KS3", "KS5"], r"\bka3\b|\bhs3\b|\bantminer ks[35]\b|\bks5\b",
        "BM2110 (KA3), BM2380 (KS3), BM2382 (KS5)", "Series-powered voltage domains; 'asic num less than design' and '0 ASIC' are the common log faults, located with the same signal-short method.",
        ["am_ka3", "am_ks3", "am_ks5"]),
    {"id": "antminer-psu", "brand": "Antminer", "name": "Antminer power supplies (APW3 / APW7 / APW8 / APW9 / APW11 / APW12 / APW17)", "kind": "psu",
     "models": ["APW3", "APW7", "APW8", "APW9", "APW9+", "APW11", "APW12", "APW121215a", "APW17"], "match": r"\bapw ?\d{1,2}", "bitmain": True,
     "overview": "Antminer PSUs have an EMI filter and bridge rectifier, a PFC stage that lifts the bulk capacitor, an LLC / full-bridge DC-DC stage and synchronous "
                 "rectification, plus a small standby supply. The control board sets the output voltage of APW12 and newer over a control cable; a PSU on its own may give "
                 "only a fixed or no main output.",
     "facts": [_f("Output control", "APW12 / APW17 output is adjusted by the miner's control board through the PSU control cable; a missing or damaged cable shows up as 'get power version failed'.", "am_t21psu"),
               _f("Model match", "The S19 / S19 Pro / S19j Pro / T19 use the APW12 family; the S21 / KS5 use the APW17. A mismatched PSU gives a power-type error.", "am_pwrver")],
     "signal_flow": [],
     "workflow": ["Check the AC input (both inputs on dual-input units) and that the PSU fan runs.",
                  "With the PSU unplugged and discharged, check the output bars for a short and the input fuse for continuity.",
                  "Power it from the miner (or a fixture that sends the enable / voltage command); measure the DC output at the copper bars under load.",
                  "No output and the fan runs: check the PFC (bulk capacitor voltage), then the DC-DC drivers and MOSFETs by comparing diode-mode readings between identical stages.",
                  "Intermittent output: check for overload, low mains voltage, a blocked fan or dust build-up (over-temperature protection)."],
     "symptoms": [_s("Fan does not run and no output", ["no AC input or loose input cord", "blown fuse / failed standby supply"], ["Check the AC supply and the cord.", "Check the fuse and the standby (auxiliary) supply."]),
                  _s("Main output missing, fan runs", ["output short (load)", "no enable / voltage command from the control board"], ["Disconnect the load and check for a short.", "Check the control cable and the control-board firmware."]),
                  _s("PSU cuts out now and then", ["overload", "low input voltage", "over-temperature (fan, dust)"], ["Check the load and the input voltage.", "Clean the PSU and check its fan."])],
     "links": ["apw12_manual", "apw12_repair", "apw121215a", "apw17", "apw11", "apw9", "apw8", "apw7", "apw3", "apw_psu_faq", "psu_multimeter"],
     "safety": SAFETY_PSU, "app_types": ["bitmain", "braiins", "vnish", "luxos"]},
    # ------------------------------------------------------------------ Whatsminer
    {"id": "whatsminer-m2x-m3x", "brand": "Whatsminer", "name": "Whatsminer M20S / M30S / M31S / M32 hash boards", "kind": "hashboard",
     "models": ["M20S", "M21S", "M30S", "M30S+", "M30S++", "M31S", "M31S+", "M32"], "match": r"\bm2[01]s\b|\bm3[012]s?\+{0,2}|\bm32\b", "bitmain": False,
     "overview": "MicroBT hash boards (slots SM0 / SM1 / SM2): groups of chips powered in series, each group with LDOs for its 1.8 V and 0.8 V rails, a boost circuit for the top groups, "
                 "a temperature sensor and EEPROM on 3.3 V, and level shifters between the control board's 3.3 V and the chips' 1.8 V signals. The control board talks to each board "
                 "over the adapter board.",
     "facts": [_f("Board supply rule of thumb", "about 0.31-0.32 V per group times the number of groups (for example 37 groups is roughly 11.5 V)", "wm_m3x"),
               _f("RXD / TXD signal level", "about 1.8 V when the chain is healthy", "wm_m20s_faults"),
               _f("CLK level (multimeter)", "about 0.9 V; the guide recommends an oscilloscope for CLK", "wm_m30s_chips"),
               _f("Group LDOs", "two 1.8 V and one 0.8 V (0.9 V on some boards) per group; the top groups get their LDO input from the boost circuit", "wm_m3x"),
               _f("Chips per board", "M20S: 105 chips on a full board (the single-board test reports the count)", "wm_m20s_faults"),
               _f("Signal order", "RST, RXD and CLK pass from the first chip to the last; TXD returns from the last chip to the first", "wm_m3x")],
     "signal_flow": ["Check in the order RST → CLK → RXD → TXD.", "Start at the first and last chip of the chain, then halve the range to find where a signal stops."],
     "workflow": ["Read the error code (WhatsMinerTool, web UI or log) and note the slot: SM0, SM1 or SM2.",
                  "Reseat the adapter board and both ends of the hash-board cable; tighten the copper-bar screws; retry.",
                  "Move the board to another slot or miner to separate a board fault from a control-board or adapter fault.",
                  "Test the board alone with the test software. RST failing → check the RST level converter and each group's LDO output; a group with a low LDO output often has a shorted LDO or capacitor (check its resistance to ground).",
                  "Chip count incomplete (power is fine): measure RXD and TXD at the first and last chips, then CLK at the last chip of each clock group, to find the chip where the level changes; reflow or replace it.",
                  "Chip count 0: check the board supply and boost first, then RST and the first chip's signals.",
                  "After a repair, run the board test again and an ageing run in the miner."],
     "symptoms": [_s("Slot not found / hash board missing", ["adapter board or cable contact", "connector solder", "control board"], ["Reseat the adapter board and cables.", "Swap slots / control board.", "Inspect the board connector."], ["530", "531", "532"]),
                  _s("Chip count incomplete", ["one chip or its signal path"], ["Measure RXD/TXD at the ends, CLK per group; reflow or replace the chip where the level changes."], ["540", "541", "542", "550"]),
                  _s("Hash rate low or uneven between boards", ["not warmed up (allow 15-25 minutes)", "loose cable or copper bar", "network packet loss"], ["Wait for warm-up.", "Reseat cables and tighten copper bars.", "Check the pool's reject rate and the network."], ["2310", "2340"]),
                  _s("Restarts / PSU errors", ["PSU, mains supply or overheating"], ["See the PSU codes (2xx); check mains voltage and cooling; try another PSU."], ["200", "202", "206"])],
     "links": ["wm_codes", "wm_trouble", "wm_m20s", "wm_m20s_faults", "wm_m3x", "wm_m30s_chips", "wm_imbalance", "z_trouble_whatsminer"],
     "safety": SAFETY_HASHBOARD, "app_types": ["whatsminer"]},
    {"id": "whatsminer-m34-m5x", "brand": "Whatsminer", "name": "Whatsminer M34S+ hydro / M50 / M60 series", "kind": "hashboard",
     "models": ["M34S+", "M50", "M50S", "M53", "M56", "M60", "M63", "M66"], "match": r"\bm3[34]s\+?|\bm5\d|\bm6\d", "bitmain": False,
     "overview": "Newer MicroBT miners. The M34S+ hydro board has two signal halves (SM0 and SM1) on one board; only the RST line runs across the whole board. "
                 "Zeus Mining has no hash-board repair guide for the M50 / M60 boards, only power-supply, overheating and part-replacement articles.",
     "facts": [_f("M34S+ test supply", "hash board about 42 V DC (15 A limit) and the fixture control board 12 V DC", "wm_m34s"),
               _f("M34S+ chain", "SM0: chips U1-U116; SM1: U117-U232; TXD returns towards the first chip of each half", "wm_m34s")],
     "signal_flow": ["M34S+: SM1 takes its RST from the last chip of SM0; RXD and TXD of each half go through their own level shifter."],
     "workflow": ["Read the error code; most M50/M60 field faults are PSU (2xx), temperature (3xx / 5xx3-5) or hash-board slot codes (5xx).",
                  "Check the power cables, data ribbon and copper bars (washers aligned, screws tight) for looseness, damage or corrosion.",
                  "Check the PSU: case temperature, fan, model / firmware match and whether it has locked itself in protection; power-cycle it after a few minutes.",
                  "Overheating: check inlet temperature, airflow direction, dust and fan speed; for hydro units check coolant flow and temperature.",
                  "Hydro boards: preheat the whole board before soldering a chip; use three-prong earthed supplies for the fixture and board."],
     "symptoms": [_s("Power supply failed / will not start", ["loose cables or copper bars", "PSU protection or fault", "PSU/miner mismatch"], ["Check cables and copper bars.", "Reboot the PSU, check its fan and version.", "Measure the PSU output."], ["200", "8700"]),
                  _s("Overheating", ["hot inlet air", "blocked airflow / dust", "fan or coolant flow"], ["Lower the inlet temperature; clean; check fans or coolant flow."], ["350", "360", "600", "620", "5079"])],
     "links": ["wm_m34s", "wm_m50psu", "wm_m50hot", "wm_codes", "z_trouble_whatsminer"], "safety": SAFETY_HASHBOARD, "app_types": ["whatsminer"]},
    {"id": "whatsminer-psu", "brand": "Whatsminer", "name": "Whatsminer PSUs (Gospower P21D / P221B / P222B / P221C / P222C)", "kind": "psu",
     "models": ["P21", "P21D", "P221", "P221B", "P222B", "P221C", "P222C"], "match": r"\bp2[12]\d?[bcde]?\b|gospower", "bitmain": False,
     "overview": "AC input through a fuse, EMI filter and surge varistor to bridge rectifiers; an interleaved PFC stage (soft-start relay and thermistors) lifts the bulk "
                 "capacitors; two parallel LLC branches feed a rectifier MOSFET module; a front-end and a back-end controller handle feedback and talk to the miner. "
                 "Auxiliary windings make the controller and fan supplies.",
     "facts": [_f("Bulk capacitor", "about 300 V DC from the rectifier alone (peak about 311 V on 220 V mains); about 400 V once the PFC runs. About 300 V with the PFC 'on' means the PFC is not boosting.", "gp_p221b"),
               _f("Unlock firmware", "a Whatsminer PSU may give no output on its own; it needs a control board (and on some units a special firmware) to enable it", "wm_psu_repair"),
               _f("Relay", "a click from the soft-start relay after power-on usually means the input stage is working", "gp_p221b")],
     "signal_flow": [],
     "workflow": ["Read the miner's PSU code (2xx) or the PSU's own bit code (0x0001 low input, 0x0020 output under-voltage, 0x0800 fan, and so on).",
                  "Unplugged and discharged: check the output for a short, the fuse, the bridge rectifiers and the PFC MOSFETs (diode mode).",
                  "Powered through a variac / series lamp: listen for the relay, then measure the bulk capacitor (rectifier only vs PFC running).",
                  "Fan runs but output is wrong: compare the same pin of each identical driver IC and MOSFET to ground; the odd one out is usually the shorted part.",
                  "Check the auxiliary supplies (controller VCC, fan 12 V) and their rectifier diodes and regulators.",
                  "Use the schematic PDF (linked) to follow each stage."],
     "symptoms": [_s("No output at all", ["needs control board / unlock firmware", "input fuse, rectifier or PFC fault"], ["Test with a control board attached.", "Check fuse, rectifier and PFC stage."], ["200"]),
                  _s("Output voltage error", ["PFC not boosting", "LLC driver or MOSFET short", "auxiliary supply"], ["Measure the bulk capacitor; compare driver and MOSFET readings."], ["202", "0x0020"]),
                  _s("Over-current / over-temperature protection", ["loose copper-bar screws", "hot room or blocked PSU fan"], ["Tighten the copper bars; check the PSU fan and room temperature."], ["236", "268", "0x0040", "0x0800"])],
     "links": ["gp_p221b", "gp_p221c", "gp_p221", "gp_p221b_sch", "gp_p21d_sch", "wm_psu_repair", "wm_codes"], "safety": SAFETY_PSU, "app_types": ["whatsminer"]},
    # ------------------------------------------------------------------ IceRiver
    {"id": "iceriver-ks", "brand": "IceRiver", "name": "IceRiver KS0 / KS1 / KS2 / KS3 / KS3L / KS3M", "kind": "hashboard",
     "models": ["KS0", "KS0 Pro", "KS1", "KS2", "KS3", "KS3L", "KS3M", "KS5L", "KS5M"], "match": r"\bks0\b|\bks[123]l?m?\b|\bks5[lm]\b|iceriver", "bitmain": False,
     "overview": "Kaspa miners. Each ASIC takes three supplies: a core (domain) voltage, a 1.8 V VDDPST/PLL rail and a 0.8 V VDD0P8/PLL rail. "
                 "KS3 / KS3L boards stack 28 voltage domains of 4 chips in series; the top domains get their LDO input from a boost converter. "
                 "KS1 / KS2 boards are smaller (signals in series, power in parallel groups of 6). KS0 has the control board and 4 chips on one board.",
     "facts": [_f("KS3 / KS3L chips", "112 (KS3) / 56 (KS3L) chips in 28 domains", "ir_ks3"),
               _f("KS3 / KS3L domain voltage", "about 0.40 V per domain during a single-board test; measure each chip against its own domain's ground, not the board's 0 V", "ir_ks3"),
               _f("KS3 / KS3L boost", "12 V → about 15.5 V (KS3) or 15.5 V → about 17 V (KS3L), feeding the LDOs of the top 5 domains", "ir_ks3"),
               _f("KS3 / KS3L signals", "TX and RX about 1.8 V when the chain is healthy (0 V otherwise); RSTN about 1.8 V; crystal about 0.9 V (one 25 MHz crystal per two domains)", "ir_ks3"),
               _f("KS3 / KS3L test supply", "12 V bench supply, current limit about 4 A (KS3) or 2 A (KS3L)", "ir_ks3"),
               _f("KS1 / KS2", "KS2: 4 boards × 12 chips; KS1: 2 boards × 18 chips; core about 0.45 V, rails 1.8 V and 0.8 V", "ir_ks12"),
               _f("KS0", "4 chips; 19 V input → 5 V and 1.8 V regulators; core about 0.45 V; fan only starts above about 65 °C chip temperature", "ir_ks0"),
               _f("Control-board test points", "TP3 about 1.0 V, TP4 about 1.8 V, TP5 about 1.5 V, TP6 about 3.3 V; blue LEDs D1 and D6 should be lit", "ir_cb")],
     "signal_flow": ["TX and RSTN enter at the IO connector, pass a level shifter and run from chip 1 to the last chip; RX returns from the last chip to chip 1."],
     "workflow": ["Check the miner's power draw against what the model should draw and whether the web page opens.",
                  "Control board: check the two blue LEDs, then the control-board test points (TP3-TP6). If they are fine but the board does not boot, reflash it (SD card / tool).",
                  "Hash board on a bench supply (current-limited): connect negative, positive, then data; watch the current steps as the control board and then the hash board start.",
                  "Supply present but chips missing or garbled: check the boost output, then each domain's core, 1.8 V and 0.8 V rails against that domain's ground.",
                  "Follow TX / RX / RSTN to the chip where the level drops; reflow, then replace the chip.",
                  "Network: confirm the MAC and firmware version appear in the vendor scan tool, then open the web page (factory-reset if the login fails)."],
     "symptoms": [_s("Board supply fine but the board's main voltage stays low after the program starts", ["shorted domain", "boost or LDO fault"], ["Measure each domain's resistance and voltage; check the boost converter."]),
                  _s("Chip count short, 0 or garbled", ["a chip or signal path; a domain rail missing"], ["Check rails per domain, then TX / RX / RSTN along the chain."]),
                  _s("Low power draw, web page will not open", ["control board"], ["Check LEDs D1/D6 and TP3-TP6; reflash or replace the control board."])],
     "links": ["ir_ks3", "ir_ks12", "ir_ks0", "ir_ks0_ops", "ir_cb", "z_trouble_iceriver"], "safety": SAFETY_HASHBOARD, "app_types": ["iceriver"]},
    # ------------------------------------------------------------------ ElphaPex
    {"id": "elphapex-dg1", "brand": "ElphaPex", "name": "ElphaPex DG1 / DG1+ and FP102 / FP103 PSU", "kind": "hashboard",
     "models": ["DG1", "DG1+", "FP102", "FP103"], "match": r"\bdg ?1\+?|\bfp10[23]\b|elphapex", "bitmain": False,
     "overview": "Scrypt miner with Antminer-style hash boards (series voltage domains, chip-to-chip signal chain) and a dual-AC-input PSU (FP102 / FP103) whose "
                 "layout splits into two EMI + PFC + DC-DC power trains, an auxiliary supply, a secondary-side DSP controller and the output filter.",
     "facts": [_f("Hash-board bench supply", "15 V DC, 30 A capable, with short thick leads (4 AWG recommended); control board on 12 V", "ep_dg1_tech"),
               _f("PSU test load", "electronic load of about 4 kW (0-50 V) or an equivalent resistor load; mains through a variac (200-250 V) or a series lamp", "ep_fp10x")],
     "signal_flow": ANTMINER_SIGNAL_FLOW,
     "workflow": ["Hash board: same fixture workflow as Antminer boards: chip count, domain voltages, then CLK / CO / RST / RI at the first missing chip.",
                  "PSU: unplugged, check the fuse at each AC input and the bridge rectifiers for shorts; then the PFC switches and drivers of each power train.",
                  "Power the PSU through a variac or series lamp and test it under an electronic load; check the auxiliary supply and the DSP side if there is no output."],
     "symptoms": [_s("Board finds fewer chips", ["chip or signal fault"], ["Use the signal-short test to find the first bad chip."]),
                  _s("PSU dead", ["input fuse / bridge / PFC fault on one input", "auxiliary supply"], ["Check each AC input path separately, then the auxiliary supply."])],
     "links": ["ep_dg1_tech", "ep_dg1_maint", "ep_fp10x"], "safety": SAFETY_HASHBOARD + SAFETY_PSU, "app_types": ["elphapex"]},
    # ------------------------------------------------------------------ Avalon
    {"id": "avalon-a10-a12", "brand": "Avalon", "name": "Avalon A10 / A11 / A12 series and Avalon PSUs", "kind": "hashboard",
     "models": ["A10", "A1047", "A1066", "A11", "A1146", "A1166", "A12", "A1246", "PSU3300"], "match": r"\bavalon|\ba1[0-2]\d{2}\b|\ba1[012]\b|psu3300", "bitmain": False,
     "overview": "Canaan boards: chips in series voltage domains; each group has two LDOs (1.8 V VDDIO and 0.75 V VTOP on the A11 / A12) and test points for Vcore, VDDIO and VTOP "
                 "beside each chip. The last groups get their LDO input from a boost circuit. The MM control board reports per-chip voltages and temperatures (PVT_V / PVT_T).",
     "facts": [_f("A11 / A12 rails", "per group: 1.8 V (VDDIO) and 0.75 V (VTOP); the boost for the last 6 groups is about 17.7 V", "av_a1112"),
               _f("Status light (MM board)", "blue = running with the controller; yellow = idle; white = power present, fan check; red = fault", "av_leds"),
               _f("Log fields", "ECHU 0 or 512 normal, 513 abnormal, 128 overheated; ECMM[1] = control-board / hash-board link problem; CRC count should not climb", "av_log"),
               _f("PSU3300 output", "about 11.5-14.5 V adjustable main output and a 12 V auxiliary output", "av_psu")],
     "signal_flow": ["Signals CKin / Cin / Rin / Din enter each chip and leave as CKout / Cout / Rout / Dout to the next one."],
     "workflow": ["Check the status lights (MM board and PMU / power interface) and the log fields (ECHU, ECMM, PVT_V, PVT_T, CRC).",
                  "A chip whose voltage reads 0 in the test software points at that chip or its neighbour.",
                  "Before powering a board, measure its supply impedance for shorts; then power it and check Vcore, the boost and each group's VDDIO / VTOP.",
                  "Check the signal pair at the last working chip and the first failing one; reflow or replace.",
                  "Avalon A10 test-software error codes: 1 enumerate failed, 2 chip over-temperature, 3 timeout, 4 clock error, 5/6 RI errors, 7/8 chip BIN / batch, 9 chip voltage, 10 large temperature spread."],
     "symptoms": [_s("Red light / fault", ["fan, hash board or power"], ["Read the log fields; check fans; reseat the boards and power."]),
                  _s("Only 2 of 3 hash boards found", ["cable, board or MM board"], ["Swap cables and boards between positions."])],
     "links": ["av_a10", "av_a1112", "av_psu", "av_a10_trouble", "av_leds", "av_log", "av_a1246", "av_nano3", "z_trouble_avalon"],
     "safety": SAFETY_HASHBOARD, "app_types": ["avalon"]},
    {"id": "avalon-nano3", "brand": "Avalon", "name": "Avalon Nano 3 (home miner)", "kind": "small_miner", "models": ["Nano 3", "Nano 3S"], "match": r"nano ?3", "bitmain": False,
     "overview": "Zeus Mining has no board-level repair guide for the Nano 3; it offers the vendor's recovery tool for a unit whose firmware will not start.",
     "facts": [], "signal_flow": [],
     "workflow": ["Power-cycle and check the Wi-Fi setup first.", "If it will not boot or the firmware is corrupt, use the recovery tool (linked) to reflash it."],
     "symptoms": [], "links": ["av_nano3"], "safety": [], "app_types": ["avalon"]},
    # ------------------------------------------------------------------ Innosilicon / Ebang
    {"id": "innosilicon", "brand": "Innosilicon", "name": "Innosilicon A10 / A11 / T1", "kind": "hashboard",
     "models": ["A10", "A10 Pro", "A11", "T1"], "match": r"innosilicon|\ba1[01] ?pro\b|\bt1\b", "bitmain": False,
     "overview": "Innosilicon boards are driven over SPI from the control board, with DC-DC converters for Vcore and VDDQ and LDOs for the chip rails. "
                 "Ebang / Ebit machines and the Innosilicon T2 / T3 and A4-A9 series have their own entries.",
     "facts": [_f("A10 rails", "Vcore about 0.8 V, VDDQ about 1.35 V, LDOs two × 1.8 V and one × 0.8 V; EN pin of the DC-DC about 3.3 V", "in_a10"),
               _f("A10 control signals", "Reset and Start about 1.8 V; two crystals drive five clock channels at 50 MHz", "in_a10")],
     "signal_flow": ["Check the SPI lines (sck, cs, sdi, sdo) at the board connector with an oscilloscope, then the clock and Reset / Start."],
     "workflow": ["Read the error code from the batch tool or the log (see codes below).",
                  "No hash: check Vcore and VDDQ; if missing, check the DC-DC enable pin, then the converter; if the LDO outputs are missing, replace the LDO.",
                  "Check the clocks, then Reset / Start, then the SPI signals."],
     "symptoms": [_s("Code 21: one hash board not detected", ["cable / power to that board"], ["Reseat power and data; move the board."], ["21"]),
                  _s("Codes 35/40/41: abnormal power output", ["PSU or loose terminals"], ["Restart; check terminal screws and the SPI cable; replace the PSU."], ["35", "40", "41"])],
     "links": ["in_a10", "in_a11", "in_t1", "in_general", "in_codes", "eb_simple", "am_e3"], "safety": SAFETY_HASHBOARD, "app_types": []},
    # ------------------------------------------------------------------ Lucky Miner
    {"id": "lucky-lv0x", "brand": "Lucky Miner", "name": "Lucky Miner LV05 / LV06 / LV07 / LV08", "kind": "small_miner",
     "models": ["LV05", "LV06", "LV07", "LV08"], "match": r"\blv0[5-8]\b|lucky ?miner", "bitmain": False,
     "overview": "Small Wi-Fi solo miners (Bitaxe-style, AxeOS-like firmware). Most faults are the power adapter, Wi-Fi setup or pool settings. "
                 "The LV07 board's own schematic and test points are in Details → Board test points.",
     "facts": [_f("Adapter output (LV05 / LV06 / LV07)", "5 V ± 10 % at the DC plug", "lm_lv06")],
     "signal_flow": [],
     "workflow": ["Screen and fan dark: check the adapter light and measure the DC plug; check the plug, cable and socket contact; replace the adapter if it is out of range.",
                  "Fan runs but the screen stays dark: press the reset button while powered (1-3 times) to restart the controller; reseat the screen cable if it still stays dark.",
                  "Will not join Wi-Fi: 2.4 GHz only; avoid special characters in the network name and password; keep it near the router, away from metal.",
                  "Web page will not open: switch the router off (or move out of range) so the miner falls back to its own hotspot, change the saved Wi-Fi there, save and restart.",
                  "Power and Wi-Fi fine but hash rate 0: check the pool address, port, wallet / username and difficulty."],
     "symptoms": [_s("Screen and fan do not work", ["adapter output wrong", "loose cord"], ["Measure the adapter output; replace the adapter or cord."]),
                  _s("Screen dark, fan works", ["controller did not start", "screen cable"], ["Press reset while powered; reseat the screen cable."]),
                  _s("Cannot connect to Wi-Fi", ["5 GHz network", "special characters", "weak signal"], ["Use 2.4 GHz, a simple name / password, move closer."]),
                  _s("Hash rate 0 with Wi-Fi OK", ["pool settings"], ["Check pool URL, port, wallet and username."])],
     "links": ["lm_lv0x", "lm_lv06", "lm_lv08", "z_trouble_lucky"], "safety": [], "app_types": ["luckyminer", "axeos"]},
]
# v1.19.1: wider Zeus Mining coverage (more series and brands, general maintenance) and the full article index
FAMILIES += [dict(f) for f in nk_repairkb_more.FAMILIES]
for _a in nk_repairkb_index.ARTICLES:
    SOURCES.setdefault(_a["id"], {"title": _a["title"], "url": _a["url"], "kind": _a["kind"], "publisher": _a.get("publisher", PUBLISHER)})
# v1.19.1: the Revolve Labs section (new families, extra symptoms / workflow / facts merged into existing families, new codes; index entries above)
nk_repairkb_revolve.register(SOURCES)
nk_repairkb_revolve.apply(FAMILIES)
for _f_ in FAMILIES:
    _f_.setdefault("topics", [])
    _f_.setdefault("gaps", [])
    _f_["articles"] = [a["id"] for a in nk_repairkb_index.ARTICLES if _f_["id"] in a["families"] and a["id"] not in _f_["links"]]
BY_ID = {f["id"]: f for f in FAMILIES}

# v1.19.1: the S19-family temperature-sensor circuit section, its symptoms, and the extra links
for _f_ in FAMILIES:
    _sc = nk_s19sensor.circuit_for(_f_["id"])
    if _sc:
        _f_["sensor_circuit"] = _sc
        _f_["symptoms"] = list(_f_["symptoms"]) + [dict(x) for x in nk_s19sensor.SENSOR_SYMPTOMS]
        _extra = ["z_lm75a_swap"] + [sid for v in _sc["variants"] for sid in v["sources"]]
        _f_["links"] = list(_f_["links"]) + [sid for i, sid in enumerate(_extra) if sid not in _f_["links"] and sid not in _extra[:i]]

# ---------------------------------------------------------------------------
# fault codes and log messages (meanings and actions in Swarm Hub's words)
# ---------------------------------------------------------------------------
def _c(brand: str, code: str, meaning: str, action: str, family: str, src: str) -> dict[str, str]:
    return {"brand": brand, "code": code, "meaning": meaning, "action": action, "family": family, "source": src}


_WM = "whatsminer-m2x-m3x"
_WP = "whatsminer-psu"
FAULT_CODES: list[dict[str, str]] = [
    # Whatsminer: fans
    _c("Whatsminer", "110", "Inlet fan speed error", "Reseat the fan plug; try another fan; then the PSU / control board.", _WM, "wm_codes"),
    _c("Whatsminer", "111", "Outlet fan speed error", "Reseat the fan plug; try another fan.", _WM, "wm_codes"),
    _c("Whatsminer", "120-131", "Fan speed far from target (inlet 120/130, outlet 121/131; larger deviation for 13x)", "Check the fan and its cable; replace a worn fan.", _WM, "wm_codes"),
    _c("Whatsminer", "140", "Fan speed too high", "Room or inlet air is too hot; improve cooling.", _WM, "wm_codes"),
    # Whatsminer: PSU
    _c("Whatsminer", "200", "No PSU detected", "Check the PSU output and control wiring; update firmware; try another PSU.", _WP, "wm_codes"),
    _c("Whatsminer", "201", "PSU does not match the configuration", "Use the PSU model this miner expects (do not mix types).", _WP, "wm_codes"),
    _c("Whatsminer", "202", "PSU output voltage error", "Update firmware; check or replace the PSU.", _WP, "wm_codes"),
    _c("Whatsminer", "203-205", "PSU protection / current protection or error", "Check room temperature and the mains supply.", _WP, "wm_codes"),
    _c("Whatsminer", "206", "Mains input voltage low", "Improve the supply; if the input is too high instead, replace the PSU.", _WP, "wm_codes"),
    _c("Whatsminer", "207-219", "PSU input/output protection, setting or communication faults", "Usually replace the PSU or contact after-sales; 218 means the input is below the level high-power mode needs.", _WP, "wm_codes"),
    _c("Whatsminer", "233-241", "PSU output over-temperature (233-235), over-current (236-238), over/under-voltage (239-240), current imbalance (241)", "Check room temperature and the copper-bar screws; check the mains; replace the PSU if it repeats.", _WP, "wm_codes"),
    _c("Whatsminer", "243-257", "PSU input over-temperature, over-current, over/under-voltage, fan or over-power protection", "Check the room, the mains and the PSU fan; replace the PSU if it repeats.", _WP, "wm_codes"),
    _c("Whatsminer", "258-261", "Three-phase input voltage / current imbalance (warning or protection)", "Have the three-phase supply checked.", _WP, "wm_codes"),
    _c("Whatsminer", "263-267", "PSU communication warning / error or watchdog", "Check the control-board screws and cable; contact a technician.", _WP, "wm_codes"),
    _c("Whatsminer", "268-275", "PSU warnings: output/input over-current, input over/under-voltage, high power, PSU fan, PSU temperature", "Check temperature, the copper bars, the mains and the PSU fan.", _WP, "wm_codes"),
    # Whatsminer: temperature
    _c("Whatsminer", "300-302", "Temperature sensor not detected on SM0 / SM1 / SM2", "Check that board's ribbon cable.", _WM, "wm_codes"),
    _c("Whatsminer", "309", "No temperature sensor detected", "Check all board cables and the adapter board.", _WM, "wm_codes"),
    _c("Whatsminer", "320-322", "Temperature reading error on SM0 / SM1 / SM2", "Check the control-board screws, the adapter board and the cable contact.", _WM, "wm_codes"),
    _c("Whatsminer", "350-352", "Temperature protection on SM0 / SM1 / SM2", "Lower the room temperature; check airflow.", _WM, "wm_codes"),
    _c("Whatsminer", "360", "Hash board overheating", "Check room temperature and airflow.", _WM, "wm_codes"),
    _c("Whatsminer", "370", "Room temperature swings too much", "Check airflow direction and speed around the miner.", _WM, "wm_codes"),
    # Whatsminer: hash boards
    _c("Whatsminer", "410-452", "Hash-board EEPROM detect / parse / data errors (last digit = slot)", "Check the adapter board and cable; update firmware.", _WM, "wm_codes"),
    _c("Whatsminer", "500", "No configuration for this model in the firmware", "Update to the right firmware.", _WM, "wm_codes"),
    _c("Whatsminer", "510-512", "Hash board type does not match the miner", "Fit the correct hash board.", _WM, "wm_codes"),
    _c("Whatsminer", "520-522", "Hash board chip BIN type does not match", "Fit a hash board with the matching chip type.", _WM, "wm_codes"),
    _c("Whatsminer", "530-532", "Hash board SM0 / SM1 / SM2 not found", "Reseat the adapter board and cables; try another control board; check the board connector's solder.", _WM, "wm_codes"),
    _c("Whatsminer", "540-542", "Reading chip IDs failed on SM0 / SM1 / SM2", "Reseat the adapter board and cable; clean dust; then test the board (RST, LDOs, chip chain).", _WM, "wm_codes"),
    _c("Whatsminer", "550-552", "Bad chips on SM0 / SM1 / SM2", "Board repair needed (find the failing chip).", _WM, "wm_codes"),
    _c("Whatsminer", "560-562", "Hash board loses balance", "Reseat the adapter board and re-tighten the board's power connection.", _WM, "wm_codes"),
    _c("Whatsminer", "570-592", "Chip transfer error (57x), reset error (58x), frequency too low (59x)", "Check the hash rate; board repair if it stays low.", _WM, "wm_codes"),
    _c("Whatsminer", "501X-511X", "Chip-level faults on slot X: chip voltage low / changing, temperature spread, chip over-temperature, coolant flow, calibration, frequency-up timeout", "Check cooling (or coolant flow), the PSU and copper-bar screws; update firmware.", _WM, "wm_codes"),
    _c("Whatsminer", "600-652", "Room too hot (600; 610 in high-performance mode) or coolant temperature problems (620, 652)", "Keep the inlet below the limit for the mode; check the coolant.", _WM, "wm_codes"),
    _c("Whatsminer", "701-722", "Control-board faults: unsupported chip / unknown version, unexpected reboot, unstable network, serial communication to a slot", "Update firmware, tighten control-board screws, check the network cable; replace the control board if it repeats.", _WM, "wm_codes"),
    _c("Whatsminer", "800-820", "Firmware checksum errors or a serial-number mismatch after a cooling-mode / frequency change", "Reflash the firmware.", _WM, "wm_codes"),
    _c("Whatsminer", "2000-2050", "Pool problems: none configured, all pools down, pool 0/1/2 connection failed, high reject rate, AsicBoost not supported, switch failed", "Check the network and the pool settings.", _WM, "wm_codes"),
    _c("Whatsminer", "2310-2350", "Hash rate too low / hash loss too high", "Check the mains voltage, network and room temperature; allow warm-up.", _WM, "wm_codes"),
    _c("Whatsminer", "8410", "Firmware for the wrong generation (M2x vs M3x)", "Flash the firmware for this model.", _WM, "wm_codes"),
    _c("Whatsminer", "8700", "Miner and PSU model do not match", "Fit the correct PSU.", _WP, "wm_codes"),
    _c("Whatsminer", "0x0001", "PSU bit code: input voltage too low", "Check the mains supply.", _WP, "wm_codes"),
    _c("Whatsminer", "0x0002-0x0008", "PSU bit codes: heatsink or internal over-temperature", "Switch off for about 10 minutes; replace the PSU if it returns.", _WP, "wm_codes"),
    _c("Whatsminer", "0x0010/0x0080", "PSU bit codes: primary-side over-current", "Switch off for about 10 minutes; replace the PSU if it returns.", _WP, "wm_codes"),
    _c("Whatsminer", "0x0020", "PSU bit code: output under-voltage", "Check the supply and the PSU output.", _WP, "wm_codes"),
    _c("Whatsminer", "0x0040/0x0100-0x0400/0x1000/0x2000", "PSU bit codes: output or single-circuit over-current", "Re-tighten the copper-bar screws; check the load.", _WP, "wm_codes"),
    _c("Whatsminer", "0x0800", "PSU bit code: PSU fan failure", "Replace the PSU (or its fan).", _WP, "wm_codes"),
    # Antminer kernel-log messages
    _c("Antminer", "ERROR_FAN_LOST", "A fan is missing or too slow", "Reseat and check fans; replace the fan; then the control board.", "antminer-s19", "am_klog19"),
    _c("Antminer", "ERROR_TEMP_TOO_HIGH", "Board or chip over its temperature limit", "Clean heatsinks, lower the inlet temperature, check fans; test the board's sensors if only one board is hot.", "antminer-s19", "am_klog19"),
    _c("Antminer", "find 0 asic", "A chain found no chips (or the board is missing); the miner powers that board off", "Swap data cables, check domain voltage / PIC / boost, follow the RI line.", "antminer-s19", "am_0asic"),
    _c("Antminer", "asic num less than design", "A chain found fewer chips than it should", "Reflow chip N+1, use the signal-short test, replace the chip if needed.", "antminer-ka3-ks", "am_ks3"),
    _c("Antminer", "fail to read pic temp", "The PIC / temperature path on a board is not answering", "Cross-check the data cable; reflash firmware; board repair.", "antminer-s19", "am_klog19"),
    _c("Antminer", "EEPROM error", "Hash-board EEPROM data unreadable or bad CRC", "Reseat the cable; rewrite the EEPROM with a code editor.", "antminer-s19", "am_eeprom"),
    _c("Antminer", "pic_disable_dc_dc_common failed", "The PIC could not switch the board's DC-DC on", "Check the cable; reprogram the PIC; check its supply.", "antminer-s19j", "am_pic"),
    _c("Antminer", "nonce crc error", "Corrupted replies from a chip (often the RI signal)", "Run boards singly; find the chip with the abnormal RI reading.", "antminer-s19j", "am_crc"),
    _c("Antminer", "get power type version failed", "The control board cannot read the PSU (wrong model, cable or firmware)", "Use the right PSU, reflash firmware, replace the PSU control cable.", "antminer-psu", "am_pwrver"),
    _c("Antminer", "power voltage can not meet the target", "PSU output could not reach the requested voltage", "Reseat cables, check mains and grounding, measure / replace the PSU.", "antminer-psu", "am_volt"),
    _c("Antminer", "asic temp too high", "One chip reports an over-temperature; the miner stops all boards", "Check cooling; if one chip stands out, test or replace that chip.", "antminer-s21", "am_s21hot"),
    # Innosilicon
    _c("Innosilicon", "21", "One hash board not detected", "Reseat its power and data cables; try it in another position.", "innosilicon", "in_codes"),
    _c("Innosilicon", "22/29", "PSU (I2C) communication problem", "Restart; replace the PSU; then the control board.", "innosilicon", "in_codes"),
    _c("Innosilicon", "23/24/27", "Hash board fault", "Power off and cool for 10 minutes; replace the board if it returns.", "innosilicon", "in_codes"),
    _c("Innosilicon", "30", "Cannot connect to the pool", "Check the pool settings, network cable and local network.", "innosilicon", "in_codes"),
    _c("Innosilicon", "31", "One chip abnormal", "Nothing to do if the hash rate is fine; otherwise replace the chip.", "innosilicon", "in_codes"),
    _c("Innosilicon", "32", "Over-temperature protection", "Check fans (same direction) and inlet temperature.", "innosilicon", "in_codes"),
    _c("Innosilicon", "34", "Data and power cables connected in a different order", "Match the data and power cable order.", "innosilicon", "in_codes"),
    _c("Innosilicon", "35/40/41", "Abnormal power output", "Restart; check terminal screws and the SPI cable; replace the PSU.", "innosilicon", "in_codes"),
    _c("Innosilicon", "37", "Control board and hash board do not match", "Use the control board made for this model.", "innosilicon", "in_codes"),
    # Avalon
    _c("Avalon", "ECHU 513", "Hash-board status abnormal (0 or 512 is normal; 128 = overheated)", "Check that board's cable and cooling; test the board.", "avalon-a10-a12", "av_log"),
    _c("Avalon", "ECMM[1]", "Control board fault or poor link to a hash board", "Reseat the hash-board cables; try another MM board.", "avalon-a10-a12", "av_log"),
    # S19-family temperature-sensor messages (v1.19.1)
    _c("Antminer", "read temp sensor failed", "A hash board's temperature read returned an error; on older machines Zeus finds a bad chip or the PSU behind it more often than the sensor", "Cross-check the data cable and slot, test the PSU with two boards unplugged, then test the board's sensors and the chip beside them.", "antminer-s19", "z_s17_readtemp"),
    _c("Antminer", "PIC sensor NG", "Test-fixture message: the temperature read through the PIC failed for one of the board's sensors", "Read the fixture log to find which sensor; clean and reflow it and its resistors; check its supply and the bus; replace the sensor last.", "antminer-s19", "zc_s19pro_temp"),
    _c("Antminer", "pic_read_temp error", "Unverified lead (seen only on pages we could not cross-check): the PIC temperature read failed", "Treat like 'fail to read pic temp': cable, sensors, bus, PIC.", "antminer-s19", "dc_s19_tempsensor"),
    _c("Antminer", "get_temperature: i2c read timeout", "Unverified lead (seen only on pages we could not cross-check): the I2C temperature read timed out", "Power-drain, reseat the data cable, then check the sensor bus and pull-ups.", "antminer-s19", "dc_s19_tempsensor"),
    _c("Braiins OS+", "T5", "Hashboard temperature sensor outage: the temperature of a running chain cannot be read", "Drain the miner's power fully so a hung I2C bus resets, re-seat the board's data cables, and only then repair or replace the board.", "antminer-s19", "braiins_tech"),
    _c("LuxOS", "BOARD_CRITICAL_SENSOR_FAILURE", "Every hot-side temperature sensor of a board has failed, so the board is stopped", "Inspect the board's temperature sensors; do not run it without them.", "antminer-s19", "lux_events"),
    _c("LuxOS", "BOARD_NOT_ENOUGH_SENSORS_FAILURE", "Fewer sensors work than the configured per-board minimum", "Inspect the sensors; lowering the minimum only hides the fault.", "antminer-s19", "lux_events"),
]

FAULT_CODES += [dict(c) for c in nk_repairkb_more.FAULT_CODES]
FAULT_CODES += [dict(c) for c in nk_repairkb_revolve.FAULT_CODES]

# ---------------------------------------------------------------------------
# lookups
# ---------------------------------------------------------------------------
BRANDS = sorted({f["brand"] for f in FAMILIES})
# hosts allowed for the S19 sensor-circuit sources (public datasheets, open-source repos, firmware docs, community repair pages)
SENSOR_HOSTS = ("www.nxp.com", "www.ti.com", "www.onsemi.com", "course.zeusbtc.com", "www.zeusbtc.com", "d-central.tech", "www.peakasic.com", "projecthash.net",
                "lys-sz.com", "bitcointalk.org", "github.com", "academy.braiins.com", "docs.luxor.tech")


def source(sid: str) -> Optional[dict[str, str]]:
    s = SOURCES.get(sid)
    return dict(s, id=sid) if s else None


def all_urls() -> list[str]:
    return sorted({s["url"] for s in SOURCES.values()})


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", str(s or "").strip().lower())


def _code_parts(code: str) -> list[tuple[str, Optional[tuple[int, int]]]]:
    out: list[tuple[str, Optional[tuple[int, int]]]] = []
    for part in str(code).split("/"):
        part = part.strip()
        m = re.fullmatch(r"(\d+)-(\d+)", part)
        if m:
            out.append((part, (int(m.group(1)), int(m.group(2)))))
            continue
        m = re.fullmatch(r"0x([0-9a-fA-F]{4})-0x([0-9a-fA-F]{4})", part)
        if m:
            out.append((part.lower(), (int(m.group(1), 16), int(m.group(2), 16))))
            continue
        out.append((part.lower(), None))
    return out


def lookup_code(code: str, brand: str = "") -> list[dict[str, str]]:
    """Fault codes / log messages matching `code` (exact code, a number inside a listed range, X-wildcard or text)."""
    q = _norm(code)
    if not q:
        return []
    num: Optional[int] = None
    if re.fullmatch(r"\d{1,6}", q):
        num = int(q)
    elif re.fullmatch(r"0x[0-9a-f]{1,4}", q):
        num = int(q, 16)
    hits = []
    for c in FAULT_CODES:
        if brand and _norm(brand) not in _norm(c["brand"]):
            continue
        ok = False
        for label, rng in _code_parts(c["code"]):
            if label == q:
                ok = True
            elif rng and num is not None and rng[0] <= num <= rng[1] and (q.startswith("0x") == label.startswith("0x")):
                ok = True
            elif "x" in label and not label.startswith("0x") and num is not None:  # 501X style: 4-digit codes, last digit = slot
                lo = re.fullmatch(r"(\d{3})x-(\d{3})x", label)
                if lo and int(lo.group(1)) <= num // 10 <= int(lo.group(2)):
                    ok = True
            elif num is None and len(q) >= 4 and (q in label or label in q):
                ok = True
        if ok:
            hits.append(dict(c, source_url=SOURCES[c["source"]]["url"]))
    return hits


def search(q: str, limit: int = 20) -> list[dict[str, Any]]:
    """Families whose name, models, overview, symptoms or codes mention the words of `q` (best first)."""
    words = [w for w in re.findall(r"[a-z0-9+]+", _norm(q)) if len(w) > 1]
    if not words:
        return []
    scored = []
    for f in FAMILIES:
        hay = _norm(" ".join([f["brand"], f["name"], " ".join(f["models"]), f["overview"]] +
                             [s["symptom"] + " " + " ".join(s["codes"]) for s in f["symptoms"]] +
                             ([nk_s19sensor.all_text()] if f.get("sensor_circuit") else [])))
        sc = sum(3 if re.search(r"\b" + re.escape(w) + r"\b", _norm(f["name"] + " " + " ".join(f["models"]))) else (1 if w in hay else 0) for w in words)
        if re.search(f["match"], _norm(q)):
            sc += 5
        if sc:
            scored.append((sc, f["id"]))
    scored.sort(key=lambda x: -x[0])
    return [summary(BY_ID[i]) for _, i in scored[:limit]]


def brand_order() -> list[str]:
    """Brands for the library's brand -> family grouping: hardware brands A-Z, 'General' last."""
    return sorted({f["brand"] for f in FAMILIES}, key=lambda b: (b == "General", b.lower()))


def search_articles(q: str, limit: int = 25, publisher: Optional[str] = None) -> list[dict[str, Any]]:
    """Indexed pages (Zeus Mining and Revolve Labs: title / family / kind) matching the words of `q`, best first; `publisher` limits the search to one."""
    words = [w for w in re.findall(r"[a-z0-9+]+", _norm(q)) if len(w) > 1]
    if not words:
        return []
    fids = set(families_for_text(q))
    scored = []
    for a in nk_repairkb_index.ARTICLES:
        if publisher and a.get("publisher", PUBLISHER) != publisher:
            continue
        t = _norm(a["title"])
        sc = sum(2 if re.search(r"\b" + re.escape(w) + r"\b", t) else 0 for w in words)
        sc += 3 * len(fids & set(a["families"]))
        if sc >= 2 * min(2, len(words)) or (fids & set(a["families"]) and sc >= 5):
            scored.append((sc, a["id"]))
    scored.sort(key=lambda x: -x[0])
    out = []
    for _, i in scored[:limit]:
        a = next(x for x in nk_repairkb_index.ARTICLES if x["id"] == i)
        out.append({"id": i, "title": a["title"], "url": a["url"], "kind": a["kind"], "families": a["families"], "publisher": a.get("publisher", PUBLISHER)})
    return out


def families_for_text(text: str) -> list[str]:
    t = _norm(text)
    ids = [f["id"] for f in FAMILIES if re.search(f["match"], t)]
    # the brand named in the text first, brand-neutral families last
    named = [b for b in {f["brand"] for f in FAMILIES} if b != "General" and re.search(r"\b" + re.escape(b.lower()) + r"\b", t)]
    return sorted(ids, key=lambda i: (0 if BY_ID[i]["brand"] in named else (2 if BY_ID[i]["brand"] == "General" else 1)))


def families_for_device(dev: dict[str, Any]) -> list[str]:
    txt = " ".join(str((dev or {}).get(k) or "") for k in ("model", "board", "type", "name_model", "hw"))
    ids = families_for_text(txt)
    if not ids:
        typ = _norm((dev or {}).get("type"))
        ids = [f["id"] for f in FAMILIES if typ and typ in f.get("app_types", []) and f["kind"] == "hashboard"][:2]
    return ids


def summary(f: dict[str, Any]) -> dict[str, Any]:
    return {"id": f["id"], "brand": f["brand"], "name": f["name"], "kind": f["kind"], "models": f["models"],
            "bitmain": f["bitmain"], "symptoms": len(f["symptoms"]), "codes": len(codes_for(f["id"])), "articles": len(f.get("articles", []))}


def codes_for(fid: str) -> list[dict[str, str]]:
    return [c for c in FAULT_CODES if c["family"] == fid]


def _links(ids: Iterable[str]) -> list[dict[str, str]]:
    return [source(i) for i in ids if i in SOURCES]


def _sensor_view(sc: dict[str, Any]) -> dict[str, Any]:
    """The sensor-circuit block with source ids resolved to {title, url}."""
    out = dict(sc)
    for key in ("ics", "paths", "supply", "firmware", "variants", "conflicts"):
        out[key] = [dict(x, links=_links(x["sources"])) for x in sc[key]]
    out["log"] = [dict(x, links=_links([x["source"]])) for x in sc["log"]]
    return out


def family_view(fid: str) -> Optional[dict[str, Any]]:
    f = BY_ID.get(fid)
    if not f:
        return None
    v = dict(f)
    v["links"] = [source(s) for s in f["links"] if s in SOURCES]
    v["facts"] = [dict(x, source_url=SOURCES[x["source"]]["url"], source_title=SOURCES[x["source"]]["title"]) for x in f["facts"]]
    v["codes"] = [dict(c, source_url=SOURCES[c["source"]]["url"]) for c in codes_for(fid)]
    v["note"] = LINK_NOTE + (" " + BITMAIN_NOTE if f["bitmain"] else "")
    v["articles"] = [source(s) for s in f.get("articles", []) if s in SOURCES]
    if f.get("sensor_circuit"):
        v["sensor_circuit"] = _sensor_view(f["sensor_circuit"])
    return v


def publisher_counts() -> dict[str, int]:
    """Indexed pages per publisher (Zeus Mining, Revolve Labs)."""
    out: dict[str, int] = {}
    for a in nk_repairkb_index.ARTICLES:
        p = a.get("publisher", PUBLISHER)
        out[p] = out.get(p, 0) + 1
    return out


def catalog() -> dict[str, Any]:
    by_brand: dict[str, list[str]] = {}
    for f in FAMILIES:
        by_brand.setdefault(f["brand"], []).append(f["id"])
    return {"ok": True, "version": KB_VERSION, "families": [summary(f) for f in FAMILIES], "by_brand": by_brand,
            "brands": brand_order(), "articles": len(nk_repairkb_index.ARTICLES), "publishers": publisher_counts(), "revolve": nk_repairkb_revolve.INVENTORY, "codes": len(FAULT_CODES), "sources": len(SOURCES), "note": LINK_NOTE, "index_links": [source(s) for s in ("z_manuals", "z_trouble", "z_maint", "z_tools", "z_firmware", "rv_resources")]}


# ---------------------------------------------------------------------------
# rendering (plain text for the chat / copy)
# ---------------------------------------------------------------------------
def render_family(fid: str, focus: str = "") -> str:
    v = family_view(fid)
    if not v:
        return ""
    if v.get("sensor_circuit") and _SENSOR_WORDS.search(focus or ""):  # a sensor question gets the sensor section, not the whole family
        L = [f"{v['name']} — Swarm Hub repair library: temperature sensors", ""]
        L += ["Safety first: " + v["safety"][0]]
        L += render_sensor(v["sensor_circuit"], compact=True, pins=bool(re.search(r"(?i)\bpins?\b|pinout", focus)))
        L.append("Datasheets, repair articles and firmware notes (sources):")
        L += [f"  - {s['title']}: {s['url']}" for s in v["links"] if s["id"] in nk_s19sensor.source_ids() and s["id"] not in ("am_s19", "am_s19pro", "am_s19plus", "am_s19jpro", "am_s19jpro_42611", "am_s19xp", "am_s19kpro")][:3]
        L.append(LINK_NOTE)
        return "\n".join(L)
    L = [f"{v['name']} — Swarm Hub repair library", v["overview"], ""]
    if v["safety"]:
        L.append("Safety first:")
        L += ["  - " + s for s in v["safety"]]
    if v["bitmain"]:
        L.append(BITMAIN_NOTE)
    if v["facts"]:
        L.append("Reference facts (community; compare with a known-good board):")
        L += [f"  - {x['item']}: {x['value']} [{x['confidence']}; source: {x['source_title']} — {x['source_url']}]" for x in v["facts"]]
    if v["signal_flow"]:
        L.append("Signal chain:")
        L += ["  - " + s for s in v["signal_flow"]]
    syms = v["symptoms"]
    if focus:
        fw = set(re.findall(r"[a-z0-9]+", _norm(focus)))
        pick = [s for s in syms if fw & set(re.findall(r"[a-z0-9]+", _norm(s["symptom"] + " " + " ".join(s["codes"]))))]
        syms = pick or syms
    if syms:
        L.append("Symptoms → likely causes → steps:")
        for s in syms:
            L.append(f"  * {s['symptom']}" + (f" (codes / log: {', '.join(s['codes'])})" if s["codes"] else ""))
            L.append("    causes: " + "; ".join(s["causes"]))
            L += ["    - " + st for st in s["steps"]]
    L.append("Fault-isolation workflow:")
    L += [f"  {i}. {st}" for i, st in enumerate(v["workflow"], 1)]
    if v.get("sensor_circuit"):
        if _SENSOR_WORDS.search(focus or ""):  # pragma: no cover - handled above
            L += render_sensor(v["sensor_circuit"])
        else:
            L.append("Temperature-sensor circuit: sensor parts, addresses, bus path, per-model layout and a sensor workflow are in the library "
                     "(ask about the temperature sensors, or open this family in the Repair library).")
    if v.get("gaps"):
        L.append("Gaps: " + " ".join(v["gaps"]))
    L.append("Full manuals and diagrams (" + _publishers(v["links"]) + "):")
    L += [f"  - {s['title']}: {s['url']}" for s in v["links"]]
    if v.get("articles"):
        L.append(f"More pages for this family: {len(v['articles'])} (listed in the Repair library window; {_publishers(v['articles'])}).")
    L.append(LINK_NOTE)
    return _fit("\n".join(L), v)


CHAT_LIMIT = 6400


def _fit(text: str, v: dict[str, Any]) -> str:
    """Keep a family answer inside the chat limit: drop the per-symptom step lists, then trim the link list."""
    if len(text) <= CHAT_LIMIT:
        return text
    L = [f"{v['name']} — Swarm Hub repair library (short form; the Repair library window has the full entry)", _first(v["overview"]) if len(v["overview"]) > 400 else v["overview"], ""]
    if v["safety"]:
        L.append("Safety first: " + v["safety"][0])
    if v["bitmain"]:
        L.append(BITMAIN_NOTE)
    if v["signal_flow"]:
        L.append("Signal chain:")
        L += ["  - " + x for x in v["signal_flow"]]
    L.append("Symptoms → likely causes:")
    L += [f"  * {s['symptom']}: {'; '.join(s['causes'])}" for s in v["symptoms"][:10]]
    L.append("Fault-isolation workflow:")
    L += [f"  {i}. {st}" for i, st in enumerate(v["workflow"], 1)]
    if v.get("sensor_circuit"):
        L.append("Temperature-sensor circuit: sensor parts, addresses, bus path, per-model layout and a sensor workflow are in the library "
                 "(ask about the temperature sensors, or open this family in the Repair library).")
    L.append("Key pages (" + _publishers(v["links"]) + "):")
    L += [f"  - {s['title']}: {s['url']}" for s in v["links"][:6]]
    L.append(LINK_NOTE)
    out = "\n".join(L)
    return out if len(out) <= CHAT_LIMIT else out[:CHAT_LIMIT - 80].rsplit("\n", 1)[0] + "\n(The Repair library window has the rest.)"


_SENSOR_WORDS = re.compile(r"(?i)sensor|temperature|\btemp\b|lm75|tmp75|tmp451|nct218|i2c|thermal|pic temp|pic sensor")


def _publishers(links: list[dict[str, str]]) -> str:
    """Publisher names of a link list, Zeus Mining first (used in the chat headings)."""
    names = {(x.get("publisher") or PUBLISHER) for x in links if x}
    return " / ".join(sorted(names, key=lambda n: (n != PUBLISHER, n))) or PUBLISHER


def _src_line(links: list[dict[str, str]]) -> str:
    return "; ".join(f"{s['title']} - {s['url']}" for s in links)


def _first(t: str) -> str:
    """First sentence of a text (the chat form keeps only these)."""
    m = re.match(r"(.+?\.)(?:\s|$)", t.strip())
    return m.group(1) if m else t.strip()


def render_sensor(sc: dict[str, Any], compact: bool = False, pins: bool = True) -> list[str]:
    """Plain-text rendering of the temperature-sensor circuit block (a family_view()['sensor_circuit']).
    compact=True is the chat form (first sentences only, no per-block source lists; the library window has the rest)."""
    L = ["Temperature-sensor circuit (public sources; confidence in brackets):", "  " + ("Part numbers, addresses and designators differ between board revisions: confirm on your own board." if compact else sc["note"])]
    L.append("Sensor ICs:")
    for i in sc["ics"]:
        if compact:
            L.append(f"  - {i['part']} [{i['confidence']}]: {i['measures']}." + (f" Pins: {i['pins']}." if pins else "") + f" Address: {i['address']}. Supply: {i['supply']}.")
        else:
            L.append(f"  - {i['part']} [{i['confidence']}]: {i['measures']}. Pins: {i['pins']}. Address: {i['address']}. Supply: {i['supply']}. Seen on: {i['used_on']}. Sources: {_src_line(i['links'])}")
    L.append("How the sensors reach the control board:")
    for p in sc["paths"] + sc["supply"]:
        L.append(f"  - {p.get('name', 'Sensor supply')} [{p['confidence']}]: {_first(p['text']) if compact else p['text']}")
    if not compact:
        L.append("How firmware reads and reacts:")
        L += [f"  - {f['who']} [{f['confidence']}]: {f['text']}" for f in sc["firmware"]]
    if sc["variants"]:
        L.append("Per-model layout:")
        for v in sc["variants"]:
            L.append(f"  - {v['model']} [{v['confidence']}]: {v['count']} sensor(s); part: {v['ic']}; designators: {v['designators']}; bus: {v['bus']}." +
                     ("" if compact else f" Where: {v['where']}. {v['note']} Sources: {_src_line(v['links'])}"))
    if sc.get("xp_vs_kpro"):
        L.append(sc["xp_vs_kpro"] if not compact else "XP vs k Pro: both are described as two sensors (inlet and outlet); no public source gives designators for either, so a layout difference cannot be shown. Check your board code (BHB56902 / BHB56903).")
    L.append("Sensor fault workflow:")
    L += [f"  {n}. {st}" for n, st in enumerate(sc["workflow"], 1)]
    if not compact:
        L.append("Log lines and codes:")
        L += [f"  - {x['line']} [{x['confidence']}]: {x['meaning']}" for x in sc["log"]]
    L.append("Where sources disagree:")
    L += [f"  - {c['topic']} [conflicting]" + ("" if compact else f": {c['text']}") for c in sc["conflicts"]]
    L.append("Not verified / gaps:")
    L += ["  - " + (_first(u) if compact else u) for u in (sc["unverified"][:4] if compact else sc["unverified"])]
    if compact:
        L.append("The Repair library window has each block's sources, the firmware notes, the log-line meanings (also searchable as fault codes) and the full conflict write-ups.")
    return L


def render_codes(hits: list[dict[str, str]]) -> str:
    L = []
    for c in hits:
        L.append(f"{c['brand']} {c['code']}: {c['meaning']}. What to do: {c['action']} (source: {SOURCES[c['source']]['title']} — {c['source_url']})")
    return "\n".join(L)


def fact_text() -> str:
    """Every value-bearing text in the library (the AI post-check allows these values)."""
    out = []
    for f in FAMILIES:
        out += [x["value"] for x in f["facts"]] + f["overview"].split(". ") + f["workflow"] + [s for s in f["signal_flow"]]
        for s in f["symptoms"]:
            out += s["steps"]
    out.append(nk_s19sensor.all_text())
    return "\n".join(out)


# ---------------------------------------------------------------------------
# chat questions answered by code
# ---------------------------------------------------------------------------
_REPAIR_WORDS = re.compile(r"(?i)sensor|temperature|lm75|tmp75|i2c|troubleshoot|repair|fix|diagnos|error|code|fault|fail|problem|not working|won'?t|doesn'?t|test ?point|voltage|rail|psu|power supply|"
                           r"hash ?board|chips?|asic|log|signal|restart|reboot|what to do|clean|maintenan|firmware|flash|recover|coolant|thermal paste|overheat|\bfans?\b|how (?:do|to|can)|what (?:does|is|means)|meaning|guide|manual|schematic|wi-?fi|reset|dead")
_CODE_Q = re.compile(r"(?i)\b(?:error|fault|code|err)\s*(?:code)?\s*[:#]?\s*(0x[0-9a-f]{1,4}|\d{2,6})\b|\b(0x[0-9a-f]{4})\b")
_SENSOR_Q = re.compile(r"(?i)temp(?:erature)?[ -]?sensor|\blm75|\btmp75|\btmp1075|\btmp451|\bnct218|pic sensor|sensor.{0,40}i2c|i2c.{0,40}sensor")
_MSG_Q = re.compile(r"(?i)(read temp sensor failed|pic sensor ng|board_critical_sensor_failure|board_not_enough_sensors_failure|pic_read_temp error|error_fan_lost|error_temp_too_high|find 0 asic|asic num less than design|fail to read pic temp|eeprom error|pic_disable_dc_dc_common failed|"
                    r"nonce crc error|get power type version failed|power voltage can not meet the target|asic temp too high|echu ?513|ecmm\[1\])")


def _msg_in(q: str) -> str:
    """The longest text log message / code from the library quoted in `q` ('' when none)."""
    t = _norm(q)
    best = ""
    for c in FAULT_CODES:
        for label, _ in _code_parts(c["code"]):
            if len(label) >= 6 and not re.fullmatch(r"[\d\-x]+", label) and label in t and len(label) > len(best):
                best = label
    return best


def answer_question(q: str, devices: Iterable[dict[str, Any]] = ()) -> Optional[dict[str, Any]]:
    """A code-built answer from the repair library, or None. Machine-specific questions (a configured machine's name) are left
    to the board test-point guides unless they quote a fault code."""
    q = str(q or "")
    if not q.strip() or not _REPAIR_WORDS.search(q):
        return None
    brand = next((b for b in BRANDS if re.search(r"(?i)\b" + re.escape(b) + r"\b", q)), "")
    m = _MSG_Q.search(q)
    hits: list[dict[str, str]] = []
    msg = m.group(1) if m else _msg_in(q)
    if msg:
        hits = lookup_code(msg, brand) or lookup_code(msg)
    else:
        mc = _CODE_Q.search(q)
        if mc:
            hits = lookup_code(mc.group(1) or mc.group(2), brand)
    fids = families_for_text(q)
    if not fids and _SENSOR_Q.search(q) and re.search(r"(?i)antminer|bitmain|hash ?board|\bs19|\bpic\b", q):
        fids = ["antminer-s19"]
    if hits:
        text = "From Swarm Hub's repair library (fault codes):\n" + render_codes(hits[:8])
        fam = hits[0]["family"]
        text += "\n\nFor the full workflow open the repair library: " + BY_ID[fam]["name"] + "."
        return {"text": text, "families": [fam], "codes": hits[:8], "result": True}
    names = [str((d or {}).get("name") or "") for d in devices or []]
    if any(n and re.search(r"(?<![\w-])" + re.escape(n) + r"(?![\w-])", q, re.I) for n in names):
        return None
    if not fids:
        return None
    text = render_family(fids[0], q)
    if len(fids) > 1:
        text += "\n\nAlso in the library: " + ", ".join(BY_ID[i]["name"] for i in fids[1:4]) + "."
    return {"text": text, "families": fids[:4], "codes": [], "result": True}


def link_problems() -> list[str]:
    """Static link integrity: every reference exists, uses https, and stays on the publisher's domains."""
    bad = []
    for sid, s in SOURCES.items():
        if s.get("publisher") == nk_repairkb_revolve.PUBLISHER:
            if not re.fullmatch(r"https://www\.revolvelabs\.ai/repairs/resources(\?page=\d{1,2})?|https://drive\.google\.com/uc\?export=download&id=[\w-]{20,60}", s["url"]):
                bad.append(f"{sid}: unexpected Revolve Labs url {s['url']}")
            continue
        if not (re.fullmatch(r"https://(www\.zeusbtc\.com|blog\.zeusmining\.co)/\S+|https://www\.zeusbtc\.com/", s["url"]) or
                (sid in nk_s19sensor.SOURCES and re.match(r"https://(" + "|".join(re.escape(h) for h in SENSOR_HOSTS) + r")/\S+", s["url"]))):
            bad.append(f"{sid}: unexpected url {s['url']}")
    for f in FAMILIES:
        for sid in f["links"] + [x["source"] for x in f["facts"]]:
            if sid not in SOURCES:
                bad.append(f"{f['id']}: unknown source {sid}")
    for c in FAULT_CODES:
        if c["source"] not in SOURCES or c["family"] not in BY_ID:
            bad.append(f"code {c['code']}: bad source/family")
    return bad

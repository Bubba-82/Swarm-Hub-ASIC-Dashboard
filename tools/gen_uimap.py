"""v1.18.1.6: generate nk_uimap_gen.py - every Settings section, panel, form field and button in the dashboard HTML.

Run from the repo root:  python tools/gen_uimap.py
A test (test_v11816) regenerates the map in memory and fails when nk_uimap_gen.py is out of date, so the AI helper's
UI map always matches the real dashboard.
"""
from __future__ import annotations

import html.parser
import pprint
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

_WS = re.compile(r"\s+")


def _clean(t: str) -> str:
    t = _WS.sub(" ", t or "").strip(" :·-—")
    return t[:90]


class _P(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.sections: list[dict] = []
        self.panels: list[dict] = []
        self.fields: list[dict] = []
        self.buttons: list[dict] = []
        self.stack: list[tuple[str, dict]] = []   # (tag, info)
        self.sec: list[dict] = []                 # open settings boxes / panels
        self.capture: list[tuple[str, dict, list]] = []  # (kind, target, text parts)
        self.label_text: list[str] = []
        self.in_label: list[dict] = []
        self.last_label = ""
        self.in_script = False

    def _cur(self, kind: str):
        for s in reversed(self.sec):
            if s["kind"] == kind:
                return s
        return None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style"):
            self.in_script = True
            return
        cls = a.get("class") or ""
        info: dict = {}
        if tag in ("div", "section", "tr", "li"):
            self.last_label = ""
        if tag == "div" and "settings-box" in cls.split():
            s = {"kind": "section", "id": a.get("id") or "", "title": "", "depth": len(self.stack)}
            self.sec.append(s)
            self.sections.append(s)
            info["sec"] = s
        if tag == "section" and a.get("id"):
            s = {"kind": "panel", "id": a["id"], "title": "", "depth": len(self.stack)}
            self.sec.append(s)
            self.panels.append(s)
            info["sec"] = s
        if tag in ("h2", "h3"):
            target = self._cur("section" if tag == "h3" else "panel") or (self.sec[-1] if self.sec else None)
            if target is not None and not target["title"]:
                self.capture.append(("title", target, []))
                info["cap"] = True
        if tag == "label":
            lb = {"parts": [], "fields": []}
            self.in_label.append(lb)
            info["label"] = lb
        if tag in ("input", "select", "textarea") and a.get("id") and a.get("type") not in ("hidden",):
            sec = self._cur("section") or self._cur("panel")
            f = {"id": a["id"], "type": a.get("type") or tag, "label": "", "section": sec["id"] if sec else "",
                 "section_title": "", "_sec": sec}
            self.fields.append(f)
            if self.in_label:
                self.in_label[-1]["fields"].append(f)
            else:
                f["label"] = self.last_label
        if tag == "button":
            sec = self._cur("section") or self._cur("panel")
            onclick = a.get("onclick") or ""
            m = re.match(r"\s*([A-Za-z_$][\w$]*)\s*\(", onclick)
            b = {"id": a.get("id") or "", "onclick": m.group(1) if m else "", "label": "", "section": sec["id"] if sec else ""}
            self.buttons.append(b)
            self.capture.append(("button", b, []))
            info["cap"] = True
        if tag not in ("input", "br", "hr", "img", "meta", "link", "source", "option"):
            self.stack.append((tag, info))

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.in_script = False
            return
        if not any(t == tag for t, _ in self.stack):
            return  # stray / void end tag
        while self.stack:
            t, info = self.stack.pop()
            if info.get("cap") and self.capture:
                kind, target, parts = self.capture.pop()
                txt = _clean("".join(parts))
                if kind == "title":
                    target["title"] = txt
                else:
                    target["label"] = txt
            if "label" in info and self.in_label:
                lb = self.in_label.pop()
                txt = _clean("".join(lb["parts"]))
                for f in lb["fields"]:
                    f["label"] = f["label"] or txt
                if not lb["fields"]:
                    self.last_label = txt
            if "sec" in info and info["sec"] in self.sec:
                self.sec.remove(info["sec"])
            if t == tag:
                break

    def handle_data(self, data):
        if self.in_script:
            return
        for _k, _t, parts in self.capture:
            parts.append(data)
        for lb in self.in_label:
            lb["parts"].append(data)
        if data.strip() and not self.in_label:
            pass


def build(html_text: str) -> dict:
    p = _P()
    p.feed(html_text)
    for f in p.fields:
        f["section_title"] = (f.get("_sec") or {}).get("title", "")
    sections = [{"id": s["id"], "title": s["title"]} for s in p.sections if s["title"]]
    panels = [{"id": s["id"], "title": s["title"]} for s in p.panels if s["title"]]
    fields = [{k: f[k] for k in ("id", "type", "label", "section", "section_title")} for f in p.fields]
    buttons = [b for b in p.buttons if b["label"]]
    return {"SECTIONS": sections, "PANELS": panels, "FIELDS": fields, "BUTTONS": buttons}


def render(data: dict) -> str:
    out = ['"""GENERATED by tools/gen_uimap.py from the dashboard HTML - do not edit by hand (v1.18.1.6).',
           'Every Settings section, panel, form field and button that really exists. test_v11816 fails when it is stale."""',
           ""]
    for k in ("SECTIONS", "PANELS", "FIELDS", "BUTTONS"):
        out.append(f"{k} = " + pprint.pformat(data[k], width=140, sort_dicts=False))
        out.append("")
    return "\n".join(out)


def current_html() -> str:
    import dashboard
    return dashboard.DASHBOARD_HTML


def main() -> int:
    text = render(build(current_html()))
    (ROOT / "nk_uimap_gen.py").write_text(text, encoding="utf-8")
    print(f"wrote nk_uimap_gen.py ({len(text)} chars)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

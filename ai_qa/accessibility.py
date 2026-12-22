"""Accessibility expansion (blueprint §7): WCAG-mapped deterministic
checks computable statically + honest manual-review tasks.
"""
import re

WCAG = {
    "alt": "1.1.1 Non-text Content",
    "accessible name": "4.1.2 Name, Role, Value",
    "label": "3.3.2 Labels or Instructions",
    "contrast": "1.4.3 Contrast (Minimum)",
    "touch target": "2.5.8 Target Size (Minimum)",
    "heading": "1.3.1 Info and Relationships",
    "lang": "3.1.1 Language of Page",
    "viewport": "1.4.10 Reflow",
}

_NAMED = {"white": (255, 255, 255), "black": (0, 0, 0),
          "red": (255, 0, 0), "green": (0, 128, 0), "blue": (0, 0, 255),
          "gray": (128, 128, 128), "grey": (128, 128, 128),
          "silver": (192, 192, 192), "yellow": (255, 255, 0)}


def _rgb(value):
    v = (value or "").strip().lower()
    if v in _NAMED:
        return _NAMED[v]
    m = re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6})", v)
    if m:
        h = m.group(1)
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = re.fullmatch(r"rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,[^)]*)?\)", v)
    if m:
        return tuple(int(x) for x in m.groups())
    return None


def contrast_ratio(fg, bg):
    def lum(rgb):
        def chan(c):
            c = c / 255
            return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
        r, g, b = (chan(c) for c in rgb)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    l1, l2 = sorted((lum(fg), lum(bg)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def accessibility_checks(parser, final_url=""):
    """Return issue tuples (sev, cat, msg, detail)."""
    issues = []
    # Accessible names: links/buttons already counted in auditor for
    # visible text; here flag icon-only patterns via aria-label absence
    # is not knowable from text alone, so only add computable checks.
    for rec in getattr(parser, "inline_style_records", []):
        style = rec.get("style", "")
        fg_m = re.search(r"(?:^|;)\s*color\s*:\s*([^;]+)", style, re.I)
        bg_m = re.search(r"background(?:-color)?\s*:\s*([^;]+)", style,
                         re.I)
        if fg_m and bg_m:
            fg, bg = _rgb(fg_m.group(1)), _rgb(bg_m.group(1))
            if fg and bg:
                ratio = contrast_ratio(fg, bg)
                if ratio < 4.5:
                    issues.append((
                        "minor", "Accessibility",
                        f"Inline contrast {ratio:.2f}:1 is below WCAG "
                        f"1.4.3 minimum 4.5:1 for normal text "
                        f"(<{rec['tag']}> color {fg_m.group(1).strip()} "
                        f"on {bg_m.group(1).strip()})",
                        {"page_url": final_url,
                         "code_snippet": rec.get("snippet", ""),
                         "evidence": {"contrast_ratio": round(ratio, 2),
                                      "wcag": WCAG["contrast"]}}))
        # Touch target hint: explicit tiny height/width on interactive el
        if rec.get("tag") in ("a", "button", "input"):
            for dim in ("height", "width"):
                m = re.search(dim + r"\s*:\s*(\d+(?:\.\d+)?)px", style, re.I)
                if m and float(m.group(1)) < 24:
                    issues.append((
                        "info", "Accessibility",
                        f"Touch target hint: <{rec['tag']}> inline "
                        f"{dim} {m.group(1)}px is below WCAG 2.5.8 "
                        "minimum 24px - verify rendered size",
                        {"page_url": final_url,
                         "code_snippet": rec.get("snippet", ""),
                         "evidence": {"wcag": WCAG["touch target"],
                                      dim + "_px": float(m.group(1))}}))
                    break
    # Inputs relying on placeholder only (no label, no aria-label)
    for form in getattr(parser, "forms", []):
        for inp in form.get("inputs", []):
            if inp.get("placeholder") and not inp.get("aria_label") and \
                    inp.get("id") not in getattr(parser, "labels_for", set()) \
                    and inp.get("type") not in ("hidden", "submit"):
                issues.append((
                    "minor", "Accessibility",
                    f"Input '{inp.get('name') or inp.get('id')}' relies "
                    "on placeholder only (no label/aria-label) - "
                    "placeholder is not an accessible name (WCAG 3.3.2)",
                    {"page_url": final_url,
                     "code_snippet": inp.get("snippet", ""),
                     "evidence": {"wcag": WCAG["label"],
                                  "placeholder": inp["placeholder"]}}))
    return issues

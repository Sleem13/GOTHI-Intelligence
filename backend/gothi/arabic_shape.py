"""Deterministic Arabic contextual shaping (Presentation Forms-B) and RTL visual ordering for Pillow PNGs."""

from __future__ import annotations

import re

# (isolated, final, initial, medial) — None if letter does not connect to the following letter
FORMS: dict[str, tuple[str, str, str | None, str | None]] = {
    "\u0621": ("\ufe80", "\ufe80", None, None),          # hamza
    "\u0622": ("\ufe81", "\ufe82", None, None),          # alef madda
    "\u0623": ("\ufe83", "\ufe84", None, None),          # alef hamza above
    "\u0624": ("\ufe85", "\ufe86", None, None),          # waw hamza
    "\u0625": ("\ufe87", "\ufe88", None, None),          # alef hamza below
    "\u0626": ("\ufe89", "\ufe8a", "\ufe8b", "\ufe8c"),  # yeh hamza
    "\u0627": ("\ufe8d", "\ufe8e", None, None),          # alef
    "\u0628": ("\ufe8f", "\ufe90", "\ufe91", "\ufe92"),  # beh
    "\u0629": ("\ufe93", "\ufe94", None, None),          # teh marbuta
    "\u062a": ("\ufe95", "\ufe96", "\ufe97", "\ufe98"),  # teh
    "\u062b": ("\ufe99", "\ufe9a", "\ufe9b", "\ufe9c"),  # theh
    "\u062c": ("\ufe9d", "\ufe9e", "\ufe9f", "\ufea0"),  # jeem
    "\u062d": ("\ufea1", "\ufea2", "\ufea3", "\ufea4"),  # hah
    "\u062e": ("\ufea5", "\ufea6", "\ufea7", "\ufea8"),  # khah
    "\u062f": ("\ufea9", "\ufeaa", None, None),          # dal
    "\u0630": ("\ufeab", "\ufeac", None, None),          # thal
    "\u0631": ("\ufead", "\ufeae", None, None),          # reh
    "\u0632": ("\ufeaf", "\ufeb0", None, None),          # zain
    "\u0633": ("\ufeb1", "\ufeb2", "\ufeb3", "\ufeb4"),  # seen
    "\u0634": ("\ufeb5", "\ufeb6", "\ufeb7", "\ufeb8"),  # sheen
    "\u0635": ("\ufeb9", "\ufeba", "\ufebb", "\ufebc"),  # sad
    "\u0636": ("\ufebd", "\ufebe", "\ufebf", "\ufec0"),  # dad
    "\u0637": ("\ufec1", "\ufec2", "\ufec3", "\ufec4"),  # tah
    "\u0638": ("\ufec5", "\ufec6", "\ufec7", "\ufec8"),  # zah
    "\u0639": ("\ufec9", "\ufeca", "\ufecb", "\ufecc"),  # ain
    "\u063a": ("\ufecd", "\ufece", "\ufecf", "\ufed0"),  # ghain
    "\u0640": ("\u0640", "\u0640", "\u0640", "\u0640"),  # tatweel
    "\u0641": ("\ufed1", "\ufed2", "\ufed3", "\ufed4"),  # feh
    "\u0642": ("\ufed5", "\ufed6", "\ufed7", "\ufed8"),  # qaf
    "\u0643": ("\ufed9", "\ufeda", "\ufedb", "\ufedc"),  # kaf
    "\u0644": ("\ufedd", "\ufede", "\ufedf", "\ufee0"),  # lam
    "\u0645": ("\ufee1", "\ufee2", "\ufee3", "\ufee4"),  # meem
    "\u0646": ("\ufee5", "\ufee6", "\ufee7", "\ufee8"),  # noon
    "\u0647": ("\ufee9", "\ufeea", "\ufeeb", "\ufeec"),  # heh
    "\u0648": ("\ufeed", "\ufeee", None, None),          # waw
    "\u0649": ("\ufeef", "\ufef0", None, None),          # alef maksura
    "\u064a": ("\ufef1", "\ufef2", "\ufef3", "\ufef4"),  # yeh
}

LAM_ALEF: dict[str, tuple[str, str]] = {
    "\u0622": ("\ufef5", "\ufef6"),
    "\u0623": ("\ufef7", "\ufef8"),
    "\u0625": ("\ufef9", "\ufefa"),
    "\u0627": ("\ufefb", "\ufefc"),
}

DIACRITICS = frozenset(chr(cp) for cp in range(0x064B, 0x0660))
LTR_RUN = re.compile(r"%?[A-Za-z0-9][A-Za-z0-9_.:/%+\-, ]*[A-Za-z0-9%][+\-]?|%?[A-Za-z0-9][+\-]?")


def _connects_next(ch: str) -> bool:
    entry = FORMS.get(ch)
    return entry is not None and entry[2] is not None


def _connects_prev(ch: str) -> bool:
    return ch in FORMS and ch != "\u0621"


def shape_word(text: str) -> str:
    """Apply Arabic contextual joining and Lam-Alef ligatures (logical order)."""
    # Strip combining diacritics for clean Pillow bitmap placement without libraqm
    chars = [c for c in text if c not in DIACRITICS]
    out: list[str] = []
    i = 0
    n = len(chars)
    while i < n:
        ch = chars[i]
        if ch not in FORMS:
            out.append(ch)
            i += 1
            continue
        prev_conn = i > 0 and _connects_next(chars[i - 1])
        # Lam-Alef ligature
        if ch == "\u0644" and i + 1 < n and chars[i + 1] in LAM_ALEF:
            iso, fin = LAM_ALEF[chars[i + 1]]
            out.append(fin if prev_conn else iso)
            i += 2
            continue
        next_conn = i + 1 < n and _connects_prev(chars[i + 1]) and _connects_next(ch)
        iso, fin, ini, med = FORMS[ch]
        if prev_conn and next_conn and med is not None:
            out.append(med)
        elif prev_conn:
            out.append(fin)
        elif next_conn and ini is not None:
            out.append(ini)
        else:
            out.append(iso)
        i += 1
    return "".join(out)


def shape_rtl_for_pillow(text: str) -> str:
    """Shape Arabic letters and reorder into visual LTR string for Pillow ImageDraw without libraqm."""
    if not any("\u0600" <= c <= "\u06ff" for c in text):
        return text
    shaped = shape_word(text)
    # Reverse the entire RTL line, mirror paired brackets, then re-reverse embedded LTR runs
    mirror = str.maketrans("()[]{}", ")(][}{")
    visual = shaped[::-1].translate(mirror)
    return LTR_RUN.sub(lambda m: m.group(0)[::-1], visual)

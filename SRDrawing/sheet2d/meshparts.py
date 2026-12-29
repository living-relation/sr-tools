"""Part names: which components are hardware (the BOM, part numbers and Hide hardware; ADR-115) and the component name
of a Fusion occurrence path.

The Fusion mesh reader that also lived here was deleted when the SR Drawing button moved to exact lines from the
STEP (ADR-072: one path per result). The module keeps its name so the add-in's imports stay the same.

Pure Python. No Fusion import.
"""
import json
import os
import re

# The one hardware NAME rule (ADR-115), shipped as data so the IAP uses the same rule: hardware_names.json beside
# this file. Matched on the component name: SR Fastener style codes (SBH-, NHX-, WSL-, PEM SO-/FHS- ...), words like
# screw, nut, washer, standoff, and ISO/DIN screw standards. Connector plugs and terminals, ball screws, lead screws,
# plates, housings, brackets and rails are not hardware (the old viewer's ADR-067 exclusions). Used for the BOM, part
# numbers and Hide hardware.
NAMES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hardware_names.json')


def _load_rule(path=NAMES_FILE):
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    flags = re.ASCII | (re.IGNORECASE if 'i' in data.get('flags', '') else 0)
    return data, re.compile(data['hardware_re'], flags), re.compile(data['not_hardware_re'], flags)


RULE, HARDWARE_RE, NOT_HARDWARE_RE = _load_rule()


# A circuit board by its name, number or description (ADR-383, ADR-386), and what is only made for one: "PCB BRACKET", "COVER, PCB".
BOARD_WORDS = re.compile(r'(?<![A-Z0-9])(?:PCB|PCBA|PWB|PWA|(?:PRINTED )?(?:CIRCUIT|WIRING)[ -]BOARD)S?(?![A-Z0-9])', re.I)
_FOR_ONE = r'(?:BRACKET|MOUNT|HOLDER|ENCLOSURE|BOX|CASE|COVER|LID|HOUSING|TRAY|RACK|PLATE|FRAME|JIG|FIXTURE|STANDOFF|SPACER|CARRIER|CLAMP)S?'
FOR_A_BOARD = re.compile(BOARD_WORDS.pattern + r'[ _-]+(?:MOUNT(?:ING)?[ _-]+)?' + _FOR_ONE + r'(?![A-Z])'
                         r'|^(?:[A-Z]+-\d+[ _;-]+)?' + _FOR_ONE + r'\s*(?:,|FOR(?![A-Z]))', re.I)


def says_board(*texts):
    """True when one of a component's texts calls it a circuit board, and none calls it something made for a board."""
    texts = [str(t or '') for t in texts]
    return any(BOARD_WORDS.search(t) for t in texts) and not any(FOR_A_BOARD.search(t) for t in texts)


def is_hardware(name):
    """True for fasteners and similar hardware by component name. `_` counts as a space ("Power_Nut_Keps_M5")."""
    name = name or ''
    if RULE.get('underscore_is_space'):
        name = name.replace('_', ' ')
    return bool(HARDWARE_RE.search(name)) and not NOT_HARDWARE_RE.search(name)


def path_steps(occ_path):
    """'Assy:1+Screw M3:4' -> ['Assy:1', 'Screw M3:4']. A step ends in ':' and its count, so a '+' inside a name
    ("Motor + Gearbox:1") is part of the name (ADR-292)."""
    return re.sub(r'(:\d+)\+', '\\1\n', occ_path or '').split('\n')


def component_name(occ_path):
    """'Assy:1+Screw M3:4' -> 'Screw M3'."""
    last = path_steps(occ_path)[-1]
    return last.rsplit(':', 1)[0] if ':' in last else last

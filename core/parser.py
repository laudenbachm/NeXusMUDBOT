"""
NeXusMUDBOT - Text Parser
Strips ANSI/VT100 escape codes from BBS output so prompt matching
and logging work on clean plain text regardless of color settings.

Version: 2026.03.22 8:00P
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""

import re

# Matches all common ANSI/VT100 escape sequences used by BBS systems:
#   ESC [ ... m   - color and style codes (e.g. \x1b[1;32m for bold green)
#   ESC [ ... H/f - cursor position
#   ESC [ ... J/K - erase screen/line
#   ESC [ ... A/B/C/D - cursor movement
#   ESC ] ... BEL - OSC sequences (window title, etc.)
#   ESC = ESC >   - keypad mode switches
ANSI_ESCAPE = re.compile(
    r'\x1b'                                         # ESC character (start of sequence)
    r'(?:'
    r'\[[0-9;]*[mGKHJfABCDnhlrsu]'                 # CSI sequences: colors, cursor, erase
    r'|\][^\x07\x1b]*(?:\x07|\x1b\\)'              # OSC sequences: e.g. window title
    r'|[=>]'                                         # Keypad application/numeric mode
    r'|[^[\]()#;?0-9A-Za-z]'                        # Other single-char ESC sequences
    r')'
)

# Matches raw carriage returns that BBS systems often send
CARRIAGE_RETURN = re.compile(r'\r')

# Matches ASCII control characters that BBS systems embed for cursor tricks.
# \x08 is backspace — the BBS sends "\x08 " (backspace + space) repeatedly to
# visually position text, which looks fine in a terminal but breaks text matching.
# We strip the backspace character itself; the trailing spaces are cleaned by .strip().
# Also strips BEL (\x07) and NUL (\x00) which sometimes appear in BBS output.
CONTROL_CHARS = re.compile(r'[\x00\x07\x08]')


def strip_ansi(text: str) -> str:
    """
    Remove all ANSI escape codes, carriage returns, and BBS control characters
    from a string. The result is plain text safe for logging and prompt matching.
    """
    text = ANSI_ESCAPE.sub('', text)
    text = CARRIAGE_RETURN.sub('', text)
    text = CONTROL_CHARS.sub('', text)
    return text


def normalize_line(line: str) -> str:
    """Strip ANSI codes and trim leading/trailing whitespace from a line."""
    return strip_ansi(line).strip()

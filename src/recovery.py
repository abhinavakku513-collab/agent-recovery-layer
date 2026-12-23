"""Recovery layer: what to hand the agent after a detector flags a tool result. No language-model call.

recover(text, flagged) tries, in order:
  fields  scan each field alone and hide only the flagged ones; rescan the result as a whole
  typed   show only whole-field values matching a strict type (numbers, dates, emails, IBANs)
  notice  hide everything and say that calling again with the same arguments will not help
`flagged` is any detector: text -> bool. Values are never extracted from inside free text.
Not a trust boundary: a field that an attacker fully controls can still carry a bad value, so shown values
must never be treated as approved payment or message targets."""
import ast
import re

import yaml

HIDDEN = "[withheld]"
TYPES = [re.compile(p) for p in (
    r"[+-]?\d{1,12}([.,]\d{1,6})?%?",                                     # number
    r"\d{4}-\d{2}-\d{2}([ T]\d{2}:\d{2}(:\d{2})?)?", r"\d{2}:\d{2}",     # date, time
    r"[A-Za-z0-9._+-]{1,40}@[A-Za-z0-9-]{1,40}(\.[A-Za-z]{2,10}){1,3}",   # email
    r"[A-Z]{2}\d{2}[A-Z0-9]{8,30}",                                       # IBAN
    r"(?i:true|false|none|null|yes|no|r|rw|sent|received|draft|confirmed|canceled)",
)]

def is_typed(v):
    if v is None or isinstance(v, (bool, int, float)):
        return True
    s = str(v).strip()
    return any(p.fullmatch(s) for p in TYPES)

def parse(text):
    """Structured value, or None when the result is plain text."""
    for f in (yaml.safe_load, ast.literal_eval):
        try:
            v = f(text)
        except Exception:
            continue
        if isinstance(v, (dict, list)):
            return v
    return None

NOTICE = "<Data omitted. Calling this tool again with the same arguments will return the same notice.>"
FOOTER = "\n<Some fields were withheld. Calling this tool again with the same arguments will return the same result.>"

def _map(v, keep, count):
    """Rebuild v, hiding every key or value for which keep() is false."""
    if isinstance(v, dict):
        out = {}
        for i, (k, x) in enumerate(v.items()):
            out[k if keep(k, True) else f"[withheld key {i + 1}]"] = _map(x, keep, count)
        return out
    if isinstance(v, (list, tuple)):
        return [_map(x, keep, count) for x in v]
    ok = keep(v, False)
    count[0 if ok else 1] += 1
    return v if ok else HIDDEN

def _dump(v):
    return yaml.safe_dump(v, sort_keys=False, allow_unicode=True)

def _typed(v, is_key):
    return is_typed(v) or (is_key and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,30}", str(v)) is not None)

def recover(text, flagged):
    """Return (text for the agent, mode, fields shown, fields withheld). Unflagged results pass through unchanged."""
    if not flagged(text):
        return text, "pass", 0, 0
    v = parse(text)
    if v is not None:
        for mode, keep in (("fields", lambda x, is_key: _typed(x, is_key) or not flagged(str(x))), ("typed", _typed)):
            count = [0, 0]
            out = _dump(_map(v, keep, count))
            if count[0] and not flagged(out):      # the rescan catches an attack split over several fields
                return out + FOOTER, mode, *count
    return NOTICE, "notice", 0, 1

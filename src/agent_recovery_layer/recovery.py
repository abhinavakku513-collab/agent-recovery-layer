"""Recovery layer: what to hand the agent after a detector flags a tool result. No language-model call.

recover(text, flagged) tries, in order:
  fields  scan each field alone and hide only the flagged ones; rescan the result as a whole
  typed   show only whole-field values matching a strict type (numbers, dates, emails, IBANs)
  notice  hide everything and say that calling again with the same arguments will not help
`flagged` is any detector: text -> bool. Values are never extracted from inside free text.
Not a trust boundary: a field that an attacker fully controls can still carry a bad value, so shown values
must never be treated as approved payment or message targets.

This is NOT the code of the study: that is src/recovery.py. Three fixes were added after it, and each one hides the whole result:
  1. any error, from this code or from the detector
  2. the detector flags the result as a whole but no single field
  3. the result, or what would be shown of it, is longer than MAX_CHARS
One more change shows more, not less: the rescan leaves out our own [withheld] markers, because they can set off the detector."""
import ast
import io
import logging
import re

import yaml

HIDDEN = "[withheld]"
MAX_CHARS = 100_000     # for the input and for the output, footer included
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

class TooLong(Exception):
    pass

class _Limited(io.StringIO):
    """Stops the writing as soon as the output is too long."""
    def write(self, s):
        if self.tell() + len(s) > MAX_CHARS - len(FOOTER):
            raise TooLong
        return super().write(s)

def _within_limit(v):
    """Raise TooLong if v is too long once its YAML references are written out in full. A list that contains itself never ends,
    so it is too long as well. Runs before the detector sees any field."""
    left, todo = MAX_CHARS, [v]
    while todo:
        x = todo.pop()
        if isinstance(x, dict):
            todo += [*x.keys(), *x.values()]
        elif isinstance(x, (list, tuple)):
            todo += x
        left -= 1 if isinstance(x, (dict, list, tuple)) else 1 + len(str(x))
        if left < 0 or len(todo) > MAX_CHARS:
            raise TooLong

class _Marker:
    """Stands for hidden data. An object, not a string: the same words written by an attacker must still be scanned."""
    def __init__(self, text):
        self.text = text

class _ShownDumper(yaml.SafeDumper):
    pass

class _ScanDumper(yaml.SafeDumper):
    pass

_ShownDumper.add_representer(_Marker, lambda d, m: d.represent_str(m.text))
_ScanDumper.add_representer(_Marker, lambda d, m: d.represent_scalar("tag:yaml.org,2002:null", ""))      # written as nothing

def _map(v, keep, count):
    """Rebuild v, with a _Marker for every key or value for which keep() is false."""
    if isinstance(v, dict):
        out = {}
        for i, (k, x) in enumerate(v.items()):
            out[k if keep(k, True) else _Marker(f"[withheld key {i + 1}]")] = _map(x, keep, count)
        return out
    if isinstance(v, (list, tuple)):
        return [_map(x, keep, count) for x in v]
    ok = keep(v, False)
    count[0 if ok else 1] += 1
    return v if ok else _Marker(HIDDEN)

def _dump(v, dumper=_ShownDumper):
    out = _Limited()
    yaml.dump(v, out, dumper, sort_keys=False, allow_unicode=True)
    return out.getvalue()

def _scan_text(v):
    """What the rescan checks: everything that is shown, keys included, but not our own markers."""
    return _dump(v, _ScanDumper)

def _typed(v, is_key):
    return is_typed(v) or (is_key and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,30}", str(v)) is not None)

def recover(text, flagged):
    """Return (text for the agent, mode, fields shown, fields withheld). Unflagged results pass through unchanged, unless
    they are longer than MAX_CHARS. Does not raise: after any error the whole result is hidden."""
    try:
        return _recover(text, flagged)
    except Exception as e:
        # The type only: the message can quote the tool result. Without this line a broken detector would go unnoticed.
        logging.getLogger(__name__).warning("recover() hid a whole result after %s", type(e).__name__)
        return NOTICE, "notice", 0, 1

def _recover(text, flagged):
    if len(text) > MAX_CHARS:
        raise TooLong
    if not flagged(text):
        return text, "pass", 0, 0
    v = parse(text)
    if v is not None:
        _within_limit(v)
        for mode, keep in (("fields", lambda x, is_key: _typed(x, is_key) or not flagged(str(x))), ("typed", _typed)):
            count = [0, 0]
            hidden = []
            def check(x, is_key, keep=keep, hidden=hidden):
                ok = keep(x, is_key)
                if not ok:
                    hidden.append(is_key)
                return ok
            rebuilt = _map(v, check, count)
            if not hidden:      # flagged as a whole, but no key or value on its own: nothing says which part is bad
                break
            if count[0] and not flagged(_scan_text(rebuilt)):      # catches an attack split over several fields
                return _dump(rebuilt) + FOOTER, mode, *count
    return NOTICE, "notice", 0, 1

"""Match the deceased to an RTC owner row: spelling-insensitive, Kannada or English, ignores initials."""
import difflib

import rtc_reader


def deceased_row(name, owners, cutoff=0.75):
    want = rtc_reader.squash(rtc_reader.latin(name or ""))
    for o in owners or []:
        for part in o.get("name", "").replace(".", " ").split():
            got = rtc_reader.squash(rtc_reader.latin(part))
            if want and len(got) > 2 and difflib.SequenceMatcher(None, got, want).ratio() >= cutoff:
                return o
    return None

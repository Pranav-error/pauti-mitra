"""Match the deceased to an RTC owner row: spelling-insensitive, Kannada or English, ignores initials."""
import difflib

import rtc_reader


def deceased_row(name, owners, cutoff=0.75):
    # a name may carry a second-script gloss, "ರಾಮಪ್ಪ (Ramappa)": try each word on its own as well as the whole name
    wants = [rtc_reader.squash(rtc_reader.latin(w)) for w in [name or ""] + (name or "").replace("(", " ").replace(")", " ").split()]
    for o in owners or []:
        for part in o.get("name", "").replace(".", " ").replace("(", " ").replace(")", " ").split():
            got = rtc_reader.squash(rtc_reader.latin(part))
            if len(got) > 2 and any(w and difflib.SequenceMatcher(None, got, w).ratio() >= cutoff for w in wants):
                return o
    return None

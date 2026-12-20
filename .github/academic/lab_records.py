"""Strict extraction from Yang Hu's public English publications list.

Only a complete, explicitly accepted record in one publication card is evidence.
No join to project animations or homepage summaries, no inferred acceptance month.
The caller owns transport and must reconcile candidates with existing records.
"""
import hashlib
import re
from collections import Counter
from html.parser import HTMLParser

URL = "https://huyang-thu.github.io/publications.html"
BOOKS = {
    "HPCA": "IEEE International Symposium on High-Performance Computer Architecture",
    "ISCA": "ACM/IEEE Annual International Symposium on Computer Architecture",
    "MICRO": "IEEE/ACM International Symposium on Microarchitecture",
    "ASPLOS": "ACM International Conference on Architectural Support for Programming Languages and Operating Systems",
    "DAC": "ACM/IEEE Design Automation Conference",
    "ASP-DAC": "Asia and South Pacific Design Automation Conference",
    "DATE": "Design, Automation and Test in Europe Conference",
    "ICCAD": "IEEE/ACM International Conference on Computer-Aided Design",
}


class _List(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.cards = []
        self.card = self.capture = None
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = attrs.get("class", "").split()
        if tag in ("template", "script", "style", "noscript"):
            self.skip += 1
            return
        if self.skip:
            return
        if tag == "article" and "pub-entry" in classes:
            self.card = {"attrs": attrs}
            self.capture = None
            return
        if self.card is None:
            return
        if self.capture:
            if tag not in ("a", "strong", "b", "em", "span"):
                self.card["unsafe"] = True
            return
        for element, cls, field in (("h3", None, "title"), ("p", "authors", "authors"),
                                    ("p", "paper-status", "status"), ("div", "pub-meta", "meta")):
            if tag == element and (cls is None or cls in classes):
                if field in self.card or attrs.get("lang","en") != "en":
                    self.card["unsafe"] = True
                self.capture = (tag, field, [])
                break

    def handle_data(self, data):
        if self.capture and not self.skip:
            self.capture[2].append(data)

    def handle_endtag(self, tag):
        if tag in ("template", "script", "style", "noscript"):
            self.skip = max(0, self.skip - 1)
            return
        if self.skip or self.card is None:
            return
        if self.capture and self.capture[0] == tag:
            _, key, chunks = self.capture
            self.card[key] = " ".join("".join(chunks).split())
            self.capture = None
        if tag == "article":
            if self.capture is None and not self.card.get("unsafe"):
                self.cards.append(self.card)
            self.card = self.capture = None


def _normalize(title):
    return re.sub(r"[\W_]", "", title.casefold())


def _record(card):
    a = card["attrs"]
    ident, venue, year = (a.get(k, "") for k in ("id", "data-venue", "data-year"))
    if (card.get("status") != "Accepted" or venue not in BOOKS
            or not re.fullmatch(r"paper-\d+", ident) or not re.fullmatch("20[0-9]{2}", year)):
        return
    label = f"{venue} {year}"
    if card.get("meta") not in (label, label + " Wafer-scale"):
        return
    title = card.get("title", "")
    if not _normalize(title) or re.search(r'[{}\\"<>@]|(?:https?|file):|\.\.\.|…', title, re.I):
        return
    # This page lists names as Given Family. Ambiguous multi-part names, initials,
    # omitted authors, suffixes and contribution annotations require human review.
    names = [n.strip() for n in card.get("authors", "").split(",")]
    if (not {"Guanghong Wu","Yang Hu"}.issubset(names) or len(set(names)) != len(names)
            or any(not re.fullmatch(r"[A-Z][a-zA-Z-]+ [A-Z][a-zA-Z-]+", n) or n.lower()=="et al" for n in names)):
        return
    if card["meta"].endswith(" Wafer-scale") or re.search(r"\bwafer[- ]?scale\b", title, re.I):
        group = "wafer"
    elif re.search(r"\b(?:accelerators?|processors?|circuits?|ASIC|VLSI|FPGA|chips?|chiplets?|PIM|processing-in-memory)\b", title, re.I):
        group = "ic"
    else:
        return
    digest = hashlib.sha256(_normalize(title).encode()).hexdigest()[:16]
    prefix = title.partition(":")[0]
    return {
        "key": "lab-"+digest, "bibkey": "paper"+digest, "group":group,
        "public":True, "status":"accepted", "source":URL+"#"+ident,
        "title": title, "short": prefix if re.fullmatch(r"[A-Za-z][\w-]{1,24}",prefix) else title,
        "authors":[family+", "+given for given,family in (n.split() for n in names)],
        "venue": label, "book":BOOKS[venue], "year":int(year),
    }


def discover(fetch):
    """Return complete candidate records. Empty author blocks never establish attribution."""
    parser = _List()
    parser.feed(fetch(URL))
    parser.close()
    if not parser.cards:
        raise ValueError("No publication cards found. Check the source or markup.")
    titles = Counter(_normalize(c.get("title","")) for c in parser.cards)
    ids = Counter(c["attrs"].get("id","") for c in parser.cards)
    records = []
    for card in parser.cards:
        if titles[_normalize(card.get("title",""))] != 1 or ids[card["attrs"].get("id","")] != 1:
            continue
        item = _record(card)
        if item is not None:
            records.append(item)
    return records

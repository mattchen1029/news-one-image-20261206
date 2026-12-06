#!/usr/bin/env python3
"""news-one-image-20261206: Sunday 6 December 2026 front page.

Draws a 1024x1024 newspaper front page summing up the world news of
Sunday 6 December 2026 (UTC): one lead story plus six smaller stories
and an "And finally" item, each naming its source and the date
6 December 2026, each with a small illustration.

Pure Python standard library only (os, struct, zlib): no network, no
third-party packages, no file reads outside this repository. The
illustrations in assets/ were made for this entry and ship with it.
Writes entry.png to $MAKEFUN_OUTPUT_DIR, or /output/entry.png.
"""
import os
import struct
import zlib

W, H = 1024, 1024

# ---------------------------------------------------------------- PNG codec
# Minimal PNG reader: 8-bit, non-interlaced, colour types 0 (grey), 2 (RGB),
# 3 (palette), 4 (grey+alpha), 6 (RGBA). Returns (width, height, rgb bytes).


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def read_png(path):
    with open(path, "rb") as f:
        data = f.read()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG: " + path
    pos, idat, plte, trns = 8, bytearray(), None, None
    width = height = bitdepth = ctype = None
    while pos < len(data):
        (ln,) = struct.unpack(">I", data[pos:pos + 4])
        typ = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + ln]
        if typ == b"IHDR":
            width, height, bitdepth, ctype, comp, filt, inter = struct.unpack(
                ">IIBBBBB", chunk)
            assert bitdepth == 8, "bit depth 8 only: " + path
            assert inter == 0, "interlaced PNG not supported: " + path
            assert ctype in (0, 2, 3, 4, 6), "colour type: " + path
        elif typ == b"PLTE":
            plte = chunk
        elif typ == b"tRNS":
            trns = chunk
        elif typ == b"IDAT":
            idat += chunk
        elif typ == b"IEND":
            break
        pos += 12 + ln
    raw = zlib.decompress(bytes(idat))
    ch = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    stride = width * ch
    out = bytearray(width * height * 3)
    prev = bytearray(stride)
    p = 0
    for y in range(height):
        ft = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if ft == 0:
            pass
        elif ft == 1:
            for i in range(ch, stride):
                line[i] = (line[i] + line[i - ch]) & 255
        elif ft == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif ft == 3:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif ft == 4:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                b = prev[i]
                c = prev[i - ch] if i >= ch else 0
                line[i] = (line[i] + _paeth(a, b, c)) & 255
        else:
            raise ValueError("bad PNG filter")
        prev = line
        dst = y * width * 3
        if ctype == 2:
            out[dst:dst + width * 3] = line
        elif ctype == 6:
            for x in range(width):
                s = x * 4
                out[dst + x * 3:dst + x * 3 + 3] = line[s:s + 3]
        elif ctype == 0:
            for x in range(width):
                g = line[x]
                out[dst + x * 3:dst + x * 3 + 3] = bytes((g, g, g))
        elif ctype == 4:
            for x in range(width):
                g = line[x * 2]
                out[dst + x * 3:dst + x * 3 + 3] = bytes((g, g, g))
        elif ctype == 3:
            for x in range(width):
                idx = line[x] * 3
                out[dst + x * 3:dst + x * 3 + 3] = plte[idx:idx + 3]
    return width, height, bytes(out)


def write_png(path, width, height, rgb):
    """Write RGB bytes as PNG, choosing the best filter per scanline."""
    raw = bytearray()
    prev = bytes(width * 3)
    for y in range(height):
        row = rgb[y * width * 3:(y + 1) * width * 3]
        best, best_score = 0, None
        for ft in range(5):
            if ft == 0:
                f = row
            elif ft == 1:
                f = bytes((row[i] - (row[i - 3] if i >= 3 else 0)) & 255
                          for i in range(len(row)))
            elif ft == 2:
                f = bytes((row[i] - prev[i]) & 255 for i in range(len(row)))
            elif ft == 3:
                f = bytes((row[i] - (((row[i - 3] if i >= 3 else 0)
                                      + prev[i]) >> 1)) & 255
                          for i in range(len(row)))
            else:
                buf = bytearray(len(row))
                for i in range(len(row)):
                    a = row[i - 3] if i >= 3 else 0
                    b = prev[i]
                    c = prev[i - 3] if i >= 3 else 0
                    buf[i] = (row[i] - _paeth(a, b, c)) & 255
                f = bytes(buf)
            score = sum(v if v < 128 else 256 - v for v in f)
            if best_score is None or score < best_score:
                best, best_score, best_row = ft, score, f
        raw.append(best)
        raw += best_row
        prev = row
    comp = zlib.compress(bytes(raw), 9)

    def chunk(typ, payload):
        c = struct.pack(">I", len(payload)) + typ + payload
        return c + struct.pack(">I", zlib.crc32(typ + payload) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# ---------------------------------------------------------------- 5x7 font
# Glyphs drawn on a 5-wide, 7-tall grid; '#' is ink. Written for this
# entry. Unknown characters render as a hollow box so gaps are visible.
_FONT = {}


def _g(ch, rows):
    assert len(rows) == 7 and all(len(r) == 5 for r in rows), ch
    _FONT[ch] = rows


_g("A", ["01110", "10001", "10001", "11111", "10001", "10001", "10001"])
_g("B", ["11110", "10001", "10001", "11110", "10001", "10001", "11110"])
_g("C", ["01110", "10001", "10000", "10000", "10000", "10001", "01110"])
_g("D", ["11110", "10001", "10001", "10001", "10001", "10001", "11110"])
_g("E", ["11111", "10000", "10000", "11110", "10000", "10000", "11111"])
_g("F", ["11111", "10000", "10000", "11110", "10000", "10000", "10000"])
_g("G", ["01110", "10001", "10000", "10111", "10001", "10001", "01111"])
_g("H", ["10001", "10001", "10001", "11111", "10001", "10001", "10001"])
_g("I", ["01110", "00100", "00100", "00100", "00100", "00100", "01110"])
_g("J", ["00111", "00010", "00010", "00010", "00010", "10010", "01100"])
_g("K", ["10001", "10010", "10100", "11000", "10100", "10010", "10001"])
_g("L", ["10000", "10000", "10000", "10000", "10000", "10000", "11111"])
_g("M", ["10001", "11011", "10101", "10101", "10001", "10001", "10001"])
_g("N", ["10001", "11001", "10101", "10011", "10001", "10001", "10001"])
_g("O", ["01110", "10001", "10001", "10001", "10001", "10001", "01110"])
_g("P", ["11110", "10001", "10001", "11110", "10000", "10000", "10000"])
_g("Q", ["01110", "10001", "10001", "10001", "10101", "10010", "01101"])
_g("R", ["11110", "10001", "10001", "11110", "10100", "10010", "10001"])
_g("S", ["01111", "10000", "10000", "01110", "00001", "00001", "11110"])
_g("T", ["11111", "00100", "00100", "00100", "00100", "00100", "00100"])
_g("U", ["10001", "10001", "10001", "10001", "10001", "10001", "01110"])
_g("V", ["10001", "10001", "10001", "10001", "10001", "01010", "00100"])
_g("W", ["10001", "10001", "10001", "10101", "10101", "10101", "01010"])
_g("X", ["10001", "10001", "01010", "00100", "01010", "10001", "10001"])
_g("Y", ["10001", "10001", "01010", "00100", "00100", "00100", "00100"])
_g("Z", ["11111", "00001", "00010", "00100", "01000", "10000", "11111"])
_g("a", ["00000", "00000", "01110", "00001", "01111", "10001", "01111"])
_g("b", ["10000", "10000", "11110", "10001", "10001", "10001", "11110"])
_g("c", ["00000", "00000", "01110", "10001", "10000", "10001", "01110"])
_g("d", ["00001", "00001", "01111", "10001", "10001", "10001", "01111"])
_g("e", ["00000", "00000", "01110", "10001", "11111", "10000", "01110"])
_g("f", ["00110", "01001", "01000", "11110", "01000", "01000", "01000"])
_g("g", ["00000", "01111", "10001", "10001", "01111", "00001", "01110"])
_g("h", ["10000", "10000", "11110", "10001", "10001", "10001", "10001"])
_g("i", ["00100", "00000", "01100", "00100", "00100", "00100", "01110"])
_g("j", ["00010", "00000", "00110", "00010", "00010", "10010", "01100"])
_g("k", ["10000", "10000", "10010", "10100", "11000", "10100", "10010"])
_g("l", ["01100", "00100", "00100", "00100", "00100", "00100", "01110"])
_g("m", ["00000", "00000", "11010", "10101", "10101", "10101", "10101"])
_g("n", ["00000", "00000", "11110", "10001", "10001", "10001", "10001"])
_g("o", ["00000", "00000", "01110", "10001", "10001", "10001", "01110"])
_g("p", ["00000", "00000", "11110", "10001", "10001", "11110", "10000"])
_g("q", ["00000", "00000", "01111", "10001", "10001", "01111", "00001"])
_g("r", ["00000", "00000", "10110", "11001", "10000", "10000", "10000"])
_g("s", ["00000", "00000", "01111", "10000", "01110", "00001", "11110"])
_g("t", ["00100", "00100", "11110", "00100", "00100", "00100", "00010"])
_g("u", ["00000", "00000", "10001", "10001", "10001", "10011", "01101"])
_g("v", ["00000", "00000", "10001", "10001", "10001", "01010", "00100"])
_g("w", ["00000", "00000", "10001", "10001", "10101", "10101", "01010"])
_g("x", ["00000", "00000", "10001", "01010", "00100", "01010", "10001"])
_g("y", ["00000", "00000", "10001", "10001", "01111", "00001", "01110"])
_g("z", ["00000", "00000", "11111", "00010", "00100", "01000", "11111"])
_g("0", ["01110", "10001", "10011", "10101", "11001", "10001", "01110"])
_g("1", ["00100", "01100", "00100", "00100", "00100", "00100", "01110"])
_g("2", ["01110", "10001", "00001", "00110", "01000", "10000", "11111"])
_g("3", ["11111", "00010", "00100", "00010", "00001", "10001", "01110"])
_g("4", ["00010", "00110", "01010", "10010", "11111", "00010", "00010"])
_g("5", ["11111", "10000", "11110", "00001", "00001", "10001", "01110"])
_g("6", ["00110", "01000", "10000", "11110", "10001", "10001", "01110"])
_g("7", ["11111", "00001", "00010", "00100", "01000", "01000", "01000"])
_g("8", ["01110", "10001", "10001", "01110", "10001", "10001", "01110"])
_g("9", ["01110", "10001", "10001", "01111", "00001", "00010", "01100"])
_g(" ", ["00000", "00000", "00000", "00000", "00000", "00000", "00000"])
_g(".", ["00000", "00000", "00000", "00000", "00000", "01100", "01100"])
_g(",", ["00000", "00000", "00000", "00000", "01100", "00100", "01000"])
_g(":", ["00000", "01100", "01100", "00000", "01100", "01100", "00000"])
_g(";", ["00000", "01100", "01100", "00000", "01100", "00100", "01000"])
_g("!", ["00100", "00100", "00100", "00100", "00100", "00000", "00100"])
_g("?", ["01110", "10001", "00001", "00110", "00100", "00000", "00100"])
_g("'", ["00100", "00100", "01000", "00000", "00000", "00000", "00000"])
_g('"', ["01010", "01010", "00000", "00000", "00000", "00000", "00000"])
_g("(", ["00010", "00100", "01000", "01000", "01000", "00100", "00010"])
_g(")", ["01000", "00100", "00010", "00010", "00010", "00100", "01000"])
_g("-", ["00000", "00000", "00000", "01110", "00000", "00000", "00000"])
_g("\u2014", ["00000", "00000", "00000", "11111", "00000", "00000", "00000"])
_g("/", ["00001", "00010", "00010", "00100", "01000", "01000", "10000"])
_g("%", ["11001", "11010", "00010", "00100", "01000", "01011", "10011"])
_g("&", ["01100", "10010", "10100", "01000", "10101", "10010", "01101"])
_g("+", ["00000", "00100", "00100", "11111", "00100", "00100", "00000"])
_g("=", ["00000", "00000", "11111", "00000", "11111", "00000", "00000"])
_g("$", ["00100", "01111", "10100", "01110", "00101", "11110", "00100"])
_g("\u00b7", ["00000", "00000", "00000", "01100", "01100", "00000", "00000"])
_g("[", ["01110", "01000", "01000", "01000", "01000", "01000", "01110"])
_g("]", ["01110", "00010", "00010", "00010", "00010", "00010", "01110"])
_BOX = ["11111", "10001", "10001", "10001", "10001", "10001", "11111"]

# ---------------------------------------------------------------- canvas

PAPER = (246, 241, 227)
INK = (25, 21, 18)
MUTED = (90, 83, 72)
RED = (156, 43, 35)
RULE = (25, 21, 18)


class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bg * (w * h))

    def set(self, x, y, rgb):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(rgb)

    def fill(self, x, y, w, h, rgb):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(rgb) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def hline(self, x, y, w, rgb, thick=1):
        self.fill(x, y, w, thick, rgb)

    def vline(self, x, y, h, rgb, thick=1):
        self.fill(x, y, thick, h, rgb)

    def frame(self, x, y, w, h, rgb, thick=1):
        self.hline(x, y, w, rgb, thick)
        self.hline(x, y + h - thick, w, rgb, thick)
        self.vline(x, y, h, rgb, thick)
        self.vline(x + w - thick, y, h, rgb, thick)

    def blit(self, x, y, iw, ih, rgb):
        for yy in range(ih):
            sy = y + yy
            if sy < 0 or sy >= self.h:
                continue
            src = yy * iw * 3
            dst = (sy * self.w + x) * 3
            self.px[dst:dst + iw * 3] = rgb[src:src + iw * 3]

    def text(self, x, y, s, scale, rgb, bold=False):
        """Draw text; returns width in pixels. Bold adds a 1px offset copy."""
        cx = x
        for ch in s:
            rows = _FONT.get(ch, _BOX)
            for ry in range(7):
                line = rows[ry]
                for rx in range(5):
                    if line[rx] == "1":
                        self.fill(cx + rx * scale, y + ry * scale,
                                  scale, scale, rgb)
                        if bold:
                            self.fill(cx + rx * scale + 1, y + ry * scale,
                                      scale, scale, rgb)
            cx += 6 * scale
        return cx - x - scale

    def text_w(self, s, scale):
        return len(s) * 6 * scale - scale

    def wrap(self, s, width, scale):
        """Greedy word wrap to a pixel width; returns lines (never empty)."""
        maxchars = max(1, (width + scale) // (6 * scale))
        words, lines, cur = s.split(" "), [], ""
        for wd in words:
            while len(wd) > maxchars:  # hard-split a very long word
                lines.append(wd[:maxchars])
                wd = wd[maxchars:]
            trial = (cur + " " + wd).strip()
            if len(trial) <= maxchars:
                cur = trial
            else:
                if cur:
                    lines.append(cur)
                cur = wd
        if cur:
            lines.append(cur)
        return lines or [""]

    def para(self, x, y, s, width, scale, rgb, leading, max_lines=None):
        """Draw a wrapped paragraph; returns lines actually drawn."""
        lines = self.wrap(s, width, scale)
        if max_lines is not None:
            lines = lines[:max_lines]
        for i, ln in enumerate(lines):
            self.text(x, y + i * leading, ln, scale, rgb)
        return len(lines)

# ---------------------------------------------------------------- the news
# Every story was reported on Sunday 6 December 2026 (UTC) by the source
# named on its card. Body text is written without day-of-week words so
# nothing is misdated: the edition date is the masthead date.
DATE = "6 December 2026"

LEAD = {
    "kicker": "STRAIT OF HORMUZ \u00b7 LEAD STORY",
    "headline": "FIVE TANKERS ABLAZE IN HORMUZ",
    "image": "lead.png",
    "body": ("Iran's Revolutionary Guards said five oil tankers were hit "
             "by explosions and fire in the eastern Strait of Hormuz "
             "while moving crude on unauthorised routes. Britain's "
             "maritime agency reported separate strikes off Fujairah. "
             "The AP said it could not verify Iran's account. The strait "
             "carries about a fifth of the world's seaborne oil."),
    "source": "Al Jazeera",
}

STORIES = [
    {
        "headline": "FIRST EXECUTION IN 65 YEARS",
        "image": "forthood.png",
        "body": ("A 14-soldier firing squad executed Nidal Hasan at Fort "
                 "Hood for the 2009 attack that killed 13."),
        "source": "NBC News",
    },
    {
        "headline": "MINE SIEGE ENDS: EIGHT DEAD",
        "image": "rekodiq.png",
        "body": ("Gunmen stormed a Barrick mine in Balochistan and took "
                 "hostages. Eight died; over 1,000 were evacuated."),
        "source": "Dawn",
    },
    {
        "headline": "GAZA BRACES FOR A NEW STORM",
        "image": "gaza.png",
        "body": ("Three storms since November damaged 103,630 tents. "
                 "Winds of 60 km/h are due Sunday."),
        "source": "TRT World",
    },
    {
        "headline": "UKRAINE STRIKES FUEL PLANT",
        "image": "tver.png",
        "body": ("Missiles and drones hit the Redkino plant in Tver "
                 "overnight. Kyiv says it makes cruise-missile fuel."),
        "source": "Kyiv Independent",
    },
    {
        "headline": "CHINA'S ORBITAL WEAPON TEST",
        "image": "space.png",
        "body": ("China fired a weapon from an orbiting satellite in "
                 "October. A US admiral called the test brazen."),
        "source": "Reuters",
    },
    {
        "headline": "NEW YORK MARCHES FOR SLAIN CHEF",
        "image": "march.png",
        "body": ("New Yorkers marched across Brooklyn Bridge for chef "
                 "Jacky Liang, killed in a subway attack."),
        "source": "Al Jazeera",
    },
]

LIGHT = {
    "headline": "AND FINALLY: CORGIS IN CHRISTMAS JUMPERS",
    "image": "corgis.png",
    "body": "Corgis in Christmas jumpers strolled through a London park.",
    "source": "The Manila Times",
}


# ---------------------------------------------------------------- layout

def draw_masthead(cv):
    cv.hline(24, 6, 976, RULE, 4)
    cv.hline(24, 14, 976, RULE, 1)
    title = "THE WORLD IN ONE PAGE"
    tw = cv.text_w(title, 6)
    cv.text((W - tw) // 2, 20, title, 6, INK, bold=True)
    cv.hline(24, 66, 976, RULE, 1)
    cv.text(24, 71, "SUNDAY, 6 DECEMBER 2026", 2, INK, bold=True)
    right = "No. 340"
    cv.text(1000 - cv.text_w(right, 2), 71, right, 2, MUTED)


def draw_lead(cv, assets):
    y0 = 90
    iw, ih, rgb = assets[LEAD["image"]]
    cv.blit(24, y0, iw, ih, rgb)
    cv.frame(24, y0, 470, 320, INK, 1)
    tx, tw = 510, 490
    cv.text(tx, y0 + 8, LEAD["kicker"], 2, RED, bold=True)
    lines = cv.wrap(LEAD["headline"], tw, 4)
    for i, ln in enumerate(lines):
        cv.text(tx, y0 + 30 + i * 36, ln, 4, INK, bold=True)
    body_y = y0 + 30 + len(lines) * 36 + 12
    all_lines = cv.wrap(LEAD["body"], tw, 2)
    for i, ln in enumerate(all_lines[:9]):
        cv.text(tx, body_y + i * 17, ln, 2, INK)
    src = "Source: %s \u00b7 %s" % (LEAD["source"], DATE)
    cv.text(tx, y0 + 296, src, 2, MUTED)
    return len(all_lines)


def draw_card(cv, assets, st, x, y0):
    iw, ih, rgb = assets[st["image"]]
    cv.blit(x, y0, iw, ih, rgb)
    cv.frame(x, y0, 320, 100, INK, 1)
    lines = cv.wrap(st["headline"], 320, 3)
    for i, ln in enumerate(lines):
        cv.text(x, y0 + 108 + i * 26, ln, 3, INK, bold=True)
    body_y = y0 + 108 + len(lines) * 26 + 6
    all_lines = cv.wrap(st["body"], 320, 2)
    for i, ln in enumerate(all_lines[:4]):
        cv.text(x, body_y + i * 15, ln, 2, INK)
    cv.text(x, y0 + 229, "Source: %s" % st["source"], 2, MUTED)
    cv.text(x, y0 + 244, DATE, 2, MUTED)
    return len(all_lines)


def draw_light(cv, assets, y0):
    iw, ih, rgb = assets[LIGHT["image"]]
    cv.blit(24, y0, iw, ih, rgb)
    cv.frame(24, y0, 200, 60, INK, 1)
    tx = 236
    cv.text(tx, y0 + 4, LIGHT["headline"], 3, INK, bold=True)
    cv.text(tx, y0 + 28, LIGHT["body"], 2, INK)
    src = "Source: %s \u00b7 %s" % (LIGHT["source"], DATE)
    cv.text(tx, y0 + 44, src, 2, MUTED)


def build():
    here = os.path.dirname(os.path.abspath(__file__))
    names = {LEAD["image"]} | {s["image"] for s in STORIES} | {LIGHT["image"]}
    assets = {}
    for name in names:
        assets[name] = read_png(os.path.join(here, "assets", name))
    cv = Canvas(W, H, PAPER)
    cv.frame(4, 4, W - 8, H - 8, INK, 1)
    draw_masthead(cv)
    lead_lines = draw_lead(cv, assets)
    cv.hline(24, 418, 976, RULE, 1)
    xs = (24, 352, 680)
    ys = (426, 692)
    body_lines = []
    for row, y0 in enumerate(ys):
        for col, x in enumerate(xs):
            st = STORIES[row * 3 + col]
            body_lines.append(draw_card(cv, assets, st, x, y0))
    draw_light(cv, assets, 958)
    return bytes(cv.px), lead_lines, body_lines


def main():
    rgb, lead_lines, body_lines = build()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    targets = []
    for d in (out_dir, "/output"):
        if d not in targets:
            targets.append(d)
    written = []
    for d in targets:
        try:
            os.makedirs(d, exist_ok=True)
            p = os.path.join(d, "entry.png")
            n = write_png(p, W, H, rgb)
            written.append((p, n))
        except OSError as exc:
            print("could not write", d, exc)
    if not written:
        raise SystemExit("no output directory writable")
    for p, n in written:
        print("wrote", p, n, "bytes")
    print("lead body lines:", lead_lines, "mid body lines:", body_lines)
    assert all(n <= 4 for n in body_lines), "a mid body overflowed 4 lines"
    assert lead_lines <= 9, "lead body overflowed 9 lines"
    return written


if __name__ == "__main__":
    main()

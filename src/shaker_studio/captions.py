"""Captions for short teaching videos: word-level SRT -> corrected words -> short chunks -> SRT or styled ASS -> burn-in.

Works with mixed Arabic / English speech: a chunk never mixes the two scripts, so right-to-left text stays readable.
Burn-in uses FFmpeg's libass (with FriBidi and HarfBuzz) so Arabic letters are joined correctly; FFmpeg's
drawtext filter is not used because it does not shape Arabic.
"""
from __future__ import annotations

import difflib
import os
import re

from . import encode, ffmpeg

ARABIC = re.compile(r"[؀-ۿ]")


# --- reading and correcting -------------------------------------------------------------------------------------

def seconds(stamp: str) -> float:
    h, m, rest = stamp.strip().split(":")
    s, ms = rest.replace(".", ",").split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def stamp(t: float) -> str:
    ms = int(round(max(0.0, t) * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def norm(text: str) -> str:
    return re.sub(r"[^\w؀-ۿ' -]", "", text.lower()).strip()


def read_srt(path: str) -> list[dict]:
    """Every SRT block as {start, end, text}. Word-level SRT (one word per block) gives word timing."""
    items = []
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        for block in re.split(r"\n\s*\n", fh.read()):
            lines = [line.strip() for line in block.splitlines() if line.strip()]
            for i, line in enumerate(lines):
                if "-->" in line:
                    a, b = (seconds(x) for x in line.split("-->"))
                    text = " ".join(lines[i + 1:]).strip()
                    if text:
                        items.append({"start": a, "end": max(b, a + 0.05), "text": text})
                    break
    return items


def correct(words: list[dict], fixes: dict[str, str]) -> tuple[list[dict], list[str]]:
    """fixes = {"wrong words": "right words"}; whole tokens only; timing and end punctuation are kept.
    An empty replacement deletes the words."""
    rules = sorted(((norm(k).split(), v) for k, v in fixes.items()), key=lambda r: -len(r[0]))
    out, i, used = [], 0, []
    while i < len(words):
        for src, dst in rules:
            part = words[i:i + len(src)]
            if src and len(part) == len(src) and [norm(w["text"]) for w in part] == src:
                tail = re.search(r"[.,?!؟،:]+$", part[-1]["text"])
                used.append(" ".join(w["text"] for w in part) + " -> " + dst)
                if dst:
                    out.append({"start": part[0]["start"], "end": part[-1]["end"], "text": dst + (tail.group() if tail else "")})
                i += len(src)
                break
        else:
            out.append(words[i])
            i += 1
    return out, used


def is_key(text: str, keys: list[str]) -> bool:
    t = norm(text)
    return bool(t) and any(t == norm(k) or (len(norm(k)) > 5 and t.startswith(norm(k)[:6])) for k in keys)


# Speech recognisers in Arabic mode often write English words in Arabic letters. To find lesson key words in a
# transcript, both spellings are reduced to a rough consonant skeleton and compared.
AR_SOUND = {"ب": "b", "ف": "f", "ڤ": "f", "ك": "k", "ق": "k", "ج": "j", "غ": "j",
            "س": "s", "ص": "s", "ز": "s", "ث": "s", "ت": "t", "ط": "t", "د": "d",
            "ض": "d", "ل": "l", "م": "m", "ن": "n", "ر": "r", "ه": "h", "ح": "h",
            "ش": "x", "خ": "h"}


def skeleton(text: str) -> str:
    t = norm(text)
    if ARABIC.search(t):
        s = "".join(AR_SOUND.get(c, "") for c in t)
    else:
        t = t.replace("tion", "xn").replace("sion", "jn").replace("ph", "f").replace("ck", "k")
        t = re.sub(r"g(?=[eiy])", "j", t)
        t = re.sub(r"c(?=[eiy])", "s", t)
        s = "".join({"p": "b", "v": "f", "c": "k", "q": "k", "g": "j", "z": "s"}.get(c, c) for c in t if c not in "aeiouwy '-")
    return re.sub(r"(.)\1+", r"\1", s)


def heard_keys(words: list[dict], keys: list[str], threshold: float = 0.88) -> list[tuple[float, str]]:
    """(time, key) for each place a key word was said, in either spelling."""
    targets = {k: skeleton(k) for k in keys}

    def alone(text, k):
        t = targets[k]
        return is_key(text, [k]) or (len(t) >= 4 and difflib.SequenceMatcher(None, skeleton(text), t).ratio() >= threshold)

    hits = []
    for i, w in enumerate(words):
        nxt = words[i + 1]["text"] if i + 1 < len(words) else None
        for k, target in targets.items():
            # A pair of tokens counts only when the next token is not the key word on its own
            # (a recogniser sometimes splits one English word in two).
            pair = nxt is not None and len(target) >= 4 and not alone(nxt, k) and \
                difflib.SequenceMatcher(None, skeleton(w["text"] + " " + nxt), target).ratio() >= threshold
            if alone(w["text"], k) or pair:
                hits.append((round(w["start"], 3), k))
                break
    return hits


# --- chunking ---------------------------------------------------------------------------------------------------

def chunks(words: list[dict], keys: list[str] | None = None, max_words: int = 4, max_chars: int = 24, gap: float = 0.4) -> list[dict]:
    """Short caption chunks; a new chunk starts at a pause, a script change, a sentence end or when the chunk is full."""
    keys = keys or []
    out, cur = [], []

    def close():
        if cur:
            text = " ".join(w["text"] for w in cur).strip()
            out.append({"start": round(cur[0]["start"], 2), "end": round(cur[-1]["end"], 2), "text": text.rstrip(",،"),
                        "lang": "ar" if ARABIC.search(text) else "en",
                        "key": [w["text"].rstrip(".,?!:؟،") for w in cur if is_key(w["text"], keys)]})
            cur.clear()

    for w in words:
        if cur:
            pause = w["start"] - cur[-1]["end"]
            switch = bool(ARABIC.search(w["text"])) != bool(ARABIC.search(cur[-1]["text"]))
            full = len(cur) >= max_words or len(" ".join(x["text"] for x in cur)) + len(w["text"]) > max_chars
            ended = cur[-1]["text"][-1:] in ".?!؟"
            if pause > gap or switch or full or ended:
                close()
        cur.append(w)
    close()
    # Each chunk stays until the next starts (at most 0.5 s after its last word) and at least 0.35 s.
    for i, c in enumerate(out):
        nxt = out[i + 1]["start"] if i + 1 < len(out) else c["end"] + 0.5
        c["end"] = round(min(nxt, max(c["end"] + 0.5, c["start"] + 0.35)), 2)
    return [c for c in out if c["end"] - c["start"] >= 0.12]


def split_words(items: list[dict]) -> list[dict]:
    """Phrase-level SRT -> words with timing shared out by length (for SRTs without word timing)."""
    words = []
    for it in items:
        tokens = it["text"].split()
        total = sum(len(t) for t in tokens) or 1
        at = it["start"]
        for t in tokens:
            d = (it["end"] - it["start"]) * len(t) / total
            words.append({"start": round(at, 3), "end": round(at + d, 3), "text": t})
            at += d
    return words


def retime(items: list[dict], kept_spans: list[list[float]]) -> list[dict]:
    """Move caption times from the source recording onto an edit made of `kept_spans` (as reported by silence.remove).
    Words inside a removed pause are dropped; a caption that crosses a cut is shortened to the part that remains."""
    def to_edit(t):
        done = 0.0
        for s, e in kept_spans:
            if t < s:
                return None, done
            if t <= e:
                return done + t - s, done
            done += e - s
        return None, done

    out = []
    for it in items:
        a, a_floor = to_edit(it["start"])
        b, b_floor = to_edit(it["end"])
        a = a if a is not None else a_floor
        b = b if b is not None else b_floor
        if b - a >= 0.05:
            out.append({**it, "start": round(a, 3), "end": round(b, 3)})
    return out


# --- writing ----------------------------------------------------------------------------------------------------

def write_srt(items: list[dict], path: str) -> str:
    with open(path, "w", encoding="utf-8") as fh:
        for i, c in enumerate(items, 1):
            fh.write(f"{i}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}\n\n")
    return path


def ass_color(hex_color: str) -> str:
    """'#RRGGBB' -> ASS '&H00BBGGRR'."""
    h = hex_color.lstrip("#")
    if not re.fullmatch(r"[0-9A-Fa-f]{6}", h):
        raise ValueError("colour must be #RRGGBB: " + hex_color)
    return f"&H00{h[4:6]}{h[2:4]}{h[0:2]}".upper()


def ass_escape(text: str) -> str:
    return text.replace("\\", "⧵").replace("{", "(").replace("}", ")").replace("\n", " ")


def ass_time(t: float) -> str:
    cs = int(round(max(0.0, t) * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def write_ass(items: list[dict], path: str, width: int = 1080, height: int = 1920, font: str = "Arial", size: int = 72,
              color: str = "#FFFFFF", key_color: str = "#FFC83D", outline: int = 5, margin_v: int = 520) -> str:
    """Styled captions: white text with a dark outline, key words in `key_color`, bottom-centred above `margin_v`."""
    key = ass_color(key_color)
    head = ("[Script Info]\nScriptType: v4.00+\nWrapStyle: 0\nScaledBorderAndShadow: yes\n"
            f"PlayResX: {width}\nPlayResY: {height}\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, "
            "StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            f"Style: Caption,{font},{size},{ass_color(color)},{key},&H00140A1E,&H64000000,-1,0,0,0,100,100,0,0,1,{outline},2,2,60,60,{margin_v},1\n\n"
            "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    lines = []
    for c in items:
        keys = {norm(k) for k in c.get("key", [])}
        tokens = []
        for w in c["text"].split():
            t = ass_escape(w)
            tokens.append(f"{{\\c{key}}}{t}{{\\r}}" if keys and norm(w) in keys else t)
        lines.append(f"Dialogue: 0,{ass_time(c['start'])},{ass_time(c['end'])},Caption,,0,0,0,,{' '.join(tokens)}")
    with open(path, "w", encoding="utf-8-sig") as fh:
        fh.write(head + "\n".join(lines) + "\n")
    return path


def burn(src: str, subtitle: str, out: str, prefer: str = "auto", fonts_dir: str | None = None) -> dict:
    """Burn an .ass or .srt file into the picture with libass. The source is only read."""
    if os.path.abspath(src) == os.path.abspath(out):
        raise ValueError("the output must not be the source")
    folder, name = os.path.split(os.path.abspath(subtitle))
    if re.search(r"[':\\,\[\];]", name):
        raise ValueError("use a subtitle file name without quotes, colons, commas, brackets or semicolons")
    vf = f"subtitles={name}" + (f":fontsdir={os.path.relpath(fonts_dir, folder).replace(os.sep, '/')}" if fonts_dir else "")
    has_audio = ffmpeg.probe(src)["hasAudio"]
    out = os.path.abspath(out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    # FFmpeg runs inside the subtitle folder so the filter never has to escape a Windows path.
    report = encode.encode(["-i", os.path.abspath(src)], out, encode.pick(prefer),
                           ["-vf", vf, "-map", "0:v:0"] + (["-map", "0:a:0"] if has_audio else []), prefer, cwd=folder)
    report["video"] = out
    return report

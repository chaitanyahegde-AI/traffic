"""Terminal styling for NammaRoute: banner, animated task spinners and metric bars.

Pure standard library (ANSI escape codes). Colours switch off automatically when output is
not a terminal (for example in tests or when redirected to a file) or when NO_COLOR is set.
"""
from __future__ import annotations

import os
import shutil
import sys
import threading
import time
from contextlib import contextmanager

_ENABLED = False
COLOR = False


def enable() -> None:
    """Prepare the console once: UTF-8 output and ANSI colours (also on Windows)."""
    global _ENABLED, COLOR
    if _ENABLED:
        return
    _ENABLED = True
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    if os.name == "nt":
        os.system("")  # turns on ANSI escape processing in the Windows console
    COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")


def _rgb(r: int, g: int, b: int) -> str:
    return f"\033[38;2;{r};{g};{b}m" if COLOR else ""


BOLD = "\033[1m"
DIM = "\033[2m"
RESET = "\033[0m"
CYAN = (34, 211, 238)
VIOLET = (167, 139, 250)
GREEN = (52, 211, 153)
AMBER = (251, 191, 36)
ROSE = (244, 63, 94)
GREY = (148, 163, 184)


def paint(text: str, color=CYAN, bold: bool = False, dim: bool = False) -> str:
    if not COLOR:
        return text
    return (BOLD if bold else "") + (DIM if dim else "") + _rgb(*color) + text + RESET


def _gradient(line: str, start=CYAN, end=VIOLET) -> str:
    if not COLOR:
        return line
    n = max(len(line) - 1, 1)
    out = []
    for i, ch in enumerate(line):
        t = i / n
        r, g, b = (round(start[k] + (end[k] - start[k]) * t) for k in range(3))
        out.append(f"\033[38;2;{r};{g};{b}m{ch}")
    return BOLD + "".join(out) + RESET


_LETTERS = {
    "N": ["███╗   ██╗", "████╗  ██║", "██╔██╗ ██║", "██║╚██╗██║", "██║ ╚████║", "╚═╝  ╚═══╝"],
    "A": [" █████╗ ", "██╔══██╗", "███████║", "██╔══██║", "██║  ██║", "╚═╝  ╚═╝"],
    "M": ["███╗   ███╗", "████╗ ████║", "██╔████╔██║", "██║╚██╔╝██║", "██║ ╚═╝ ██║", "╚═╝     ╚═╝"],
    "R": ["██████╗ ", "██╔══██╗", "██████╔╝", "██╔══██╗", "██║  ██║", "╚═╝  ╚═╝"],
    "O": [" ██████╗ ", "██╔═══██╗", "██║   ██║", "██║   ██║", "╚██████╔╝", " ╚═════╝ "],
    "U": ["██╗   ██╗", "██║   ██║", "██║   ██║", "██║   ██║", "╚██████╔╝", " ╚═════╝ "],
    "T": ["████████╗", "╚══██╔══╝", "   ██║   ", "   ██║   ", "   ██║   ", "   ╚═╝   "],
    "E": ["███████╗", "██╔════╝", "█████╗  ", "██╔══╝  ", "███████╗", "╚══════╝"],
}


def banner(subtitle: str = "AI traffic congestion prediction  ·  fastest-route planning") -> None:
    enable()
    width = shutil.get_terminal_size((100, 24)).columns
    word = "NAMMAROUTE"
    rows = ["".join(_LETTERS[c][r] for c in word) for r in range(6)]
    print()
    if width >= len(rows[0]) + 4:
        for row in rows:
            print("  " + _gradient(row))
    else:  # narrow terminal: compact wordmark
        print("  " + _gradient(" ".join(word)))
    print("  " + paint(subtitle, GREY))
    print("  " + paint("Bengaluru · Mumbai · Delhi", VIOLET) + paint("   |   software-only · open source", GREY, dim=True))
    print()


def rule(title: str = "") -> None:
    width = min(shutil.get_terminal_size((100, 24)).columns, 96) - 4
    label = f" {title} " if title else ""
    line = "━━ " + label + "━" * max(width - len(label) - 3, 0)
    print("  " + (paint(line[:3], CYAN) + paint(label, CYAN, bold=True) + paint(line[3 + len(label):], GREY, dim=True) if COLOR else line))


def info(msg: str) -> None:
    print("  " + paint("›", CYAN, bold=True) + " " + msg, flush=True)


def ok(msg: str, detail: str = "") -> None:
    print("  " + paint("✔", GREEN, bold=True) + " " + msg + ("  " + paint(detail, GREY) if detail else ""), flush=True)


def warn(msg: str) -> None:
    print("  " + paint("!", AMBER, bold=True) + " " + paint(msg, AMBER), flush=True)


def fail(msg: str) -> None:
    print("  " + paint("✖", ROSE, bold=True) + " " + paint(msg, ROSE), flush=True)


@contextmanager
def task(label: str):
    """Animated 'scanner' while a slow step runs; prints a ✔ line with the elapsed time when done.

    Usage:  with task("Training XGBoost") as t: ...; t["detail"] = "macro-F1 0.90"
    """
    state = {"detail": ""}
    start = time.perf_counter()
    stop = threading.Event()

    def animate():
        track, i = 14, 0
        while not stop.wait(0.09):
            pos = i % (2 * track - 2)
            pos = pos if pos < track else 2 * track - 2 - pos
            bar = "".join("█" if k == pos else ("▓" if abs(k - pos) == 1 else ("▒" if abs(k - pos) == 2 else "░")) for k in range(track))
            elapsed = time.perf_counter() - start
            sys.stdout.write(f"\r  {paint(bar, CYAN)} {label} {paint(f'{elapsed:5.1f}s', GREY)}   ")
            sys.stdout.flush()
            i += 1

    thread = threading.Thread(target=animate, daemon=True) if COLOR else None
    if thread:
        thread.start()
    else:
        info(label + " ...")
    try:
        yield state
    except BaseException:
        stop.set()
        if thread:
            thread.join()
            sys.stdout.write("\r" + " " * (len(label) + 40) + "\r")
        fail(f"{label} failed")
        raise
    stop.set()
    if thread:
        thread.join()
        sys.stdout.write("\r" + " " * (len(label) + 40) + "\r")
    elapsed = time.perf_counter() - start
    ok(f"{label}", f"{elapsed:.1f}s" + (f" · {state['detail']}" if state["detail"] else ""))


def metric_bar(name: str, value: float, best: bool = False, width: int = 28) -> None:
    filled = round(value * width)
    bar = "█" * filled + "░" * (width - filled)
    color = AMBER if best else CYAN
    tag = paint("  ◀ deployed", AMBER, bold=True) if best else ""
    print(f"  {name:<32} {paint(bar, color)} {paint(f'{value:.3f}', color, bold=True)}{tag}", flush=True)


def ready(url: str, extra: list[str] | None = None) -> None:
    lines = [f"NammaRoute is live  →  {url}"] + (extra or [])
    width = max(len(s) for s in lines) + 4
    top, bottom = "╭" + "─" * width + "╮", "╰" + "─" * width + "╯"
    print()
    print("  " + paint(top, CYAN))
    for i, s in enumerate(lines):
        text = paint(s, GREEN if i == 0 else GREY, bold=(i == 0))
        print("  " + paint("│", CYAN) + "  " + text + " " * (width - len(s) - 2) + paint("│", CYAN))
    print("  " + paint(bottom, CYAN))
    print("  " + paint("Press Ctrl+C to stop.", GREY, dim=True))
    print(flush=True)

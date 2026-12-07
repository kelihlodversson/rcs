#!/usr/bin/env python3
"""Open, edit, save and reload RCS on the resident libaes desktop.

Reuses the pinned pTOS desktop test's PS/2 driver and raw FAT disk fixture.
Requires its desktop-tests configuration with shared libaes.
"""
import argparse
import importlib.util
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


def screen_region(guest, name, left, top, right, bottom):
    guest.screenshot(name)
    with (guest.output / (name + ".ppm")).open("rb") as frame:
        assert frame.readline().strip() == b"P6"
        width, height = map(int, frame.readline().split())
        assert frame.readline().strip() == b"255"
        pixels = frame.read()
    assert 0 <= left < right <= width and 0 <= top < bottom <= height
    assert len(pixels) == width * height * 3
    return b"".join(pixels[(y * width + left) * 3:(y * width + right) * 3]
                    for y in range(top, bottom))


def select_fixture_icon(guest):
    # FILEPBX is the third tree in the unmodified RCS resource.
    guest.move(234, 55)
    guest.double_click()
    time.sleep(0.5)
    guest.move(210, 68)
    guest.click()


def check_drawing_scopes(guest):
    # The selected icon enables the foreground colour tool. Sample the
    # popup away from the mouse pointer.
    select_fixture_icon(guest)
    hover_area = (30, 94, 44, 104)
    before = screen_region(guest, "before-hover", *hover_area)
    guest.move(24, 110)
    assert screen_region(guest, "hover", *hover_area) != before, "RCS toolbar hover is missing"
    guest.move(152, 242)
    assert screen_region(guest, "after-hover", *hover_area) == before, "RCS toolbar hover was not cleared"
    guest.move(24, 110)
    popup_area = (52, 128, 104, 199)
    before = screen_region(guest, "before-palette", *popup_area)
    guest.click()
    guest.move(115, 150)
    assert screen_region(guest, "palette", *popup_area) != before, "RCS colour popup is missing"
    guest.move(670, 400)
    guest.click()
    assert screen_region(guest, "after-palette", *popup_area) == before, "RCS colour popup was not removed"

    # The left edge of the translated icon outline is away from the cursor.
    # Hold the press through GEM's double-click interval before moving.
    drag_area = (460, 208, 476, 236)
    before = screen_region(guest, "before-drag", *drag_area)
    guest.move(210, 68)
    guest.command("mouse_button 1")
    time.sleep(0.9)
    guest.move(480, 220)
    assert screen_region(guest, "drag", *drag_area) != before, "RCS drag outline is missing"
    guest.move(210, 68)
    guest.command("mouse_button 0")
    assert screen_region(guest, "after-drag", *drag_area) == before, "RCS drag outline was not removed"
    guest.key("ctrl-c")


def check_icon_editor(guest, selection):
    def open_editor():
        select_fixture_icon(guest)
        guest.key("alt-e")
        time.sleep(0.8)
        guest.move(570, 260)

    def close_editor():
        guest.key("ctrl-c")
        guest.key("ctrl-c")

    # The pencil edits an initially white tile in the magnifier. Verify
    # one real icon pixel in the small Data preview as well.
    tile = (145, 131, 153, 139)
    pixel = (278, 625, 279, 626)
    open_editor()
    assert screen_region(guest, "before-pencil", *tile) == b"\xff" * 192
    guest.move(150, 131)
    guest.click()
    guest.move(570, 260)
    assert screen_region(guest, "after-pencil", *tile) == b"\x00" * 192, "RCS pencil tile stayed white"
    assert screen_region(guest, "after-pencil-preview", *pixel) == b"\x00" * 3, "RCS icon data stayed white"
    close_editor()

    guest.key("ctrl-m")
    time.sleep(1)
    selection("PIXEL.RSC")
    guest.key("ctrl-o")
    time.sleep(1)
    selection("PIXEL.RSC")
    open_editor()
    assert screen_region(guest, "reopened-pencil", *tile) == b"\x00" * 192, "RCS icon edit did not survive reopen"
    close_editor()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ptos", type=Path, required=True)
    parser.add_argument("--qemu", default="qemu-system-x86_64")
    parser.add_argument("--ovmf-code", required=True)
    parser.add_argument("--ovmf-vars", required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "build/emulator/x32")
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args()
    args.ptos = args.ptos.resolve()
    args.output = args.output.resolve()
    spec = importlib.util.spec_from_file_location(
        "ptos_desktop", args.ptos / "tests/x32_desktop/run.py")
    desktop = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(desktop)
    os.chdir(args.ptos)
    original_run = subprocess.run

    def stage(command, *positional, **keywords):
        # Replace the fixture's test client before it snapshots the FAT image.
        # APPTEST retains the fixture's public desktop launch coordinates.
        if command[0] == "tools/mkhdisk.sh" and Path(command[1]).name == "system.img":
            folder = Path(command[3]).parent
            shutil.copy(ROOT / "build/x32/RCS.PRG", folder / "APPTEST.PRG")
            command = command + [str(ROOT / "build/x32" / name) for name in
                                 ("RCS.RSC", "RCSLOW.RSC", "RCS.DFN", "RCSLOW.DFN")]
        return original_run(command, *positional, **keywords)

    with patch.object(desktop.subprocess, "run", side_effect=stage):
        guest = desktop.Guest(args.output, args)
    try:
        guest.ready(1)
        guest.move(34, 45)
        guest.double_click()
        guest.wait("x32 desktop window OPEN")
        guest.move(135, 8)
        time.sleep(0.25)
        guest.move(135, 44)
        guest.click()
        text = guest.wait("x32 desktop program TARGET")
        point = re.findall(r"x32 desktop program TARGET (\d+) (\d+)", text)[-1]
        guest.move(*map(int, point))
        guest.click()
        guest.key("ctrl-o")
        guest.wait("x32 desktop LAUNCH")
        time.sleep(3)
        guest.screenshot("startup")

        def selection(filename):
            guest.move(600, 320)
            guest.click()
            guest.key("esc")
            for character in filename.lower():
                guest.key("dot" if character == "." else character)
            guest.move(540, 560)
            guest.click()
            time.sleep(3)

        guest.key("ctrl-o")
        time.sleep(1)
        selection("RCS.RSC")
        guest.screenshot("loaded")
        check_drawing_scopes(guest)
        guest.key("ctrl-m")
        time.sleep(1)
        selection("ROUND.RSC")
        guest.screenshot("roundtrip")

        # Remove the first (menu) tree with RCS's standard Edit/Delete shortcut.
        guest.move(120, 60)
        guest.click()
        guest.key("alt-d")
        guest.key("ctrl-m")
        time.sleep(1)
        selection("RESULT.RSC")
        guest.screenshot("edited")
        guest.key("ctrl-o")
        time.sleep(1)
        selection("RESULT.RSC")
        guest.screenshot("reloaded")
        guest.key("ctrl-o")
        time.sleep(1)
        selection("RCS.RSC")
        check_icon_editor(guest, selection)
        guest.key("ctrl-q")
        text = guest.wait(r"x32 desktop CH_EXIT \d+ 0000", regex=True)
        assert "process fault:" not in text, text[-3000:]
        # Let the desktop flush and unmount the guest FAT volume before
        # reading the saved resources with mtools.
        guest.move(85, 8)
        time.sleep(0.3)
        guest.move(100, 252)
        guest.click()
        guest.wait("x32 desktop shutdown poweroff", timeout=35, allow_exit=True)
        assert guest.process.wait(timeout=10) == 0
        for name in ("ROUND.RSC", "RESULT.RSC", "RESULT.DFN"):
            original_run(["mcopy", "-o", "-i", str(guest.root / "system.img") +
                          "@@1048576", "::" + name, str(args.output / name)], check=True)
        golden = (ROOT / "tests/golden/rcs.out.rsc").read_bytes()
        assert (args.output / "ROUND.RSC").read_bytes() == golden
        edited = (args.output / "RESULT.RSC").read_bytes()
        assert struct.unpack_from(">H", edited, 22)[0] == struct.unpack_from(">H", golden, 22)[0] - 1
        assert struct.unpack_from(">H", edited, 20)[0] < struct.unpack_from(">H", golden, 20)[0]
        print("RCS x32: load, popup, drag, icon edit, golden round trip, save, reload and clean exit passed")
    finally:
        guest.close()


if __name__ == "__main__":
    main()

#!/usr/bin/env python3

# Raspberry Pi GPIO Header Tester
# Copyright (C) 2026 RandomDev94
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.


import curses
import time
import os
import sys
import grp
import getpass
import subprocess
import RPi.GPIO as GPIO

# ---------------------------
# GPIO GROUP CHECK (ADDED)
# ---------------------------
def ensure_gpio_access():
    user = os.environ.get("SUDO_USER", getpass.getuser())

    try:
        gpio_group = grp.getgrnam("gpio")
        in_group = user in gpio_group.gr_mem
    except KeyError:
        in_group = False

    if in_group:
        return

    # Not in gpio group
    if os.geteuid() != 0:
        print("You are not in the 'gpio' group and not running as sudo.")
        print("GPIO access requires sudo or membership in the gpio group.")
        print("Please run this script with sudo.")
        sys.exit(1)

    # Running as sudo but not in group
    print(f"User '{user}' is not in the 'gpio' group.")
    print("GPIO will require sudo unless you are added to the gpio group.")
    choice = input("Add user to gpio group now? (y/n): ").strip().lower()

    if choice == 'y':
        try:
            subprocess.run(["usermod", "-aG", "gpio", user], check=True)
            print("User added to gpio group.")
            print("You may need to log out and back in for this to take effect.")
        except Exception as e:
            print("Failed to add user to gpio group:", e)
    else:
        print("Continuing without adding user to gpio group.")

# Run check before curses starts
ensure_gpio_access()

# ---------------------------
# CONFIG
# ---------------------------
BOUNCE_MS = 50

EXCLUDED = {3,5,8,10,27,28}
POWER_3V3 = {1,17}
POWER_5V = {2,4}
GND = {6,9,14,20,25,30,34,39}

BOARD_TO_BCM = {
    3:2,5:3,7:4,8:14,10:15,11:17,12:18,13:27,15:22,16:23,18:24,
    19:10,21:9,22:25,23:11,24:8,26:7,27:0,28:1,
    29:5,31:6,32:12,33:13,35:19,36:16,37:26,38:20,40:21
}

TOP_ROW = list(range(2,41,2))
BOT_ROW = list(range(1,40,2))

TESTABLE = [
    p for p in BOARD_TO_BCM
    if p not in EXCLUDED
]

# ---------------------------
# STATE
# ---------------------------
pin_state = {}
output_state = {}

# ---------------------------
# GPIO INPUT
# ---------------------------
def input_callback(channel):
    pin_state[channel] = GPIO.input(channel)

def setup_input(pull):
    GPIO.cleanup()
    GPIO.setmode(GPIO.BOARD)
    for p in TESTABLE:
        GPIO.setup(p, GPIO.IN, pull_up_down=pull)
        pin_state[p] = GPIO.input(p)
        GPIO.add_event_detect(p, GPIO.BOTH,
                              callback=input_callback,
                              bouncetime=BOUNCE_MS)

# ---------------------------
# GPIO OUTPUT
# ---------------------------
def setup_output():
    GPIO.cleanup()
    GPIO.setmode(GPIO.BOARD)
    for p in TESTABLE:
        GPIO.setup(p, GPIO.OUT)
        GPIO.output(p, 0)
        output_state[p] = 0

# ---------------------------
# CURSES DRAW
# ---------------------------
PIN_W = 6
START_X = 4
START_Y = 6

def pin_label(board):
    if board in POWER_3V3:
        return "3V3", None
    if board in POWER_5V:
        return "5V", None
    if board in GND:
        return "GND", None
    bcm = BOARD_TO_BCM.get(board)
    if bcm is None:
        return "", None
    return f"{bcm}", bcm

def draw_board(stdscr, selected=None, active=None):
    h, w = stdscr.getmaxyx()
    box_w = PIN_W*20 + 8
    box_h = 24

    x0 = (w - box_w)//2
    y0 = START_Y

    stdscr.attron(curses.color_pair(4))
    stdscr.addstr(y0-1, x0, "Raspberry Pi 40-pin Header")
    stdscr.attroff(curses.color_pair(4))

    # Box
    stdscr.attron(curses.color_pair(4))
    for x in range(x0, x0+box_w):
        stdscr.addch(y0, x, curses.ACS_HLINE)
        stdscr.addch(y0+box_h, x, curses.ACS_HLINE)
    for y in range(y0, y0+box_h+1):
        stdscr.addch(y, x0, curses.ACS_VLINE)
        stdscr.addch(y, x0+box_w, curses.ACS_VLINE)
    stdscr.addch(y0, x0, curses.ACS_ULCORNER)
    stdscr.addch(y0, x0+box_w, curses.ACS_URCORNER)
    stdscr.addch(y0+box_h, x0, curses.ACS_LLCORNER)
    stdscr.addch(y0+box_h, x0+box_w, curses.ACS_LRCORNER)
    stdscr.attroff(curses.color_pair(4))

    # Landmarks
    stdscr.addstr(y0+10, x0+box_w-4, "USB")
    stdscr.addstr(y0+15, x0+box_w-4, "USB")
    stdscr.addstr(y0+20, x0+box_w-4, "RJ45")
    stdscr.addstr(y0+22, x0+box_w//3, "HDMI")

    # Top row
    for i, board in enumerate(TOP_ROW):
        x = x0 + 2 + i*PIN_W
        y = y0 + 2
        draw_pin(stdscr, board, x, y, selected, active)

    # Bottom row
    for i, board in enumerate(BOT_ROW):
        x = x0 + 2 + i*PIN_W
        y = y0 + 6
        draw_pin(stdscr, board, x, y, selected, active)

def draw_pin(stdscr, board, x, y, selected, active):
    label, bcm = pin_label(board)

    attr = curses.color_pair(4)

    if board in EXCLUDED:
        attr = curses.color_pair(2)
    elif board in POWER_3V3 or board in POWER_5V or board in GND:
        attr = curses.color_pair(4) | curses.A_DIM

    if active and board in active:
        attr = curses.color_pair(1) | curses.A_BOLD

    if selected == board:
        attr |= curses.A_REVERSE

    stdscr.attron(attr)

    stdscr.addstr(y, x, f"{board:^5}")
    if bcm is not None:
        stdscr.addstr(y+1, x, f"{bcm:^5}")
    else:
        stdscr.addstr(y+1, x, f"{label:^5}")

    stdscr.attroff(attr)

# ---------------------------
# HELPERS
# ---------------------------
def active_list(pull):
    act = []
    for p in TESTABLE:
        v = pin_state.get(p,1)
        if pull == GPIO.PUD_UP and v == 0:
            act.append(p)
        if pull == GPIO.PUD_DOWN and v == 1:
            act.append(p)
    return act

def next_valid(pin, direction):
    rows = TOP_ROW + BOT_ROW
    idx = rows.index(pin)
    while True:
        idx = (idx + direction) % len(rows)
        p = rows[idx]
        if p in TESTABLE:
            return p

# ---------------------------
# INPUT MODE
# ---------------------------
def run_input(stdscr, pull):
    setup_input(pull)
    stdscr.nodelay(True)

    while True:
        stdscr.erase()
        stdscr.addstr(0,0,"INPUT MODE  (M=Menu  Q=Quit)")
        stdscr.addstr(1,0,"3.3V ONLY - Not 5V tolerant")

        act = active_list(pull)
        draw_board(stdscr, active=act)

        stdscr.addstr(3,0,f"Active: {', '.join('B'+str(p) for p in act)}")

        stdscr.refresh()
        time.sleep(0.05)

        c = stdscr.getch()
        if c in (ord('q'), ord('Q')):
            GPIO.cleanup(); sys.exit(0)
        if c in (ord('m'), ord('M')):
            GPIO.cleanup(); return

# ---------------------------
# OUTPUT MANUAL
# ---------------------------
def run_output_manual(stdscr):
    setup_output()
    stdscr.nodelay(True)

    sel = TESTABLE[0]

    while True:
        stdscr.erase()
        stdscr.addstr(0,0,"OUTPUT MANUAL  (Arrows move, SPACE toggle)")
        stdscr.addstr(1,0,"220Ω resistor recommended")

        active = [p for p,v in output_state.items() if v]
        draw_board(stdscr, selected=sel, active=active)

        stdscr.refresh()
        time.sleep(0.03)

        c = stdscr.getch()
        if c == curses.KEY_RIGHT:
            sel = next_valid(sel,1)
        elif c == curses.KEY_LEFT:
            sel = next_valid(sel,-1)
        elif c == curses.KEY_UP:
            sel = next_valid(sel,-20)
        elif c == curses.KEY_DOWN:
            sel = next_valid(sel,20)
        elif c == ord(' '):
            output_state[sel] ^= 1
            GPIO.output(sel, output_state[sel])
        elif c in (ord('q'), ord('Q')):
            GPIO.cleanup(); sys.exit(0)
        elif c in (ord('m'), ord('M')):
            GPIO.cleanup(); return

# ---------------------------
# OUTPUT PIN-BY-PIN
# ---------------------------
def run_output_step(stdscr):
    setup_output()
    order = [p for p in TOP_ROW+BOT_ROW if p in TESTABLE]
    idx = 0
    stdscr.nodelay(False)

    while True:
        sel = order[idx]

        for p in TESTABLE:
            state = (p == sel)
            output_state[p] = int(state)
            GPIO.output(p, state)

        stdscr.erase()
        stdscr.addstr(0,0,"OUTPUT PIN-BY-PIN (N next, B previous)")
        draw_board(stdscr, selected=sel, active=[sel])
        stdscr.refresh()

        c = stdscr.getch()
        if c in (ord('n'), ord('N')):
            idx = (idx+1)%len(order)
        elif c in (ord('b'), ord('B')):
            idx = (idx-1)%len(order)
        elif c in (ord('m'), ord('M')):
            GPIO.cleanup(); return
        elif c in (ord('q'), ord('Q')):
            GPIO.cleanup(); sys.exit(0)

# ---------------------------
# MENUS
# ---------------------------
def input_menu(stdscr):
    while True:
        stdscr.erase()
        stdscr.addstr(0,0,"INPUT TEST")
        stdscr.addstr(1,0,"Pull-UP = switch to GND")
        stdscr.addstr(2,0,"Pull-DOWN = switch to 3.3V")
        stdscr.addstr(4,0,"1) Pull-UP")
        stdscr.addstr(5,0,"2) Pull-DOWN")
        stdscr.addstr(7,0,"M=Menu  Q=Quit")
        stdscr.refresh()

        c = stdscr.getch()
        if c == ord('1'):
            run_input(stdscr, GPIO.PUD_UP)
        elif c == ord('2'):
            run_input(stdscr, GPIO.PUD_DOWN)
        elif c in (ord('m'), ord('M')):
            return
        elif c in (ord('q'), ord('Q')):
            sys.exit(0)

def output_menu(stdscr):
    while True:
        stdscr.erase()
        stdscr.addstr(0,0,"OUTPUT TEST")
        stdscr.addstr(1,0,"Use ~220Ω series resistor")
        stdscr.addstr(3,0,"1) Manual")
        stdscr.addstr(4,0,"2) Pin-by-pin")
        stdscr.addstr(6,0,"M=Menu  Q=Quit")
        stdscr.refresh()

        c = stdscr.getch()
        if c == ord('1'):
            run_output_manual(stdscr)
        elif c == ord('2'):
            run_output_step(stdscr)
        elif c in (ord('m'), ord('M')):
            return
        elif c in (ord('q'), ord('Q')):
            sys.exit(0)

def main_menu(stdscr):
    while True:
        stdscr.erase()
        stdscr.addstr(0,0,"MAIN MENU")
        stdscr.addstr(1,0,"GPIO is 3.3V ONLY - Not 5V tolerant")
        stdscr.addstr(2,0,"Excluded: 3,5 I2C1 | 8,10 UART | 27,28 I2C0")
        stdscr.addstr(4,0,"1) Input test")
        stdscr.addstr(5,0,"2) Output test")
        stdscr.addstr(7,0,"Q=Quit")
        stdscr.refresh()

        c = stdscr.getch()
        if c == ord('1'):
            input_menu(stdscr)
        elif c == ord('2'):
            output_menu(stdscr)
        elif c in (ord('q'), ord('Q')):
            break

# ---------------------------
# INIT
# ---------------------------
def main(stdscr):
    curses.curs_set(0)
    curses.start_color()

    curses.init_pair(1, curses.COLOR_GREEN, curses.COLOR_BLACK)
    curses.init_pair(2, curses.COLOR_RED, curses.COLOR_BLACK)
    curses.init_pair(4, curses.COLOR_WHITE, curses.COLOR_BLACK)

    main_menu(stdscr)
    GPIO.cleanup()

if __name__ == "__main__":
    curses.wrapper(main)

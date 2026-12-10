"""
runner.py - Shared helpers: the list of project programs, their expected
answers, and functions that assemble + run them and collect the metrics.
Used by main.py (console), gui.py (window) and the tests.
"""

import os
import config
from assembler import assemble_file
from simulator import CPU

BASE = os.path.dirname(os.path.abspath(__file__))
PROG_DIR = os.path.join(BASE, "programs")
OUT_DIR = os.path.join(BASE, "output")

a, b, N = config.a, config.b, config.N
ARR = config.ARRAY

# name -> (file, {address: expected value}, short description)
PROGRAMS = {
    "Program 1": ("p1_add_sub.asm",
                  {200: (a + b) & 0xFFFF, 201: (a - b) & 0xFFFF},
                  "a + b and a - b"),
    "Program 2": ("p2_n_times_7.asm", {250: N * 7}, config.PROGRAM2_TEXT),
    "Program 3": ("p3_count_25.asm", {251: ARR.count(25)}, config.PROGRAM3_TEXT),
    "P2 Optimized": ("p2_optimized.asm", {250: N * 7}, "N x 7 with DJNZ"),
    "P3 Optimized": ("p3_optimized.asm", {251: ARR.count(25)}, "count 25s with DJNZ"),
    "XOR Demo": ("xor_demo.asm", {210: 0xF0 ^ 0x3C}, "assigned XOR instruction"),
}


def path_of(name):
    return os.path.join(PROG_DIR, PROGRAMS[name][0])


def run_program(name, m=None):
    """Assemble and run one named program. Returns (prog, cpu, checks)."""
    prog = assemble_file(path_of(name))
    cpu = CPU(prog.memory, m=m)
    cpu.run()
    checks = []
    for addr, want in PROGRAMS[name][1].items():
        got = cpu.memory[addr]
        checks.append((addr, want, got, want == got))
    return prog, cpu, checks


def run_all(m=None):
    """Run every program; returns {name: (prog, cpu, checks)}."""
    return {name: run_program(name, m) for name in PROGRAMS}


def memory_sweep(names=("Program 1", "Program 2", "Program 3"), ms=range(1, 6)):
    """Total cycles of each program when M goes from 1 to 5."""
    out = {}
    for name in names:
        out[name] = [run_program(name, m)[1].cycles for m in ms]
    return list(ms), out

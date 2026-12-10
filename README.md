<p align="center">
  <img src="assets/amour_logo_full.png" width="90" alt="AMOUR logo">
</p>

<h1 align="center">AMOUR CPU</h1>
<p align="center"><b>A 16-bit processor designed from scratch, with its own two-pass assembler, a cycle-counting simulator, a desktop studio and a web app.</b><br>
Computer Architecture Lab (CSL-327) · Bahria University, Islamabad E-8 Campus</p>

<p align="center">
  <img src="docs/screenshots/amour_demo.gif" width="900" alt="AMOUR running Program 2 step by step in the browser">
</p>

## What it is

AMOUR is a small processor that exists entirely in software. We designed its instruction set, wrote the assembler that turns AMOUR assembly into machine code, and built the processor that fetches, decodes and executes that machine code one word at a time while counting every clock cycle.

- **16-bit words**, 8 registers (R0–R7), 256 words of memory, Z and N flags
- **16 instructions**: 14 standard ones, an assigned `XOR`, and our own **`DJNZ`** (decrement and jump if not zero)
- **Opcodes generated from a key** (K = 4) computed from our enrollment numbers, so the machine code is unique to our group
- **Two-pass assembler** with labels, `DATA`, named constants (`EQU`) and clear errors with line numbers
- **Simulator** that works only from machine code, with a full trace, instruction count, cycles, CPI and memory accesses
- **Two interfaces**: a web app (Python server + browser) and a desktop app (Tkinter)
- **Seven performance graphs**, including how total cycles change as memory gets slower
- **11 automated tests**, and every result cross-checked in EMU8086

## Run it

```bash
pip install -r requirements.txt
python web.py        # web app, opens http://127.0.0.1:8600
python gui.py        # desktop CPU Studio
python main.py       # console: listings, traces, metrics, graphs
python -m unittest discover -s tests -v
```

On Windows you can double-click `setup_and_test.bat` once, then `run_web.bat` or `run_gui.bat`.

## Screenshots

| Web simulator | Performance |
|---|---|
| ![Web simulator](docs/screenshots/web_simulator.png) | ![Performance](docs/screenshots/web_performance.png) |
| **Processor design** | **Desktop CPU Studio** |
| ![Design](docs/screenshots/web_design.png) | ![Desktop](docs/screenshots/desktop_studio.png) |

## Instruction set (K = 4)

| Instr. | Opcode | Format | Meaning | Cycles |
|---|---|---|---|---|
| HLT | 4 | none | stop | 1 |
| LDI rd, value | 5 | immediate | rd = value | 1 |
| LD rd, addr | 6 | immediate | rd = mem[addr] | M |
| ST rd, addr | 7 | immediate | mem[addr] = rd | M |
| LDX rd, rs | 8 | register | rd = mem[rs] | M |
| STX rd, rs | 9 | register | mem[rs] = rd | M |
| MOV rd, rs | A | register | rd = rs | 1 |
| ADD rd, rs | B | register | rd = rd + rs (Z, N) | 1 |
| SUB rd, rs | C | register | rd = rd − rs (Z, N) | 1 |
| CMP rd, rs | D | register | flags of rd − rs | 1 |
| JMP addr | E | jump | always | 2 |
| JZ addr | F | jump | if Z = 1 | 2 / 1 |
| JNZ addr | 0 | jump | if Z = 0 | 2 / 1 |
| JN addr | 1 | jump | if N = 1 | 2 / 1 |
| XOR rd, rs | 2 | register | rd = rd XOR rs (Z, N) | 1 |
| **DJNZ rd, addr** | **3** | register-jump | rd − 1, jump if not zero | 2 / 1 |

Every instruction is one 16-bit word: `opcode | rd | rs | 0`, `opcode | rd | 8-bit value`, or `opcode | 0 | 8-bit address`.

## Results (memory cost M = 2)

| Program | Answer | Instructions | Cycles | CPI |
|---|---|---|---|---|
| a + b and a − b | 271, −53 | 9 | 13 | 1.44 |
| N × 7 by repeated addition | 42 | 26 | 32 | 1.23 |
| Count of 25s in an array | 2 | 57 | 79 | 1.39 |
| N × 7 with **DJNZ** | 42 | 19 | **25** | 1.32 |
| Count of 25s with **DJNZ** | 2 | 49 | **71** | 1.45 |

Our own `DJNZ` instruction replaces `SUB` + `JNZ` at the end of every loop and cut cycles by **22%** and **10%**.

<p align="center">
  <img src="docs/screenshots/2_original_vs_optimized.png" width="48%">
  <img src="docs/screenshots/6_memory_speed.png" width="48%">
</p>

## Project layout

| File | Purpose |
|---|---|
| `config.py` | Group parameters, computed from the enrollment numbers |
| `isa.py` | Opcode table, formats, cycle costs, encoder and disassembler |
| `assembler.py` | Two-pass assembler |
| `simulator.py` | Fetch / decode / execute, counters and trace |
| `runner.py` | Programs, expected answers, memory-speed sweep |
| `charts.py` | Matplotlib graphs |
| `web.py`, `web/` | Web app (standard-library server + HTML/JS) |
| `gui.py` | Desktop CPU Studio (Tkinter) |
| `main.py` | Console version |
| `programs/` | AMOUR assembly programs |
| `emu8086/` | The same algorithms in 8086 assembly |
| `tests/` | 11 automated tests |

## Team

**Mansour Fakhri** and **Usman Tariq**, BS Computer Science, Bahria University Islamabad.
Built for the Computer Architecture Lab under Ms. Laiba Gul, Fall 2026.

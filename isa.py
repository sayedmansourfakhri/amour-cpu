"""
isa.py - Instruction Set Architecture of the Group 3 processor.

Defines: the sixteen instructions, their formats, the opcode table built from
the key K, the cycle-cost rules and a disassembler (machine code -> text).

Instruction formats (one 16-bit word = four hex digits):
    REGISTER  : [opcode][rd][rs][0]        ADD R1, R2   -> opcode rd rs 0
    IMMEDIATE : [opcode][rd][8-bit value]  LDI R1, 7    -> opcode rd 07
    JUMP      : [opcode][0][8-bit address] JMP loop     -> opcode 0 addr
    NONE      : [opcode][0][0][0]          HLT
    REG_JUMP  : [opcode][rd][8-bit address] DJNZ R3, loop (our own format)
"""

import config

# ---- format names --------------------------------------------------------
NONE, REG, IMM, JUMP, REG_JUMP = "none", "register", "immediate", "jump", "reg-jump"

# ---- the 14 mandatory instructions, in opcode order ------------------------
MANDATORY = ["HLT", "LDI", "LD", "ST", "LDX", "STX", "MOV",
             "ADD", "SUB", "CMP", "JMP", "JZ", "JNZ", "JN"]

# full list in opcode order: mandatory + assigned extra + self-designed
ALL = MANDATORY + [config.EXTRA_INSTRUCTION, config.SELF_DESIGNED]

# opcode = (K + position) mod 16, wraps from F back to 0
OPCODES = {name: (config.K + i) % 16 for i, name in enumerate(ALL)}
NAMES = {code: name for name, code in OPCODES.items()}       # reverse table

FORMAT = {
    "HLT": NONE,
    "LDI": IMM, "LD": IMM, "ST": IMM,
    "LDX": REG, "STX": REG, "MOV": REG, "ADD": REG, "SUB": REG, "CMP": REG,
    "JMP": JUMP, "JZ": JUMP, "JNZ": JUMP, "JN": JUMP,
    "XOR": REG,
    "DJNZ": REG_JUMP,
}

MEANING = {
    "HLT": "Stop the program",
    "LDI": "rd = value (0 to 255)",
    "LD": "rd = memory[address]",
    "ST": "memory[address] = rd",
    "LDX": "rd = memory[rs]",
    "STX": "memory[rs] = rd",
    "MOV": "rd = rs",
    "ADD": "rd = rd + rs",
    "SUB": "rd = rd - rs",
    "CMP": "compute rd - rs, keep only flags",
    "JMP": "go to address",
    "JZ": "go to address if Z = 1",
    "JNZ": "go to address if Z = 0",
    "JN": "go to address if N = 1",
    "XOR": "rd = rd XOR rs",
    "DJNZ": "rd = rd - 1; go to address if rd != 0",
}

FLAGS_SET = {"ADD", "SUB", "CMP", "XOR", "DJNZ"}      # instructions that set Z, N
MEMORY_OPS = {"LD", "ST", "LDX", "STX"}
JUMP_OPS = {"JMP", "JZ", "JNZ", "JN", "DJNZ"}

# number of operands each instruction takes in assembly
OPERANDS = {NONE: 0, REG: 2, IMM: 2, JUMP: 1, REG_JUMP: 2}


def cycle_cost(op: str, jump_taken: bool = False, m: int = None) -> int:
    """Cycle cost of one executed instruction (rules from the brief)."""
    if m is None:
        m = config.M
    if op in MEMORY_OPS:
        return m
    if op in JUMP_OPS and jump_taken:
        return 2
    if op == "MUL":
        return 3
    return 1


def encode(op: str, rd: int = 0, rs: int = 0, value: int = 0) -> int:
    """Build one 16-bit word from its fields."""
    fmt = FORMAT[op]
    word = OPCODES[op] << 12
    if fmt == REG:
        word |= (rd << 8) | (rs << 4)
    elif fmt in (IMM, REG_JUMP):
        word |= (rd << 8) | (value & 0xFF)
    elif fmt == JUMP:
        word |= value & 0xFF
    return word & 0xFFFF


def decode(word: int):
    """Split a word into (op, rd, rs, value)."""
    op = NAMES[(word >> 12) & 0xF]
    rd = (word >> 8) & 0xF
    rs = (word >> 4) & 0xF
    value = word & 0xFF
    return op, rd, rs, value


def disassemble(word: int) -> str:
    """Turn a machine word back into readable assembly (used by the trace)."""
    op, rd, rs, value = decode(word)
    fmt = FORMAT[op]
    if fmt == NONE:
        return op
    if fmt == REG:
        return f"{op} R{rd}, R{rs}"
    if fmt == IMM:
        return f"{op} R{rd}, {value}"
    if fmt == JUMP:
        return f"{op} {value:02X}h"
    return f"{op} R{rd}, {value:02X}h"          # REG_JUMP


def opcode_table_rows():
    """Rows for printing / displaying the opcode table."""
    rows = []
    for name in ALL:
        rows.append((name, f"{OPCODES[name]:X}", FORMAT[name], MEANING[name],
                     "Z, N" if name in FLAGS_SET else "-"))
    return rows


if __name__ == "__main__":
    for r in opcode_table_rows():
        print(f"{r[0]:<5} {r[1]}  {r[2]:<9} {r[3]:<40} {r[4]}")

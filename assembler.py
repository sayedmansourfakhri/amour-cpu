"""
assembler.py - Two-pass assembler for the Group 3 processor.

Pass 1 : remove comments, record every label with its address,
         collect EQU constants and DATA values.
Pass 2 : convert every instruction into a 16-bit word using the formats.

Syntax accepted
    ; comment                       (also // and #)
    label:                          (alone or before an instruction)
    EQU NAME value                  named constant, e.g.  EQU N 6
    DATA address: v1, v2, ...       values placed in memory before the run
    LDI R1, 25 / LD R1, 128 / ADD R1, R2 / JNZ loop / DJNZ R3, loop
Numbers: 25, 0x19, 19h, 0b11001, 'A' and negative values in DATA (-5).
"""

import re
import isa

MEMORY_SIZE = 256
DATA_START = 128


class AssemblyError(Exception):
    """Raised with a clear message and line number when the source is wrong."""

    def __init__(self, line_no, message, source=""):
        self.line_no = line_no
        self.message = message
        self.source = source
        text = f"Line {line_no}: {message}"
        if source:
            text += f"\n    -> {source.strip()}"
        super().__init__(text)


class Program:
    """Result of assembling: memory image + listing + symbol tables."""

    def __init__(self):
        self.memory = [0] * MEMORY_SIZE   # full 256-word memory image
        self.code = []                    # list of (address, word, line_no, source)
        self.data = {}                    # address -> value from DATA
        self.labels = {}                  # label -> address
        self.constants = {}               # EQU name -> value
        self.addr_to_line = {}            # address -> source line number

    @property
    def size(self):
        return len(self.code)

    def listing(self) -> str:
        out = ["ADDR  CODE  SOURCE", "----  ----  " + "-" * 40]
        for addr, word, _, src in self.code:
            out.append(f"{addr:02X}    {word:04X}  {src.strip()}")
        if self.data:
            out.append("")
            out.append("DATA")
            for addr in sorted(self.data):
                v = self.data[addr]
                out.append(f"{addr:02X}    {v:04X}  ({addr}) = {to_signed(v)}")
        if self.labels:
            out.append("")
            out.append("LABELS: " + ", ".join(
                f"{k}={v:02X}h" for k, v in self.labels.items()))
        return "\n".join(out)

    def hex_lines(self):
        """Machine code as four hex digits per instruction (program part)."""
        return [f"{w:04X}" for _, w, _, _ in self.code]


# ---------------------------------------------------------------------------
REG_RE = re.compile(r"^R([0-7])$", re.IGNORECASE)
LABEL_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def to_signed(v: int) -> int:
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def strip_comment(line: str) -> str:
    for marker in (";", "//", "#"):
        idx = line.find(marker)
        if idx != -1:
            line = line[:idx]
    return line.strip()


def parse_number(text: str):
    """Return int or None if text is not a number literal."""
    t = text.strip()
    if not t:
        return None
    neg = t.startswith("-")
    if neg:
        t = t[1:].strip()
    try:
        if len(t) == 3 and t[0] == t[2] == "'":
            v = ord(t[1])
        elif t.lower().startswith("0x"):
            v = int(t[2:], 16)
        elif t.lower().startswith("0b"):
            v = int(t[2:], 2)
        elif t.lower().endswith("h") and re.fullmatch(r"[0-9][0-9A-Fa-f]*[hH]", t):
            v = int(t[:-1], 16)
        elif t.isdigit():
            v = int(t, 10)
        else:
            return None
    except ValueError:
        return None
    return -v if neg else v


def split_operands(text: str):
    if not text.strip():
        return []
    return [p.strip() for p in text.split(",")]


# ---------------------------------------------------------------------------
def assemble(source: str) -> Program:
    """Assemble a whole source text. Raises AssemblyError on any mistake."""
    prog = Program()
    lines = source.splitlines()
    instructions = []          # (address, line_no, mnemonic, operand_text, raw)

    # ---------------- PASS 1 ----------------
    address = 0
    for line_no, raw in enumerate(lines, start=1):
        text = strip_comment(raw)
        if not text:
            continue

        # one or more labels at the start of the line
        while True:
            m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*:(.*)$", text)
            if not m or m.group(1).upper() == "DATA":
                break
            label = m.group(1)
            key = label.upper()
            if REG_RE.match(label) or key in isa.OPCODES:
                raise AssemblyError(line_no, f"'{label}' cannot be used as a label", raw)
            if key in prog.labels:
                raise AssemblyError(line_no, f"label '{label}' is defined twice", raw)
            prog.labels[key] = address
            text = m.group(2).strip()
        if not text:
            continue

        parts = text.split(None, 1)
        mnemonic = parts[0].upper()
        rest = parts[1] if len(parts) > 1 else ""

        if mnemonic == "EQU":
            m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*[, ]\s*(.+)$", rest.strip())
            if not m:
                raise AssemblyError(line_no, "EQU needs: EQU NAME value", raw)
            name, val_txt = m.group(1).upper(), m.group(2).strip()
            val = parse_number(val_txt)
            if val is None:
                val = prog.constants.get(val_txt.upper())
            if val is None:
                raise AssemblyError(line_no, f"bad EQU value '{val_txt}'", raw)
            if name in isa.OPCODES or REG_RE.match(name):
                raise AssemblyError(line_no, f"'{name}' cannot be used as a constant", raw)
            prog.constants[name] = val
            continue

        if mnemonic == "DATA":
            if ":" not in rest:
                raise AssemblyError(line_no, "DATA needs: DATA address: v1, v2, ...", raw)
            addr_txt, vals_txt = rest.split(":", 1)
            start = _value(addr_txt, prog, line_no, raw, allow_labels=False)
            values = split_operands(vals_txt)
            if not values or any(v == "" for v in values):
                raise AssemblyError(line_no, "DATA has an empty value", raw)
            for i, vt in enumerate(values):
                v = _value(vt, prog, line_no, raw, allow_labels=False)
                if not -32768 <= v <= 65535:
                    raise AssemblyError(line_no, f"DATA value {v} does not fit in 16 bits", raw)
                a = start + i
                if not 0 <= a < MEMORY_SIZE:
                    raise AssemblyError(line_no, f"DATA address {a} is outside memory (0-255)", raw)
                if a in prog.data:
                    raise AssemblyError(line_no, f"address {a} already has DATA", raw)
                prog.data[a] = v & 0xFFFF
            continue

        if mnemonic not in isa.OPCODES:
            raise AssemblyError(line_no, f"unknown instruction '{parts[0]}'", raw)

        if address >= MEMORY_SIZE:
            raise AssemblyError(line_no, "program is larger than memory", raw)
        instructions.append((address, line_no, mnemonic, rest, raw))
        address += 1

    # program must not overlap DATA
    for addr, line_no, _, _, raw in instructions:
        if addr in prog.data:
            raise AssemblyError(line_no, f"instruction at address {addr} overlaps DATA", raw)

    # ---------------- PASS 2 ----------------
    for addr, line_no, op, rest, raw in instructions:
        fmt = isa.FORMAT[op]
        ops = split_operands(rest)
        need = isa.OPERANDS[fmt]
        if len(ops) != need:
            raise AssemblyError(
                line_no, f"{op} needs {need} operand(s), got {len(ops)}", raw)

        rd = rs = value = 0
        if fmt == isa.REG:
            rd = _register(ops[0], line_no, raw)
            rs = _register(ops[1], line_no, raw)
        elif fmt == isa.IMM:
            rd = _register(ops[0], line_no, raw)
            value = _value(ops[1], prog, line_no, raw)
            if not 0 <= value <= 255:
                what = "value" if op == "LDI" else "address"
                raise AssemblyError(line_no, f"{what} {value} must be 0 to 255", raw)
        elif fmt == isa.JUMP:
            value = _value(ops[0], prog, line_no, raw)
            if not 0 <= value <= 255:
                raise AssemblyError(line_no, f"jump address {value} must be 0 to 255", raw)
        elif fmt == isa.REG_JUMP:
            rd = _register(ops[0], line_no, raw)
            value = _value(ops[1], prog, line_no, raw)
            if not 0 <= value <= 255:
                raise AssemblyError(line_no, f"jump address {value} must be 0 to 255", raw)

        word = isa.encode(op, rd, rs, value)
        prog.code.append((addr, word, line_no, raw))
        prog.memory[addr] = word
        prog.addr_to_line[addr] = line_no

    for a, v in prog.data.items():
        prog.memory[a] = v

    if not prog.code:
        raise AssemblyError(0, "the program has no instructions")
    return prog


def _register(text, line_no, raw):
    m = REG_RE.match(text.strip())
    if not m:
        raise AssemblyError(line_no, f"'{text}' is not a register (use R0 to R7)", raw)
    return int(m.group(1))


def _value(text, prog, line_no, raw, allow_labels=True):
    t = text.strip()
    v = parse_number(t)
    if v is not None:
        return v
    key = t.upper()
    if key in prog.constants:
        return prog.constants[key]
    if allow_labels and key in prog.labels:
        return prog.labels[key]
    if REG_RE.match(t):
        raise AssemblyError(line_no, f"expected a number or label, got register '{t}'", raw)
    if LABEL_RE.match(t):
        raise AssemblyError(line_no, f"undefined label or constant '{t}'", raw)
    raise AssemblyError(line_no, f"cannot read the value '{t}'", raw)


def assemble_file(path: str) -> Program:
    with open(path, "r", encoding="utf-8") as f:
        return assemble(f.read())


def save_outputs(prog: Program, base_path: str):
    """Write <base>.hex (machine code) and <base>.lst (listing)."""
    with open(base_path + ".hex", "w", encoding="utf-8") as f:
        # full memory image: address:word, only non-zero words
        for addr, word in enumerate(prog.memory):
            if word or addr in prog.data or addr < prog.size:
                f.write(f"{addr:02X}:{word:04X}\n")
    with open(base_path + ".lst", "w", encoding="utf-8") as f:
        f.write(prog.listing() + "\n")


def load_hex(path: str):
    """Read a .hex file back into a 256-word memory image."""
    mem = [0] * MEMORY_SIZE
    with open(path, "r", encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            a, w = ln.split(":")
            mem[int(a, 16)] = int(w, 16)
    return mem


if __name__ == "__main__":
    import sys
    p = assemble_file(sys.argv[1])
    print(p.listing())

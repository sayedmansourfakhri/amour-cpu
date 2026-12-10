"""
simulator.py - Fetch / decode / execute simulator for the Group 3 processor.

The CPU works ONLY from the machine code in its memory (never from assembly
text). It keeps the registers, PC, IR, Z and N flags, and the performance
counters: instructions, cycles, CPI, memory accesses and the instruction mix.
"""

import isa
import config

MASK = 0xFFFF


class SimulationError(Exception):
    pass


class StepRecord:
    """Everything that happened in one fetch-decode-execute step."""
    __slots__ = ("step", "pc", "ir", "text", "action", "regs", "z", "n",
                 "cycles", "cost", "jump_taken", "mem_write")

    def __init__(self, **kw):
        for k in self.__slots__:
            setattr(self, k, kw.get(k))


class CPU:
    def __init__(self, memory=None, m=None, max_steps=100_000):
        self.m = config.M if m is None else m
        self.max_steps = max_steps
        self.reset(memory)

    # ------------------------------------------------------------------
    def reset(self, memory=None):
        if memory is not None:
            if len(memory) != 256:
                raise SimulationError("memory image must have 256 words")
            self.initial_memory = [w & MASK for w in memory]
        elif not hasattr(self, "initial_memory"):
            self.initial_memory = [0] * 256
        self.memory = list(self.initial_memory)
        self.registers = [0] * 8
        self.flags = {"Z": 0, "N": 0}
        self.pc = 0
        self.ir = 0
        self.halted = False
        # counters
        self.cycles = 0
        self.instruction_count = 0
        self.memory_accesses = 0
        self.jumps_taken = 0
        self.mix = {}
        self.trace = []
        self.changed_mem = set()

    @property
    def cpi(self):
        return self.cycles / self.instruction_count if self.instruction_count else 0.0

    # ------------------------------------------------------------------
    def _set_flags(self, result):
        result &= MASK
        self.flags["Z"] = 1 if result == 0 else 0
        self.flags["N"] = 1 if result & 0x8000 else 0

    def step(self) -> StepRecord:
        """Run one instruction. Returns a record for the trace."""
        if self.halted:
            raise SimulationError("CPU is halted - press Reset to run again")
        if self.instruction_count >= self.max_steps:
            raise SimulationError(
                f"stopped after {self.max_steps} instructions (infinite loop?)")

        # ---- FETCH ----
        pc_before = self.pc
        self.ir = self.memory[self.pc]
        self.pc = (self.pc + 1) & 0xFF

        # ---- DECODE ----
        op, rd, rs, value = isa.decode(self.ir)
        if isa.FORMAT[op] in (isa.REG, isa.IMM, isa.REG_JUMP) and rd > 7:
            raise SimulationError(f"bad register R{rd} at {pc_before:02X}h")
        if isa.FORMAT[op] == isa.REG and rs > 7:
            raise SimulationError(f"bad register R{rs} at {pc_before:02X}h")

        R = self.registers
        jump_taken = False
        mem_write = None
        action = ""

        # ---- EXECUTE ----
        if op == "HLT":
            self.halted = True
            action = "Stop"
        elif op == "LDI":
            R[rd] = value
            action = f"R{rd} = {value}"
        elif op == "LD":
            R[rd] = self.memory[value]
            action = f"R{rd} = mem[{value}] = {R[rd]}"
        elif op == "ST":
            self.memory[value] = R[rd]
            mem_write = value
            action = f"mem[{value}] = R{rd} = {R[rd]}"
        elif op == "LDX":
            addr = R[rs] & 0xFF
            R[rd] = self.memory[addr]
            action = f"R{rd} = mem[{addr}] = {R[rd]}"
        elif op == "STX":
            addr = R[rs] & 0xFF
            self.memory[addr] = R[rd]
            mem_write = addr
            action = f"mem[{addr}] = R{rd} = {R[rd]}"
        elif op == "MOV":
            R[rd] = R[rs]
            action = f"R{rd} = R{rs} = {R[rd]}"
        elif op == "ADD":
            old = R[rd]
            R[rd] = (R[rd] + R[rs]) & MASK
            self._set_flags(R[rd])
            action = f"R{rd} = {old} + {R[rs]} = {R[rd]}"
        elif op == "SUB":
            old = R[rd]
            R[rd] = (R[rd] - R[rs]) & MASK
            self._set_flags(R[rd])
            action = f"R{rd} = {old} - {R[rs]} = {_s(R[rd])}"
        elif op == "CMP":
            self._set_flags(R[rd] - R[rs])
            action = f"compare {R[rd]} with {R[rs]}"
        elif op == "XOR":
            old = R[rd]
            R[rd] = (R[rd] ^ R[rs]) & MASK
            self._set_flags(R[rd])
            action = f"R{rd} = {old:04X}h XOR {R[rs]:04X}h = {R[rd]:04X}h"
        elif op == "DJNZ":
            R[rd] = (R[rd] - 1) & MASK
            self._set_flags(R[rd])
            if R[rd] != 0:
                self.pc = value
                jump_taken = True
            action = f"R{rd} = {_s(R[rd])}, " + (
                f"jump to {value:02X}h" if jump_taken else "no jump")
        elif op in ("JMP", "JZ", "JNZ", "JN"):
            cond = {
                "JMP": True,
                "JZ": self.flags["Z"] == 1,
                "JNZ": self.flags["Z"] == 0,
                "JN": self.flags["N"] == 1,
            }[op]
            if cond:
                self.pc = value
                jump_taken = True
                action = f"jump to {value:02X}h"
            else:
                action = "no jump"

        # ---- COUNT ----
        cost = isa.cycle_cost(op, jump_taken, self.m)
        self.cycles += cost
        self.instruction_count += 1
        if op in isa.MEMORY_OPS:
            self.memory_accesses += 1
        if jump_taken:
            self.jumps_taken += 1
        self.mix[op] = self.mix.get(op, 0) + 1
        if mem_write is not None:
            self.changed_mem.add(mem_write)

        rec = StepRecord(step=self.instruction_count, pc=pc_before, ir=self.ir,
                         text=isa.disassemble(self.ir), action=action,
                         regs=list(R), z=self.flags["Z"], n=self.flags["N"],
                         cycles=self.cycles, cost=cost, jump_taken=jump_taken,
                         mem_write=mem_write)
        self.trace.append(rec)
        return rec

    def run(self):
        """Run until HLT."""
        while not self.halted:
            self.step()
        return self

    def metrics(self) -> dict:
        return {
            "instructions": self.instruction_count,
            "cycles": self.cycles,
            "cpi": round(self.cpi, 3),
            "memory_accesses": self.memory_accesses,
            "jumps_taken": self.jumps_taken,
            "mix": dict(self.mix),
        }


def _s(v):
    """signed display of a 16-bit value"""
    v &= MASK
    return v - 0x10000 if v & 0x8000 else v


def format_trace_line(r: StepRecord) -> str:
    regs = " ".join(f"{_s(x):>6}" for x in r.regs)
    return (f"{r.step:>4}  {r.pc:02X}  {r.ir:04X}  {r.text:<16} "
            f"{regs}   {r.z}  {r.n}  {r.cycles:>5}")


def trace_header() -> str:
    regs = " ".join(f"{'R' + str(i):>6}" for i in range(8))
    return f"STEP  PC  IR    {'INSTRUCTION':<16} {regs}   Z  N  CYCLES"

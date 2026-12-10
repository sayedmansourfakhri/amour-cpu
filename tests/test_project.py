"""
Automatic tests for the Group 3 processor.  Run:  python -m unittest -v
Checks the parameters, the opcode table, the hand conversion of Program 1,
every program's answer, cycle counts, and that bad source gives clear errors.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config
import isa
import runner
from assembler import assemble, assemble_file, AssemblyError
from simulator import CPU


class TestParameters(unittest.TestCase):
    def test_values(self):
        self.assertEqual((config.a, config.b, config.T), (109, 162, 276))
        self.assertEqual(config.K, 4)
        self.assertEqual(config.EXTRA_INSTRUCTION, "XOR")
        self.assertEqual((config.PROGRAM2_OPTION, config.PROGRAM3_OPTION), (1, 3))
        self.assertEqual((config.N, config.M), (6, 2))

    def test_opcodes(self):
        expect = dict(HLT=4, LDI=5, LD=6, ST=7, LDX=8, STX=9, MOV=0xA, ADD=0xB,
                      SUB=0xC, CMP=0xD, JMP=0xE, JZ=0xF, JNZ=0, JN=1, XOR=2, DJNZ=3)
        self.assertEqual(isa.OPCODES, expect)
        self.assertEqual(len(set(isa.OPCODES.values())), 16)


class TestAssembler(unittest.TestCase):
    def test_program1_hand_conversion(self):
        prog = assemble_file(runner.path_of("Program 1"))
        self.assertEqual(prog.hex_lines(), ["6180", "6281", "A310", "B320", "73C8",
                                            "A410", "C420", "74C9", "4000"])

    def test_labels_and_formats(self):
        prog = assemble("start: LDI R1, 0x10\nloop: DJNZ R1, loop\nJMP start\nHLT")
        self.assertEqual(prog.hex_lines(), ["5110", "3101", "E000", "4000"])

    def test_errors(self):
        bad = ["LDI R8, 1", "LDI R1, 300", "FOO R1", "JMP nowhere", "ADD R1",
               "x: HLT\nx: HLT", "DATA 0: 5\nHLT", "LD R1, R2"]
        for src in bad:
            with self.assertRaises(AssemblyError, msg=src):
                assemble(src)


class TestPrograms(unittest.TestCase):
    def test_all_answers(self):
        for name in runner.PROGRAMS:
            _p, _c, checks = runner.run_program(name)
            for addr, want, got, ok in checks:
                self.assertTrue(ok, f"{name}: memory[{addr}] = {got}, expected {want}")

    def test_cycles(self):
        want = {"Program 1": (9, 13, 4), "Program 2": (26, 32, 1), "Program 3": (57, 79, 9),
                "P2 Optimized": (19, 25, 1), "P3 Optimized": (49, 71, 9)}
        for name, (i, c, m) in want.items():
            cpu = runner.run_program(name)[1]
            self.assertEqual((cpu.instruction_count, cpu.cycles, cpu.memory_accesses), (i, c, m), name)

    def test_optimized_is_faster(self):
        for o, p in (("Program 2", "P2 Optimized"), ("Program 3", "P3 Optimized")):
            self.assertLess(runner.run_program(p)[1].cycles, runner.run_program(o)[1].cycles)

    def test_flags(self):
        cpu = CPU(assemble("LDI R1, 5\nLDI R2, 5\nSUB R1, R2\nHLT").memory).run()
        self.assertEqual(cpu.flags, {"Z": 1, "N": 0})
        cpu = CPU(assemble("LDI R1, 3\nLDI R2, 5\nSUB R1, R2\nHLT").memory).run()
        self.assertEqual((cpu.flags["N"], cpu.registers[1]), (1, 0xFFFE))

    def test_xor_swap(self):
        cpu = runner.run_program("XOR Demo")[1]
        self.assertEqual((cpu.registers[1], cpu.registers[2]), (0x3C, 0xCC))

    def test_example_from_brief(self):
        cpu = CPU(assemble("LDI R1, 7\nLDI R2, 3\nADD R1, R2\nST R1, 200\nHLT").memory).run()
        self.assertEqual((cpu.memory[200], cpu.instruction_count, cpu.cycles), (10, 5, 6))


if __name__ == "__main__":
    unittest.main(verbosity=2)

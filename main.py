"""
main.py - Console version of the project.

    python main.py                 run everything: listings, traces, metrics,
                                   result checks, and save all graphs
    python main.py programs/p2_n_times_7.asm        run one file
    python main.py programs/p2_n_times_7.asm --m 4  run with another memory cost
    python main.py --table         print the opcode table
    python main.py --gui           open the graphical interface
"""

import argparse
import os
import sys

import config
import isa
import runner
from assembler import assemble_file, save_outputs, AssemblyError
from simulator import CPU, SimulationError, format_trace_line, trace_header


def print_table():
    print("\nOPCODE TABLE (K = %Xh)" % config.K)
    print(f"{'INSTR':<6}{'CODE':<6}{'FORMAT':<11}{'MEANING':<40}FLAGS")
    for r in isa.opcode_table_rows():
        print(f"{r[0]:<6}{r[1]:<6}{r[2]:<11}{r[3]:<40}{r[4]}")


def show_run(title, prog, cpu, checks=None, trace=True):
    print("\n" + "#" * 64)
    print(f"# {title}")
    print("#" * 64)
    print(prog.listing())
    if trace:
        print("\nTRACE")
        print(trace_header())
        for r in cpu.trace:
            print(format_trace_line(r))
    m = cpu.metrics()
    print(f"\nInstructions = {m['instructions']}   Cycles = {m['cycles']}   "
          f"CPI = {m['cpi']}   Memory accesses = {m['memory_accesses']}   "
          f"Taken jumps = {m['jumps_taken']}")
    print("Instruction mix:", ", ".join(f"{k}={v}" for k, v in m["mix"].items()))
    if checks:
        for addr, want, got, ok in checks:
            s = lambda v: v - 0x10000 if v & 0x8000 else v
            print(f"  memory[{addr}] = {s(got)} ({got:04X}h)   expected {s(want)}"
                  f"   {'CORRECT' if ok else 'WRONG'}")


def run_everything():
    os.makedirs(runner.OUT_DIR, exist_ok=True)
    print_table()
    results = runner.run_all()
    all_ok = True
    for name, (prog, cpu, checks) in results.items():
        show_run(f"{name}: {runner.PROGRAMS[name][2]}", prog, cpu, checks)
        base = os.path.join(runner.OUT_DIR,
                            os.path.splitext(runner.PROGRAMS[name][0])[0])
        save_outputs(prog, base)
        all_ok &= all(c[3] for c in checks)

    print("\n" + "=" * 64)
    print(f"{'PROGRAM':<15}{'INSTR':>7}{'CYCLES':>8}{'CPI':>8}{'MEM':>6}  RESULT")
    for name, (_, cpu, checks) in results.items():
        print(f"{name:<15}{cpu.instruction_count:>7}{cpu.cycles:>8}"
              f"{cpu.cpi:>8.3f}{cpu.memory_accesses:>6}  "
              f"{'OK' if all(c[3] for c in checks) else 'FAIL'}")

    ms, sweep = runner.memory_sweep()
    print("\nTotal cycles when M changes:")
    print(f"{'M':<15}" + "".join(f"{m:>7}" for m in ms))
    for name, vals in sweep.items():
        print(f"{name:<15}" + "".join(f"{v:>7}" for v in vals))

    import charts
    paths = charts.save_all(results)
    print(f"\nSaved {len(paths)} graphs and all .hex/.lst files in: {runner.OUT_DIR}")
    print("ALL RESULTS CORRECT" if all_ok else "SOME RESULTS ARE WRONG")
    return 0 if all_ok else 1


def run_file(path, m):
    prog = assemble_file(path)
    base = os.path.splitext(path)[0]
    save_outputs(prog, base)
    cpu = CPU(prog.memory, m=m)
    cpu.run()
    show_run(os.path.basename(path), prog, cpu)
    changed = sorted(cpu.changed_mem)
    if changed:
        print("Memory written:", ", ".join(f"[{a}]={cpu.memory[a]}" for a in changed))
    print(f"Machine code saved to {base}.hex and {base}.lst")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Group 3 custom CPU")
    ap.add_argument("file", nargs="?", help="assembly file to run")
    ap.add_argument("--m", type=int, default=config.M, help="memory cost in cycles")
    ap.add_argument("--table", action="store_true", help="print opcode table")
    ap.add_argument("--gui", action="store_true", help="open the GUI")
    args = ap.parse_args(argv)

    print(config.banner())
    if args.gui:
        import gui
        gui.main()
        return 0
    if args.table:
        print_table()
        return 0
    try:
        if args.file:
            return run_file(args.file, args.m)
        return run_everything()
    except AssemblyError as e:
        print("ASSEMBLY ERROR:", e)
    except SimulationError as e:
        print("SIMULATION ERROR:", e)
    except FileNotFoundError as e:
        print("FILE NOT FOUND:", e.filename)
    return 1


if __name__ == "__main__":
    sys.exit(main())

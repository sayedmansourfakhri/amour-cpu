"""
gui.py - "AMOUR CPU Studio": graphical front end for the Group 3 processor.

Features
  * code editor with line numbers and syntax highlighting
  * Assemble (F7), Step (F10), Run (F5), Animate, Reset (Ctrl+R)
  * live registers, PC, IR, flags Z/N, cycles, CPI, memory accesses
  * listing (address / machine code / source), full trace, 256-word memory view
  * performance tab with all graphs embedded, results check against expected
  * design tab with group parameters and the full opcode table
Run:  python gui.py      (or python main.py --gui)
"""

import os
import re
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import tkinter.font as tkfont

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk

import config
import isa
import runner
import charts
from assembler import assemble, AssemblyError
from simulator import CPU, SimulationError

# ---------------------------------------------------------------- colours
BG = "#1c1410"
PANEL = "#2b1f17"
PANEL2 = "#23190f"
EDITOR_BG = "#17100b"
FG = "#f6e9da"
MUTED = "#bba48f"
ACCENT = "#ff8c42"
GREEN = "#e9b949"
RED = "#e4572e"
AMBER = "#f4a261"
PURPLE = "#e07a5f"
BORDER = "#4a3628"


def _pick_font(root, choices, size, weight="normal"):
    fams = set(tkfont.families(root))
    for c in choices:
        if c in fams:
            return (c, size, weight)
    return (choices[-1], size, weight)


def _signed(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


class CPUStudio(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{config.PROJECT_NAME} CPU Studio - Group {config.GROUP_NUMBER} | Custom 16-bit Processor")
        self.configure(bg=BG)
        self.geometry("1440x880")
        self.minsize(1150, 720)

        self.UI = _pick_font(self, ["Segoe UI", "Helvetica Neue", "DejaVu Sans", "Arial"], 10)
        self.UI_B = _pick_font(self, ["Segoe UI Semibold", "Segoe UI", "DejaVu Sans", "Arial"], 10, "bold")
        self.MONO = _pick_font(self, ["Consolas", "Cascadia Mono", "DejaVu Sans Mono", "Courier New"], 11)
        self.MONO_S = (self.MONO[0], 10)
        self.BIG = _pick_font(self, ["Segoe UI", "DejaVu Sans", "Arial"], 17, "bold")

        self.prog = None
        self.cpu = None
        self.dirty = True            # editor text changed since last assemble
        self.animating = False
        self.current_file = None
        self.m_var = tk.IntVar(value=config.M)
        self.speed_var = tk.IntVar(value=350)
        self.prog_var = tk.StringVar(value="Program 1")
        self.chart_canvas = None
        self.results = None

        self._style()
        try:
            self._icon = tk.PhotoImage(file=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                         "assets", "amour_logo.png"))
            self.iconphoto(True, self._icon)
        except tk.TclError:
            pass
        self._header()
        self._body()
        self._statusbar()
        self._bindings()
        self.load_named("Program 1")
        self.log("\n".join(l for l in config.banner().splitlines() if not l.startswith("=")))

    # ================================================================ style
    def _style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=BG, foreground=FG, font=self.UI,
                    bordercolor=BORDER, focuscolor=ACCENT)
        s.configure("TFrame", background=BG)
        s.configure("Panel.TFrame", background=PANEL)
        s.configure("TLabel", background=BG, foreground=FG)
        s.configure("Panel.TLabel", background=PANEL, foreground=FG)
        s.configure("Muted.TLabel", background=PANEL, foreground=MUTED)
        s.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(4, 4, 0, 0))
        s.configure("TNotebook.Tab", background=PANEL2, foreground=MUTED,
                    padding=(16, 7), borderwidth=0, font=self.UI_B)
        s.map("TNotebook.Tab", background=[("selected", PANEL)],
              foreground=[("selected", ACCENT)])
        s.configure("TButton", background="#3d2b1f", foreground=FG, borderwidth=1,
                    padding=(10, 5), relief="flat")
        s.map("TButton", background=[("active", "#3a2a1e"), ("disabled", PANEL2)],
              foreground=[("disabled", "#7a6656")])
        for name, col in (("Accent", ACCENT), ("Green", GREEN), ("Amber", AMBER),
                          ("Red", RED), ("Purple", PURPLE)):
            s.configure(f"{name}.TButton", background=col, foreground="#1c1410",
                        font=self.UI_B, padding=(12, 5))
            s.map(f"{name}.TButton", background=[("active", col), ("disabled", PANEL2)])
        s.configure("Treeview", background=EDITOR_BG, fieldbackground=EDITOR_BG,
                    foreground=FG, rowheight=22, font=self.MONO_S, borderwidth=0)
        s.configure("Treeview.Heading", background=PANEL2, foreground=ACCENT,
                    font=self.UI_B, relief="flat")
        s.map("Treeview", background=[("selected", "#9a3412")])
        s.configure("TCombobox", fieldbackground=PANEL2, background=PANEL,
                    foreground=FG, arrowcolor=FG, padding=4)
        s.map("TCombobox", fieldbackground=[("readonly", PANEL2)],
              foreground=[("readonly", FG)], selectbackground=[("readonly", PANEL2)],
              selectforeground=[("readonly", ACCENT)])
        self.option_add("*TCombobox*Listbox.background", PANEL2)
        self.option_add("*TCombobox*Listbox.foreground", FG)
        s.configure("TSpinbox", fieldbackground=PANEL2, foreground=FG, arrowcolor=FG)
        s.configure("Horizontal.TScale", background=PANEL)
        s.configure("Vertical.TScrollbar", background=PANEL, troughcolor=BG, arrowcolor=MUTED)
        s.configure("Horizontal.TScrollbar", background=PANEL, troughcolor=BG, arrowcolor=MUTED)

    # ================================================================ header
    def _header(self):
        h = tk.Frame(self, bg=PANEL, height=70)
        h.pack(fill="x")
        self._logos = []
        here = os.path.dirname(os.path.abspath(__file__))
        for name in ("bahria_logo.png", "amour_logo.png"):
            try:
                img = tk.PhotoImage(file=os.path.join(here, "assets", name))
                self._logos.append(img)
                badge = tk.Frame(h, bg="#FBF6EE", highlightbackground=BORDER, highlightthickness=1)
                badge.pack(side="left", padx=(12, 0), pady=8)
                tk.Label(badge, image=img, bg="#FBF6EE").pack(padx=6, pady=3)
            except tk.TclError:
                pass                              # logo file missing: carry on without it
        left = tk.Frame(h, bg=PANEL)
        left.pack(side="left", padx=14, pady=10)
        title = tk.Frame(left, bg=PANEL)
        title.pack(anchor="w")
        tk.Label(title, text=config.PROJECT_NAME, font=self.BIG, bg=PANEL, fg=ACCENT).pack(side="left")
        tk.Label(title, text="  CPU Studio  ·  Bahria University  ·  " + config.COURSE,
                 font=self.UI, bg=PANEL, fg=MUTED).pack(side="left", pady=(6, 0))
        members = "   |   ".join(f"{n} ({e})" for n, e in config.MEMBERS)
        tk.Label(left, text=f"Group {config.GROUP_NUMBER}   •   {members}",
                 font=self.UI, bg=PANEL, fg=MUTED).pack(anchor="w")

        chips = tk.Frame(h, bg=PANEL)
        chips.pack(side="right", padx=18)
        for label, val, col in (("T", config.T, FG), ("K", f"{config.K:X}h", ACCENT),
                                ("Extra", config.EXTRA_INSTRUCTION, PURPLE),
                                ("Own", config.SELF_DESIGNED, GREEN),
                                ("N", config.N, AMBER), ("M", config.M, AMBER)):
            c = tk.Frame(chips, bg=PANEL2, highlightbackground=BORDER, highlightthickness=1)
            c.pack(side="left", padx=4)
            tk.Label(c, text=label, bg=PANEL2, fg=MUTED, font=(self.UI[0], 8)).pack(padx=10, pady=(4, 0))
            tk.Label(c, text=str(val), bg=PANEL2, fg=col, font=self.UI_B).pack(padx=10, pady=(0, 4))

    # ================================================================ body
    def _body(self):
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=8, pady=(6, 0))
        self.tab_sim = ttk.Frame(self.nb)
        self.tab_perf = ttk.Frame(self.nb)
        self.tab_design = ttk.Frame(self.nb)
        self.nb.add(self.tab_sim, text="  Simulator  ")
        self.nb.add(self.tab_perf, text="  Performance & Graphs  ")
        self.nb.add(self.tab_design, text="  Processor Design  ")
        self._build_sim_tab()
        self._build_perf_tab()
        self._build_design_tab()

    # ---------------------------------------------------------- simulator tab
    def _build_sim_tab(self):
        # toolbar
        tb = tk.Frame(self.tab_sim, bg=PANEL)
        tb.pack(fill="x", pady=(0, 6))
        tk.Label(tb, text="Program", bg=PANEL, fg=MUTED).pack(side="left", padx=(10, 4), pady=8)
        cb = ttk.Combobox(tb, textvariable=self.prog_var, values=list(runner.PROGRAMS),
                          state="readonly", width=15)
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: self.load_named(self.prog_var.get()))
        ttk.Button(tb, text="Open…", command=self.open_file).pack(side="left", padx=(8, 2))
        ttk.Button(tb, text="Save", command=self.save_file).pack(side="left", padx=2)

        self._sep(tb)
        ttk.Button(tb, text="⚙ Assemble  F7", style="Accent.TButton",
                   command=self.do_assemble).pack(side="left", padx=2)
        ttk.Button(tb, text="» Step  F10", style="Purple.TButton",
                   command=self.do_step).pack(side="left", padx=2)
        ttk.Button(tb, text="▶ Run  F5", style="Green.TButton",
                   command=self.do_run).pack(side="left", padx=2)
        self.anim_btn = ttk.Button(tb, text="◉ Animate", style="Amber.TButton",
                                   command=self.toggle_animate)
        self.anim_btn.pack(side="left", padx=2)
        ttk.Button(tb, text="↺ Reset", style="Red.TButton",
                   command=self.do_reset).pack(side="left", padx=2)

        self._sep(tb)
        tk.Label(tb, text="Speed", bg=PANEL, fg=MUTED).pack(side="left", padx=(4, 4))
        ttk.Scale(tb, from_=900, to=30, variable=self.speed_var, length=110).pack(side="left")
        tk.Label(tb, text="  Memory cost M", bg=PANEL, fg=MUTED).pack(side="left", padx=(8, 4))
        sp = ttk.Spinbox(tb, from_=1, to=9, textvariable=self.m_var, width=4,
                         command=self.on_m_change)
        sp.pack(side="left")
        sp.bind("<Return>", lambda e: self.on_m_change())

        # main split
        pw = tk.PanedWindow(self.tab_sim, orient="horizontal", bg=BG, sashwidth=6, bd=0)
        pw.pack(fill="both", expand=True)

        # ---- left : editor + console
        left = tk.PanedWindow(pw, orient="vertical", bg=BG, sashwidth=6, bd=0)
        ed_frame = tk.Frame(left, bg=EDITOR_BG, highlightbackground=BORDER, highlightthickness=1)
        self.file_lbl = tk.Label(ed_frame, text="", bg=PANEL2, fg=MUTED, anchor="w", padx=8)
        self.file_lbl.pack(fill="x")
        inner = tk.Frame(ed_frame, bg=EDITOR_BG)
        inner.pack(fill="both", expand=True)
        self.lines = tk.Canvas(inner, width=44, bg=PANEL2, highlightthickness=0)
        self.lines.pack(side="left", fill="y")
        self.editor = tk.Text(inner, bg=EDITOR_BG, fg=FG, insertbackground=ACCENT,
                              font=self.MONO, undo=True, wrap="none", bd=0,
                              padx=8, pady=6, selectbackground="#7c2d12", tabs=("1c",))
        ys = ttk.Scrollbar(inner, orient="vertical", command=self._yview)
        self.editor.configure(yscrollcommand=lambda *a: (ys.set(*a), self._draw_lines()))
        ys.pack(side="right", fill="y")
        self.editor.pack(side="left", fill="both", expand=True)
        for tag, col in (("mn", ACCENT), ("reg", PURPLE), ("num", AMBER),
                         ("label", GREEN), ("comment", "#8a7360"), ("dir", "#ffb4a2")):
            self.editor.tag_configure(tag, foreground=col)
        self.editor.tag_configure("comment", font=(self.MONO[0], self.MONO[1], "italic"))
        self.editor.tag_configure("current", background="#5a2e12")
        self.editor.tag_configure("error", background="#6b1d10")
        self.editor.tag_raise("sel")
        self.editor.bind("<<Modified>>", self._on_modified)
        self.editor.bind("<KeyRelease>", lambda e: self._schedule_highlight())
        left.add(ed_frame, minsize=250, stretch="always")

        con_frame = tk.Frame(left, bg=EDITOR_BG, highlightbackground=BORDER, highlightthickness=1)
        tk.Label(con_frame, text="  Console", bg=PANEL2, fg=MUTED, anchor="w").pack(fill="x")
        self.console = tk.Text(con_frame, bg=EDITOR_BG, fg="#fde2c4", font=self.MONO_S,
                               height=8, bd=0, padx=8, pady=4, state="disabled", wrap="word")
        self.console.tag_configure("err", foreground="#ffab91")
        self.console.tag_configure("ok", foreground="#ffd166")
        self.console.pack(fill="both", expand=True)
        left.add(con_frame, minsize=90)
        pw.add(left, minsize=420, width=560, stretch="always")

        # ---- right : CPU state + bottom notebook
        right = tk.Frame(pw, bg=BG)
        pw.add(right, minsize=560, stretch="always")
        self._build_state_panel(right)

        bn = ttk.Notebook(right)
        bn.pack(fill="both", expand=True, pady=(6, 0))
        self.bottom_nb = bn
        # listing
        f1 = ttk.Frame(bn)
        self.listing = self._tree(f1, ("addr", "code", "bin", "src"),
                                  ("Addr", "Machine code", "Binary", "Source"),
                                  (60, 125, 170, 320))
        bn.add(f1, text=" Listing ")
        # trace
        f2 = ttk.Frame(bn)
        cols = ("step", "pc", "ir", "ins", "act") + tuple(f"r{i}" for i in range(8)) + ("z", "n", "cyc")
        heads = ("#", "PC", "IR", "Instruction", "Action") + tuple(f"R{i}" for i in range(8)) + ("Z", "N", "Cycles")
        widths = (40, 40, 56, 120, 200) + (50,) * 8 + (28, 28, 56)
        self.trace = self._tree(f2, cols, heads, widths)
        bn.add(f2, text=" Trace ")
        # memory
        f3 = ttk.Frame(bn)
        mcols = ("addr",) + tuple(f"c{i}" for i in range(16))
        mheads = ("Addr",) + tuple(f"+{i:X}" for i in range(16))
        self.memtree = self._tree(f3, mcols, mheads, (52,) + (46,) * 16, anchor="center")
        self.memtree.tag_configure("code", foreground=ACCENT)
        self.memtree.tag_configure("data", foreground=AMBER)
        for row in range(16):
            self.memtree.insert("", "end", iid=f"m{row}",
                                values=(f"{row * 16:02X}",) + ("0000",) * 16)
        bn.add(f3, text=" Memory (hex) ")
        # changed memory / results
        f4 = ttk.Frame(bn)
        self.watch = self._tree(f4, ("addr", "hex", "dec", "signed", "note"),
                                ("Address", "Hex", "Unsigned", "Signed", "Note"),
                                (90, 90, 100, 100, 280))
        self.watch.tag_configure("ok", foreground=GREEN)
        self.watch.tag_configure("bad", foreground=RED)
        bn.add(f4, text=" Results / Memory written ")
        self.listing.tag_configure("current", background="#5a2e12")

    def _sep(self, parent):
        tk.Frame(parent, bg=BORDER, width=1, height=26).pack(side="left", padx=10)

    def _tree(self, parent, cols, heads, widths, anchor="w"):
        frame = tk.Frame(parent, bg=BG)
        frame.pack(fill="both", expand=True)
        t = ttk.Treeview(frame, columns=cols, show="headings", selectmode="browse")
        for c, h, w in zip(cols, heads, widths):
            t.heading(c, text=h)
            t.column(c, width=w, minwidth=24, anchor=anchor if c != "src" else "w",
                     stretch=(c in ("src", "act", "note", "m", "v", "res")))
        ys = ttk.Scrollbar(frame, orient="vertical", command=t.yview)
        xs = ttk.Scrollbar(frame, orient="horizontal", command=t.xview)
        t.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)
        ys.pack(side="right", fill="y")
        xs.pack(side="bottom", fill="x")
        t.pack(fill="both", expand=True)
        t.tag_configure("odd", background="#21170f")
        return t

    def _build_state_panel(self, parent):
        top = tk.Frame(parent, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        top.pack(fill="x")

        # PC / IR / decoded
        row = tk.Frame(top, bg=PANEL)
        row.pack(fill="x", padx=10, pady=(8, 4))
        self.pc_lbl = self._kv(row, "PC", "00")
        self.ir_lbl = self._kv(row, "IR", "0000")
        self.dec_lbl = self._kv(row, "Decoded", "-", width=18)
        fl = tk.Frame(row, bg=PANEL)
        fl.pack(side="left", padx=10)
        tk.Label(fl, text="FLAGS", bg=PANEL, fg=MUTED, font=(self.UI[0], 8)).pack(anchor="w")
        lamps = tk.Frame(fl, bg=PANEL)
        lamps.pack()
        self.z_lamp = tk.Label(lamps, text=" Z ", font=self.UI_B, width=3, bd=0)
        self.n_lamp = tk.Label(lamps, text=" N ", font=self.UI_B, width=3, bd=0)
        self.z_lamp.pack(side="left", padx=2)
        self.n_lamp.pack(side="left", padx=2)
        self.halt_lbl = tk.Label(row, text="READY", bg=PANEL2, fg=MUTED, font=self.UI_B, padx=10, pady=6)
        self.halt_lbl.pack(side="right")

        # registers
        regs = tk.Frame(top, bg=PANEL)
        regs.pack(fill="x", padx=10, pady=4)
        self.reg_cells = []
        for i in range(8):
            cell = tk.Frame(regs, bg=PANEL2, highlightbackground=BORDER, highlightthickness=1)
            cell.grid(row=0, column=i, padx=3, sticky="nsew")
            regs.grid_columnconfigure(i, weight=1)
            tk.Label(cell, text=f"R{i}", bg=PANEL2, fg=MUTED, font=(self.UI[0], 8)).pack()
            v = tk.Label(cell, text="0", bg=PANEL2, fg=FG, font=(self.MONO[0], 13, "bold"))
            v.pack()
            hx = tk.Label(cell, text="0000h", bg=PANEL2, fg=MUTED, font=(self.MONO[0], 8))
            hx.pack(pady=(0, 3))
            self.reg_cells.append((cell, v, hx))

        # metrics
        met = tk.Frame(top, bg=PANEL)
        met.pack(fill="x", padx=10, pady=(4, 10))
        self.met_lbls = {}
        for key, title, col in (("ins", "Instructions", ACCENT), ("cyc", "Cycles", GREEN),
                                ("cpi", "CPI", AMBER), ("mem", "Mem accesses", PURPLE),
                                ("jmp", "Taken jumps", "#ffb4a2")):
            c = tk.Frame(met, bg=PANEL2, highlightbackground=BORDER, highlightthickness=1)
            c.pack(side="left", expand=True, fill="x", padx=3)
            tk.Label(c, text=title, bg=PANEL2, fg=MUTED, font=(self.UI[0], 8)).pack(pady=(4, 0))
            l = tk.Label(c, text="0", bg=PANEL2, fg=col, font=(self.UI[0], 15, "bold"))
            l.pack(pady=(0, 4))
            self.met_lbls[key] = l

    def _kv(self, parent, k, v, width=6):
        f = tk.Frame(parent, bg=PANEL)
        f.pack(side="left", padx=(0, 14))
        tk.Label(f, text=k, bg=PANEL, fg=MUTED, font=(self.UI[0], 8)).pack(anchor="w")
        l = tk.Label(f, text=v, bg=PANEL2, fg=ACCENT, font=(self.MONO[0], 13, "bold"),
                     width=width, anchor="w", padx=6)
        l.pack()
        return l

    # ---------------------------------------------------------- performance tab
    def _build_perf_tab(self):
        bar = tk.Frame(self.tab_perf, bg=PANEL)
        bar.pack(fill="x", pady=(0, 6))
        ttk.Button(bar, text="▶ Run all programs", style="Green.TButton",
                   command=self.run_all).pack(side="left", padx=10, pady=8)
        tk.Label(bar, text="Graph", bg=PANEL, fg=MUTED).pack(side="left", padx=(10, 4))
        self.chart_var = tk.StringVar(value="Total cycles (bar)")
        self.chart_names = ["Total cycles (bar)", "Original vs optimized (bar)",
                            "Instruction mix - Program 1 (pie)",
                            "Instruction mix - Program 2 (pie)",
                            "Instruction mix - Program 3 (pie)",
                            "Memory speed M = 1..5 (line)", "CPI of every program (bar)"]
        cb = ttk.Combobox(bar, textvariable=self.chart_var, values=self.chart_names,
                          state="readonly", width=34)
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: self.show_chart())
        ttk.Button(bar, text="Save all graphs as PNG", command=self.save_charts).pack(side="left", padx=10)

        body = tk.PanedWindow(self.tab_perf, orient="horizontal", bg=BG, sashwidth=6, bd=0)
        body.pack(fill="both", expand=True)
        lf = tk.Frame(body, bg=BG)
        self.res_tree = self._tree(lf, ("p", "i", "c", "cpi", "m", "j", "res"),
                                   ("Program", "Instr.", "Cycles", "CPI", "Mem", "Jumps", "Result"),
                                   (120, 60, 60, 60, 50, 55, 280))
        self.res_tree.tag_configure("ok", foreground=GREEN)
        self.res_tree.tag_configure("bad", foreground=RED)
        body.add(lf, minsize=420, width=560)
        self.chart_host = tk.Frame(body, bg="white")
        body.add(self.chart_host, minsize=500, stretch="always")
        tk.Label(self.chart_host, text="Press  ▶ Run all programs  to draw the graphs",
                 bg="white", fg="#555", font=self.UI_B).pack(expand=True)

    # ---------------------------------------------------------- design tab
    def _build_design_tab(self):
        wrap = tk.Frame(self.tab_design, bg=BG)
        wrap.pack(fill="both", expand=True)
        left = tk.Frame(wrap, bg=BG)
        left.pack(side="left", fill="both", expand=True, padx=(0, 6))
        tk.Label(left, text="Group parameters", bg=BG, fg=ACCENT, font=self.UI_B).pack(anchor="w", pady=(4, 2))
        pt = self._tree(left, ("p", "rule", "v"), ("Parameter", "Rule", "Our value"), (170, 230, 260))
        pt.master.configure(height=260)
        rows = [
            ("a", "last 3 digits, member 1", f"{config.a}  ({config.MEMBERS[0][0]})"),
            ("b", "last 3 digits, member 2", f"{config.b}  ({config.MEMBERS[1][0]})"),
            ("T", "a + b + S (S = 5)", str(config.T)),
            ("Opcode key K", "T mod 16", f"{config.K}  ({config.K:X}h)"),
            ("Extra instruction", "row (T mod 7)", f"Row {config.EXTRA_ROW}: {config.EXTRA_INSTRUCTION}"),
            ("Program 2", "option (T mod 5)", f"Option {config.PROGRAM2_OPTION}: {config.PROGRAM2_TEXT}"),
            ("Program 3", "option ((T + b) mod 5)", f"Option {config.PROGRAM3_OPTION}: {config.PROGRAM3_TEXT}"),
            ("Loop count N", "5 + (a mod 6)", str(config.N)),
            ("Memory cost M", "2 + (b mod 3)", f"{config.M} cycles"),
            ("Self-designed", "our choice", "DJNZ rd, label"),
            ("Array (P3)", "a, b, 25, N, a+b, 60, 25, 7", ", ".join(map(str, config.ARRAY))),
        ]
        for i, r in enumerate(rows):
            pt.insert("", "end", values=r, tags=("odd",) if i % 2 else ())

        tk.Label(left, text="Instruction formats (16 bits = 4 hex digits)", bg=BG, fg=ACCENT,
                 font=self.UI_B).pack(anchor="w", pady=(10, 2))
        txt = tk.Text(left, height=13, bg=EDITOR_BG, fg=FG, font=self.MONO_S, bd=0, padx=10, pady=8)
        txt.insert("1.0",
                   "REGISTER  [opcode][rd][rs][0]     LDX STX MOV ADD SUB CMP XOR\n"
                   "IMMEDIATE [opcode][rd][ value ]   LDI LD ST\n"
                   "JUMP      [opcode][0 ][address]   JMP JZ JNZ JN\n"
                   "REG-JUMP  [opcode][rd][address]   DJNZ  (our own format)\n"
                   "NONE      [opcode][0 ][0][0]      HLT\n\n"
                   "Self-designed: DJNZ rd, label\n"
                   "  rd = rd - 1 ; update Z and N ; if rd != 0 then PC = label\n"
                   "  cost: 2 cycles if it jumps, 1 if it falls through\n"
                   "  Why: every loop ends with SUB counter,one + JNZ. DJNZ does both\n"
                   "  in ONE instruction and frees the register holding the constant 1.\n"
                   "  P2: 32 -> 25 cycles,  P3: 79 -> 71 cycles.\n\n"
                   "Registers R0-R7 (16-bit), PC (8-bit), IR (16-bit), flags Z and N.\n"
                   "Memory: 256 words; program from 0, data from 128.")
        txt.configure(state="disabled")
        txt.pack(fill="x")

        right = tk.Frame(wrap, bg=BG)
        right.pack(side="left", fill="both", expand=True)
        tk.Label(right, text=f"Opcode table (K = {config.K:X}h)", bg=BG, fg=ACCENT,
                 font=self.UI_B).pack(anchor="w", pady=(4, 2))
        ot = self._tree(right, ("i", "c", "b", "f", "m", "fl"),
                        ("Instr.", "Opcode", "Binary", "Format", "Meaning", "Flags"),
                        (70, 70, 70, 90, 280, 60))
        for i, r in enumerate(isa.opcode_table_rows()):
            ot.insert("", "end", values=(r[0], r[1], f"{int(r[1], 16):04b}", r[2], r[3], r[4]),
                      tags=("odd",) if i % 2 else ())

    # ================================================================ status
    def _statusbar(self):
        self.status = tk.Label(self, text="", bg=PANEL2, fg=MUTED, anchor="w", padx=12, pady=4)
        self.status.pack(fill="x", side="bottom")
        self.set_status("F7 Assemble   F10 Step   F5 Run   Ctrl+R Reset   Ctrl+S Save   Ctrl+O Open")

    def set_status(self, text):
        self.status.configure(text=text)

    def _bindings(self):
        self.bind("<F7>", lambda e: self.do_assemble())
        self.bind("<F10>", lambda e: self.do_step())
        self.bind("<F5>", lambda e: self.do_run())
        self.bind("<Control-r>", lambda e: self.do_reset())
        self.bind("<Control-s>", lambda e: (self.save_file(), "break")[1])
        self.bind("<Control-o>", lambda e: self.open_file())

    # ================================================================ editor
    def _yview(self, *args):
        self.editor.yview(*args)
        self._draw_lines()

    def _draw_lines(self):
        self.lines.delete("all")
        i = self.editor.index("@0,0")
        while True:
            d = self.editor.dlineinfo(i)
            if d is None:
                break
            n = i.split(".")[0]
            self.lines.create_text(38, d[1] + 2, anchor="ne", text=n, fill="#8a7360", font=self.MONO_S)
            i = self.editor.index(f"{i}+1line")
            if i == self.editor.index("end"):
                break

    def _on_modified(self, _e=None):
        if self.editor.edit_modified():
            self.dirty = True
            self.editor.edit_modified(False)
            self._schedule_highlight()

    def _schedule_highlight(self):
        if getattr(self, "_hl_job", None):
            self.after_cancel(self._hl_job)
        self._hl_job = self.after(120, self.highlight)

    def highlight(self):
        self._hl_job = None
        ed = self.editor
        for t in ("mn", "reg", "num", "label", "comment", "dir"):
            ed.tag_remove(t, "1.0", "end")
        mn = "|".join(sorted(isa.OPCODES, key=len, reverse=True))
        pats = [
            ("num", r"\b(0x[0-9A-Fa-f]+|0b[01]+|[0-9][0-9A-Fa-f]*h|\d+)\b"),
            ("reg", r"\b[Rr][0-7]\b"),
            ("mn", rf"\b({mn})\b"),
            ("dir", r"\b(DATA|EQU|data|equ)\b"),
            ("label", r"^\s*[A-Za-z_]\w*\s*:"),
            ("comment", r"(;|//).*$"),
        ]
        text = ed.get("1.0", "end-1c")
        for ln, line in enumerate(text.split("\n"), start=1):
            for tag, p in pats:
                flags = re.IGNORECASE if tag == "mn" else 0
                for m in re.finditer(p, line, flags):
                    if tag == "label" and line.strip().upper().startswith("DATA"):
                        continue
                    ed.tag_add(tag, f"{ln}.{m.start()}", f"{ln}.{m.end()}")
        ed.tag_raise("comment")
        self._draw_lines()

    def set_source(self, text):
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", text)
        self.editor.edit_reset()
        self.editor.edit_modified(False)   # loading a file is not a user edit
        self.highlight()
        self.dirty = True

    # ================================================================ files
    def load_named(self, name):
        self.stop_animate()
        path = runner.path_of(name)
        self._load_path(path)
        self.prog_var.set(name)
        self.do_assemble(quiet=True)

    def _load_path(self, path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                self.set_source(f.read())
        except OSError as e:
            messagebox.showerror("Open file", str(e))
            return
        self.current_file = path
        self.file_lbl.configure(text="  " + os.path.basename(path))

    def open_file(self):
        p = filedialog.askopenfilename(initialdir=runner.PROG_DIR,
                                       filetypes=[("Assembly", "*.asm"), ("All files", "*.*")])
        if p:
            self.stop_animate()
            self._load_path(p)
            self.prog_var.set("")
            self.do_assemble(quiet=True)

    def save_file(self):
        p = self.current_file
        if not p:
            p = filedialog.asksaveasfilename(initialdir=runner.PROG_DIR, defaultextension=".asm",
                                             filetypes=[("Assembly", "*.asm")])
        if not p:
            return
        with open(p, "w", encoding="utf-8") as f:
            f.write(self.editor.get("1.0", "end-1c"))
        self.current_file = p
        self.file_lbl.configure(text="  " + os.path.basename(p))
        self.log(f"Saved {p}", "ok")

    # ================================================================ console
    def log(self, text, tag=None):
        self.console.configure(state="normal")
        self.console.insert("end", text + "\n", tag)
        self.console.see("end")
        self.console.configure(state="disabled")

    # ================================================================ actions
    def do_assemble(self, quiet=False):
        self.stop_animate()
        self.editor.tag_remove("error", "1.0", "end")
        src = self.editor.get("1.0", "end-1c")
        try:
            self.prog = assemble(src)
        except AssemblyError as e:
            self.prog = None
            self.cpu = CPU()                     # show a clean CPU, not the old program
            self.listing.delete(*self.listing.get_children())
            self._clear_trace()
            self.refresh()
            self.cpu = None
            self.log("ASSEMBLY ERROR  " + str(e), "err")
            if e.line_no:
                self.editor.tag_add("error", f"{e.line_no}.0", f"{e.line_no}.end+1c")
                self.editor.see(f"{e.line_no}.0")
            self.set_status(f"Assembly error on line {e.line_no}: {e.message}")
            if not quiet:
                messagebox.showerror("Assembly error", str(e))
            return False
        self.dirty = False
        self.cpu = CPU(self.prog.memory, m=self.m_var.get())
        self._fill_listing()
        self._clear_trace()
        self.refresh()
        self.log(f"Assembled OK: {self.prog.size} instructions, {len(self.prog.data)} data words. "
                 f"Machine code: {' '.join(self.prog.hex_lines())}", "ok")
        self.set_status("Assembled. Press F10 to step or F5 to run.")
        return True

    def _ready(self):
        if self.prog is None or self.dirty or self.cpu is None:
            return self.do_assemble()
        return True

    def do_step(self):
        if not self._ready():
            return
        if self.cpu.halted:
            self.set_status("Program has halted. Press Reset to run again.")
            return
        try:
            rec = self.cpu.step()
        except SimulationError as e:
            self.log("SIMULATION ERROR  " + str(e), "err")
            self.stop_animate()
            return
        self._add_trace(rec)
        self.refresh(changed=rec)
        if self.cpu.halted:
            self._finished()

    def do_run(self):
        if not self._ready():
            return
        self.stop_animate()
        if self.cpu.halted:
            self.do_reset()
        start = len(self.cpu.trace)
        try:
            self.cpu.run()
        except SimulationError as e:
            self.log("SIMULATION ERROR  " + str(e), "err")
        for rec in self.cpu.trace[start:]:
            self._add_trace(rec)
        self.refresh()
        if self.cpu.halted:
            self._finished()

    def toggle_animate(self):
        if self.animating:
            self.stop_animate()
            return
        if not self._ready():
            return
        if self.cpu.halted:
            self.do_reset()
        self.animating = True
        self.anim_btn.configure(text="■ Pause")
        self._tick()

    def _tick(self):
        if not self.animating:
            return
        self.do_step()
        if self.cpu and not self.cpu.halted and self.animating:
            self.after(int(self.speed_var.get()), self._tick)
        else:
            self.stop_animate()

    def stop_animate(self):
        self.animating = False
        if hasattr(self, "anim_btn"):
            self.anim_btn.configure(text="◉ Animate")

    def do_reset(self):
        self.stop_animate()
        if self.dirty or self.prog is None:
            self.do_assemble()
            return
        self.cpu = CPU(self.prog.memory, m=self.m_var.get())
        self._clear_trace()
        self.refresh()
        self.log("Reset: registers, flags, counters and memory restored.")

    def on_m_change(self):
        try:
            m = int(self.m_var.get())
        except (ValueError, tk.TclError):
            m = config.M
        m = max(1, min(9, m))
        self.m_var.set(m)
        self.log(f"Memory cost M set to {m}. Re-running from the start.")
        if self.prog and not self.dirty:
            self.do_reset()

    def _finished(self):
        c = self.cpu
        self.log(f"HALT. Instructions = {c.instruction_count}, cycles = {c.cycles}, "
                 f"CPI = {c.cpi:.3f}, memory accesses = {c.memory_accesses}", "ok")
        name = self.prog_var.get()
        if name in runner.PROGRAMS and not self.dirty:
            for addr, want in runner.PROGRAMS[name][1].items():
                got = c.memory[addr]
                tag = "ok" if got == want else "err"
                self.log(f"   memory[{addr}] = {_signed(got)}   expected {_signed(want)}   "
                         f"{'CORRECT ✓' if got == want else 'WRONG ✗'}", tag)
        self.bottom_nb.select(3)

    # ================================================================ views
    def _fill_listing(self):
        self.listing.delete(*self.listing.get_children())
        for i, (addr, word, _ln, src) in enumerate(self.prog.code):
            self.listing.insert("", "end", iid=f"a{addr}",
                                values=(f"{addr:02X}", f"{word:04X}",
                                        " ".join(f"{word:016b}"[k:k + 4] for k in range(0, 16, 4)),
                                        src.strip()),
                                tags=("odd",) if i % 2 else ())
        for addr in sorted(self.prog.data):
            v = self.prog.data[addr]
            self.listing.insert("", "end", values=(f"{addr:02X}", f"{v:04X}", "DATA",
                                                   f"({addr}) = {_signed(v)}"))

    def _clear_trace(self):
        self.trace.delete(*self.trace.get_children())

    def _add_trace(self, r):
        vals = (r.step, f"{r.pc:02X}", f"{r.ir:04X}", r.text, r.action) + \
               tuple(_signed(x) for x in r.regs) + (r.z, r.n, r.cycles)
        iid = self.trace.insert("", "end", values=vals, tags=("odd",) if r.step % 2 else ())
        self.trace.see(iid)

    def refresh(self, changed=None):
        c = self.cpu
        if c is None:
            return
        self.pc_lbl.configure(text=f"{c.pc:02X}")
        self.ir_lbl.configure(text=f"{c.ir:04X}")
        self.dec_lbl.configure(text=isa.disassemble(c.ir) if c.trace else "-")
        for lamp, key in ((self.z_lamp, "Z"), (self.n_lamp, "N")):
            on = c.flags[key] == 1
            lamp.configure(bg=GREEN if on else PANEL2, fg="#1c1410" if on else MUTED)
        if c.halted:
            self.halt_lbl.configure(text="HALTED", bg=RED, fg="white")
        elif c.trace:
            self.halt_lbl.configure(text="RUNNING", bg=AMBER, fg="#1c1410")
        else:
            self.halt_lbl.configure(text="READY", bg=PANEL2, fg=MUTED)

        prev = c.trace[-2].regs if len(c.trace) >= 2 else [0] * 8
        for i, (cell, v, hx) in enumerate(self.reg_cells):
            val = c.registers[i]
            v.configure(text=str(_signed(val)))
            hx.configure(text=f"{val:04X}h")
            hit = changed is not None and val != prev[i]
            col = "#7a4a12" if hit else PANEL2
            for w in (cell, v, hx):
                w.configure(bg=col)

        self.met_lbls["ins"].configure(text=str(c.instruction_count))
        self.met_lbls["cyc"].configure(text=str(c.cycles))
        self.met_lbls["cpi"].configure(text=f"{c.cpi:.2f}")
        self.met_lbls["mem"].configure(text=str(c.memory_accesses))
        self.met_lbls["jmp"].configure(text=str(c.jumps_taken))

        # memory grid
        for row in range(16):
            vals = [f"{row * 16:02X}"]
            for col in range(16):
                a = row * 16 + col
                w = c.memory[a]
                mark = "*" if a in c.changed_mem else ""
                vals.append(f"{w:04X}{mark}")
            size = self.prog.size if self.prog else 0
            tag = "code" if row * 16 < size else ("data" if row >= 8 else "")
            self.memtree.item(f"m{row}", values=vals, tags=(tag,) if tag else ())

        # written memory + expected results
        self.watch.delete(*self.watch.get_children())
        expected = {}
        name = self.prog_var.get()
        if name in runner.PROGRAMS and not self.dirty:
            expected = runner.PROGRAMS[name][1]
        for a in sorted(set(c.changed_mem) | set(expected)):
            w = c.memory[a]
            note, tag = "written by program", ()
            if a in expected:
                ok = w == expected[a]
                note = f"expected {_signed(expected[a])}  " + ("CORRECT ✓" if ok else
                                                               ("not yet" if not c.halted else "WRONG ✗"))
                tag = ("ok",) if ok else (("bad",) if c.halted else ())
            self.watch.insert("", "end", values=(f"{a} ({a:02X}h)", f"{w:04X}", w, _signed(w), note), tags=tag)

        # highlight next instruction
        self.editor.tag_remove("current", "1.0", "end")
        for it in self.listing.tag_has("current"):
            self.listing.item(it, tags=())
        if not c.halted and self.prog:
            ln = self.prog.addr_to_line.get(c.pc)
            if ln:
                self.editor.tag_add("current", f"{ln}.0", f"{ln}.end+1c")
                self.editor.see(f"{ln}.0")
            if self.listing.exists(f"a{c.pc}"):
                self.listing.item(f"a{c.pc}", tags=("current",))
                self.listing.see(f"a{c.pc}")
        self.set_status(f"PC = {c.pc:02X}h   cycles = {c.cycles}   "
                        f"instructions = {c.instruction_count}   M = {c.m}")

    # ================================================================ performance
    def run_all(self):
        try:
            self.results = runner.run_all(m=config.M)
        except (AssemblyError, SimulationError, OSError) as e:
            messagebox.showerror("Run all", str(e))
            return
        self.res_tree.delete(*self.res_tree.get_children())
        for name, (_p, cpu, checks) in self.results.items():
            ok = all(x[3] for x in checks)
            res = ", ".join(f"[{a}]={_signed(g)}" for a, _w, g, _ok in checks)
            self.res_tree.insert("", "end", values=(name, cpu.instruction_count, cpu.cycles,
                                                    f"{cpu.cpi:.3f}", cpu.memory_accesses,
                                                    cpu.jumps_taken, res + ("  ✓" if ok else "  ✗")),
                                 tags=("ok" if ok else "bad",))
        ms, sweep = runner.memory_sweep()
        self.res_tree.insert("", "end", values=("", "", "", "", "", "", ""))
        self.res_tree.insert("", "end", values=("M sweep →", *[f"M={m}" for m in ms], ""))
        for name, vals in sweep.items():
            self.res_tree.insert("", "end", values=(name, *vals, ""))
        self.show_chart()
        self.log("All programs run. Results and graphs are in the Performance tab.", "ok")

    def _make_fig(self):
        r = self.results
        n = self.chart_names.index(self.chart_var.get())
        return [lambda: charts.cycles_bar(r), lambda: charts.optimized_bar(r),
                lambda: charts.mix_pie(r["Program 1"][1], "Program 1"),
                lambda: charts.mix_pie(r["Program 2"][1], "Program 2"),
                lambda: charts.mix_pie(r["Program 3"][1], "Program 3"),
                charts.memory_line, lambda: charts.cpi_bar(r)][n]()

    def show_chart(self):
        if self.results is None:
            self.run_all()
            return
        for w in self.chart_host.winfo_children():
            w.destroy()
        fig = self._make_fig()
        canvas = FigureCanvasTkAgg(fig, master=self.chart_host)
        tb = NavigationToolbar2Tk(canvas, self.chart_host, pack_toolbar=False)
        tb.update()
        tb.pack(side="bottom", fill="x")
        canvas.get_tk_widget().pack(fill="both", expand=True)
        canvas.draw()
        self.chart_canvas = canvas

    def save_charts(self):
        if self.results is None:
            self.run_all()
        d = filedialog.askdirectory(initialdir=runner.OUT_DIR) or runner.OUT_DIR
        paths = charts.save_all(self.results, d)
        self.log(f"Saved {len(paths)} graphs to {d}", "ok")
        messagebox.showinfo("Graphs saved", f"Saved {len(paths)} PNG files to:\n{d}")


def main():
    try:                                   # sharp text on Windows high-DPI screens
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    app = CPUStudio()
    app.mainloop()


if __name__ == "__main__":
    main()

import tkinter as tk
from tkinter import ttk, messagebox, font
import math
import random

# ─────────────────────────────────────────────
#  DATA MODEL
# ─────────────────────────────────────────────

class Segment:
    def __init__(self, name, size):
        self.name = name
        self.size = size
        self.base = None  # assigned when allocated

class Process:
    def __init__(self, pid):
        self.pid = pid
        self.segments: list[Segment] = []

class Hole:
    def __init__(self, start, size):
        self.start = start
        self.size = size

class MemoryManager:
    def __init__(self, total_size: int):
        self.total = total_size
        self.holes: list[Hole] = []          # free partitions table
        self.allocated: dict[str, list[tuple]] = {}  # pid -> [(base, size, seg_name)]
        self.processes: dict[str, Process] = {}

    # ── helpers ──────────────────────────────
    def _merge_holes(self):
        self.holes.sort(key=lambda h: h.start)
        merged = []
        for h in self.holes:
            if merged and merged[-1].start + merged[-1].size == h.start:
                merged[-1].size += h.size
            else:
                merged.append(Hole(h.start, h.size))
        self.holes = merged

    def _first_fit(self, size) -> Hole | None:
        for h in self.holes:
            if h.size >= size:
                return h
        return None

    def _best_fit(self, size) -> Hole | None:
        candidates = [h for h in self.holes if h.size >= size]
        if not candidates:
            return None
        return min(candidates, key=lambda h: h.size)

    def _place_segment(self, hole: Hole, seg: Segment):
        seg.base = hole.start
        # shrink or remove hole
        if hole.size == seg.size:
            self.holes.remove(hole)
        else:
            hole.start += seg.size
            hole.size -= seg.size

    # ── public API ───────────────────────────
    def add_hole(self, start: int, size: int):
        self.holes.append(Hole(start, size))
        self._merge_holes()

    def allocate(self, process: Process, method: str) -> tuple[bool, str]:
        """Try to allocate all segments of a process. Returns (success, message)."""
        fit_fn = self._first_fit if method == "First-Fit" else self._best_fit
        temp_holes = [Hole(h.start, h.size) for h in self.holes]  # snapshot

        placements = []
        failed_segs = []
        for seg in process.segments:
            hole = fit_fn(seg.size) if method == "First-Fit" else self._best_fit(seg.size)
            # search in *current* (temporarily modified) holes
            # Redo with temp copy properly
            pass

        # Proper rollback-safe allocation
        working_holes = [Hole(h.start, h.size) for h in self.holes]

        def find_in(holes, size, method):
            if method == "First-Fit":
                for h in holes:
                    if h.size >= size:
                        return h
            else:
                candidates = [h for h in holes if h.size >= size]
                return min(candidates, key=lambda h: h.size) if candidates else None

        seg_placements = []  # (seg, base)
        success = True
        for seg in process.segments:
            h = find_in(working_holes, seg.size, method)
            if h is None:
                success = False
                failed_segs.append(seg.name)
                break
            base = h.start
            seg_placements.append((seg, base))
            if h.size == seg.size:
                working_holes.remove(h)
            else:
                h.start += seg.size
                h.size -= seg.size

        if not success:
            return False, f"Process {process.pid} could not be allocated — segment(s) don't fit: {', '.join(failed_segs)}"

        # commit
        self.holes = working_holes
        self.processes[process.pid] = process
        alloc_entries = []
        for seg, base in seg_placements:
            seg.base = base
            alloc_entries.append((base, seg.size, seg.name))
        self.allocated[process.pid] = alloc_entries
        self._merge_holes()
        return True, f"Process {process.pid} allocated successfully."

    def deallocate(self, pid: str) -> tuple[bool, str]:
        if pid not in self.allocated:
            return False, f"Process {pid} not found."
        for base, size, _ in self.allocated[pid]:
            self.holes.append(Hole(base, size))
        del self.allocated[pid]
        del self.processes[pid]
        self._merge_holes()
        return True, f"Process {pid} deallocated. Memory merged with adjacent holes."

    def deallocate_all(self) -> tuple[bool, str]:
        if not self.allocated:
            return False, "No processes are currently allocated."

        for pid in list(self.allocated.keys()):
            for base, size, _ in self.allocated[pid]:
                self.holes.append(Hole(base, size))
            del self.allocated[pid]
            self.processes.pop(pid, None)

        self._merge_holes()
        return True, "All processes deallocated. Memory merged with adjacent holes."

    def memory_map(self) -> list[dict]:
        """Returns sorted list of blocks: {start, end, type('free'|pid), label}"""
        blocks = []
        for pid, segs in self.allocated.items():
            for base, size, name in segs:
                blocks.append({"start": base, "end": base + size,
                                "type": pid, "label": f"{pid}:{name}\n({size})"})
        for h in self.holes:
            blocks.append({"start": h.start, "end": h.start + h.size,
                           "type": "free", "label": f"FREE\n({h.size})"})
        # Unused (never declared as hole or allocated)
        used_ranges = sorted([(b["start"], b["end"]) for b in blocks], key=lambda x: x[0])
        filled = []
        pos = 0
        for s, e in used_ranges:
            if s > pos:
                filled.append({"start": pos, "end": s, "type": "unused", "label": f"UNUSED\n({s-pos})"})
            pos = max(pos, e)
        if pos < self.total:
            filled.append({"start": pos, "end": self.total, "type": "unused", "label": f"UNUSED\n({self.total-pos})"})
        blocks.extend(filled)
        blocks.sort(key=lambda b: b["start"])
        return blocks


# ─────────────────────────────────────────────
#  COLOUR PALETTE
# ─────────────────────────────────────────────
BG         = "#0d0f14"
SURFACE    = "#161b25"
SURFACE2   = "#1e2535"
ACCENT     = "#00d4ff"
ACCENT2    = "#7c3aed"
SUCCESS    = "#10b981"
WARN       = "#f59e0b"
DANGER     = "#ef4444"
TEXT       = "#e2e8f0"
TEXT_DIM   = "#64748b"
BORDER     = "#2d3748"

PROCESS_COLORS = [
    "#7c3aed", "#0ea5e9", "#10b981", "#f59e0b",
    "#ef4444", "#ec4899", "#14b8a6", "#8b5cf6",
    "#f97316", "#06b6d4",
]

FREE_COLOR   = "#1a3a2a"
FREE_FG      = "#10b981"
UNUSED_COLOR = "#1a1f2e"
UNUSED_FG    = "#3d4a6b"


# ─────────────────────────────────────────────
#  MAIN APPLICATION
# ─────────────────────────────────────────────
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Memory Allocation Simulator")
        self.configure(bg=BG)
        self.geometry("1200x800")
        self.minsize(1000, 700)
        self.resizable(True, True)

        self.manager: MemoryManager | None = None
        self.process_color_map: dict[str, str] = {}
        self.color_idx = 0

        self._setup_styles()
        self._build_ui()

    # ── styles ───────────────────────────────
    def _setup_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")

        style.configure("TFrame", background=BG)
        style.configure("Surface.TFrame", background=SURFACE)
        style.configure("Surface2.TFrame", background=SURFACE2)

        style.configure("TLabel", background=BG, foreground=TEXT,
                        font=("Consolas", 10))
        style.configure("Surface.TLabel", background=SURFACE, foreground=TEXT,
                        font=("Consolas", 10))
        style.configure("Head.TLabel", background=BG, foreground=ACCENT,
                        font=("Consolas", 13, "bold"))
        style.configure("Title.TLabel", background=BG, foreground=TEXT,
                        font=("Consolas", 20, "bold"))
        style.configure("Sub.TLabel", background=BG, foreground=TEXT_DIM,
                        font=("Consolas", 9))

        style.configure("TEntry", fieldbackground=SURFACE2, foreground=TEXT,
                        insertcolor=ACCENT, borderwidth=0,
                        font=("Consolas", 10))
        style.map("TEntry", fieldbackground=[("focus", SURFACE)])

        style.configure("TCombobox", fieldbackground=SURFACE2, foreground=TEXT,
                        background=SURFACE2, selectbackground=SURFACE2,
                        selectforeground=ACCENT,
                        font=("Consolas", 10))
        style.map("TCombobox",
                  fieldbackground=[("readonly", SURFACE2)],
                  foreground=[("readonly", TEXT)])

        style.configure("Accent.TButton",
                        background=ACCENT2, foreground=TEXT,
                        font=("Consolas", 10, "bold"),
                        borderwidth=0, focuscolor="none", padding=(12, 6))
        style.map("Accent.TButton",
                  background=[("active", "#6d28d9"), ("pressed", "#5b21b6")])

        style.configure("Danger.TButton",
                        background=DANGER, foreground=TEXT,
                        font=("Consolas", 10, "bold"),
                        borderwidth=0, focuscolor="none", padding=(12, 6))
        style.map("Danger.TButton",
                  background=[("active", "#dc2626"), ("pressed", "#b91c1c")])

        style.configure("Success.TButton",
                        background=SUCCESS, foreground="#0d0f14",
                        font=("Consolas", 10, "bold"),
                        borderwidth=0, focuscolor="none", padding=(12, 6))
        style.map("Success.TButton",
                  background=[("active", "#059669"), ("pressed", "#047857")])

        style.configure("Treeview",
                        background=SURFACE2, foreground=TEXT,
                        fieldbackground=SURFACE2, rowheight=22,
                        font=("Consolas", 9))
        style.configure("Treeview.Heading",
                        background=SURFACE, foreground=ACCENT,
                        font=("Consolas", 9, "bold"), borderwidth=0)
        style.map("Treeview",
                  background=[("selected", ACCENT2)],
                  foreground=[("selected", TEXT)])

    # ── top-level layout ─────────────────────
    def _build_ui(self):
        # ── header ──
        hdr = tk.Frame(self, bg=SURFACE, height=60)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        tk.Label(hdr, text="Memory Allocation Simulator", bg=SURFACE,
                 fg=ACCENT, font=("Consolas", 18, "bold")).pack(side="left", padx=20, pady=10)
        tk.Label(hdr, text="Solo project by Tadros Karam Kamel 2100425 ENG ASU SPRING26", bg=SURFACE,
                 fg=ACCENT, font=("Consolas", 10, "bold")).pack(side="left", padx=20, pady=10)
        ttk.Button(hdr, text="scenario", style="Accent.TButton",
                   command=self._show_scenario_popup).pack(side="right", padx=18, pady=12)
     

        # ── body ──
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=12, pady=12)

        # left panel
        left = tk.Frame(body, bg=BG, width=340)
        left.pack(side="left", fill="y", padx=(0, 10))
        left.pack_propagate(False)

        # right panel
        right = tk.Frame(body, bg=BG)
        right.pack(side="left", fill="both", expand=True)

        self._build_left(left)
        self._build_right(right)

    # ─────── LEFT PANEL ──────────────────────
    def _build_left(self, parent):
        # ── Step 1: init memory ──
        self._section(parent, "① INITIALISE MEMORY")
        f1 = tk.Frame(parent, bg=SURFACE, bd=0, highlightbackground=BORDER,
                      highlightthickness=1)
        f1.pack(fill="x", pady=(0, 8))
        self._row(f1, "Total size (KB):", "e_total", "4096")
        self._row(f1, "Hole start:", "e_hstart", "0")
        self._row(f1, "Hole size:", "e_hsize", "4096")
        btn_frame = tk.Frame(f1, bg=SURFACE)
        btn_frame.pack(fill="x", padx=10, pady=(4, 10))
        ttk.Button(btn_frame, text="Init Memory", style="Success.TButton",
                   command=self._cmd_init).pack(side="left", padx=(0, 6))
        ttk.Button(btn_frame, text="Add Hole", style="Accent.TButton",
                   command=self._cmd_add_hole).pack(side="left")
        ttk.Button(btn_frame, text="Reset All", style="Danger.TButton",
               command=self._cmd_reset_all).pack(side="left", padx=(6, 0))

        # ── Step 2: add process ──
        self._section(parent, "② ADD PROCESS")
        f2 = tk.Frame(parent, bg=SURFACE, bd=0, highlightbackground=BORDER,
                      highlightthickness=1)
        f2.pack(fill="x", pady=(0, 8))
        self._row(f2, "Process ID:", "e_pid", "P1")
        self._row(f2, "Segments (name:size ...):", "e_segs", "Code:50 Data:200 Stack:100")

        mrow = tk.Frame(f2, bg=SURFACE)
        mrow.pack(fill="x", padx=10, pady=(2, 6))
        tk.Label(mrow, text="Method:", bg=SURFACE, fg=TEXT_DIM,
                 font=("Consolas", 9), width=14, anchor="w").pack(side="left")
        self.method_var = tk.StringVar(value="First-Fit")
        cb = ttk.Combobox(mrow, textvariable=self.method_var,
                          values=["First-Fit", "Best-Fit"],
                          state="readonly", width=14)
        cb.pack(side="left")

        ttk.Button(f2, text="Allocate Process", style="Accent.TButton",
                   command=self._cmd_allocate).pack(fill="x", padx=10, pady=(4, 10))

        # ── Step 3: deallocate ──
        self._section(parent, "③ DEALLOCATE PROCESS")
        f3 = tk.Frame(parent, bg=SURFACE, bd=0, highlightbackground=BORDER,
                      highlightthickness=1)
        f3.pack(fill="x", pady=(0, 8))
        self._row(f3, "Process ID:", "e_dpid", "")
        ttk.Button(f3, text="Deallocate", style="Danger.TButton",
                   command=self._cmd_deallocate).pack(fill="x", padx=10, pady=(4, 10))
        ttk.Button(f3, text="Deallocate All", style="Accent.TButton",
               command=self._cmd_deallocate_all).pack(fill="x", padx=10, pady=(0, 10))

        # ── log ──
        self._section(parent, "④ EVENT LOG")
        log_frame = tk.Frame(parent, bg=SURFACE, bd=0,
                             highlightbackground=BORDER, highlightthickness=1)
        log_frame.pack(fill="both", expand=True)
        self.log_box = tk.Text(log_frame, bg=SURFACE2, fg=TEXT_DIM,
                               font=("Consolas", 8), state="disabled",
                               wrap="word", bd=0, padx=6, pady=6,
                               insertbackground=ACCENT)
        sb = tk.Scrollbar(log_frame, command=self.log_box.yview, bg=SURFACE)
        self.log_box.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.log_box.pack(fill="both", expand=True)

    def _section(self, parent, text):
        tk.Label(parent, text=text, bg=BG, fg=ACCENT,
                 font=("Consolas", 9, "bold")).pack(anchor="w", pady=(8, 2))

    def _show_scenario_popup(self):
        popup = tk.Toplevel(self)
        popup.title("Scenario")
        popup.configure(bg=SURFACE)
        popup.resizable(False, False)
        popup.geometry("700x700")
        popup.transient(self)
        popup.grab_set()

        frame = tk.Frame(popup, bg=SURFACE, bd=0, highlightbackground=BORDER,
                         highlightthickness=1)
        frame.pack(fill="both", expand=True, padx=12, pady=12)

        tk.Label(frame, text="Scenario + Test Case", bg=SURFACE, fg=ACCENT,
                 font=("Consolas", 14, "bold")).pack(pady=(16, 8))
  
        tk.Label(
        frame,
    text="""Scenario to be done:

1- Allocate segments using either First-Fit or Best-Fit allocation methodology.

2- If one segment or more of a process cannot fit in any hole, generate a message stating that this process does not fit.

3- Deallocate a process and merge neighbouring holes.
""",
    font=("Consolas", 10),
    justify="left",
    wraplength=400
).pack()
        
        tk.Label(
    frame,
    text=(
        "TEST CASE  (Total Memory: 1000 KB)\n"
        "\n"
        "Holes[start:size]:  [0:100]  [150:200]  [400:300]  [750:250]\n"
        "\n"
        "① Allocate P1 — First-Fit:  Code:80  Data:60\n"
        "   Code→base 0   Data→base 150   ✓ Success\n"
        "\n"
        "② Allocate P2 — Best-Fit:  Code:90  Stack:240\n"
        "   Code→base 210   Stack→base 400   ✓ Success\n"
        "\n"
        "③ Allocate P3 — First-Fit:  Code:30  Data:400\n"
        "   Data:400 fits nowhere   ✗ Rejected (full rollback)\n"
        "\n"
        "④ Deallocate P1\n"
        "   Holes merge: [0:100] restored, [150:200] merged\n"
        "\n"
        "⑤ Allocate P3 — First-Fit:  Code:30  Data:200\n"
        "   Code→base 0   Data→base 750   ✓ Success\n"
    ),
    font=("Consolas", 10),
    justify="left",
    wraplength=400
).pack()



    def _row(self, parent, label, attr, default=""):
        row = tk.Frame(parent, bg=SURFACE)
        row.pack(fill="x", padx=10, pady=3)
        tk.Label(row, text=label, bg=SURFACE, fg=TEXT_DIM,
                 font=("Consolas", 9), width=20, anchor="w").pack(side="left")
        e = ttk.Entry(row, width=18)
        e.insert(0, default)
        e.pack(side="left", fill="x", expand=True)
        setattr(self, attr, e)

    # ─────── RIGHT PANEL ─────────────────────
    def _build_right(self, parent):
        # tabs
        nb = ttk.Notebook(parent)
        nb.pack(fill="both", expand=True)

        self.tab_mem = tk.Frame(nb, bg=BG)
        self.tab_seg = tk.Frame(nb, bg=BG)
        self.tab_tbl = tk.Frame(nb, bg=BG)

        nb.add(self.tab_mem, text="  Memory Layout  ")
        nb.add(self.tab_seg, text="  Segment Tables  ")
        nb.add(self.tab_tbl, text="  Partition Tables  ")

        self._build_tab_memory(self.tab_mem)
        self._build_tab_segtable(self.tab_seg)
        self._build_tab_partition(self.tab_tbl)

    # ── Memory Layout Canvas ──────────────────
    def _build_tab_memory(self, parent):
        label = tk.Label(parent, text="Memory Layout (visual representation)",
                         bg=BG, fg=TEXT_DIM, font=("Consolas", 9))
        label.pack(pady=(6, 2))

        canvas_frame = tk.Frame(parent, bg=BG)
        canvas_frame.pack(fill="both", expand=True, padx=8, pady=4)

        self.canvas = tk.Canvas(canvas_frame, bg=SURFACE, bd=0,
                                highlightthickness=0)
        v_sb = tk.Scrollbar(canvas_frame, orient="vertical",
                            command=self.canvas.yview, bg=SURFACE)
        self.canvas.configure(yscrollcommand=v_sb.set)
        v_sb.pack(side="right", fill="y")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self._draw_memory())

    def _get_process_color(self, pid):
        if pid not in self.process_color_map:
            self.process_color_map[pid] = PROCESS_COLORS[self.color_idx % len(PROCESS_COLORS)]
            self.color_idx += 1
        return self.process_color_map[pid]

    def _draw_memory(self):
        c = self.canvas
        c.delete("all")
        if not self.manager:
            c.create_text(c.winfo_width() // 2, 80, text="Initialise memory to begin",
                          fill=TEXT_DIM, font=("Consolas", 11))
            return

        blocks = self.manager.memory_map()
        if not blocks:
            return

        W = c.winfo_width()
        pad_x = 60
        bar_w = W - pad_x - 80
        bar_x = pad_x
        block_h = 54
        gap = 3
        top_y = 20

        total = self.manager.total
        scale = bar_w / total if total else 1

        total_h = top_y + len(blocks) * (block_h + gap) + 40
        c.configure(scrollregion=(0, 0, W, total_h))

        # address axis header
        c.create_text(bar_x - 8, top_y - 8, text="ADDR", fill=TEXT_DIM,
                      font=("Consolas", 7), anchor="e")

        for i, blk in enumerate(blocks):
            y = top_y + i * (block_h + gap)
            bx = bar_x
            bw = max(4, (blk["end"] - blk["start"]) * scale)

            if blk["type"] == "free":
                fill = FREE_COLOR
                fg = FREE_FG
                border = FREE_FG
            elif blk["type"] == "unused":
                fill = UNUSED_COLOR
                fg = UNUSED_FG
                border = UNUSED_FG
            else:
                col = self._get_process_color(blk["type"])
                fill = col
                fg = col
                border = col

            # block rectangle
            c.create_rectangle(bx, y, bx + bw, y + block_h,
                               fill=fill, outline=border, width=1)

            # label
            label = blk["label"]
            if blk["type"] not in ("free", "unused") and bw < 90:
                c.create_text(bx + bw + 8, y + block_h / 2,
                              text=label, fill=fg,
                              font=("Consolas", 8, "bold"), anchor="w")
            else:
                c.create_text(bx + bw / 2, y + block_h / 2,
                              text=label, fill=fg,
                              font=("Consolas", 8, "bold"), anchor="center",
                              width=max(20, bw - 8))

            # address labels
            c.create_text(bx - 4, y + block_h / 2,
                          text=str(blk["start"]), fill=TEXT_DIM,
                          font=("Consolas", 7), anchor="e")

        # last address
        if blocks:
            last = blocks[-1]
            y_last = top_y + len(blocks) * (block_h + gap)
            c.create_text(bar_x - 4, y_last - block_h // 2 + 10,
                          text=str(last["end"]), fill=TEXT_DIM,
                          font=("Consolas", 7), anchor="e")

        # legend
        lx = bar_x + bar_w + 12
        ly = top_y
        c.create_text(lx, ly, text="Legend", fill=TEXT_DIM,
                      font=("Consolas", 8, "bold"), anchor="nw")
        ly += 16
        items = [("FREE", FREE_FG), ("UNUSED", UNUSED_FG)]
        for pid, col in self.process_color_map.items():
            items.append((pid, col))
        for label, col in items:
            c.create_rectangle(lx, ly, lx + 10, ly + 10,
                               fill=col, outline=col)
            c.create_text(lx + 14, ly + 5, text=label, fill=col,
                          font=("Consolas", 7), anchor="w")
            ly += 16

    # ── Segment Tables ────────────────────────
    def _build_tab_segtable(self, parent):
        lbl = tk.Label(parent, text="Segment table for each allocated process",
                       bg=BG, fg=TEXT_DIM, font=("Consolas", 9))
        lbl.pack(pady=(6, 2))

        frame = tk.Frame(parent, bg=BG)
        frame.pack(fill="both", expand=True, padx=8, pady=4)

        self.seg_canvas = tk.Canvas(frame, bg=BG, bd=0, highlightthickness=0)
        sb = tk.Scrollbar(frame, orient="vertical",
                          command=self.seg_canvas.yview, bg=BG)
        self.seg_canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.seg_canvas.pack(fill="both", expand=True)

        self.seg_inner = tk.Frame(self.seg_canvas, bg=BG)
        self.seg_canvas.create_window((0, 0), window=self.seg_inner, anchor="nw")
        self.seg_inner.bind("<Configure>",
                            lambda e: self.seg_canvas.configure(
                                scrollregion=self.seg_canvas.bbox("all")))

    def _refresh_seg_tables(self):
        for w in self.seg_inner.winfo_children():
            w.destroy()

        if not self.manager or not self.manager.processes:
            tk.Label(self.seg_inner, text="No processes allocated.",
                     bg=BG, fg=TEXT_DIM, font=("Consolas", 10)).pack(pady=20)
            return

        for pid, proc in self.manager.processes.items():
            col = self._get_process_color(pid)
            header = tk.Frame(self.seg_inner, bg=SURFACE,
                              highlightbackground=col, highlightthickness=1)
            header.pack(fill="x", pady=(10, 0), padx=4)
            tk.Label(header, text=f"  Process {pid}  Segment Table",
                     bg=SURFACE, fg=col,
                     font=("Consolas", 10, "bold")).pack(side="left", padx=8, pady=4)

            tree = ttk.Treeview(self.seg_inner,
                                columns=("seg", "base", "size", "limit"),
                                show="headings", height=len(proc.segments))
            tree.heading("seg",   text="Segment")
            tree.heading("base",  text="Base Address")
            tree.heading("size",  text="Size (KB)")
            tree.heading("limit", text="Limit (Base+Size-1)")
            tree.column("seg",   width=100, anchor="center")
            tree.column("base",  width=120, anchor="center")
            tree.column("size",  width=100, anchor="center")
            tree.column("limit", width=160, anchor="center")
            tree.pack(fill="x", padx=4, pady=(0, 4))

            for seg in proc.segments:
                limit = (seg.base + seg.size - 1) if seg.base is not None else "N/A"
                tree.insert("", "end",
                            values=(seg.name, seg.base, seg.size, limit))

        self.seg_inner.update_idletasks()
        self.seg_canvas.configure(scrollregion=self.seg_canvas.bbox("all"))

    # ── Partition Tables ──────────────────────
    def _build_tab_partition(self, parent):
        lbl = tk.Label(parent, text="Allocated and Free Partition Tables",
                       bg=BG, fg=TEXT_DIM, font=("Consolas", 9))
        lbl.pack(pady=(6, 2))

        pane = tk.Frame(parent, bg=BG)
        pane.pack(fill="both", expand=True, padx=8, pady=4)

        # Allocated
        tk.Label(pane, text="ALLOCATED PARTITIONS", bg=BG, fg=ACCENT,
                 font=("Consolas", 9, "bold")).pack(anchor="w")
        self.alloc_tree = ttk.Treeview(pane,
                                       columns=("pid", "seg", "base", "size"),
                                       show="headings", height=8)
        for col, text, w in [("pid","Process",70),("seg","Segment",90),
                               ("base","Base",100),("size","Size",100)]:
            self.alloc_tree.heading(col, text=text)
            self.alloc_tree.column(col, width=w, anchor="center")
        self.alloc_tree.pack(fill="x", pady=(2, 10))

        # Free
        tk.Label(pane, text="FREE PARTITIONS (HOLES)", bg=BG, fg=SUCCESS,
                 font=("Consolas", 9, "bold")).pack(anchor="w")
        self.free_tree = ttk.Treeview(pane,
                                      columns=("start", "size", "end"),
                                      show="headings", height=6)
        for col, text, w in [("start","Start Addr",120),("size","Size",100),("end","End Addr",120)]:
            self.free_tree.heading(col, text=text)
            self.free_tree.column(col, width=w, anchor="center")
        self.free_tree.pack(fill="x")

    def _refresh_partition_tables(self):
        if not self.manager:
            return
        # allocated
        for row in self.alloc_tree.get_children():
            self.alloc_tree.delete(row)
        for pid, segs in self.manager.allocated.items():
            for base, size, name in segs:
                self.alloc_tree.insert("", "end",
                                       values=(pid, name, base, size))
        # free
        for row in self.free_tree.get_children():
            self.free_tree.delete(row)
        for h in self.manager.holes:
            self.free_tree.insert("", "end",
                                  values=(h.start, h.size, h.start + h.size))

        self.alloc_tree.update_idletasks()
        self.free_tree.update_idletasks()

    # ─────── COMMANDS ─────────────────────────
    def _log(self, msg, color=None):
        self.log_box.configure(state="normal")
        tag = f"c{id(color)}"
        self.log_box.tag_configure(tag, foreground=color or TEXT_DIM)
        self.log_box.insert("end", f"▶ {msg}\n", tag)
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _refresh_all(self):
        self._draw_memory()
        self._refresh_seg_tables()
        self._refresh_partition_tables()

    def _cmd_init(self):
        try:
            total = int(self.e_total.get())
        except ValueError:
            messagebox.showerror("Error", "Total size must be an integer.")
            return
        self.manager = MemoryManager(total)
        self.process_color_map.clear()
        self.color_idx = 0
        self._log(f"Memory initialised: {total} KB", SUCCESS)
        self._refresh_all()

    def _cmd_reset_all(self):
        self.manager = None
        self.process_color_map.clear()
        self.color_idx = 0

        self.e_total.delete(0, "end")
        self.e_total.insert(0, "4096")
        self.e_hstart.delete(0, "end")
        self.e_hstart.insert(0, "0")
        self.e_hsize.delete(0, "end")
        self.e_hsize.insert(0, "4096")
        self.e_pid.delete(0, "end")
        self.e_pid.insert(0, "P1")
        self.e_segs.delete(0, "end")
        self.e_segs.insert(0, "Code:50 Data:200 Stack:100")
        self.e_dpid.delete(0, "end")
        self.method_var.set("First-Fit")

        for widget in self.seg_inner.winfo_children():
            widget.destroy()
        for row in self.alloc_tree.get_children():
            self.alloc_tree.delete(row)
        for row in self.free_tree.get_children():
            self.free_tree.delete(row)
        self.canvas.delete("all")

        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

        self._log("Program reset to initial state.", SUCCESS)

    def _cmd_deallocate_all(self):
        if not self.manager:
            messagebox.showerror("Error", "Initialise memory first.")
            return
        ok, msg = self.manager.deallocate_all()
        color = SUCCESS if ok else DANGER
        self._log(msg, color)
        if not ok:
            messagebox.showwarning("Deallocate All", msg)
        self._refresh_all()
        self.e_dpid.delete(0, "end")

    def _cmd_add_hole(self):
        if not self.manager:
            messagebox.showerror("Error", "Initialise memory first.")
            return
        try:
            start = int(self.e_hstart.get())
            size  = int(self.e_hsize.get())
        except ValueError:
            messagebox.showerror("Error", "Hole start and size must be integers.")
            return
        if start + size > self.manager.total:
            messagebox.showerror("Error", "Hole exceeds total memory size.")
            return
        self.manager.add_hole(start, size)
        self._log(f"Hole added: start={start}, size={size}", ACCENT)
        self._refresh_all()

    def _cmd_allocate(self):
        if not self.manager:
            messagebox.showerror("Error", "Initialise memory first.")
            return
        pid = self.e_pid.get().strip()
        segs_raw = self.e_segs.get().strip()
        method = self.method_var.get()

        if not pid:
            messagebox.showerror("Error", "Enter a process ID.")
            return
        if pid in self.manager.processes:
            messagebox.showerror("Error", f"Process {pid} already allocated.")
            return

        proc = Process(pid)
        try:
            for token in segs_raw.split():
                name, size = token.split(":")
                proc.segments.append(Segment(name.strip(), int(size.strip())))
        except Exception:
            messagebox.showerror("Error",
                "Segments format: Name:Size pairs separated by spaces\ne.g.  Code:50 Data:200 Stack:100")
            return

        ok, msg = self.manager.allocate(proc, method)
        color = SUCCESS if ok else DANGER
        self._log(f"[{method}] {msg}", color)
        if not ok:
            messagebox.showwarning("Allocation Failed", msg)
        self._refresh_all()

        # auto-increment PID suggestion
        pid_num = ''.join(filter(str.isdigit, pid))
        pid_alpha = ''.join(filter(str.isalpha, pid))
        if pid_num:
            self.e_pid.delete(0, "end")
            self.e_pid.insert(0, f"{pid_alpha}{int(pid_num)+1}")

    def _cmd_deallocate(self):
        if not self.manager:
            messagebox.showerror("Error", "Initialise memory first.")
            return
        pid = self.e_dpid.get().strip()
        if not pid:
            messagebox.showerror("Error", "Enter a process ID to deallocate.")
            return
        ok, msg = self.manager.deallocate(pid)
        color = SUCCESS if ok else DANGER
        self._log(msg, color)
        if not ok:
            messagebox.showwarning("Deallocation Failed", msg)
        self._refresh_all()


# ─────────────────────────────────────────────
if __name__ == "__main__":
    app = App()
    app.mainloop()
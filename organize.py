import re
import os
import shutil
import json
from pathlib import Path
import datetime
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext
from tkinter import ttk
import threading

# Safe, optional import of PIL for EXIF metadata extraction
try:
    from PIL import Image
    from PIL.ExifTags import TAGS
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

CONFIG_FILE = Path(".organizer_config.json")

def get_exif_date(file_path):
    """Safely extracts date from EXIF data of an image using PIL."""
    if not HAS_PIL:
        return None
    try:
        if file_path.suffix.lower() not in ['.jpg', '.jpeg', '.png', '.tiff', '.tif', '.webp']:
            return None
        
        with Image.open(file_path) as img:
            exif_data = img._getexif()
            if exif_data:
                for tag, value in exif_data.items():
                    decoded = TAGS.get(tag, tag)
                    if decoded == 'DateTimeOriginal':
                        parts = value.split(" ")[0].split(":")
                        if len(parts) == 3:
                            year, month, day = parts
                            if year.isdigit() and month.isdigit() and day.isdigit():
                                return year, month, day
    except Exception:
        pass
    return None

def extract_date_patterns():
    """Generates regex patterns for matching dates in filenames."""
    return [
        re.compile(r"(?P<year>\d{4})[._-]?(?P<month>\d{2})[._-]?(?P<day>\d{2})"),
        re.compile(r"(?P<day>\d{2})[._-]?(?P<month>\d{2})[._-]?(?P<year>\d{4})"),
        re.compile(r"(?P<year>\d{4})[._-]?(?P<month>\d{2})"),
    ]

def get_file_date(file_path):
    """
    Finds the date for a file using EXIF, regex, or filesystem modified timestamp fallback.
    """
    exif_date = get_exif_date(file_path)
    if exif_date:
        return exif_date[0], exif_date[1]

    patterns = extract_date_patterns()
    for pattern in patterns:
        match = pattern.search(file_path.name)
        if match:
            try:
                year = match.group("year")
                month = match.group("month")
                if 1 <= int(month) <= 12 and 1000 <= int(year) <= 9999:
                    return year, month
            except IndexError:
                pass

    try:
        mtime = os.path.getmtime(file_path)
        dt = datetime.datetime.fromtimestamp(mtime)
        return f"{dt.year:04d}", f"{dt.month:02d}"
    except Exception:
        return None, None

def organize_files_backend(source_input, destination_input, mode, is_dry_run, 
                           use_size_partitioning, partition_limit_value, partition_limit_unit,
                           output_callback, progress_callback, finish_callback):
    """
    Robust backend execution.
    Supports standard Date-based sorting AND Strict Cap Sequential Size Partitioning.
    """
    transaction_log = []
    try:
        source_path = Path(source_input)
        destination_path = Path(destination_input)

        if not source_path.exists():
            output_callback(f"❌ Error: Source path '{source_path}' does not exist.")
            finish_callback(False, [])
            return

        if not source_path.is_dir():
            output_callback(f"❌ Error: Source path '{source_path}' is not a directory.")
            finish_callback(False, [])
            return

        if not is_dry_run:
            destination_path.mkdir(parents=True, exist_ok=True)
            output_callback(f"📁 Destination folder ready: {destination_path}\n")
        else:
            output_callback(f"🔍 [DRY RUN ACTIVE] Preparing virtual organization simulation...\n")

        # Collect and sort all files first to ensure stable sequential ordering
        files_to_process = [f for f in source_path.rglob('*') if f.is_file() and not f.name.startswith('.')]
        
        if use_size_partitioning:
            # Sort files chronologically: oldest first using parsed date, then file mtime, then name
            def sort_key(file_path):
                year, month = get_file_date(file_path)
                y_val = int(year) if (year and year.isdigit()) else 0
                m_val = int(month) if (month and month.isdigit()) else 0
                try:
                    mtime = os.path.getmtime(file_path)
                except Exception:
                    mtime = 0
                return (y_val, m_val, mtime, file_path.name)
            
            files_to_process.sort(key=sort_key)
            output_callback("⏳ Files sorted chronologically before partitioning.")
        else:
            # Sort alphabetically by path string
            files_to_process.sort(key=lambda x: str(x))
            
        total_files = len(files_to_process)

        if total_files == 0:
            output_callback("ℹ️ No files found to process.")
            finish_callback(True, [])
            return

        moved_count = 0
        error_count = 0
        unknown_count = 0

        # Initialize Volume Partitioning trackers
        limit_bytes = 0
        if use_size_partitioning:
            factor = 1024 * 1024 if partition_limit_unit == "MB" else 1024 * 1024 * 1024
            limit_bytes = int(partition_limit_value * factor)
            output_callback(f"📦 Size Partitioning active: Limit is {partition_limit_value} {partition_limit_unit} ({limit_bytes:,} bytes) per folder.\n")

        volume_index = 1
        current_volume_bytes = 0
        processed_count = 0

        for entry in files_to_process:
            file_size = entry.stat().st_size

            # Resolve Year/Month subfolder path first
            year, month = get_file_date(entry)
            if year is None or month is None:
                subfolder_path = Path("unknown")
                unknown_count += 1
            else:
                subfolder_path = Path(year) / month

            if use_size_partitioning:
                # Oversize protection: If a single file exceeds the size cap by itself,
                # place it in its own isolated volume folder to prevent stuck operations.
                if file_size > limit_bytes:
                    if current_volume_bytes > 0:
                        volume_index += 1
                    target_folder = destination_path / f"Volume_{volume_index}" / subfolder_path
                    output_callback(f"⚠️ File '{entry.name}' ({file_size:,} bytes) exceeds cap. Placed in Volume_{volume_index}.")
                    volume_index += 1
                    current_volume_bytes = 0
                else:
                    # Strict Cap sequential logic: if adding file exceeds cap, roll over to a new volume
                    if current_volume_bytes + file_size > limit_bytes:
                        volume_index += 1
                        current_volume_bytes = 0
                    
                    target_folder = destination_path / f"Volume_{volume_index}" / subfolder_path
                    current_volume_bytes += file_size
            else:
                # Standard Date Partitioning (Year / Month) directly inside destination
                target_folder = destination_path / subfolder_path

            target_path = target_folder / entry.name

            if target_path.exists() or (is_dry_run and any(t[1] == target_path for t in transaction_log)):
                stem = target_path.stem
                suffix = target_path.suffix
                counter = 1
                while True:
                    candidate = target_folder / f"{stem}_{counter}{suffix}"
                    if not candidate.exists() and not (is_dry_run and any(t[1] == candidate for t in transaction_log)):
                        target_path = candidate
                        break
                    counter += 1

            if is_dry_run:
                relative = target_path.relative_to(destination_path)
                output_callback(f"🔍 [DRY RUN] Would {mode.lower()}: {entry.name} -> {relative}")
                transaction_log.append((str(entry), str(target_path), mode))
                moved_count += 1
            else:
                try:
                    target_folder.mkdir(parents=True, exist_ok=True)
                    temp_path = target_folder / f".{target_path.name}.tmp"
                    
                    shutil.copy2(entry, temp_path)
                    
                    if temp_path.stat().st_size != entry.stat().st_size:
                        raise IOError("Integrity check failed: Copied file size does not match original.")
                    
                    if temp_path.exists():
                        if target_path.exists():
                            target_path.unlink()
                        temp_path.rename(target_path)
                    
                    if mode == "Move":
                        if target_path.exists() and target_path.stat().st_size == entry.stat().st_size:
                            entry.unlink()
                        else:
                            raise IOError("Move verification failed: Destination file missing or corrupt.")
                    
                    relative = target_path.relative_to(destination_path)
                    output_callback(f"✅ {mode}d: {entry.name} -> {relative}")
                    transaction_log.append((str(entry), str(target_path), mode))
                    moved_count += 1
                except Exception as exc:
                    output_callback(f"❌ Failed to {mode.lower()} {entry.name}: {exc}")
                    error_count += 1
            
            processed_count += 1
            progress_callback(processed_count, total_files)

        output_callback(f"\n--- {'Simulation' if is_dry_run else 'Task'} Complete ---")
        output_callback(f"Total processed: {moved_count}")
        output_callback(f"Total errors: {error_count}")
        finish_callback(True, transaction_log)
        
    except Exception as e:
        output_callback(f"❌ Unexpected fatal error: {e}")
        finish_callback(False, [])

class OrganizerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("File Organizer Pro")
        self.root.geometry("800x600")
        self.root.minsize(760, 560)
        
        self.last_transaction_log = []
        self.log_queue = []
        self.log_flush_pending = False
        
        self.setup_theme()
        self.build_ui()
        self.load_settings()
        self.toggle_partition_fields()

    def setup_theme(self):
        """Creates an ultra-premium, dark-mode obsidian and ultraviolet theme."""
        # Deep space design system tokens
        self.bg_color = "#090d16"         # Obsidian black
        self.card_color = "#111827"       # Slate graphite
        self.input_color = "#1f2937"      # Padded slate-800
        self.accent_color = "#8b5cf6"     # Modern Ultraviolet
        self.accent_hover = "#7c3aed"     # Deep glow Violet
        self.text_color = "#f9fafb"       # Bright white-grey
        self.muted_text = "#6b7280"       # Muted cool grey
        self.border_color = "#374151"     # Thin grey lines

        self.root.configure(bg=self.bg_color)
        self.root.option_add("*Font", "SegoeUI 10")
        
        self.style = ttk.Style()
        self.style.theme_use("clam")
        
        # Configure global ttk components
        self.style.configure(".", background=self.bg_color, foreground=self.text_color)
        self.style.configure("TFrame", background=self.bg_color)
        self.style.configure("Card.TFrame", background=self.card_color, borderwidth=1, relief="solid")
        
        self.style.configure("TLabel", background=self.bg_color, foreground=self.text_color)
        self.style.configure("Header.TLabel", font=("Segoe UI", 12, "bold"), foreground=self.text_color)
        self.style.configure("CardHeader.TLabel", font=("Segoe UI", 10, "bold"), background=self.card_color, foreground=self.accent_color)
        
        # Combobox style matching
        self.style.configure("TCombobox", fieldbackground=self.input_color, background=self.card_color, foreground=self.text_color, arrowcolor=self.text_color)

        # Progressbar
        self.style.configure("TProgressbar", thickness=8, troughcolor=self.card_color, background=self.accent_color)

    def create_premium_button(self, parent, text, bg, hover_bg, fg, command, font=("Segoe UI", 10, "bold")):
        """Creates a modern borderless flat button with active micro-animations."""
        btn = tk.Button(parent, text=text, command=command, font=font, bg=bg, fg=fg,
                        activebackground=hover_bg, activeforeground=fg, bd=0, relief="flat",
                        padx=15, pady=8, cursor="hand2")
        
        # Micro-animations bindings
        def on_enter(e):
            btn.config(bg=hover_bg)
        def on_leave(e):
            btn.config(bg=bg)
            
        btn.bind("<Enter>", on_enter)
        btn.bind("<Leave>", on_leave)
        return btn

    def build_ui(self):
        """Constructs a responsive, beautifully-spaced minimalistic UI layout with sticky header/footer scroll views."""
        # Top Header Banner (Sticky)
        header_frame = ttk.Frame(self.root, padding=(25, 12, 25, 4))
        header_frame.pack(fill=tk.X, side=tk.TOP)
        
        title_label = ttk.Label(header_frame, text="⚡ ORGANIZER PRO", font=("Segoe UI", 15, "bold"), foreground=self.accent_color)
        title_label.pack(side=tk.LEFT)
        
        pilot_status = "EXIF ENG ACTIVE" if HAS_PIL else "EXIF ENG INACTIVE"
        pilot_color = self.accent_color if HAS_PIL else self.muted_text
        self.status_indicator = ttk.Label(header_frame, text=pilot_status, font=("Segoe UI", 8, "bold"), foreground=pilot_color)
        self.status_indicator.pack(side=tk.RIGHT, pady=2)

        # Bottom Muted Status Label bar (Sticky)
        status_bar = ttk.Frame(self.root, padding=(25, 4, 25, 12))
        status_bar.pack(fill=tk.X, side=tk.BOTTOM)
        self.status_label = ttk.Label(status_bar, text="System Ready", font=("Segoe UI", 9, "italic"), foreground=self.muted_text)
        self.status_label.pack(side=tk.LEFT)

        # Central Scroll Container Frame
        scroll_container = tk.Frame(self.root, bg=self.bg_color)
        scroll_container.pack(fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(scroll_container, bg=self.bg_color, bd=0, highlightthickness=0)
        self.scrollbar = tk.Scrollbar(scroll_container, orient="vertical", command=self.canvas.yview, bg=self.bg_color, bd=0)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        
        self.scrollable_frame = tk.Frame(self.canvas, bg=self.bg_color)
        
        # Automatically update scrollable region bounds when inner widgets resize
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )
        
        # Place inner frame inside the Canvas window
        self.canvas_frame_id = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        
        # Ensure the inner frame stretches horizontally to fill the Canvas window width
        self.canvas.bind(
            "<Configure>",
            lambda e: self.canvas.itemconfig(self.canvas_frame_id, width=e.width)
        )
        
        self.scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Mousewheel scroll binding
        def _on_mousewheel(event):
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        self.root.bind_all("<MouseWheel>", _on_mousewheel)

        # Main Workspace content packed inside scrollable_frame
        main_frame = tk.Frame(self.scrollable_frame, bg=self.bg_color, padx=25, pady=4)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # CARD 1: Configuration Paths
        dir_card = tk.Frame(main_frame, bg=self.card_color, bd=1, highlightbackground=self.border_color, highlightthickness=1)
        dir_card.pack(fill=tk.X, pady=4, ipady=4)

        # Sub-padding wrapper inside the card
        dir_pad = tk.Frame(dir_card, bg=self.card_color)
        dir_pad.pack(fill=tk.X, padx=15, pady=6)

        tk.Label(dir_pad, text="DIR CONFIGURATION", font=("Segoe UI", 9, "bold"), bg=self.card_color, fg=self.accent_color).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 12))

        # Source Row
        tk.Label(dir_pad, text="Source Folder", font=("Segoe UI", 9), bg=self.card_color, fg=self.muted_text).grid(row=1, column=0, sticky="w", pady=6)
        
        src_entry_frame = tk.Frame(dir_pad, bg=self.input_color, bd=0)
        src_entry_frame.grid(row=1, column=1, sticky="ew", padx=15, pady=6)
        self.source_entry = tk.Entry(src_entry_frame, bg=self.input_color, fg=self.text_color, insertbackground=self.text_color,
                                     bd=0, relief="flat", font=("Segoe UI", 10), width=50)
        self.source_entry.pack(fill=tk.X, padx=8, pady=6)
        
        self.create_premium_button(dir_pad, "Browse", self.border_color, "#4b5563", self.text_color, self.browse_source, font=("Segoe UI", 9, "bold")).grid(row=1, column=2, pady=6)

        # Destination Row
        tk.Label(dir_pad, text="Destination", font=("Segoe UI", 9), bg=self.card_color, fg=self.muted_text).grid(row=2, column=0, sticky="w", pady=6)
        
        dst_entry_frame = tk.Frame(dir_pad, bg=self.input_color, bd=0)
        dst_entry_frame.grid(row=2, column=1, sticky="ew", padx=15, pady=6)
        self.dest_entry = tk.Entry(dst_entry_frame, bg=self.input_color, fg=self.text_color, insertbackground=self.text_color,
                                   bd=0, relief="flat", font=("Segoe UI", 10), width=50)
        self.dest_entry.pack(fill=tk.X, padx=8, pady=6)
        
        self.create_premium_button(dir_pad, "Browse", self.border_color, "#4b5563", self.text_color, self.browse_destination, font=("Segoe UI", 9, "bold")).grid(row=2, column=2, pady=6)

        dir_pad.columnconfigure(1, weight=1)

        # CARD 2: Control & Safety Panel
        controls_card = tk.Frame(main_frame, bg=self.card_color, bd=1, highlightbackground=self.border_color, highlightthickness=1)
        controls_card.pack(fill=tk.X, pady=4)

        controls_pad = tk.Frame(controls_card, bg=self.card_color, padx=15, pady=8)
        controls_pad.pack(fill=tk.X)

        tk.Label(controls_pad, text="ADJUSTMENTS & MODES", font=("Segoe UI", 9, "bold"), bg=self.card_color, fg=self.accent_color).pack(anchor="w", pady=(0, 6))

        # Flex 1: Modes
        control_flex = tk.Frame(controls_pad, bg=self.card_color)
        control_flex.pack(fill=tk.X, pady=2)

        tk.Label(control_flex, text="Action Mode", font=("Segoe UI", 9, "bold"), bg=self.card_color, fg=self.text_color).pack(side=tk.LEFT, padx=(0, 15))
        self.mode_var = tk.StringVar(value="Move")
        
        move_rb = tk.Radiobutton(control_flex, text="Move Files", variable=self.mode_var, value="Move", font=("Segoe UI", 9),
                                 bg=self.card_color, fg=self.text_color, selectcolor=self.bg_color, activebackground=self.card_color, activeforeground=self.text_color)
        move_rb.pack(side=tk.LEFT, padx=10)
        
        copy_rb = tk.Radiobutton(control_flex, text="Copy Files", variable=self.mode_var, value="Copy", font=("Segoe UI", 9),
                                 bg=self.card_color, fg=self.text_color, selectcolor=self.bg_color, activebackground=self.card_color, activeforeground=self.text_color)
        copy_rb.pack(side=tk.LEFT, padx=10)

        # Checkbox Dry Run (Simulation)
        self.dry_run_var = tk.BooleanVar(value=True)
        self.dry_run_cb = tk.Checkbutton(control_flex, text="Simulation (Dry Run)", variable=self.dry_run_var, font=("Segoe UI", 9, "bold"),
                                         bg=self.card_color, fg=self.accent_color, selectcolor=self.bg_color, activebackground=self.card_color, activeforeground=self.accent_color)
        self.dry_run_cb.pack(side=tk.RIGHT, padx=5)

        # Flex 2: Volume Partitioning
        partition_flex = tk.Frame(controls_pad, bg=self.card_color)
        partition_flex.pack(fill=tk.X, pady=(12, 4))
        
        self.partition_var = tk.BooleanVar(value=False)
        self.partition_cb = tk.Checkbutton(partition_flex, text="Size-Based Partitioning", variable=self.partition_var, font=("Segoe UI", 9, "bold"),
                                           command=self.toggle_partition_fields,
                                           bg=self.card_color, fg=self.text_color, selectcolor=self.bg_color, activebackground=self.card_color, activeforeground=self.text_color)
        self.partition_cb.pack(side=tk.LEFT, padx=(0, 20))
        
        self.lbl_limit = tk.Label(partition_flex, text="Max Folder Size:", font=("Segoe UI", 9), bg=self.card_color, fg=self.text_color)
        self.lbl_limit.pack(side=tk.LEFT, padx=5)
        
        # Padded Entry wrapper for limit
        limit_entry_frame = tk.Frame(partition_flex, bg=self.input_color, bd=0)
        limit_entry_frame.pack(side=tk.LEFT, padx=5)
        self.limit_entry = tk.Entry(limit_entry_frame, bg=self.input_color, fg=self.text_color, insertbackground=self.text_color,
                                    bd=0, relief="flat", font=("Segoe UI", 9), width=5, justify="center")
        self.limit_entry.insert(0, "5")
        self.limit_entry.pack(padx=6, pady=4)
        
        self.unit_var = tk.StringVar(value="GB")
        self.unit_dropdown = ttk.Combobox(partition_flex, textvariable=self.unit_var, values=["MB", "GB"], width=4, state="readonly")
        self.unit_dropdown.pack(side=tk.LEFT, padx=5)

        # ROW 3: Actions Layout Frame
        actions_frame = ttk.Frame(main_frame, padding=(0, 4, 0, 4))
        actions_frame.pack(fill=tk.X)

        self.btn_run = self.create_premium_button(
            actions_frame, "Execute Sorting Process", self.accent_color, self.accent_hover, "#ffffff", 
            self.start_organization, font=("Segoe UI", 10, "bold")
        )
        self.btn_run.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))

        self.btn_undo = self.create_premium_button(
            actions_frame, "Revert Last Operation (Undo)", "#ef4444", "#dc2626", "#ffffff", 
            self.trigger_undo, font=("Segoe UI", 10, "bold")
        )
        self.btn_undo.pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=(6, 0))
        self.btn_undo.config(state="disabled", bg="#1f2937", fg=self.muted_text, cursor="arrow")  # Disabled styling initially

        # ROW 4: Progress Indicator
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(main_frame, variable=self.progress_var, maximum=100, style="TProgressbar")
        self.progress_bar.pack(fill=tk.X, pady=(6, 2))

        # CARD 3: Scrolled Console Output Logs
        console_card = tk.Frame(main_frame, bg=self.card_color, bd=1, highlightbackground=self.border_color, highlightthickness=1)
        console_card.pack(fill=tk.BOTH, expand=True, pady=4)

        console_pad = tk.Frame(console_card, bg=self.card_color, padx=15, pady=12)
        console_pad.pack(fill=tk.BOTH, expand=True)

        tk.Label(console_pad, text="PROCESS TRANSACTION LOGS", font=("Segoe UI", 9, "bold"), bg=self.card_color, fg=self.accent_color).pack(anchor="w", pady=(0, 8))
        
        self.output_text = scrolledtext.ScrolledText(console_pad, bg="#05070c", fg="#a78bfa", 
                                                     insertbackground="#a78bfa", font=("Consolas", 9), bd=0, height=8)
        self.output_text.pack(fill=tk.BOTH, expand=True)

    def toggle_partition_fields(self):
        """Enables/Disables size partitioning configuration fields based on toggle state."""
        if self.partition_var.get():
            self.limit_entry.config(state="normal", bg=self.input_color)
            self.lbl_limit.config(fg=self.text_color)
        else:
            self.limit_entry.config(state="disabled", bg=self.card_color)
            self.lbl_limit.config(fg=self.muted_text)

    def browse_source(self):
        path = filedialog.askdirectory(title="Select Source Directory")
        if path:
            self.source_entry.delete(0, tk.END)
            self.source_entry.insert(0, path)
            self.save_settings()

    def browse_destination(self):
        path = filedialog.askdirectory(title="Select Destination Directory")
        if path:
            self.dest_entry.delete(0, tk.END)
            self.dest_entry.insert(0, path)
            self.save_settings()

    def load_settings(self):
        """Loads persistent user path configuration from disk."""
        if CONFIG_FILE.exists():
            try:
                with open(CONFIG_FILE, "r") as f:
                    data = json.load(f)
                    self.source_entry.insert(0, data.get("source", ""))
                    self.dest_entry.insert(0, data.get("destination", ""))
            except Exception:
                pass

    def save_settings(self):
        """Saves current user paths to keep settings persistent."""
        try:
            with open(CONFIG_FILE, "w") as f:
                json.dump({
                    "source": self.source_entry.get().strip(),
                    "destination": self.dest_entry.get().strip()
                }, f)
        except Exception:
            pass

    def log(self, message):
        """Thread-safe UI logging with queue buffering to prevent graphics bottlenecks."""
        self.log_queue.append(message)
        if not self.log_flush_pending:
            self.log_flush_pending = True
            # Flush queue to text area asynchronously on main thread after 100ms
            self.root.after(100, self.flush_logs)

    def flush_logs(self):
        """Flushes the buffered logs to the screen in a single transaction."""
        if self.log_queue:
            chunk = "\n".join(self.log_queue) + "\n"
            self.output_text.insert(tk.END, chunk)
            self.output_text.see(tk.END)
            self.log_queue = []
        self.log_flush_pending = False

    def update_progress(self, current, total):
        """Thread-safe UI progress update without redrawing thrash."""
        def gui_update():
            percent = (current / total) * 100
            self.progress_var.set(percent)
            self.status_label.config(text=f"Progress: {current}/{total} files ({int(percent)}%)", foreground=self.accent_color)
        self.root.after(0, gui_update)

    def start_organization(self):
        source = self.source_entry.get().strip()
        destination = self.dest_entry.get().strip()
        mode = self.mode_var.get()
        is_dry_run = self.dry_run_var.get()
        
        use_size_partitioning = self.partition_var.get()
        partition_limit_value = 5.0
        partition_limit_unit = self.unit_var.get()

        if use_size_partitioning:
            try:
                val_str = self.limit_entry.get().strip()
                partition_limit_value = float(val_str)
                if partition_limit_value <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Validation Error", "Please enter a valid positive number for the maximum folder size limit.")
                return

        if not source or not destination:
            messagebox.showerror("Validation Error", "Please specify both source and destination paths before running.")
            return

        self.output_text.delete(1.0, tk.END)
        
        # Disabled UI state when executing
        self.btn_run.config(state="disabled", bg=self.border_color, cursor="arrow")
        self.btn_undo.config(state="disabled", bg=self.border_color, fg=self.muted_text, cursor="arrow")
        
        self.progress_var.set(0)
        self.status_label.config(text="Processing transactions...", foreground=self.accent_color)
        
        self.save_settings()

        # Run backend on background worker thread
        thread = threading.Thread(
            target=organize_files_backend,
            args=(
                source, destination, mode, is_dry_run, 
                use_size_partitioning, partition_limit_value, partition_limit_unit,
                self.log, self.update_progress, self.on_task_finished
            )
        )
        thread.start()

    def on_task_finished(self, success, transaction_log):
        """Callback executed thread-safely on GUI thread when worker completes."""
        def gui_finalize():
            self.btn_run.config(state="normal", bg=self.accent_color, cursor="hand2")
            
            if success:
                self.status_label.config(text="Transaction Complete", foreground=self.accent_color)
                if transaction_log:
                    self.last_transaction_log = transaction_log
                    is_dry_run = self.dry_run_var.get()
                    if not is_dry_run:
                        self.btn_undo.config(state="normal", bg="#ef4444", fg="#ffffff", cursor="hand2")
                        self.log("\n💡 Last operation can be completely undone by clicking the 'Revert Last Operation' button.")
                    else:
                        self.log("\n💡 Simulation dry run successfully ended. No files were modified.")
            else:
                self.status_label.config(text="Transaction Failed", foreground="#ef4444")
                self.progress_var.set(0)
        self.root.after(0, gui_finalize)

    def trigger_undo(self):
        """Safely rolls back the last operation transaction."""
        if not self.last_transaction_log:
            return
        
        confirm = messagebox.askyesno(
            "Confirm Undo Operation", 
            f"Are you sure you want to revert the last operation involving {len(self.last_transaction_log)} files?"
        )
        
        if not confirm:
            return

        self.btn_run.config(state="disabled", bg=self.border_color, cursor="arrow")
        self.btn_undo.config(state="disabled", bg=self.border_color, fg=self.muted_text, cursor="arrow")
        
        self.status_label.config(text="Undoing changes...", foreground="#ef4444")
        self.progress_var.set(0)
        self.output_text.delete(1.0, tk.END)
        self.log("↩️ Reverting changes...")

        def undo_worker():
            total = len(self.last_transaction_log)
            undone_count = 0
            err_count = 0
            
            for src, dest, mode in reversed(self.last_transaction_log):
                original_path = Path(src)
                current_path = Path(dest)
                
                try:
                    if mode == "Move":
                        if current_path.exists():
                            original_path.parent.mkdir(parents=True, exist_ok=True)
                            shutil.move(str(current_path), str(original_path))
                            self.log(f"✅ Reverted: {current_path.name} -> {original_path}")
                            undone_count += 1
                        else:
                            self.log(f"⚠️ Warning: Target file {current_path.name} missing, cannot revert.")
                            err_count += 1
                    elif mode == "Copy":
                        if current_path.exists():
                            current_path.unlink()
                            self.log(f"✅ Deleted copied file: {current_path.name}")
                            undone_count += 1
                        else:
                            self.log(f"⚠️ Warning: Copied file {current_path.name} already missing.")
                            err_count += 1
                except Exception as ex:
                    self.log(f"❌ Error reversing action: {ex}")
                    err_count += 1
                
                undone_count_total = undone_count + err_count
                percent = (undone_count_total / total) * 100
                self.root.after(0, lambda p=percent: self.progress_var.set(p))
            
            def finalize_undo():
                self.log(f"\n--- Undo Operation Complete ---")
                self.log(f"Reverted files: {undone_count}")
                self.log(f"Failed to revert: {err_count}")
                self.last_transaction_log = []
                
                self.btn_run.config(state="normal", bg=self.accent_color, cursor="hand2")
                self.status_label.config(text="Revert Completed", foreground=self.accent_color)
            
            self.root.after(0, finalize_undo)

        threading.Thread(target=undo_worker).start()

if __name__ == "__main__":
    root = tk.Tk()
    app = OrganizerGUI(root)
    root.mainloop()

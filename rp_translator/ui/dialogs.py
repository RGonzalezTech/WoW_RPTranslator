"""Dialog classes and functions for RP Translator."""

import threading
import tkinter as tk
import webbrowser
from tkinter import ttk, messagebox

from rp_translator.ui.theme import PALETTE, _style_text
from rp_translator.data import (
    get_character, add_character, update_character,
    get_voice_examples, add_voice_example, clear_voice_examples,
    README_URL,
)
from rp_translator.llm import generate_voice_examples


class CharacterDialog(tk.Toplevel):
    """Dialog for creating or editing a character."""

    def __init__(self, parent, conn, character_id=None):
        super().__init__(parent)
        self.conn = conn
        self.character_id = character_id
        self.result = None  # set to character dict on save, None on cancel

        self.title("Edit Character" if character_id else "New Character")
        self.resizable(True, True)
        self.minsize(400, 350)
        self.transient(parent)
        self.grab_set()

        self._build_ui()

        if character_id:
            self._load_character(character_id)

        # Center on parent
        self.update_idletasks()
        pw, ph = parent.winfo_width(), parent.winfo_height()
        px, py = parent.winfo_rootx(), parent.winfo_rooty()
        w, h = self.winfo_width(), self.winfo_height()
        self.geometry(f"+{px + (pw - w) // 2}+{py + (ph - h) // 2}")

    def _build_ui(self):
        frame = ttk.Frame(self, padding=10)
        frame.pack(fill="both", expand=True)

        row = 0

        # Name
        ttk.Label(frame, text="Name:").grid(row=row, column=0, sticky="w", pady=2)
        self.name_var = tk.StringVar()
        ttk.Entry(frame, textvariable=self.name_var, width=30).grid(
            row=row, column=1, sticky="ew", pady=2
        )
        row += 1

        # Race
        ttk.Label(frame, text="Race:").grid(row=row, column=0, sticky="w", pady=2)
        self.race_var = tk.StringVar()
        ttk.Entry(frame, textvariable=self.race_var, width=30).grid(
            row=row, column=1, sticky="ew", pady=2
        )
        row += 1

        # Class
        ttk.Label(frame, text="Class:").grid(row=row, column=0, sticky="w", pady=2)
        self.class_var = tk.StringVar()
        ttk.Entry(frame, textvariable=self.class_var, width=30).grid(
            row=row, column=1, sticky="ew", pady=2
        )
        row += 1

        # Backstory
        ttk.Label(frame, text="Backstory:").grid(
            row=row, column=0, sticky="nw", pady=2
        )
        self.backstory_text = tk.Text(frame, width=30, height=3, wrap="word")
        _style_text(self.backstory_text)
        self.backstory_text.grid(row=row, column=1, sticky="nsew", pady=2)
        frame.rowconfigure(row, weight=1)
        row += 1

        # Notes
        ttk.Label(frame, text="Notes:").grid(row=row, column=0, sticky="nw", pady=2)
        self.notes_text = tk.Text(frame, width=30, height=3, wrap="word")
        _style_text(self.notes_text)
        self.notes_text.grid(row=row, column=1, sticky="nsew", pady=2)
        frame.rowconfigure(row, weight=1)
        row += 1

        # Voice Examples — table header
        ttk.Label(frame, text="Voice Examples:").grid(
            row=row, column=0, sticky="nw", pady=2
        )
        # Container for the example rows
        examples_container = ttk.Frame(frame)
        examples_container.grid(row=row, column=1, sticky="ew", pady=2)
        row += 1

        # Header row: "Before" / "After"
        header_frame = ttk.Frame(examples_container)
        header_frame.pack(fill="x")
        ttk.Label(header_frame, text="Before", width=14, anchor="center").pack(
            side="left", padx=(0, 2)
        )
        ttk.Label(header_frame, text="After", width=14, anchor="center").pack(
            side="left", padx=(2, 0)
        )

        # Scrollable frame for example rows
        self._example_rows = []
        self._examples_frame = ttk.Frame(examples_container)
        self._examples_frame.pack(fill="x", pady=(2, 0))

        # Buttons row
        btn_row_frame = ttk.Frame(frame)
        btn_row_frame.grid(row=row, column=1, sticky="e", pady=(0, 8))
        row += 1

        ttk.Button(
            btn_row_frame, text="+", width=3, command=self._add_example_row
        ).pack(side="left", padx=2)

        self.gen_btn = ttk.Button(
            btn_row_frame,
            text="Generate Examples",
            command=self._generate_examples,
        )
        self.gen_btn.pack(side="left", padx=2)

        # Separator
        ttk.Separator(frame, orient="horizontal").grid(
            row=row, column=0, columnspan=2, sticky="ew", pady=4
        )
        row += 1

        # Save / Cancel
        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=row, column=0, columnspan=2, sticky="e", pady=2)
        ttk.Button(btn_frame, text="Cancel", command=self.destroy).pack(
            side="left", padx=4
        )
        ttk.Button(btn_frame, text="Save", command=self._save).pack(side="left")

        frame.columnconfigure(1, weight=1)

    def _add_example_row(self, before="", after=""):
        """Add one before/after row to the examples table."""
        row_frame = ttk.Frame(self._examples_frame)
        row_frame.pack(fill="x", pady=1)

        before_var = tk.StringVar(value=before)
        after_var = tk.StringVar(value=after)

        before_entry = ttk.Entry(row_frame, textvariable=before_var, width=15)
        before_entry.pack(side="left", padx=(0, 2))

        ttk.Label(row_frame, text="→").pack(side="left", padx=2)

        after_entry = ttk.Entry(row_frame, textvariable=after_var, width=15)
        after_entry.pack(side="left", padx=(2, 2))

        del_btn = ttk.Button(
            row_frame, text="×", width=2,
            command=lambda: self._remove_example_row(row_frame),
        )
        del_btn.pack(side="left", padx=2)

        self._example_rows.append({
            "frame": row_frame,
            "before": before_var,
            "after": after_var,
        })

    def _remove_example_row(self, row_frame):
        """Remove a row from the examples table."""
        self._example_rows = [
            r for r in self._example_rows if r["frame"] is not row_frame
        ]
        row_frame.destroy()

    def _load_character(self, character_id):
        char = get_character(self.conn, character_id)
        if not char:
            return
        self.name_var.set(char["name"])
        self.race_var.set(char["race"])
        self.class_var.set(char["class"])
        self._set_text(self.backstory_text, char["backstory"])
        self._set_text(self.notes_text, char["notes"])
        # Load voice examples from the new table
        examples = get_voice_examples(self.conn, character_id)
        for ex in examples:
            self._add_example_row(ex["before"], ex["after"])

    def _set_text(self, widget, value):
        widget.delete("1.0", "end")
        if value:
            widget.insert("1.0", value)

    def _get_text(self, widget):
        return widget.get("1.0", "end-1c").strip()

    def _get_voice_examples_from_ui(self):
        """Collect voice examples from the UI rows."""
        return [
            {"before": r["before"].get().strip(), "after": r["after"].get().strip()}
            for r in self._example_rows
            if r["before"].get().strip() or r["after"].get().strip()
        ]

    def _save(self):
        # Collect character fields
        name = self.name_var.get().strip()
        race = self.race_var.get().strip()
        class_ = self.class_var.get().strip()
        backstory = self._get_text(self.backstory_text)
        notes = self._get_text(self.notes_text)

        if not name or not race or not class_:
            messagebox.showwarning(
                "Missing Fields", "Name, Race, and Class are required."
            )
            return

        if self.character_id:
            update_character(self.conn, self.character_id,
                             name=name, race=race, class_=class_,
                             backstory=backstory, notes=notes)
            char_id = self.character_id
        else:
            char_id = add_character(self.conn, name, race, class_,
                                    backstory, notes)

        # Save voice examples
        clear_voice_examples(self.conn, char_id)
        for ex in self._get_voice_examples_from_ui():
            add_voice_example(self.conn, char_id, ex["before"], ex["after"])

        self.result = {"id": char_id, "name": name}
        self.destroy()

    def _generate_examples(self):
        name = self.name_var.get().strip()
        race = self.race_var.get().strip()
        class_ = self.class_var.get().strip()
        if not name or not race or not class_:
            messagebox.showwarning(
                "Missing Fields",
                "Fill in Name, Race, and Class before generating examples.",
            )
            return

        data = {
            "name": name,
            "race": race,
            "class": class_,
            "backstory": self._get_text(self.backstory_text),
            "notes": self._get_text(self.notes_text),
        }

        self.gen_btn.config(text="Generating...", state="disabled")

        def run():
            result = generate_voice_examples(data)
            self.after(0, lambda: self._on_examples_generated(result))

        threading.Thread(target=run, daemon=True).start()

    def _on_examples_generated(self, examples):
        self.gen_btn.config(text="Generate Examples", state="normal")
        # Clear existing rows, fill with generated examples
        for r in list(self._example_rows):
            self._remove_example_row(r["frame"])
        for ex in examples:
            before = ex.get("before", "")
            after = ex.get("after", "")
            self._add_example_row(before, after)


def _show_api_key_error_dialog(message):
    """Show an error dialog with a clickable link to the README."""
    dialog = tk.Toplevel()
    dialog.title("RP Translator — API Key Missing")
    dialog.resizable(False, False)
    dialog.configure(bg=PALETTE["bg"])

    # Force the dialog to stay on top
    dialog.attributes("-topmost", True)
    dialog.grab_set()

    frame = ttk.Frame(dialog, padding=16)
    frame.pack()

    # Split message into lines before the URL
    lines = message.strip().split("\n")
    text_lines = []
    url_line = None
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("See instructions:"):
            url_line = stripped
        elif stripped.startswith("http"):
            url_line = stripped
        else:
            text_lines.append(stripped)
    text_before = "\n".join(text_lines)

    # Main error text
    if text_before:
        label = ttk.Label(
            frame, text=text_before, wraplength=380,
            foreground=PALETTE["error"], background=PALETTE["bg"],
            font=("Segoe UI", 10),
        )
        label.pack(pady=(0, 8))

    # Clickable link label
    def _open_url(event=None):
        webbrowser.open(README_URL)

    if url_line:
        link = url_line.replace(README_URL, "").strip().rstrip(":")
        link_label = ttk.Label(
            frame,
            text=f"{link}: {README_URL}",
            foreground="#6ba4ff",
            background=PALETTE["bg"],
            cursor="hand2",
            font=("Segoe UI", 10, "underline"),
        )
        link_label.pack(pady=(0, 12))
        link_label.bind("<Button-1>", _open_url)
    else:
        # Fallback: show the URL directly
        link_label = ttk.Label(
            frame,
            text=README_URL,
            foreground="#6ba4ff",
            background=PALETTE["bg"],
            cursor="hand2",
            font=("Segoe UI", 10, "underline"),
        )
        link_label.pack(pady=(0, 12))
        link_label.bind("<Button-1>", _open_url)

    # Instructions
    instr = ttk.Label(
        frame,
        text="Set the variable, then restart the app.",
        foreground=PALETTE["dim"], background=PALETTE["bg"],
        font=("Segoe UI", 9),
    )
    instr.pack(pady=(0, 12))

    # OK button
    ttk.Button(frame, text="OK", command=dialog.destroy).pack()

    # Center on screen
    dialog.update_idletasks()
    w = dialog.winfo_width()
    h = dialog.winfo_height()
    sw = dialog.winfo_screenwidth()
    sh = dialog.winfo_screenheight()
    x = (sw - w) // 2
    y = (sh - h) // 2
    dialog.geometry(f"+{x}+{y}")

    dialog.wait_window()

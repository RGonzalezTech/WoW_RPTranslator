"""RP Translator — rewrite messages in your WoW character's voice."""

import sqlite3
import sys
from datetime import datetime

from database import (
    _seed_schema_versions, _discover_migrations, _run_pending_migrations,
    _create_migration_template, init_db, _db_path,
    add_character, get_character, list_characters, update_character,
    delete_character,
)

from voice_examples import (
    get_voice_examples, add_voice_example, update_voice_example,
    delete_voice_example, clear_voice_examples,
)

from translation_history import (
    save_translation, get_translation_history, delete_translation,
)

from quick_phrases import (
    add_quick_phrase, get_quick_phrases, update_quick_phrase,
    delete_quick_phrase, get_quick_phrase_count,
)

from settings_api import (
    load_settings, save_settings, check_api_key, README_URL,
)

from llm import (
    SYSTEM_PROMPT_TEMPLATE, EMOTE_MODE_INSTRUCTION,
    detect_emote_prefix, inject_emote_instruction,
    build_system_prompt, call_llm,
    VOICE_EXAMPLES_PROMPT, generate_voice_examples,
)

from theme import PALETTE, apply_theme, _style_text

from dialogs import CharacterDialog, _show_api_key_error_dialog

# ── GUI ───────────────────────────────────────────────────────────────────────

import threading
import tkinter as tk
from tkinter import ttk, messagebox

class MainWindow(tk.Tk):
    """Main application window."""

    def __init__(self, conn):
        super().__init__()
        self.conn = conn
        self.selected_character_id = None
        self.settings = load_settings()

        apply_theme()
        self.configure(bg=PALETTE["bg"])
        self.title("RP Translator")
        self.geometry("520x520")
        self.minsize(440, 380)

        # Apply always-on-top from settings
        self.attributes("-topmost", self.settings.get("always_on_top", False))

        self._hotkey_listener = None

        self._build_menu()
        self._build_ui()
        self._refresh_character_list()

        # Bind Ctrl+Enter to translate
        self.bind_all("<Control-Return>", lambda e: self._translate())

        # Protocol for close — clean shutdown
        self.protocol("WM_DELETE_WINDOW", self._quit)

        # Start global hotkey listener
        self._start_hotkey_listener()

    # ── Menu ──────────────────────────────────────────────────────────────

    def _build_menu(self):
        menubar = tk.Menu(self)
        self.config(menu=menubar)

        settings_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Settings", menu=settings_menu)

        self.always_on_top_var = tk.BooleanVar(
            value=self.settings.get("always_on_top", False)
        )
        settings_menu.add_checkbutton(
            label="Always on Top",
            variable=self.always_on_top_var,
            command=self._toggle_always_on_top,
        )

        settings_menu.add_command(
            label="Configure Hotkey...",
            command=self._configure_hotkey,
        )

        settings_menu.add_separator()
        settings_menu.add_command(label="Exit", command=self._quit)

    def _toggle_always_on_top(self):
        on = self.always_on_top_var.get()
        self.attributes("-topmost", on)
        self.settings["always_on_top"] = on
        save_settings(self.settings)

    def _configure_hotkey(self):
        dialog = tk.Toplevel(self)
        dialog.title("Configure Hotkey")
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()

        frame = ttk.Frame(dialog, padding=10)
        frame.pack()

        ttk.Label(
            frame, text="Press the key combination you want to use:"
        ).pack(pady=4)

        key_var = tk.StringVar(value=self.settings.get("hotkey", ""))
        ttk.Label(frame, textvariable=key_var, font=("TkDefaultFont", 12, "bold")).pack(
            pady=4
        )

        def on_key(event):
            parts = []
            if event.state & 0x4:
                parts.append("<ctrl>")
            if event.state & 0x1:
                parts.append("<shift>")
            if event.state & 0x20000:
                parts.append("<alt>")
            key = event.keysym.lower()
            if key not in ("control_l", "control_r", "shift_l", "shift_r",
                           "alt_l", "alt_r"):
                parts.append(f"<{key}>")
            if len(parts) > 1:  # at least one modifier + a key
                key_var.set("+".join(parts))

        dialog.bind("<KeyPress>", on_key)
        dialog.focus_set()

        btn_frame = ttk.Frame(frame)
        btn_frame.pack(pady=8)

        def save_key():
            new_hotkey = key_var.get()
            if new_hotkey and "+" in new_hotkey:
                self.settings["hotkey"] = new_hotkey
                save_settings(self.settings)
                self._stop_hotkey_listener()
                self._start_hotkey_listener()
            dialog.destroy()

        ttk.Button(btn_frame, text="Save", command=save_key).pack(
            side="left", padx=4
        )
        ttk.Button(btn_frame, text="Cancel", command=dialog.destroy).pack(
            side="left", padx=4
        )

        dialog.update_idletasks()
        w, h = dialog.winfo_width(), dialog.winfo_height()
        px, py = self.winfo_rootx(), self.winfo_rooty()
        pw, ph = self.winfo_width(), self.winfo_height()
        dialog.geometry(f"+{px + (pw - w) // 2}+{py + (ph - h) // 2}")

    def _quit(self):
        self._stop_hotkey_listener()
        self.destroy()

    # ── Hotkey ────────────────────────────────────────────────────────────

    def _start_hotkey_listener(self):
        """Start the global hotkey listener in a daemon thread.
        Updates the status bar label on success/failure."""
        hotkey_str = self.settings.get("hotkey", "<ctrl>+<shift>+t")

        try:
            from pynput.keyboard import GlobalHotKeys
        except ImportError:
            self._set_hotkey_status(f"Hotkey: pynput not installed", error=True)
            return

        def on_activate():
            self.deiconify()
            self.lift()
            self.focus_force()

        try:
            self._hotkey_listener = GlobalHotKeys({hotkey_str: on_activate})
            self._hotkey_listener.daemon = True
            self._hotkey_listener.start()
            self._set_hotkey_status(f"Hotkey: {hotkey_str}")
        except Exception:
            self._set_hotkey_status(
                f"Hotkey: failed to register {hotkey_str}", error=True
            )

    def _set_hotkey_status(self, text, error=False):
        """Update the status bar hotkey label."""
        if hasattr(self, "hotkey_status"):
            self.hotkey_status.config(text=text)
            if error:
                self.hotkey_status.config(foreground=PALETTE["error"])
            else:
                self.hotkey_status.config(foreground=PALETTE["dim"])

    def _stop_hotkey_listener(self):
        if self._hotkey_listener:
            try:
                self._hotkey_listener.stop()
            except Exception:
                pass
            self._hotkey_listener = None

    # ── UI ────────────────────────────────────────────────────────────────

    def _build_ui(self):
        # Top panel — Character selector
        top = ttk.LabelFrame(self, text="Character", padding=6)
        top.pack(fill="x", padx=8, pady=(8, 4))

        self.char_combo = ttk.Combobox(top, state="readonly", width=30)
        self.char_combo.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self.char_combo.bind("<<ComboboxSelected>>", self._on_char_selected)

        ttk.Button(top, text="New", command=self._new_character).pack(
            side="left", padx=1
        )
        ttk.Button(top, text="Edit", command=self._edit_character).pack(
            side="left", padx=1
        )
        ttk.Button(top, text="Delete", command=self._delete_character).pack(
            side="left", padx=1
        )

        # Placeholder shown when no characters
        self.no_chars_label = ttk.Label(
            top, text="No characters — create one first", foreground=PALETTE["dim"]
        )

        # Quick Phrases
        self.quick_frame = ttk.LabelFrame(self, text="Quick Phrases", padding=6)
        self.quick_frame.pack(fill="x", padx=8, pady=(0, 4))
        self.quick_inner = ttk.Frame(self.quick_frame)
        self.quick_inner.pack(fill="x")

        # Middle panel — Input
        mid = ttk.LabelFrame(self, text="Your Message", padding=6)
        mid.pack(fill="x", padx=8, pady=4)

        self.input_text = tk.Text(mid, height=3, wrap="word")
        _style_text(self.input_text)
        self.input_text.pack(fill="x")
        # Update translate button state on input change
        self.input_text.bind("<KeyRelease>", lambda e: self._update_translate_state())

        btn_row = ttk.Frame(mid)
        btn_row.pack(fill="x", pady=(4, 0))

        self.translate_btn = ttk.Button(
            btn_row, text="Translate (Ctrl+Enter)", command=self._translate
        )
        self.translate_btn.pack(side="left")
        self.translate_btn.config(state="disabled")

        # Bottom panel — Result
        bot = ttk.LabelFrame(self, text="Translated", padding=6)
        bot.pack(fill="both", expand=True, padx=8, pady=4)

        self.result_text = tk.Text(bot, height=3, wrap="word", state="disabled")
        _style_text(self.result_text)
        self.result_text.pack(fill="both", expand=True)

        copy_row = ttk.Frame(bot)
        copy_row.pack(fill="x", pady=(4, 0))

        self.copy_btn = ttk.Button(
            copy_row, text="Copy", command=self._copy_result
        )
        self.copy_btn.pack(side="left")

        # History panel
        hist = ttk.LabelFrame(self, text="History", padding=6)
        hist.pack(fill="both", expand=True, padx=8, pady=4)

        hist_inner = tk.Frame(hist)
        hist_inner.pack(fill="both", expand=True)

        scrollbar = tk.Scrollbar(hist_inner)
        scrollbar.pack(side="right", fill="y")

        self.history_listbox = tk.Listbox(
            hist_inner,
            height=7,
            bg=PALETTE["text_bg"],
            fg=PALETTE["text_fg"],
            selectbackground=PALETTE["accent"],
            selectforeground=PALETTE["text_bg"],
            relief="solid",
            borderwidth=1,
            font=("Segoe UI", 9),
            yscrollcommand=scrollbar.set,
        )
        self.history_listbox.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self.history_listbox.yview)

        self.history_listbox.bind("<Double-1>", self._on_history_double_click)

        ttk.Button(
            hist,
            text="Clear History",
            command=self._clear_history,
        ).pack(pady=(4, 0))

        # Status bar
        self.hotkey_status = ttk.Label(
            self, text="Hotkey: starting...", foreground=PALETTE["dim"]
        )
        self.hotkey_status.pack(side="bottom", anchor="w", padx=8, pady=(2, 4))

        self._refresh_history()
        self._refresh_quick_phrases()

    # ── Character management ──────────────────────────────────────────────

    def _refresh_character_list(self):
        chars = list_characters(self.conn)
        self._char_map = {c["name"]: c["id"] for c in chars}
        names = list(self._char_map.keys())
        self.char_combo["values"] = names

        if not names:
            self.char_combo.pack_forget()
            self.no_chars_label.pack(side="left", fill="x", expand=True)
            self.char_combo.set("")
            self.selected_character_id = None
        else:
            self.no_chars_label.pack_forget()
            self.char_combo.pack(side="left", fill="x", expand=True, padx=(0, 4))
            # Re-select if possible
            if self.char_combo.get() in self._char_map:
                pass  # keep selection
            elif names:
                self.char_combo.set(names[0])
                self.selected_character_id = self._char_map[names[0]]

        self._update_translate_state()
        self._refresh_quick_phrases()

    def _on_char_selected(self, event=None):
        name = self.char_combo.get()
        self.selected_character_id = self._char_map.get(name)
        self._update_translate_state()
        self._refresh_quick_phrases()

    def _new_character(self):
        dialog = CharacterDialog(self, self.conn)
        self.wait_window(dialog)
        if dialog.result:
            self._refresh_character_list()
            self.char_combo.set(dialog.result["name"])
            self.selected_character_id = dialog.result["id"]
            self._update_translate_state()
            self._refresh_quick_phrases()

    def _edit_character(self):
        if not self.selected_character_id:
            return
        dialog = CharacterDialog(self, self.conn, self.selected_character_id)
        self.wait_window(dialog)
        if dialog.result:
            self._refresh_character_list()
            self.char_combo.set(dialog.result["name"])
            self.selected_character_id = dialog.result["id"]

    def _delete_character(self):
        if not self.selected_character_id:
            return
        char = get_character(self.conn, self.selected_character_id)
        if not char:
            return
        ok = messagebox.askyesno(
            "Delete Character",
            f'Delete "{char["name"]}"? This cannot be undone.',
        )
        if ok:
            delete_character(self.conn, self.selected_character_id)
            self.selected_character_id = None
            self._refresh_character_list()

    # ── Quick Phrases ─────────────────────────────────────────────────────

    def _refresh_quick_phrases(self):
        """Rebuild the quick phrase button row for the selected character."""
        for widget in self.quick_inner.winfo_children():
            widget.destroy()

        if not self.selected_character_id:
            return

        phrases = get_quick_phrases(self.conn, self.selected_character_id)
        count = len(phrases)

        for p in phrases:
            btn = ttk.Button(
                self.quick_inner, text=p["label"],
                command=lambda phrase=p["phrase"]: self._on_phrase_click(phrase),
            )
            btn.pack(side="left", padx=1)
            btn.bind(
                "<Button-3>",
                lambda e, pid=p["id"], w=btn: self._on_phrase_right_click(e, pid, w),
            )

        # "+" button (disabled at cap)
        add_btn = ttk.Button(
            self.quick_inner, text="+", width=3,
            command=self._on_add_phrase,
        )
        add_btn.pack(side="left", padx=1)
        if count >= 8:
            add_btn.config(state="disabled")

    def _on_phrase_click(self, phrase):
        """Fill the input field with the phrase and translate."""
        self.input_text.delete("1.0", "end")
        self.input_text.insert("1.0", phrase)
        self._update_translate_state()
        self._translate()

    def _on_phrase_right_click(self, event, phrase_id, widget):
        """Show a right-click popup menu with Edit and Delete."""
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(
            label="Edit...",
            command=lambda: self._open_phrase_dialog(
                self.selected_character_id, phrase_id
            ),
        )
        menu.add_command(
            label="Delete",
            command=lambda: self._delete_phrase(phrase_id),
        )
        menu.tk_popup(event.x_root, event.y_root)

    def _open_phrase_dialog(self, character_id, phrase_id=None):
        """Open a Toplevel dialog to add or edit a quick phrase."""
        is_edit = phrase_id is not None
        dialog = tk.Toplevel(self)
        dialog.title("Edit Phrase" if is_edit else "Add Phrase")
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()

        frame = ttk.Frame(dialog, padding=10)
        frame.pack()

        ttk.Label(frame, text="Label:").grid(row=0, column=0, sticky="w", pady=2)
        label_var = tk.StringVar()
        label_entry = ttk.Entry(frame, textvariable=label_var, width=30)
        label_entry.grid(row=0, column=1, pady=2, padx=(4, 0))

        ttk.Label(frame, text="Phrase:").grid(row=1, column=0, sticky="w", pady=2)
        phrase_var = tk.StringVar()
        phrase_entry = ttk.Entry(frame, textvariable=phrase_var, width=30)
        phrase_entry.grid(row=1, column=1, pady=2, padx=(4, 0))

        if is_edit:
            phrases = get_quick_phrases(self.conn, character_id)
            for p in phrases:
                if p["id"] == phrase_id:
                    label_var.set(p["label"])
                    phrase_var.set(p["phrase"])
                    break

        btn_row = ttk.Frame(frame)
        btn_row.grid(row=2, column=0, columnspan=2, pady=(8, 0))

        def save():
            label = label_var.get().strip()
            phrase = phrase_var.get().strip()
            if not label or not phrase:
                return
            if is_edit:
                update_quick_phrase(self.conn, phrase_id, label=label, phrase=phrase)
            else:
                add_quick_phrase(self.conn, character_id, label, phrase)
            dialog.destroy()
            self._refresh_quick_phrases()

        ttk.Button(btn_row, text="Save", command=save).pack(side="left", padx=2)

        if is_edit:
            def del_and_close():
                self._delete_phrase(phrase_id)
                dialog.destroy()
            ttk.Button(btn_row, text="Delete", command=del_and_close).pack(
                side="left", padx=2
            )

        ttk.Button(btn_row, text="Cancel", command=dialog.destroy).pack(
            side="left", padx=2
        )

        label_entry.focus_set()

        # Center on parent
        dialog.update_idletasks()
        w, h = dialog.winfo_width(), dialog.winfo_height()
        px, py = self.winfo_rootx(), self.winfo_rooty()
        pw, ph = self.winfo_width(), self.winfo_height()
        dialog.geometry(f"+{px + (pw - w) // 2}+{py + (ph - h) // 2}")

    def _on_add_phrase(self):
        """Handle the '+' button click to add a new quick phrase."""
        if not self.selected_character_id:
            return
        count = get_quick_phrase_count(self.conn, self.selected_character_id)
        if count >= 8:
            return
        self._open_phrase_dialog(self.selected_character_id)

    def _delete_phrase(self, phrase_id):
        """Delete a quick phrase after confirmation."""
        ok = messagebox.askyesno(
            "Delete Phrase", "Delete this quick phrase?",
        )
        if ok:
            delete_quick_phrase(self.conn, phrase_id)
            self._refresh_quick_phrases()

    # ── Translation ───────────────────────────────────────────────────────

    def _update_translate_state(self):
        has_char = self.selected_character_id is not None
        has_input = bool(self.input_text.get("1.0", "end-1c").strip())
        if has_char and has_input:
            self.translate_btn.config(state="normal")
        else:
            self.translate_btn.config(state="disabled")

    def _translate(self):
        if not self.selected_character_id:
            return
        user_message = self.input_text.get("1.0", "end-1c").strip()
        if not user_message:
            return

        # Detect /em prefix before building the system prompt
        is_emote, user_message = detect_emote_prefix(user_message)

        char = get_character(self.conn, self.selected_character_id)
        if not char:
            return

        voice_examples = get_voice_examples(self.conn, self.selected_character_id)
        system_prompt = build_system_prompt(char, voice_examples)
        system_prompt = inject_emote_instruction(system_prompt, is_emote)

        self.translate_btn.config(text="Translating...", state="disabled")

        prefix = "Describe this action:" if is_emote else "Translate:"
        def run():
            result = call_llm(system_prompt,
                              f"{prefix} {user_message}")
            self.after(0, lambda: self._on_translate_done(result, user_message, is_emote))

        threading.Thread(target=run, daemon=True).start()

    def _on_translate_done(self, result, user_message, emote_mode=False):
        self.translate_btn.config(text="Translate (Ctrl+Enter)")
        self._update_translate_state()

        self.result_text.config(state="normal")
        self.result_text.delete("1.0", "end")

        if result.startswith("API") or result.startswith("Network") or \
           result.startswith("Translation timed") or result.startswith("Error"):
            self.result_text.insert("1.0", result)
            self.result_text.tag_add("error", "1.0", "end")
            self.result_text.tag_config("error", foreground=PALETTE["error"])
        else:
            # Prepend /em for emote mode (only on successful translation)
            if emote_mode:
                result = "/em " + result
            self.result_text.insert("1.0", result)
            self.result_text.tag_remove("error", "1.0", "end")
            # Auto-copy to clipboard
            self._copy_result()
            # Save to history
            save_translation(
                self.conn,
                self.selected_character_id,
                user_message,
                result,
            )
            self._refresh_history()

        self.result_text.config(state="disabled")

    def _copy_result(self):
        text = self.result_text.get("1.0", "end-1c").strip()
        if not text:
            return
        try:
            import pyperclip
            pyperclip.copy(text)
            self.copy_btn.config(text="Copied!")
            self.after(1500, lambda: self.copy_btn.config(text="Copy"))
        except Exception:
            pass  # clipboard may not be available

    # ── History ────────────────────────────────────────────────────────────

    def _refresh_history(self):
        """Reload the history listbox from the database."""
        self.history_listbox.delete(0, "end")
        rows = get_translation_history(self.conn, limit=50)
        for row in rows:
            label = self._format_history_row(row)
            self.history_listbox.insert("end", label)

    @staticmethod
    def _format_history_row(row):
        """Format a history row as '[HH:MM] Name: original -> translated' (truncated)."""
        created_at = row.get("created_at", "")
        time_str = ""
        if created_at:
            try:
                # created_at is ISO format: '2025-11-28T14:30:00'
                dt = datetime.fromisoformat(created_at)
                time_str = dt.strftime("%H:%M")
            except (ValueError, TypeError):
                # Fallback: try to extract time from string
                if "T" in created_at:
                    time_part = created_at.split("T")[1][:5]
                    time_str = time_part if len(time_part) == 5 else ""
                elif " " in created_at:
                    time_part = created_at.split(" ")[1][:5]
                    time_str = time_part if len(time_part) == 5 else ""

        name = row.get("character_name") or "?"
        original = row.get("original", "")
        translated = row.get("translated", "")

        # Truncate long entries
        full = f"[{time_str}] {name}: {original} -> {translated}"
        if len(full) > 80:
            # Preserve the prefix and truncate the middle
            prefix = f"[{time_str}] {name}: "
            suffix = f" -> {translated}"
            remaining = 80 - len(prefix) - len(suffix)
            if remaining > 10:
                full = prefix + original[:remaining] + "..." + suffix
            else:
                full = full[:77] + "..."

        return full

    def _on_history_double_click(self, event):
        """Copy the selected history entry's translated text to clipboard."""
        sel = self.history_listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        rows = get_translation_history(self.conn, limit=50)
        if idx < len(rows):
            translated = rows[idx].get("translated", "")
            if translated:
                try:
                    import pyperclip
                    pyperclip.copy(translated)
                    self.hotkey_status.config(text="Copied!", foreground=PALETTE["accent"])
                    self.after(1500, lambda: self.hotkey_status.config(
                        text=f"Hotkey: {self.settings.get('hotkey', '')}",
                        foreground=PALETTE["dim"]))
                except Exception:
                    pass

    def _clear_history(self):
        """Delete all translation history after confirmation."""
        if not messagebox.askyesno(
            "Clear History",
            "Delete all translation history?",
        ):
            return
        self.conn.execute("DELETE FROM translations")
        self.conn.commit()
        self._refresh_history()


# ── Entry Point ───────────────────────────────────────────────────────────────

def main():
    # Check API key before anything else — show a dialog if missing.
    error = check_api_key()
    if error:
        # Quick root for the dialog to attach to
        root = tk.Tk()
        root.withdraw()
        _show_api_key_error_dialog(error)
        root.destroy()
        return

    try:
        conn = sqlite3.connect(_db_path())
        init_db(conn)
        app = MainWindow(conn)
        app.mainloop()
        conn.close()
    except Exception as e:
        # When frozen with --windowed, stderr is invisible — show a dialog instead.
        import tkinter.messagebox
        tkinter.messagebox.showerror("RP Translator Error", str(e))
        raise


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="RP Translator — rewrite messages in your WoW character's voice"
    )
    parser.add_argument(
        "--create-migration",
        type=str,
        dest="create_migration",
        metavar="DESCRIPTION",
        help="Create a timestamped migration file template and exit",
    )
    args = parser.parse_args()

    if args.create_migration:
        path = _create_migration_template(args.create_migration)
        print(f"Created migration: {path}")
        sys.exit(0)

    main()

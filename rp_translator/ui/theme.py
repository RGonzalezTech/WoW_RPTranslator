"""RP Translator — theme, palette and styling."""

import tkinter as tk
from tkinter import ttk

# Fantasy palette — dark parchment and warm wood tones.
PALETTE = {
    "bg":       "#2b1e10",
    "frame":    "#3d2916",
    "text_fg":  "#e8d5a3",
    "text_bg":  "#1a1208",
    "accent":   "#c8a45c",
    "btn":      "#4a3520",
    "btn_hov":  "#6b4d2e",
    "error":    "#ff6b6b",
    "dim":      "#8a7550",
}


def apply_theme():
    style = ttk.Style()
    style.theme_use("clam")

    # Global defaults
    style.configure(".", background=PALETTE["bg"], foreground=PALETTE["text_fg"],
                    fieldbackground=PALETTE["text_bg"], font=("Segoe UI", 10))

    # Frames
    style.configure("TFrame", background=PALETTE["bg"])
    style.configure("TLabelframe", background=PALETTE["bg"],
                    bordercolor=PALETTE["accent"], relief="groove")
    style.configure("TLabelframe.Label", background=PALETTE["bg"],
                    foreground=PALETTE["accent"], font=("Segoe UI", 10, "bold"))

    # Labels
    style.configure("TLabel", background=PALETTE["bg"], foreground=PALETTE["text_fg"])

    # Buttons
    style.configure("TButton", background=PALETTE["btn"],
                    foreground=PALETTE["text_fg"], borderwidth=1,
                    focusthickness=0, padding=(10, 4))
    style.map("TButton",
              background=[("active", PALETTE["btn_hov"]),
                          ("disabled", PALETTE["frame"])],
              foreground=[("disabled", PALETTE["dim"])])

    # Entries / Combobox
    style.configure("TEntry", fieldbackground=PALETTE["text_bg"],
                    foreground=PALETTE["text_fg"], insertcolor=PALETTE["accent"])
    style.configure("TCombobox", fieldbackground=PALETTE["text_bg"],
                    foreground=PALETTE["text_fg"], arrowcolor=PALETTE["accent"])
    style.map("TCombobox",
              fieldbackground=[("readonly", PALETTE["text_bg"])],
              foreground=[("readonly", PALETTE["text_fg"])])

    # Separator
    style.configure("TSeparator", background=PALETTE["accent"])


def _style_text(widget):
    """Apply fantasy colors to a tk.Text widget (not covered by ttk)."""
    widget.configure(
        bg=PALETTE["text_bg"], fg=PALETTE["text_fg"],
        insertbackground=PALETTE["accent"],
        selectbackground=PALETTE["accent"], selectforeground=PALETTE["text_bg"],
        relief="solid", borderwidth=1,
        font=("Segoe UI", 10),
    )

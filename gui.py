"""
gui.py - Desktop GUI for the Personal Knowledge Web Archiver
Run with: python gui.py

Design: Warm off-white background, slate-ink typography, teal accent buttons.
Clean editorial feel — like a personal productivity tool you'd actually enjoy using.

Requires: main.py, scraper.py, database.py in the same folder.
"""

import tkinter as tk
from tkinter import messagebox
import threading

# ── Backend imports ────────────────────────────────────────────────────────────
from scraper import scrape_multiple
from database import setup_database, insert_page, search_pages, get_all_pages, delete_page


# ══════════════════════════════════════════════════════════════════════════════
#  DESIGN TOKENS  (change these to retheme the whole app)
# ══════════════════════════════════════════════════════════════════════════════

COLOR = {
    # Backgrounds
    "bg_app":        "#F7F5F2",   # warm off-white — the canvas
    "bg_card":       "#FFFFFF",   # pure white cards / panels
    "bg_sidebar":    "#1E2A38",   # deep navy sidebar
    "bg_input":      "#FFFFFF",
    "bg_hover":      "#E8F4F0",   # subtle teal hover

    # Accent
    "accent":        "#2A9D8F",   # teal — primary action color
    "accent_dark":   "#21867A",   # teal darker (hover)
    "accent_light":  "#D4F0EC",   # teal wash (tag backgrounds)

    # Danger
    "danger":        "#E76F51",
    "danger_dark":   "#D45B3C",

    # Typography
    "text_primary":  "#1A1A2E",   # near-black
    "text_secondary":"#6B7280",   # grey
    "text_muted":    "#9CA3AF",
    "text_white":    "#FFFFFF",
    "text_link":     "#2A9D8F",

    # Borders
    "border":        "#E5E1DB",
    "border_focus":  "#2A9D8F",

    # Status
    "status_ok":     "#2A9D8F",
    "status_err":    "#E76F51",
    "status_info":   "#6B7280",
}

FONT = {
    "title":     ("Georgia", 22, "bold"),
    "subtitle":  ("Georgia", 11, "italic"),
    "heading":   ("Helvetica Neue", 14, "bold"),
    "subhead":   ("Helvetica Neue", 11, "bold"),
    "body":      ("Helvetica Neue", 10),
    "body_sm":   ("Helvetica Neue", 9),
    "btn":       ("Helvetica Neue", 10, "bold"),
    "btn_lg":    ("Helvetica Neue", 12, "bold"),
    "mono":      ("Courier", 9),
    "nav":       ("Helvetica Neue", 10, "bold"),
    "status":    ("Helvetica Neue", 9),
}

PAD = {"xs": 4, "sm": 8, "md": 16, "lg": 24, "xl": 40}

NAV_W = 180          # sidebar width
STATUS_H = 28        # status bar height
CARD_RADIUS = 8      # visual only (Canvas used for rounded cards)
BTN_H = 36           # button height


# ══════════════════════════════════════════════════════════════════════════════
#  HELPER WIDGETS
# ══════════════════════════════════════════════════════════════════════════════

class HoverButton(tk.Label):
    """
    A styled button built from a Label so we can control every pixel.
    Supports normal / hover / pressed states.
    """

    def __init__(self, parent, text, command=None,
                 bg=None, fg=None, hover_bg=None,
                 font=None, padx=20, pady=8,
                 width=None, cursor="hand2", **kwargs):

        self._bg      = bg       or COLOR["accent"]
        self._fg      = fg       or COLOR["text_white"]
        self._hover   = hover_bg or COLOR["accent_dark"]
        self._cmd     = command

        super().__init__(
            parent,
            text=text,
            bg=self._bg,
            fg=self._fg,
            font=font or FONT["btn"],
            padx=padx,
            pady=pady,
            cursor=cursor,
            relief="flat",
            bd=0,
            **kwargs,
        )
        if width:
            self.config(width=width)

        self.bind("<Enter>",    self._on_enter)
        self.bind("<Leave>",    self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def _on_enter(self, _):
        self.config(bg=self._hover)

    def _on_leave(self, _):
        self.config(bg=self._bg)

    def _on_click(self, _):
        self.config(bg=self._bg)
        if self._cmd:
            self._cmd()


class PlaceholderText(tk.Text):
    """Text widget with placeholder / hint text behaviour."""

    def __init__(self, parent, placeholder="", **kwargs):
        super().__init__(parent, **kwargs)
        self._placeholder = placeholder
        self._has_placeholder = False
        self._show_placeholder()
        self.bind("<FocusIn>",  self._on_focus_in)
        self.bind("<FocusOut>", self._on_focus_out)

    def _show_placeholder(self):
        self.config(fg=COLOR["text_muted"])
        self.delete("1.0", "end")
        self.insert("1.0", self._placeholder)
        self._has_placeholder = True

    def _on_focus_in(self, _):
        if self._has_placeholder:
            self.delete("1.0", "end")
            self.config(fg=COLOR["text_primary"])
            self._has_placeholder = False

    def _on_focus_out(self, _):
        if not self.get("1.0", "end").strip():
            self._show_placeholder()

    def real_value(self):
        """Return the actual user-typed text (empty string if placeholder shown)."""
        if self._has_placeholder:
            return ""
        return self.get("1.0", "end").strip()


class ScrollableFrame(tk.Frame):
    """A vertically-scrollable container."""

    def __init__(self, parent, bg=COLOR["bg_app"], **kwargs):
        outer = tk.Frame(parent, bg=bg, **kwargs)
        outer.pack(fill="both", expand=True)

        canvas = tk.Canvas(outer, bg=bg, highlightthickness=0, bd=0)
        scrollbar = tk.Scrollbar(outer, orient="vertical",
                                 command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)

        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        inner = tk.Frame(canvas, bg=bg)
        window_id = canvas.create_window((0, 0), window=inner, anchor="nw")

        def _on_configure(event):
            canvas.configure(scrollregion=canvas.bbox("all"))

        def _on_canvas_resize(event):
            canvas.itemconfig(window_id, width=event.width)

        inner.bind("<Configure>", _on_configure)
        canvas.bind("<Configure>", _on_canvas_resize)

        # Mouse-wheel scrolling
        def _scroll(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        canvas.bind_all("<MouseWheel>", _scroll)

        # Expose inner frame as self.frame
        self.frame = inner
        # Expose outer as self (so .pack / .grid work on the outer container)
        self._outer = outer

    def pack(self, **kwargs):
        self._outer.pack(**kwargs)

    def grid(self, **kwargs):
        self._outer.grid(**kwargs)


class Divider(tk.Frame):
    """A thin horizontal rule."""

    def __init__(self, parent, **kwargs):
        super().__init__(parent, height=1,
                         bg=COLOR["border"], **kwargs)


# ══════════════════════════════════════════════════════════════════════════════
#  RESULT CARD  (used in Search and View All)
# ══════════════════════════════════════════════════════════════════════════════

def make_result_card(parent, row_data, show_id=False):
    """
    Build a single result card widget.
    row_data must have keys: title, url, content (or snippet), id, date_added (optional)
    """
    card = tk.Frame(parent, bg=COLOR["bg_card"],
                    highlightbackground=COLOR["border"],
                    highlightthickness=1)
    card.pack(fill="x", pady=(0, PAD["sm"]), padx=2)

    inner = tk.Frame(card, bg=COLOR["bg_card"])
    inner.pack(fill="x", padx=PAD["md"], pady=PAD["sm"])

    # ── Top row: ID tag + title ─────────────────────────────────
    top = tk.Frame(inner, bg=COLOR["bg_card"])
    top.pack(fill="x")

    if show_id:
        id_badge = tk.Label(top, text=f" #{row_data.get('id', '?')} ",
                            bg=COLOR["accent_light"], fg=COLOR["accent"],
                            font=FONT["body_sm"], padx=4)
        id_badge.pack(side="left", padx=(0, PAD["xs"]))

    title_text = row_data.get("title") or "Untitled"
    tk.Label(top, text=title_text,
             bg=COLOR["bg_card"], fg=COLOR["text_primary"],
             font=FONT["subhead"],
             anchor="w", wraplength=600, justify="left"
             ).pack(side="left", fill="x", expand=True)

    # ── URL ──────────────────────────────────────────────────────
    url_label = tk.Label(inner,
                         text=row_data.get("url", ""),
                         bg=COLOR["bg_card"], fg=COLOR["text_link"],
                         font=FONT["body_sm"],
                         anchor="w", wraplength=620, justify="left",
                         cursor="hand2")
    url_label.pack(fill="x", pady=(2, 0))

    # ── Snippet / content ────────────────────────────────────────
    content = row_data.get("content") or row_data.get("snippet") or ""
    snippet = content[:260].replace("\n", " ").strip()
    if len(content) > 260:
        snippet += "…"

    if snippet:
        tk.Label(inner, text=snippet,
                 bg=COLOR["bg_card"], fg=COLOR["text_secondary"],
                 font=FONT["body_sm"],
                 anchor="w", wraplength=620, justify="left"
                 ).pack(fill="x", pady=(4, 0))

    # ── Date (optional) ──────────────────────────────────────────
    date_val = row_data.get("date_added")
    if date_val:
        date_str = str(date_val)[:16]
        tk.Label(inner, text=f"Saved {date_str}",
                 bg=COLOR["bg_card"], fg=COLOR["text_muted"],
                 font=FONT["body_sm"], anchor="w"
                 ).pack(fill="x", pady=(4, 0))

    return card


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN APPLICATION CLASS
# ══════════════════════════════════════════════════════════════════════════════

class App(tk.Tk):
    """
    Root window. Holds the sidebar nav + a content area.
    Each 'screen' is built by clearing and repopulating self.content_frame.
    """

    def __init__(self):
        super().__init__()

        # ── Window setup ─────────────────────────────────────────
        self.title("Personal Knowledge Archiver")
        self.geometry("900x620")
        self.minsize(760, 520)
        self.configure(bg=COLOR["bg_sidebar"])
        self.resizable(True, True)

        # Centre window on screen
        self.update_idletasks()
        x = (self.winfo_screenwidth()  - 900) // 2
        y = (self.winfo_screenheight() - 620) // 2
        self.geometry(f"900x620+{x}+{y}")

        # ── Status variable ──────────────────────────────────────
        self._status_var = tk.StringVar(value="Ready")
        self._status_color = tk.StringVar(value=COLOR["status_info"])
        self._current_nav = None   # tracks active nav item

        # ── Database ─────────────────────────────────────────────
        setup_database()

        # ── Build chrome ─────────────────────────────────────────
        self._build_layout()

        # ── Show home screen ────────────────────────────────────
        self.show_home()

    # ──────────────────────────────────────────────────────────────
    #  LAYOUT CHROME  (sidebar + content + status)
    # ──────────────────────────────────────────────────────────────

    def _build_layout(self):
        """Create the fixed sidebar and the main content pane."""

        # Root uses a horizontal split
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        # ── Sidebar ──────────────────────────────────────────────
        self.sidebar = tk.Frame(self, bg=COLOR["bg_sidebar"],
                                width=NAV_W)
        self.sidebar.grid(row=0, column=0, sticky="ns")
        self.sidebar.pack_propagate(False)

        # Logo area
        logo_frame = tk.Frame(self.sidebar, bg=COLOR["bg_sidebar"])
        logo_frame.pack(fill="x", pady=(PAD["xl"], PAD["lg"]))

        tk.Label(logo_frame, text="📚",
                 bg=COLOR["bg_sidebar"], fg=COLOR["text_white"],
                 font=("Helvetica Neue", 28)).pack()
        tk.Label(logo_frame, text="Knowledge",
                 bg=COLOR["bg_sidebar"], fg=COLOR["text_white"],
                 font=("Georgia", 13, "bold")).pack()
        tk.Label(logo_frame, text="Archiver",
                 bg=COLOR["bg_sidebar"], fg=COLOR["accent"],
                 font=("Georgia", 13, "bold")).pack()

        Divider(self.sidebar,
                bg="#2D3D4F").pack(fill="x",
                                   padx=PAD["md"], pady=(0, PAD["md"]))

        # Nav items:  (label, icon, method)
        nav_items = [
            ("Home",        "⌂",  self.show_home),
            ("Add URLs",    "＋", self.show_add_urls),
            ("Search",      "⌕",  self.show_search),
            ("View All",    "≡",  self.show_view_all),
            ("Delete Page", "✕",  self.show_delete),
        ]
        self._nav_buttons = {}
        for label, icon, cmd in nav_items:
            btn = self._nav_item(self.sidebar, icon, label, cmd)
            self._nav_buttons[label] = btn

        # Version / footer
        tk.Label(self.sidebar, text="v1.0",
                 bg=COLOR["bg_sidebar"], fg="#3D5166",
                 font=FONT["body_sm"]).pack(side="bottom",
                                            pady=PAD["sm"])

        # ── Content area ─────────────────────────────────────────
        content_outer = tk.Frame(self,
                                 bg=COLOR["bg_app"])
        content_outer.grid(row=0, column=1, sticky="nsew")
        content_outer.rowconfigure(0, weight=1)
        content_outer.columnconfigure(0, weight=1)

        self.content_frame = tk.Frame(content_outer,
                                      bg=COLOR["bg_app"])
        self.content_frame.grid(row=0, column=0, sticky="nsew",
                                 padx=0, pady=0)
        self.content_frame.columnconfigure(0, weight=1)
        self.content_frame.rowconfigure(0, weight=1)

        # ── Status bar ───────────────────────────────────────────
        status_bar = tk.Frame(content_outer,
                              bg=COLOR["border"],
                              height=STATUS_H)
        status_bar.grid(row=1, column=0, sticky="ew")
        status_bar.grid_propagate(False)

        self._status_lbl = tk.Label(status_bar,
                                    textvariable=self._status_var,
                                    bg=COLOR["border"],
                                    fg=COLOR["status_info"],
                                    font=FONT["status"],
                                    anchor="w")
        self._status_lbl.pack(side="left", padx=PAD["md"],
                               pady=0, fill="y")

    def _nav_item(self, parent, icon, label, command):
        """Create a single sidebar navigation item."""

        frame = tk.Frame(parent, bg=COLOR["bg_sidebar"],
                         cursor="hand2")
        frame.pack(fill="x", pady=1)

        inner = tk.Frame(frame, bg=COLOR["bg_sidebar"])
        inner.pack(fill="x", padx=PAD["sm"], pady=6)

        icon_lbl = tk.Label(inner, text=icon,
                            bg=COLOR["bg_sidebar"],
                            fg=COLOR["text_muted"],
                            font=("Helvetica Neue", 14),
                            width=2)
        icon_lbl.pack(side="left")

        text_lbl = tk.Label(inner, text=label,
                            bg=COLOR["bg_sidebar"],
                            fg=COLOR["text_muted"],
                            font=FONT["nav"],
                            anchor="w")
        text_lbl.pack(side="left", padx=(PAD["xs"], 0))

        # Bind hover + click to all children
        def _enter(_):
            if self._current_nav != label:
                for w in [frame, inner, icon_lbl, text_lbl]:
                    w.config(bg="#273749")

        def _leave(_):
            if self._current_nav != label:
                for w in [frame, inner, icon_lbl, text_lbl]:
                    w.config(bg=COLOR["bg_sidebar"])

        def _click(_):
            command()

        for widget in [frame, inner, icon_lbl, text_lbl]:
            widget.bind("<Enter>", _enter)
            widget.bind("<Leave>", _leave)
            widget.bind("<Button-1>", _click)

        # Store refs for active-state toggling
        frame._icon_lbl = icon_lbl
        frame._text_lbl = text_lbl
        frame._inner    = inner
        return frame

    def _set_active_nav(self, label):
        """Highlight the active nav item; dim others."""
        self._current_nav = label
        for nav_label, frame in self._nav_buttons.items():
            if nav_label == label:
                for w in [frame, frame._inner,
                          frame._icon_lbl, frame._text_lbl]:
                    w.config(bg="#1A3A4A")
                frame._icon_lbl.config(fg=COLOR["accent"])
                frame._text_lbl.config(fg=COLOR["text_white"])
            else:
                for w in [frame, frame._inner,
                          frame._icon_lbl, frame._text_lbl]:
                    w.config(bg=COLOR["bg_sidebar"])
                frame._icon_lbl.config(fg=COLOR["text_muted"])
                frame._text_lbl.config(fg=COLOR["text_muted"])

    # ──────────────────────────────────────────────────────────────
    #  STATUS BAR
    # ──────────────────────────────────────────────────────────────

    def set_status(self, message, kind="info"):
        """
        Update the status bar message.
        kind: 'info' | 'ok' | 'error'
        """
        color_map = {
            "info":  COLOR["status_info"],
            "ok":    COLOR["status_ok"],
            "error": COLOR["status_err"],
        }
        self._status_var.set(f"  {message}")
        self._status_lbl.config(fg=color_map.get(kind, COLOR["status_info"]))

    # ──────────────────────────────────────────────────────────────
    #  SCREEN CLEARING
    # ──────────────────────────────────────────────────────────────

    def _clear_content(self):
        """Destroy all widgets inside content_frame."""
        for widget in self.content_frame.winfo_children():
            widget.destroy()

    def _screen_header(self, icon, title, subtitle=""):
        """Render the standard top-of-screen header."""
        header = tk.Frame(self.content_frame, bg=COLOR["bg_app"])
        header.pack(fill="x", padx=PAD["lg"], pady=(PAD["lg"], 0))

        title_row = tk.Frame(header, bg=COLOR["bg_app"])
        title_row.pack(fill="x")

        tk.Label(title_row, text=icon,
                 bg=COLOR["bg_app"], fg=COLOR["accent"],
                 font=("Helvetica Neue", 20)).pack(side="left")

        tk.Label(title_row, text=f"  {title}",
                 bg=COLOR["bg_app"], fg=COLOR["text_primary"],
                 font=FONT["heading"]).pack(side="left")

        if subtitle:
            tk.Label(header, text=subtitle,
                     bg=COLOR["bg_app"], fg=COLOR["text_secondary"],
                     font=FONT["body"]).pack(anchor="w", pady=(2, 0))

        Divider(self.content_frame).pack(fill="x",
                                         padx=PAD["lg"],
                                         pady=(PAD["sm"], PAD["md"]))

    # ══════════════════════════════════════════════════════════════
    #  SCREEN: HOME
    # ══════════════════════════════════════════════════════════════

    def show_home(self):
        self._clear_content()
        self._set_active_nav("Home")
        self.set_status("Ready")

        # ── Hero section ──────────────────────────────────────────
        hero = tk.Frame(self.content_frame, bg=COLOR["bg_app"])
        hero.pack(expand=True)

        tk.Label(hero, text="📚",
                 bg=COLOR["bg_app"],
                 font=("Helvetica Neue", 48)).pack(pady=(0, PAD["sm"]))

        tk.Label(hero,
                 text="Personal Knowledge Archiver",
                 bg=COLOR["bg_app"], fg=COLOR["text_primary"],
                 font=FONT["title"]).pack()

        tk.Label(hero,
                 text="Your private, searchable web memory",
                 bg=COLOR["bg_app"], fg=COLOR["text_secondary"],
                 font=FONT["subtitle"]).pack(pady=(PAD["xs"], PAD["xl"]))

        # ── Action buttons grid ───────────────────────────────────
        btn_grid = tk.Frame(hero, bg=COLOR["bg_app"])
        btn_grid.pack()

        actions = [
            ("➕  Add URLs",    self.show_add_urls, COLOR["accent"],     COLOR["accent_dark"]),
            ("🔍  Search",       self.show_search,   "#264653",           "#1A3340"),
            ("📄  View All",     self.show_view_all, "#457B9D",           "#2F6585"),
            ("🗑   Delete Page", self.show_delete,   COLOR["danger"],     COLOR["danger_dark"]),
        ]

        for i, (label, cmd, bg, hv) in enumerate(actions):
            btn = HoverButton(btn_grid, text=label, command=cmd,
                              bg=bg, hover_bg=hv,
                              font=FONT["btn_lg"],
                              padx=28, pady=12,
                              width=18)
            col, row = i % 2, i // 2
            btn.grid(row=row, column=col,
                     padx=PAD["sm"], pady=PAD["sm"])

        # ── Quick stats bar ───────────────────────────────────────
        stats_frame = tk.Frame(self.content_frame,
                               bg=COLOR["bg_card"],
                               highlightbackground=COLOR["border"],
                               highlightthickness=1)
        stats_frame.pack(fill="x", padx=PAD["lg"],
                         pady=(PAD["xl"], PAD["md"]))

        try:
            count = len(get_all_pages())
        except Exception:
            count = 0

        info_pairs = [
            ("Pages Saved", str(count)),
            ("Storage",     "knowledge.db"),
            ("Search",      "FTS5 Enabled"),
        ]

        for i, (label, value) in enumerate(info_pairs):
            cell = tk.Frame(stats_frame, bg=COLOR["bg_card"])
            cell.pack(side="left", expand=True, fill="x",
                      padx=PAD["md"], pady=PAD["md"])
            tk.Label(cell, text=value,
                     bg=COLOR["bg_card"], fg=COLOR["text_primary"],
                     font=("Helvetica Neue", 18, "bold")).pack()
            tk.Label(cell, text=label,
                     bg=COLOR["bg_card"], fg=COLOR["text_secondary"],
                     font=FONT["body_sm"]).pack()

            if i < len(info_pairs) - 1:
                Divider(stats_frame,
                        bg=COLOR["border"]).pack(
                    side="left", fill="y", padx=0, pady=PAD["sm"])

    # ══════════════════════════════════════════════════════════════
    #  SCREEN: ADD URLs
    # ══════════════════════════════════════════════════════════════

    def show_add_urls(self):
        self._clear_content()
        self._set_active_nav("Add URLs")
        self.set_status("Paste URLs and hit Scrape & Save")

        self._screen_header("➕", "Add URLs",
                            "Paste one URL per line — we'll scrape and store them.")

        # ── Body ──────────────────────────────────────────────────
        body = tk.Frame(self.content_frame, bg=COLOR["bg_app"])
        body.pack(fill="both", expand=True,
                  padx=PAD["lg"], pady=0)

        # URL text box
        tk.Label(body, text="URLs  (one per line)",
                 bg=COLOR["bg_app"], fg=COLOR["text_primary"],
                 font=FONT["subhead"], anchor="w").pack(
            fill="x", pady=(0, PAD["xs"]))

        url_box = PlaceholderText(
            body,
            placeholder=(
                "https://en.wikipedia.org/wiki/Machine_learning\n"
                "https://en.wikipedia.org/wiki/Python_(programming_language)\n"
                "https://example.com/article"
            ),
            bg=COLOR["bg_input"],
            fg=COLOR["text_primary"],
            insertbackground=COLOR["text_primary"],
            font=FONT["mono"],
            relief="flat",
            bd=0,
            highlightbackground=COLOR["border"],
            highlightthickness=1,
            wrap="word",
            height=9,
        )
        url_box.pack(fill="x", pady=(0, PAD["sm"]))

        # Button row
        btn_row = tk.Frame(body, bg=COLOR["bg_app"])
        btn_row.pack(fill="x", pady=(0, PAD["md"]))

        result_var = tk.StringVar(value="")
        result_lbl = tk.Label(body,
                              textvariable=result_var,
                              bg=COLOR["bg_app"],
                              fg=COLOR["status_ok"],
                              font=FONT["body"],
                              anchor="w", justify="left",
                              wraplength=580)
        result_lbl.pack(fill="x")

        # ── Progress / log area ───────────────────────────────────
        tk.Label(body, text="Log",
                 bg=COLOR["bg_app"], fg=COLOR["text_secondary"],
                 font=FONT["subhead"], anchor="w").pack(
            fill="x", pady=(PAD["md"], PAD["xs"]))

        log_frame = tk.Frame(body, bg=COLOR["bg_card"],
                             highlightbackground=COLOR["border"],
                             highlightthickness=1)
        log_frame.pack(fill="both", expand=True)

        log_text = tk.Text(log_frame, height=6,
                           bg=COLOR["bg_card"],
                           fg=COLOR["text_secondary"],
                           font=FONT["mono"],
                           relief="flat", bd=0,
                           state="disabled",
                           padx=PAD["sm"], pady=PAD["sm"])
        log_text.pack(fill="both", expand=True)

        def _log(msg):
            log_text.config(state="normal")
            log_text.insert("end", msg + "\n")
            log_text.see("end")
            log_text.config(state="disabled")

        # ── Scrape action ─────────────────────────────────────────
        def _do_scrape():
            raw = url_box.real_value()
            if not raw:
                messagebox.showwarning("No URLs",
                    "Please paste at least one URL.")
                return

            urls = [u.strip() for u in raw.splitlines() if u.strip()]
            if not urls:
                return

            # Clear log
            log_text.config(state="normal")
            log_text.delete("1.0", "end")
            log_text.config(state="disabled")

            result_var.set("")
            scrape_btn.config(bg="#888888", cursor="arrow")
            self.set_status(f"⏳  Scraping {len(urls)} URL(s)…", "info")
            _log(f"Starting scrape of {len(urls)} URL(s)…\n")

            def _worker():
                saved = 0
                for i, url in enumerate(urls, 1):
                    _log(f"[{i}/{len(urls)}] {url}")
                    from scraper import scrape_url
                    title, content = scrape_url(url)
                    if title is None:
                        _log(f"  ❌ Failed\n")
                    else:
                        ok = insert_page(url, title, content)
                        if ok:
                            saved += 1
                            _log(f"  ✔ Saved: {title[:55]}\n")
                        else:
                            _log(f"  ⚠ Already saved (skipped)\n")

                # Back on main thread
                self.after(0, lambda: _done(saved, len(urls)))

            def _done(saved, total):
                scrape_btn.config(bg=COLOR["accent"], cursor="hand2")
                if saved > 0:
                    msg = f"✔  Saved {saved} of {total} page(s) successfully."
                    result_lbl.config(fg=COLOR["status_ok"])
                    self.set_status(f"Saved {saved} page(s)", "ok")
                else:
                    msg = "⚠  No new pages were saved (all may be duplicates or failed)."
                    result_lbl.config(fg=COLOR["status_err"])
                    self.set_status("Nothing new saved", "error")
                result_var.set(msg)
                _log(f"\n{msg}")

            threading.Thread(target=_worker, daemon=True).start()

        scrape_btn = HoverButton(btn_row,
                                 text="  Scrape & Save  ",
                                 command=_do_scrape,
                                 font=FONT["btn_lg"],
                                 padx=24, pady=10)
        scrape_btn.pack(side="left")

        HoverButton(btn_row,
                    text="Clear",
                    command=lambda: (
                        url_box.delete("1.0", "end"),
                        url_box._show_placeholder(),
                        result_var.set(""),
                        log_text.config(state="normal"),
                        log_text.delete("1.0", "end"),
                        log_text.config(state="disabled"),
                    ),
                    bg=COLOR["bg_card"], fg=COLOR["text_secondary"],
                    hover_bg=COLOR["bg_hover"],
                    font=FONT["btn"],
                    padx=20, pady=10
                    ).pack(side="left", padx=(PAD["sm"], 0))

    # ══════════════════════════════════════════════════════════════
    #  SCREEN: SEARCH
    # ══════════════════════════════════════════════════════════════

    def show_search(self):
        self._clear_content()
        self._set_active_nav("Search")
        self.set_status("Enter a keyword to search your archive")

        self._screen_header("🔍", "Search",
                            "Full-text search across all saved titles and content.")

        body = tk.Frame(self.content_frame, bg=COLOR["bg_app"])
        body.pack(fill="both", expand=True,
                  padx=PAD["lg"], pady=0)

        # ── Search bar ────────────────────────────────────────────
        bar_frame = tk.Frame(body, bg=COLOR["bg_app"])
        bar_frame.pack(fill="x", pady=(0, PAD["md"]))

        search_entry = tk.Entry(bar_frame,
                                bg=COLOR["bg_input"],
                                fg=COLOR["text_primary"],
                                insertbackground=COLOR["text_primary"],
                                font=("Helvetica Neue", 12),
                                relief="flat", bd=0,
                                highlightbackground=COLOR["border"],
                                highlightthickness=1)
        search_entry.pack(side="left", fill="x", expand=True,
                          ipady=9, padx=(0, PAD["sm"]))
        search_entry.focus()

        results_count_var = tk.StringVar(value="")

        # ── Results area ─────────────────────────────────────────
        # Wrapper holds count label + scrollable results
        results_wrapper = tk.Frame(body, bg=COLOR["bg_app"])
        results_wrapper.pack(fill="both", expand=True)

        count_lbl = tk.Label(results_wrapper,
                             textvariable=results_count_var,
                             bg=COLOR["bg_app"],
                             fg=COLOR["text_secondary"],
                             font=FONT["body"],
                             anchor="w")
        count_lbl.pack(fill="x", pady=(0, PAD["xs"]))

        scroll_area = ScrollableFrame(results_wrapper,
                                      bg=COLOR["bg_app"])
        scroll_area.pack(fill="both", expand=True)
        results_inner = scroll_area.frame

        def _do_search():
            query = search_entry.get().strip()
            if not query:
                return

            # Clear old results
            for w in results_inner.winfo_children():
                w.destroy()

            self.set_status(f"Searching for '{query}'…", "info")
            results_count_var.set("")

            try:
                rows = search_pages(query)
            except Exception as e:
                results_count_var.set(f"❌  Search error: {e}")
                self.set_status("Search failed", "error")
                return

            if not rows:
                results_count_var.set(f'No results for "{query}"')
                self.set_status("No results found", "info")
                return

            results_count_var.set(
                f"{len(rows)} result{'s' if len(rows) != 1 else ''} "
                f'for "{query}"')
            self.set_status(f"Found {len(rows)} result(s)", "ok")

            for row in rows:
                make_result_card(results_inner, {
                    "id":      row["id"],
                    "title":   row["title"],
                    "url":     row["url"],
                    "content": row["content"],
                }, show_id=True)

        # Bind Enter key + button
        search_entry.bind("<Return>", lambda _: _do_search())

        HoverButton(bar_frame,
                    text="  Search  ",
                    command=_do_search,
                    font=FONT["btn_lg"],
                    padx=20, pady=8
                    ).pack(side="left")

    # ══════════════════════════════════════════════════════════════
    #  SCREEN: VIEW ALL
    # ══════════════════════════════════════════════════════════════

    def show_view_all(self):
        self._clear_content()
        self._set_active_nav("View All")
        self.set_status("Loading saved pages…")

        self._screen_header("📄", "All Saved Pages",
                            "Every page archived in your local knowledge base.")

        body = tk.Frame(self.content_frame, bg=COLOR["bg_app"])
        body.pack(fill="both", expand=True,
                  padx=PAD["lg"], pady=0)

        # Fetch data
        try:
            pages = get_all_pages()
        except Exception as e:
            tk.Label(body, text=f"Error loading pages: {e}",
                     bg=COLOR["bg_app"], fg=COLOR["status_err"],
                     font=FONT["body"]).pack(pady=PAD["lg"])
            self.set_status("Error loading pages", "error")
            return

        count_text = (f"{len(pages)} page{'s' if len(pages) != 1 else ''} saved"
                      if pages else "No pages saved yet.")
        tk.Label(body, text=count_text,
                 bg=COLOR["bg_app"], fg=COLOR["text_secondary"],
                 font=FONT["body"], anchor="w").pack(
            fill="x", pady=(0, PAD["sm"]))

        self.set_status(f"{len(pages)} page(s) in your archive", "ok")

        if not pages:
            tk.Label(body,
                     text="Your archive is empty.\nUse 'Add URLs' to get started.",
                     bg=COLOR["bg_app"], fg=COLOR["text_muted"],
                     font=FONT["body"], justify="center").pack(
                expand=True, pady=PAD["xl"])
            return

        scroll_area = ScrollableFrame(body, bg=COLOR["bg_app"])
        scroll_area.pack(fill="both", expand=True)

        for page in pages:
            make_result_card(scroll_area.frame, {
                "id":         page["id"],
                "title":      page["title"],
                "url":        page["url"],
                "date_added": page["date_added"],
                "content":    "",
            }, show_id=True)

    # ══════════════════════════════════════════════════════════════
    #  SCREEN: DELETE PAGE
    # ══════════════════════════════════════════════════════════════

    def show_delete(self):
        self._clear_content()
        self._set_active_nav("Delete Page")
        self.set_status("Select a page to delete")

        self._screen_header("🗑", "Delete Page",
                            "Remove a saved page from your archive by its ID.")

        body = tk.Frame(self.content_frame, bg=COLOR["bg_app"])
        body.pack(fill="both", expand=True,
                  padx=PAD["lg"], pady=0)

        # ── Top: delete-by-ID form ────────────────────────────────
        form_card = tk.Frame(body, bg=COLOR["bg_card"],
                             highlightbackground=COLOR["border"],
                             highlightthickness=1)
        form_card.pack(fill="x", pady=(0, PAD["md"]))

        form_inner = tk.Frame(form_card, bg=COLOR["bg_card"])
        form_inner.pack(fill="x", padx=PAD["md"], pady=PAD["md"])

        tk.Label(form_inner, text="Page ID to delete:",
                 bg=COLOR["bg_card"], fg=COLOR["text_primary"],
                 font=FONT["subhead"]).pack(anchor="w",
                                            pady=(0, PAD["xs"]))

        id_row = tk.Frame(form_inner, bg=COLOR["bg_card"])
        id_row.pack(fill="x")

        id_entry = tk.Entry(id_row,
                            bg=COLOR["bg_input"],
                            fg=COLOR["text_primary"],
                            insertbackground=COLOR["text_primary"],
                            font=("Helvetica Neue", 12),
                            relief="flat", bd=0,
                            highlightbackground=COLOR["border"],
                            highlightthickness=1,
                            width=10)
        id_entry.pack(side="left", ipady=8, padx=(0, PAD["sm"]))
        id_entry.focus()

        feedback_var = tk.StringVar(value="")
        feedback_lbl = tk.Label(form_inner,
                                textvariable=feedback_var,
                                bg=COLOR["bg_card"],
                                fg=COLOR["status_ok"],
                                font=FONT["body"])

        def _do_delete():
            raw_id = id_entry.get().strip()
            if not raw_id:
                feedback_var.set("❌  Please enter a page ID.")
                feedback_lbl.config(fg=COLOR["status_err"])
                feedback_lbl.pack(anchor="w", pady=(PAD["xs"], 0))
                return

            try:
                page_id = int(raw_id)
            except ValueError:
                feedback_var.set("❌  ID must be a number.")
                feedback_lbl.config(fg=COLOR["status_err"])
                feedback_lbl.pack(anchor="w", pady=(PAD["xs"], 0))
                return

            # Confirm
            confirmed = messagebox.askyesno(
                "Confirm Delete",
                f"Are you sure you want to delete page ID {page_id}?\n"
                "This cannot be undone.",
                icon="warning"
            )
            if not confirmed:
                feedback_var.set("Cancelled.")
                feedback_lbl.config(fg=COLOR["status_info"])
                feedback_lbl.pack(anchor="w", pady=(PAD["xs"], 0))
                return

            success = delete_page(page_id)
            if success:
                msg = f"✔  Page ID {page_id} deleted successfully."
                feedback_lbl.config(fg=COLOR["status_ok"])
                self.set_status(f"Page {page_id} deleted", "ok")
                id_entry.delete(0, "end")
                # Refresh the list below
                _refresh_list()
            else:
                msg = f"❌  No page found with ID {page_id}."
                feedback_lbl.config(fg=COLOR["status_err"])
                self.set_status("Page not found", "error")

            feedback_var.set(msg)
            feedback_lbl.pack(anchor="w", pady=(PAD["xs"], 0))

        HoverButton(id_row, text="  Delete  ",
                    command=_do_delete,
                    bg=COLOR["danger"],
                    hover_bg=COLOR["danger_dark"],
                    font=FONT["btn_lg"],
                    padx=20, pady=8
                    ).pack(side="left")

        id_entry.bind("<Return>", lambda _: _do_delete())

        # ── Bottom: current pages list ────────────────────────────
        tk.Label(body, text="Saved pages (click an ID to populate the field):",
                 bg=COLOR["bg_app"], fg=COLOR["text_secondary"],
                 font=FONT["body"], anchor="w").pack(
            fill="x", pady=(PAD["sm"], PAD["xs"]))

        list_wrapper = tk.Frame(body, bg=COLOR["bg_app"])
        list_wrapper.pack(fill="both", expand=True)

        def _refresh_list():
            for w in list_wrapper.winfo_children():
                w.destroy()

            try:
                pages = get_all_pages()
            except Exception:
                pages = []

            if not pages:
                tk.Label(list_wrapper,
                         text="No pages saved.",
                         bg=COLOR["bg_app"], fg=COLOR["text_muted"],
                         font=FONT["body"]).pack(pady=PAD["md"])
                return

            scroll_area = ScrollableFrame(list_wrapper,
                                          bg=COLOR["bg_app"])
            scroll_area.pack(fill="both", expand=True)

            for page in pages:
                row_frame = tk.Frame(scroll_area.frame,
                                     bg=COLOR["bg_card"],
                                     highlightbackground=COLOR["border"],
                                     highlightthickness=1,
                                     cursor="hand2")
                row_frame.pack(fill="x", pady=(0, 4))

                inner = tk.Frame(row_frame, bg=COLOR["bg_card"])
                inner.pack(fill="x", padx=PAD["md"], pady=6)

                id_lbl = tk.Label(inner,
                                  text=f" #{page['id']} ",
                                  bg=COLOR["danger"],
                                  fg=COLOR["text_white"],
                                  font=FONT["body_sm"],
                                  cursor="hand2")
                id_lbl.pack(side="left", padx=(0, PAD["sm"]))

                tk.Label(inner,
                         text=(page["title"] or page["url"] or "")[:70],
                         bg=COLOR["bg_card"], fg=COLOR["text_primary"],
                         font=FONT["body"], anchor="w"
                         ).pack(side="left", fill="x", expand=True)

                date_str = str(page["date_added"])[:16]
                tk.Label(inner, text=date_str,
                         bg=COLOR["bg_card"], fg=COLOR["text_muted"],
                         font=FONT["body_sm"]
                         ).pack(side="right")

                # Clicking the row pre-fills the ID field
                pid = str(page["id"])

                def _fill(event, p=pid):
                    id_entry.delete(0, "end")
                    id_entry.insert(0, p)

                for widget in [row_frame, inner, id_lbl]:
                    widget.bind("<Button-1>", _fill)

        _refresh_list()


# ══════════════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    app = App()
    app.mainloop()
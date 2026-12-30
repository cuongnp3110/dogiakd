"""Hệ giao diện dùng chung: màu, font, style ttk và các khối UI tái sử dụng.

Gọi init_dpi() trước khi tạo tk.Tk(), rồi init(root) trước khi build các tab.
Mọi kích thước pixel đi qua px() để đúng tỉ lệ trên màn hình scale 125% / 150%.
"""
import math
import tkinter as tk
from tkinter import font as tkfont, ttk

# ==================== Màu ====================
BG = "#f3f6f4"             # nền cửa sổ
SURFACE = "#ffffff"        # card, header
BORDER = "#dde4e0"
FIELD_BORDER = "#c3cec8"
TEXT = "#1c2b24"
MUTED = "#5b6b63"
BRAND = "#0f7b45"          # xanh lá theo logo VMD
BRAND_HOVER = "#0b6638"
BRAND_PRESSED = "#084f2b"
DANGER = "#c0281f"
WARN_BG = "#fff4d6"
WARN_FG = "#7a4d00"

ROW_EVEN = "#ffffff"
ROW_ODD = "#f8faf9"
ROW_SELECT = "#cfe2f6"
ROW_DIFF = "#fff3c9"       # giá mới khác giá cũ
ROW_DUP = "#fbdcd9"        # trùng mã SP
ROW_DISCOUNT = "#d6f0df"   # đã áp dụng giảm thêm
ROW_SUMMARY = "#e4ebe7"

# ==================== Font ====================
FONT = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI Semibold", 10)
FONT_SMALL = ("Segoe UI", 9)
FONT_FIELD = ("Segoe UI", 11)

_scale = 1.0
_images = []  # giữ tham chiếu, nếu không Tk sẽ xoá ảnh


def px(n):
    """Đổi pixel thiết kế (96 dpi) sang pixel thật."""
    return int(round(n * _scale))


def init_dpi():
    """Báo Windows app tự xử lý DPI để chữ không bị mờ."""
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


# ==================== Vẽ ảnh bo góc (khử răng cưa, không cần Pillow) ====================
def _rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def _mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def _clamp(v):
    return max(0.0, min(1.0, v))


def _to_image(rows):
    img = tk.PhotoImage(width=len(rows[0]), height=len(rows))
    img.put(" ".join(
        "{" + " ".join("#%02x%02x%02x" % tuple(int(round(v)) for v in p) for p in row) + "}"
        for row in rows))
    _images.append(img)
    return img


def _round_image(fill, border, outer, radius=6, width=1.0, center=16):
    """Ảnh hình chữ nhật bo góc để ttk kéo giãn theo kiểu 9 mảnh."""
    r, bw = px(radius), max(1.0, width * _scale)
    size = 2 * (r + 1) + center
    fill, border, outer = _rgb(fill), _rgb(border), _rgb(outer)
    half = size / 2

    def pixel(x, y):
        qx = abs(x + .5 - half) - (half - r)
        qy = abs(y + .5 - half) - (half - r)
        dist = math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - r
        color = _mix(outer, border, _clamp(.5 - dist))
        return _mix(color, fill, _clamp(.5 - dist - bw))

    mid = [pixel(x, size // 2) for x in range(size)]
    edge = r + 1
    rows = [mid if edge <= y < size - edge else [pixel(x, y) for x in range(size)]
            for y in range(size)]
    return _to_image(rows)


def _chevron_image(color, bg):
    w, h = px(24), px(12)
    cx, top, arm, thick = w / 2 - px(2), h / 2 - 2 * _scale, 4 * _scale, .8 * _scale
    fg, bg = _rgb(color), _rgb(bg)

    def pixel(x, y):
        dx, dy = abs(x + .5 - cx), y + .5 - top
        t = max(0, min(arm, (dx + arm - dy) / 2))  # chiếu lên cạnh chéo của mũi tên
        return _mix(bg, fg, _clamp(.5 + thick - math.hypot(dx - t, dy - (arm - t))))
    return _to_image([[pixel(x, y) for x in range(w)] for y in range(h)])


# ==================== Style ====================
def init(root):
    global _scale
    _scale = max(1.0, root.winfo_fpixels("1i") / 96)
    root.configure(bg=BG)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=SURFACE, foreground=TEXT, font=FONT)
    edge = px(6) + 1

    def element(name, default, *states, pad=0):
        style.element_create(name, "image", default, *states, border=edge, padding=pad, sticky="nswe")

    # ---- Card ----
    element("Card.border", _round_image(SURFACE, BORDER, BG, center=64))
    style.layout("Card.TFrame", [("Card.border", {"sticky": "nswe"})])

    # ---- Nút ----
    def button(name, fg, normal, hover, pressed, disabled, focus_border, disabled_fg):
        def img(pair, w=1.0):
            return _round_image(pair[0], pair[1], SURFACE, width=w)
        element(f"{name}.border", img(normal),
                ("disabled", img(disabled)), ("pressed", img(pressed)),
                ("focus", img((hover[0], focus_border), 2.0)), ("active", img(hover)))
        style.layout(f"{name}.TButton", [(f"{name}.border", {"sticky": "nswe", "children": [
            ("Button.padding", {"sticky": "nswe", "children": [
                ("Button.label", {"sticky": "nswe"})]})]})])
        style.configure(f"{name}.TButton", foreground=fg, font=FONT_BOLD, anchor=tk.CENTER,
                        padding=(px(16), px(7)))
        style.map(f"{name}.TButton", foreground=[("disabled", disabled_fg)])
        # Màu nền chữ phải khớp nền ảnh
        style.map(f"{name}.TButton", background=[
            ("disabled", disabled[0]), ("pressed", pressed[0]),
            ("focus", hover[0]), ("active", hover[0]), ("!disabled", normal[0])])

    off = ("#ecefec", "#e0e6e2")
    button("Primary", "#ffffff", (BRAND, BRAND), (BRAND_HOVER, BRAND_HOVER),
           (BRAND_PRESSED, BRAND_PRESSED), ("#9fc4b0", "#9fc4b0"), "#063d21", "#ffffff")
    button("Secondary", TEXT, (SURFACE, FIELD_BORDER), ("#eef3f0", "#a9b8b0"),
           ("#e0e8e3", "#a9b8b0"), off, BRAND, "#93a099")
    button("Danger", DANGER, (SURFACE, "#e6bab6"), ("#fdf0ef", "#d98c86"),
           ("#fadfdd", "#d98c86"), off, DANGER, "#93a099")

    # ---- Tab điều hướng ----
    style.layout("Nav.TButton", [("Button.padding", {"sticky": "nswe", "children": [
        ("Button.label", {"sticky": "nswe"})]})])
    style.configure("Nav.TButton", font=FONT_BOLD, foreground=MUTED, background=SURFACE,
                    padding=(px(14), px(9)))
    style.map("Nav.TButton", foreground=[("selected", BRAND), ("focus", TEXT), ("active", TEXT)],
              background=[("active", SURFACE)])

    # ---- Ô nhập & combobox ----
    element("Field.border", _round_image(SURFACE, FIELD_BORDER, SURFACE),
            ("focus", _round_image(SURFACE, BRAND, SURFACE, width=2.0)),
            ("active", _round_image(SURFACE, "#94a69c", SURFACE)), pad=2)
    style.element_create("Field.chevron", "image", _chevron_image(MUTED, SURFACE), sticky="")
    style.layout("TEntry", [("Field.border", {"sticky": "nswe", "children": [
        ("Entry.padding", {"sticky": "nswe", "children": [
            ("Entry.textarea", {"sticky": "nswe"})]})]})])
    style.layout("TCombobox", [("Field.border", {"sticky": "nswe", "children": [
        ("Field.chevron", {"side": "right", "sticky": ""}),
        ("Combobox.padding", {"expand": "1", "sticky": "nswe", "children": [
            ("Combobox.textarea", {"sticky": "nswe"})]})]})])
    for name in ("TEntry", "TCombobox"):
        style.configure(name, foreground=TEXT, insertcolor=TEXT, padding=(px(8), px(5)),
                        selectbackground=ROW_SELECT, selectforeground=TEXT, fieldbackground=SURFACE)
    style.map("TCombobox", selectbackground=[("readonly", SURFACE)],
              selectforeground=[("readonly", TEXT)], fieldbackground=[("readonly", SURFACE)])
    for opt, val in (("font", FONT_FIELD), ("background", SURFACE), ("foreground", TEXT),
                     ("selectBackground", BRAND), ("selectForeground", "#ffffff")):
        root.option_add(f"*TCombobox*Listbox.{opt}", val)

    # ---- Bảng ----
    style.layout("Custom.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    style.configure("Custom.Treeview", background=SURFACE, fieldbackground=SURFACE, foreground=TEXT,
                    font=FONT, rowheight=px(32), borderwidth=0)
    style.map("Custom.Treeview", background=[("selected", ROW_SELECT)], foreground=[("selected", TEXT)])
    style.configure("Custom.Treeview.Cell", padding=(px(8), 0))
    style.configure("Custom.Treeview.Heading", background="#edf2ef", foreground=MUTED,
                    font=("Segoe UI Semibold", 9), relief=tk.FLAT, borderwidth=0, padding=(px(8) + 4, px(8)))  # +4: Tk tự thêm lề 4px cho ô dữ liệu
    style.map("Custom.Treeview.Heading", background=[("active", "#e2eae5")])

    # ---- Thanh cuộn mảnh (ẩn thanh trượt khi không cần cuộn) ----
    thumb = [_round_image(c, SURFACE, SURFACE, radius=4, width=2.0, center=4)
             for c in ("#c0cbc5", SURFACE, "#8fa097")]
    for axis, sticky in (("Vertical", "ns"), ("Horizontal", "ew")):
        el = f"Slim.{axis}.Scrollbar.thumb"
        style.element_create(el, "image", thumb[0], ("disabled", thumb[1]), ("active", thumb[2]),
                             border=px(4) + 1, sticky="nswe")
        style.layout(f"Slim.{axis}.TScrollbar", [(f"{axis}.Scrollbar.trough", {
            "sticky": sticky, "children": [(el, {"expand": "1", "sticky": "nswe"})]})])
        style.configure(f"Slim.{axis}.TScrollbar", troughcolor=SURFACE, background=SURFACE,
                        bordercolor=SURFACE, lightcolor=SURFACE, darkcolor=SURFACE,
                        borderwidth=0, relief=tk.FLAT)

    style.configure("Brand.Horizontal.TProgressbar", background=BRAND, troughcolor="#e2eae5",
                    bordercolor="#e2eae5", lightcolor=BRAND, darkcolor=BRAND,
                    borderwidth=0, thickness=px(6))


# ==================== Khối UI ====================
def button(parent, text, command, kind="Secondary"):
    """kind: Primary (hành động chính), Secondary, Danger."""
    return ttk.Button(parent, text=text, command=command, style=f"{kind}.TButton", cursor="hand2")


def label(parent, text="", fg=TEXT, font=FONT, **kw):
    return tk.Label(parent, text=text, font=font, fg=fg, bg=parent.cget("bg"), anchor=tk.W,
                    bd=0, padx=0, pady=0, **kw)


def form_card(parent):
    """Card chứa form ở đầu tab. Trả về (hàng nhập liệu, vùng thông tin bên dưới)."""
    card = ttk.Frame(parent, style="Card.TFrame", padding=px(16))
    card.pack(fill=tk.X, padx=px(16), pady=(px(16), 0))
    row = tk.Frame(card, bg=SURFACE)
    row.pack(fill=tk.X)
    info = tk.Frame(card, bg=SURFACE)
    info.pack(fill=tk.X)
    return row, info


def field(row, text, gap=12):
    """Một ô trong form: nhãn ở trên, widget nhập do nơi gọi pack vào khung trả về."""
    f = tk.Frame(row, bg=SURFACE)
    f.pack(side=tk.LEFT, anchor=tk.S, padx=(0, px(gap)))
    label(f, text, fg=MUTED, font=FONT_SMALL).pack(fill=tk.X, pady=(0, px(4)))
    return f


def separator(row):
    tk.Frame(row, bg=BORDER, width=1).pack(side=tk.LEFT, fill=tk.Y, padx=(px(8), px(20)))


class InfoStrip(tk.Frame):
    """Lưới "nhãn / giá trị" kèm dòng cảnh báo. Tự thu gọn khi không có dữ liệu."""

    def __init__(self, parent, columns=4):
        super().__init__(parent, bg=SURFACE)
        self.columns = columns
        self.values = []
        self.bind("<Configure>", self._wrap)

    def show(self, pairs, warning=""):
        for w in self.winfo_children():
            w.destroy()
        self.values = []
        pairs = [(k, str(v)) for k, v in pairs if v not in ("", None)]
        if not pairs and not warning:
            self.pack_forget()
            self.master.configure(height=1)  # Tk không tự co khung khi con cuối bị gỡ
            return
        self.pack(fill=tk.X, pady=(px(14), 0))
        tk.Frame(self, bg=BORDER, height=1).grid(row=0, column=0, columnspan=self.columns, sticky="ew")
        for c in range(self.columns):
            self.columnconfigure(c, weight=1, uniform="info")
        for i, (key, val) in enumerate(pairs):
            cell = tk.Frame(self, bg=SURFACE)
            cell.grid(row=1 + i // self.columns, column=i % self.columns, sticky="new",
                      padx=(0, px(16)), pady=(px(10), 0))
            label(cell, key, fg=MUTED, font=FONT_SMALL).pack(fill=tk.X)
            v = label(cell, val, font=FONT_BOLD, justify=tk.LEFT)
            v.pack(fill=tk.X)
            self.values.append(v)
        if warning:
            tk.Label(self, text=warning, font=FONT, bg=WARN_BG, fg=WARN_FG, anchor=tk.W, justify=tk.LEFT,
                     padx=px(12), pady=px(7)).grid(
                row=99, column=0, columnspan=self.columns, sticky="ew", pady=(px(12), 0))
        self._wrap()

    def _wrap(self, event=None):
        width = self.winfo_width() // self.columns - px(20)
        if width > px(60):
            for v in self.values:
                v.configure(wraplength=width)


def split_message(message):
    """Tách "A: 1 | B: 2" từ API thành các cặp nhãn / giá trị."""
    pairs = []
    for part in (message or "").split("|"):
        part = part.strip()
        if part:
            key, sep, val = part.partition(":")
            pairs.append((key.strip(), val.strip() or "-") if sep else ("Ghi chú", part))
    return pairs


def first_warning(warnings):
    if not warnings:
        return ""
    return str(warnings[0]) if isinstance(warnings, list) else str(warnings)


class Table(ttk.Treeview):
    """Treeview biết tự hiện lời nhắc khi trống, đếm số dòng đang chọn và chia độ rộng cột theo nội dung."""

    FILLER = "_fill"  # cột trống cuối bảng, nhận phần dư trên màn hình rộng
    MAX_GAP = 240     # khoảng trống tối đa thêm vào giữa 2 cột (pixel thiết kế)

    def __init__(self, parent, columns, count_label, empty_text, code_column, **kw):
        super().__init__(parent, columns=[c[0] for c in columns] + [self.FILLER], show="headings",
                         style="Custom.Treeview", selectmode="extended", **kw)
        self._count = count_label
        self._code = code_column
        self._pending = None
        self._dirty = True
        self._group = [self]
        self._text_width = {}
        self._fonts = (tkfont.Font(self, font=FONT), tkfont.Font(self, font=("Segoe UI Semibold", 9)))
        self._specs = {c[0]: c for c in columns}
        for cid, text, width, anchor, stretch in columns:
            self.heading(cid, text=text, anchor=anchor)
            self.column(cid, width=px(width), minwidth=px(30), anchor=anchor, stretch=False)
        self.column(self.FILLER, width=0, minwidth=0, stretch=False)
        self.tag_configure("odd", background=ROW_ODD)
        self.tag_configure("even", background=ROW_EVEN)
        self._empty = tk.Label(self, text=empty_text, font=FONT, bg=SURFACE, fg=MUTED, justify=tk.CENTER)
        self.bind("<<TreeviewSelect>>", self._schedule)
        self.bind("<Configure>", self._fit)
        self._refresh()

    def insert(self, *args, **kw):
        self._dirty = True
        self._schedule()
        return super().insert(*args, **kw)

    def delete(self, *items):
        self._dirty = True
        self._schedule()
        super().delete(*items)

    def item(self, item, option=None, **kw):
        if "values" in kw:
            self._dirty = True
            self._schedule()
        return super().item(item, option, **kw)

    def align_with(self, other):
        """Dùng chung độ rộng cột với bảng khác để 2 bảng thẳng hàng nhau."""
        self._group = other._group = [other, self]

    def _measure(self):
        body, head = self._fonts
        rows = [self.item(i, "values") for i in self.get_children()]
        for k, (cid, text, *_rest) in enumerate(self._specs.values()):
            # Chỉ đo vài chuỗi dài nhất cho nhanh
            longest = sorted({str(r[k]) for r in rows if k < len(r)}, key=len, reverse=True)[:8]
            self._text_width[cid] = max([head.measure(text)] + [body.measure(s) for s in longest])

    def _fit(self, event=None):
        """Cột vừa nội dung, phần dư chia đều vào khoảng cách giữa các cột."""
        total = self.winfo_width()
        if total <= 1 or not self._text_width:
            return
        shown = [c for c in self["displaycolumns"] if c not in ("#all", self.FILLER)] or list(self._specs)
        pad = 2 * (px(8) + 4) + px(4)
        width = {c: max(t._text_width.get(c, 0) for t in self._group) + pad for c in shown}
        spare = total - sum(width.values())
        if spare < 0:
            # Màn hình hẹp: thu các cột co giãn được, còn thiếu thì cuộn ngang
            for c in shown:
                if self._specs[c][4]:
                    cut = min(-spare, max(0, width[c] - px(120)))
                    width[c] -= cut
                    spare += cut
        else:
            # Khoảng cách nằm bên phải cột canh trái hoặc bên trái cột canh phải
            takers = []
            for c, nxt in zip(shown, shown[1:] + [None]):
                if self._specs[c][3] == tk.W:
                    takers.append(c)
                elif nxt and self._specs[nxt][3] == tk.E:
                    takers.append(nxt)
            extra = min(spare // max(1, len(takers)), px(self.MAX_GAP))
            for c in takers:
                width[c] += extra
        for c in shown:
            self.column(c, width=width[c])
        self.column(self.FILLER, width=max(0, total - sum(width.values())))

    def _schedule(self, event=None):
        if self._pending is None:
            self._pending = self.after_idle(self._refresh)

    def _refresh(self):
        self._pending = None
        if self._dirty:
            self._dirty = False
            self._measure()
            for table in self._group:
                table._fit()
        # Dòng tổng cộng không có mã SP nên không tính
        def products(ids):
            return sum(1 for i in ids if str(self.set(i, self._code)).strip())
        total = products(self.get_children())
        if total:
            self._empty.place_forget()
            chosen = products(self.selection())
            self._count.config(text=f"Đã chọn {chosen}/{total} dòng" if chosen else f"{total} dòng, chưa chọn dòng nào",
                               fg=BRAND if chosen else MUTED, font=FONT_BOLD if chosen else FONT)
        else:
            self._empty.place(relx=.5, rely=.5, anchor=tk.CENTER)
            self._count.config(text="")


class TableCard(ttk.Frame):
    """Card gồm tiêu đề, số dòng đang chọn, bảng và thanh cuộn.

    columns: danh sách (id, tiêu đề, độ rộng ban đầu, canh lề, được thu hẹp khi thiếu chỗ).
    """

    def __init__(self, parent, title, columns, empty_text, height=14, legend=(), code_column="masp"):
        super().__init__(parent, style="Card.TFrame", padding=(px(1), px(6), px(1), px(6)))
        self.head = tk.Frame(self, bg=SURFACE)
        self.head.pack(fill=tk.X, padx=px(15), pady=(px(4), px(8)))
        self.title = label(self.head, title, font=("Segoe UI Semibold", 11))
        self.title.pack(side=tk.LEFT)
        for color, text in legend:
            tk.Frame(self.head, bg=color, width=px(14), height=px(14), highlightthickness=1,
                     highlightbackground=FIELD_BORDER).pack(side=tk.LEFT, padx=(px(18), px(6)))
            label(self.head, text, fg=MUTED, font=FONT_SMALL).pack(side=tk.LEFT)
        count = label(self.head, fg=MUTED)
        count.pack(side=tk.RIGHT)

        body = tk.Frame(self, bg=SURFACE)
        body.pack(fill=tk.BOTH, expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        self.tree = Table(body, columns, count, empty_text, code_column, height=height)
        ys = ttk.Scrollbar(body, orient=tk.VERTICAL, command=self.tree.yview, style="Slim.Vertical.TScrollbar")
        xs = ttk.Scrollbar(body, orient=tk.HORIZONTAL, command=self.tree.xview, style="Slim.Horizontal.TScrollbar")
        self.tree.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        ys.grid(row=0, column=1, sticky="ns")
        xs.grid(row=1, column=0, sticky="ew")


class StatusLabel(tk.Label):
    """Dòng trạng thái: đỏ khi lỗi, xanh khi hoàn tất."""

    def configure(self, cnf=None, **kw):
        if "text" in kw:
            text = kw["text"] = str(kw["text"]).strip()
            kw.setdefault("fg", DANGER if text.startswith("Lỗi") else
                          BRAND if text.startswith("Hoàn tất") else MUTED)
        return super().configure(cnf, **kw)

    config = configure


def status_bar(parent, text="", hint="Ctrl+A chọn tất cả   ·   Ctrl+C copy mã SP   ·   Ctrl+V chọn theo mã đã copy"):
    """Pack trước bảng (side=BOTTOM) để không bị đẩy khuất khi cửa sổ thấp."""
    bar = tk.Frame(parent, bg=BG)
    bar.pack(side=tk.BOTTOM, fill=tk.X, padx=px(20), pady=(px(8), px(12)))
    label(bar, hint, fg=MUTED, font=FONT_SMALL).pack(side=tk.RIGHT)
    lbl = StatusLabel(bar, text=text, font=FONT_SMALL, bg=BG, fg=MUTED, anchor=tk.W)
    lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)
    return lbl


class Loading:
    """Hộp "đang tải" nổi giữa tab."""

    def __init__(self, parent):
        self.parent = parent
        self.box = None

    def show(self, msg="Đang tải dữ liệu"):
        self.hide()
        self.box = ttk.Frame(self.parent, style="Card.TFrame", padding=(px(28), px(18)))
        tk.Label(self.box, text=msg, font=FONT_BOLD, bg=SURFACE, fg=TEXT).pack(pady=(0, px(12)))
        bar = ttk.Progressbar(self.box, mode="indeterminate", length=px(240),
                              style="Brand.Horizontal.TProgressbar")
        bar.pack()
        bar.start(12)
        self.box.place(relx=.5, rely=.58, anchor=tk.CENTER)
        self.box.lift()

    def hide(self):
        if self.box:
            self.box.destroy()
            self.box = None


def center_on(win, root, w, h):
    win.geometry(f"{w}x{h}+{root.winfo_x() + (root.winfo_width() - w) // 2}"
                 f"+{root.winfo_y() + (root.winfo_height() - h) // 2}")

"""Tab A: Đổ giá trang trại"""
import tkinter as tk
from tkinter import ttk, messagebox
import threading
from types import SimpleNamespace

from helper import ui
from helper.functions import (
    CHI_NHANH_MAP,
    get_customer_completions, fetch_prices_from_api,
    _get_or_create_sap_session, reset_sap_session,
    bind_tree_shortcuts,
)


# ==================== Autocomplete Entry ====================
class AutocompleteEntry(ttk.Entry):
    def __init__(self, master, completions, on_select_callback=None, **kwargs):
        super().__init__(master, **kwargs)
        self.completions = completions
        self.on_select_callback = on_select_callback
        self.lb = None
        self._hide_id = None
        self.bind("<KeyRelease>", self._on_key)
        self.bind("<FocusOut>", self._schedule_hide)
        self.bind("<Escape>", self._hide)

    def _on_key(self, event):
        if event.keysym == "Return":
            self._on_enter()
            return "break"
        if event.keysym in ("Down", "Up", "Escape"):
            if event.keysym == "Down" and self.lb:
                self.lb.focus_set()
                if self.lb.size() > 0:
                    self.lb.selection_set(0)
            return
        self._update_list()

    def _on_enter(self):
        """Enter: nếu chỉ 1 kết quả suggest → chọn luôn, nhiều hơn 1 → báo user."""
        text = self.get().strip().upper()
        if not text:
            return
        self._hide()
        matches = [c for c in self.completions if text in c.upper()]
        if len(matches) == 1:
            code = matches[0].split(" - ")[0].strip()
            self.delete(0, tk.END)
            self.insert(0, code)
            self.icursor(tk.END)
            if self.on_select_callback:
                self.on_select_callback(code)
        elif len(matches) > 1:
            self._update_list()
        else:
            if self.on_select_callback:
                self.on_select_callback(text)

    def _update_list(self):
        text = self.get().strip().upper()
        if not text:
            self._hide()
            return
        matches = [c for c in self.completions if text in c.upper()][:15]
        if not matches:
            self._hide()
            return
        if self.lb:
            self.lb.destroy()
        self.lb = tk.Listbox(
            self.winfo_toplevel(), font=ui.FONT, height=min(len(matches), 8),
            bg=ui.SURFACE, fg=ui.TEXT, selectbackground=ui.BRAND,
            selectforeground="white", bd=0, relief=tk.FLAT, activestyle="none",
            highlightthickness=1, highlightbackground=ui.FIELD_BORDER,
            highlightcolor=ui.FIELD_BORDER, exportselection=False
        )
        for m in matches:
            self.lb.insert(tk.END, f"  {m}")
        x = self.winfo_rootx() - self.winfo_toplevel().winfo_rootx()
        y = self.winfo_rooty() - self.winfo_toplevel().winfo_rooty() + self.winfo_height() + ui.px(2)
        w = max(self.winfo_width(), ui.px(420))
        self.lb.place(x=x, y=y, width=w)
        self.lb.lift()
        self.lb.bind("<ButtonRelease-1>", self._on_select)
        self.lb.bind("<Return>", self._on_select)
        self.lb.bind("<Escape>", self._hide)
        self.lb.bind("<FocusOut>", self._hide)

    def _on_select(self, event=None):
        if self._hide_id:
            self.after_cancel(self._hide_id)
            self._hide_id = None
        if self.lb and self.lb.curselection():
            val = self.lb.get(self.lb.curselection())
            code = val.split(" - ")[0].strip()
            self.delete(0, tk.END)
            self.insert(0, code)
            self._hide()
            self.focus_set()
            self.icursor(tk.END)
            if self.on_select_callback:
                self.on_select_callback(code)

    def _schedule_hide(self, event=None):
        if self._hide_id:
            self.after_cancel(self._hide_id)
        self._hide_id = self.after(150, self._hide)

    def _hide(self, event=None):
        if self._hide_id:
            self.after_cancel(self._hide_id)
            self._hide_id = None
        if self.lb:
            self.lb.destroy()
            self.lb = None


# ==================== Build Tab A ====================
def build(root, frame_a):
    """Tạo toàn bộ UI và logic cho Tab A. Trả về namespace chứa widgets cần thiết."""

    CURRENT_DATA = []

    loading = ui.Loading(frame_a)
    show_loading, hide_loading = loading.show, loading.hide

    # ---- Logic functions ----
    def on_customer_selected(customer_code):
        nonlocal CURRENT_DATA
        masp_filter = entry_masp.get().strip().upper()
        for row in tree.get_children():
            tree.delete(row)
        if not customer_code:
            CURRENT_DATA = []
            lbl_status.config(text="")
            return
        api_code = customer_code.lstrip("0") or customer_code
        chinhanh_code = CHI_NHANH_MAP.get(cmb_chinhanh.get(), "2001")
        lbl_status.config(text="  Đang tải dữ liệu...")
        show_loading("Đang tải giá sản phẩm")
        root.update_idletasks()

        def _fetch():
            nonlocal CURRENT_DATA
            products, cust_name, error = fetch_prices_from_api(api_code, chinhanh_code)
            if error:
                root.after(0, lambda: hide_loading())
                root.after(0, lambda: lbl_status.config(text=f"  Lỗi: {error}"))
                CURRENT_DATA = []
                return
            CURRENT_DATA = products
            results = products
            if masp_filter:
                results = [r for r in results if masp_filter in r["masp"].upper()]
            root.after(0, lambda: hide_loading())
            root.after(0, lambda: _show_results(results, cust_name))
        threading.Thread(target=_fetch, daemon=True).start()

    def _show_results(results, cust_name=""):
        for row in tree.get_children():
            tree.delete(row)
        for i, item in enumerate(results, start=1):
            gia_fmt = f"{item['gia']:,.0f}"
            tag = "even" if i % 2 == 0 else "odd"
            tree.insert("", tk.END, values=(i, item["makh"], item["masp"], item.get("tensp", ""), gia_fmt, item.get("ghi_chu", "")), tags=(tag,))
        name_txt = f" - {cust_name}" if cust_name else ""
        lbl_status.config(text=f"  Tìm thấy {len(results)} sản phẩm{name_txt}")

    def filter_local(event=None):
        masp_filter = entry_masp.get().strip().upper()
        results = CURRENT_DATA
        if masp_filter:
            results = [r for r in results if masp_filter in r["masp"].upper()]
        _show_results(results)

    def do_update_price():
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("Chưa chọn dòng", "Vui lòng chọn ít nhất một dòng trong bảng để đổ giá.")
            return
        items = []
        for sel in selected:
            values = tree.item(sel, "values")
            items.append({
                "makh": values[1], "masp": values[2], "tensp": values[3],
                "gia": values[4].replace(",", ""), "gia_fmt": values[4], "ngaykt": "", "ghi_chu": values[5],
            })
        count = len(items)
        MAX_SHOW = 10
        detail_lines = [f"  {i+1}. KH: {it['makh']}  |  SP: {it['masp']}  |  Giá: {it['gia_fmt']}" for i, it in enumerate(items[:MAX_SHOW])]
        if count > MAX_SHOW:
            detail_lines.append(f"  ... và {count - MAX_SHOW} dòng nữa")
        detail = "\n".join(detail_lines)
        confirm = messagebox.askyesno("Xác nhận đổ giá", f"Bạn có chắc muốn đổ giá {count} dòng vào SAP?\n\n{detail}")
        if not confirm:
            return
        btn_update.config(state=tk.DISABLED, text="Đang xử lý...")
        lbl_status.config(text=f"Đang xử lý {count} dòng...")
        root.update_idletasks()

        def _run():
            try:
                from helper.vk11 import updateMaterial
                session = _get_or_create_sap_session()
                print(session)
                if session == "MAX_SESSIONS":
                    root.after(0, lambda: messagebox.showwarning("Quá giới hạn session",
                        "Số session SAP đã đạt giới hạn tối đa.\n\nVui lòng đóng bớt các cửa sổ SAP đang mở rồi thử lại."))
                    return
                if session is None:
                    root.after(0, lambda: messagebox.showerror("Lỗi", "Không thể kết nối SAP. Kiểm tra lại cấu hình."))
                    return
                from collections import defaultdict
                grouped = defaultdict(list)
                for it in items:
                    grouped[it["makh"]].append({"masp": it["masp"], "gia": it["gia"], "ngaykt": it.get("ngaykt", "")})
                success = 0
                errors = []
                total = len(items)
                processed = 0
                for makh, mat_list in grouped.items():
                    root.after(0, lambda mk=makh: lbl_status.config(text=f" Đang xử lý KH {mk} ({len(mat_list)} SP)..."))
                    vkorg = CHI_NHANH_MAP.get(cmb_chinhanh.get(), "2001")
                    results = updateMaterial(session, makh, mat_list, vkorg)
                    for r in results:
                        processed += 1
                        if r["status"] == "ok":
                            success += 1
                        else:
                            errors.append(f"{makh}/{r['masp']}: {r['msg']}")
                        root.after(0, lambda p=processed: lbl_status.config(text=f"  Đã xử lý {p}/{total}..."))
                msg = f"Thành công: {success}/{count}"
                if errors:
                    unique_msgs = set()
                    for e in errors:
                        if "| SAP: " in e:
                            unique_msgs.add(e.split("| SAP: ")[-1])
                        else:
                            unique_msgs.add(e.split(": ", 1)[-1] if ": " in e else e)
                    if len(unique_msgs) == 1:
                        msg += f"\n\nLỗi ({len(errors)} SP): {unique_msgs.pop()}"
                    else:
                        msg += f"\n\nLỗi ({len(errors)}):\n" + "\n".join(errors)
                    root.after(0, lambda m=msg: messagebox.showwarning("Kết quả", m))
                root.after(0, lambda: lbl_status.config(text=f"  Hoàn tất: {success}/{count} thành công"))
            except Exception as ex:
                reset_sap_session()
                root.after(0, lambda e=ex: messagebox.showerror("Lỗi", f"Đổ giá thất bại:\n{e}"))
                root.after(0, lambda e=ex: lbl_status.config(text=f"  Lỗi: {e}"))
            finally:
                root.after(0, lambda: btn_update.config(state=tk.NORMAL, text="Đổ giá SAP"))
        threading.Thread(target=_run, daemon=True).start()

    # ---- UI: Form ----
    form, _ = ui.form_card(frame_a)

    cmb_chinhanh = ttk.Combobox(
        ui.field(form, "Chi nhánh"), values=list(CHI_NHANH_MAP.keys()), width=22,
        font=ui.FONT_FIELD, state="readonly")
    cmb_chinhanh.current(0)
    cmb_chinhanh.pack()

    def _on_chinhanh_change(event=None):
        chinhanh_code = CHI_NHANH_MAP.get(cmb_chinhanh.get(), "")
        entry_makh.completions = get_customer_completions(chinhanh_code)
        makh = entry_makh.get().strip()
        if makh:
            on_customer_selected(makh)
    cmb_chinhanh.bind("<<ComboboxSelected>>", _on_chinhanh_change)

    _default_sale_org = CHI_NHANH_MAP.get(list(CHI_NHANH_MAP.keys())[0], "")

    entry_makh = AutocompleteEntry(
        ui.field(form, "Mã hoặc tên khách hàng", gap=8),
        completions=get_customer_completions(_default_sale_org),
        on_select_callback=on_customer_selected, width=26, font=ui.FONT_FIELD)
    entry_makh.pack()

    def _search():
        entry_makh.focus_set()
        entry_makh._on_enter()
    ui.button(form, "Xem giá", _search).pack(side=tk.LEFT, anchor=tk.S)
    ui.separator(form)

    entry_masp = ttk.Entry(ui.field(form, "Lọc theo mã SP"), width=18, font=ui.FONT_FIELD)
    entry_masp.pack()
    entry_masp.bind("<KeyRelease>", filter_local)

    btn_update = ui.button(form, "Đổ giá SAP", do_update_price, "Primary")
    btn_update.pack(side=tk.RIGHT, anchor=tk.S)

    # ---- Dòng trạng thái ----
    lbl_status = ui.status_bar(frame_a)

    # ---- UI: Bảng dữ liệu ----
    card_table = ui.TableCard(frame_a, "Bảng giá khách hàng", [
        ("stt", "STT", 60, tk.CENTER, False),
        ("makh", "Mã KH", 130, tk.W, False),
        ("masp", "Mã SP", 130, tk.W, False),
        ("tensp", "Tên SP", 380, tk.W, True),
        ("gia", "Giá (VNĐ)", 140, tk.E, False),
        ("ghi_chu", "Ghi chú", 240, tk.W, True),
    ], empty_text="Nhập mã hoặc tên khách hàng rồi nhấn Enter để xem bảng giá")
    card_table.pack(fill=tk.BOTH, expand=True, padx=ui.px(16), pady=(ui.px(12), 0))
    tree = card_table.tree

    # ---- Bindings ----
    paste_and_select = bind_tree_shortcuts(root, tree, masp_col_index=2, lbl_status=lbl_status)

    def tree_enter(event):
        if tree.selection():
            do_update_price()
        return "break"
    tree.bind("<Return>", tree_enter)

    # ---- Return namespace ----
    return SimpleNamespace(
        entry_makh=entry_makh,
        entry_masp=entry_masp,
        cmb_chinhanh=cmb_chinhanh,
        tree=tree,
        lbl_status=lbl_status,
        paste_and_select=paste_and_select,
        show_loading=show_loading,
        hide_loading=hide_loading,
    )

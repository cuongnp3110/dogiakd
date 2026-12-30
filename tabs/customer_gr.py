"""Tab C: Đổ giá nhóm KH"""
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import threading
import os
from types import SimpleNamespace

from helper import ui
from helper.functions import (
    CUSTOMER_GROUP_MAP,
    _get_or_create_sap_session, reset_sap_session,
    bind_tree_shortcuts,
)


def build(root, frame_c):
    """Tạo toàn bộ UI và logic cho Tab C. Trả về namespace chứa widgets cần thiết."""

    CURRENT_DATA_C = []

    loading = ui.Loading(frame_c)
    show_loading_c, hide_loading_c = loading.show, loading.hide

    # ---- Logic functions ----
    def download_template_c():
        """Tạo và lưu file Excel template mẫu."""
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        except ImportError:
            messagebox.showerror(
                "Thiếu thư viện",
                "Cần cài đặt thư viện openpyxl.\n\nChạy lệnh: pip install openpyxl")
            return
        try:
            save_path = filedialog.asksaveasfilename(
                parent=root, title="Lưu file template",
                defaultextension=".xlsx",
                filetypes=[("Excel files", "*.xlsx")],
                initialfile="template_do_gia_nhom_kh.xlsx",
                initialdir=os.path.join(os.path.expanduser("~"), "Desktop"),
            )
            if not save_path:
                return
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "DuLieu"
            header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
            header_fill = PatternFill(start_color="1E3A5F", end_color="1E3A5F", fill_type="solid")
            header_align = Alignment(horizontal="center", vertical="center")
            thin_border = Border(
                left=Side(style="thin"), right=Side(style="thin"),
                top=Side(style="thin"), bottom=Side(style="thin"),
            )
            headers = ["Mã SP", "Giá"]
            for col_idx, h in enumerate(headers, start=1):
                cell = ws.cell(row=1, column=col_idx, value=h)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = header_align
                cell.border = thin_border
            sample_data = [("100001", 50000), ("100002", 75000), ("100003", 120000)]
            data_font = Font(name="Segoe UI", size=11)
            for row_idx, (masp, gia) in enumerate(sample_data, start=2):
                c1 = ws.cell(row=row_idx, column=1, value=masp)
                c1.font = data_font
                c1.border = thin_border
                c1.alignment = Alignment(horizontal="center")
                c2 = ws.cell(row=row_idx, column=2, value=gia)
                c2.font = data_font
                c2.border = thin_border
                c2.number_format = "#,##0"
            ws.column_dimensions["A"].width = 20
            ws.column_dimensions["B"].width = 20
            wb.save(save_path)
            lbl_status_c.config(text=f"  Đã lưu template: {os.path.basename(save_path)}")
            messagebox.showinfo("Thành công", f"Đã lưu file template tại:\n{save_path}")
        except Exception as ex:
            messagebox.showerror("Lỗi", f"Không thể tạo file template:\n{ex}")

    def load_excel_file_c():
        """Mở file Excel và đọc dữ liệu mã SP + giá vào bảng."""
        try:
            import openpyxl  # noqa: F811
        except ImportError:
            messagebox.showerror(
                "Thiếu thư viện",
                "Cần cài đặt thư viện openpyxl.\n\nChạy lệnh: pip install openpyxl")
            return
        file_path = filedialog.askopenfilename(
            parent=root, title="Chọn file Excel",
            filetypes=[("Excel files", "*.xlsx *.xls")],
        )
        if not file_path:
            return
        show_loading_c("Đang đọc file Excel")
        root.update_idletasks()

        def _read():
            try:
                import openpyxl  # noqa: F811
                wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
                ws = wb.active
                data = []
                for row in ws.iter_rows(min_row=2, values_only=True):
                    if row is None or len(row) < 2:
                        continue
                    masp_raw, gia_raw = row[0], row[1]
                    if masp_raw is None or gia_raw is None:
                        continue
                    masp = str(masp_raw).strip()
                    if not masp:
                        continue
                    try:
                        gia = float(str(gia_raw).replace(",", "").strip())
                    except (ValueError, TypeError):
                        continue
                    data.append({"masp": masp, "gia": gia})
                wb.close()
                CURRENT_DATA_C.clear()
                CURRENT_DATA_C.extend(data)
                root.after(0, lambda: hide_loading_c())
                root.after(0, lambda: _show_results_c(data, file_path))
            except Exception as ex:
                CURRENT_DATA_C.clear()
                root.after(0, lambda: hide_loading_c())
                root.after(0, lambda: lbl_status_c.config(text=f"  Lỗi đọc file: {ex}"))
                root.after(0, lambda: messagebox.showerror("Lỗi", f"Không thể đọc file Excel:\n{ex}"))
        threading.Thread(target=_read, daemon=True).start()

    def _show_results_c(data, file_path=""):
        for row in tree_c.get_children():
            tree_c.delete(row)
        for i, item in enumerate(data, start=1):
            gia_fmt = f"{item['gia']:,.0f}"
            tag = "even" if i % 2 == 0 else "odd"
            tree_c.insert("", tk.END, values=(i, item["masp"], gia_fmt), tags=(tag,))
        fname = os.path.basename(file_path) if file_path else ""
        lbl_status_c.config(text=f"  Đã tải {len(data)} sản phẩm từ {fname}")

    def do_update_price_c():
        selected = tree_c.selection()
        if not selected:
            messagebox.showwarning("Chưa chọn dòng", "Vui lòng chọn ít nhất một dòng trong bảng để đổ giá.")
            return
        group_label = cmb_group.get()
        group_code = CUSTOMER_GROUP_MAP.get(group_label, "")
        if not group_code:
            messagebox.showwarning("Chưa chọn nhóm KH", "Vui lòng chọn nhóm khách hàng.")
            return
        items = []
        for sel in selected:
            values = tree_c.item(sel, "values")
            items.append({
                "masp": values[1],
                "gia": values[2].replace(",", "").strip(),
                "gia_fmt": values[2],
            })
        count = len(items)
        MAX_SHOW = 10
        detail_lines = [f"  {i+1}. SP: {it['masp']}  |  Giá: {it['gia_fmt']}" for i, it in enumerate(items[:MAX_SHOW])]
        if count > MAX_SHOW:
            detail_lines.append(f"  ... và {count - MAX_SHOW} dòng nữa")
        detail = "\n".join(detail_lines)
        confirm = messagebox.askyesno(
            "Xác nhận đổ giá",
            f"Nhóm KH: {group_label}\n\nĐổ giá {count} sản phẩm?\n\n{detail}")
        if not confirm:
            return
        btn_update_c.config(state=tk.DISABLED, text="Đang xử lý...")
        lbl_status_c.config(text=f"  Đang xử lý {count} dòng...")
        root.update_idletasks()

        def _run():
            try:
                from helper.vk11 import updatematerialgr
                session = _get_or_create_sap_session()
                if session == "MAX_SESSIONS":
                    root.after(0, lambda: messagebox.showwarning(
                        "Quá giới hạn session",
                        "Số session SAP đã đạt giới hạn tối đa.\n\nVui lòng đóng bớt các cửa sổ SAP đang mở rồi thử lại."))
                    return
                if session is None:
                    root.after(0, lambda: messagebox.showerror("Lỗi", "Không thể kết nối SAP. Kiểm tra lại cấu hình."))
                    return
                mat_list = [{"masp": it["masp"], "gia": it["gia"]} for it in items]
                results = updatematerialgr(session, group_code, mat_list)
                success = 0
                errors = []
                for i, r in enumerate(results):
                    if r["status"] == "ok":
                        success += 1
                    else:
                        errors.append(f"{r['masp']}: {r['msg']}")
                    root.after(0, lambda p=i+1: lbl_status_c.config(text=f"  Đã xử lý {p}/{count}..."))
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
                root.after(0, lambda: lbl_status_c.config(text=f"  Hoàn tất: {success}/{count} thành công"))
            except Exception as ex:
                reset_sap_session()
                root.after(0, lambda e=ex: messagebox.showerror("Lỗi", f"Đổ giá thất bại:\n{e}"))
                root.after(0, lambda e=ex: lbl_status_c.config(text=f"  Lỗi: {e}"))
            finally:
                root.after(0, lambda: btn_update_c.config(state=tk.NORMAL, text="Đổ giá SAP"))
        threading.Thread(target=_run, daemon=True).start()

    # ---- UI: Form ----
    form, _ = ui.form_card(frame_c)

    cmb_group = ttk.Combobox(
        ui.field(form, "Nhóm khách hàng"), values=list(CUSTOMER_GROUP_MAP.keys()), width=30,
        font=ui.FONT_FIELD, state="readonly")
    cmb_group.current(0)
    cmb_group.pack()

    ui.button(form, "Nạp file Excel", load_excel_file_c).pack(side=tk.LEFT, anchor=tk.S, padx=(0, ui.px(8)))
    ui.button(form, "Tải template mẫu", download_template_c).pack(side=tk.LEFT, anchor=tk.S)

    btn_update_c = ui.button(form, "Đổ giá SAP", do_update_price_c, "Primary")
    btn_update_c.pack(side=tk.RIGHT, anchor=tk.S)

    # ---- Dòng trạng thái ----
    lbl_status_c = ui.status_bar(frame_c)

    # ---- UI: Bảng dữ liệu ----
    card_table_c = ui.TableCard(frame_c, "Danh sách giá từ Excel", [
        ("stt", "STT", 70, tk.CENTER, False),
        ("masp", "Mã SP", 260, tk.W, True),
        ("gia", "Giá (VNĐ)", 200, tk.E, False),
    ], empty_text="Nạp file Excel gồm 2 cột: Mã SP và Giá.\nChưa có file? Tải template mẫu ở trên.")
    card_table_c.pack(fill=tk.BOTH, expand=True, padx=ui.px(16), pady=(ui.px(12), 0))
    tree_c = card_table_c.tree

    # ---- Bindings ----
    paste_and_select_c = bind_tree_shortcuts(root, tree_c, masp_col_index=1, lbl_status=lbl_status_c)

    def tree_enter_c(event):
        if tree_c.selection():
            do_update_price_c()
        return "break"
    tree_c.bind("<Return>", tree_enter_c)

    # ---- Return namespace ----
    return SimpleNamespace(
        tree_c=tree_c,
        lbl_status_c=lbl_status_c,
        paste_and_select_c=paste_and_select_c,
    )

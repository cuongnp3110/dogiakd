"""Tab D: SO Phụ – So sánh SO chính & SO phụ"""
import tkinter as tk
from tkinter import ttk, messagebox
import threading
from types import SimpleNamespace

from helper import ui
from helper.functions import (
    fetch_compare_so,
    _get_or_create_sap_session, reset_sap_session,
    bind_tree_shortcuts,
)


# Cột chung cho cả 2 bảng: (id, tiêu đề, độ rộng, canh lề, co giãn)
COLUMNS = [
    ("stt", "STT", 46, tk.CENTER, False),
    ("masp", "Mã SP", 105, tk.W, False),
    ("tensp", "Tên SP", 230, tk.W, True),
    ("soluong", "Số lượng", 76, tk.E, False),
    ("thue", "Thuế", 90, tk.W, False),
    ("dongia", "Giá cũ", 95, tk.E, False),
    ("gia_cu", "Tổng", 105, tk.E, False),
    ("gia_moi", "Giá mới", 95, tk.E, False),
    ("dieu_kien", "Điều kiện", 150, tk.W, False),
    ("nhom_nganh", "Nhóm ngành", 130, tk.W, False),
]


def build(root, frame_d):
    """Tạo toàn bộ UI và logic cho Tab D (SO Phụ)."""

    CURRENT_HEADER_D = {}

    loading = ui.Loading(frame_d)
    show_loading, hide_loading = loading.show, loading.hide

    # ---- Helpers ----
    def _build_items(items, items_price):
        """Tạo danh sách dòng cho bảng từ items + items_price."""
        price_map = {}
        for ip in items_price:
            matnr = ip.get("MATNR", "").lstrip("0")
            price_map[matnr] = {
                "net": ip.get("NET", 0),
                "note": ip.get("note", ""),
                "nhom_nganh": ip.get("nhomNganh", ""),
            }
        rows = []
        for it in items:
            matnr = it.get("MATNR", "").lstrip("0")
            dongia = float(it.get("NETPR", 0))
            gia_cu = float(it.get("NETWR", 0))
            pm = price_map.get(matnr, {})
            gia_moi = pm.get("net", "") if pm else ""
            dieu_kien = pm.get("note", "") if pm else ""
            nhom_nganh = pm.get("nhom_nganh", "") if pm else ""
            rows.append({
                "masp": matnr, "tensp": it.get("ARKTX", ""),
                "soluong": it.get("KWMENG", "0").replace(".000", ""),
                "thue": it.get("TAXKM_TEXT", ""),
                "dongia": dongia, "gia_cu": gia_cu,
                "gia_moi": gia_moi, "dieu_kien": dieu_kien,
                "nhom_nganh": nhom_nganh,
            })
        return rows

    def _fill_tree(tree, rows):
        for row in tree.get_children():
            tree.delete(row)
        for i, item in enumerate(rows, start=1):
            dongia_fmt = f"{item['dongia']:,.0f}" if item['dongia'] else ""
            gia_cu_fmt = f"{item['gia_cu']:,.0f}" if item['gia_cu'] else ""
            gia_moi_fmt = f"{item['gia_moi']:,.0f}" if item['gia_moi'] not in ("", None) else ""
            tag = "even" if i % 2 == 0 else "odd"
            tree.insert("", tk.END, values=(
                i, item["masp"], item["tensp"], item["soluong"], item["thue"],
                dongia_fmt, gia_cu_fmt, gia_moi_fmt,
                item.get("dieu_kien", ""), item.get("nhom_nganh", "")
            ), tags=(tag,))

    # ---- SAP update ----
    def do_update_price_d():
        selected = tree_sub.selection()
        if not selected:
            messagebox.showwarning("Chưa chọn dòng", "Vui lòng chọn ít nhất một dòng trong bảng SO Phụ để đổ giá.")
            return
        items = []
        for sel in selected:
            values = tree_sub.item(sel, "values")
            gia_moi = values[7].replace(",", "").strip()  # cột index 7 = gia_moi
            if not gia_moi:
                continue
            items.append({
                "masp": values[1], "tensp": values[2],
                "gia": gia_moi, "gia_moi_fmt": values[7],
            })
        if not items:
            messagebox.showwarning("Không có giá mới", "Các dòng đã chọn không có giá mới.")
            return

        customer_code = CURRENT_HEADER_D.get("KUNNR", "").lstrip("0")
        sales_org = CURRENT_HEADER_D.get("VKORG", "2001")
        customer_name = CURRENT_HEADER_D.get("NAME1", "")

        count = len(items)
        MAX_SHOW = 10
        detail_lines = [f"  {i+1}. SP: {it['masp']}  |  Giá mới: {it['gia_moi_fmt']}" for i, it in enumerate(items[:MAX_SHOW])]
        if count > MAX_SHOW:
            detail_lines.append(f"  ... và {count - MAX_SHOW} dòng nữa")
        detail = "\n".join(detail_lines)
        confirm = messagebox.askyesno("Xác nhận đổ giá",
            f"KH: {customer_code} - {customer_name}\nChi nhánh: {sales_org}\n\n"
            f"Đổ giá {count} sản phẩm?\n\n{detail}")
        if not confirm:
            return

        btn_update_d.config(state=tk.DISABLED, text="Đang xử lý...")
        lbl_status_d.config(text=f"  Đang xử lý {count} dòng...")
        root.update_idletasks()

        def _run():
            try:
                from helper.vk11 import updateMaterialV3
                session = _get_or_create_sap_session()
                if session == "MAX_SESSIONS":
                    root.after(0, lambda: messagebox.showwarning("Quá giới hạn session",
                        "Số session SAP đã đạt giới hạn tối đa.\n\nVui lòng đóng bớt các cửa sổ SAP đang mở rồi thử lại."))
                    return
                if session is None:
                    root.after(0, lambda: messagebox.showerror("Lỗi", "Không thể kết nối SAP. Kiểm tra lại cấu hình."))
                    return

                mat_list = [{"masp": it["masp"], "gia": it["gia"]} for it in items]
                results = updateMaterialV3(session, customer_code, mat_list, sales_org)

                success = 0
                errors = []
                for i, r in enumerate(results):
                    if r["status"] == "ok":
                        success += 1
                    else:
                        errors.append(f"{r['masp']}: {r['msg']}")
                    root.after(0, lambda p=i+1: lbl_status_d.config(text=f"  Đã xử lý {p}/{count}..."))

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
                root.after(0, lambda: lbl_status_d.config(text=f"  Hoàn tất: {success}/{count} thành công"))
            except Exception as ex:
                reset_sap_session()
                root.after(0, lambda e=ex: messagebox.showerror("Lỗi", f"Đổ giá thất bại:\n{e}"))
                root.after(0, lambda e=ex: lbl_status_d.config(text=f"  Lỗi: {e}"))
            finally:
                root.after(0, lambda: btn_update_d.config(state=tk.NORMAL, text="Đổ giá SAP"))
        threading.Thread(target=_run, daemon=True).start()

    # ---- Search ----
    def on_compare(event=None):
        main_so = entry_main.get().strip()
        sub_so = entry_sub.get().strip()
        if not main_so or not sub_so:
            return
        lbl_status_d.config(text="  Đang so sánh SO...")
        show_loading("Đang so sánh SO chính & SO phụ")
        root.update_idletasks()

        def _fetch():
            data, error = fetch_compare_so(main_so, sub_so)
            if error:
                root.after(0, hide_loading)
                root.after(0, lambda: lbl_status_d.config(text=f"  Lỗi: {error}"))
                return
            main_data = data.get("mainSO", {})
            sub_data = data.get("subSO", {})
            summary = data.get("summary", {})
            warnings = data.get("warnings", None)

            main_header = main_data.get("header", {})
            sub_header = sub_data.get("header", {})
            CURRENT_HEADER_D.clear()
            CURRENT_HEADER_D.update(sub_header)
            main_rows = _build_items(main_data.get("items", []), main_data.get("items_price", []))
            sub_rows = _build_items(sub_data.get("items", []), sub_data.get("items_price", []))

            def _update_ui():
                hide_loading()
                kh_code = main_header.get('KUNNR', '').lstrip('0')
                info_strip.show([
                    ("Khách hàng", f"{kh_code} - {main_header.get('NAME1', '')}"),
                    ("Nhóm", main_header.get("KDGRP_TEXT", "")),
                    ("Nhân viên", main_header.get("TEN_NV", "")),
                    *ui.split_message(summary.get("message", "")),
                ], ui.first_warning(warnings))

                # Main SO table
                card_main.title.config(text=f"SO Chính: {main_so}  ({len(main_rows)} SP)")
                _fill_tree(tree_main, main_rows)

                # Sub SO table
                card_sub.title.config(text=f"SO Phụ: {sub_so}  ({len(sub_rows)} SP)")
                _fill_tree(tree_sub, sub_rows)

                lbl_status_d.config(text=f"  SO Chính: {main_so} ({len(main_rows)} SP)  |  SO Phụ: {sub_so} ({len(sub_rows)} SP)")

            root.after(0, _update_ui)
        threading.Thread(target=_fetch, daemon=True).start()

    # ==================================================================
    #  UI
    # ==================================================================

    # ---- Form ----
    form, info_area = ui.form_card(frame_d)

    entry_main = ttk.Entry(ui.field(form, "SO Chính"), width=20, font=ui.FONT_FIELD)
    entry_main.pack()
    entry_main.bind("<Return>", on_compare)

    entry_sub = ttk.Entry(ui.field(form, "SO Phụ", gap=8), width=20, font=ui.FONT_FIELD)
    entry_sub.pack()
    entry_sub.bind("<Return>", on_compare)
    ui.button(form, "So sánh", on_compare).pack(side=tk.LEFT, anchor=tk.S)

    btn_update_d = ui.button(form, "Đổ giá SAP", do_update_price_d, "Primary")
    btn_update_d.pack(side=tk.RIGHT, anchor=tk.S)

    info_strip = ui.InfoStrip(info_area, columns=5)

    # ---- Dòng trạng thái ----
    lbl_status_d = ui.status_bar(frame_d, "Nhập SO Chính và SO Phụ rồi nhấn Enter")

    # ---- 2 bảng, kéo thanh giữa để chia lại chiều cao ----
    pane = tk.PanedWindow(frame_d, orient=tk.VERTICAL, bg=ui.BG, bd=0,
                          sashwidth=ui.px(12), sashrelief=tk.FLAT)
    pane.pack(fill=tk.BOTH, expand=True, padx=ui.px(16), pady=(ui.px(12), 0))

    card_main = ui.TableCard(pane, "SO Chính", COLUMNS, height=5,
                             empty_text="Sản phẩm của SO Chính sẽ hiện ở đây")
    pane.add(card_main, stretch="always", minsize=ui.px(120))
    tree_main = card_main.tree

    card_sub = ui.TableCard(pane, "SO Phụ", COLUMNS, height=5,
                            empty_text="Sản phẩm của SO Phụ sẽ hiện ở đây. Chọn dòng tại bảng này để đổ giá.")
    pane.add(card_sub, stretch="always", minsize=ui.px(120))
    tree_sub = card_sub.tree
    tree_sub.align_with(tree_main)

    # ---- Bindings ----
    bind_tree_shortcuts(root, tree_main, masp_col_index=1, lbl_status=lbl_status_d)
    paste_and_select_sub = bind_tree_shortcuts(root, tree_sub, masp_col_index=1, lbl_status=lbl_status_d)

    return SimpleNamespace(entry_main=entry_main, entry_sub=entry_sub, lbl_status_d=lbl_status_d, paste_and_select_sub=paste_and_select_sub)

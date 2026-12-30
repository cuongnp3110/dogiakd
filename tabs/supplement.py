"""Tab E: Bổ sung mã SP – Tạo SO phụ bổ sung từ SO chính"""
import tkinter as tk
from tkinter import ttk, messagebox
import threading
import json
from types import SimpleNamespace

from helper import ui
from helper.functions import (
    fetch_supplementary_so,
    _get_or_create_sap_session, reset_sap_session,
    bind_tree_shortcuts,
)


def build(root, frame_e):
    """Tạo toàn bộ UI và logic cho Tab E (Bổ sung mã SP)."""

    CURRENT_DATA_E = {}  # Lưu thông tin mainSO từ API response

    # ---- Form ----
    form, info_area = ui.form_card(frame_e)

    entry_main_e = ttk.Entry(ui.field(form, "SO Chính", gap=8), width=20, font=ui.FONT_FIELD)
    entry_main_e.pack()
    entry_main_e.bind("<Return>", lambda e: open_input_modal())
    ui.button(form, "Nhập mã SP", lambda: open_input_modal()).pack(side=tk.LEFT, anchor=tk.S)

    btn_update_e = ui.button(form, "Đổ giá SAP", lambda: do_update_price_e(), "Primary")
    btn_update_e.pack(side=tk.RIGHT, anchor=tk.S)

    def _clear_table():
        for row in tree_result.get_children():
            tree_result.delete(row)
        card_table.title.config(text="Danh sách mã SP bổ sung")
        info_strip.show([])
        CURRENT_DATA_E.clear()
        lbl_status_e.config(text="  Đã xóa danh sách")

    ui.button(form, "Xóa danh sách", _clear_table, "Danger").pack(side=tk.RIGHT, anchor=tk.S, padx=(0, ui.px(8)))

    info_strip = ui.InfoStrip(info_area, columns=5)

    # ---- Dòng trạng thái ----
    lbl_status_e = ui.status_bar(frame_e, "Nhập SO Chính rồi nhấn Nhập mã SP")

    # ---- Bảng kết quả items_price ----
    card_table = ui.TableCard(frame_e, "Danh sách mã SP bổ sung", [
        ("stt", "STT", 60, tk.CENTER, False),
        ("masp", "Mã SP", 140, tk.W, False),
        ("soluong", "Số lượng", 90, tk.E, False),
        ("nhom_nganh", "Nhóm ngành", 200, tk.W, True),
        ("gia", "Đơn giá", 120, tk.E, False),
        ("dieu_kien", "Điều kiện", 240, tk.W, True),
        ("price_source", "Nguồn giá", 130, tk.W, False),
    ], empty_text="Nhập SO Chính rồi nhấn Nhập mã SP để thêm sản phẩm")
    card_table.pack(fill=tk.BOTH, expand=True, padx=ui.px(16), pady=(ui.px(12), 0))
    tree_result = card_table.tree

    # ---- Bindings ----
    paste_and_select_e = bind_tree_shortcuts(root, tree_result, masp_col_index=1, lbl_status=lbl_status_e)

    # ---- Helpers ----
    def _fill_result(items_price):
        # Xóa bảng cũ rồi fill lại (API trả về toàn bộ mã cũ + mới)
        for row in tree_result.get_children():
            tree_result.delete(row)
        for i, ip in enumerate(items_price, start=1):
            matnr = ip.get("MATNR", "").lstrip("0")
            qty = ip.get("KWMENG", "")
            nhom = ip.get("nhomNganh", "")
            net = ip.get("NET", "")
            net_fmt = f"{float(net):,.0f}" if net not in ("", None) else ""
            note = ip.get("note", "")
            src = ip.get("priceSource", "")
            tag = "even" if i % 2 == 0 else "odd"
            tree_result.insert("", tk.END, values=(i, matnr, qty, nhom, net_fmt, note, src), tags=(tag,))

    # ---- Modal nhập mã SP ----
    def open_input_modal():
        main_so = entry_main_e.get().strip()
        if not main_so:
            messagebox.showwarning("Thiếu SO", "Vui lòng nhập SO Chính trước.")
            entry_main_e.focus_set()
            return

        modal = tk.Toplevel(root)
        modal.title("Nhập mã SP bổ sung")
        modal.configure(bg=ui.SURFACE)
        modal.resizable(False, False)
        modal.transient(root)
        modal.grab_set()

        ui.center_on(modal, root, ui.px(480), ui.px(500))

        ui.label(modal, f"SO Chính: {main_so}", font=ui.FONT_BOLD).pack(
            fill=tk.X, padx=ui.px(20), pady=(ui.px(16), ui.px(8)))

        # Scrollable frame for entry rows
        canvas_frame = tk.Frame(modal, bg=ui.SURFACE)
        canvas_frame.pack(fill=tk.BOTH, expand=True, padx=ui.px(20), pady=(0, ui.px(4)))

        canvas = tk.Canvas(canvas_frame, bg=ui.SURFACE, highlightthickness=0)
        scrollbar = ttk.Scrollbar(canvas_frame, orient=tk.VERTICAL, command=canvas.yview,
                                  style="Slim.Vertical.TScrollbar")
        rows_frame = tk.Frame(canvas, bg=ui.SURFACE)

        rows_frame.bind("<Configure>", lambda ev: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=rows_frame, anchor=tk.NW)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        def _mw(ev):
            canvas.yview_scroll(int(-1 * (ev.delta / 120)), "units")
        canvas.bind("<MouseWheel>", _mw)
        rows_frame.bind("<MouseWheel>", _mw)

        # Header
        for col, text in enumerate(("Mã SP", "Số lượng")):
            ui.label(rows_frame, text, fg=ui.MUTED, font=ui.FONT_SMALL).grid(
                row=0, column=col, sticky=tk.W, pady=(0, ui.px(4)))

        modal_rows = []  # list of (entry_masp, entry_qty)

        def _add_modal_row():
            r = len(modal_rows) + 1
            e_m = ttk.Entry(rows_frame, width=34, font=ui.FONT)
            e_m.grid(row=r, column=0, padx=(0, ui.px(8)), pady=ui.px(3))
            e_q = ttk.Entry(rows_frame, width=16, font=ui.FONT)
            e_q.grid(row=r, column=1, pady=ui.px(3))
            e_m.bind("<Return>", lambda ev: e_q.focus_set())
            e_q.bind("<Return>", lambda ev: _add_modal_row())
            e_m.bind("<MouseWheel>", _mw)
            e_q.bind("<MouseWheel>", _mw)
            modal_rows.append((e_m, e_q))
            e_m.focus_set()
            canvas.update_idletasks()
            canvas.yview_moveto(1.0)

        # Tạo 5 dòng mặc định
        for _ in range(5):
            _add_modal_row()

        # Bottom buttons
        lbl_modal_status = ui.label(modal, fg=ui.DANGER, font=ui.FONT_SMALL, justify=tk.LEFT,
                                    wraplength=ui.px(440))
        lbl_modal_status.pack(fill=tk.X, padx=ui.px(20))

        btn_frame = tk.Frame(modal, bg=ui.SURFACE)
        btn_frame.pack(fill=tk.X, padx=ui.px(20), pady=(ui.px(8), ui.px(16)))
        ui.button(btn_frame, "Thêm dòng", _add_modal_row).pack(side=tk.LEFT)

        def _do_submit():
            items_list = []
            for e_m, e_q in modal_rows:
                masp = e_m.get().strip()
                qty = e_q.get().strip()
                if not masp and not qty:
                    continue
                if not masp:
                    lbl_modal_status.config(text="Mã SP không được để trống")
                    e_m.focus_set()
                    return
                if not qty:
                    lbl_modal_status.config(text="Số lượng không được để trống")
                    e_q.focus_set()
                    return
                try:
                    qty_num = int(qty)
                except ValueError:
                    lbl_modal_status.config(text=f"Số lượng '{qty}' không hợp lệ")
                    e_q.focus_set()
                    return
                items_list.append({"materialCode": masp, "quantity": qty_num})
            if not items_list:
                lbl_modal_status.config(text="Vui lòng nhập ít nhất 1 mã SP")
                return

            # Gộp mã cũ (đang có trong bảng) + mã mới
            existing_items = []
            for row_id in tree_result.get_children():
                vals = tree_result.item(row_id, "values")
                masp_old = str(vals[1]).strip()
                qty_old = str(vals[2]).strip()
                if masp_old:
                    try:
                        qty_old_num = int(float(qty_old)) if qty_old else 1
                    except ValueError:
                        qty_old_num = 1
                    existing_items.append({"materialCode": masp_old, "quantity": qty_old_num})
            all_items = existing_items + items_list
            # Gộp mã SP trùng: cộng dồn số lượng
            merged = {}
            for it in all_items:
                code = it["materialCode"]
                if code in merged:
                    merged[code]["quantity"] += it["quantity"]
                else:
                    merged[code] = {"materialCode": code, "quantity": it["quantity"]}
            all_items = list(merged.values())
            items_json = json.dumps(all_items)
            btn_modal_submit.config(state=tk.DISABLED, text="Đang xử lý...")
            lbl_modal_status.config(text="", fg=ui.DANGER)

            def _call():
                data, error = fetch_supplementary_so(main_so, items_json)

                def _done():
                    btn_modal_submit.config(state=tk.NORMAL, text="Nhập mã")
                    if error:
                        lbl_modal_status.config(text=f"Lỗi: {error}", fg=ui.DANGER)
                    else:
                        modal.destroy()
                        # Hiển thị kết quả
                        _show_results(data, main_so)
                root.after(0, _done)
            threading.Thread(target=_call, daemon=True).start()

        btn_modal_submit = ui.button(btn_frame, "Nhập mã", _do_submit, "Primary")
        btn_modal_submit.pack(side=tk.RIGHT)
        modal.after(50, modal_rows[0][0].focus_set)
        canvas.yview_moveto(0)

    def _show_results(data, main_so):
        if not isinstance(data, dict):
            return
        main_info = data.get("mainSO", {})
        summary = data.get("summary", {})
        items_price = data.get("items_price", [])

        # Info label
        kh_code = main_info.get("customerCode", "").lstrip("0")
        kh_name = main_info.get("customerName", "")
        kdgrp = main_info.get("kdgrp", "")
        dealer_label = summary.get("dealerTypeLabel", data.get("dealerType", ""))
        info_strip.show([
            ("Khách hàng", f"{kh_code} - {kh_name}"),
            ("Loại", " - ".join(x for x in (dealer_label, kdgrp) if x)),
            *ui.split_message(summary.get("message", "")),
        ])

        # Lưu thông tin KH cho SAP update
        CURRENT_DATA_E.clear()
        CURRENT_DATA_E["KUNNR"] = main_info.get("customerCode", "")
        CURRENT_DATA_E["NAME1"] = kh_name
        CURRENT_DATA_E["VKORG"] = main_info.get("salesOrder", "2001")

        # Table
        _fill_result(items_price)
        total = len(tree_result.get_children())
        card_table.title.config(text=f"Danh sách mã SP bổ sung  ({total} SP)")

        supp = summary.get("supplementary", {})
        lbl_status_e.config(
            text=f"  SO: {main_so}  |  {supp.get('totalItems', len(items_price))} SP bổ sung"
                 f"  |  Đạt giá: {supp.get('dealerPriceCount', '')}  |  Không đủ ĐK: {supp.get('noConditionCount', '')}")

    # ---- Đổ giá SAP ----
    def do_update_price_e():
        selected = tree_result.selection()
        if not selected:
            messagebox.showwarning("Chưa chọn dòng", "Vui lòng chọn ít nhất một dòng để đổ giá.")
            return
        items = []
        for sel in selected:
            values = tree_result.item(sel, "values")
            gia = values[4].replace(",", "").strip()  # cột index 4 = Đơn giá
            if not gia:
                continue
            items.append({
                "masp": values[1], "tensp": "",
                "gia": gia, "gia_moi_fmt": values[4],
            })
        if not items:
            messagebox.showwarning("Không có giá", "Các dòng đã chọn không có đơn giá.")
            return

        # Gộp mã SP trùng: giữ giá của dòng đầu tiên
        seen = {}
        unique_items = []
        for it in items:
            if it["masp"] not in seen:
                seen[it["masp"]] = True
                unique_items.append(it)
        items = unique_items

        customer_code = CURRENT_DATA_E.get("KUNNR", "").lstrip("0")
        sales_org = CURRENT_DATA_E.get("VKORG", "2001")
        customer_name = CURRENT_DATA_E.get("NAME1", "")

        count = len(items)
        MAX_SHOW = 10
        detail_lines = [f"  {i+1}. SP: {it['masp']}  |  Giá: {it['gia_moi_fmt']}" for i, it in enumerate(items[:MAX_SHOW])]
        if count > MAX_SHOW:
            detail_lines.append(f"  ... và {count - MAX_SHOW} dòng nữa")
        detail = "\n".join(detail_lines)
        confirm = messagebox.askyesno("Xác nhận đổ giá",
            f"KH: {customer_code} - {customer_name}\nChi nhánh: {sales_org}\n\n"
            f"Đổ giá {count} sản phẩm?\n\n{detail}")
        if not confirm:
            return

        btn_update_e.config(state=tk.DISABLED, text="Đang xử lý...")
        lbl_status_e.config(text=f"  Đang xử lý {count} dòng...")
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
                    root.after(0, lambda p=i+1: lbl_status_e.config(text=f"  Đã xử lý {p}/{count}..."))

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
                root.after(0, lambda: lbl_status_e.config(text=f"  Hoàn tất: {success}/{count} thành công"))
            except Exception as ex:
                reset_sap_session()
                root.after(0, lambda e=ex: messagebox.showerror("Lỗi", f"Đổ giá thất bại:\n{e}"))
                root.after(0, lambda e=ex: lbl_status_e.config(text=f"  Lỗi: {e}"))
            finally:
                root.after(0, lambda: btn_update_e.config(state=tk.NORMAL, text="Đổ giá SAP"))
        threading.Thread(target=_run, daemon=True).start()

    return SimpleNamespace(entry_main_e=entry_main_e, paste_and_select_e=paste_and_select_e)

"""Tab B: Đổ giá đại lý"""
import tkinter as tk
from tkinter import ttk, messagebox
import threading
from types import SimpleNamespace

from helper import ui
from helper.functions import (
    fetch_sale_order,
    _get_or_create_sap_session, reset_sap_session,
    bind_tree_shortcuts,
)


def _to_float(val):
    try:
        return float(str(val).replace(",", "").strip())
    except (ValueError, TypeError):
        return None


def _format_quy_doi(it):
    """Số lượng theo đơn vị quy cách (MEINH), vd mua 400, 1000 = 1 THU → "0.4 THU".

    Quy ước MARM: 1 MEINH = UMREZ / UMREN đơn vị cơ sở
    ⇒ SL quy đổi = KWMENG × UMREN / UMREZ (giả định KWMENG đang ở đơn vị cơ sở).
    """
    meinh = str(it.get("MEINH", "") or "").strip()
    umrez = _to_float(it.get("UMREZ"))
    umren = _to_float(it.get("UMREN")) or 1
    sl = _to_float(it.get("KWMENG"))
    if not meinh or not umrez or sl is None:
        return ""
    # Đơn vị bán đã chính là đơn vị quy cách → không cần quy đổi
    if meinh.upper() == str(it.get("VRKME", "")).strip().upper():
        qty = sl
    else:
        qty = sl * umren / umrez
    qty_txt = f"{qty:,.3f}".rstrip("0").rstrip(".")
    return f"{qty_txt} {meinh}"


def build(root, frame_b):
    """Tạo toàn bộ UI và logic cho Tab B. Trả về namespace chứa widgets cần thiết."""

    CURRENT_DATA_B = []
    CURRENT_HEADER_B = {}
    ORIGINAL_PRICES = {}

    loading = ui.Loading(frame_b)
    show_loading_b, hide_loading_b = loading.show, loading.hide

    # ---- Logic functions ----
    def on_search_sale_order(event=None):
        nonlocal CURRENT_DATA_B, CURRENT_HEADER_B
        so = entry_so.get().strip()
        if not so:
            return
        for row in tree_b.get_children():
            tree_b.delete(row)
        lbl_status_b.config(text="  Đang tải dữ liệu...")
        show_loading_b("Đang tải Sale Order")
        root.update_idletasks()

        def _fetch():
            nonlocal CURRENT_DATA_B, CURRENT_HEADER_B
            data, error = fetch_sale_order(so)
            if error:
                root.after(0, lambda: hide_loading_b())
                root.after(0, lambda: lbl_status_b.config(text=f"  Lỗi: {error}"))
                CURRENT_DATA_B = []
                CURRENT_HEADER_B = {}
                return
            header = data.get("header", {})
            items = data.get("items", [])
            items_price = data.get("items_price", [])
            CURRENT_HEADER_B = header

            warnings = data.get("warnings", None)
            order_summary = data.get("orderSummary", None)

            price_map = {}
            for ip in items_price:
                matnr = ip.get("MATNR", "").lstrip("0")
                price_map[matnr] = {"net": ip.get("NET", 0), "note": ip.get("note", ""), "nhom_nganh": ip.get("nhomNganh", "")}

            result = []
            for it in items:
                matnr_raw = it.get("MATNR", "")
                matnr = matnr_raw.lstrip("0")
                don_vi = it.get("VRKME", "")
                dongia = float(it.get("NETPR", 0))
                gia_cu = float(it.get("NETWR", 0))
                pm = price_map.get(matnr, {})
                gia_moi = pm.get("net", "") if pm else ""
                dieu_kien = pm.get("note", "") if pm else ""
                nhom_nganh = pm.get("nhom_nganh", "") if pm else ""
                result.append({
                    "masp": matnr, "tensp": it.get("ARKTX", ""),
                    "soluong": it.get("KWMENG", "0").replace(".000", ""),
                    "thue": it.get("TAXKM_TEXT", ""),
                    "dongia": dongia, "gia_cu": gia_cu,
                    "gia_moi": gia_moi, "dieu_kien": dieu_kien,
                    "nhom_nganh": nhom_nganh,
                    "don_vi": don_vi,
                    "quy_doi": _format_quy_doi(it),
                })
            CURRENT_DATA_B = result
            cust_info = f"{header.get('KUNNR', '').lstrip('0')} - {header.get('NAME1', '')}"
            branch = header.get("VKORG_TEXT", "")
            root.after(0, lambda: hide_loading_b())
            root.after(0, lambda: _show_results_b(result, cust_info, branch, warnings, order_summary, header))
        threading.Thread(target=_fetch, daemon=True).start()

    def _show_results_b(results, cust_info="", branch="", warnings=None, order_summary=None, header=None):
        for row in tree_b.get_children():
            tree_b.delete(row)
        ORIGINAL_PRICES.clear()
        filtered = [item for item in results if item['gia_moi'] not in ("", None)]
        # Sắp xếp: hàng trùng mã SP lên đầu
        from collections import Counter
        masp_count = Counter(item['masp'] for item in filtered)
        dup_masps = {m for m, c in masp_count.items() if c > 1}
        filtered.sort(key=lambda x: (0 if x['masp'] in dup_masps else 1, x['masp']))
        for i, item in enumerate(filtered, start=1):
            dongia_fmt = f"{item['dongia']:,.0f}" if item['dongia'] else ""
            gia_cu_fmt = f"{item['gia_cu']:,.0f}" if item['gia_cu'] else ""
            gia_moi_fmt = f"{item['gia_moi']:,.0f}"
            try:
                soluong_num = float(item['soluong']) if item['soluong'] else 0
                gia_moi_num = float(item['gia_moi']) if item['gia_moi'] else 0
                tong_moi = soluong_num * gia_moi_num
                tong_moi_fmt = f"{tong_moi:,.0f}" if tong_moi else ""
            except (ValueError, TypeError):
                tong_moi_fmt = ""
            dieu_kien = item.get("dieu_kien", "")
            nhom_nganh = item.get("nhom_nganh", "")
            thue = item.get("thue", "")
            is_diff = item['dongia'] and item['gia_moi'] and float(item['dongia']) != float(item['gia_moi'])
            if is_diff:
                tag = "diff_even" if i % 2 == 0 else "diff_odd"
            else:
                tag = "even" if i % 2 == 0 else "odd"
            iid = tree_b.insert("", tk.END, values=(
                i, item["masp"], item["tensp"], item["soluong"], item.get("don_vi", ""), thue,
                dongia_fmt, gia_cu_fmt, gia_moi_fmt, tong_moi_fmt, dieu_kien, nhom_nganh,
                item.get("quy_doi", ""),  # index 12 — luôn để cuối để không lệch index các cột cũ
            ), tags=(tag,))
            ORIGINAL_PRICES[iid] = {"price": float(item['gia_moi']) if item['gia_moi'] else 0, "tag": tag}
        # Tô đỏ các dòng có Mã SP trùng
        if dup_masps:
            for child in tree_b.get_children():
                vals = tree_b.item(child, "values")
                if vals[1] in dup_masps:
                    tree_b.item(child, tags=("dup",))

        # Tính tổng cũ (giá gốc từ API) và tổng mới (giá chiết khấu trên SO)
        sum_cu = 0
        sum_moi = 0
        for item in filtered:
            try:
                sl = float(item['soluong']) if item['soluong'] else 0
                dg = float(item['dongia']) if item['dongia'] else 0
                gm = float(item['gia_moi']) if item['gia_moi'] else 0
                sum_cu += sl * dg
                sum_moi += sl * gm
            except (ValueError, TypeError):
                pass
        diff = sum_moi - sum_cu
        tree_b.insert("", tk.END, values=(
            "", "", "TỔNG CỘNG", "", "", "",
            "", f"{sum_cu:,.0f}", "",
            f"{sum_moi:,.0f}",
            f"CK: {abs(diff):,.0f}", "", ""
        ), tags=("summary",))

        info_txt = f"  SO: {entry_so.get().strip()}"
        if cust_info:
            info_txt += f"  |  KH: {cust_info}"
        if branch:
            info_txt += f"  |  {branch}"
        info_txt += f"  |  {len(filtered)} sản phẩm"
        lbl_status_b.config(text=info_txt)
        # Thông tin đại lý + tổng hợp đơn hàng
        info = []
        if header:
            dealer_type_label = ""
            condition_level = ""
            if order_summary and isinstance(order_summary, dict):
                dealer_type_label = order_summary.get("dealerTypeLabel", "")
                gs = order_summary.get("groupStats", {})
                if isinstance(gs, dict):
                    condition_level = gs.get("conditionLevel", "")
                elif isinstance(gs, list) and gs:
                    condition_level = gs[0].get("conditionLevel", "")
            kdgrp = header.get("KDGRP", "")
            info = [
                ("Tên đại lý", header.get("NAME1", "")),
                ("Nhóm", header.get("KDGRP_TEXT", "")),
                ("Tên nhân viên", header.get("TEN_NV", "")),
                ("Loại khách hàng", " - ".join(x for x in (dealer_type_label, kdgrp) if x)),
                ("Điều kiện", condition_level),
                ("Tổng số lượng sản phẩm", len(results)),
                ("SP đạt mức số lượng", len(filtered)),
            ]
        info_strip.show(info, ui.first_warning(warnings))

    def do_update_price_b():
        selected = tree_b.selection()
        if not selected:
            messagebox.showwarning("Chưa chọn dòng", "Vui lòng chọn ít nhất một dòng trong bảng để đổ giá.")
            return
        items_raw = []
        for sel in selected:
            values = tree_b.item(sel, "values")
            gia_moi = values[8].replace(",", "").strip()  # cột index 8 = Giá mới
            if not gia_moi:
                continue
            items_raw.append({
                "masp": values[1], "tensp": values[2],
                "don_vi": values[4], "soluong": values[3],
                "gia": gia_moi, "gia_moi_fmt": values[8],  # index 8 = Giá mới
            })
        if not items_raw:
            messagebox.showwarning("Không có giá mới", "Các dòng đã chọn không có giá mới.")
            return
        # Loại bỏ trùng mã SP, chỉ giữ dòng đầu tiên
        seen = set()
        items = []
        for it in items_raw:
            if it["masp"] not in seen:
                seen.add(it["masp"])
                items.append(it)
            else:
                continue

        customer_code = CURRENT_HEADER_B.get("KUNNR", "").lstrip("0")
        sales_org = CURRENT_HEADER_B.get("VKORG", "2001")
        customer_name = CURRENT_HEADER_B.get("NAME1", "")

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

        btn_update_b.config(state=tk.DISABLED, text="Đang xử lý...")
        lbl_status_b.config(text=f"  Đang xử lý {count} dòng...")
        root.update_idletasks()

        def _run():
            try:
                from helper.vk11 import updateMaterialV2
                session = _get_or_create_sap_session()
                if session == "MAX_SESSIONS":
                    root.after(0, lambda: messagebox.showwarning("Quá giới hạn session",
                        "Số session SAP đã đạt giới hạn tối đa.\n\nVui lòng đóng bớt các cửa sổ SAP đang mở rồi thử lại."))
                    return
                if session is None:
                    root.after(0, lambda: messagebox.showerror("Lỗi", "Không thể kết nối SAP. Kiểm tra lại cấu hình."))
                    return

                mat_list = [{"masp": it["masp"], "gia": it["gia"], "don_vi": it["don_vi"]} for it in items]
                results = updateMaterialV2(session, customer_code, mat_list, sales_org)

                success = 0
                errors = []
                for i, r in enumerate(results):
                    if r["status"] == "ok":
                        success += 1
                    else:
                        errors.append(f"{r['masp']}: {r['msg']}")
                    root.after(0, lambda p=i+1: lbl_status_b.config(text=f"  Đã xử lý {p}/{count}..."))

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
                root.after(0, lambda: lbl_status_b.config(text=f"  Hoàn tất: {success}/{count} thành công"))
            except Exception as ex:
                reset_sap_session()
                root.after(0, lambda e=ex: messagebox.showerror("Lỗi", f"Đổ giá thất bại:\n{e}"))
                root.after(0, lambda e=ex: lbl_status_b.config(text=f"  Lỗi: {e}"))
            finally:
                root.after(0, lambda: btn_update_b.config(state=tk.NORMAL, text="Đổ giá SAP"))
        threading.Thread(target=_run, daemon=True).start()

    def apply_discount_b():
        """Áp dụng phần trăm giảm thêm cho các dòng đã chọn."""
        try:
            pct = float(spinbox_pct.get())
        except ValueError:
            messagebox.showwarning("Lỗi", "Phần trăm giảm không hợp lệ.")
            return
        if pct < 0 or pct > 100:
            messagebox.showwarning("Lỗi", "Phần trăm giảm phải từ 0 đến 100.")
            return
        selected = tree_b.selection()
        if not selected:
            messagebox.showwarning("Chưa chọn dòng", "Vui lòng chọn ít nhất một dòng để áp dụng giảm giá.")
            return
        count = 0
        for iid in selected:
            if iid not in ORIGINAL_PRICES:
                continue
            original = ORIGINAL_PRICES[iid]["price"]
            new_price = original * (1 - pct / 100)
            values = list(tree_b.item(iid, "values"))
            values[8] = f"{new_price:,.0f}"
            try:
                sl = float(str(values[3]).replace(",", "")) if values[3] else 0
                tong_moi = sl * new_price
                values[9] = f"{tong_moi:,.0f}" if tong_moi else ""
            except (ValueError, TypeError):
                pass
            tree_b.item(iid, values=values, tags=("discounted",))
            count += 1
        recalc_summary_b()
        lbl_status_b.config(text=f"  Đã áp dụng giảm {pct}% cho {count} dòng")

    def reset_discount_b():
        """Bỏ giảm giá cho các dòng đã chọn, khôi phục giá gốc."""
        selected = tree_b.selection()
        if not selected:
            messagebox.showwarning("Chưa chọn dòng", "Vui lòng chọn ít nhất một dòng.")
            return
        count = 0
        for iid in selected:
            if iid not in ORIGINAL_PRICES:
                continue
            original = ORIGINAL_PRICES[iid]["price"]
            orig_tag = ORIGINAL_PRICES[iid]["tag"]
            values = list(tree_b.item(iid, "values"))
            values[8] = f"{original:,.0f}"
            try:
                sl = float(str(values[3]).replace(",", "")) if values[3] else 0
                tong_moi = sl * original
                values[9] = f"{tong_moi:,.0f}" if tong_moi else ""
            except (ValueError, TypeError):
                pass
            tree_b.item(iid, values=values, tags=(orig_tag,))
            count += 1
        recalc_summary_b()
        lbl_status_b.config(text=f"  Đã khôi phục giá gốc cho {count} dòng")

    def recalc_summary_b():
        """Tính lại dòng tổng cộng trong bảng."""
        all_children = tree_b.get_children()
        summary_iid = None
        sum_cu = 0
        sum_moi = 0
        for iid in all_children:
            tags = tree_b.item(iid, "tags")
            if "summary" in tags:
                summary_iid = iid
                continue
            vals = tree_b.item(iid, "values")
            try:
                sl = float(str(vals[3]).replace(",", "")) if vals[3] else 0
                dg = float(str(vals[6]).replace(",", "")) if vals[6] else 0
                gm = float(str(vals[8]).replace(",", "")) if vals[8] else 0
                sum_cu += sl * dg
                sum_moi += sl * gm
            except (ValueError, TypeError):
                pass
        diff = sum_moi - sum_cu
        new_vals = (
            "", "", "TỔNG CỘNG", "", "", "",
            "", f"{sum_cu:,.0f}", "",
            f"{sum_moi:,.0f}",
            f"CK: {abs(diff):,.0f}", "", ""
        )
        if summary_iid:
            tree_b.item(summary_iid, values=new_vals)

    # ---- UI: Form ----
    form, info_area = ui.form_card(frame_b)

    entry_so = ttk.Entry(ui.field(form, "Sale Order", gap=8), width=20, font=ui.FONT_FIELD)
    entry_so.pack()
    entry_so.bind("<Return>", on_search_sale_order)
    ui.button(form, "Tải đơn", on_search_sale_order).pack(side=tk.LEFT, anchor=tk.S)
    ui.separator(form)

    spinbox_pct = ttk.Combobox(
        ui.field(form, "Giảm thêm (%)", gap=8), values=["1", "2", "3", "4", "5"], width=6,
        font=ui.FONT_FIELD, state="readonly")
    spinbox_pct.set("1")
    spinbox_pct.pack()
    ui.button(form, "Áp dụng giảm", apply_discount_b).pack(side=tk.LEFT, anchor=tk.S, padx=(0, ui.px(8)))
    ui.button(form, "Bỏ giảm", reset_discount_b).pack(side=tk.LEFT, anchor=tk.S)

    btn_update_b = ui.button(form, "Đổ giá SAP", do_update_price_b, "Primary")
    btn_update_b.pack(side=tk.RIGHT, anchor=tk.S)

    info_strip = ui.InfoStrip(info_area, columns=4)

    # ---- Dòng trạng thái ----
    lbl_status_b = ui.status_bar(frame_b)

    # ---- UI: Bảng dữ liệu ----
    # "quy_doi" nằm CUỐI danh sách dữ liệu: các hàm đổ giá / giảm giá đọc values theo index cố định
    # (3 = SL, 6 = Giá cũ, 8 = Giá mới, 9 = Tổng mới). Vị trí hiển thị chỉnh bằng displaycolumns.
    # Chỉ "Tên SP" co giãn theo cửa sổ; cửa sổ hẹp thì cuộn ngang thay vì bóp mất cột cuối (Nhóm ngành).
    card_table_b = ui.TableCard(frame_b, "Sản phẩm trong đơn", [
        ("stt", "STT", 46, tk.CENTER, False),
        ("masp", "Mã SP", 95, tk.W, False),
        ("tensp", "Tên SP", 190, tk.W, True),
        ("soluong", "Số lượng", 74, tk.E, False),
        ("don_vi", "Đơn vị", 62, tk.W, False),
        ("thue", "Thuế", 75, tk.W, False),
        ("dongia", "Giá cũ", 85, tk.E, False),
        ("gia_cu", "Tổng cũ", 100, tk.E, False),
        ("gia_moi", "Giá mới", 85, tk.E, False),
        ("tong_moi", "Tổng mới", 100, tk.E, False),
        ("dieu_kien", "Điều kiện", 120, tk.W, False),
        ("nhom_nganh", "Nhóm ngành", 110, tk.W, False),
        ("quy_doi", "SL quy đổi", 85, tk.E, False),
    ], empty_text="Nhập số Sale Order rồi nhấn Enter để tải đơn",
        legend=((ui.ROW_DIFF, "Giá mới khác giá cũ"), (ui.ROW_DUP, "Trùng mã SP"),
                (ui.ROW_DISCOUNT, "Đã giảm thêm")))
    card_table_b.pack(fill=tk.BOTH, expand=True, padx=ui.px(16), pady=(ui.px(12), 0))
    tree_b = card_table_b.tree
    tree_b["displaycolumns"] = ("stt", "masp", "tensp", "soluong", "don_vi", "quy_doi", "thue", "dongia", "gia_cu", "gia_moi", "tong_moi", "dieu_kien", "nhom_nganh", tree_b.FILLER)

    tree_b.tag_configure("diff_odd", background=ui.ROW_DIFF)
    tree_b.tag_configure("diff_even", background=ui.ROW_DIFF)
    tree_b.tag_configure("summary", background=ui.ROW_SUMMARY, font=ui.FONT_BOLD)
    tree_b.tag_configure("dup", background=ui.ROW_DUP, foreground="#8a1c15")
    tree_b.tag_configure("discounted", background=ui.ROW_DISCOUNT, foreground="#0b5a31")

    # ---- Bindings ----
    paste_and_select_b = bind_tree_shortcuts(root, tree_b, masp_col_index=1, lbl_status=lbl_status_b)

    def on_enter_tree_b(event):
        if tree_b.selection():
            do_update_price_b()
        return "break"
    tree_b.bind("<Return>", on_enter_tree_b)

    # ---- Return namespace ----
    return SimpleNamespace(
        entry_so=entry_so,
        tree_b=tree_b,
        lbl_status_b=lbl_status_b,
        paste_and_select_b=paste_and_select_b,
    )

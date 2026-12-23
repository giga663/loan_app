"""Giao dien Streamlit cho loan_core.py.

Moi phep tinh nam trong loan_core; file nay chi nhap lieu, goi ham core va hien thi.
Chay: python -m streamlit run app.py
"""
import csv
import io
import json
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

import loan_core as lc

st.set_page_config(page_title="Quản lý khoản vay cá nhân", page_icon="💳", layout="wide")

NHAN_CL = {
    "snowball": "Snowball (dư nợ nhỏ trước)",
    "avalanche": "Avalanche (lãi cao trước)",
    "thu_tu_nhap": "Thứ tự nhập (mốc đối chứng)",
    "chi_tra_toi_thieu": "Chỉ trả tối thiểu (tham khảo)",
}
NHAN_TT = {
    "hoan_tat": "Hoàn tất",
    "thieu_ngan_sach_toi_thieu": "Thiếu ngân sách tối thiểu",
    "khong_the_giam_du_no": "Không thể giảm dư nợ",
    "chua_tat_toan_sau_max_thang": "Chưa tất toán sau 360 tháng",
    "ngan_sach_khong_hop_le": "Ngân sách không hợp lệ",
    "da_tat_toan_tu_dau": "Đã tất toán từ đầu",
}
NHAN_CANH_BAO = {"qua_han": "Quá hạn", "sap_den_han": "Sắp đến hạn", "chua_den_han": "Chưa đến hạn",
                 "da_tat_toan": "Đã tất toán"}

_COT = ["ma_vay", "loai_vay", "du_no_hien_tai", "lai_suat", "don_vi_lai_suat", "ngay_den_han",
        "trang_thai", "khoan_tra_toi_thieu", "ten_khoan_vay", "to_chuc_cho_vay"]
_MAU = [
    ("KV001", "vay_ngan_hang", 120_000_000, 10.8, "%/nam", "2027-01-10", "chua_den_han", 4_000_000, "Vay mua xe gia dinh", "Ngan hang mo phong A"),
    ("KV002", "the_tin_dung", 18_000_000, 2.5, "%/thang", "2026-12-25", "sap_den_han", 900_000, "The tin dung chi tieu", "Ngan hang mo phong B"),
    ("KV003", "vay_tieu_dung", 6_000_000, 1.5, "%/thang", "2026-12-18", "qua_han", 600_000, "Vay tra gop thiet bi", "Cong ty tai chinh mo phong C"),
    ("KV004", "vay_ngan_hang", 35_000_000, 12.0, "%/nam", "2026-12-28", "sap_den_han", 1_500_000, "Vay hoc tap mo phong", "Ngan hang mo phong A"),
    ("KV005", "vay_tieu_dung", 12_000_000, 0.0, "%/thang", "2027-01-05", "chua_den_han", 1_000_000, "Tra gop dien thoai 0%", "Cong ty tai chinh mo phong D"),
    ("KV006", "the_tin_dung", 9_500_000, 18.0, "%/nam", "2026-12-25", "sap_den_han", 500_000, "The tin dung mua sam", "Ngan hang mo phong E"),
    ("KV007", "vay_tieu_dung", 25_000_000, 15.6, "%/nam", "2026-12-29", "chua_den_han", 1_200_000, "Vay sua chua nha", "Cong ty tai chinh mo phong C"),
    ("KV008", "vay_ngan_hang", 0, 9.5, "%/nam", "2026-11-15", "da_tat_toan", 0, "Vay tin chap da xong", "Ngan hang mo phong B"),
]
DU_LIEU_MAU = [dict(zip(_COT, row)) for row in _MAU]
FILE_LUU = Path(__file__).resolve().parent / "data" / "loans.json"  # du lieu tu luu, giu qua cac lan tai lai trang
_LOAI_TIENG_ANH = {"CREDIT_CARD": "the_tin_dung", "PERSONAL_LOAN": "vay_tieu_dung",
                   "CONSUMER_INSTALLMENT": "vay_tieu_dung"}


# ----------------------------------------------------------------- nap du lieu
def _tieng_viet_hoa(ban_ghi, ngay_ref, nguong):
    """Doi file cot tieng Anh (loan_id, principal_balance...) sang cot chuan cua core."""
    if "loan_id" not in ban_ghi or "ma_vay" in ban_ghi:
        return ban_ghi
    han = lc._chuyen_doi_ngay(ban_ghi.get("due_date"))
    tat_toan = str(ban_ghi.get("status") or "").strip().upper() == "PAID_OFF"
    if tat_toan:
        trang_thai = "da_tat_toan"
    elif han is None:
        trang_thai = "chua_den_han"
    else:
        so_ngay = (han - ngay_ref).days
        trang_thai = "qua_han" if so_ngay < 0 else "sap_den_han" if so_ngay <= nguong else "chua_den_han"
    lai = lc._chuyen_doi_so_thuc(ban_ghi.get("annual_interest_rate"))
    loai = str(ban_ghi.get("loan_type") or "").strip().upper()
    ghi_chu = ban_ghi.get("notes")
    return {
        "ma_vay": ban_ghi["loan_id"],
        "loai_vay": _LOAI_TIENG_ANH.get(loai, "vay_ngan_hang"),
        "du_no_hien_tai": ban_ghi.get("principal_balance"),
        "lai_suat": None if lai is None else round(lai * 100, 6),
        "don_vi_lai_suat": "%/nam",
        "ngay_den_han": ban_ghi.get("due_date"),
        "trang_thai": trang_thai,
        "khoan_tra_toi_thieu": ban_ghi.get("min_monthly_payment"),
        "ten_khoan_vay": ghi_chu if not lc._la_gia_tri_thieu(ghi_chu) else ban_ghi.get("loan_type"),
        "to_chuc_cho_vay": ban_ghi.get("lender_name"),
    }


def _doc_tep(tep, ngay_ref, nguong):
    """Doc CSV hoac Excel tai len thanh danh sach ban ghi tho (chua kiem tra, de core xu ly)."""
    if tep.name.lower().endswith(".csv"):
        noi_dung = tep.getvalue().decode("utf-8-sig")
        bang = list(csv.DictReader(io.StringIO(noi_dung)))
        bang = [{(k or "").strip().lower(): (v if v != "" else None) for k, v in r.items()} for r in bang]
    else:
        xls = pd.ExcelFile(tep, engine="openpyxl")
        ten = next((s for s in ("DuLieu_Chuan", "loans_data") if s in xls.sheet_names), xls.sheet_names[0])
        df = pd.read_excel(xls, sheet_name=ten, dtype={"ma_vay": str, "loan_id": str})
        df.columns = [str(c).strip().lower() for c in df.columns]
        bang = [{k: (None if lc._la_gia_tri_thieu(v) else v) for k, v in r.items()}
                for r in df.to_dict(orient="records")]
    return [_tieng_viet_hoa(r, ngay_ref, nguong) for r in bang]


def _ban_ghi_chuan():
    """Danh sach hien tai o dang cot chuan, ngay doi ra chuoi ISO (dung de luu file va xuat CSV)."""
    return [{c: (kv.get(c).isoformat() if isinstance(kv.get(c), date) else kv.get(c)) for c in lc.COT_CHUAN}
            for kv in st.session_state.ds]


def luu_du_lieu():
    """Ghi danh sach hien tai ra data/loans.json de khong mat khi tai lai trang."""
    try:
        FILE_LUU.parent.mkdir(parents=True, exist_ok=True)
        tam = FILE_LUU.with_suffix(".tmp")
        tam.write_text(json.dumps(_ban_ghi_chuan(), ensure_ascii=False, indent=2), encoding="utf-8")
        tam.replace(FILE_LUU)
        st.session_state.luu_loi = None
    except OSError as e:
        st.session_state.luu_loi = str(e)


def doc_du_lieu_da_luu():
    """Tra ve danh sach ban ghi da luu, hoac None neu chua co file / file hong."""
    try:
        du_lieu = json.loads(FILE_LUU.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return du_lieu if isinstance(du_lieu, list) else None


def xuat_csv():
    return pd.DataFrame(_ban_ghi_chuan(), columns=list(lc.COT_CHUAN)).to_csv(index=False).encode("utf-8-sig")


def nap(du_lieu_tho, nhan, ngay_ref, nguong):
    ds, idx, loi, canh_bao = lc.tien_xu_ly_va_nap_du_lieu(du_lieu_tho, ngay_ref, nguong)
    st.session_state.update(ds=ds, idx=idx, loi=loi, canh_bao=canh_bao, nhan=nhan)
    luu_du_lieu()


def tinh_lai_trang_thai(ngay_ref, nguong):
    """Dua danh sach hien tai qua lai buoc tien xu ly de cap nhat trang thai theo ngay tham chieu."""
    nap([dict(kv) for kv in st.session_state.ds], st.session_state.get("nhan", "Danh sách hiện tại"),
        ngay_ref, nguong)


# ----------------------------------------------------------------- hien thi
def vnd(x):
    return "N/A" if x is None else lc.dinh_dang_vnd(x)


def bang_khoan_vay(ds):
    return pd.DataFrame([{
        "Mã": kv["ma_vay"], "Tên khoản vay": kv.get("ten_khoan_vay") or "",
        "Loại vay": kv["loai_vay"], "Dư nợ (VNĐ)": kv["du_no_hien_tai"],
        "Lãi suất": f'{kv["lai_suat"]:g} {kv["don_vi_lai_suat"]}',
        "Đến hạn": kv["ngay_den_han"], "Trạng thái": NHAN_CANH_BAO.get(kv["trang_thai"], kv["trang_thai"]),
        "Trả tối thiểu (VNĐ)": kv["khoan_tra_toi_thieu"], "Tổ chức": kv.get("to_chuc_cho_vay") or "",
    } for kv in ds])


CFG_TIEN = {"Dư nợ (VNĐ)": st.column_config.NumberColumn(format="%,.0f"),
            "Trả tối thiểu (VNĐ)": st.column_config.NumberColumn(format="%,.0f")}


def bang_lich_su(kq):
    return pd.DataFrame([{
        "Tháng": r["thang"], "Lãi tháng (VNĐ)": r["tong_lai_thang"],
        "Đã trả (VNĐ)": r["tong_da_tra_thang"], "Dư nợ còn lại (VNĐ)": r["tong_du_no_con_lai"],
    } for r in kq["lich_su"]])


def bang_so_sanh(ket_qua, dai_dien):
    dong = []
    for kq in ket_qua:
        cl = kq["chien_luoc"]
        dong.append({
            "Phương án": NHAN_CL[cl] + (" ★" if cl == dai_dien else ""),
            "Trạng thái": NHAN_TT.get(kq["trang_thai"], kq["trang_thai"]),
            "Số tháng": kq["so_thang"], "Tổng lãi": vnd(kq["tong_tien_lai"]),
            "Tổng đã trả": vnd(kq["tong_tien_tra"]), "Còn nợ": vnd(kq["tong_du_no_con_lai"]),
            "Chênh lãi so với thứ tự nhập": "–" if kq.get("chenh_lech_lai") is None
            else f'{vnd(kq["chenh_lech_lai"])} / {kq["chenh_lech_thang"]} tháng',
            "Ghi chú": kq.get("canh_bao") or "",
        })
    return pd.DataFrame(dong)


# ----------------------------------------------------------------- thanh ben
if "ds" not in st.session_state:
    da_luu = doc_du_lieu_da_luu()
    if da_luu is None:
        nap(DU_LIEU_MAU, "Bộ mẫu", date.today(), lc.NGUONG_SAP_DEN_HAN)
    else:
        nap(da_luu, "Dữ liệu đã lưu (data/loans.json)", date.today(), lc.NGUONG_SAP_DEN_HAN)

with st.sidebar:
    st.header("Thiết lập")
    ngay_ref = st.date_input("Ngày tham chiếu", value=date.today())
    nguong = st.number_input("Ngưỡng sắp đến hạn (ngày)", min_value=0, value=lc.NGUONG_SAP_DEN_HAN, step=1)
    if st.button("Tính lại trạng thái theo ngày này"):
        tinh_lai_trang_thai(ngay_ref, int(nguong))

    st.header("Nạp dữ liệu")
    if st.button("Nạp bộ mẫu"):
        nap(DU_LIEU_MAU, "Bộ mẫu", ngay_ref, int(nguong))
    tep = st.file_uploader("CSV hoặc Excel (.xlsx)", type=["csv", "xlsx"])
    if tep is not None and st.button("Nạp tệp", type="primary"):
        try:
            nap(_doc_tep(tep, ngay_ref, int(nguong)), tep.name, ngay_ref, int(nguong))
        except Exception as loi_doc:  # file hong, sai sheet, thieu thu vien...
            st.error(f"Không đọc được tệp: {loi_doc}")

    with st.expander("Thêm khoản vay"):
        with st.form("form_them", clear_on_submit=False):
            f_ma = st.text_input("Mã vay")
            f_loai = st.selectbox("Loại vay", lc.LOAI_VAY_HOP_LE)
            f_no = st.number_input("Dư nợ hiện tại (VNĐ)", min_value=0.0, step=100_000.0, format="%.0f")
            f_ls = st.number_input("Lãi suất", min_value=0.0, step=0.1)
            f_dv = st.selectbox("Đơn vị lãi suất", lc.DON_VI_LS_HOP_LE)
            f_han = st.date_input("Ngày đến hạn", value=date.today())
            f_tt = st.selectbox("Trạng thái", lc.TRANG_THAI_HOP_LE)
            f_p = st.number_input("Khoản trả tối thiểu (VNĐ)", min_value=0.0, step=100_000.0, format="%.0f")
            f_ten = st.text_input("Tên khoản vay")
            f_tc = st.text_input("Tổ chức cho vay")
            if st.form_submit_button("Thêm"):
                moi = {"ma_vay": f_ma, "loai_vay": f_loai, "du_no_hien_tai": f_no, "lai_suat": f_ls,
                       "don_vi_lai_suat": f_dv, "ngay_den_han": f_han.isoformat(), "trang_thai": f_tt,
                       "khoan_tra_toi_thieu": f_p, "ten_khoan_vay": f_ten, "to_chuc_cho_vay": f_tc}
                ok, thong_bao, canh_bao_them = lc.them_khoan_vay(
                    st.session_state.ds, st.session_state.idx, moi, ngay_ref, int(nguong))
                (st.success if ok else st.error)(thong_bao)
                if ok:
                    luu_du_lieu()
                for c in canh_bao_them:
                    st.warning(c)

    with st.expander("Xóa khoản vay"):
        ma_xoa = st.selectbox("Chọn mã vay", [kv["ma_vay"] for kv in st.session_state.ds], index=None)
        if st.button("Xóa", disabled=ma_xoa is None):
            ok, thong_bao = lc.xoa_khoan_vay(st.session_state.ds, st.session_state.idx, ma_xoa)
            if ok:
                luu_du_lieu()
            (st.success if ok else st.error)(thong_bao)
            st.rerun()

    st.download_button("Tải dữ liệu hiện tại (CSV)", data=xuat_csv(), file_name="khoan_vay.csv",
                       mime="text/csv", disabled=not st.session_state.ds)

ds, idx = st.session_state.ds, st.session_state.idx

st.title("💳 Quản lý khoản vay cá nhân")
st.caption(f'Nguồn dữ liệu: {st.session_state.get("nhan", "")}. Dữ liệu tự lưu vào data/loans.json.')
if st.session_state.get("luu_loi"):
    st.warning(f'Không ghi được data/loans.json ({st.session_state.luu_loi}); dữ liệu chỉ giữ trong phiên này.')
if st.session_state.loi:
    with st.expander(f"{len(st.session_state.loi)} dòng bị từ chối khi nạp", expanded=True):
        for dong in st.session_state.loi:
            st.error(dong)
if st.session_state.canh_bao:
    with st.expander(f"{len(st.session_state.canh_bao)} cảnh báo"):
        for dong in st.session_state.canh_bao:
            st.warning(dong)

tab_ds, tab_nl, tab_mp, tab_ns, tab_db = st.tabs(
    ["Danh sách", "Nhắc lịch", "Mô phỏng trả nợ", "Ngân sách tối thiểu", "Dashboard"])

# ----------------------------------------------------------------- tab 1
with tab_ds:
    if not ds:
        st.info("Chưa có dữ liệu. Nạp bộ mẫu hoặc tải tệp ở thanh bên.")
    else:
        c1, c2, c3 = st.columns([2, 2, 1])
        ma_tim = c1.text_input("Tra cứu theo mã vay", placeholder="vd: KV002")
        tieu_chi = c2.selectbox("Sắp xếp theo", ["thu_tu_nhap", "lai_suat", "du_no", "ngay_den_han"],
                                format_func={"thu_tu_nhap": "Thứ tự nhập", "lai_suat": "Lãi suất",
                                             "du_no": "Dư nợ", "ngay_den_han": "Ngày đến hạn"}.get)
        giam_dan = c3.checkbox("Giảm dần")
        if ma_tim.strip():
            kv = lc.tim_khoan_vay_theo_ma(idx, ma_tim)
            if kv:
                st.success(f'{kv["ma_vay"]}: {kv.get("ten_khoan_vay") or "(không tên)"} | dư nợ {vnd(kv["du_no_hien_tai"])} | '
                           f'lãi {kv["lai_suat"]:g} {kv["don_vi_lai_suat"]} | đến hạn {kv["ngay_den_han"]} | '
                           f'{NHAN_CANH_BAO.get(kv["trang_thai"])}')
            else:
                st.error(f"Không tìm thấy mã vay '{ma_tim.strip()}'.")
        ds_hien = ds if tieu_chi == "thu_tu_nhap" and not giam_dan else (
            sorted(ds, key=lambda k: k["thu_tu_nhap"], reverse=True) if tieu_chi == "thu_tu_nhap"
            else lc.sap_xep_khoan_vay(ds, tieu_chi, giam_dan))
        st.metric("Tổng dư nợ", vnd(sum(k["du_no_hien_tai"] for k in ds)), f"{len(ds)} khoản vay", delta_color="off")
        st.dataframe(bang_khoan_vay(ds_hien), hide_index=True, column_config=CFG_TIEN)

# ----------------------------------------------------------------- tab 2
with tab_nl:
    k = st.number_input("Số khoản hiển thị (Top-k, 0 = tất cả)", min_value=0, value=5, step=1)
    try:
        hang_doi = lc.lay_hang_doi_nhac_lich(ds, ngay_ref, int(k) or None, int(nguong))
    except ValueError as e:
        st.error(str(e))
        hang_doi = []
    if hang_doi:
        st.dataframe(pd.DataFrame([{
            "Mã": x["ma_vay"], "Tên": x.get("ten_khoan_vay") or "", "Đến hạn": x["ngay_den_han"],
            "Số ngày còn lại": x["so_ngay_con_lai"], "Cảnh báo": NHAN_CANH_BAO[x["nhan_canh_bao"]],
            "Dư nợ (VNĐ)": x["du_no_hien_tai"], "Trả tối thiểu (VNĐ)": x["khoan_tra_toi_thieu"],
        } for x in hang_doi]), hide_index=True, column_config=CFG_TIEN)
    else:
        st.info("Không có khoản vay nào còn nợ.")

# ----------------------------------------------------------------- tab 3
with tab_mp:
    M = st.number_input("Ngân sách trả nợ mỗi tháng M (VNĐ)", min_value=0.0, value=12_000_000.0,
                        step=100_000.0, format="%.0f", key="M")
    try:
        ket_qua, toi_uu, dai_dien, ghi_chu = lc.so_sanh_phuong_an(ds, M)
    except ValueError as e:
        st.error(str(e))
        ket_qua, dai_dien = [], None
    if ket_qua:
        st.dataframe(bang_so_sanh(ket_qua, dai_dien), hide_index=True)
        if dai_dien:
            st.caption(f"★ Phương án đại diện: {NHAN_CL[dai_dien]} (tổng lãi thấp nhất, cùng ngân sách M).")
        st.caption(ghi_chu)
        chon = st.selectbox("Xem diễn biến theo tháng", [kq["chien_luoc"] for kq in ket_qua],
                            format_func=NHAN_CL.get)
        kq_chon = next(kq for kq in ket_qua if kq["chien_luoc"] == chon)
        if kq_chon["lich_su"]:
            lich = bang_lich_su(kq_chon)
            st.line_chart(lich.set_index("Tháng")["Dư nợ còn lại (VNĐ)"])
            st.dataframe(lich, hide_index=True)

# ----------------------------------------------------------------- tab 4
with tab_ns:
    c1, c2, c3 = st.columns(3)
    cl = c1.selectbox("Chiến lược", ["avalanche", "snowball", "thu_tu_nhap"], format_func=NHAN_CL.get)
    so_thang = c2.number_input("Tất toán trong K tháng", min_value=1, max_value=lc.MAX_THANG, value=24, step=1)
    sai_so = c3.number_input("Sai số (VNĐ)", min_value=1.0, value=1000.0, step=100.0)
    if st.button("Tìm M*", type="primary"):
        try:
            st.session_state.ket_qua_ns = lc.tim_ngan_sach_toi_thieu(ds, cl, int(so_thang), float(sai_so))
        except ValueError as e:
            st.session_state.ket_qua_ns = None
            st.error(str(e))
    kq_ns = st.session_state.get("ket_qua_ns")
    if kq_ns:
        st.metric("Ngân sách tối thiểu M*", vnd(kq_ns["ngan_sach_toi_thieu"]),
                  f'{NHAN_TT.get(kq_ns["trang_thai"], kq_ns["trang_thai"])}', delta_color="off")
        if kq_ns.get("canh_bao"):
            st.warning(kq_ns["canh_bao"])
        mp = kq_ns.get("ket_qua_mo_phong")
        if mp and mp["lich_su"]:
            st.caption(f'Thực tế {mp["so_thang"]} tháng, tổng lãi {vnd(mp["tong_tien_lai"])}.')
            st.dataframe(bang_lich_su(mp), hide_index=True)

# ----------------------------------------------------------------- tab 5
with tab_db:
    con_no = [kv for kv in ds if kv["du_no_hien_tai"] > 0]
    if not con_no:
        st.info("Chưa có khoản vay còn dư nợ để vẽ.")
    else:
        tong = sum(kv["du_no_hien_tai"] for kv in con_no)
        lai_bq = sum(kv["du_no_hien_tai"] * kv["lai_suat_thang_chuan"] * 12 for kv in con_no) / tong * 100
        dem = lambda t: sum(kv["trang_thai"] == t for kv in con_no)  # noqa: E731
        m = st.columns(5)
        m[0].metric("Khoản còn nợ", len(con_no))
        m[1].metric("Tổng dư nợ", vnd(tong))
        m[2].metric("Trả tối thiểu / tháng", vnd(sum(kv["khoan_tra_toi_thieu"] for kv in con_no)))
        m[3].metric("Quá hạn / sắp đến hạn", f'{dem("qua_han")} / {dem("sap_den_han")}')
        m[4].metric("Lãi suất bình quân", f"{lai_bq:.2f} %/năm")

        nhan = lambda kv: f'{kv["ma_vay"]} {kv.get("ten_khoan_vay") or ""}'.strip()[:26]  # noqa: E731
        g1, g2 = st.columns(2)
        g1.subheader("Dư nợ từng khoản (VNĐ)")
        g1.bar_chart(pd.Series({nhan(kv): kv["du_no_hien_tai"] for kv in con_no}).sort_values(ascending=False))
        g2.subheader("Lãi suất quy theo năm (%/năm)")
        g2.bar_chart(pd.Series({nhan(kv): kv["lai_suat_thang_chuan"] * 1200 for kv in con_no}).sort_values(ascending=False))

        M_db = st.session_state.get("M", 12_000_000.0)
        st.caption(f"Hai biểu đồ dưới dùng ngân sách M = {vnd(M_db)} (đổi ở tab Mô phỏng trả nợ).")
        try:
            kq_db, _, dd_db, _ = lc.so_sanh_phuong_an(ds, M_db)
        except ValueError:
            kq_db, dd_db = [], None
        g3, g4 = st.columns(2)
        g3.subheader("Tổng tiền lãi theo phương án (VNĐ)")
        xong = {NHAN_CL[k_["chien_luoc"]].split(" (")[0]: k_["tong_tien_lai"]
                for k_ in kq_db if k_["trang_thai"] == "hoan_tat"}
        if xong:
            g3.bar_chart(pd.Series(xong))
        else:
            g3.info("Không phương án nào tất toán được với M này.")
        g4.subheader("Dư nợ còn lại theo tháng (VNĐ)")
        duong = {NHAN_CL[k_["chien_luoc"]].split(" (")[0]:
                 pd.Series([tong] + [r["tong_du_no_con_lai"] for r in k_["lich_su"]])
                 for k_ in kq_db[:3] if k_["lich_su"]}
        if duong:
            g4.line_chart(pd.DataFrame(duong))
        else:
            g4.info("Ngân sách M chưa đủ để mô phỏng theo tháng.")

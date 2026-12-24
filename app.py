"""Giao dien Streamlit cho loan_core.py.

Moi phep tinh nam trong loan_core; file nay chi nhap lieu, goi ham core va hien thi.
Chay: python -m streamlit run app.py
"""
import csv
import io
import json
import math
import re
from datetime import date, timedelta

import altair as alt
import pandas as pd
import streamlit as st

import loan_core as lc

st.set_page_config(page_title="Quản lý khoản vay cá nhân", page_icon="💳", layout="wide")
st.markdown("""<style>
.block-container {padding-top: 2.5rem; padding-bottom: 1rem;}
/* hang chi so o Dashboard: chu tu co theo be rong man hinh, khong bi cat "..." */
.st-key-chi_so [data-testid="stMetricLabel"] p {font-size: 0.8rem;}
.st-key-chi_so [data-testid="stMetricValue"] {font-size: clamp(1rem, 1.4vw, 1.5rem);}
.st-key-chi_so [data-testid="stMetricValue"] *,
.st-key-chi_so [data-testid="stMetricLabel"] * {white-space: normal; overflow: visible; text-overflow: clip;}
/* bang tom tat muc tra toi thieu o tab Bao cao: chu nho hon */
.st-key-bang_m table, .st-key-bang_m table * {font-size: 0.8rem !important;}
/* 3 chi so dau tab Bao cao: so nho hon */
.st-key-bc_chi_so [data-testid="stMetricLabel"] p {font-size: 0.75rem;}
.st-key-bc_chi_so [data-testid="stMetricValue"] {font-size: 1.2rem;}
</style>""", unsafe_allow_html=True)

NHAN_CL = {
    "snowball": "Ưu tiên khoản nợ nhỏ trước (Snowball)",
    "avalanche": "Ưu tiên lãi suất cao trước (Avalanche)",
    "thu_tu_nhap": "Trả theo thứ tự ghi chép (mốc đối chứng)",
    "chi_tra_toi_thieu": "Chỉ trả mức tối thiểu (tham khảo)",
}
NHAN_TT = {  # ket qua mo phong
    "hoan_tat": "Hoàn tất (trả hết nợ)",
    "da_tat_toan_tu_dau": "Không còn nợ để trả",
    "ngan_sach_khong_hop_le": "Số tiền nhập chưa hợp lệ",
    "thieu_ngan_sach_toi_thieu": "Chưa đủ mức tối thiểu mỗi tháng",
    "khong_the_giam_du_no": "Tiền trả không đủ bù tiền lãi",
    "chua_tat_toan_sau_max_thang": "Chưa trả hết sau 30 năm",
}
NHAN_TT_M = {  # ket qua tim M*
    "tim_thay": "Đã tìm thấy mức trả phù hợp",
    "da_tat_toan_tu_dau": "Không còn nợ để trả",
    "khong_xac_nhan": "Chưa xác nhận được chắc chắn mức trả đúng hạn",
    "chien_luoc_khong_hop_le": "Cách trả nợ chưa hợp lệ",
    "so_thang_muc_tieu_khong_hop_le": "Số tháng mục tiêu chưa hợp lệ",
}
NHAN_CANH_BAO = {"qua_han": "Quá hạn", "sap_den_han": "Sắp đến hạn", "chua_den_han": "Chưa đến hạn",
                 "da_tat_toan": "Đã trả xong"}
NHAN_LOAI = {"vay_ngan_hang": "Vay ngân hàng", "vay_tieu_dung": "Vay tiêu dùng / trả góp",
             "the_tin_dung": "Thẻ tín dụng"}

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
    """Danh sach hien tai o dang cot chuan, ngay doi ra chuoi ISO (dung de xuat CSV)."""
    return [{c: (kv.get(c).isoformat() if isinstance(kv.get(c), date) else kv.get(c)) for c in lc.COT_CHUAN}
            for kv in st.session_state.ds]


def xuat_csv():
    return pd.DataFrame(_ban_ghi_chuan(), columns=list(lc.COT_CHUAN)).to_csv(index=False).encode("utf-8-sig")


def nap(du_lieu_tho, nhan, ngay_ref, nguong):
    ds, idx, loi, canh_bao = lc.tien_xu_ly_va_nap_du_lieu(du_lieu_tho, ngay_ref, nguong)
    st.session_state.update(ds=ds, idx=idx, loi=loi, canh_bao=canh_bao, nhan=nhan)


def tinh_lai_trang_thai(ngay_ref, nguong):
    """Dua danh sach hien tai qua lai buoc tien xu ly de cap nhat trang thai theo ngay tham chieu."""
    nap([dict(kv) for kv in st.session_state.ds], st.session_state.get("nhan", "Danh sách hiện tại"),
        ngay_ref, nguong)


# ----------------------------------------------------------------- luu trong trinh duyet
# Du lieu cua moi nguoi nam trong localStorage cua chinh trinh duyet ho, khong ghi file tren may chu.
_JS_KHO = """
export default function ({ data, setStateValue }) {
  const KHOA = "quan_ly_khoan_vay_v1";
  try {
    if (data.ghi === null) setStateValue("da_luu", window.localStorage.getItem(KHOA) ?? "");
    else window.localStorage.setItem(KHOA, data.ghi);
  } catch (e) {  // trinh duyet chan luu tru
    if (data.ghi === null) setStateValue("da_luu", "");
  }
}
"""
_kho_trinh_duyet = st.components.v2.component("kho_trinh_duyet", js=_JS_KHO)


def kho(ghi=None):
    """ghi=None: doc du lieu da luu (None khi trinh duyet chua tra loi); nguoc lai: ghi chuoi `ghi`."""
    ket_qua = _kho_trinh_duyet(data={"ghi": ghi}, key="kho_doc" if ghi is None else "kho_ghi",
                                 on_da_luu_change=lambda: None)
    return ket_qua.get("da_luu")


def doc_json(chuoi):
    """Tra ve danh sach ban ghi, hoac None neu chua co / du lieu hong."""
    try:
        du_lieu = json.loads(chuoi)
    except ValueError:
        return None
    return du_lieu if isinstance(du_lieu, list) and all(isinstance(r, dict) for r in du_lieu) else None


# ----------------------------------------------------------------- hien thi
def vnd(x):
    return "N/A" if x is None else f"{x:,.0f} VNĐ"


def chenh_lech_text(chenh, khong_so_sanh="–"):
    """Chenh lech lai so voi moc 'thu tu ghi chep' bang loi de hieu."""
    if chenh is None or not math.isfinite(chenh):
        return khong_so_sanh
    lech = int(round(chenh, 0))
    if lech == 0:
        return "Bằng nhau"
    return f"Ít hơn {vnd(abs(lech))}" if lech < 0 else f"Nhiều hơn {vnd(lech)}"


def giai_thich_canh_bao(cb):
    """Doi canh bao ky thuat cua core thanh cau de hieu."""
    tien_to, phan_than = cb.split(": ", 1) if ": " in cb else ("", cb)
    dau = f"[{tien_to}] " if tien_to else ""
    if "vuot nguong" in phan_than and "VND" in phan_than:
        return f"{dau}Dư nợ lớn hơn 10 tỷ VNĐ, bạn vui lòng kiểm tra lại số nhập."
    if "vuot nguong" in phan_than and "%/thang" in phan_than:
        return f"{dau}Lãi suất cao hơn 4%/tháng, bạn vui lòng kiểm tra lại đơn vị %/tháng hay %/năm."
    if "tu dong cap nhat thanh" in phan_than or "tu cap nhat thanh" in phan_than:
        return f"{dau}Đã tự cập nhật lại tình trạng đến hạn cho khớp với ngày tham chiếu."
    if ("dai hon" in phan_than and "cat gon" in phan_than) or ("dai " in phan_than and "ky tu" in phan_than):
        return f"{dau}Tên khoản vay dài hơn 100 ký tự, đã tự động cắt gọn."
    return cb


def doc_so_tien(chuoi):
    """Doi "12,000,000", "12.000.000" hoac "12000000" thanh so; tra ve None neu sai dinh dang."""
    chuoi = str(chuoi).replace(" ", "")
    if not re.fullmatch(r"\d{1,3}([.,]\d{3})+|\d+", chuoi):
        return None
    return float(re.sub(r"[.,]", "", chuoi))


def _them_dau_phay(key):
    so = doc_so_tien(st.session_state[key])
    if so is not None:
        st.session_state[key] = f"{so:,.0f}"


def o_tien(nhan, key, mac_dinh=0, trong_form=False, noi=st):
    """O nhap so tien co dau phay hang nghin. Trong form, so duoc doc khi bam nut gui."""
    if key not in st.session_state:
        st.session_state[key] = f"{mac_dinh:,.0f}"
    tuy_chon = {} if trong_form else {"on_change": _them_dau_phay, "args": (key,)}
    so = doc_so_tien(noi.text_input(nhan, key=key, **tuy_chon))
    if so is None:
        noi.error("Số tiền không hợp lệ. Ví dụ đúng: 12,000,000")
    return so


def dinh_dang_bang(df):
    """Them dau phay hang nghin cho cac cot tien; du lieu goc van la so nen sap xep dung."""
    cot = [c for c in df.columns if "(VNĐ)" in c]
    return df.style.format("{:,.0f}", subset=cot, na_rep="N/A")


CAO_BIEU_DO = 300  # px, chieu cao toi thieu cua moi bieu do


def bieu_do_cot(df, cot_ten, cot_gia_tri, dinh_dang=",.0f", cot_ghi_chu=None, mien_mau=None):
    """Bieu do cot tinh (khong zoom/keo), moi muc mot mau va co chu thich."""
    thu_tu = df[cot_ten].tolist()
    cao = max(CAO_BIEU_DO, 22 * len(thu_tu) + 20)  # du cho moi dong chu thich
    ghi_chu = [alt.Tooltip(f"{cot_ghi_chu}:N")] if cot_ghi_chu else []
    return alt.Chart(df).mark_bar().encode(
        x=alt.X(f"{cot_ten}:N", sort=thu_tu, axis=None),
        y=alt.Y(f"{cot_gia_tri}:Q", title=None, axis=alt.Axis(format=dinh_dang)),
        color=alt.Color(f"{cot_ten}:N", sort=thu_tu, scale=alt.Scale(domain=mien_mau or thu_tu, scheme="tableau20"),
                        legend=alt.Legend(title=None, orient="right", labelLimit=220, symbolLimit=0)),
        tooltip=[alt.Tooltip(f"{cot_ten}:N"), *ghi_chu, alt.Tooltip(f"{cot_gia_tri}:Q", format=dinh_dang)],
    ).properties(height=cao)


def bieu_do_duong(df):
    """df co cot Thang, Phuong an, Du no."""
    return alt.Chart(df).mark_line().encode(
        x=alt.X("Tháng:Q"),
        y=alt.Y("Dư nợ:Q", title=None, axis=alt.Axis(format=",.0f")),
        color=alt.Color("Phương án:N", legend=alt.Legend(title=None, orient="bottom")),
        tooltip=["Phương án:N", "Tháng:Q", alt.Tooltip("Dư nợ:Q", format=",.0f")],
    ).properties(height=CAO_BIEU_DO)


def bang_khoan_vay(ds):
    return pd.DataFrame([{
        "Mã": kv["ma_vay"], "Tên khoản vay": kv.get("ten_khoan_vay") or "",
        "Loại vay": NHAN_LOAI.get(kv["loai_vay"], kv["loai_vay"]), "Dư nợ (VNĐ)": kv["du_no_hien_tai"],
        "Lãi suất": f'{kv["lai_suat"]:g} {kv["don_vi_lai_suat"]}',
        "Đến hạn": kv["ngay_den_han"], "Trạng thái": NHAN_CANH_BAO.get(kv["trang_thai"], kv["trang_thai"]),
        "Trả tối thiểu (VNĐ)": kv["khoan_tra_toi_thieu"], "Tổ chức": kv.get("to_chuc_cho_vay") or "",
    } for kv in ds])


def bang_lich_su(kq):
    return pd.DataFrame([{
        "Tháng": r["thang"], "Lãi tháng (VNĐ)": r["tong_lai_thang"],
        "Đã trả (VNĐ)": r["tong_da_tra_thang"], "Dư nợ còn lại (VNĐ)": r["du_no_cuoi_thang"],
        "Số khoản còn nợ": r["so_khoan_con_no"],
    } for r in kq["lich_su"]])


def bang_so_sanh(kq_ss):
    uu_tien = set(kq_ss["cac_phuong_an_toi_uu"])
    dong = []
    for kq in kq_ss["bang_so_sanh"]:
        cl = kq["chien_luoc"]
        sao = " ★" if cl in uu_tien and kq["trang_thai"] == "hoan_tat" else ""
        dong.append({
            "Cách trả nợ": NHAN_CL[cl] + sao,
            "Nhóm so sánh": "Cùng số tiền/tháng" if kq.get("nhom") == "cung_ngan_sach_M" else "Chỉ tham khảo (*)",
            "Kết quả": NHAN_TT.get(kq["trang_thai"], kq["trang_thai"]),
            "Số tháng": kq["so_thang"],
            "Tổng tiền lãi (VNĐ)": kq["tong_tien_lai"],
            "Tổng đã trả (VNĐ)": kq["tong_tien_tra"],
            "Còn nợ (VNĐ)": kq["tong_du_no_con_lai"],
            "So với thứ tự ghi chép": chenh_lech_text(kq.get("chenh_lech_lai")),
            "Ghi chú": kq.get("canh_bao") or "",
        })
    return pd.DataFrame(dong)


def goi_y_so_sanh(kq_ss):
    """Cau goi y duoi bang so sanh: (kieu hien thi cua st, noi dung)."""
    bang = kq_ss["bang_so_sanh"]
    if bang and all(kq["trang_thai"] == "da_tat_toan_tu_dau" for kq in bang):
        return "info", "Hiện bạn không còn khoản nợ nào cần trả."
    dai_dien = kq_ss.get("phuong_an_dai_dien")
    if not dai_dien:
        return "warning", ("Số tiền này chưa đủ để tất toán trong 30 năm. Bạn có thể sang tab "
                           "“Ngân sách tối thiểu” để tính mức tiền cần trả phù hợp hơn.")
    kq_tot = kq_ss["ket_qua_theo_ten"][dai_dien]
    if kq_tot["trang_thai"] == "da_tat_toan_tu_dau":
        return "info", "Hiện bạn không còn khoản nợ nào cần trả."
    if len(kq_ss["cac_phuong_an_toi_uu"]) > 1:
        ten = ", ".join(NHAN_CL[c].split(" (")[0] for c in kq_ss["cac_phuong_an_toi_uu"])
        return "success", f"Có các cách tiết kiệm lãi ngang nhau: {ten}."
    ten = NHAN_CL[dai_dien].split(" (")[0]
    return "success", (f"Gợi ý tốt nhất: “{ten}”, dự kiến trả hết sau {kq_tot['so_thang']} tháng, "
                       f"tổng tiền lãi khoảng {vnd(kq_tot['tong_tien_lai'])}.")


def tao_bao_cao(ds, ngay_ref, kq_ss, M, kq_ns, tham_so_ns):
    """Bao cao tom tat dang van ban (tai ve .txt)."""
    con_no = [kv for kv in ds if kv["du_no_hien_tai"] > 0]
    dong = [
        "BÁO CÁO TÓM TẮT KẾ HOẠCH TRẢ NỢ CÁ NHÂN", "=" * 55,
        f"Ngày tham chiếu: {ngay_ref.strftime('%d/%m/%Y')}",
        f"Tổng số khoản vay đang theo dõi: {len(ds)} (còn nợ: {len(con_no)} khoản)",
        f"Tổng số tiền còn nợ: {vnd(sum(kv['du_no_hien_tai'] for kv in con_no))}",
        "", "1. DANH SÁCH CÁC KHOẢN VAY", "-" * 55,
    ]
    for kv in ds:
        han = kv["ngay_den_han"].strftime("%d/%m/%Y") if isinstance(kv["ngay_den_han"], date) else str(kv["ngay_den_han"])
        dong.append(
            f"- {kv['ma_vay']} | {kv.get('ten_khoan_vay') or NHAN_LOAI.get(kv['loai_vay'], '')} "
            f"({kv.get('to_chuc_cho_vay') or 'Không rõ'}) | Còn nợ: {vnd(kv['du_no_hien_tai'])} | "
            f"Lãi: {kv['lai_suat_thang_chuan'] * 100:.2f}%/tháng | Hạn: {han} ({NHAN_CANH_BAO.get(kv['trang_thai'], '')})")

    if kq_ss is not None and M is not None:
        dong += ["", f"2. KẾT QUẢ SO SÁNH CÁCH TRẢ NỢ (Dự chi: {vnd(M)}/tháng)", "-" * 55]
        bang = kq_ss["bang_so_sanh"]
        if bang and all(kq["trang_thai"] == "da_tat_toan_tu_dau" for kq in bang):
            dong.append("Kết luận: Hiện không còn khoản nợ nào cần trả.")
        else:
            tot = [NHAN_CL[c].split(" (")[0] for c in kq_ss["cac_phuong_an_toi_uu"]]
            dong.append("Cách tiết kiệm nhất (cùng số tiền/tháng): " + (", ".join(tot) if tot else "Chưa đủ điều kiện tất toán"))
        for kq in bang:
            nhom = "Cùng số tiền/tháng" if kq.get("nhom") == "cung_ngan_sach_M" else "Chỉ tham khảo"
            dong.append(
                f"- {NHAN_CL[kq['chien_luoc']].split(' (')[0]} [{nhom}]: "
                f"{NHAN_TT.get(kq['trang_thai'], kq['trang_thai'])} | {kq['so_thang']} tháng | "
                f"Tổng lãi: {vnd(kq['tong_tien_lai'])} | Tổng tiền trả: {vnd(kq['tong_tien_tra'])} | "
                f"Chênh lãi so với ghi chép: {chenh_lech_text(kq.get('chenh_lech_lai'), 'Không so sánh')}")
            if kq.get("canh_bao"):
                dong.append(f"  Ghi chú: {kq['canh_bao']}")

    if kq_ns is not None and tham_so_ns:
        m_raw = kq_ns.get("ngan_sach_toi_thieu")
        m_goi_y = math.ceil(m_raw) if (m_raw is not None and math.isfinite(m_raw)) else None
        mp = kq_ns.get("ket_qua_mo_phong")
        dong += [
            "", "3. MỨC TRẢ TỐI THIỂU ĐỂ HẾT NỢ ĐÚNG HẠN", "-" * 55,
            f"Mục tiêu: Hết nợ trong {tham_so_ns['so_thang']} tháng "
            f"({NHAN_CL[tham_so_ns['chien_luoc']].split(' (')[0]})",
            f"Trạng thái: {NHAN_TT_M.get(kq_ns['trang_thai'], kq_ns['trang_thai'])}",
            f"Số tiền gợi ý mỗi tháng (làm tròn lên): {vnd(m_goi_y) if m_goi_y is not None else 'Không xác định'}",
        ]
        if mp:
            dong.append(f"Thực tế dự kiến: {mp['so_thang']} tháng | Tổng lãi: {vnd(mp['tong_tien_lai'])} | "
                        f"Tổng tiền trả: {vnd(mp['tong_tien_tra'])}")
        if kq_ns.get("canh_bao"):
            dong.append(f"Lưu ý: {kq_ns['canh_bao']}")
    return "\n".join(dong) + "\n"


# ----------------------------------------------------------------- thanh ben
if "ds" not in st.session_state:
    chuoi = kho()
    if chuoi is None:  # cho trinh duyet gui du lieu da luu, script se tu chay lai
        st.caption("Đang tải dữ liệu của bạn...")
        st.stop()
    da_luu = doc_json(chuoi)
    if da_luu is None:
        nap(DU_LIEU_MAU, "Bộ mẫu", date.today(), lc.NGUONG_SAP_DEN_HAN)
    else:
        nap(da_luu, "Dữ liệu đã lưu trong trình duyệt", date.today(), lc.NGUONG_SAP_DEN_HAN)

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
    st.caption("Ngày đến hạn nhận dạng 2026-12-25 hoặc 25/12/2026.")
    if tep is not None and st.button("Nạp tệp", type="primary"):
        try:
            nap(_doc_tep(tep, ngay_ref, int(nguong)), tep.name, ngay_ref, int(nguong))
        except Exception as loi_doc:  # file hong, sai sheet, thieu thu vien...
            st.error(f"Không đọc được tệp: {loi_doc}")

    with st.expander("Thêm khoản vay"):
        with st.form("form_them", clear_on_submit=False):
            f_ma = st.text_input("Mã vay")
            f_loai = st.selectbox("Loại vay", lc.LOAI_VAY_HOP_LE, format_func=NHAN_LOAI.get)
            f_no = o_tien("Dư nợ hiện tại (VNĐ)", "f_no", trong_form=True)
            f_ls = st.number_input("Lãi suất", min_value=0.0, step=0.1)
            f_dv = st.selectbox("Đơn vị lãi suất", lc.DON_VI_LS_HOP_LE)
            f_han = st.date_input("Ngày đến hạn", value=date.today())
            f_tt = st.selectbox("Trạng thái", lc.TRANG_THAI_HOP_LE, format_func=NHAN_CANH_BAO.get)
            f_p = o_tien("Khoản trả tối thiểu (VNĐ)", "f_p", trong_form=True)
            f_ten = st.text_input("Tên khoản vay")
            f_tc = st.text_input("Tổ chức cho vay")
            if st.form_submit_button("Thêm") and f_no is not None and f_p is not None:
                moi = {"ma_vay": f_ma, "loai_vay": f_loai, "du_no_hien_tai": f_no, "lai_suat": f_ls,
                       "don_vi_lai_suat": f_dv, "ngay_den_han": f_han.isoformat(), "trang_thai": f_tt,
                       "khoan_tra_toi_thieu": f_p, "ten_khoan_vay": f_ten, "to_chuc_cho_vay": f_tc}
                ok, thong_bao, canh_bao_them = lc.them_khoan_vay(
                    st.session_state.ds, st.session_state.idx, moi, ngay_ref, int(nguong))
                (st.success if ok else st.error)(thong_bao)
                for c in canh_bao_them:
                    st.warning(giai_thich_canh_bao(c))

    with st.expander("Xóa khoản vay"):
        ma_xoa = st.selectbox("Chọn mã vay", [kv["ma_vay"] for kv in st.session_state.ds], index=None)
        if st.button("Xóa", disabled=ma_xoa is None):
            ok, thong_bao, *_ = lc.xoa_khoan_vay(st.session_state.ds, st.session_state.idx, ma_xoa)
            (st.success if ok else st.error)(thong_bao)
            st.rerun()

    st.download_button("Tải dữ liệu hiện tại (CSV)", data=xuat_csv(), file_name="khoan_vay.csv",
                       mime="text/csv", disabled=not st.session_state.ds)

    with st.expander("Xóa dữ liệu của tôi"):
        dong_y = st.checkbox("Tôi muốn xóa toàn bộ khoản vay đã lưu")
        if st.button("Xóa toàn bộ", disabled=not dong_y):
            nap([], "Danh sách trống", ngay_ref, int(nguong))
            st.rerun()

ds, idx = st.session_state.ds, st.session_state.idx

st.title("💳 Quản lý khoản vay cá nhân")
st.caption(f'Nguồn dữ liệu: {st.session_state.get("nhan", "")}. Dữ liệu được lưu trong trình duyệt này; '
           'ai dùng chung trình duyệt cũng xem được.')
if st.session_state.loi:
    with st.expander(f"{len(st.session_state.loi)} dòng bị từ chối khi nạp", expanded=True):
        for dong in st.session_state.loi:
            st.error(dong)
if st.session_state.canh_bao:
    with st.expander(f"{len(st.session_state.canh_bao)} cảnh báo"):
        for dong in st.session_state.canh_bao:
            st.warning(giai_thich_canh_bao(dong))

tab_ds, tab_nl, tab_al, tab_mp, tab_ns, tab_db, tab_bc = st.tabs(
    ["Danh sách", "Nhắc lịch", "Áp lực nợ", "Mô phỏng trả nợ", "Ngân sách tối thiểu", "Dashboard", "Báo cáo"])

# ----------------------------------------------------------------- tab 1
with tab_ds:
    if not ds:
        st.info("Chưa có dữ liệu. Nạp bộ mẫu hoặc tải tệp ở thanh bên.")
    else:
        c1, c2, c3 = st.columns([2, 2, 1])
        tu_khoa = c1.text_input("Tìm khoản vay", placeholder="Mã, tên, tổ chức, loại vay rồi nhấn Enter")
        tieu_chi = c2.selectbox("Sắp xếp theo", ["thu_tu_nhap", "lai_suat", "du_no", "ngay_den_han"],
                                format_func={"thu_tu_nhap": "Thứ tự nhập", "lai_suat": "Lãi suất",
                                             "du_no": "Dư nợ", "ngay_den_han": "Ngày đến hạn"}.get)
        giam_dan = c3.checkbox("Giảm dần")
        if tu_khoa.strip():
            tim = lc.ChiMucTuKhoa(ds).tim_kiem(tu_khoa, top_k=10)
            if not tim["ket_qua"]:
                st.error(f"Không tìm thấy khoản vay nào khớp '{tu_khoa.strip()}'.")
            else:
                gan_dung = " (khớp gần đúng)" if tim["nguon_khop"] != "trie_giao" else ""
                st.success(f"Gợi ý {len(tim['ket_qua'])} / {tim['tong_khop']} khoản phù hợp{gan_dung}:")
                st.dataframe(dinh_dang_bang(bang_khoan_vay(tim["ket_qua"])), hide_index=True)
            st.markdown("**Toàn bộ danh sách**")
        ds_hien = ds if tieu_chi == "thu_tu_nhap" and not giam_dan else (
            sorted(ds, key=lambda k: k["thu_tu_nhap"], reverse=True) if tieu_chi == "thu_tu_nhap"
            else lc.sap_xep_khoan_vay(ds, tieu_chi, giam_dan))
        st.metric("Tổng dư nợ", vnd(sum(k["du_no_hien_tai"] for k in ds)), f"{len(ds)} khoản vay", delta_color="off")
        st.dataframe(dinh_dang_bang(bang_khoan_vay(ds_hien)), hide_index=True)

# ----------------------------------------------------------------- tab 2
with tab_nl:
    k = st.number_input("Số khoản hiển thị (Top-k, 0 = tất cả)", min_value=0, value=5, step=1)
    try:
        hang_doi = lc.lay_hang_doi_nhac_lich(ds, ngay_ref, int(k) or None, int(nguong))
    except ValueError as e:
        st.error(str(e))
        hang_doi = []
    if hang_doi:
        st.dataframe(dinh_dang_bang(pd.DataFrame([{
            "Mã": x["ma_vay"], "Tên": x.get("ten_khoan_vay") or "", "Đến hạn": x["ngay_den_han"],
            "Số ngày còn lại": x["so_ngay_con_lai"], "Cảnh báo": NHAN_CANH_BAO[x["nhan_canh_bao"]],
            "Dư nợ (VNĐ)": x["du_no_hien_tai"], "Trả tối thiểu (VNĐ)": x["khoan_tra_toi_thieu"],
        } for x in hang_doi])), hide_index=True)
    else:
        st.info("Không có khoản vay nào còn nợ.")

# ----------------------------------------------------------------- tab ap luc no
with tab_al:
    st.markdown("**Cần chuẩn bị tối thiểu bao nhiêu tiền trong khoảng ngày này?**")
    c1, c2 = st.columns(2)
    tu_ngay = c1.date_input("Từ ngày", value=ngay_ref, format="DD/MM/YYYY")
    den_ngay = c2.date_input("Đến ngày", value=ngay_ref + timedelta(days=7), format="DD/MM/YYYY")
    if tu_ngay > den_ngay:
        st.error("“Từ ngày” phải trước hoặc trùng “Đến ngày”.")
    else:
        chi_muc = lc.dung_chi_muc_ap_luc_ngay(ds)
        trong_ky = lc.truy_van_ap_luc_khoang_ngay(chi_muc, tu_ngay, den_ngay)
        # qua han: den han truoc ngay tham chieu va truoc khoang dang chon (khong cong trung)
        qua_han = lc.truy_van_ap_luc_khoang_ngay(chi_muc, date.min, min(tu_ngay, ngay_ref) - timedelta(days=1))
        m1, m2, m3 = st.columns(3)
        m1.metric("Đến hạn trong khoảng", vnd(trong_ky["tong_p_min"]), f'{trong_ky["so_khoan"]} khoản', delta_color="off")
        m2.metric("Đã quá hạn trước đó", vnd(qua_han["tong_p_min"]), f'{qua_han["so_khoan"]} khoản', delta_color="off")
        m3.metric("Tổng cần chuẩn bị", vnd(trong_ky["tong_p_min"] + qua_han["tong_p_min"]))
        chi_tiet = qua_han["danh_sach_khoan"] + trong_ky["danh_sach_khoan"]
        if chi_tiet:
            st.dataframe(dinh_dang_bang(bang_khoan_vay(chi_tiet)), hide_index=True)
        else:
            st.info("Không có khoản nào cần trả trong khoảng này.")
        st.caption("Số tiền là mức trả tối thiểu kỳ tới. Mỗi khoản chỉ tính một lần theo ngày đến hạn đang ghi, "
                   "nên khoảng dài hơn một tháng không cộng các kỳ sau.")

# ----------------------------------------------------------------- tab 3
with tab_mp:
    M = o_tien("Ngân sách trả nợ mỗi tháng M (VNĐ)", "M_text", 12_000_000)
    st.session_state.M = M
    kq_ss = None
    if M is not None:
        try:
            kq_ss = lc.so_sanh_phuong_an(ds, M)
        except ValueError as e:
            st.error(str(e))
    if kq_ss and kq_ss["bang_so_sanh"]:
        ket_qua = kq_ss["bang_so_sanh"]
        st.dataframe(dinh_dang_bang(bang_so_sanh(kq_ss)), hide_index=True)
        st.caption("(*) Cách “Chỉ trả mức tối thiểu” mỗi tháng bỏ ra ít tiền hơn mức bạn nhập, "
                   "nên chỉ để tham khảo xem kéo dài bao lâu và tốn thêm bao nhiêu tiền lãi.")
        kieu, loi_goi_y = goi_y_so_sanh(kq_ss)
        getattr(st, kieu)(loi_goi_y)
        chon = st.selectbox("Xem diễn biến theo tháng", [kq["chien_luoc"] for kq in ket_qua],
                            format_func=NHAN_CL.get)
        kq_chon = next(kq for kq in ket_qua if kq["chien_luoc"] == chon)
        if kq_chon["lich_su"]:
            lich = bang_lich_su(kq_chon)
            duong_chon = lich.rename(columns={"Dư nợ còn lại (VNĐ)": "Dư nợ"}).assign(**{"Phương án": NHAN_CL[chon]})
            st.altair_chart(bieu_do_duong(duong_chon), width="stretch")
            st.dataframe(dinh_dang_bang(lich), hide_index=True)

# ----------------------------------------------------------------- tab 4
with tab_ns:
    c1, c2, c3 = st.columns(3)
    cl = c1.selectbox("Cách ưu tiên trả nợ", ["avalanche", "snowball", "thu_tu_nhap"], format_func=NHAN_CL.get)
    so_thang = c2.number_input("Muốn trả hết nợ trong K tháng (1–360)", min_value=1, max_value=lc.MAX_THANG,
                               value=24, step=1)
    sai_so = o_tien("Sai số (VNĐ)", "sai_so", 1000, noi=c3)
    if st.button("Tìm mức trả tối thiểu (M*)", type="primary", disabled=not sai_so):
        try:
            st.session_state.ket_qua_ns = lc.tim_ngan_sach_toi_thieu(ds, cl, int(so_thang), float(sai_so))
            st.session_state.ns_tham_so = {"so_thang": int(so_thang), "chien_luoc": cl}
        except ValueError as e:
            st.session_state.ket_qua_ns = None
            st.error(str(e))
    kq_ns, ts_ns = st.session_state.get("ket_qua_ns"), st.session_state.get("ns_tham_so")
    if kq_ns and ts_ns:
        m_raw = kq_ns.get("ngan_sach_toi_thieu")
        m_goi_y = math.ceil(m_raw) if (m_raw is not None and math.isfinite(m_raw)) else None
        mp = kq_ns.get("ket_qua_mo_phong")
        st.metric("Ngân sách tối thiểu M* (làm tròn lên)", vnd(m_goi_y),
                  NHAN_TT_M.get(kq_ns["trang_thai"], kq_ns["trang_thai"]), delta_color="off")
        ten = NHAN_CL[ts_ns["chien_luoc"]].split(" (")[0]
        if kq_ns["trang_thai"] == "da_tat_toan_tu_dau":
            st.info("Hiện bạn không còn khoản nợ nào để tính mức trả hằng tháng.")
        elif kq_ns["trang_thai"] == "tim_thay" and m_goi_y is not None:
            thong_diep = (f"Để trả hết nợ trong {ts_ns['so_thang']} tháng theo cách “{ten}”, "
                          f"mỗi tháng bạn nên dành ít nhất khoảng {vnd(m_goi_y)}.")
            if mp:
                thong_diep += f" Dự kiến trả hết sau {mp['so_thang']} tháng, tổng tiền lãi khoảng {vnd(mp['tong_tien_lai'])}."
            st.success(thong_diep)
        elif m_goi_y is not None:
            st.warning(f"Chưa xác nhận được chắc chắn mức tiền tất toán đúng trong {ts_ns['so_thang']} tháng "
                       f"(ước tính tham khảo khoảng {vnd(m_goi_y)}/tháng).")
        else:
            st.error("Chưa tính được mức tiền trả tối thiểu: "
                     f"{NHAN_TT_M.get(kq_ns['trang_thai'], kq_ns['trang_thai'])}.")
        if kq_ns.get("canh_bao"):
            st.caption(f"Ghi chú: {kq_ns['canh_bao']}")
        if mp and mp["lich_su"]:
            st.dataframe(dinh_dang_bang(bang_lich_su(mp)), hide_index=True)

# ----------------------------------------------------------------- tab 5
with tab_db:
    con_no = [kv for kv in ds if kv["du_no_hien_tai"] > 0]
    if not con_no:
        st.info("Chưa có khoản vay còn dư nợ để vẽ.")
    else:
        tong = sum(kv["du_no_hien_tai"] for kv in con_no)
        lai_bq = sum(kv["du_no_hien_tai"] * kv["lai_suat_thang_chuan"] * 12 for kv in con_no) / tong * 100
        dem = lambda t: sum(kv["trang_thai"] == t for kv in con_no)  # noqa: E731
        m = st.container(key="chi_so").columns([1, 1.5, 1.5, 1.2, 1.2])
        m[0].metric("Khoản còn nợ", len(con_no))
        m[1].metric("Tổng dư nợ", vnd(tong))
        m[2].metric("Trả tối thiểu / tháng", vnd(sum(kv["khoan_tra_toi_thieu"] for kv in con_no)))
        m[3].metric("Quá hạn / sắp đến hạn", f'{dem("qua_han")} / {dem("sap_den_han")}')
        m[4].metric("Lãi suất bình quân", f"{lai_bq:.2f} %/năm")

        theo_no = sorted(con_no, key=lambda kv: kv["du_no_hien_tai"], reverse=True)
        # hai bieu do dung chung thu tu nen moi khoan vay giu cung mot mau
        khoan = pd.DataFrame({"Mã vay": [kv["ma_vay"] for kv in theo_no],
                              "Tên khoản vay": [kv.get("ten_khoan_vay") or "" for kv in theo_no],
                              "Dư nợ": [kv["du_no_hien_tai"] for kv in theo_no],
                              "Lãi suất": [kv["lai_suat_thang_chuan"] * 1200 for kv in theo_no]})
        st.markdown("**Dư nợ từng khoản (VNĐ)**")
        st.altair_chart(bieu_do_cot(khoan, "Mã vay", "Dư nợ", cot_ghi_chu="Tên khoản vay"), width="stretch")
        st.markdown("**Lãi suất quy theo năm (%/năm)**")
        # khoan lai 0% cao bang 0 nen de lai cho trong: bo khoi bieu do va ghi chu ben duoi
        co_lai = khoan[khoan["Lãi suất"] > 0]
        if not co_lai.empty:
            st.altair_chart(bieu_do_cot(co_lai, "Mã vay", "Lãi suất", ",.2f", "Tên khoản vay",
                                        mien_mau=khoan["Mã vay"].tolist()), width="stretch")
        khong_lai = khoan.loc[khoan["Lãi suất"] == 0, "Mã vay"].tolist()
        if khong_lai:
            st.caption(f"Lãi suất 0%, không vẽ cột: {', '.join(khong_lai)}.")

        M_db = st.session_state.get("M")
        M_db = 12_000_000.0 if M_db is None else M_db
        st.caption(f"Hai biểu đồ dưới dùng ngân sách M = {vnd(M_db)} (đổi ở tab Mô phỏng trả nợ).")
        try:
            kq_db = lc.so_sanh_phuong_an(ds, M_db)["bang_so_sanh"]
        except ValueError:
            kq_db = []
        st.markdown("**Tổng tiền lãi theo phương án (VNĐ)**")
        xong = [(NHAN_CL[k_["chien_luoc"]].split(" (")[0], k_["tong_tien_lai"])
                for k_ in kq_db if k_["trang_thai"] == "hoan_tat"]
        if xong:
            st.altair_chart(bieu_do_cot(pd.DataFrame(xong, columns=["Phương án", "Tổng lãi"]),
                                        "Phương án", "Tổng lãi"), width="stretch")
        else:
            st.info("Không phương án nào tất toán được với M này.")
        st.markdown("**Dư nợ còn lại theo tháng (VNĐ)**")
        duong = [{"Tháng": thang, "Phương án": NHAN_CL[k_["chien_luoc"]].split(" (")[0], "Dư nợ": no}
                 for k_ in kq_db[:3] if k_["lich_su"]
                 for thang, no in enumerate([tong] + [r["du_no_cuoi_thang"] for r in k_["lich_su"]])]
        if duong:
            st.altair_chart(bieu_do_duong(pd.DataFrame(duong)), width="stretch")
        else:
            st.info("Ngân sách M chưa đủ để mô phỏng theo tháng.")

# ----------------------------------------------------------------- tab 6
with tab_bc:
    st.caption("Báo cáo gồm danh sách khoản vay, kết quả so sánh cách trả nợ (theo ngân sách M ở tab Mô phỏng) "
               "và mức trả tối thiểu (nếu bạn đã bấm tìm ở tab Ngân sách tối thiểu).")
    if not ds:
        st.info("Chưa có dữ liệu để lập báo cáo.")
    else:
        M_bc = st.session_state.get("M")
        kq_bc = None
        if M_bc is not None:
            try:
                kq_bc = lc.so_sanh_phuong_an(ds, M_bc)
            except ValueError:
                kq_bc = None
        noi_dung = tao_bao_cao(ds, ngay_ref, kq_bc, M_bc, st.session_state.get("ket_qua_ns"),
                               st.session_state.get("ns_tham_so"))
        st.download_button("Tải báo cáo tóm tắt (.txt)", data=noi_dung.encode("utf-8"),
                           file_name="bao_cao_tra_no.txt", mime="text/plain", type="primary")
        con_no = [kv for kv in ds if kv["du_no_hien_tai"] > 0]
        c1, c2, c3 = st.container(key="bc_chi_so").columns(3)
        c1.metric("Tổng dư nợ", vnd(sum(kv["du_no_hien_tai"] for kv in con_no)))
        c2.metric("Khoản còn nợ", f"{len(con_no)} / {len(ds)}")
        c3.metric("Ngày tham chiếu", ngay_ref.strftime("%d/%m/%Y"))

        st.subheader("1. Danh sách khoản vay")
        st.dataframe(dinh_dang_bang(bang_khoan_vay(ds)), hide_index=True)

        st.subheader("2. So sánh cách trả nợ")
        if kq_bc is None:
            st.info("Nhập ngân sách hợp lệ ở tab Mô phỏng trả nợ để xem phần này.")
        else:
            st.caption(f"Ngân sách: {vnd(M_bc)}/tháng. Dấu ★ là cách ít lãi nhất.")
            kieu, loi_goi_y = goi_y_so_sanh(kq_bc)
            getattr(st, kieu)(loi_goi_y)
            st.dataframe(dinh_dang_bang(bang_so_sanh(kq_bc)), hide_index=True)
            # chi ve cac cach da tra het no, de so lieu so sanh duoc voi nhau
            xong = pd.DataFrame([{"Phương án": NHAN_CL[k_["chien_luoc"]].split(" (")[0],
                                  "Tổng lãi": k_["tong_tien_lai"], "Số tháng": k_["so_thang"]}
                                 for k_ in kq_bc["bang_so_sanh"] if k_["trang_thai"] == "hoan_tat"])
            if not xong.empty:
                trai, phai = st.columns(2)
                trai.markdown("**Tổng tiền lãi (VNĐ)**")
                trai.altair_chart(bieu_do_cot(xong, "Phương án", "Tổng lãi"), width="stretch", key="bc_lai")
                phai.markdown("**Số tháng để hết nợ**")
                phai.altair_chart(bieu_do_cot(xong, "Phương án", "Số tháng"), width="stretch", key="bc_thang")

        st.subheader("3. Mức trả tối thiểu để hết nợ đúng hạn")
        kq_m, ts_m = st.session_state.get("ket_qua_ns"), st.session_state.get("ns_tham_so")
        if not (kq_m and ts_m):
            st.info("Bấm “Tìm mức trả tối thiểu” ở tab Ngân sách tối thiểu để thêm phần này.")
        else:
            m_raw = kq_m.get("ngan_sach_toi_thieu")
            mp = kq_m.get("ket_qua_mo_phong")
            st.container(key="bang_m").table(pd.DataFrame([
                ("Mục tiêu", f"Hết nợ trong {ts_m['so_thang']} tháng"),
                ("Cách trả", NHAN_CL[ts_m["chien_luoc"]].split(" (")[0]),
                ("Kết quả", NHAN_TT_M.get(kq_m["trang_thai"], kq_m["trang_thai"])),
                ("Số tiền mỗi tháng", vnd(math.ceil(m_raw)) if m_raw is not None else "Không xác định"),
                ("Số tháng dự kiến", str(mp["so_thang"]) if mp else "–"),
                ("Tổng tiền lãi", vnd(mp["tong_tien_lai"]) if mp else "–"),
            ], columns=["Nội dung", "Giá trị"]).set_index("Nội dung"))

# ghi sau cung, khi moi thao tac them / xoa / nap da xong
kho(json.dumps(_ban_ghi_chuan(), ensure_ascii=False))

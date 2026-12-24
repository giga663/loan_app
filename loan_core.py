"""
Module lõi cho Đề tài 3: Quản lý các khoản vay cá nhân (học phần BAF713).

Thiết kế theo nguyên tắc Pure Core:
- Không chứa lệnh giao diện như input(), print(), hay streamlit.
- Dùng chung duy nhất 1 bộ hàm lõi cho cả Menu dòng lệnh (CLI) lẫn Web app (Streamlit).
"""

from __future__ import annotations

import csv
import heapq
import math
from datetime import date, datetime
from operator import itemgetter
from typing import Any, Dict, List, Optional, Tuple

# --- Hằng số cấu hình & ngưỡng nghiệp vụ (khóa theo Đặc tả v1.0) ---
NGAY_THAM_CHIEU_MAC_DINH = date(2026, 12, 21)
NGUONG_DU_NO = 10_000_000_000.0      # Cảnh báo khi dư nợ > 10 tỷ VNĐ (TC09b)
NGUONG_LAI_THANG = 0.04              # Cảnh báo khi lãi suất > 4%/tháng dạng thập phân (TC09b)
NGUONG_SAP_DEN_HAN = 7               # Ngưỡng sắp đến hạn: 0 <= số ngày <= 7 (GĐ-07)
NGUONG_TAT_TOAN = 1.0                # Dư nợ <= 1,0 VNĐ coi như tất toán, gán về 0 (GĐ-03)
MAX_THANG = 360                      # Trần số tháng mô phỏng tối đa: 30 năm (GĐ-05)
MAX_DO_DAI_TEN = 100                 # Độ dài tối đa tên khoản vay (cắt gọn nếu vượt quá)
SO_SANH_REL_TOL = 1e-9               # Sai số tương đối an toàn cho float64 ở quy mô lớn
SO_SANH_ABS_TOL = 1e-2               # Sai số tuyệt đối 0,01 VNĐ khi xét hòa tiền lãi
SO_CHU_SO_SO_SANH_LS = 12            # Số chữ số làm tròn khóa so sánh LS (tránh lệch 1 ULP)

# --- Tập giá trị hợp lệ (enum) & thứ tự cột chuẩn ---
LOAI_VAY_HOP_LE = ("vay_ngan_hang", "vay_tieu_dung", "the_tin_dung")
DON_VI_LS_HOP_LE = ("%/nam", "%/thang")
TRANG_THAI_HOP_LE = ("chua_den_han", "sap_den_han", "qua_han", "da_tat_toan")

_LOAI_VAY_SET = frozenset(LOAI_VAY_HOP_LE)
_DON_VI_LS_SET = frozenset(DON_VI_LS_HOP_LE)
_TRANG_THAI_SET = frozenset(TRANG_THAI_HOP_LE)

COT_BAT_BUOC = (
    "ma_vay",
    "loai_vay",
    "du_no_hien_tai",
    "lai_suat",
    "don_vi_lai_suat",
    "ngay_den_han",
    "trang_thai",
    "khoan_tra_toi_thieu",
)

COT_CHUAN = (
    "ma_vay",
    "loai_vay",
    "du_no_hien_tai",
    "lai_suat",
    "don_vi_lai_suat",
    "ngay_den_han",
    "trang_thai",
    "khoan_tra_toi_thieu",
    "ten_khoan_vay",
    "to_chuc_cho_vay",
)

# --- Danh mục chiến lược trả nợ & quy tắc ưu tiên khi hòa ---
CHIEN_LUOC_CUNG_M = ("snowball", "avalanche", "thu_tu_nhap")
CHIEN_LUOC_HOP_LE = ("snowball", "avalanche", "thu_tu_nhap", "chi_tra_toi_thieu")
_CHIEN_LUOC_CUNG_M_SET = frozenset(CHIEN_LUOC_CUNG_M)
_CHIEN_LUOC_HOP_LE_SET = frozenset(CHIEN_LUOC_HOP_LE)
THU_TU_UU_TIEN_HOA = {"avalanche": 0, "snowball": 1, "thu_tu_nhap": 2}

# --- Định dạng ngày chuẩn cấp module (tránh cấp phát lặp lại mỗi lần gọi) ---
_CAC_DINH_DANG_NGAY = (
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
)
_TIEU_CHI_SAP_XEP_SET = frozenset(("lai_suat", "du_no", "ngay_den_han"))

# ==============================================================================
# PHẦN 2: HÀM PHỤ TRỢ CHUẨN HÓA, CHỈ MỤC BẢNG BĂM & TRA CỨU
# ==============================================================================


def _la_bool(gia_tri: Any) -> bool:
    """Nhận diện cả Python bool lẫn numpy.bool_ / numpy.bool (NumPy 1.x & 2.x)."""
    if isinstance(gia_tri, bool):
        return True
    t = type(gia_tri)
    return t.__name__ in ("bool", "bool_") and (
        t.__module__ == "numpy" or t.__module__.startswith("numpy.")
    )


def _la_gia_tri_thieu(gia_tri: Any) -> bool:
    """Kiểm tra giá trị thiếu an toàn cho None, chuỗi rỗng, NaN, pd.NA, pd.NaT, np.bool_, 10**400."""
    if gia_tri is None:
        return True
    if _la_bool(gia_tri):
        return False
    if isinstance(gia_tri, str):
        return not gia_tri.strip()
    if isinstance(gia_tri, float):
        return math.isnan(gia_tri)
    if type(gia_tri).__name__ in ("NAType", "NaTType"):
        return True
    try:
        return math.isnan(float(gia_tri))
    except OverflowError:
        return False
    except (TypeError, ValueError):
        return False


def _la_so_nguyen_hop_le(gia_tri: Any, toi_thieu: int = 0) -> bool:
    """Kiểm tra số nguyên >= toi_thieu, loại trừ bool và numpy.bool_."""
    return not _la_bool(gia_tri) and isinstance(gia_tri, int) and gia_tri >= toi_thieu


def _la_nguong_ngay_hop_le(nguong: Any) -> bool:
    """Kiểm tra nguong_sap_den_han là số nguyên >= 0 (loại trừ bool)."""
    return _la_so_nguyen_hop_le(nguong, toi_thieu=0)


def _chuyen_doi_so_thuc(gia_tri: Any) -> Optional[float]:
    """
    Ép kiểu sang float hữu hạn.
    - Chặn bool / numpy.bool_, None, NaN, Inf, -Inf và số nguyên quá lớn (OverflowError).
    - Chuẩn hóa -0.0 về 0.0 để tránh hiển thị bất thường trong thông báo lỗi.
    """
    if _la_bool(gia_tri) or _la_gia_tri_thieu(gia_tri):
        return None
    if isinstance(gia_tri, str):
        chuoi = gia_tri.strip()
        if not chuoi:
            return None
        dau_vao: Any = chuoi
    else:
        dau_vao = gia_tri
    try:
        so = float(dau_vao)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(so):
        return None
    return 0.0 if so == 0.0 else so


def _chuyen_doi_ngay(gia_tri: Any) -> Optional[date]:
    """
    Chuẩn hóa ngày đến hạn về datetime.date.
    Hỗ trợ: datetime / pandas.Timestamp, date, YYYY-MM-DD, DD/MM/YYYY,
    chuỗi có giờ và chuỗi ISO 8601 có phần thập phân giây hoặc múi giờ (Z, +HH:MM).
    """
    if _la_bool(gia_tri) or _la_gia_tri_thieu(gia_tri):
        return None
    if isinstance(gia_tri, datetime):
        return gia_tri.date()
    if isinstance(gia_tri, date):
        return gia_tri
    if isinstance(gia_tri, str):
        chuoi = gia_tri.strip()
        if not chuoi:
            return None
        for fmt in _CAC_DINH_DANG_NGAY:
            try:
                return datetime.strptime(chuoi, fmt).date()
            except ValueError:
                continue
        # Nhánh dự phòng ISO 8601 có phần mili-giây hoặc múi giờ (vd: 2026-12-25T14:30:00.5+07:00)
        if "-" in chuoi and ("T" in chuoi or " " in chuoi) and len(chuoi) >= 10:
            iso_str = chuoi[:-1] + "+00:00" if chuoi.endswith(("Z", "z")) else chuoi
            try:
                return datetime.fromisoformat(iso_str).date()
            except ValueError:
                return None
    return None


def chuan_hoa_ma_vay(ma_vay: Any) -> str:
    """Chuẩn hóa mã khoản vay: cắt khoảng trắng hai đầu và viết hoa."""
    if _la_bool(ma_vay) or _la_gia_tri_thieu(ma_vay):
        return ""
    return str(ma_vay).strip().upper()


def quy_doi_lai_suat_thang(lai_suat: float, don_vi_lai_suat: str) -> float:
    """Quy đổi lãi suất niêm yết về dạng thập phân/tháng theo GĐ-02."""
    r_val = _chuyen_doi_so_thuc(lai_suat)
    if r_val is None or r_val < 0.0:
        raise ValueError("lai_suat phai la so huu han >= 0.")
    don_vi = str(don_vi_lai_suat).strip().lower()
    if don_vi == "%/nam":
        kq = r_val / 1200.0
    elif don_vi == "%/thang":
        kq = r_val / 100.0
    else:
        raise ValueError(f"don_vi_lai_suat khong hop le: {don_vi_lai_suat!r}.")
    return 0.0 if kq == 0.0 else kq


def _tao_khoa_heap2(kv: Dict[str, Any], idx: int, chien_luoc: str) -> Tuple[Any, ...]:
    """Tao tuple uu tien cho Heap 2 (uu tien _neg_r_khoa tinh san trong mo phong)."""
    if chien_luoc == "thu_tu_nhap":
        return (kv["thu_tu_nhap"], idx)
    neg_r = kv.get("_neg_r_khoa")
    if neg_r is None:
        r_thang = kv.get("lai_suat_thang", kv.get("lai_suat_thang_chuan"))
        if r_thang is None:
            raise KeyError("Thieu khoa '_neg_r_khoa' hoac 'lai_suat_thang' trong kv.")
        neg_r = -round(float(r_thang), SO_CHU_SO_SO_SANH_LS)
    if chien_luoc == "snowball":
        return (kv["du_no"], neg_r, kv["thu_tu_nhap"], idx)
    if chien_luoc == "avalanche":
        return (neg_r, kv["du_no"], kv["thu_tu_nhap"], idx)
    raise ValueError(f"Chien luoc khong hop le cho Heap 2: {chien_luoc}")


def _tao_ket_qua_chuan(
    chien_luoc: str,
    trang_thai: str,
    so_thang: int,
    tong_tien_lai: float,
    tong_tien_tra: float,
    tong_du_no_con_lai: float,
    canh_bao: Optional[str],
    lich_su: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Đóng gói kết quả mô phỏng với đúng 8 khóa chuẩn."""
    return {
        "chien_luoc": chien_luoc,
        "trang_thai": trang_thai,
        "so_thang": so_thang,
        "tong_tien_lai": tong_tien_lai,
        "tong_tien_tra": tong_tien_tra,
        "tong_du_no_con_lai": tong_du_no_con_lai,
        "canh_bao": canh_bao,
        "lich_su": lich_su,
    }


def dung_chi_muc_ma(ds_khoan_vay: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """
    Xây dựng chỉ mục bảng băm O(n) theo ma_vay.
    Giữ bản ghi đầu tiên nếu đầu vào chưa qua validate có trùng mã (nhất quán với tìm tuần tự).
    """
    chi_muc: Dict[str, Dict[str, Any]] = {}
    for kv in ds_khoan_vay:
        ma = kv["ma_vay"]
        if ma not in chi_muc:
            chi_muc[ma] = kv
    return chi_muc


def tim_khoan_vay_tuan_tu(
    ds_khoan_vay: List[Dict[str, Any]],
    ma_vay: Any,
    da_chuan_hoa: bool = False,
) -> Optional[Dict[str, Any]]:
    """Tra cứu tuyến tính O(n) trên list theo ma_vay (đối chứng Thực nghiệm 1A)."""
    ma_tim = ma_vay if da_chuan_hoa else chuan_hoa_ma_vay(ma_vay)
    if not ma_tim:
        return None
    for kv in ds_khoan_vay:
        if kv["ma_vay"] == ma_tim:
            return kv
    return None


def tim_khoan_vay_theo_ma(
    chi_muc_ma: Dict[str, Dict[str, Any]],
    ma_vay: Any,
    da_chuan_hoa: bool = False,
) -> Optional[Dict[str, Any]]:
    """Tra cứu bảng băm O(1) trung bình trên dict theo ma_vay (Thực nghiệm 1B)."""
    ma_tim = ma_vay if da_chuan_hoa else chuan_hoa_ma_vay(ma_vay)
    if not ma_tim:
        return None
    return chi_muc_ma.get(ma_tim)

# ==============================================================================
# PHẦN 3: SẮP XẾP, HEAP 1 (NHẮC LỊCH), MÔ PHỎNG HEAP 2 & SO SÁNH PHƯƠNG ÁN
# ==============================================================================


def _lay_ngay_hop_le(kv: Dict[str, Any]) -> date:
    """Chuyen ngay_den_han sang date; nem ValueError neu sai dinh dang hoac None."""
    val = kv.get("ngay_den_han")
    if type(val) is date:
        return val
    ngay = _chuyen_doi_ngay(val)
    if ngay is None:
        raise ValueError(f"ngay_den_han khong hop le o ma_vay '{kv.get('ma_vay')}'.")
    return ngay


def sap_xep_khoan_vay(
    ds_khoan_vay: List[Dict[str, Any]],
    tieu_chi: str,
    giam_dan: bool = False,
) -> List[Dict[str, Any]]:
    """Ham 2: Sap xep on dinh (Timsort) tren ban sao, giu thu_tu_nhap khi hoa khoa."""
    if tieu_chi not in ("lai_suat", "du_no", "ngay_den_han"):
        raise ValueError(f"Tieu chi sap xep khong hop le: {tieu_chi}")
    if not ds_khoan_vay:
        return []

    ban_sao = list(ds_khoan_vay)
    ban_sao.sort(key=itemgetter("thu_tu_nhap"))

    if tieu_chi == "lai_suat":
        ban_sao.sort(
            key=lambda kv: round(kv["lai_suat_thang_chuan"], SO_CHU_SO_SO_SANH_LS),
            reverse=giam_dan,
        )
    elif tieu_chi == "du_no":
        ban_sao.sort(key=itemgetter("du_no_hien_tai"), reverse=giam_dan)
    else:
        ban_sao.sort(key=_lay_ngay_hop_le, reverse=giam_dan)
    return ban_sao


def lay_hang_doi_nhac_lich(
    ds_khoan_vay: List[Dict[str, Any]],
    ngay_tham_chieu: Any,
    k: Optional[int] = None,
    nguong_sap_den_han: int = NGUONG_SAP_DEN_HAN,
) -> List[Dict[str, Any]]:
    """
    Ham 3: Hang doi uu tien 1 (Min-Heap) nhac lich theo ngay_den_han / Top-k.
    Dong nhat voi Ham 2: nem ValueError neu ngay_den_han cua khoan con no khong hop le.
    """
    if k is not None and (isinstance(k, bool) or not isinstance(k, int)):
        raise ValueError("k phai la so nguyen hoac None.")
    if (
        isinstance(nguong_sap_den_han, bool)
        or not isinstance(nguong_sap_den_han, int)
        or nguong_sap_den_han < 0
    ):
        raise ValueError("nguong_sap_den_han phai la so nguyen >= 0.")
    ngay_ref = _chuyen_doi_ngay(ngay_tham_chieu)
    if ngay_ref is None:
        raise ValueError("ngay_tham_chieu khong hop le.")
    if (k is not None and k <= 0) or not ds_khoan_vay:
        return []

    mang_heap: List[Tuple[date, int, int, int, str]] = []
    for chi_so_tam, kv in enumerate(ds_khoan_vay):
        if kv["du_no_hien_tai"] <= 0.0 or kv["trang_thai"] == "da_tat_toan":
            continue
        ngay_chuan = _lay_ngay_hop_le(kv)
        so_ngay = (ngay_chuan - ngay_ref).days
        if so_ngay < 0:
            nhan = "qua_han"
        elif so_ngay <= nguong_sap_den_han:
            nhan = "sap_den_han"
        else:
            nhan = "chua_den_han"
        mang_heap.append((ngay_chuan, kv["thu_tu_nhap"], chi_so_tam, so_ngay, nhan))

    heapq.heapify(mang_heap)
    so_luong = len(mang_heap) if k is None else min(k, len(mang_heap))

    ket_qua: List[Dict[str, Any]] = []
    for _ in range(so_luong):
        _, _, chi_so_tam, so_ngay, nhan = heapq.heappop(mang_heap)
        ban_ghi_kq = dict(ds_khoan_vay[chi_so_tam])
        ban_ghi_kq["so_ngay_con_lai"] = so_ngay
        ban_ghi_kq["nhan_canh_bao"] = nhan
        ket_qua.append(ban_ghi_kq)
    return ket_qua


def _chay_mo_phong_noi_bo(
    ds_khoan_vay: List[Dict[str, Any]],
    chien_luoc: str,
    ngan_sach_thang: float,
    max_thang: int,
    luu_lich_su: bool,
    dung_heap: bool,
    giu_thu_tu_da_sap: bool = False,
) -> Dict[str, Any]:
    """Lõi mô phỏng trả nợ nhiều kỳ theo từng tháng (dùng chung cho 2B, 2A và 2A-adaptive)."""
    if chien_luoc not in _CHIEN_LUOC_HOP_LE_SET:
        raise ValueError(f"chien_luoc khong hop le: {chien_luoc!r}.")
    if not _la_so_nguyen_hop_le(max_thang, toi_thieu=1):
        raise ValueError("max_thang phai la so nguyen >= 1.")

    ds_lam_viec: List[Dict[str, Any]] = [
        {
            "ma_vay": kv["ma_vay"],
            "du_no": float(kv["du_no_hien_tai"]),
            "lai_suat_thang": float(kv["lai_suat_thang_chuan"]),
            "_neg_r_khoa": -round(float(kv["lai_suat_thang_chuan"]), SO_CHU_SO_SO_SANH_LS),
            "khoan_tra_toi_thieu": float(kv["khoan_tra_toi_thieu"]),
            "thu_tu_nhap": int(kv["thu_tu_nhap"]),
        }
        for kv in ds_khoan_vay
        if kv["du_no_hien_tai"] > 0.0 and kv["trang_thai"] != "da_tat_toan"
    ]
    if not ds_lam_viec:
        return _tao_ket_qua_chuan(chien_luoc, "da_tat_toan_tu_dau", 0, 0.0, 0.0, 0.0, None, [])

    if chien_luoc != "chi_tra_toi_thieu":
        m_val = _chuyen_doi_so_thuc(ngan_sach_thang)
        if m_val is None or m_val <= 0.0:
            du_no_hien_co = sum(kv["du_no"] for kv in ds_lam_viec)
            return _tao_ket_qua_chuan(
                chien_luoc,
                "ngan_sach_khong_hop_le",
                0,
                0.0,
                0.0,
                du_no_hien_co,
                "Ngan sach hang thang M phai la so huu han > 0.",
                [],
            )
    else:
        m_val = 0.0

    if chien_luoc == "snowball":
        key_adaptive = itemgetter("du_no", "_neg_r_khoa", "thu_tu_nhap")
    elif chien_luoc == "avalanche":
        key_adaptive = itemgetter("_neg_r_khoa", "du_no", "thu_tu_nhap")
    else:
        key_adaptive = itemgetter("thu_tu_nhap")

    thang = 0
    tong_tien_lai = 0.0
    tong_tien_tra = 0.0
    lich_su: List[Dict[str, Any]] = []

    while ds_lam_viec and thang < max_thang:
        thang += 1
        tong_lai_thang = 0.0
        tong_p_min_thang = 0.0
        tam_tinh: List[Tuple[float, float]] = []

        # Bước 1: Tính lãi và P_min từng khoản bằng (b + lai_i) để khớp ULP với tim_ngan_sach_toi_thieu
        for kv in ds_lam_viec:
            b = kv["du_no"]
            lai_i = b * kv["lai_suat_thang"]
            tong_lai_thang += lai_i
            p_min_i = min(kv["khoan_tra_toi_thieu"], b + lai_i)
            tong_p_min_thang += p_min_i
            tam_tinh.append((lai_i, p_min_i))

        # Chốt chặn tràn số float64 khi lãi phát sinh cực lớn
        if not math.isfinite(tong_lai_thang) or not math.isfinite(tong_p_min_thang):
            du_no_con_lai = sum(kv["du_no"] for kv in ds_lam_viec)
            return _tao_ket_qua_chuan(
                chien_luoc,
                "khong_the_giam_du_no",
                thang - 1,
                tong_tien_lai,
                tong_tien_tra,
                du_no_con_lai,
                f"Thang {thang}: Tien lai qua lon gay tran so float64.",
                lich_su,
            )

        # Bước 2: Chốt chặn biên GĐ-05 (áp dụng cho cả nhóm cùng M lẫn chi_tra_toi_thieu)
        if chien_luoc != "chi_tra_toi_thieu":
            if m_val < tong_p_min_thang:
                du_no_con_lai = sum(kv["du_no"] for kv in ds_lam_viec)
                return _tao_ket_qua_chuan(
                    chien_luoc,
                    "thieu_ngan_sach_toi_thieu",
                    thang - 1,
                    tong_tien_lai,
                    tong_tien_tra,
                    du_no_con_lai,
                    f"Thang {thang}: Ngan sach M < tong P_min bat buoc.",
                    lich_su,
                )
            if m_val <= tong_lai_thang:
                du_no_con_lai = sum(kv["du_no"] for kv in ds_lam_viec)
                return _tao_ket_qua_chuan(
                    chien_luoc,
                    "khong_the_giam_du_no",
                    thang - 1,
                    tong_tien_lai,
                    tong_tien_tra,
                    du_no_con_lai,
                    f"Thang {thang}: Ngan sach M <= tong tien lai phat sinh.",
                    lich_su,
                )
        elif tong_p_min_thang <= tong_lai_thang:
            du_no_con_lai = sum(kv["du_no"] for kv in ds_lam_viec)
            return _tao_ket_qua_chuan(
                chien_luoc,
                "khong_the_giam_du_no",
                thang - 1,
                tong_tien_lai,
                tong_tien_tra,
                du_no_con_lai,
                f"Thang {thang}: Tong P_min <= tong tien lai phat sinh, du no khong giam.",
                lich_su,
            )

        # Bước 3: Cộng lãi và trừ P_min bắt buộc cho từng khoản
        tong_da_tra_thang = tong_p_min_thang
        for kv, (lai_i, p_min_i) in zip(ds_lam_viec, tam_tinh):
            du_no_moi = (kv["du_no"] + lai_i) - p_min_i
            kv["du_no"] = 0.0 if du_no_moi <= NGUONG_TAT_TOAN else du_no_moi

        # Bước 4: Phân bổ phần tiền dư (cascade ngay trong cùng tháng)
        if chien_luoc != "chi_tra_toi_thieu":
            tien_du = m_val - tong_p_min_thang
            if tien_du > 0.0:
                if dung_heap:
                    # Thực nghiệm 2B: Min-Heap dựng lại mỗi tháng (mặc định vận hành)
                    heap = [
                        _tao_khoa_heap2(kv, idx, chien_luoc)
                        for idx, kv in enumerate(ds_lam_viec)
                        if kv["du_no"] > 0.0
                    ]
                    heapq.heapify(heap)
                    while tien_du > 0.0 and heap:
                        phan_tu = heapq.heappop(heap)
                        kv_dich = ds_lam_viec[phan_tu[-1]]
                        so_tien_don = min(tien_du, kv_dich["du_no"])
                        kv_dich["du_no"] -= so_tien_don
                        tien_du -= so_tien_don
                        tong_da_tra_thang += so_tien_don
                        if kv_dich["du_no"] <= NGUONG_TAT_TOAN:
                            kv_dich["du_no"] = 0.0
                elif giu_thu_tu_da_sap:
                    # Thực nghiệm 2A-adaptive: sắp trực tiếp trên ds_lam_viec để giữ thứ tự qua các tháng.
                    # Thực nghiệm Colab n=10.000 (median): Avalanche nhanh hơn 2A ~3,5% nhưng vẫn chậm hơn
                    # Heap 2B; Snowball chậm hơn 2A ~2,2% và có độ lệch chuẩn (std) thấp hơn Avalanche.
                    ds_lam_viec.sort(key=key_adaptive)
                    for kv_dich in ds_lam_viec:
                        if tien_du <= 0.0:
                            break
                        if kv_dich["du_no"] <= 0.0:
                            continue
                        so_tien_don = min(tien_du, kv_dich["du_no"])
                        kv_dich["du_no"] -= so_tien_don
                        tien_du -= so_tien_don
                        tong_da_tra_thang += so_tien_don
                        if kv_dich["du_no"] <= NGUONG_TAT_TOAN:
                            kv_dich["du_no"] = 0.0
                else:
                    # Thực nghiệm 2A mặc định: dựng mới mảng khóa theo thứ tự hiện tại mỗi tháng
                    cac_khoa = [
                        _tao_khoa_heap2(kv, idx, chien_luoc)
                        for idx, kv in enumerate(ds_lam_viec)
                        if kv["du_no"] > 0.0
                    ]
                    cac_khoa.sort()
                    for phan_tu in cac_khoa:
                        if tien_du <= 0.0:
                            break
                        kv_dich = ds_lam_viec[phan_tu[-1]]
                        so_tien_don = min(tien_du, kv_dich["du_no"])
                        kv_dich["du_no"] -= so_tien_don
                        tien_du -= so_tien_don
                        tong_da_tra_thang += so_tien_don
                        if kv_dich["du_no"] <= NGUONG_TAT_TOAN:
                            kv_dich["du_no"] = 0.0

        # Bước 5: Loại khoản đã tất toán khỏi danh sách làm việc và ghi nhận lịch sử tháng
        ds_lam_viec = [kv for kv in ds_lam_viec if kv["du_no"] > 0.0]
        tong_tien_lai += tong_lai_thang
        tong_tien_tra += tong_da_tra_thang

        if not math.isfinite(tong_tien_lai) or not math.isfinite(tong_tien_tra):
            du_no_con_lai = sum(kv["du_no"] for kv in ds_lam_viec)
            return _tao_ket_qua_chuan(
                chien_luoc,
                "khong_the_giam_du_no",
                thang - 1,
                tong_tien_lai,
                tong_tien_tra,
                du_no_con_lai,
                f"Thang {thang}: Tong tien lai/tra cong don vuot gioi han float64.",
                lich_su,
            )

        if luu_lich_su:
            lich_su.append(
                {
                    "thang": thang,
                    "tong_lai_thang": tong_lai_thang,
                    "tong_p_min_thang": tong_p_min_thang,
                    "tong_da_tra_thang": tong_da_tra_thang,
                    "du_no_cuoi_thang": sum(kv["du_no"] for kv in ds_lam_viec),
                    "so_khoan_con_no": len(ds_lam_viec),
                }
            )

    du_no_con_lai = sum(kv["du_no"] for kv in ds_lam_viec)
    if ds_lam_viec:
        return _tao_ket_qua_chuan(
            chien_luoc,
            "chua_tat_toan_sau_max_thang",
            thang,
            tong_tien_lai,
            tong_tien_tra,
            du_no_con_lai,
            f"Dat tran MAX_THANG = {max_thang} nhung van con du no.",
            lich_su,
        )
    return _tao_ket_qua_chuan(
        chien_luoc,
        "hoan_tat",
        thang,
        tong_tien_lai,
        tong_tien_tra,
        0.0,
        None,
        lich_su,
    )


def mo_phong_tra_no(
    ds_khoan_vay: List[Dict[str, Any]],
    chien_luoc: str,
    ngan_sach_thang: float,
    max_thang: int = MAX_THANG,
    luu_lich_su: bool = True,
) -> Dict[str, Any]:
    """Hàm 4: Mô phỏng trả nợ dùng Hàng đợi ưu tiên Heap 2 (heapify mỗi tháng — Thực nghiệm 2B)."""
    return _chay_mo_phong_noi_bo(
        ds_khoan_vay,
        chien_luoc,
        ngan_sach_thang,
        max_thang,
        luu_lich_su,
        dung_heap=True,
        giu_thu_tu_da_sap=False,
    )


def mo_phong_tra_no_sort_moi_thang(
    ds_khoan_vay: List[Dict[str, Any]],
    chien_luoc: str,
    ngan_sach_thang: float,
    max_thang: int = MAX_THANG,
    luu_lich_su: bool = True,
    giu_thu_tu_da_sap: bool = False,
) -> Dict[str, Any]:
    """Đối chứng Thực nghiệm 2A (Timsort mỗi tháng; bật giu_thu_tu_da_sap=True cho 2A-adaptive)."""
    return _chay_mo_phong_noi_bo(
        ds_khoan_vay,
        chien_luoc,
        ngan_sach_thang,
        max_thang,
        luu_lich_su,
        dung_heap=False,
        giu_thu_tu_da_sap=giu_thu_tu_da_sap,
    )


def so_sanh_phuong_an(
    ds_khoan_vay: List[Dict[str, Any]],
    ngan_sach_thang: float,
    max_thang: int = MAX_THANG,
) -> Dict[str, Any]:
    """
    Hàm 5: So sánh 3 phương án cùng ngân sách M + 1 phương án chi_tra_toi_thieu (tách nhóm GĐ-08).
    - chenh_lech_lai / chenh_lech_thang chỉ tính cho nhóm cung_ngan_sach_M khi cả hai hoàn tất.
    - chi_tra_toi_thieu luôn thuộc nhóm tham_khao_p_min và có chênh lệch = None.
    """
    bang_so_sanh: List[Dict[str, Any]] = []
    ket_qua_theo_ten: Dict[str, Dict[str, Any]] = {}

    for cl in CHIEN_LUOC_CUNG_M:
        kq = mo_phong_tra_no(ds_khoan_vay, cl, ngan_sach_thang, max_thang=max_thang)
        kq["nhom"] = "cung_ngan_sach_M"
        kq["nhom_ngan_sach"] = "Cùng ngân sách M"
        bang_so_sanh.append(kq)
        ket_qua_theo_ten[cl] = kq

    kq_baseline = ket_qua_theo_ten["thu_tu_nhap"]
    for cl in CHIEN_LUOC_CUNG_M:
        kq = ket_qua_theo_ten[cl]
        if kq["trang_thai"] == "hoan_tat" and kq_baseline["trang_thai"] == "hoan_tat":
            kq["chenh_lech_lai"] = kq["tong_tien_lai"] - kq_baseline["tong_tien_lai"]
            kq["chenh_lech_thang"] = kq["so_thang"] - kq_baseline["so_thang"]
        else:
            kq["chenh_lech_lai"] = None
            kq["chenh_lech_thang"] = None

    tap_hoan_tat = [kq for kq in bang_so_sanh if kq["trang_thai"] == "hoan_tat"]
    if tap_hoan_tat:
        min_lai = min(kq["tong_tien_lai"] for kq in tap_hoan_tat)
        cac_phuong_an_toi_uu = [
            kq["chien_luoc"]
            for kq in tap_hoan_tat
            if math.isclose(
                kq["tong_tien_lai"],
                min_lai,
                rel_tol=SO_SANH_REL_TOL,
                abs_tol=SO_SANH_ABS_TOL,
            )
        ]
        ung_vien = [kq for kq in tap_hoan_tat if kq["chien_luoc"] in cac_phuong_an_toi_uu]
        phuong_an_dai_dien: Optional[str] = min(
            ung_vien,
            key=lambda x: (x["so_thang"], THU_TU_UU_TIEN_HOA[x["chien_luoc"]]),
        )["chien_luoc"]
    else:
        cac_phuong_an_toi_uu = []
        phuong_an_dai_dien = None

    kq_toi_thieu = mo_phong_tra_no(ds_khoan_vay, "chi_tra_toi_thieu", 0.0, max_thang=max_thang)
    kq_toi_thieu["nhom"] = "tham_khao_p_min"
    kq_toi_thieu["nhom_ngan_sach"] = "Chi theo P_min (chỉ tham khảo)"
    kq_toi_thieu["chenh_lech_lai"] = None
    kq_toi_thieu["chenh_lech_thang"] = None
    bang_so_sanh.append(kq_toi_thieu)
    ket_qua_theo_ten["chi_tra_toi_thieu"] = kq_toi_thieu

    ghi_chu = (
        "Chỉ 3 phương án cùng ngân sách M (snowball, avalanche, thu_tu_nhap) được xếp hạng công bằng "
        "(chênh lệch lãi/tháng so với mốc thu_tu_nhap). Phương án chi_tra_toi_thieu có dòng tiền trả "
        "mỗi tháng khác M nên chỉ dùng để tham khảo."
    )
    return {
        "bang_so_sanh": bang_so_sanh,
        "ket_qua_theo_ten": ket_qua_theo_ten,
        "cac_phuong_an_toi_uu": cac_phuong_an_toi_uu,
        "phuong_an_dai_dien": phuong_an_dai_dien,
        "ghi_chu": ghi_chu,
    }


def tim_ngan_sach_toi_thieu(
    ds_khoan_vay: List[Dict[str, Any]],
    chien_luoc: str,
    so_thang_muc_tieu: int,
    sai_so: float = 1000.0,
    max_thang: int = MAX_THANG,
) -> Dict[str, Any]:
    """
    [Mở rộng] Tìm kiếm nhị phân trên đáp án: tìm M* tối thiểu để tất toán trong <= so_thang_muc_tieu.
    - Validate cả max_thang, chien_luoc, so_thang_muc_tieu lẫn sai_so.
    - Dùng b + b * r khớp ULP với _chay_mo_phong_noi_bo và low + (high - low) / 2.0 chống tràn số.
    - Chống lặp vô hạn khi sai_so << ULP(float64) nhờ kiểm tra mid == low or mid == high.
    """
    if not _la_so_nguyen_hop_le(max_thang, toi_thieu=1):
        raise ValueError("max_thang phai la so nguyen >= 1.")
    if chien_luoc not in _CHIEN_LUOC_CUNG_M_SET:
        return {
            "trang_thai": "chien_luoc_khong_hop_le",
            "ngan_sach_toi_thieu": None,
            "ket_qua_mo_phong": None,
            "canh_bao": (
                "Chi ho tro chien luoc snowball, avalanche hoac thu_tu_nhap "
                "(khong ho tro chi_tra_toi_thieu)."
            ),
        }
    if (
        not _la_so_nguyen_hop_le(so_thang_muc_tieu, toi_thieu=1)
        or so_thang_muc_tieu > max_thang
    ):
        return {
            "trang_thai": "so_thang_muc_tieu_khong_hop_le",
            "ngan_sach_toi_thieu": None,
            "ket_qua_mo_phong": None,
            "canh_bao": f"so_thang_muc_tieu phai la so nguyen trong khoang [1, {max_thang}].",
        }
    sai_so_val = _chuyen_doi_so_thuc(sai_so)
    if sai_so_val is None or sai_so_val <= 0.0:
        raise ValueError("sai_so phai la so huu han > 0.")

    ds_con_no = [
        kv
        for kv in ds_khoan_vay
        if kv["du_no_hien_tai"] > 0.0 and kv["trang_thai"] != "da_tat_toan"
    ]
    if not ds_con_no:
        return {
            "trang_thai": "da_tat_toan_tu_dau",
            "ngan_sach_toi_thieu": 0.0,
            "ket_qua_mo_phong": mo_phong_tra_no(
                ds_khoan_vay, chien_luoc, 1.0, max_thang=so_thang_muc_tieu
            ),
            "canh_bao": None,
        }

    # Cận dưới L = tổng P_min kỳ 1; cận trên H = tổng (b + b * r) kỳ 1 (đủ tất toán ngay tháng 1)
    low = 0.0
    high = 0.0
    for kv in ds_con_no:
        b = float(kv["du_no_hien_tai"])
        tong_ky_1 = b + b * float(kv["lai_suat_thang_chuan"])
        low += min(float(kv["khoan_tra_toi_thieu"]), tong_ky_1)
        high += tong_ky_1

    if not math.isfinite(low) or not math.isfinite(high):
        return {
            "trang_thai": "khong_xac_nhan",
            "ngan_sach_toi_thieu": None,
            "ket_qua_mo_phong": None,
            "canh_bao": "Du no hoac tien lai ky 1 vuot gioi han float64.",
        }

    if low > 0.0:
        kq_low = mo_phong_tra_no(
            ds_khoan_vay, chien_luoc, low, max_thang=so_thang_muc_tieu, luu_lich_su=False
        )
        if kq_low["trang_thai"] == "hoan_tat":
            return {
                "trang_thai": "tim_thay",
                "ngan_sach_toi_thieu": low,
                "ket_qua_mo_phong": mo_phong_tra_no(
                    ds_khoan_vay, chien_luoc, low, max_thang=so_thang_muc_tieu, luu_lich_su=True
                ),
                "canh_bao": None,
            }

    for _ in range(100):
        if high - low <= sai_so_val:
            break
        mid = low + (high - low) / 2.0
        if mid == low or mid == high:
            break
        kq_mid = mo_phong_tra_no(
            ds_khoan_vay, chien_luoc, mid, max_thang=so_thang_muc_tieu, luu_lich_su=False
        )
        if kq_mid["trang_thai"] == "hoan_tat":
            high = mid
        else:
            low = mid

    kq_cuoi = mo_phong_tra_no(
        ds_khoan_vay, chien_luoc, high, max_thang=so_thang_muc_tieu, luu_lich_su=True
    )
    if kq_cuoi["trang_thai"] != "hoan_tat":
        return {
            "trang_thai": "khong_xac_nhan",
            "ngan_sach_toi_thieu": high,
            "ket_qua_mo_phong": kq_cuoi,
            "canh_bao": (
                f"Khong xac nhan duoc tat toan trong {so_thang_muc_tieu} thang tai can tren "
                f"(trang thai: {kq_cuoi['trang_thai']})."
            ),
        }
    return {
        "trang_thai": "tim_thay",
        "ngan_sach_toi_thieu": high,
        "ket_qua_mo_phong": kq_cuoi,
        "canh_bao": None,
    }

# ==============================================================================
# PHẦN 4: TIỀN XỬ LÝ, ĐỌC EXCEL/CSV, THÊM KHOẢN VAY & ĐỊNH DẠNG VNĐ
# ==============================================================================


def _tinh_trang_thai_tu_ngay(
    ngay_den_han: date,
    ngay_ref: date,
    nguong_sap_den_han: int,
) -> str:
    """Tính lại trạng thái đến hạn cho khoản còn dư nợ theo mốc ngay_ref."""
    so_ngay = (ngay_den_han - ngay_ref).days
    if so_ngay < 0:
        return "qua_han"
    if so_ngay <= nguong_sap_den_han:
        return "sap_den_han"
    return "chua_den_han"


def _chuan_hoa_mot_ban_ghi(
    ban_ghi: Any,
    stt_dong: int,
    thu_tu_nhap: int,
    ngay_ref: date,
    nguong_sap_den_han: int,
    tap_ma_da_co: set[str],
) -> Tuple[Optional[Dict[str, Any]], List[str], List[str]]:
    """Kiểm tra và chuẩn hóa 1 bản ghi thô. Trả về (ban_ghi_sach | None, ds_loi, ds_canh_bao)."""
    if not isinstance(ban_ghi, dict):
        return None, [f"Dong {stt_dong}: Ban ghi phai la dictionary."], []

    ds_loi: List[str] = []
    ds_cb: List[str] = []

    ma_vay = chuan_hoa_ma_vay(ban_ghi.get("ma_vay"))
    tien_to = f"Dong {stt_dong} ({ma_vay})" if ma_vay else f"Dong {stt_dong}"

    # 1. Kiểm tra các trường bắt buộc không bị thiếu
    for cot in COT_BAT_BUOC:
        if cot not in ban_ghi or _la_gia_tri_thieu(ban_ghi.get(cot)):
            ds_loi.append(f"{tien_to}: Thieu truong bat buoc '{cot}'.")

    # 2. Kiểm tra mã vay không rỗng và không trùng
    if "ma_vay" in ban_ghi and not _la_gia_tri_thieu(ban_ghi.get("ma_vay")):
        if not ma_vay:
            ds_loi.append(f"Dong {stt_dong}: ma_vay khong duoc rong.")
        elif ma_vay in tap_ma_da_co:
            ds_loi.append(f"{tien_to}: Trung ma_vay '{ma_vay}'.")

    # 3. Kiểm tra enum loai_vay
    loai_val: Optional[str] = None
    raw_loai = ban_ghi.get("loai_vay")
    if "loai_vay" in ban_ghi and not _la_gia_tri_thieu(raw_loai):
        if _la_bool(raw_loai):
            ds_loi.append(f"{tien_to}: loai_vay khong hop le ({raw_loai!r}).")
        else:
            ung_vien_loai = str(raw_loai).strip().lower()
            if ung_vien_loai not in _LOAI_VAY_SET:
                ds_loi.append(f"{tien_to}: loai_vay khong hop le ({ung_vien_loai!r}).")
            else:
                loai_val = ung_vien_loai

    # 4. Kiểm tra du_no_hien_tai >= 0
    du_no_val: Optional[float] = None
    if "du_no_hien_tai" in ban_ghi and not _la_gia_tri_thieu(ban_ghi.get("du_no_hien_tai")):
        so_du_no = _chuyen_doi_so_thuc(ban_ghi.get("du_no_hien_tai"))
        if so_du_no is None or so_du_no < 0.0:
            ds_loi.append(f"{tien_to}: du_no_hien_tai khong hop le ({ban_ghi.get('du_no_hien_tai')!r}).")
        else:
            du_no_val = so_du_no
            if du_no_val > NGUONG_DU_NO:
                ds_cb.append(
                    f"{tien_to}: du_no_hien_tai vuot nguong {int(NGUONG_DU_NO):,} VND."
                )

    # 5. Kiểm tra lai_suat >= 0 và don_vi_lai_suat hợp lệ
    ls_val: Optional[float] = None
    if "lai_suat" in ban_ghi and not _la_gia_tri_thieu(ban_ghi.get("lai_suat")):
        so_ls = _chuyen_doi_so_thuc(ban_ghi.get("lai_suat"))
        if so_ls is None or so_ls < 0.0:
            ds_loi.append(f"{tien_to}: lai_suat khong hop le ({ban_ghi.get('lai_suat')!r}).")
        else:
            ls_val = so_ls

    dv_val: Optional[str] = None
    raw_dv = ban_ghi.get("don_vi_lai_suat")
    if "don_vi_lai_suat" in ban_ghi and not _la_gia_tri_thieu(raw_dv):
        if _la_bool(raw_dv):
            ds_loi.append(f"{tien_to}: don_vi_lai_suat khong hop le ({raw_dv!r}).")
        else:
            ung_vien_dv = str(raw_dv).strip().lower()
            if ung_vien_dv not in _DON_VI_LS_SET:
                ds_loi.append(f"{tien_to}: don_vi_lai_suat khong hop le ({ung_vien_dv!r}).")
            else:
                dv_val = ung_vien_dv

    r_thang: Optional[float] = None
    if ls_val is not None and dv_val is not None:
        r_thang = quy_doi_lai_suat_thang(ls_val, dv_val)
        if r_thang > NGUONG_LAI_THANG:
            ds_cb.append(
                f"{tien_to}: lai_suat_thang_chuan vuot nguong {NGUONG_LAI_THANG * 100:.1f}%/thang."
            )

    # 6. Kiểm tra ngay_den_han tồn tại hợp lệ trên lịch
    ngay_val: Optional[date] = None
    if "ngay_den_han" in ban_ghi and not _la_gia_tri_thieu(ban_ghi.get("ngay_den_han")):
        ngay_chuan = _chuyen_doi_ngay(ban_ghi.get("ngay_den_han"))
        if ngay_chuan is None:
            ds_loi.append(f"{tien_to}: ngay_den_han khong hop le ({ban_ghi.get('ngay_den_han')!r}).")
        else:
            ngay_val = ngay_chuan

    # 7. Kiểm tra enum trang_thai
    tt_val: Optional[str] = None
    raw_tt = ban_ghi.get("trang_thai")
    if "trang_thai" in ban_ghi and not _la_gia_tri_thieu(raw_tt):
        if _la_bool(raw_tt):
            ds_loi.append(f"{tien_to}: trang_thai khong hop le ({raw_tt!r}).")
        else:
            ung_vien_tt = str(raw_tt).strip().lower()
            if ung_vien_tt not in _TRANG_THAI_SET:
                ds_loi.append(f"{tien_to}: trang_thai khong hop le ({ung_vien_tt!r}).")
            else:
                tt_val = ung_vien_tt

    # 8. Kiểm tra khoan_tra_toi_thieu >= 0
    pmin_val: Optional[float] = None
    if "khoan_tra_toi_thieu" in ban_ghi and not _la_gia_tri_thieu(ban_ghi.get("khoan_tra_toi_thieu")):
        so_pmin = _chuyen_doi_so_thuc(ban_ghi.get("khoan_tra_toi_thieu"))
        if so_pmin is None or so_pmin < 0.0:
            ds_loi.append(
                f"{tien_to}: khoan_tra_toi_thieu khong hop le ({ban_ghi.get('khoan_tra_toi_thieu')!r})."
            )
        else:
            pmin_val = so_pmin

    # 9. Ràng buộc 2 chiều: du_no_hien_tai == 0 <=> trang_thai == 'da_tat_toan'
    if du_no_val is not None and tt_val is not None:
        if du_no_val == 0.0 and tt_val != "da_tat_toan":
            ds_loi.append(
                f"{tien_to}: Vi pham rang buoc 2 chieu (du_no_hien_tai = 0 nhung trang_thai = '{tt_val}')."
            )
        elif du_no_val > 0.0 and tt_val == "da_tat_toan":
            ds_loi.append(
                f"{tien_to}: Vi pham rang buoc 2 chieu (du_no_hien_tai > 0 nhung trang_thai = 'da_tat_toan')."
            )

    if ds_loi:
        return None, ds_loi, []

    assert loai_val is not None and du_no_val is not None and ls_val is not None
    assert dv_val is not None and r_thang is not None and ngay_val is not None
    assert tt_val is not None and pmin_val is not None

    # 10. Tự động đồng bộ trang_thai theo ngay_ref cho khoản đang còn nợ (GĐ-07)
    if du_no_val > 0.0:
        tt_thuc_te = _tinh_trang_thai_tu_ngay(ngay_val, ngay_ref, nguong_sap_den_han)
        if tt_thuc_te != tt_val:
            ds_cb.append(
                f"{tien_to}: trang_thai '{tt_val}' lech moc ngay_tham_chieu, "
                f"tu dong cap nhat thanh '{tt_thuc_te}'."
            )
            tt_val = tt_thuc_te

    # 11. Xử lý 2 trường mô tả tùy chọn
    raw_ten = ban_ghi.get("ten_khoan_vay")
    if _la_gia_tri_thieu(raw_ten) or _la_bool(raw_ten):
        ten_kv = ""
    else:
        ten_kv = str(raw_ten).strip()
        if len(ten_kv) > MAX_DO_DAI_TEN:
            ten_kv = ten_kv[:MAX_DO_DAI_TEN]
            ds_cb.append(
                f"{tien_to}: ten_khoan_vay dai hon {MAX_DO_DAI_TEN} ky tu, da cat gon."
            )

    raw_tc = ban_ghi.get("to_chuc_cho_vay")
    to_chuc = "" if (_la_gia_tri_thieu(raw_tc) or _la_bool(raw_tc)) else str(raw_tc).strip()

    ban_ghi_sach: Dict[str, Any] = {
        "ma_vay": ma_vay,
        "loai_vay": loai_val,
        "du_no_hien_tai": du_no_val,
        "lai_suat": ls_val,
        "don_vi_lai_suat": dv_val,
        "lai_suat_thang_chuan": r_thang,
        "ngay_den_han": ngay_val,
        "trang_thai": tt_val,
        "khoan_tra_toi_thieu": pmin_val,
        "thu_tu_nhap": thu_tu_nhap,
        "ten_khoan_vay": ten_kv,
        "to_chuc_cho_vay": to_chuc,
    }
    return ban_ghi_sach, [], ds_cb


def tien_xu_ly_va_nap_du_lieu(
    ds_tho: List[Dict[str, Any]],
    ngay_tham_chieu: Any = NGAY_THAM_CHIEU_MAC_DINH,
    nguong_sap_den_han: int = NGUONG_SAP_DEN_HAN,
) -> Tuple[List[Dict[str, Any]], Dict[str, Dict[str, Any]], List[str], List[str]]:
    """
    Hàm 1: Làm sạch, kiểm tra ràng buộc và nạp danh sách thô vào list + dict chỉ mục.
    Trả về: (ds_khoan_vay, chi_muc_ma, ds_loi, ds_canh_bao).
    """
    ngay_ref = _chuyen_doi_ngay(ngay_tham_chieu)
    if ngay_ref is None:
        raise ValueError("ngay_tham_chieu khong hop le.")
    if not _la_nguong_ngay_hop_le(nguong_sap_den_han):
        raise ValueError("nguong_sap_den_han phai la so nguyen >= 0.")

    ds_sach: List[Dict[str, Any]] = []
    chi_muc_ma: Dict[str, Dict[str, Any]] = {}
    tap_ma_da_co: set[str] = set()
    ds_loi: List[str] = []
    ds_canh_bao: List[str] = []

    for stt_dong, ban_ghi in enumerate(ds_tho, start=1):
        ban_ghi_sach, loi_dong, cb_dong = _chuan_hoa_mot_ban_ghi(
            ban_ghi=ban_ghi,
            stt_dong=stt_dong,
            thu_tu_nhap=len(ds_sach) + 1,
            ngay_ref=ngay_ref,
            nguong_sap_den_han=nguong_sap_den_han,
            tap_ma_da_co=tap_ma_da_co,
        )
        if loi_dong:
            ds_loi.extend(loi_dong)
            continue
        assert ban_ghi_sach is not None
        ds_sach.append(ban_ghi_sach)
        ma = ban_ghi_sach["ma_vay"]
        tap_ma_da_co.add(ma)
        chi_muc_ma[ma] = ban_ghi_sach
        ds_canh_bao.extend(cb_dong)

    return ds_sach, chi_muc_ma, ds_loi, ds_canh_bao


def them_khoan_vay(
    ds_khoan_vay: List[Dict[str, Any]],
    chi_muc_ma: Dict[str, Dict[str, Any]],
    ban_ghi_moi: Dict[str, Any],
    ngay_tham_chieu: Any = NGAY_THAM_CHIEU_MAC_DINH,
    nguong_sap_den_han: int = NGUONG_SAP_DEN_HAN,
) -> Tuple[bool, str, List[str]]:
    """
    Thêm 1 khoản vay mới vào đồng thời cả list lẫn dict chỉ mục sau khi kiểm tra chuẩn hóa.
    Trả về: (thanh_cong, thong_bao, ds_canh_bao).
    """
    ngay_ref = _chuyen_doi_ngay(ngay_tham_chieu)
    if ngay_ref is None:
        return False, "ngay_tham_chieu khong hop le.", []
    if not _la_nguong_ngay_hop_le(nguong_sap_den_han):
        return False, "nguong_sap_den_han phai la so nguyen >= 0.", []

    tap_ma_hien_co = set(chi_muc_ma.keys()) | {kv["ma_vay"] for kv in ds_khoan_vay}
    thu_tu_moi = max((int(kv["thu_tu_nhap"]) for kv in ds_khoan_vay), default=0) + 1

    ban_ghi_sach, ds_loi, ds_cb = _chuan_hoa_mot_ban_ghi(
        ban_ghi=ban_ghi_moi,
        stt_dong=len(ds_khoan_vay) + 1,
        thu_tu_nhap=thu_tu_moi,
        ngay_ref=ngay_ref,
        nguong_sap_den_han=nguong_sap_den_han,
        tap_ma_da_co=tap_ma_hien_co,
    )
    if ds_loi:
        return False, "; ".join(ds_loi), []
    assert ban_ghi_sach is not None

    ds_khoan_vay.append(ban_ghi_sach)
    chi_muc_ma[ban_ghi_sach["ma_vay"]] = ban_ghi_sach
    return True, f"Da them thanh cong khoan vay '{ban_ghi_sach['ma_vay']}'.", ds_cb


def _kiem_tra_trung_header(cac_cot: List[str], nguon: str) -> None:
    """Chặn các cột trùng tên sau khi strip khoảng trắng để tránh ghi đè âm thầm."""
    da_gap: set[str] = set()
    trung: List[str] = []
    for ten in cac_cot:
        if not ten:
            continue
        if ten in da_gap and ten not in trung:
            trung.append(ten)
        da_gap.add(ten)
    if trung:
        raise ValueError(
            f"{nguon} co ten cot trung lap sau khi xoa khoang trang: {trung}."
        )


def doc_du_lieu_excel(
    duong_dan: str,
    ten_sheet: str = "DuLieu_Chuan",
    ma_tap_test: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Đọc Excel (.xlsx) bằng pandas/openpyxl:
    - Nhận diện cột 'ma_vay' kể cả khi header dính khoảng trắng để ép str (giữ số 0 đầu).
    - Báo lỗi ngay nếu sai sheet (không khớp cột chuẩn nào) hoặc trùng header sau .strip().
    - Loại bỏ dòng trống hoàn toàn và chỉ giữ đúng các cột thuộc COT_CHUAN.
    """
    import pandas as pd

    df_header = pd.read_excel(duong_dan, sheet_name=ten_sheet, engine="openpyxl", nrows=0)
    dtype_map = {c: str for c in df_header.columns if str(c).strip() == "ma_vay"}
    df = pd.read_excel(
        duong_dan,
        sheet_name=ten_sheet,
        engine="openpyxl",
        dtype=dtype_map or None,
        keep_default_na=True,
    )
    cac_cot_sach = [str(c).strip() for c in df.columns]
    _kiem_tra_trung_header(cac_cot_sach, f"Sheet '{ten_sheet}'")
    df.columns = cac_cot_sach

    khop_cot = [c for c in COT_CHUAN if c in df.columns]
    if not khop_cot:
        raise ValueError(
            f"Sheet '{ten_sheet}' khong chua cot chuan nao. "
            "Vui long kiem tra lai ten sheet va dong tieu de (header)."
        )

    df = df.dropna(how="all")

    if ma_tap_test is not None:
        muc_tieu = str(ma_tap_test).strip().upper()
        if not muc_tieu:
            raise ValueError("ma_tap_test khong duoc de rong.")
        if "ma_tap_test" not in df.columns:
            raise ValueError(
                f"Sheet '{ten_sheet}' khong co cot 'ma_tap_test' de loc ma '{ma_tap_test}'."
            )
        cot_loc = df["ma_tap_test"].fillna("").astype(str).str.strip().str.upper()
        df = df[cot_loc == muc_tieu]

    df = df[khop_cot].dropna(how="all")

    ket_qua: List[Dict[str, Any]] = []
    for ban_ghi in df.to_dict(orient="records"):
        sach: Dict[str, Any] = {}
        for khoa, gia_tri in ban_ghi.items():
            if _la_gia_tri_thieu(gia_tri):
                sach[khoa] = None
            elif khoa == "ma_vay":
                sach[khoa] = str(gia_tri)
            else:
                sach[khoa] = gia_tri
        ket_qua.append(sach)
    return ket_qua


def doc_du_lieu_csv(duong_dan: str) -> List[Dict[str, Any]]:
    """
    Đọc CSV mã hóa UTF-8 / UTF-8-SIG, dấu phân cách ',', dấu thập phân '.'.
    - Báo lỗi ngay nếu file rỗng 0 byte, trùng header sau .strip() hoặc không khớp cột chuẩn nào.
    - Bỏ qua dòng trống hoàn toàn và giữ nguyên chuỗi số 0 đầu ở 'ma_vay'.
    """
    ket_qua: List[Dict[str, Any]] = []
    with open(duong_dan, mode="r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError("File CSV rong hoac thieu dong tieu de (header).")

        cac_cot_sach = [
            str(name).strip() if name is not None else ""
            for name in reader.fieldnames
        ]
        _kiem_tra_trung_header(cac_cot_sach, "File CSV")
        reader.fieldnames = cac_cot_sach

        khop_cot = [c for c in COT_CHUAN if c in cac_cot_sach]
        if not khop_cot:
            raise ValueError(
                "Khong tim thay cot chuan nao trong CSV. "
                "Hay kiem tra file co dang dung dau ';' thay vi ',' hay khong."
            )

        for row in reader:
            if all(_la_gia_tri_thieu(row.get(cot)) for cot in khop_cot):
                continue
            ban_ghi: Dict[str, Any] = {}
            for cot in khop_cot:
                val = row.get(cot)
                ban_ghi[cot] = None if _la_gia_tri_thieu(val) else val
            ket_qua.append(ban_ghi)
    return ket_qua


def dinh_dang_vnd(so_tien: Optional[float]) -> str:
    """Định dạng số tiền theo kiểu Việt Nam (vd: 12.000.000 VNĐ); an toàn với None/NaN/Inf/bool."""
    so = _chuyen_doi_so_thuc(so_tien)
    if so is None:
        return "N/A"
    return f"{int(round(so, 0)):,}".replace(",", ".") + " VNĐ"

# ==============================================================================
# CELL 4B: 3 TINH NANG MO RONG + XOA KHOAN VAY (PURE CORE)
#   1. Xoa khoan vay & Hoan tac / Lam lai (Undo / Redo) - 2 Ngan xep
#   2. Ap luc no theo khoang ngay & "Tuan dinh no" - Prefix Sum + bisect + Sliding Window
#   3. Goi y tim kiem theo tu khoa - Trie + Inverted Index (bo dau tieng Viet, fallback chuoi con)
# ==============================================================================

import re
import unicodedata
from bisect import bisect_left, bisect_right
from collections import deque

MAX_LICH_SU = 50
_NHAN_LOAI_VAY_KHONG_DAU = {
    "vay_ngan_hang": "vay ngan hang",
    "vay_tieu_dung": "vay tieu dung tra gop",
    "the_tin_dung": "the tin dung",
}


# ------------------------------------------------------------------------------
# 1. XOA KHOAN VAY & HOAN TAC / LAM LAI (UNDO / REDO) - 2 NGAN XEP
# ------------------------------------------------------------------------------
def xoa_khoan_vay(
    ds_khoan_vay: List[Dict[str, Any]],
    chi_muc_ma: Dict[str, Dict[str, Any]],
    ma_vay: Any,
) -> Tuple[bool, str, Optional[Dict[str, Any]], Optional[int]]:
    """
    Xoa 1 khoan vay theo ma (tu chuan hoa khoang trang / chu hoa) dong bo tren
    ca list ds_khoan_vay lan dict chi_muc_ma.
    Tra ve: (thanh_cong, thong_bao, ban_ghi_da_xoa | None, vi_tri_cu | None).
    """
    ma_chuan = chuan_hoa_ma_vay(ma_vay)
    if not ma_chuan:
        return False, "ma_vay khong duoc de rong.", None, None

    vi_tri: Optional[int] = None
    for idx, kv in enumerate(ds_khoan_vay):
        if kv.get("ma_vay") == ma_chuan:
            vi_tri = idx
            break

    if vi_tri is None:
        return False, f"Khong tim thay khoan vay '{ma_chuan}'.", None, None

    ban_ghi_da_xoa = ds_khoan_vay.pop(vi_tri)
    chi_muc_ma.pop(ma_chuan, None)
    return True, f"Da xoa thanh cong khoan vay '{ma_chuan}'.", ban_ghi_da_xoa, vi_tri


class BoQuanLyLichSu:
    """
    Quan ly Undo/Redo bang 2 ngan xep theo mo hinh Command / Inverse Delta.
    - Ho tro 3 loai lenh hien hanh:
      + 'them': them 1 khoan vay moi
      + 'xoa':  xoa 1 khoan vay (luu vi_tri + ban_ghi de khoi phuc dung cho cu)
      + 'nap':  nap lai danh sach
    - Gioi han MAX_LICH_SU buoc bang collections.deque(maxlen=...) de thao tac push/pop O(1).
    """

    def __init__(self, max_buoc: int = MAX_LICH_SU) -> None:
        if isinstance(max_buoc, bool) or not isinstance(max_buoc, int) or max_buoc <= 0:
            raise ValueError("max_buoc phai la so nguyen >= 1.")
        self.max_buoc = max_buoc
        self.undo_stack: deque[Dict[str, Any]] = deque(maxlen=max_buoc)
        self.redo_stack: List[Dict[str, Any]] = []

    @property
    def so_buoc_undo(self) -> int:
        return len(self.undo_stack)

    @property
    def so_buoc_redo(self) -> int:
        return len(self.redo_stack)

    def xoa_sach(self) -> None:
        self.undo_stack.clear()
        self.redo_stack.clear()

    def ghi_nhan(self, lenh: Dict[str, Any]) -> None:
        """Ghi nhan 1 thao tac ghi du lieu thanh cong va xoa nhanh redo cu."""
        self.undo_stack.append(lenh)
        self.redo_stack.clear()

    @staticmethod
    def _xoa_tai_cho(
        ds: List[Dict[str, Any]],
        ma: str,
        vi_tri_goi_y: Optional[int] = None,
    ) -> None:
        """Xoa 1 phan tu theo ma ngay tren list ds de giu dong bo tham chieu voi lenh 'nap'."""
        if (
            vi_tri_goi_y is not None
            and 0 <= vi_tri_goi_y < len(ds)
            and ds[vi_tri_goi_y]["ma_vay"] == ma
        ):
            ds.pop(vi_tri_goi_y)
            return
        for idx in range(len(ds) - 1, -1, -1):
            if ds[idx]["ma_vay"] == ma:
                ds.pop(idx)
                return

    def hoan_tac(
        self,
        ds: List[Dict[str, Any]],
        cm: Dict[str, Dict[str, Any]],
    ) -> Tuple[bool, str, List[Dict[str, Any]], Dict[str, Dict[str, Any]]]:
        """Hoan tac thao tac gan nhat (LIFO)."""
        if not self.undo_stack:
            return False, "Khong co thao tac nao de hoan tac.", ds, cm
        loai = self.undo_stack[-1]["loai"]
        if loai not in ("them", "xoa", "nap"):
            raise ValueError(f"Loai lenh lich su khong duoc ho tro: {loai}")

        lenh = self.undo_stack.pop()
        if loai == "them":
            ma = lenh["ma_vay"]
            self._xoa_tai_cho(ds, ma, vi_tri_goi_y=len(ds) - 1 if ds else None)
            cm.pop(ma, None)
        elif loai == "xoa":
            kv = lenh["ban_ghi"]
            ma = kv["ma_vay"]
            if ma not in cm:
                vi_tri = max(0, min(int(lenh["vi_tri"]), len(ds)))
                ds.insert(vi_tri, kv)
                cm[ma] = kv
        else:  # "nap"
            ds, cm = lenh["ds_cu"], lenh["cm_cu"]

        self.redo_stack.append(lenh)
        return True, lenh.get("mo_ta", loai), ds, cm

    def lam_lai(
        self,
        ds: List[Dict[str, Any]],
        cm: Dict[str, Dict[str, Any]],
    ) -> Tuple[bool, str, List[Dict[str, Any]], Dict[str, Dict[str, Any]]]:
        """Lam lai thao tac vua hoan tac (LIFO)."""
        if not self.redo_stack:
            return False, "Khong co thao tac nao de lam lai.", ds, cm
        loai = self.redo_stack[-1]["loai"]
        if loai not in ("them", "xoa", "nap"):
            raise ValueError(f"Loai lenh lich su khong duoc ho tro: {loai}")

        lenh = self.redo_stack.pop()
        if loai == "them":
            kv = lenh["ban_ghi"]
            ma = kv["ma_vay"]
            if ma not in cm:
                ds.append(kv)
                cm[ma] = kv
        elif loai == "xoa":
            ma = lenh["ma_vay"]
            self._xoa_tai_cho(ds, ma, vi_tri_goi_y=int(lenh["vi_tri"]))
            cm.pop(ma, None)
        else:  # "nap"
            ds, cm = lenh["ds_moi"], lenh["cm_moi"]

        self.undo_stack.append(lenh)
        return True, lenh.get("mo_ta", loai), ds, cm


# ------------------------------------------------------------------------------
# 2. AP LUC NO THEO KHOANG NGAY & "TUAN DINH NO" (PREFIX SUM + BISECT + SLIDING WINDOW)
# ------------------------------------------------------------------------------
def _p_min_thuc_te(kv: Dict[str, Any]) -> float:
    """Nghia vu tra toi thieu ky 1 khop Buoc 1 loi mo phong: min(P_min, B + B*r)."""
    b = float(kv["du_no_hien_tai"])
    r = float(kv["lai_suat_thang_chuan"])
    return min(float(kv["khoan_tra_toi_thieu"]), b + b * r)


def _la_khoan_con_no(kv: Dict[str, Any]) -> bool:
    return float(kv["du_no_hien_tai"]) > 0.0 and kv.get("trang_thai") != "da_tat_toan"


def dung_chi_muc_ap_luc_ngay(ds_khoan_vay: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Tien xu ly O(n log n): gom nhom cac khoan con no theo ngay_den_han tang dan
    va xay mang cong don (Prefix Sum) cho P_min, du_no va so khoan.
    """
    nhom_ngay: Dict[date, List[Dict[str, Any]]] = {}
    for kv in ds_khoan_vay:
        if not _la_khoan_con_no(kv):
            continue
        ngay = _chuyen_doi_ngay(kv.get("ngay_den_han"))
        if ngay is None:
            raise ValueError(f"ngay_den_han khong hop le o khoan vay '{kv.get('ma_vay')}'.")
        nhom_ngay.setdefault(ngay, []).append(kv)

    cac_ngay = sorted(nhom_ngay.keys())
    prefix_pmin: List[float] = [0.0]
    prefix_du_no: List[float] = [0.0]
    prefix_count: List[int] = [0]
    khoan_theo_ngay: List[List[Dict[str, Any]]] = []
    pmin_theo_ngay: List[float] = []

    for ngay in cac_ngay:
        ds_trong_ngay = sorted(nhom_ngay[ngay], key=lambda x: x.get("thu_tu_nhap", 0))
        tong_p = 0.0
        tong_d = 0.0
        for kv in ds_trong_ngay:
            tong_p += _p_min_thuc_te(kv)
            tong_d += float(kv["du_no_hien_tai"])
        khoan_theo_ngay.append(ds_trong_ngay)
        pmin_theo_ngay.append(tong_p)
        prefix_pmin.append(prefix_pmin[-1] + tong_p)
        prefix_du_no.append(prefix_du_no[-1] + tong_d)
        prefix_count.append(prefix_count[-1] + len(ds_trong_ngay))

    return {
        "cac_ngay": cac_ngay,
        "pmin_theo_ngay": pmin_theo_ngay,
        "prefix_pmin": prefix_pmin,
        "prefix_du_no": prefix_du_no,
        "prefix_count": prefix_count,
        "khoan_theo_ngay": khoan_theo_ngay,
    }


def truy_van_ap_luc_khoang_ngay(
    chi_muc_ap_luc: Dict[str, Any],
    tu_ngay: Any,
    den_ngay: Any,
    lay_chi_tiet: bool = True,
) -> Dict[str, Any]:
    """
    Truy van tong P_min / du_no / so khoan trong [tu_ngay, den_ngay] bang bisect + Prefix Sum.
    - lay_chi_tiet=False: O(log m) (phuc vu benchmark Cap 3).
    - lay_chi_tiet=True:  O(log m + k) voi k la so khoan roi vao khoang.
    """
    d1 = _chuyen_doi_ngay(tu_ngay)
    d2 = _chuyen_doi_ngay(den_ngay)
    if d1 is None or d2 is None:
        raise ValueError("tu_ngay hoac den_ngay khong hop le.")
    if d1 > d2:
        raise ValueError("tu_ngay khong duoc lon hon den_ngay.")

    cac_ngay: List[date] = chi_muc_ap_luc["cac_ngay"]
    i1 = bisect_left(cac_ngay, d1)
    i2 = bisect_right(cac_ngay, d2)

    tong_p_min = chi_muc_ap_luc["prefix_pmin"][i2] - chi_muc_ap_luc["prefix_pmin"][i1]
    tong_du_no = chi_muc_ap_luc["prefix_du_no"][i2] - chi_muc_ap_luc["prefix_du_no"][i1]
    so_khoan = chi_muc_ap_luc["prefix_count"][i2] - chi_muc_ap_luc["prefix_count"][i1]

    danh_sach: List[Dict[str, Any]] = []
    if lay_chi_tiet:
        for idx in range(i1, i2):
            danh_sach.extend(chi_muc_ap_luc["khoan_theo_ngay"][idx])

    return {
        "tu_ngay": d1,
        "den_ngay": d2,
        "so_ngay_co_no": i2 - i1,
        "so_khoan": so_khoan,
        "tong_p_min": tong_p_min,
        "tong_du_no": tong_du_no,
        "danh_sach_khoan": danh_sach,
    }


def truy_van_ap_luc_khoang_ngay_tuyen_tinh(
    ds_khoan_vay: List[Dict[str, Any]],
    tu_ngay: date,
    den_ngay: date,
) -> Tuple[int, float]:
    """Doi chung quet tuyen tinh O(n) moi truy van cho Thuc nghiem Cap 3."""
    so_khoan = 0
    tong_p_min = 0.0
    for kv in ds_khoan_vay:
        if float(kv["du_no_hien_tai"]) <= 0.0 or kv.get("trang_thai") == "da_tat_toan":
            continue
        ngay = kv["ngay_den_han"]
        if tu_ngay <= ngay <= den_ngay:
            so_khoan += 1
            tong_p_min += _p_min_thuc_te(kv)
    return so_khoan, tong_p_min


def tim_tuan_dinh_no(
    chi_muc_ap_luc: Dict[str, Any],
    chi_tu_ngay: Any = None,
    do_dai_cua_so_ngay: int = 7,
) -> Optional[Dict[str, Any]]:
    """
    Tim khung do_dai_cua_so_ngay ngay lich lien tiep (vd 7 ngay -> hieu <= 6 ngay) co ap luc
    tong P_min cao nhat bang hai con tro / cua so truot O(m).
    Pha hoa: tong_p_min lon nhat -> so_khoan nhieu hon -> ngay bat dau som hon.
    Dung Prefix Sum ben trong cua so de tranh sai so cong/tru float64.
    """
    if (
        isinstance(do_dai_cua_so_ngay, bool)
        or not isinstance(do_dai_cua_so_ngay, int)
        or do_dai_cua_so_ngay < 1
    ):
        raise ValueError("do_dai_cua_so_ngay phai la so nguyen >= 1.")

    cac_ngay: List[date] = chi_muc_ap_luc["cac_ngay"]
    if not cac_ngay:
        return None

    if chi_tu_ngay is not None:
        ngay_loc = _chuyen_doi_ngay(chi_tu_ngay)
        if ngay_loc is None:
            raise ValueError("chi_tu_ngay khong hop le.")
        bat_dau = bisect_left(cac_ngay, ngay_loc)
    else:
        bat_dau = 0

    if bat_dau >= len(cac_ngay):
        return None

    prefix_pmin: List[float] = chi_muc_ap_luc["prefix_pmin"]
    prefix_du_no: List[float] = chi_muc_ap_luc["prefix_du_no"]
    prefix_count: List[int] = chi_muc_ap_luc["prefix_count"]
    lech_toi_da = do_dai_cua_so_ngay - 1

    left = bat_dau
    best_left = bat_dau
    best_right = bat_dau
    best_pmin = -1.0
    best_duno = 0.0
    best_count = -1

    for right in range(bat_dau, len(cac_ngay)):
        while (cac_ngay[right] - cac_ngay[left]).days > lech_toi_da:
            left += 1
        tong_p = prefix_pmin[right + 1] - prefix_pmin[left]
        tong_d = prefix_du_no[right + 1] - prefix_du_no[left]
        so_k = prefix_count[right + 1] - prefix_count[left]

        la_tot_hon = False
        if best_count < 0:
            la_tot_hon = True
        else:
            hoa_tien = math.isclose(
                tong_p, best_pmin, rel_tol=SO_SANH_REL_TOL, abs_tol=SO_SANH_ABS_TOL
            )
            if tong_p > best_pmin and not hoa_tien:
                la_tot_hon = True
            elif hoa_tien:
                if so_k > best_count:
                    la_tot_hon = True
                elif so_k == best_count and cac_ngay[left] < cac_ngay[best_left]:
                    la_tot_hon = True

        if la_tot_hon:
            best_left = left
            best_right = right
            best_pmin = tong_p
            best_duno = tong_d
            best_count = so_k

    danh_sach: List[Dict[str, Any]] = []
    for idx in range(best_left, best_right + 1):
        danh_sach.extend(chi_muc_ap_luc["khoan_theo_ngay"][idx])

    ngay_dau = cac_ngay[best_left]
    ngay_cuoi = cac_ngay[best_right]
    return {
        "tu_ngay": ngay_dau,
        "den_ngay": ngay_cuoi,
        "do_dai_cua_so_ngay": do_dai_cua_so_ngay,
        "so_ngay_span": (ngay_cuoi - ngay_dau).days + 1,
        "so_ngay_co_no": best_right - best_left + 1,
        "so_khoan": best_count,
        "tong_p_min": best_pmin,
        "tong_du_no": best_duno,
        "danh_sach_khoan": danh_sach,
    }


# ------------------------------------------------------------------------------
# 3. GOI Y TIM KIEM THEO TU KHOA (TRIE + INVERTED INDEX + FALLBACK CHUOI CON)
# ------------------------------------------------------------------------------
def chuan_hoa_van_ban_vn(chuoi: Any) -> str:
    """Bo dau tieng Viet (xu ly rieng 'đ'/'Đ' truoc NFD) va dua ve chu thuong."""
    if _la_gia_tri_thieu(chuoi):
        return ""
    s = str(chuoi).replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return s.lower()


def _tach_token(chuoi: Any) -> List[str]:
    return re.findall(r"[a-z0-9]+", chuan_hoa_van_ban_vn(chuoi))


class _TrieNode:
    __slots__ = ("con", "ma_trong_so")

    def __init__(self) -> None:
        self.con: Dict[str, _TrieNode] = {}
        self.ma_trong_so: Dict[str, int] = {}


class ChiMucTuKhoa:
    """
    Cay tien to (Trie) + Chi muc dao (Inverted Index) ho tro goi y tim kiem khoan vay
    theo ma vay, ten khoan vay, to chuc cho vay va loai vay (khong phan biet dau/hoa thuong).
    """

    def __init__(self, ds_khoan_vay: Optional[List[Dict[str, Any]]] = None) -> None:
        self._goc = _TrieNode()
        self._theo_ma: Dict[str, Dict[str, Any]] = {}
        self._nhom_vb: Dict[str, List[Tuple[str, int]]] = {}
        if ds_khoan_vay:
            self.xay_dung(ds_khoan_vay)

    def _chen_token(self, token: str, ma_vay: str, trong_so: int) -> None:
        node = self._goc
        for ch in token:
            node = node.con.setdefault(ch, _TrieNode())
        cu = node.ma_trong_so.get(ma_vay, 0)
        if trong_so > cu:
            node.ma_trong_so[ma_vay] = trong_so

    def xay_dung(self, ds_khoan_vay: List[Dict[str, Any]]) -> None:
        self._goc = _TrieNode()
        self._theo_ma = {}
        self._nhom_vb = {}
        for kv in ds_khoan_vay:
            ma = kv["ma_vay"]
            self._theo_ma[ma] = kv
            loai_goc = str(kv.get("loai_vay") or "")
            loai_mo_ta = f"{loai_goc.replace('_', ' ')} {_NHAN_LOAI_VAY_KHONG_DAU.get(loai_goc, '')}"
            cac_nhom = [
                (chuan_hoa_van_ban_vn(ma), 4),
                (chuan_hoa_van_ban_vn(kv.get("ten_khoan_vay")), 3),
                (chuan_hoa_van_ban_vn(kv.get("to_chuc_cho_vay")), 2),
                (chuan_hoa_van_ban_vn(loai_mo_ta), 1),
            ]
            self._nhom_vb[ma] = cac_nhom
            for vb_chuan, trong_so in cac_nhom:
                if not vb_chuan:
                    continue
                for tk in re.findall(r"[a-z0-9]+", vb_chuan):
                    self._chen_token(tk, ma, trong_so)

    def _thu_thap_tien_to(self, tien_to: str) -> Dict[str, int]:
        node = self._goc
        for ch in tien_to:
            node = node.con.get(ch)
            if node is None:
                return {}
        ket_qua: Dict[str, int] = {}
        ngan_xep: List[_TrieNode] = [node]
        while ngan_xep:
            hien_tai = ngan_xep.pop()
            if hien_tai.ma_trong_so:
                for ma, diem in hien_tai.ma_trong_so.items():
                    if diem > ket_qua.get(ma, 0):
                        ket_qua[ma] = diem
            if hien_tai.con:
                ngan_xep.extend(hien_tai.con.values())
        return ket_qua

    def tim_kiem(
        self,
        tu_khoa: Any,
        top_k: Optional[int] = 10,
        chi_con_no: bool = False,
    ) -> Dict[str, Any]:
        """
        Tra ve dict:
        - tu_khoa_chuan: list token da bo dau
        - nguon_khop:    'rong' | 'trie_giao' | 'trie_hop' | 'fallback_chuoi_con' | 'khong_tim_thay'
        - tong_khop:     tong so khoan khop (sau loc chi_con_no)
        - ket_qua:       danh sach khoan vay da xep hang (gioi han top_k)
        """
        if top_k is not None:
            if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 0:
                raise ValueError("top_k phai la so nguyen >= 0 hoac None.")

        tokens = list(dict.fromkeys(_tach_token(tu_khoa)))
        if not tokens:
            return {"tu_khoa_chuan": [], "nguon_khop": "rong", "tong_khop": 0, "ket_qua": []}

        ds_tap_khop = [self._thu_thap_tien_to(tk) for tk in tokens]
        giao: Optional[set[str]] = None
        for tap in ds_tap_khop:
            tap_ma = set(tap.keys())
            giao = tap_ma if giao is None else (giao & tap_ma)

        nguon_khop = "khong_tim_thay"
        diem_tong: Dict[str, Tuple[int, int]] = {}  # ma -> (so_token_khop, tong_trong_so)

        if giao:
            nguon_khop = "trie_giao"
            for ma in giao:
                diem_tong[ma] = (len(tokens), sum(tap[ma] for tap in ds_tap_khop))
        else:
            hop: Dict[str, List[int]] = {}
            for tap in ds_tap_khop:
                for ma, diem in tap.items():
                    hop.setdefault(ma, []).append(diem)
            if hop:
                nguon_khop = "trie_hop"
                for ma, ds_diem in hop.items():
                    diem_tong[ma] = (len(ds_diem), sum(ds_diem))
            else:
                # Fallback chuoi con khi nguoi dung go giua tu (vd: 'top' -> 'laptop')
                for ma, cac_nhom in self._nhom_vb.items():
                    so_khop = 0
                    tong_w = 0
                    for tk in tokens:
                        w_max = 0
                        for vb_chuan, trong_so in cac_nhom:
                            if tk in vb_chuan and trong_so > w_max:
                                w_max = trong_so
                        if w_max > 0:
                            so_khop += 1
                            tong_w += w_max
                    if so_khop > 0:
                        diem_tong[ma] = (so_khop, tong_w)
                if diem_tong:
                    nguon_khop = "fallback_chuoi_con"

        ung_vien: List[Tuple[Tuple[int, int, int, float, int], Dict[str, Any]]] = []
        for ma, (so_tk, tong_w) in diem_tong.items():
            kv = self._theo_ma[ma]
            con_no = _la_khoan_con_no(kv)
            if chi_con_no and not con_no:
                continue
            khoa_sap = (
                -so_tk,
                -tong_w,
                0 if con_no else 1,
                -float(kv["du_no_hien_tai"]),
                int(kv.get("thu_tu_nhap", 0)),
            )
            ung_vien.append((khoa_sap, kv))

        if not ung_vien:
            return {"tu_khoa_chuan": tokens, "nguon_khop": "khong_tim_thay", "tong_khop": 0, "ket_qua": []}

        ung_vien.sort(key=lambda item: item[0])
        tat_ca_kq = [kv for _, kv in ung_vien]
        kq_cat = tat_ca_kq[:top_k] if top_k is not None else tat_ca_kq
        return {
            "tu_khoa_chuan": tokens,
            "nguon_khop": nguon_khop,
            "tong_khop": len(tat_ca_kq),
            "ket_qua": kq_cat,
        }

"""
Module loi cho De tai 3: Quan ly cac khoan vay ca nhan (BAF713).
Thiet ke theo nguyen tac Pure Core: khong chua lenh input(), print(), hay streamlit.
"""

from __future__ import annotations

import csv
import heapq
import math
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple

# --- Hang so cau hinh & nguong nghiep vu (khoa theo Dac ta v1.0) ---
NGAY_THAM_CHIEU_MAC_DINH = date(2026, 12, 21)
NGUONG_DU_NO = 10_000_000_000.0      # 10 ty VND (TC09b)
NGUONG_LAI_THANG = 0.04              # 4%/thang dang so thap phan (TC09b)
NGUONG_SAP_DEN_HAN = 7               # <= 7 ngay (GD-07)
NGUONG_TAT_TOAN = 1.0                # <= 1.0 VND gan ve 0 (GD-03)
MAX_THANG = 360                      # Tran vong lap mo phong (GD-05)
MAX_DO_DAI_TEN = 100                 # Khuyen nghi do dai ten khoan vay
SO_SANH_REL_TOL = 1e-9               # An toan float64 o quy mo lon
SO_SANH_ABS_TOL = 1e-2               # Sai so tuyet doi 0.01 VND
SO_CHU_SO_SO_SANH_LS = 12            # Chi lam tron khi tao khoa so sanh (tranh lech 1 ULP)

# --- Tap gia tri dong & thu tu cot chuan ---
LOAI_VAY_HOP_LE = ("vay_ngan_hang", "vay_tieu_dung", "the_tin_dung")
DON_VI_LS_HOP_LE = ("%/nam", "%/thang")
TRANG_THAI_HOP_LE = ("chua_den_han", "sap_den_han", "qua_han", "da_tat_toan")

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

CHIEN_LUOC_CUNG_M = ("snowball", "avalanche", "thu_tu_nhap")
CHIEN_LUOC_HOP_LE = ("snowball", "avalanche", "thu_tu_nhap", "chi_tra_toi_thieu")
THU_TU_UU_TIEN_HOA = {"avalanche": 0, "snowball": 1, "thu_tu_nhap": 2}


# ==============================================================================
# CELL 2: CAU TRUC DU LIEU, CHUAN HOA NEN & TRA CUU
# ==============================================================================

def _la_gia_tri_thieu(gia_tri: Any) -> bool:
    """Kiem tra None, chuoi rong, NaN (float/numpy) va pandas.NA/NaT an toan."""
    if gia_tri is None:
        return True
    if isinstance(gia_tri, str):
        return gia_tri.strip() == ""
    ten_kieu = type(gia_tri).__name__
    if ten_kieu in ("NAType", "NaTType"):
        return True
    if isinstance(gia_tri, bool) or ten_kieu == "bool_":
        return False
    try:
        if math.isnan(gia_tri):
            return True
    except (TypeError, ValueError):
        pass
    return False


def _chuyen_doi_so_thuc(gia_tri: Any) -> Optional[float]:
    """Chuyen sang float huu han; tu choi bool, chuoi khong hop le, NaN/Inf."""
    if _la_gia_tri_thieu(gia_tri) or isinstance(gia_tri, bool) or type(gia_tri).__name__ == "bool_":
        return None
    if isinstance(gia_tri, str):
        gia_tri = gia_tri.strip()
    try:
        so = float(gia_tri)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(so):
        return None
    return so


def _chuyen_doi_ngay(gia_tri: Any) -> Optional[date]:
    """Ho tro str 'YYYY-MM-DD' nghiem ngat, datetime.date, datetime.datetime va pandas.Timestamp."""
    if _la_gia_tri_thieu(gia_tri):
        return None
    if isinstance(gia_tri, datetime):  # bao gom pandas.Timestamp
        return date(gia_tri.year, gia_tri.month, gia_tri.day)
    if isinstance(gia_tri, date):
        return gia_tri
    if isinstance(gia_tri, str):
        chuoi = gia_tri.strip()
        if len(chuoi) != 10:
            return None
        try:
            return datetime.strptime(chuoi, "%Y-%m-%d").date()
        except ValueError:
            return None
    return None


def chuan_hoa_ma_vay(ma_vay: Any) -> str:
    """Chuan hoa ma vay: cat khoang trang hai dau va viet hoa."""
    if _la_gia_tri_thieu(ma_vay):
        return ""
    return str(ma_vay).strip().upper()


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
    """Dam bao moi nhanh return (ke ca dung som) deu co du 8 khoa chuan."""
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


def _tao_khoa_heap2(kv: Dict[str, Any], vi_tri_lam_viec: int, chien_luoc: str) -> Tuple[Any, ...]:
    """
    Tao tuple uu tien cho Heap 2 dung chi so ngay trong ds_lam_viec (khong dung chi so goc).
    Lam tron lai suat den SO_CHU_SO_SO_SANH_LS khi tao khoa so sanh (giu nguyen gia tri tinh lai).
    """
    r_khoa = round(kv["lai_suat_thang"], SO_CHU_SO_SO_SANH_LS)
    if chien_luoc == "snowball":
        return (kv["du_no"], -r_khoa, kv["thu_tu_nhap"], vi_tri_lam_viec)
    if chien_luoc == "avalanche":
        return (-r_khoa, kv["du_no"], kv["thu_tu_nhap"], vi_tri_lam_viec)
    if chien_luoc == "thu_tu_nhap":
        return (kv["thu_tu_nhap"], vi_tri_lam_viec)
    raise ValueError(f"Chien luoc khong hop le cho Heap 2: {chien_luoc}")


def dung_chi_muc_ma(ds_khoan_vay: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Xay dung bang bam anh xa ma_vay -> dict khoan vay (trung binh O(n) de dung 1 lan)."""
    chi_muc: Dict[str, Dict[str, Any]] = {}
    for kv in ds_khoan_vay:
        chi_muc[kv["ma_vay"]] = kv
    return chi_muc


def tim_khoan_vay_tuan_tu(
    ds_khoan_vay: List[Dict[str, Any]],
    ma_vay: Any,
    da_chuan_hoa: bool = False,
) -> Optional[Dict[str, Any]]:
    """Tim kiem tuan tu O(n) tren list theo ma_vay (Thuc nghiem 1A)."""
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
    """Tra cuu bang bam O(1) trung binh tren dict theo ma_vay (Thuc nghiem 1B)."""
    ma_tim = ma_vay if da_chuan_hoa else chuan_hoa_ma_vay(ma_vay)
    if not ma_tim:
        return None
    return chi_muc_ma.get(ma_tim)


# ==============================================================================
# CELL 3: CAC THUAT TOAN SAP XEP, HANG DOI UU TIEN & MO PHONG TRA NO
# ==============================================================================

def sap_xep_khoan_vay(
    ds_khoan_vay: List[Dict[str, Any]],
    tieu_chi: str,
    giam_dan: bool = False,
) -> List[Dict[str, Any]]:
    """Ham 2: Sap xep on dinh (Timsort) tren ban sao, giu thu_tu_nhap khi hoa khoa."""
    if not ds_khoan_vay:
        return []
    if tieu_chi not in ("lai_suat", "du_no", "ngay_den_han"):
        raise ValueError(f"Tieu chi sap xep khong hop le: {tieu_chi}")

    ban_sao = list(ds_khoan_vay)
    # Sap xep phu theo thu_tu_nhap tang dan truoc de bao toan on dinh ca khi giam_dan=True
    ban_sao.sort(key=lambda kv: kv["thu_tu_nhap"])

    if tieu_chi == "lai_suat":
        ban_sao.sort(
            key=lambda kv: round(kv["lai_suat_thang_chuan"], SO_CHU_SO_SO_SANH_LS),
            reverse=giam_dan,
        )
    elif tieu_chi == "du_no":
        ban_sao.sort(key=lambda kv: kv["du_no_hien_tai"], reverse=giam_dan)
    else:
        ban_sao.sort(
            key=lambda kv: kv["ngay_den_han"]
            if type(kv["ngay_den_han"]) is date
            else _chuyen_doi_ngay(kv["ngay_den_han"]),
            reverse=giam_dan,
        )
    return ban_sao


def lay_hang_doi_nhac_lich(
    ds_khoan_vay: List[Dict[str, Any]],
    ngay_tham_chieu: Any,
    k: Optional[int] = None,
    nguong_sap_den_han: int = NGUONG_SAP_DEN_HAN,
) -> List[Dict[str, Any]]:
    """Ham 3: Hang doi uu tien 1 (Min-Heap) nhac lich theo ngay_den_han / Top-k."""
    if not ds_khoan_vay or (k is not None and k <= 0):
        return []

    ngay_ref = _chuyen_doi_ngay(ngay_tham_chieu)
    if ngay_ref is None:
        raise ValueError("ngay_tham_chieu khong hop le.")

    mang_heap: List[Tuple[date, int, int, int, str]] = []
    for chi_so_tam, kv in enumerate(ds_khoan_vay):
        if kv["du_no_hien_tai"] <= 0.0 or kv["trang_thai"] == "da_tat_toan":
            continue
        ngay_chuan = _chuyen_doi_ngay(kv["ngay_den_han"])
        if ngay_chuan is None:
            continue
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
    """Loi dung chung cho Heap 2 (heapify moi thang) va doi chung Timsort moi thang."""
    if chien_luoc not in CHIEN_LUOC_HOP_LE:
        raise ValueError(f"Chien luoc khong hop le: {chien_luoc}")
    if isinstance(max_thang, bool) or not isinstance(max_thang, int) or max_thang < 1:
        raise ValueError("max_thang phai la so nguyen >= 1.")

    ds_lam_viec: List[Dict[str, Any]] = [
        {
            "ma_vay": kv["ma_vay"],
            "du_no": float(kv["du_no_hien_tai"]),
            "lai_suat_thang": float(kv["lai_suat_thang_chuan"]),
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

    thang = 0
    tong_tien_lai = 0.0
    tong_tien_tra = 0.0
    lich_su: List[Dict[str, Any]] = []

    while ds_lam_viec and thang < max_thang:
        thang += 1
        tong_lai_thang = 0.0
        tong_p_min_thang = 0.0
        tam_tinh: List[Tuple[float, float]] = []

        # Buoc 1: Tinh lai ky t (giu nguyen lai_suat_thang thô) va nghia vu toi thieu P_min
        for kv in ds_lam_viec:
            lai_kv = kv["du_no"] * kv["lai_suat_thang"]
            tong_phai_tra_kv = kv["du_no"] + lai_kv
            p_min_kv = min(kv["khoan_tra_toi_thieu"], tong_phai_tra_kv)
            tam_tinh.append((lai_kv, p_min_kv))
            tong_lai_thang += lai_kv
            tong_p_min_thang += p_min_kv

        # Buoc 2: Chot chan bien GD-05 o MOI thang t; dung som tra so_thang = thang - 1
        if chien_luoc != "chi_tra_toi_thieu":
            if m_val < tong_p_min_thang:
                du_no_con = sum(kv["du_no"] for kv in ds_lam_viec)
                return _tao_ket_qua_chuan(
                    chien_luoc,
                    "thieu_ngan_sach_toi_thieu",
                    thang - 1,
                    tong_tien_lai,
                    tong_tien_tra,
                    du_no_con,
                    f"Phat hien tai thang {thang}: ngan sach M nho hon tong khoan tra toi thieu.",
                    lich_su,
                )
            if m_val <= tong_lai_thang:
                du_no_con = sum(kv["du_no"] for kv in ds_lam_viec)
                return _tao_ket_qua_chuan(
                    chien_luoc,
                    "khong_the_giam_du_no",
                    thang - 1,
                    tong_tien_lai,
                    tong_tien_tra,
                    du_no_con,
                    f"Phat hien tai thang {thang}: M khong lon hon tong tien lai ky nay, khong the giam du no.",
                    lich_su,
                )

        # Buoc 3: Thanh toan khoan tra toi thieu cho toan bo khoan con no
        tong_da_tra_thang = 0.0
        for kv, (lai_kv, p_min_kv) in zip(ds_lam_viec, tam_tinh):
            du_no_moi = (kv["du_no"] + lai_kv) - p_min_kv
            if du_no_moi <= NGUONG_TAT_TOAN:
                du_no_moi = 0.0
            kv["du_no"] = du_no_moi
            tong_da_tra_thang += p_min_kv

        # Buoc 4: Don tien du (cascade cung thang t) theo chien luoc (ap dung nguong tat toan <= 1.0 VND)
        if chien_luoc != "chi_tra_toi_thieu":
            tien_du = m_val - tong_p_min_thang
            if tien_du > 0.0:
                if dung_heap:
                    heap_uu_tien = [
                        _tao_khoa_heap2(kv, idx, chien_luoc)
                        for idx, kv in enumerate(ds_lam_viec)
                        if kv["du_no"] > 0.0
                    ]
                    heapq.heapify(heap_uu_tien)  # Phuong an 2B: heapify dau moi thang
                    while tien_du > 0.0 and heap_uu_tien:
                        vi_tri = heap_uu_tien[0][-1]
                        heapq.heappop(heap_uu_tien)
                        kv_dich = ds_lam_viec[vi_tri]
                        so_tien_don = min(tien_du, kv_dich["du_no"])
                        kv_dich["du_no"] -= so_tien_don
                        tien_du -= so_tien_don
                        tong_da_tra_thang += so_tien_don
                        if kv_dich["du_no"] <= NGUONG_TAT_TOAN:
                            kv_dich["du_no"] = 0.0
                elif giu_thu_tu_da_sap:
                    # 2A-adaptive: sap xep truc tiep tren ds_lam_viec va giu thu tu qua cac thang
                    # -> o Avalanche, thu tu it doi nen Timsort co the tan dung tinh thich nghi O(n).
                    ds_lam_viec.sort(key=lambda kv: _tao_khoa_heap2(kv, 0, chien_luoc)[:-1])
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
                    # 2A mac dinh: dung moi cac_khoa theo thu tu nhap moi thang
                    # -> Timsort KHONG nhan mang gan sap san giua cac thang o Avalanche.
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

        # Buoc 5: Cap nhat tong & loai cac khoan da tat toan khoi danh sach thang sau
        tong_tien_lai += tong_lai_thang
        tong_tien_tra += tong_da_tra_thang
        ds_lam_viec = [kv for kv in ds_lam_viec if kv["du_no"] > 0.0]
        du_no_cuoi_thang = sum(kv["du_no"] for kv in ds_lam_viec)

        if luu_lich_su:
            lich_su.append({
                "thang": thang,
                "tong_lai_thang": tong_lai_thang,
                "tong_da_tra_thang": tong_da_tra_thang,
                "tong_du_no_con_lai": du_no_cuoi_thang,
            })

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
    """Ham 4: Mo phong tra no dung Hang doi 2 (heapify moi thang - Thuc nghiem 2B)."""
    return _chay_mo_phong_noi_bo(
        ds_khoan_vay, chien_luoc, ngan_sach_thang, max_thang, luu_lich_su, dung_heap=True
    )


def mo_phong_tra_no_sort_moi_thang(
    ds_khoan_vay: List[Dict[str, Any]],
    chien_luoc: str,
    ngan_sach_thang: float,
    max_thang: int = MAX_THANG,
    luu_lich_su: bool = True,
    giu_thu_tu_da_sap: bool = False,
) -> Dict[str, Any]:
    """
    Doi chung Thuc nghiem 2A (Timsort moi thang).
    - giu_thu_tu_da_sap=False (mac dinh): dung lai cac_khoa theo thu tu nhap moi thang nen
      Timsort KHONG tu dong tan dung duoc mang gan sap san o chien luoc Avalanche.
    - giu_thu_tu_da_sap=True: sap xep truc tiep va giu thu tu ds_lam_viec qua cac thang de do
      truong hop Timsort thich nghi tiem can O(n).
    """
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
) -> Tuple[List[Dict[str, Any]], List[str], Optional[str], str]:
    """Ham 5: So sanh 3 phuong an cung M + 1 phuong an chi_tra_toi_thieu (tra ve 4 phan tu)."""
    bang_so_sanh: List[Dict[str, Any]] = []
    kq_theo_ten: Dict[str, Dict[str, Any]] = {}

    for cl in CHIEN_LUOC_CUNG_M:
        kq = mo_phong_tra_no(ds_khoan_vay, cl, ngan_sach_thang, max_thang=max_thang)
        kq["nhom_ngan_sach"] = "Cùng ngân sách M"
        bang_so_sanh.append(kq)
        kq_theo_ten[cl] = kq

    kq_baseline = kq_theo_ten["thu_tu_nhap"]
    for cl in CHIEN_LUOC_CUNG_M:
        kq = kq_theo_ten[cl]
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
                kq["tong_tien_lai"], min_lai, rel_tol=SO_SANH_REL_TOL, abs_tol=SO_SANH_ABS_TOL
            )
        ]
        ung_vien_toi_uu = [kq for kq in tap_hoan_tat if kq["chien_luoc"] in cac_phuong_an_toi_uu]
        dai_dien_dict = min(
            ung_vien_toi_uu,
            key=lambda x: (x["so_thang"], THU_TU_UU_TIEN_HOA[x["chien_luoc"]]),
        )
        phuong_an_dai_dien: Optional[str] = dai_dien_dict["chien_luoc"]
    else:
        cac_phuong_an_toi_uu = []
        phuong_an_dai_dien = None

    kq_toi_thieu = mo_phong_tra_no(ds_khoan_vay, "chi_tra_toi_thieu", 0.0, max_thang=max_thang)
    kq_toi_thieu["nhom_ngan_sach"] = "Chi theo P_min (thấp hơn M mỗi tháng – chỉ tham khảo)"
    kq_toi_thieu["chenh_lech_lai"] = None
    kq_toi_thieu["chenh_lech_thang"] = None
    bang_so_sanh.append(kq_toi_thieu)

    ghi_chu = (
        "Chi 3 phuong an cung ngan sach M (snowball, avalanche, thu_tu_nhap) duoc xep hang cong bang. "
        "Phuong an chi_tra_toi_thieu chi thap hon M moi thang nen chi dung de tham khao."
    )
    return bang_so_sanh, cac_phuong_an_toi_uu, phuong_an_dai_dien, ghi_chu


def tim_ngan_sach_toi_thieu(
    ds_khoan_vay: List[Dict[str, Any]],
    chien_luoc: str,
    so_thang_muc_tieu: int,
    sai_so: float = 1000.0,
    max_thang: int = MAX_THANG,
) -> Dict[str, Any]:
    """
    [De xuat mo rong] Tim kiem nhi phan tren dap an: tim M* toi thieu de tat toan
    trong <= so_thang_muc_tieu thang (chan chi_tra_toi_thieu, K ngoai [1, max_thang], sai_so khong hop le).
    Luu y: voi snowball khi co hoa diem dac biet, tinh don dieu can kiem chung thuc nghiem.
    """
    if isinstance(max_thang, bool) or not isinstance(max_thang, int) or max_thang < 1:
        raise ValueError("max_thang phai la so nguyen >= 1.")

    if chien_luoc == "chi_tra_toi_thieu" or chien_luoc not in CHIEN_LUOC_CUNG_M:
        return {
            "trang_thai": "chien_luoc_khong_hop_le",
            "ngan_sach_toi_thieu": None,
            "ket_qua_mo_phong": None,
            "canh_bao": "Chi ho tro chien luoc snowball, avalanche hoac thu_tu_nhap (khong ho tro chi_tra_toi_thieu).",
        }
    if (
        isinstance(so_thang_muc_tieu, bool)
        or not isinstance(so_thang_muc_tieu, int)
        or so_thang_muc_tieu < 1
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
        kv for kv in ds_khoan_vay
        if kv["du_no_hien_tai"] > 0.0 and kv["trang_thai"] != "da_tat_toan"
    ]
    if not ds_con_no:
        return {
            "trang_thai": "da_tat_toan_tu_dau",
            "ngan_sach_toi_thieu": 0.0,
            "ket_qua_mo_phong": mo_phong_tra_no(ds_khoan_vay, chien_luoc, 1.0, max_thang=so_thang_muc_tieu),
            "canh_bao": None,
        }

    # Can duoi L = tong P_min ky 1; can tren H = tong (B + I) ky 1 (luon tat toan duoc trong 1 thang)
    low = sum(
        min(kv["khoan_tra_toi_thieu"], kv["du_no_hien_tai"] * (1.0 + kv["lai_suat_thang_chuan"]))
        for kv in ds_con_no
    )
    high = sum(
        kv["du_no_hien_tai"] * (1.0 + kv["lai_suat_thang_chuan"])
        for kv in ds_con_no
    )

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

    while high - low > sai_so_val:
        mid = (low + high) / 2.0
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
    canh_bao = None
    if kq_cuoi["trang_thai"] != "hoan_tat":
        canh_bao = "Khong xac nhan tat toan tai can tren do dac thu lam tron hoac thu tu uu tien."
    return {
        "trang_thai": "tim_thay",
        "ngan_sach_toi_thieu": high,
        "ket_qua_mo_phong": kq_cuoi,
        "canh_bao": canh_bao,
    }


# ==============================================================================
# CELL 4: TIEN XU LY, DOC FILE EXCEL/CSV, THEM KHOAN VAY & DINH DANG
# ==============================================================================

def _chuan_hoa_mot_ban_ghi(
    ban_ghi_tho: Dict[str, Any],
    chi_muc_ma: Dict[str, Dict[str, Any]],
    ngay_ref: date,
    nguong_sap_den_han: int,
    thu_tu_nhap: int,
    vi_tri_dong: int,
) -> Tuple[Optional[Dict[str, Any]], Optional[str], List[str]]:
    """Kiem tra 6 buoc tien xu ly cho 1 ban ghi tho (dung chung cho Ham 1 va them_khoan_vay)."""
    canh_bao_dong: List[str] = []

    # Buoc 1: Kiem tra thieu truong bat buoc (chuoi rong / khoang trang bi chan tai day)
    for cot in COT_BAT_BUOC:
        if cot not in ban_ghi_tho or _la_gia_tri_thieu(ban_ghi_tho[cot]):
            return None, f"Dong {vi_tri_dong}: Thieu truong bat buoc '{cot}'.", []

    # Buoc 2: Chuan hoa ma vay va chuoi enum
    ma_vay = chuan_hoa_ma_vay(ban_ghi_tho["ma_vay"])
    if not ma_vay:
        return None, f"Dong {vi_tri_dong}: ma_vay rong.", []
    if ma_vay in chi_muc_ma:
        return None, f"Dong {vi_tri_dong}: ma_vay '{ma_vay}' bi trung.", []

    loai_vay = str(ban_ghi_tho["loai_vay"]).strip().lower()
    don_vi_ls = str(ban_ghi_tho["don_vi_lai_suat"]).strip().lower()
    trang_thai = str(ban_ghi_tho["trang_thai"]).strip().lower()

    # Buoc 3: Kiem tra mien gia tri & ep kieu du lieu
    if loai_vay not in LOAI_VAY_HOP_LE:
        return None, f"Dong {vi_tri_dong} ({ma_vay}): loai_vay '{loai_vay}' ngoai danh muc.", []
    if don_vi_ls not in DON_VI_LS_HOP_LE:
        return None, f"Dong {vi_tri_dong} ({ma_vay}): don_vi_lai_suat '{don_vi_ls}' khong hop le.", []
    if trang_thai not in TRANG_THAI_HOP_LE:
        return None, f"Dong {vi_tri_dong} ({ma_vay}): trang_thai '{trang_thai}' khong hop le.", []

    du_no = _chuyen_doi_so_thuc(ban_ghi_tho["du_no_hien_tai"])
    lai_suat = _chuyen_doi_so_thuc(ban_ghi_tho["lai_suat"])
    khoan_tra_tt = _chuyen_doi_so_thuc(ban_ghi_tho["khoan_tra_toi_thieu"])
    if du_no is None or lai_suat is None or khoan_tra_tt is None:
        return None, f"Dong {vi_tri_dong} ({ma_vay}): Gia tri so khong hop le hoac khong huu han.", []
    if du_no < 0.0 or lai_suat < 0.0 or khoan_tra_tt < 0.0:
        return None, f"Dong {vi_tri_dong} ({ma_vay}): du_no, lai_suat va khoan_tra_toi_thieu phai >= 0.", []

    ngay_dh = _chuyen_doi_ngay(ban_ghi_tho["ngay_den_han"])
    if ngay_dh is None:
        return None, f"Dong {vi_tri_dong} ({ma_vay}): ngay_den_han khong hop le.", []

    # Buoc 4: Kiem tra nhat quan 2 chieu: du_no == 0 <=> "da_tat_toan"
    if (du_no == 0.0 and trang_thai != "da_tat_toan") or (du_no > 0.0 and trang_thai == "da_tat_toan"):
        return (
            None,
            f"Dong {vi_tri_dong} ({ma_vay}): Mau thuan 2 chieu giua du_no_hien_tai ({du_no}) va trang_thai ('{trang_thai}').",
            [],
        )

    # Buoc 5: Quy doi lai_suat_thang_chuan (GD-02) TRUOC khi kiem tra NGUONG_LAI_THANG
    lai_suat_thang_chuan = lai_suat / 1200.0 if don_vi_ls == "%/nam" else lai_suat / 100.0

    # Kiem tra canh bao nguong bat thuong (khong loai bo khoan vay)
    if du_no > NGUONG_DU_NO:
        canh_bao_dong.append(
            f"Dong {vi_tri_dong} ({ma_vay}): Canh bao du_no_hien_tai vuot nguong {NGUONG_DU_NO:,.0f} VND."
        )
    if lai_suat_thang_chuan > NGUONG_LAI_THANG:
        canh_bao_dong.append(
            f"Dong {vi_tri_dong} ({ma_vay}): Canh bao lai_suat_thang_chuan vuot nguong {NGUONG_LAI_THANG * 100:.2f}%/thang."
        )

    # Buoc 6: Kiem tra lech moc ngay_tham_chieu & tinh lai trang_thai dong (GD-07)
    if du_no > 0.0:
        so_ngay = (ngay_dh - ngay_ref).days
        if so_ngay < 0:
            trang_thai_dong = "qua_han"
        elif so_ngay <= nguong_sap_den_han:
            trang_thai_dong = "sap_den_han"
        else:
            trang_thai_dong = "chua_den_han"

        if trang_thai != trang_thai_dong:
            canh_bao_dong.append(
                f"Dong {vi_tri_dong} ({ma_vay}): trang_thai '{trang_thai}' lech moc tham chieu, "
                f"tu dong cap nhat thanh '{trang_thai_dong}'."
            )
            trang_thai = trang_thai_dong

    # Chuan hoa 2 truong tuy chon
    ten_kv_raw = ban_ghi_tho.get("ten_khoan_vay")
    ten_kv = "" if _la_gia_tri_thieu(ten_kv_raw) else str(ten_kv_raw).strip()
    if len(ten_kv) > MAX_DO_DAI_TEN:
        canh_bao_dong.append(
            f"Dong {vi_tri_dong} ({ma_vay}): ten_khoan_vay dai hon {MAX_DO_DAI_TEN} ky tu, da cat gon."
        )
        ten_kv = ten_kv[:MAX_DO_DAI_TEN]

    to_chuc_raw = ban_ghi_tho.get("to_chuc_cho_vay")
    to_chuc = "" if _la_gia_tri_thieu(to_chuc_raw) else str(to_chuc_raw).strip()

    ban_ghi_chuan = {
        "ma_vay": ma_vay,
        "loai_vay": loai_vay,
        "du_no_hien_tai": du_no,
        "lai_suat": lai_suat,
        "don_vi_lai_suat": don_vi_ls,
        "lai_suat_thang_chuan": lai_suat_thang_chuan,
        "ngay_den_han": ngay_dh,
        "trang_thai": trang_thai,
        "khoan_tra_toi_thieu": khoan_tra_tt,
        "thu_tu_nhap": thu_tu_nhap,
        "ten_khoan_vay": ten_kv,
        "to_chuc_cho_vay": to_chuc,
    }
    return ban_ghi_chuan, None, canh_bao_dong


def tien_xu_ly_va_nap_du_lieu(
    du_lieu_tho: List[Dict[str, Any]],
    ngay_tham_chieu: Any,
    nguong_sap_den_han: int = NGUONG_SAP_DEN_HAN,
) -> Tuple[List[Dict[str, Any]], Dict[str, Dict[str, Any]], List[str], List[str]]:
    """Ham 1: Tra ve (ds_khoan_vay, chi_muc_ma, ds_loi, ds_canh_bao)."""
    ngay_ref = _chuyen_doi_ngay(ngay_tham_chieu)
    if ngay_ref is None:
        raise ValueError("ngay_tham_chieu khong hop le.")

    ds_khoan_vay: List[Dict[str, Any]] = []
    chi_muc_ma: Dict[str, Dict[str, Any]] = {}
    ds_loi: List[str] = []
    ds_canh_bao: List[str] = []
    bo_dem_thu_tu = 1

    for idx, ban_ghi_tho in enumerate(du_lieu_tho, start=1):
        ban_ghi_chuan, loi, canh_bao_dong = _chuan_hoa_mot_ban_ghi(
            ban_ghi_tho, chi_muc_ma, ngay_ref, nguong_sap_den_han, bo_dem_thu_tu, idx
        )
        if loi is not None:
            ds_loi.append(loi)
            continue
        ds_khoan_vay.append(ban_ghi_chuan)
        chi_muc_ma[ban_ghi_chuan["ma_vay"]] = ban_ghi_chuan
        ds_canh_bao.extend(canh_bao_dong)
        bo_dem_thu_tu += 1

    return ds_khoan_vay, chi_muc_ma, ds_loi, ds_canh_bao


def them_khoan_vay(
    ds_khoan_vay: List[Dict[str, Any]],
    chi_muc_ma: Dict[str, Dict[str, Any]],
    ban_ghi_moi: Dict[str, Any],
    ngay_tham_chieu: Any,
    nguong_sap_den_han: int = NGUONG_SAP_DEN_HAN,
) -> Tuple[bool, str, List[str]]:
    """Them 1 khoan vay moi qua bo validate Ham 1; chi ghi khi hop le."""
    ngay_ref = _chuyen_doi_ngay(ngay_tham_chieu)
    if ngay_ref is None:
        return False, "ngay_tham_chieu khong hop le.", []

    thu_tu_tiep = max((kv["thu_tu_nhap"] for kv in ds_khoan_vay), default=0) + 1
    ban_ghi_chuan, loi, canh_bao = _chuan_hoa_mot_ban_ghi(
        ban_ghi_moi, chi_muc_ma, ngay_ref, nguong_sap_den_han, thu_tu_tiep, thu_tu_tiep
    )
    if loi is not None:
        return False, loi, []

    ds_khoan_vay.append(ban_ghi_chuan)
    chi_muc_ma[ban_ghi_chuan["ma_vay"]] = ban_ghi_chuan
    return True, f"Da them khoan vay '{ban_ghi_chuan['ma_vay']}'.", canh_bao


def xoa_khoan_vay(
    ds_khoan_vay: List[Dict[str, Any]],
    chi_muc_ma: Dict[str, Dict[str, Any]],
    ma_vay: Any,
) -> Tuple[bool, str]:
    """Xoa 1 khoan vay theo ma_vay khoi ca danh sach lan chi muc; khong sua gi neu loi.

    Ma vay duoc chuan hoa (cat khoang trang, viet hoa) giong khi them. Cac khoan vay con lai
    giu nguyen thu tu va thu_tu_nhap.
    """
    ma = chuan_hoa_ma_vay(ma_vay)
    if not ma:
        return False, "ma_vay khong duoc de trong."
    if ma not in chi_muc_ma:
        return False, f"Khong tim thay khoan vay '{ma}'."

    vi_tri = next((i for i, kv in enumerate(ds_khoan_vay) if kv.get("ma_vay") == ma), None)
    if vi_tri is None:
        return False, f"Chi muc va danh sach khong dong bo: '{ma}' co trong chi muc nhung khong co trong danh sach."

    del ds_khoan_vay[vi_tri]
    del chi_muc_ma[ma]
    return True, f"Da xoa khoan vay '{ma}'."


def doc_du_lieu_excel(
    duong_dan: str,
    ten_sheet: str = "DuLieu_Chuan",
    ma_tap_test: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Doc Excel (.xlsx) bang pandas/openpyxl; ep cot ma_vay ve str, giu nguyen NaN/Timestamp
    de Ham 1 xu ly. Neu truyen ma_tap_test ma thieu cot 'ma_tap_test' thi bao ValueError.
    """
    import pandas as pd

    df = pd.read_excel(
        duong_dan,
        sheet_name=ten_sheet,
        engine="openpyxl",
        dtype={"ma_vay": str},
        keep_default_na=True,
    )
    df.columns = [str(c).strip() for c in df.columns]

    if ma_tap_test is not None:
        if "ma_tap_test" not in df.columns:
            raise ValueError(
                f"Sheet '{ten_sheet}' khong co cot 'ma_tap_test' de loc ma '{ma_tap_test}'."
            )
        muc_tieu = str(ma_tap_test).strip().upper()
        cot_loc = df["ma_tap_test"].fillna("").astype(str).str.strip().str.upper()
        df = df[cot_loc == muc_tieu]

    cac_cot_co = [c for c in COT_CHUAN if c in df.columns]
    df = df[cac_cot_co]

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
    """Doc CSV ma hoa UTF-8 (chap nhan ca UTF-8-SIG), dau thap phan '.', giu dung 10 cot chuan."""
    ket_qua: List[Dict[str, Any]] = []
    with open(duong_dan, mode="r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            ban_ghi: Dict[str, Any] = {}
            for cot in COT_CHUAN:
                if cot in row:
                    val = row[cot]
                    ban_ghi[cot] = None if _la_gia_tri_thieu(val) else val
            ket_qua.append(ban_ghi)
    return ket_qua


def dinh_dang_vnd(so_tien: float) -> str:
    """Lam tron 0 chu so thap phan VND khi hien thi (GD-03), ngan cach hang nghin bang dau '.'."""
    so = _chuyen_doi_so_thuc(so_tien)
    if so is None:
        return "N/A"
    lam_tron = int(round(so, 0))
    return f"{lam_tron:,}".replace(",", ".") + " VNĐ"
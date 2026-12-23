# ==============================================================================
# CELL 5: KIEM THU TU DONG TC01-TC12, PATCH BO SUNG & DOI CHIEU CONG THUC
# ==============================================================================

import copy
import heapq
import importlib
import math
import os
import tempfile
from datetime import date, datetime

import loan_core as lc

importlib.reload(lc)

NGAY_REF = lc.NGAY_THAM_CHIEU_MAC_DINH  # 2026-12-21
KHOA_CHUAN_HAM4 = {
    "chien_luoc",
    "trang_thai",
    "so_thang",
    "tong_tien_lai",
    "tong_tien_tra",
    "tong_du_no_con_lai",
    "canh_bao",
    "lich_su",
}

DU_LIEU_CHUAN_THO = [
    {"ma_vay": "KV001", "loai_vay": "vay_ngan_hang", "du_no_hien_tai": 120_000_000, "lai_suat": 10.8, "don_vi_lai_suat": "%/nam",   "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 4_000_000, "ten_khoan_vay": "Vay mua xe gia dinh",   "to_chuc_cho_vay": "Ngan hang mo phong A"},
    {"ma_vay": "KV002", "loai_vay": "the_tin_dung",  "du_no_hien_tai": 18_000_000,  "lai_suat": 2.5,  "don_vi_lai_suat": "%/thang", "ngay_den_han": "2026-12-25", "trang_thai": "sap_den_han",  "khoan_tra_toi_thieu": 900_000,   "ten_khoan_vay": "The tin dung chi tieu", "to_chuc_cho_vay": "Ngan hang mo phong B"},
    {"ma_vay": "KV003", "loai_vay": "vay_tieu_dung", "du_no_hien_tai": 6_000_000,   "lai_suat": 1.5,  "don_vi_lai_suat": "%/thang", "ngay_den_han": "2026-12-18", "trang_thai": "qua_han",      "khoan_tra_toi_thieu": 600_000,   "ten_khoan_vay": "Vay tra gop thiet bi",  "to_chuc_cho_vay": "Cong ty tai chinh mo phong C"},
    {"ma_vay": "KV004", "loai_vay": "vay_ngan_hang", "du_no_hien_tai": 35_000_000,  "lai_suat": 12.0, "don_vi_lai_suat": "%/nam",   "ngay_den_han": "2026-12-28", "trang_thai": "sap_den_han",  "khoan_tra_toi_thieu": 1_500_000, "ten_khoan_vay": "Vay hoc tap mo phong",  "to_chuc_cho_vay": "Ngan hang mo phong A"},
    {"ma_vay": "KV005", "loai_vay": "vay_tieu_dung", "du_no_hien_tai": 12_000_000,  "lai_suat": 0.0,  "don_vi_lai_suat": "%/thang", "ngay_den_han": "2027-01-05", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 1_000_000, "ten_khoan_vay": "Tra gop dien thoai 0%", "to_chuc_cho_vay": "Cong ty tai chinh mo phong D"},
    {"ma_vay": "KV006", "loai_vay": "the_tin_dung",  "du_no_hien_tai": 9_500_000,   "lai_suat": 18.0, "don_vi_lai_suat": "%/nam",   "ngay_den_han": "2026-12-25", "trang_thai": "sap_den_han",  "khoan_tra_toi_thieu": 500_000,   "ten_khoan_vay": "The tin dung mua sam",  "to_chuc_cho_vay": "Ngan hang mo phong E"},
    {"ma_vay": "KV007", "loai_vay": "vay_tieu_dung", "du_no_hien_tai": 25_000_000,  "lai_suat": 15.6, "don_vi_lai_suat": "%/nam",   "ngay_den_han": "2026-12-29", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 1_200_000, "ten_khoan_vay": "Vay sua chua nha",      "to_chuc_cho_vay": "Cong ty tai chinh mo phong C"},
    {"ma_vay": "KV008", "loai_vay": "vay_ngan_hang", "du_no_hien_tai": 0,           "lai_suat": 9.5,  "don_vi_lai_suat": "%/nam",   "ngay_den_han": "2026-11-15", "trang_thai": "da_tat_toan",  "khoan_tra_toi_thieu": 0,         "ten_khoan_vay": "Vay tin chap da xong",  "to_chuc_cho_vay": "Ngan hang mo phong B"},
]

DU_LIEU_LOI_THO = [
    # 1. Hop le lam moc truoc dong trung ma
    {"ma_vay": "KV001", "loai_vay": "vay_ngan_hang", "du_no_hien_tai": 10_000_000, "lai_suat": 18.0, "don_vi_lai_suat": "%/nam", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 500_000},
    # 2. Thieu khoan_tra_toi_thieu (NaN / None)
    {"ma_vay": "L01", "loai_vay": "vay_tieu_dung", "du_no_hien_tai": 5_000_000, "lai_suat": 12.0, "don_vi_lai_suat": "%/nam", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": float("nan")},
    # 3. Trung ma sau chuan hoa
    {"ma_vay": " kv001 ", "loai_vay": "vay_ngan_hang", "du_no_hien_tai": 8_000_000, "lai_suat": 10.0, "don_vi_lai_suat": "%/nam", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 400_000},
    # 4. Ma rong
    {"ma_vay": "", "loai_vay": "vay_ngan_hang", "du_no_hien_tai": 8_000_000, "lai_suat": 10.0, "don_vi_lai_suat": "%/nam", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 400_000},
    # 5. Sai loai_vay
    {"ma_vay": "L02", "loai_vay": "vay_mua_nha", "du_no_hien_tai": 8_000_000, "lai_suat": 10.0, "don_vi_lai_suat": "%/nam", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 400_000},
    # 6. Du no am
    {"ma_vay": "L03", "loai_vay": "vay_ngan_hang", "du_no_hien_tai": -5_000_000, "lai_suat": 10.0, "don_vi_lai_suat": "%/nam", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 400_000},
    # 7. Lai suat loi ep kieu
    {"ma_vay": "L04", "loai_vay": "vay_ngan_hang", "du_no_hien_tai": 5_000_000, "lai_suat": "muoi phan tram", "don_vi_lai_suat": "%/nam", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 400_000},
    # 8. Ngay khong ton tai tren lich
    {"ma_vay": "L05", "loai_vay": "vay_ngan_hang", "du_no_hien_tai": 5_000_000, "lai_suat": 10.0, "don_vi_lai_suat": "%/nam", "ngay_den_han": "2027-02-30", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 400_000},
    # 9. Mau thuan 2 chieu (du_no == 0 nhung chua tat toan)
    {"ma_vay": "L06", "loai_vay": "vay_ngan_hang", "du_no_hien_tai": 0, "lai_suat": 10.0, "don_vi_lai_suat": "%/nam", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 0},
    # 10. Mau thuan 2 chieu (du_no > 0 nhung da_tat_toan)
    {"ma_vay": "L07", "loai_vay": "vay_ngan_hang", "du_no_hien_tai": 3_000_000, "lai_suat": 10.0, "don_vi_lai_suat": "%/nam", "ngay_den_han": "2027-01-10", "trang_thai": "da_tat_toan", "khoan_tra_toi_thieu": 300_000},
    # 11. Hop le nhung lech trang thai (+3 ngay ghi chua_den_han -> sap_den_han)
    {"ma_vay": "L08", "loai_vay": "the_tin_dung", "du_no_hien_tai": 4_000_000, "lai_suat": 2.0, "don_vi_lai_suat": "%/thang", "ngay_den_han": datetime(2026, 12, 24, 9, 30), "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 300_000},
]


def chay_ca(ma_tc, ham_test):
    try:
        ham_test()
        print(f"[{ma_tc}] Đạt")
        return True
    except Exception as exc:
        print(f"[{ma_tc}] Không đạt -> {type(exc).__name__}: {exc}")
        return False


ds_chuan, idx_chuan, loi_chuan, cb_chuan = lc.tien_xu_ly_va_nap_du_lieu(DU_LIEU_CHUAN_THO, NGAY_REF)
assert not loi_chuan and len(ds_chuan) == 8


def tc01():
    ds, idx, loi, cb = lc.tien_xu_ly_va_nap_du_lieu([], NGAY_REF)
    assert ds == [] and idx == {} and loi == [] and cb == []
    assert lc.sap_xep_khoan_vay([], "du_no") == []
    assert lc.lay_hang_doi_nhac_lich([], NGAY_REF, k=3) == []
    assert lc.lay_hang_doi_nhac_lich([], NGAY_REF, k=0) == []
    kq = lc.mo_phong_tra_no([], "snowball", 5_000_000)
    assert set(kq.keys()) == KHOA_CHUAN_HAM4
    assert kq["trang_thai"] == "da_tat_toan_tu_dau" and kq["so_thang"] == 0
    bang, ds_uu_tien, dai_dien, _ = lc.so_sanh_phuong_an([], 5_000_000)
    assert len(bang) == 4 and ds_uu_tien == [] and dai_dien is None


def tc02():
    ds_1, idx_1, loi_1, _ = lc.tien_xu_ly_va_nap_du_lieu([DU_LIEU_CHUAN_THO[2]], NGAY_REF)
    assert not loi_1 and len(ds_1) == 1
    assert lc.tim_khoan_vay_theo_ma(idx_1, " kv003 ")["ma_vay"] == "KV003"
    assert [x["ma_vay"] for x in lc.lay_hang_doi_nhac_lich(ds_1, NGAY_REF)] == ["KV003"]
    ds_kq = [lc.mo_phong_tra_no(ds_1, cl, 2_000_000) for cl in lc.CHIEN_LUOC_CUNG_M]
    for kq in ds_kq:
        assert kq["trang_thai"] == "hoan_tat" and kq["tong_du_no_con_lai"] == 0.0
    assert math.isclose(
        ds_kq[0]["tong_tien_lai"], ds_kq[1]["tong_tien_lai"],
        rel_tol=lc.SO_SANH_REL_TOL, abs_tol=lc.SO_SANH_ABS_TOL,
    )
    assert math.isclose(
        ds_kq[0]["tong_tien_lai"], ds_kq[2]["tong_tien_lai"],
        rel_tol=lc.SO_SANH_REL_TOL, abs_tol=lc.SO_SANH_ABS_TOL,
    )
    assert ds_kq[0]["so_thang"] == ds_kq[1]["so_thang"] == ds_kq[2]["so_thang"]
    kq_tt = lc.mo_phong_tra_no(ds_1, "chi_tra_toi_thieu", 0)
    assert kq_tt["trang_thai"] == "hoan_tat" and kq_tt["tong_du_no_con_lai"] == 0.0


def tc03():
    assert lc.tim_khoan_vay_tuan_tu(ds_chuan, "KV999") is None
    assert lc.tim_khoan_vay_theo_ma(idx_chuan, "KV999") is None
    assert lc.tim_khoan_vay_tuan_tu(ds_chuan, "") is None
    _, idx_loi_kq, ds_err, _ = lc.tien_xu_ly_va_nap_du_lieu(DU_LIEU_LOI_THO, NGAY_REF)
    assert "KV001" in idx_loi_kq
    assert any("bi trung" in e for e in ds_err)
    # Chuoi rong "" va "   " bi chan ngay o Buoc 1 boi _la_gia_tri_thieu()
    assert any("Thieu truong bat buoc 'ma_vay'" in e for e in ds_err)
    _, _, ds_err_ws, _ = lc.tien_xu_ly_va_nap_du_lieu(
        [dict(DU_LIEU_CHUAN_THO[0], ma_vay="   ")], NGAY_REF
    )
    assert len(ds_err_ws) == 1 and "Thieu truong bat buoc 'ma_vay'" in ds_err_ws[0]


def tc04():
    # (a) KV002 & KV006 trung ngay_den_han 2026-12-25 -> KV002 truoc KV006
    h1 = [x["ma_vay"] for x in lc.lay_hang_doi_nhac_lich(ds_chuan, NGAY_REF)]
    assert h1.index("KV002") < h1.index("KV006")

    # (b) Dua KV006 (9.5M) nhap TRUOC KV003 (6M), cung 1.5%/thang (18%/nam).
    # Kiem chung khoa phu du_no trong _tao_khoa_heap2 / heapify Avalanche van chon KV003 truoc.
    mau_av = [
        {"ma_vay": "KV006", "loai_vay": "the_tin_dung",  "du_no_hien_tai": 9_500_000, "lai_suat": 18.0, "don_vi_lai_suat": "%/nam",   "ngay_den_han": "2026-12-25", "trang_thai": "sap_den_han", "khoan_tra_toi_thieu": 500_000},
        {"ma_vay": "KV003", "loai_vay": "vay_tieu_dung", "du_no_hien_tai": 6_000_000, "lai_suat": 1.5,  "don_vi_lai_suat": "%/thang", "ngay_den_han": "2026-12-18", "trang_thai": "qua_han",     "khoan_tra_toi_thieu": 600_000},
    ]
    ds_av, _, loi_av, _ = lc.tien_xu_ly_va_nap_du_lieu(mau_av, NGAY_REF)
    assert not loi_av and ds_av[0]["ma_vay"] == "KV006" and ds_av[1]["ma_vay"] == "KV003"
    ds_lv_av = [
        {
            "ma_vay": kv["ma_vay"],
            "du_no": float(kv["du_no_hien_tai"]),
            "lai_suat_thang": float(kv["lai_suat_thang_chuan"]),
            "khoan_tra_toi_thieu": float(kv["khoan_tra_toi_thieu"]),
            "thu_tu_nhap": int(kv["thu_tu_nhap"]),
        }
        for kv in ds_av
    ]
    heap_av = [lc._tao_khoa_heap2(kv, i, "avalanche") for i, kv in enumerate(ds_lv_av)]
    heapq.heapify(heap_av)
    assert ds_lv_av[heapq.heappop(heap_av)[-1]]["ma_vay"] == "KV003"
    kq_av = lc.mo_phong_tra_no(ds_av, "avalanche", 3_500_000)
    kq_tt = lc.mo_phong_tra_no(ds_av, "thu_tu_nhap", 3_500_000)
    assert kq_av["trang_thai"] == "hoan_tat" and kq_av["so_thang"] == kq_tt["so_thang"]
    assert math.isclose(
        kq_av["tong_tien_lai"], kq_tt["tong_tien_lai"],
        rel_tol=lc.SO_SANH_REL_TOL, abs_tol=lc.SO_SANH_ABS_TOL,
    )

    # Kiem chung chong lech 1 ULP: 9.6%/nam == 0.8%/thang va 14.4%/nam == 1.2%/thang
    for ls_nam, ls_thang in ((9.6, 0.8), (14.4, 1.2)):
        mau_ulp = [
            {"ma_vay": "NHO_TRUOC", "loai_vay": "vay_tieu_dung", "du_no_hien_tai": 5_000_000,  "lai_suat": ls_thang, "don_vi_lai_suat": "%/thang", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 500_000},
            {"ma_vay": "LON_SAU",   "loai_vay": "vay_ngan_hang", "du_no_hien_tai": 10_000_000, "lai_suat": ls_nam,   "don_vi_lai_suat": "%/nam",   "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 500_000},
        ]
        ds_ulp, _, loi_ulp, _ = lc.tien_xu_ly_va_nap_du_lieu(mau_ulp, NGAY_REF)
        assert not loi_ulp
        k_nho = lc._tao_khoa_heap2(
            {"du_no": ds_ulp[0]["du_no_hien_tai"], "lai_suat_thang": ds_ulp[0]["lai_suat_thang_chuan"], "thu_tu_nhap": 1},
            0, "avalanche",
        )
        k_lon = lc._tao_khoa_heap2(
            {"du_no": ds_ulp[1]["du_no_hien_tai"], "lai_suat_thang": ds_ulp[1]["lai_suat_thang_chuan"], "thu_tu_nhap": 2},
            1, "avalanche",
        )
        assert k_lon[0] == k_nho[0] and k_nho < k_lon
        sx_ulp = lc.sap_xep_khoan_vay(ds_ulp, "lai_suat", giam_dan=True)
        assert [x["ma_vay"] for x in sx_ulp] == ["NHO_TRUOC", "LON_SAU"]

    # (c) 2 khoan giong het khac ma_vay -> Ham 5 tra du 3 phuong an dong hang
    mau_hoa = [
        {"ma_vay": "TH01", "loai_vay": "vay_tieu_dung", "du_no_hien_tai": 5_000_000, "lai_suat": 1.0, "don_vi_lai_suat": "%/thang", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 500_000},
        {"ma_vay": "TH02", "loai_vay": "vay_tieu_dung", "du_no_hien_tai": 5_000_000, "lai_suat": 1.0, "don_vi_lai_suat": "%/thang", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 500_000},
    ]
    ds_hoa, _, loi_hoa, _ = lc.tien_xu_ly_va_nap_du_lieu(mau_hoa, NGAY_REF)
    assert not loi_hoa
    _, ds_dong_hang, dai_dien, _ = lc.so_sanh_phuong_an(ds_hoa, 2_000_000)
    assert set(ds_dong_hang) == set(lc.CHIEN_LUOC_CUNG_M)
    assert dai_dien == "avalanche"


def tc05():
    ban_goc = copy.deepcopy(ds_chuan)
    h1 = lc.lay_hang_doi_nhac_lich(ds_chuan, NGAY_REF, nguong_sap_den_han=7)
    thu_tu_h1 = [x["ma_vay"] for x in h1]
    assert thu_tu_h1 == ["KV003", "KV002", "KV006", "KV004", "KV007", "KV005", "KV001"]
    nhan_theo_ma = {x["ma_vay"]: x["nhan_canh_bao"] for x in h1}
    assert nhan_theo_ma["KV004"] == "sap_den_han"   # +7 ngay
    assert nhan_theo_ma["KV007"] == "chua_den_han"  # +8 ngay
    assert "KV008" not in nhan_theo_ma
    for cl in ("snowball", "avalanche"):
        kq_heap = lc.mo_phong_tra_no(ds_chuan, cl, 12_000_000)
        kq_sort = lc.mo_phong_tra_no_sort_moi_thang(ds_chuan, cl, 12_000_000, giu_thu_tu_da_sap=False)
        kq_sort_ad = lc.mo_phong_tra_no_sort_moi_thang(ds_chuan, cl, 12_000_000, giu_thu_tu_da_sap=True)
        for kq_doi_chung in (kq_sort, kq_sort_ad):
            assert kq_heap["so_thang"] == kq_doi_chung["so_thang"]
            assert math.isclose(
                kq_heap["tong_tien_lai"], kq_doi_chung["tong_tien_lai"],
                rel_tol=lc.SO_SANH_REL_TOL, abs_tol=lc.SO_SANH_ABS_TOL,
            )
    assert ds_chuan == ban_goc  # khong bien doi du lieu goc


def tc06():
    ds_da_sap = lc.sap_xep_khoan_vay(ds_chuan, "du_no", giam_dan=False)
    ds_sau = lc.sap_xep_khoan_vay(ds_da_sap, "du_no", giam_dan=False)
    assert [x["ma_vay"] for x in ds_da_sap] == [x["ma_vay"] for x in ds_sau]
    assert lc.lay_hang_doi_nhac_lich(ds_da_sap, NGAY_REF, k=0) == []
    h1_tran = lc.lay_hang_doi_nhac_lich(ds_da_sap, NGAY_REF, k=10)
    assert len(h1_tran) == 7  # chi con 7 khoan du_no > 0


def tc07():
    ds_nguoc = lc.sap_xep_khoan_vay(ds_chuan, "du_no", giam_dan=True)
    ban_goc = copy.deepcopy(ds_nguoc)
    tang = lc.sap_xep_khoan_vay(ds_nguoc, "du_no", giam_dan=False)
    assert [x["du_no_hien_tai"] for x in tang] == sorted(x["du_no_hien_tai"] for x in ds_nguoc)
    giam = lc.sap_xep_khoan_vay(ds_nguoc, "lai_suat", giam_dan=True)
    assert giam[0]["ma_vay"] == "KV002"
    assert [x["ma_vay"] for x in giam].index("KV003") < [x["ma_vay"] for x in giam].index("KV006")
    assert ds_nguoc == ban_goc


def tc08():
    ds_ok, idx_ok, ds_err, ds_cb = lc.tien_xu_ly_va_nap_du_lieu(DU_LIEU_LOI_THO, NGAY_REF, nguong_sap_den_han=7)
    assert len(ds_err) == 9, f"Ky vong 9 dong loi, thuc te {len(ds_err)}"
    assert len(ds_ok) == 2
    assert math.isclose(idx_ok["KV001"]["lai_suat_thang_chuan"], 0.015, rel_tol=1e-12)
    assert idx_ok["L08"]["trang_thai"] == "sap_den_han"
    assert isinstance(idx_ok["L08"]["ngay_den_han"], date)
    assert any("tu dong cap nhat thanh 'sap_den_han'" in w for w in ds_cb)
    dong_date = dict(DU_LIEU_CHUAN_THO[0], ma_vay="DT01", ngay_den_han=date(2027, 1, 15))
    them_ok, _, _ = lc.them_khoan_vay(ds_ok, idx_ok, dong_date, NGAY_REF)
    assert them_ok and idx_ok["DT01"]["ngay_den_han"] == date(2027, 1, 15)
    try:
        import pandas as pd
        dong_ts = dict(DU_LIEU_CHUAN_THO[0], ma_vay="TS01", ngay_den_han=pd.Timestamp("2027-01-20"))
        ts_ok, _, _ = lc.them_khoan_vay(ds_ok, idx_ok, dong_ts, NGAY_REF)
        assert ts_ok and type(idx_ok["TS01"]["ngay_den_han"]) is date
    except ImportError:
        pass


def tc09():
    mau = [
        {"ma_vay": "VN01", "loai_vay": "vay_tieu_dung", "du_no_hien_tai": 5_000_000, "lai_suat": 0.0, "don_vi_lai_suat": "%/thang", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 1_000_000},
        {"ma_vay": "VN02", "loai_vay": "vay_ngan_hang", "du_no_hien_tai": 50_000_000_000, "lai_suat": 5.0, "don_vi_lai_suat": "%/thang", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 3_000_000_000},
    ]
    ds_vn, _, loi_vn, cb_vn = lc.tien_xu_ly_va_nap_du_lieu(mau, NGAY_REF)
    assert not loi_vn and len(ds_vn) == 2
    assert any("du_no_hien_tai vuot nguong" in w for w in cb_vn)
    assert any("lai_suat_thang_chuan vuot nguong" in w for w in cb_vn)
    # Du no con 0.8 VND sau Buoc 3 va sau Buoc 4 cascade deu dua ve 0
    mau_c3 = [{"ma_vay": "RC3", "loai_vay": "vay_tieu_dung", "du_no_hien_tai": 1000.8, "lai_suat": 0.0, "don_vi_lai_suat": "%/thang", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 1000.0}]
    ds_c3, _, _, _ = lc.tien_xu_ly_va_nap_du_lieu(mau_c3, NGAY_REF)
    kq_c3 = lc.mo_phong_tra_no(ds_c3, "snowball", 1000.0)
    assert kq_c3["trang_thai"] == "hoan_tat" and kq_c3["so_thang"] == 1
    mau_c4 = [{"ma_vay": "RC4", "loai_vay": "vay_tieu_dung", "du_no_hien_tai": 2000.8, "lai_suat": 0.0, "don_vi_lai_suat": "%/thang", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 1000.0}]
    ds_c4, _, _, _ = lc.tien_xu_ly_va_nap_du_lieu(mau_c4, NGAY_REF)
    kq_c4 = lc.mo_phong_tra_no(ds_c4, "snowball", 2000.0)
    assert kq_c4["trang_thai"] == "hoan_tat" and kq_c4["so_thang"] == 1
    # khoan_tra_toi_thieu > B + I -> thuc tra dung B + I, khong am
    mau_d = [{"ma_vay": "RD1", "loai_vay": "vay_tieu_dung", "du_no_hien_tai": 1_000_000, "lai_suat": 1.0, "don_vi_lai_suat": "%/thang", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 5_000_000}]
    ds_d, _, _, _ = lc.tien_xu_ly_va_nap_du_lieu(mau_d, NGAY_REF)
    kq_d = lc.mo_phong_tra_no(ds_d, "chi_tra_toi_thieu", 0)
    assert math.isclose(
        kq_d["tong_tien_tra"], 1_010_000.0,
        rel_tol=lc.SO_SANH_REL_TOL, abs_tol=lc.SO_SANH_ABS_TOL,
    )
    assert kq_d["tong_du_no_con_lai"] == 0.0


def tc10():
    kqa = lc.mo_phong_tra_no(ds_chuan, "snowball", 0)
    assert set(kqa.keys()) == KHOA_CHUAN_HAM4 and kqa["trang_thai"] == "ngan_sach_khong_hop_le" and kqa["so_thang"] == 0
    kqb = lc.mo_phong_tra_no(ds_chuan, "snowball", 5_000_000)
    assert set(kqb.keys()) == KHOA_CHUAN_HAM4 and kqb["trang_thai"] == "thieu_ngan_sach_toi_thieu" and kqb["so_thang"] == 0
    mau_c = [{"ma_vay": "LC1", "loai_vay": "vay_ngan_hang", "du_no_hien_tai": 100_000_000, "lai_suat": 2.0, "don_vi_lai_suat": "%/thang", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 1_000_000}]
    ds_c, _, _, _ = lc.tien_xu_ly_va_nap_du_lieu(mau_c, NGAY_REF)
    kqc = lc.mo_phong_tra_no(ds_c, "avalanche", 2_000_000)
    assert set(kqc.keys()) == KHOA_CHUAN_HAM4 and kqc["trang_thai"] == "khong_the_giam_du_no" and kqc["so_thang"] == 0
    assert "thang 1" in kqc["canh_bao"]
    # Bo so dung o kiem tra thang 4 -> so_thang = 3 (da hoan tat 3 thang)
    mau_d = [
        {"ma_vay": "A", "loai_vay": "vay_tieu_dung", "du_no_hien_tai": 10_000_000, "lai_suat": 0.0, "don_vi_lai_suat": "%/thang", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 500_000},
        {"ma_vay": "B", "loai_vay": "the_tin_dung",  "du_no_hien_tai": 20_000_000, "lai_suat": 5.0, "don_vi_lai_suat": "%/thang", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 200_000},
    ]
    ds_d, _, _, _ = lc.tien_xu_ly_va_nap_du_lieu(mau_d, NGAY_REF)
    kqd = lc.mo_phong_tra_no(ds_d, "snowball", 1_100_000)
    assert set(kqd.keys()) == KHOA_CHUAN_HAM4
    assert kqd["trang_thai"] == "khong_the_giam_du_no"
    assert kqd["so_thang"] == 3 and "thang 4" in kqd["canh_bao"]


def tc11():
    mau_cas = [
        {"ma_vay": "CS01", "loai_vay": "vay_tieu_dung", "du_no_hien_tai": 700_000,   "lai_suat": 0.0, "don_vi_lai_suat": "%/thang", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 300_000},
        {"ma_vay": "CS02", "loai_vay": "vay_tieu_dung", "du_no_hien_tai": 800_000,   "lai_suat": 0.0, "don_vi_lai_suat": "%/thang", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 300_000},
        {"ma_vay": "CS03", "loai_vay": "vay_tieu_dung", "du_no_hien_tai": 5_000_000, "lai_suat": 0.0, "don_vi_lai_suat": "%/thang", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 400_000},
    ]
    ds_cas, _, _, _ = lc.tien_xu_ly_va_nap_du_lieu(mau_cas, NGAY_REF)
    kq = lc.mo_phong_tra_no(ds_cas, "snowball", 3_000_000)
    thang1 = kq["lich_su"][0]
    assert math.isclose(thang1["tong_da_tra_thang"], 3_000_000.0, abs_tol=lc.SO_SANH_ABS_TOL)
    assert math.isclose(thang1["tong_du_no_con_lai"], 3_500_000.0, abs_tol=lc.SO_SANH_ABS_TOL)


def tc12():
    mau_360 = [{"ma_vay": "M360", "loai_vay": "vay_ngan_hang", "du_no_hien_tai": 500_000_000, "lai_suat": 1.0, "don_vi_lai_suat": "%/thang", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han", "khoan_tra_toi_thieu": 5_050_000}]
    ds_360, _, _, _ = lc.tien_xu_ly_va_nap_du_lieu(mau_360, NGAY_REF)
    bang_360, ds_opt_360, dd_360, _ = lc.so_sanh_phuong_an(ds_360, 5_100_000)
    assert bang_360[0]["so_thang"] == 360
    assert bang_360[0]["trang_thai"] == "chua_tat_toan_sau_max_thang"
    assert bang_360[0]["tong_du_no_con_lai"] > 0.0
    assert bang_360[0]["chenh_lech_lai"] is None and bang_360[0]["chenh_lech_thang"] is None
    assert ds_opt_360 == [] and dd_360 is None
    bang, ds_opt, dd, ghi_chu = lc.so_sanh_phuong_an(ds_chuan, 12_000_000)
    assert len(bang) == 4
    assert sum(1 for r in bang if r["nhom_ngan_sach"] == "Cùng ngân sách M") == 3
    assert "chỉ tham khảo" in bang[3]["nhom_ngan_sach"]
    assert dd in ds_opt and len(ghi_chu) > 0


def test_mo_rong_bsoa():
    assert lc.tim_ngan_sach_toi_thieu(ds_chuan, "chi_tra_toi_thieu", 12)["trang_thai"] == "chien_luoc_khong_hop_le"
    assert lc.tim_ngan_sach_toi_thieu(ds_chuan, "avalanche", 0)["trang_thai"] == "so_thang_muc_tieu_khong_hop_le"
    assert lc.tim_ngan_sach_toi_thieu(ds_chuan, "avalanche", 361)["trang_thai"] == "so_thang_muc_tieu_khong_hop_le"
    kq_k1 = lc.tim_ngan_sach_toi_thieu(ds_chuan, "avalanche", 1)
    assert kq_k1["trang_thai"] == "tim_thay" and kq_k1["ket_qua_mo_phong"]["so_thang"] == 1
    kq_k12 = lc.tim_ngan_sach_toi_thieu(ds_chuan, "avalanche", 12)
    assert kq_k12["trang_thai"] == "tim_thay" and kq_k12["ket_qua_mo_phong"]["so_thang"] <= 12


def test_patch_bo_sung():
    # Kiem chung sai_so khong hop le trong tim_ngan_sach_toi_thieu (NaN, Inf, bool, <= 0)
    for bad_eps in (float("nan"), float("inf"), float("-inf"), True, False, 0.0, -500.0, "abc"):
        try:
            lc.tim_ngan_sach_toi_thieu(ds_chuan, "avalanche", 12, sai_so=bad_eps)
            raise AssertionError(f"sai_so={bad_eps!r} phai nem ValueError")
        except ValueError:
            pass
    # Kiem chung doc_du_lieu_excel bao ValueError khi loc ma_tap_test nhung thieu cot
    try:
        import pandas as pd
        import openpyxl  # noqa: F401
        with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
            duong_dan_tmp = tmp.name
        try:
            pd.DataFrame(DU_LIEU_CHUAN_THO).to_excel(duong_dan_tmp, sheet_name="DuLieu_Chuan", index=False)
            try:
                lc.doc_du_lieu_excel(duong_dan_tmp, ten_sheet="DuLieu_Chuan", ma_tap_test="TC01")
                raise AssertionError("Thieu cot 'ma_tap_test' phai nem ValueError")
            except ValueError as err:
                assert "ma_tap_test" in str(err)
        finally:
            if os.path.exists(duong_dan_tmp):
                os.remove(duong_dan_tmp)
    except ImportError:
        pass


tat_ca_ca = [
    ("TC01", tc01), ("TC02", tc02), ("TC03", tc03), ("TC04", tc04),
    ("TC05", tc05), ("TC06", tc06), ("TC07", tc07), ("TC08", tc08),
    ("TC09", tc09), ("TC10", tc10), ("TC11", tc11), ("TC12", tc12),
    ("MO_RONG_BSOA", test_mo_rong_bsoa),
    ("PATCH_BO_SUNG", test_patch_bo_sung),
]
so_dat = sum(chay_ca(ma, fn) for ma, fn in tat_ca_ca)
print(f"\n==> Tong ket kiem thu: {so_dat}/{len(tat_ca_ca)} ca Đạt.")

# --- Doi chieu rieng cho sheet DoiChieu_CongThuc (KV002, KV003, KV006; M = 3.500.000) ---
print("\n=== DOI CHIEU RIENG (KV002, KV003, KV006 | M = 3.500.000 VND) ===")
tap_3_tho = [r for r in DU_LIEU_CHUAN_THO if r["ma_vay"] in ("KV002", "KV003", "KV006")]
ds_3, _, _, _ = lc.tien_xu_ly_va_nap_du_lieu(tap_3_tho, NGAY_REF)
for cl in ("snowball", "avalanche"):
    kq3 = lc.mo_phong_tra_no(ds_3, cl, 3_500_000)
    print(
        f"\nChien luoc: {cl} | trang_thai={kq3['trang_thai']} | "
        f"so_thang={kq3['so_thang']} | tong_lai={lc.dinh_dang_vnd(kq3['tong_tien_lai'])} | "
        f"tong_tra={lc.dinh_dang_vnd(kq3['tong_tien_tra'])}"
    )
    for dong in kq3["lich_su"]:
        print(
            f"  Thang {dong['thang']:02d}: lai={dong['tong_lai_thang']:,.2f} | "
            f"da_tra={dong['tong_da_tra_thang']:,.2f} | du_no_cuoi={dong['tong_du_no_con_lai']:,.2f}"
        )

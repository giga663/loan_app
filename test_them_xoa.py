"""Kiem thu them_khoan_vay va xoa_khoan_vay.

Chay: python test_them_xoa.py   (hoac: python -m pytest test_them_xoa.py)
Dat file nay cung thu muc voi loan_core.py.
"""
import copy

import loan_core as lc

NGAY_REF = lc.NGAY_THAM_CHIEU_MAC_DINH

DU_LIEU = [
    {"ma_vay": "KV001", "loai_vay": "vay_ngan_hang", "du_no_hien_tai": 120_000_000, "lai_suat": 10.8,
     "don_vi_lai_suat": "%/nam", "ngay_den_han": "2027-01-10", "trang_thai": "chua_den_han",
     "khoan_tra_toi_thieu": 4_000_000, "ten_khoan_vay": "Vay mua xe"},
    {"ma_vay": "KV002", "loai_vay": "the_tin_dung", "du_no_hien_tai": 18_000_000, "lai_suat": 2.5,
     "don_vi_lai_suat": "%/thang", "ngay_den_han": "2026-12-25", "trang_thai": "sap_den_han",
     "khoan_tra_toi_thieu": 900_000, "ten_khoan_vay": "The tin dung"},
    {"ma_vay": "KV003", "loai_vay": "vay_tieu_dung", "du_no_hien_tai": 6_000_000, "lai_suat": 1.5,
     "don_vi_lai_suat": "%/thang", "ngay_den_han": "2026-12-18", "trang_thai": "qua_han",
     "khoan_tra_toi_thieu": 600_000, "ten_khoan_vay": "Tra gop thiet bi"},
]

BAN_GHI_MOI = {
    "ma_vay": "KV099", "loai_vay": "vay_tieu_dung", "du_no_hien_tai": 10_000_000, "lai_suat": 12.0,
    "don_vi_lai_suat": "%/nam", "ngay_den_han": "2027-01-20", "trang_thai": "chua_den_han",
    "khoan_tra_toi_thieu": 500_000, "ten_khoan_vay": "Vay moi",
}


def _nap():
    ds, idx, loi, _ = lc.tien_xu_ly_va_nap_du_lieu(copy.deepcopy(DU_LIEU), NGAY_REF)
    assert loi == [] and len(ds) == 3
    return ds, idx


def _khong_doi(ds, idx, so_ds, so_idx):
    assert len(ds) == so_ds and len(idx) == so_idx


# ---------------------------------------------------------------- THEM
def test_them_hop_le():
    ds, idx = _nap()
    ok, msg, _ = lc.them_khoan_vay(ds, idx, dict(BAN_GHI_MOI), NGAY_REF)
    assert ok, msg
    assert len(ds) == 4 and len(idx) == 4
    assert idx["KV099"] is ds[-1]
    assert ds[-1]["thu_tu_nhap"] == 4


def test_them_chuan_hoa_ma():
    ds, idx = _nap()
    moi = dict(BAN_GHI_MOI, ma_vay="  kv099 ")
    ok, _, _ = lc.them_khoan_vay(ds, idx, moi, NGAY_REF)
    assert ok and "KV099" in idx and ds[-1]["ma_vay"] == "KV099"


def test_them_trung_ma_khong_phan_biet_hoa_thuong():
    ds, idx = _nap()
    ok, _, _ = lc.them_khoan_vay(ds, idx, dict(BAN_GHI_MOI, ma_vay="kv001"), NGAY_REF)
    assert not ok
    _khong_doi(ds, idx, 3, 3)


def test_them_thieu_truong_bat_buoc():
    ds, idx = _nap()
    moi = dict(BAN_GHI_MOI)
    del moi["lai_suat"]
    ok, _, _ = lc.them_khoan_vay(ds, idx, moi, NGAY_REF)
    assert not ok
    _khong_doi(ds, idx, 3, 3)


def test_them_lai_suat_am():
    ds, idx = _nap()
    ok, _, _ = lc.them_khoan_vay(ds, idx, dict(BAN_GHI_MOI, lai_suat=-1), NGAY_REF)
    assert not ok
    _khong_doi(ds, idx, 3, 3)


def test_them_du_no_mau_thuan_trang_thai():
    ds, idx = _nap()
    moi = dict(BAN_GHI_MOI, du_no_hien_tai=0)  # du no 0 nhung trang thai chua_den_han
    ok, _, _ = lc.them_khoan_vay(ds, idx, moi, NGAY_REF)
    assert not ok
    _khong_doi(ds, idx, 3, 3)


def test_them_ngay_sai_dinh_dang():
    ds, idx = _nap()
    ok, _, _ = lc.them_khoan_vay(ds, idx, dict(BAN_GHI_MOI, ngay_den_han="25/12/2026"), NGAY_REF)
    assert not ok
    _khong_doi(ds, idx, 3, 3)


# ---------------------------------------------------------------- XOA
def test_xoa_hop_le():
    ds, idx = _nap()
    cu = list(ds)
    ok, msg = lc.xoa_khoan_vay(ds, idx, "KV002")
    assert ok, msg
    assert len(ds) == 2 and len(idx) == 2
    assert "KV002" not in idx and all(kv["ma_vay"] != "KV002" for kv in ds)
    assert ds == [cu[0], cu[2]]                      # giu nguyen thu tu, khong dong cham ban ghi khac
    assert [kv["thu_tu_nhap"] for kv in ds] == [1, 3]


def test_xoa_chuan_hoa_ma():
    ds, idx = _nap()
    ok, _ = lc.xoa_khoan_vay(ds, idx, "  kv002 ")
    assert ok and "KV002" not in idx


def test_xoa_ma_khong_ton_tai():
    ds, idx = _nap()
    ok, _ = lc.xoa_khoan_vay(ds, idx, "KV404")
    assert not ok
    _khong_doi(ds, idx, 3, 3)


def test_xoa_ma_rong_hoac_none():
    ds, idx = _nap()
    for ma in ("", "   ", None):
        ok, _ = lc.xoa_khoan_vay(ds, idx, ma)
        assert not ok
    _khong_doi(ds, idx, 3, 3)


def test_xoa_hai_lan_lan_hai_that_bai():
    ds, idx = _nap()
    assert lc.xoa_khoan_vay(ds, idx, "KV001")[0]
    assert not lc.xoa_khoan_vay(ds, idx, "KV001")[0]
    _khong_doi(ds, idx, 2, 2)


def test_xoa_het_roi_them_lai():
    ds, idx = _nap()
    for ma in ("KV001", "KV002", "KV003"):
        assert lc.xoa_khoan_vay(ds, idx, ma)[0]
    _khong_doi(ds, idx, 0, 0)
    ok, _, _ = lc.them_khoan_vay(ds, idx, dict(BAN_GHI_MOI), NGAY_REF)
    assert ok and ds[0]["thu_tu_nhap"] == 1


def test_xoa_roi_them_lai_cung_ma():
    ds, idx = _nap()
    assert lc.xoa_khoan_vay(ds, idx, "KV003")[0]
    ok, _, _ = lc.them_khoan_vay(ds, idx, dict(BAN_GHI_MOI, ma_vay="KV003"), NGAY_REF)
    assert ok and len(ds) == 3


def test_chi_muc_va_danh_sach_dong_bo_sau_thao_tac():
    ds, idx = _nap()
    lc.them_khoan_vay(ds, idx, dict(BAN_GHI_MOI), NGAY_REF)
    lc.xoa_khoan_vay(ds, idx, "KV001")
    assert set(idx) == {kv["ma_vay"] for kv in ds}
    assert all(idx[kv["ma_vay"]] is kv for kv in ds)
    assert lc.tim_khoan_vay_theo_ma(idx, "KV001") is None
    assert lc.tim_khoan_vay_theo_ma(idx, "KV099") is ds[-1]


def test_xoa_anh_huong_den_mo_phong():
    ds, idx = _nap()
    day_du = lc.mo_phong_tra_no(ds, "avalanche", 20_000_000)
    assert day_du["trang_thai"] == "hoan_tat"
    lc.xoa_khoan_vay(ds, idx, "KV001")               # bo khoan vay lon nhat
    sau_xoa = lc.mo_phong_tra_no(ds, "avalanche", 20_000_000)
    assert sau_xoa["trang_thai"] == "hoan_tat"
    assert sau_xoa["tong_tien_lai"] < day_du["tong_tien_lai"]
    assert sau_xoa["so_thang"] < day_du["so_thang"]


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    loi = 0
    for ten, ham in tests:
        try:
            ham()
            print(f"[DAT]  {ten}")
        except AssertionError as e:
            loi += 1
            print(f"[LOI]  {ten}: {e}")
    print(f"==> {len(tests) - loi}/{len(tests)} ca Dat.")
    raise SystemExit(1 if loi else 0)

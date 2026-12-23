# Quản lý khoản vay cá nhân

Hai lớp tách rời: `loan_core.py` chứa toàn bộ logic (không import streamlit), `app.py` chỉ nhập liệu và hiển thị.

## Cấu trúc
```
loan_app/
├── loan_core.py        # core: nạp dữ liệu, sắp xếp, nhắc lịch, mô phỏng, tìm M*, thêm/xóa
├── app.py              # giao diện Streamlit (5 tab)
├── test_loan_core.py   # 14 ca kiểm thử core (tách từ notebook)
├── test_them_xoa.py    # 16 ca kiểm thử thêm/xóa khoản vay
├── data/sample.csv     # dữ liệu mẫu để thử nạp tệp
└── requirements.txt
```

## Chạy
```
pip install -r requirements.txt
python -m streamlit run app.py
```

## Kiểm thử core (không cần cài streamlit)
```
python test_loan_core.py
python test_them_xoa.py
```

## Tệp dữ liệu nhận được
- CSV hoặc Excel (sheet `DuLieu_Chuan`) với cột: ma_vay, loai_vay, du_no_hien_tai, lai_suat, don_vi_lai_suat, ngay_den_han, trang_thai, khoan_tra_toi_thieu, ten_khoan_vay, to_chuc_cho_vay.
- Excel cột tiếng Anh (sheet `loans_data`: loan_id, principal_balance, annual_interest_rate...) được tự đổi sang cột chuẩn.

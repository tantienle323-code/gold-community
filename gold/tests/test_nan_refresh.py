"""Test hồi quy lỗi NaN làm sập cập nhật mô hình (15/12/2026).

Nguyên nhân gốc: Yahoo đóng dấu giờ khác nhau theo mã (vàng 00:00,
^TNX 08:20, ^GSPC 09:30) nhưng code ghép theo timestamp chính xác,
nên US10Y_Yield trống toàn bộ và SP500 chỉ khớp vài phiên nửa ngày.
Cột trống toàn bộ khiến tiền xử lý rơi vào nhánh dự phòng giữ nguyên
NaN, rồi GradientBoostingClassifier ném ValueError khi huấn luyện.
"""
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from data.get_data import merge_daily_asset_frames  # noqa: E402
from data.preprocess_data import preprocess_gold_frame  # noqa: E402
from src.auto_refresh import run_refresh_if_due  # noqa: E402


def test_merge_aligns_tickers_by_calendar_day_not_timestamp():
    gold = pd.DataFrame({
        "Date": pd.to_datetime(["2026-12-14 00:00", "2026-12-15 00:00"]),
        "Open": [1.0, 2.0], "High": [1.0, 2.0], "Low": [1.0, 2.0],
        "Close": [1.0, 2.0], "Volume": [10.0, 20.0],
    })
    tnx = pd.DataFrame({
        "Date": pd.to_datetime(["2026-12-14 08:20", "2026-12-15 08:20"]),
        "US10Y_Yield": [4.10, 4.12],
    })
    sp500 = pd.DataFrame({
        "Date": pd.to_datetime(["2026-12-14 09:30", "2026-12-15 09:30"]),
        "SP500": [6800.0, 6850.0],
    })

    merged = merge_daily_asset_frames([gold, tnx, sp500])

    assert merged["US10Y_Yield"].tolist() == [4.10, 4.12]
    assert merged["SP500"].tolist() == [6800.0, 6850.0]
    assert (merged["Date"].dt.hour == 0).all()


def _raw_frame(rows=260, us10y_all_nan=True):
    rng = np.random.default_rng(42)
    close = 2000 + np.cumsum(rng.normal(0, 5, rows))
    return pd.DataFrame({
        "Date": pd.bdate_range("2025-01-01", periods=rows),
        "Open": close, "High": close + 5, "Low": close - 5,
        "Close": close, "Volume": 1000.0,
        "USD_Index": 100 + np.cumsum(rng.normal(0, 0.1, rows)),
        "US10Y_Yield": np.nan if us10y_all_nan else 4.0,
        "Crude_Oil": 70 + np.cumsum(rng.normal(0, 0.2, rows)),
        "SP500": 6000 + np.cumsum(rng.normal(0, 10, rows)),
    })


def test_preprocess_all_nan_aux_column_does_not_keep_nan_rows():
    processed = preprocess_gold_frame(_raw_frame())

    assert not processed.empty
    # Cột phụ trợ trống toàn bộ vẫn giữ để giao diện báo "chưa có
    # dữ liệu", nhưng mọi cột còn lại phải sạch NaN (trừ Target của
    # phiên cuối chưa có nhãn).
    assert processed["US10Y_Yield"].isna().all()
    feature_cols = [
        c for c in processed.columns
        if c not in ("Target",) and not processed[c].isna().all()
    ]
    assert not processed[feature_cols].isna().any().any()


def test_train_survives_nan_features(tmp_path, monkeypatch):
    import src.train as train

    rng = np.random.default_rng(7)
    rows = 160
    close = 2000 + np.cumsum(rng.normal(0, 5, rows))
    frame = pd.DataFrame({
        "Date": pd.bdate_range("2025-01-01", periods=rows),
        "Open": close, "High": close + 5, "Low": close - 5,
        "Close": close, "Volume": 1000.0,
        "Return": pd.Series(close).pct_change().fillna(0.0),
        "Feature_A": rng.normal(size=rows),
        "Feature_B": rng.normal(size=rows),
        # Cột phụ trợ trống toàn bộ + cột thiếu vài hàng đầu.
        "US10Y_Yield": np.nan,
        "SP500": [np.nan] * 10 + list(rng.normal(6000, 50, rows - 10)),
    })
    frame["Target"] = (
        pd.Series(close).shift(-1) > pd.Series(close)
    ).where(pd.Series(close).shift(-1).notna()).astype(float)

    data_path = tmp_path / "processed.csv"
    model_path = tmp_path / "model.pkl"
    frame.to_csv(data_path, index=False)
    monkeypatch.setattr(train, "DATA_PATH", str(data_path))
    monkeypatch.setattr(train, "MODEL_DIR", str(tmp_path))
    monkeypatch.setattr(train, "MODEL_PATH", str(model_path))

    train.train_and_evaluate()

    payload = pickle.loads(model_path.read_bytes())
    assert "US10Y_Yield" not in payload["feature_cols"]
    assert "SP500" in payload["feature_cols"]


def test_refresh_error_status_has_friendly_user_message(tmp_path):
    def failing_refresh():
        raise ValueError(
            "Input X contains NaN. GradientBoostingClassifier "
            "does not accept missing values..."
        )

    status = run_refresh_if_due(tmp_path, failing_refresh, force=True)

    assert status["status"] == "error"
    # Chi tiết kỹ thuật vẫn nằm trong status file để tra cứu...
    assert "GradientBoostingClassifier" in status["message"]
    # ...nhưng thông điệp cho người dùng thì ngắn, tiếng Việt, sạch.
    user_message = status["user_message"]
    assert "GradientBoosting" not in user_message
    assert "NaN" not in user_message
    assert "mô hình cũ" in user_message


def test_sidebar_does_not_show_raw_refresh_error():
    app_source = (
        Path(__file__).resolve().parent.parent / "app.py"
    ).read_text(encoding="utf-8")
    assert 'auto_refresh_status.get("message"' not in app_source
    assert 'manual_status.get(\'message\'' not in app_source


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

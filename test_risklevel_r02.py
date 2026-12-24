import pytest
from scoring import get_risk_level
import numpy

# 第一组：正常返回风险等级
@pytest.mark.parametrize("score, expected", [
    (79.9, "中风险"),
    (49.5, "高风险"),
])
def test_valid_scores(score, expected):
    assert get_risk_level(score) == expected


# 第二组：应该报错
@pytest.mark.parametrize("score, error", [
    (-1, ValueError),
    (101, ValueError),
    (True, TypeError),
    ("80", TypeError),
    (None, TypeError),
    (float("nan"), ValueError),
    (numpy.int64(80), TypeError),
])
def test_invalid_scores(score, error):
    with pytest.raises(error):
        get_risk_level(score)
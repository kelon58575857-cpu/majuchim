import math

import pytest

from tools.noise_eval import add_noise, cer


def test_cer():
    assert cer("등본 떼러", "등본 떼러") == 0.0
    assert cer("가나다라", "가나다") == pytest.approx(0.25)
    assert cer("", "") == 0.0 and cer("", "a") == 1.0


def test_add_noise_hits_target_snr():
    sig = [int(8000 * math.sin(2 * math.pi * 220 * i / 16000)) for i in range(16000)]
    for snr in (20, 10, 0):
        noisy = add_noise(sig, snr)
        ps = sum(x * x for x in sig) / len(sig)
        pn = sum((a - b) ** 2 for a, b in zip(noisy, sig, strict=True)) / len(sig)
        assert 10 * math.log10(ps / pn) == pytest.approx(snr, abs=0.7)

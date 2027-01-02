import unittest

import numpy as np

from enhance import HOP, observe, render, run, stft


class TestAudio(unittest.TestCase):
    def test_delay(self):
        rng = np.random.default_rng(417)
        audio = rng.normal(0, 0.15, HOP * 256 + 132)
        y = run(audio)
        for j in [4, 29, 128, 220]:
            alt = audio.copy()
            alt[j * HOP :] *= -1
            # The last input sample available is at the end of the current
            # block plus three 10 ms blocks of algorithmic delay.
            end = (j - 3) * HOP
            np.testing.assert_array_equal(run(alt)[:end], y[:end])

    def test_length_silence_reconstruction(self):
        for n in (39, 480, 1920, 4947, 24000):
            x = np.random.default_rng(181).normal(0, 0.03, n)
            s = stft(x)
            _, w = observe(s)
            np.testing.assert_allclose(render(s, np.ones_like(w), n), x, atol=1.0e-12)
            np.testing.assert_array_equal(run(np.zeros(n)), np.zeros(n))


if __name__ == "__main__":
    unittest.main()

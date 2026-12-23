"""Generate causal CQT magnitude spectrograms for note_filter.py.

Each frame uses only samples up to its own timestamp (no centering).
Keep this file in the same folder as note_filter.py.
"""
import os
import numpy as np
import librosa
from tqdm import tqdm

from filter2 import BINS_PER_OCTAVE, FMIN

SR = 22050
HOP = 512
N_BINS = 306  # A0 up to about 10 kHz
INPUT_DIR = "samples/filter"
OUTPUT_DIR = "spectrograms/spectrograms36/"




def make_kernels(sr=SR):
    """One windowed complex exponential per bin, with constant Q."""
    q = 1.0 / (2 ** (1 / BINS_PER_OCTAVE) - 1)
    kernels = []
    for k in range(N_BINS):
        f = FMIN * 2 ** (k / BINS_PER_OCTAVE)
        length = int(round(q * sr / f))
        window = np.hanning(length)
        phase = np.exp(-2j * np.pi * f * np.arange(length) / sr)
        # A sine of amplitude A gives a peak of about A
        kernel = 2 * window / window.sum() * phase
        # Two real arrays, so no complex BLAS routine is needed
        kernels.append((kernel.real.copy(), kernel.imag.copy()))
    return kernels


def causal_cqt(y, kernels, hop=HOP):
    """Return [T, N_BINS] magnitudes; frame t ends at sample (t + 1) * hop."""
    longest = len(kernels[0][0])
    padded = np.concatenate([np.zeros(longest), y]).astype(np.float64)
    if not np.isfinite(padded).all():
        raise ValueError("audio contains NaN or infinite samples")
    out = np.zeros((len(y) // hop, len(kernels)), np.float32)
    for t in range(len(out)):
        end = longest + (t + 1) * hop
        for k, (real, imag) in enumerate(kernels):
            segment = padded[end - len(real):end]
            out[t, k] = np.hypot(np.einsum("i,i->", real, segment),
                                 np.einsum("i,i->", imag, segment))
    bad = np.flatnonzero(~np.isfinite(out).all(axis=0))
    if bad.size:
        raise FloatingPointError(f"non-finite values in bins {bad.tolist()}")
    return out


def main():
    kernels = make_kernels()
    os.makedirs(os.path.join(OUTPUT_DIR, "singlenotes"), exist_ok=True)
    for name in tqdm(sorted(os.listdir(INPUT_DIR))):
        if not name.lower().endswith(".wav"):
            continue
        y, _ = librosa.load(os.path.join(INPUT_DIR, name), sr=SR, mono=True)
        save = os.path.splitext(name)[0] + ".txt"
        if len(name) == 6:  # same convention as your script
            save = os.path.join("singlenotes", save)
        np.savetxt(os.path.join(OUTPUT_DIR, save), causal_cqt(y, kernels))


if __name__ == "__main__":
    main()

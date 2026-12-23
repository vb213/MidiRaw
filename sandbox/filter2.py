"""Online polyphonic note recognition on CQT magnitude frames.

Assumptions: input is linear magnitude (not dB), bins are log-spaced,
bin 0 is FMIN. Set the constants below to match your CQT.
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

BINS_PER_OCTAVE = 36
FMIN = 27.5  # Hz (A0)


class OnlineNoteRecognizer:
    def __init__(self, n_bins, bins_per_octave=BINS_PER_OCTAVE, fmin=FMIN,
                 rolloffs=(0.5, 1.0, 2.0), n_harmonics=16, beta=1e-4,
                 peak_width=0.7, iterations=15, sparsity=0.05,
                 floor_weight=1.0, on_threshold=0.08, off_threshold=0.04,
                 on_frames=2, off_frames=5, gate=1e-3, prominence=8.0, min_fundamental=0.08):
        self.n_bins = n_bins
        self.iterations, self.sparsity = iterations, sparsity
        self.floor_weight, self.gate = floor_weight, gate
        self.prominence, self.min_fundamental = prominence, min_fundamental
        self.on_threshold, self.off_threshold = on_threshold, off_threshold
        self.on_frames, self.off_frames = on_frames, off_frames
        self.median_size = bins_per_octave + 1

        # Fundamental bin of every piano note (MIDI 21..108) inside the range
        freqs = 440.0 * 2.0 ** ((np.arange(21, 109) - 69) / 12)
        pos = bins_per_octave * np.log2(freqs / fmin)
        self.note_bins = pos[(pos > -0.5) & (pos < n_bins - 0.5)]
        self.n_notes = len(self.note_bins)
        if self.n_notes == 0:
            raise ValueError("no piano note falls inside the spectrum range")
        self.n_timbres = len(rolloffs)

        bins = np.arange(n_bins)[:, None]
        h = np.arange(1, n_harmonics + 1)
        offsets = bins_per_octave * np.log2(
            h * np.sqrt((1 + beta * h**2) / (1 + beta)))

        # Note templates, ordered [note, timbre]
        atoms = []
        for b0 in self.note_bins:
            peaks = np.exp(-0.5 * ((bins - b0 - offsets) / peak_width) ** 2)
            atoms += [peaks @ h.astype(float) ** -r for r in rolloffs]
        # Broad atoms that absorb noise
        centres = np.linspace(0, n_bins - 1, 10)
        width = n_bins / 12
        atoms += list(np.exp(-0.5 * ((bins[:, 0] - centres[:, None]) / width) ** 2))
        W = np.array(atoms).T
        self.W = W / W.sum(axis=0, keepdims=True)

        # Bins of the first five partials, used for onset detection
        partial = np.rint(self.note_bins[:, None] + offsets[:5]).astype(int)
        self.partial_valid = (partial >= 0) & (partial < n_bins)
        self.partial_bins = np.clip(partial, 0, n_bins - 1)
        self.reset()

    def reset(self):
        self.a = np.zeros(self.W.shape[1])
        self.active = np.zeros(self.n_notes, bool)
        self.on_count = np.zeros(self.n_notes, int)
        self.off_count = np.zeros(self.n_notes, int)
        self.previous = np.zeros(self.n_bins)

    def _remove_floor(self, x):
        half = self.median_size // 2
        padded = np.pad(x, half, mode="reflect")
        floor = np.median(sliding_window_view(padded, self.median_size), axis=1)
        return np.maximum(x - self.floor_weight * floor, 0)

    def _decompose(self, y):
        a = np.maximum(self.a, 1e-3 * y.sum() / len(self.a))
        eps = 1e-6 * y.max()
        for _ in range(self.iterations):
            a *= self.W.T @ (y / (self.W @ a + eps)) / (1 + self.sparsity)
        self.a = a
        return a

    def _scores(self, y, a):
        """Increase in KL divergence when each note is removed."""
        n = self.n_notes * self.n_timbres
        parts = self.W[:, :n] * a[:n]
        contrib = parts.reshape(self.n_bins, self.n_notes, -1).sum(axis=2)
        model = (self.W @ a + 1e-3 * y.max())[:, None]
        without = np.maximum(model - contrib, 1e-3 * y.max())
        delta = (y[:, None] * np.log(model / without)).sum(axis=0)
        return (delta - contrib.sum(axis=0)) / y.sum()

    def step(self, frame):
        """Process one frame using only this frame and past state."""
        x = np.asarray(frame, dtype=float)
        flux = np.maximum(x - self.previous, 0)
        self.previous = x.copy()
        mask = np.zeros(self.n_bins, np.uint8)
        y = self._remove_floor(x)
        if y.max() < max(self.gate, self.prominence * np.median(x)):
            self.a[:] = 0
            self.active[:] = False
            self.on_count[:] = 0
            self.off_count[:] = 0
            return mask

        scores = self._scores(y, self._decompose(y))

        v = self.partial_valid
        rise = (flux[self.partial_bins] * v).sum(axis=1)
        level = (x[self.partial_bins] * v).sum(axis=1)
        onset = rise > 0.5 * level

        nominal = np.rint(self.note_bins).astype(int)
        near = np.max([y[np.clip(nominal + d, 0, self.n_bins - 1)] for d in (-1, 0, 1)], axis=0)
        present = near > self.min_fundamental * y.max()
        above = (scores > self.on_threshold) & present
        self.on_count = np.where(above, self.on_count + 1, 0)
        start = above & ((self.on_count >= self.on_frames) | onset)
        below = (scores < self.off_threshold) | ~present
        self.off_count = np.where(below, self.off_count + 1, 0)
        self.active = (self.active | start) & (self.off_count < self.off_frames)

        for b in self.note_bins[self.active]:
            centre = int(round(b))
            lo, hi = max(centre - 1, 0), min(centre + 2, self.n_bins)
            mask[lo + np.argmax(x[lo:hi])] = 1
        return mask
    def predict_sequence(self, spectrum):
        s = np.asarray(spectrum, dtype=float)
        output = np.zeros(s.shape, np.uint8)
        for t, frame in enumerate(s):
            output[t] = self.step(frame)
        return to_semitones(output)

def to_semitones(mask36: np.ndarray) -> np.ndarray:
    """[T, N] mask at 36 bins/octave (bin 0 = A0) -> [T, notes] at 12."""
    n_notes = (mask36.shape[1] + 1) // 3
    padded = np.pad(mask36, ((0, 0), (1, 2)))[:, :3 * n_notes]
    return padded.reshape(len(mask36), n_notes, 3).max(axis=2)




def filter(spectrum_sequence: np.ndarray = None) -> np.ndarray:
    """Map a [T, N] magnitude CQT to a [T, N] binary (uint8) note mask.

    Frames are fed to the recognizer one at a time, as in live use.
    """
    if spectrum_sequence is None:
        raise ValueError("spectrum_sequence is required")
    s = np.asarray(spectrum_sequence, dtype=float)
    if s.ndim != 2:
        raise ValueError("spectrum_sequence must have shape [T, N]")
    if not np.all(np.isfinite(s)):
        raise ValueError("expected finite linear magnitudes")
    if np.any(s < 0):
        raise ValueError("non-negative linear magnitudes")

    recognizer = OnlineNoteRecognizer(
        s.shape[1],
        n_harmonics=38,
        peak_width=1.4158177933550282, 
        iterations=15, 
        sparsity=0.0030857057498917444,       
        floor_weight=1.192900747921271, 
        on_threshold= 0.3245936916085245, 
        off_threshold=0.11979312480912305,
        on_frames=1, 
        off_frames=10, 
        gate=0.07602951345367548, 
        prominence=2.751003267026072, 
        beta=1.0975692110843736e-05,
        min_fundamental=0.3939424061372696,
        rolloffs=[
            0.09424271042900874,
            0.26747630716985155,
            0.5007296619902324
        ]
        )
    output = np.zeros(s.shape, np.uint8)
    for t, frame in enumerate(s):
        output[t] = recognizer.step(frame)
    return to_semitones(output)
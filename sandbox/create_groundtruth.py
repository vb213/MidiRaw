from utils import notename_to_index
import numpy as np
from viz import plot_spectrogram_comparison_overlay


def set_row(notename, spectrum, fr, to):
    index = notename_to_index(notename)
    spectrum[:, index ] = np.zeros_like(spectrum[:, index])
    spectrum[fr:to, index ] = np.ones((to-fr,))
    return spectrum

filename = "d6"
spectrum = np.loadtxt(f"spectrograms/singlenotes/{filename}.txt")
#groundtruth = np.loadtxt(f"groundtruths/{filename}.txt") #np.zeros_like(spectrum)
groundtruth = np.zeros_like(spectrum)

set_row(filename, groundtruth, 2, 42)



cutoff = 90

spectrum = spectrum[:cutoff]
groundtruth = groundtruth[:cutoff]
plot_spectrogram_comparison_overlay(spectrum1=spectrum, spectrum2=groundtruth,
                                    alpha=0.0
                                    )


np.savetxt(f"spectrograms/singlenotes/{filename}.txt", spectrum)
np.savetxt(f"groundtruths/singlenotes/{filename}.txt", groundtruth)

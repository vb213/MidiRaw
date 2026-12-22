from filter2 import filter
import os
import numpy as np
from viz import plot_spectrogram_comparison
folder = "spectrograms/chords"
savepath= "results/chords/"
for file in os.listdir(folder):
    spectrum = np.loadtxt(os.path.join(folder, file))

    filtered = filter(spectrum_sequence=spectrum)

    plot_spectrogram_comparison(spectrum1=spectrum, spectrum2=filtered, savepath=os.path.join(savepath, f"{file[:-4]}.png"))


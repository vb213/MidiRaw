from kalman_benchnarks import filter_spectrum_raw as filter
import os
import numpy as np
from viz import plot_spectrogram_comparison



folder = "spectrograms/power/singlenotes"
savepath= "results/singlenotes/"
for file in os.listdir(folder):
    if not file.endswith(".txt"):
        continue
    print(f"Filtering {file}")
    spectrum = np.loadtxt(os.path.join(folder, file))

    filtered = filter(spectrum)
    print(filtered.shape)
    plot_spectrogram_comparison(spectrum1=spectrum, spectrum2=filtered, savepath=os.path.join(savepath, f"{file[:-4]}.png"), vert=True)



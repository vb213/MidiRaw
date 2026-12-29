from kalman_benchnarks import filter_spectrum_binary, filter_for_notes_only, single_notes_filter
import os
import numpy as np
from viz import plot_spectrogram_comparison



folder = "spectrograms/power/melodies"
savepath= "results/melodies/"
os.makedirs(savepath, exist_ok=True)
for file in os.listdir(folder):
    if not file.endswith(".txt"):
        continue
    print(f"Filtering {file}")
    spectrum = np.loadtxt(os.path.join(folder, file))

    #filtered, bin_spectrum = filter_spectrum_binary(spectrum)
    filtered = single_notes_filter(spectrum, H_path="pythonlogs/logH_power_simple_calibrated.txt")
    print(filtered.shape)
    plot_spectrogram_comparison(spectrum1=spectrum, spectrum2=filtered, savepath=os.path.join(savepath, f"{file[:-4]}.png"), vert=True)



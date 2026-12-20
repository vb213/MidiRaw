import numpy as np
from viz import plot_spectrogram_comparison

spectrum = np.loadtxt("python-tests/spectrograms/onlybass/aseite.txt")

spectrum_filtered = np.zeros_like(spectrum)

threshold = 0.2



def max_kernel(spectrum_slice, length):
    half_length, _= divmod(length, 2)
    filtered_spectrum_splice=np.zeros_like(spectrum_slice)
    for bin in range(half_length, spectrum_slice.shape[0] - half_length):
        if np.argmax(spectrum_slice[bin - half_length:bin+half_length]) == half_length:
            filtered_spectrum_splice[bin] = 1

    return filtered_spectrum_splice


def threshold_kernel(spectrum_slice, kernel = np.array([-1.5, 1, -1.5])):
    filtered_spectrum_slice = np.zeros_like(spectrum_slice)
    for bin in range(1, spectrum_slice.shape[0]-1):
    
    
            filtered_spectrum_slice[bin] = spectrum_slice[bin-1:bin+2] @ kernel
            if filtered_spectrum_slice[bin] > threshold:
                filtered_spectrum_slice[bin] = 1
                break

    return filtered_spectrum_slice


for t in range(spectrum.shape[0]):
    spectrum_filtered[t] = max_kernel(spectrum[t], 3)


spectrum_filtered[spectrum_filtered < 0] = 0

plot_spectrogram_comparison(spectrum1=spectrum, spectrum2=spectrum_filtered)
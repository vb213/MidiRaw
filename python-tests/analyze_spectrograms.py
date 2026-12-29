import os
import numpy as np
import log
from utils import notename_to_index
from viz import plot1dtimeseries
#n_semitones=12\log_2(n)

pattern=[0, 12, 19, 24, 28, 31, 34, 36, 38, 40]#, 42,43,44, 46, 47]
pattern2=[0, 12, 19, 24, 28]
N_FREQ_BINS = 84
def filter_spec(spec, index, pattern, extended=True, normalize=False):
    spec_filtered = np.zeros_like(spec)
    factor = spec[index]
    for p in pattern:
        if 0 <= index + p < len(spec):
            spec_filtered[index + p] = spec[index + p] / factor
        if not extended:
            continue
        if 0 < index + p - 1 < len(spec):
            spec_filtered[index + p - 1] = spec[index + p - 1]/ factor
        if 0 < index + p + 1 < len(spec):
            spec_filtered[index + p + 1] = spec[index + p + 1]/ factor
    return spec_filtered

    return 
def get_mean_characteristics(spectrogram, index, pattern, extended=True):
    mean_spec = np.mean(spectrogram[10:30], axis=0)

    return filter_spec(mean_spec, index, pattern, extended)



def create_H_matrix(pattern, save_path, single_notes_path, extended=True):
    H = np.eye(N_FREQ_BINS)
    # index 0 ist tief



    log.clear_logfile(save_path)
    # add bases
    for filename in os.listdir(single_notes_path):
        if filename.endswith(".txt"):
            spectrogram = np.loadtxt(os.path.join(single_notes_path, filename))
            index = notename_to_index(filename.split(".")[0])
            mean_characteristics = get_mean_characteristics(spectrogram, index, pattern, extended)
            H[:, index] = mean_characteristics


    # shift bases for
    update = []
    last_active_i = 0
    for i in range(H.shape[1]):
        if np.linalg.norm(H[:, i]- np.eye(H.shape[0])[:, i]) < 1e-6:
            update.append(i)
            
        else: 
            print("Updating ", update)
            for j in update:
                H[:, j] = np.roll(H[:,i], j - i)
                #H[:max(j-1,0), j] = 0
                H[j - i:, j] = 0
            last_active_i = i
            update = []
    print("Updating ", update)
    for j in update:
        H[:, j] = np.roll(H[:,last_active_i], j - last_active_i)
        H[:j-1, j] = 0


    np.savetxt(save_path, H, fmt="%.6f")


def create_binary_H_matrix(pattern, neg_pattern, save_path, bins=84):
    H = np.zeros((bins, bins))

    for i in range(H.shape[1]):
        for p in pattern:
            lb = max(i+p-1, 0)
            ub = min(i+p+2, H.shape[1])
            if lb > ub:
                continue
            print(lb, ub, ub-lb)
            H[lb:ub, i] = np.ones((ub-lb))
        for p in neg_pattern:
            lb = max(i+p-1, 0)
            ub = min(i+p+2, H.shape[1])
            if lb > ub:
                continue
            print(lb, ub, ub-lb)
            H[lb:ub, i] = -np.ones((ub-lb))
    np.savetxt(save_path, H, fmt="%d")

def create_all_tones_H_matrix(save_path, bins=84):
    H = np.zeros((bins, bins))
    
    for i in range(H.shape[1]):
        H[i,i]=1
        if i > 1:
            H[i-2, i]=0.1
        if i > 0:
            H[i-1, i]=0.3
        if i < H.shape[1] - 1:
            H[i+1, i]=0.3
        if i < H.shape[1] - 2:
            H[i+2, i]=0.1


    np.savetxt(save_path, H, fmt="%.1f")
def estimate_decay():
    F = np.eye(N_FREQ_BINS)

    for filename in os.listdir("spectrograms/singlenotes"):
        if filename.endswith(".txt"):
            spectrogram = np.loadtxt(os.path.join("spectrograms/singlenotes", filename))[100:-300]
            index = notename_to_index(filename.split(".")[0])
            #filtered_spec = filter_spec(spectrogram, index, pattern)

            y_amplitude_intensity = np.sum(spectrogram, axis=1)
            print(y_amplitude_intensity)
            plot1dtimeseries(y_amplitude_intensity, f"plots/amplitudes/{filename.split(".")[0]}.png")
            #ratios = [y_amplitude_intensity[i+1] / y_amplitude_intensity[i] for i in range(y_amplitude_intensity.shape[0] -1)]

            #decay_factor = np.mean(ratios)
            #F[index, index] = decay_factor
    np.savetxt("pythonlogs/logF.txt", F, fmt="%.6f")


#create_binary_H_matrix(pattern=pattern, neg_pattern=[12], save_path="pythonlogs/logH_binary.txt")
create_H_matrix(pattern=pattern, save_path="pythonlogs/logH_power_simple.txt", single_notes_path="spectrograms/power/singlenotes", extended=False)
#create_all_tones_H_matrix("pythonlogs/H_all_tones.txt")
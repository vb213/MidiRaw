
import numpy as np
from scipy.optimize import least_squares
import os
from viz import plot_spectrogram_comparison_overlay

def calibrate_H_weighted(X, Z, H0, R, lam, free_mask):
    """
    X:        (state_dim, N)
    Z:        (measurement_dim, N)
    H0:       (measurement_dim, state_dim)
    R:        (measurement_dim, measurement_dim)
    lam:      regularization strength
    free_mask: True where H coefficients may change
    """

    indices = np.flatnonzero(free_mask)

    # R = L @ L.T
    L = np.linalg.cholesky(R)

    def build_H(params):
        H = H0.copy()
        H.flat[indices] = params
        return H

    def residuals(params):
        H = build_H(params)

        # Whiten measurement errors using R
        error = H @ X - Z
        whitened = np.linalg.solve(L, error)

        # Keep H close to theoretical model
        penalty = np.sqrt(lam) * (
            H[free_mask] - H0[free_mask]
        )

        return np.concatenate([
            whitened.ravel(),
            penalty
        ])
    print("Starting Least Squares...")
    result = least_squares(
        residuals,
        H0.flat[indices].copy(),
        method="trf",
        loss="linear"
    )

    return build_H(result.x), result


def getXZ_from(path_meas, path_gt):
    measurements = []
    groundtruths = []
    for file in os.listdir(path_meas):
        measurement = np.loadtxt(os.path.join(path_meas, file))
        groundtruth = np.loadtxt(os.path.join(path_gt, file))
        min_length = min(measurement.shape[0], groundtruth.shape[0])
        measurement = measurement[:min_length]
        groundtruth = groundtruth[:min_length]

        measurements.append(measurement.T)
        groundtruths.append(groundtruth.T)
        
        #plot_spectrogram_comparison_overlay(spectrum1=measurement, spectrum2=groundtruth, alpha=0.6, savepath=f"results/groundtruths/{file[:-4]}.png")

    X = np.concatenate(groundtruths, axis=1)
    Z = np.concatenate(measurements, axis=1)
    perm = np.random.permutation(X.shape[1])
    X = X[:, perm]
    Z = Z[:, perm]

    return X, Z

    
#X1, Z1= getXZ_from("spectrograms/power/chords", "groundtruths/chords")
X, Z= getXZ_from("spectrograms/power/singlenotes", "groundtruths/singlenotes")

#X = np.concatenate((X1, X2), axis=1)
#Z = np.concatenate((Z1, Z2), axis=1)

print(X.shape)
print(Z.shape)

H0 = np.loadtxt("pythonlogs/logH_power_simple.txt")
R = np.eye(84)

freemask = (H0 >0)


H_calibrated, _ = calibrate_H_weighted(X, Z, H0, R, lam=0.3, free_mask=freemask)
print(H_calibrated.shape)
np.savetxt("pythonlogs/logH_power_simple_calibrated.txt", H_calibrated)
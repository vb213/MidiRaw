import numpy as np
from utils import index_to_notename, load_data
from viz import plot_spectrogram_comparison, plot_spectrogram_comparison4
import log
import os
THRESH = 0.05
MIN_LAST_SWITCH = 5
last_switch = MIN_LAST_SWITCH + 1
def is_new_note(spectrum_current:np.ndarray, spectrum_prev: np.ndarray):
    global last_switch
    
    if last_switch < MIN_LAST_SWITCH: 
        last_switch += 1
        return False
    delta = spectrum_current - spectrum_prev

    delta_avg = delta.mean()

    if delta_avg > THRESH:
        last_switch = 0
        return True
    else:
        last_switch += 1
        return False
    
def expand_spectrum(spectrum, expandwidth=12):
    spectrum_expanded = np.zeros((spectrum.shape[0], spectrum.shape[1] + expandwidth))
    spectrum_expanded[:, expandwidth:] = spectrum
    return spectrum_expanded


def post_processing(x_est, threshhold=0.1):
    # set all values below 0.1 to 0
    x_est[x_est < threshhold] = 0
    x_new = np.zeros_like(x_est)
    for i in range(len(x_est)):
        prev = x_est[i-1] if i > 0 else 1
        succ = x_est[i+1] if i < len(x_est)-1 else 1
        x_new[i] = prev * succ * x_est[i] 
    return x_est

def I(size):
    return np.eye(size)


# https://de.wikipedia.org/wiki/Kalman-Filter
def correction(H, P, R, x_pred, z, logfile=None):
    log.append_log_line(logfile, "------------------ CORRECTION ----------------")
    log.append_calculation_step_log(logfile, "H = ", H, fmt="%d")
    log.append_calculation_step_log(logfile, "P = ", P, fmt="%d")
    log.append_calculation_step_log(logfile, "R = ", R)
    log.append_calculation_step_log(logfile, "x_pred = ", x_pred)
    log.append_calculation_step_log(logfile, "z = ", z)
    K = P @ H.T @ np.linalg.inv(H @ P @ H.T + R)

    innovation = z - H @ x_pred
    correction = K @ innovation
    x_est = x_pred + correction
    P = (I(x_pred.shape[0]) - K @ H) @ P

    log.append_calculation_step_log(logfile, "K = P @ H.T @ (H @ P @ H.T + R)^{-1} = ", K)
    log.append_calculation_step_log(logfile, "x_est = x_pred + K @ (z - H @ x_pred) = ", x_est)
    log.append_calculation_step_log(logfile, "P = (I - K @ H) @ P = ", P)

    return K, x_est, P, innovation, correction

def prediction(F, x_est, P, Q, logfile=None):
    log.append_log_line(logfile, "------------------ PREDICTION ----------------")
    log.append_calculation_step_log(logfile, "F = ", F, fmt="%d")
    log.append_calculation_step_log(logfile, "P = ", P)
    log.append_calculation_step_log(logfile, "Q = ", Q)
    log.append_calculation_step_log(logfile, "x_est = ", x_est)
    x_pred = F @ x_est
    P_pred = F @ P @ F.T + Q

    log.append_calculation_step_log(logfile, "x_pred = F @ x_est", x_pred)
    log.append_calculation_step_log(logfile, "P_pred = F @ P @ F.T + Q", P_pred)


    return x_pred, P_pred

def init_values(H, spectrum):
    # x_pred, z
    return np.zeros((H.shape[1])), spectrum[0]

def filter(spectrum, H, P, R, F, Q, threshold_pre = 0.0, threshold_post = 0.0, logfile=None):
    log.clear_logfile(logfile)
    innovation_sequence = np.zeros_like(spectrum)
    correction_sequence = np.zeros((spectrum.shape[0], H.shape[1]))
    spectrum[spectrum < threshold_pre] = 0
    # init
    x_pred = np.zeros((H.shape[1]))
    z = spectrum[0]
    K, x_est, P_pred, _, _ = correction(H, P, R, x_pred, z, logfile=logfile)

    x_est_all = np.zeros((spectrum.shape[0], H.shape[1]))

    x_est_all[0] = x_est

    
                

    for k in range(1,len(spectrum)):
        log.append_log_line(logfile, f"################### ITERATION {k} ###################")
        if is_new_note(spectrum_current=spectrum[k], spectrum_prev=spectrum[k-1]):
            # reset filter
            x_pred = np.zeros((H.shape[1]))
            P_pred = P
        else: 
            x_pred, P_pred = prediction(F, x_est, P, Q, logfile=logfile)
        z = spectrum[k]
        K, x_est, P, inn, corr = correction(H, P_pred, R, x_pred, z, logfile=logfile)
        # x_est_all[k] = post_processing(x_est, threshhold = threshhold_post)
        x_est_all[k] = x_est

        innovation_sequence[k] = inn
        correction_sequence[k] = corr


    x_est_all[x_est_all < threshold_post] = 0

    return x_est_all, innovation_sequence, correction_sequence 


if __name__ == "__main__":

    pass
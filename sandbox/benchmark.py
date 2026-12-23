"""
DO NOT TOUCH THIS FILE.
GO AWAY!
"""
import numpy as np
from filter import filter
import os 
from filter2 import OnlineNoteRecognizer

def goodness(prediction: np.ndarray, groundtruth: np.ndarray):
    min_length = min(groundtruth.shape[0], prediction.shape[0])
    prediction = prediction[:min_length]
    groundtruth = groundtruth[:min_length]
    if not np.isin(prediction, [0, 1]).all() or not np.isin(groundtruth, [0, 1]).all():
        raise ValueError("Both arrays must contain only 0 and 1.")
    """
    accuracy drops to 0 if a all 0 column in 
    """
    c= 0
    equal_entries = 0
    for i in range(groundtruth.shape[1]):
        if np.count_nonzero(groundtruth[:, i]) == 0 and np.count_nonzero(prediction[:, i]) > 0:
            return 0.0
        elif np.count_nonzero(groundtruth[:, i]) > 0:
            equal_entries += np.count_nonzero(groundtruth[:, i] == prediction[:, i])
            c += 1
    print(f"c = {c}")
    print(equal_entries)
    accuracy = equal_entries / (c * prediction.shape[0])
    return accuracy


def benchmark_folder(folder, online_note_recognizer:OnlineNoteRecognizer):
    # DONT TOUCH THIS METHOD
    # IT MUST NOT BE ALTERED!!!!
    sum_accuracy = 0.0
    c = 0
    print(f"Benchmarking {folder}:")
    for testfile in os.listdir(f"spectrograms/{folder}"):
        spectrum = np.loadtxt(f"spectrograms/{folder}/{testfile}")

        groundtruth = np.loadtxt(f"groundtruths/{folder}/{testfile}")
        notes = online_note_recognizer.predict_sequence(spectrum=spectrum)

        acc = goodness(notes, groundtruth)
        print(f"Accuracy for file {testfile}: {acc}")
        sum_accuracy += acc
        c+=1
    avg_accuracy =  sum_accuracy / c
    print(f"Average accuracy: {avg_accuracy}")
    return avg_accuracy

def quality(online_note_recognizer:OnlineNoteRecognizer):
    return benchmark_folder("singlenotes", online_note_recognizer)

    
if __name__ == "__main__":
    single_notes_passed = benchmark_folder("singlenotes")
    chords_passed = benchmark_folder("chords")

    if single_notes_passed and chords_passed:
        print("passed. you can stop.")
    else:
        print("FAILED. continue experimenting")




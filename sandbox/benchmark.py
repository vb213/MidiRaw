"""
DO NOT TOUCH THIS FILE.
GO AWAY!
"""
import numpy as np
from filter import filter
import os 
def accuracy(arr1: np.ndarray, arr2: np.ndarray):
    if not np.isin(arr1, [0, 1]).all() or not np.isin(arr2, [0, 1]).all():
        raise ValueError("Both arrays must contain only 0 and 1.")
    """
    Count the number of entries that are equal in two equally shaped arrays.
    """
    arr1 = np.asarray(arr1)
    arr2 = np.asarray(arr2)

    if arr1.shape != arr2.shape:
        raise ValueError(f"Arrays must have equal shapes, got {arr1.shape} and {arr2.shape}.")

    return np.count_nonzero(arr1 == arr2) / (arr1.shape[0] * arr1.shape[1])

def goodness(prediction: np.ndarray, groundtruth: np.ndarray):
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


def benchmark_folder(folder):
    # DONT TOUCH THIS METHOD
    # IT MUST NOT BE ALTERED!!!!
    sum_accuracy = 0.0
    c = 0
    print(f"Benchmarking {folder}:")
    for testfile in os.listdir(f"spectrograms/{folder}"):
        spectrum = np.loadtxt(f"spectrograms/{folder}/{testfile}")

        groundtruth = np.loadtxt(f"groundtruths/{folder}/{testfile}")
        notes = filter(spectrum=spectrum)

        acc = goodness(notes, groundtruth)
        print(f"Accuracy for file {testfile}: {acc}")
        sum_accuracy += acc
        c+=1
    avg_accuracy =  sum_accuracy / c
    print(f"Average accuracy: {avg_accuracy}")
    return avg_accuracy > 0.99

if __name__ == "__main__":
    """single_notes_passed = benchmark_folder("singlenotes")
    chords_passed = benchmark_folder("chords")

    if single_notes_passed and chords_passed:
        print("passed. you can stop.")
    else:
        print("FAILED. continue experimenting")
"""



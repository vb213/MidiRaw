import numpy as np

def make_binary(spectrum, thresh=0.01):
    spectrum_binary = (spectrum > thresh).astype(int)
    return spectrum_binary
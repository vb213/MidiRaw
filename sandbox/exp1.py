import numpy as np, os
from scipy.optimize import nnls
from utils import notename_to_index, index_to_notename

# Build template dictionary from single-note recordings
NB = 84
raw = {}
for f in sorted(os.listdir('spectrograms/singlenotes')):
    name = f.split('.')[0]
    b = notename_to_index(name)
    s = np.loadtxt(f'spectrograms/singlenotes/{f}')
    m = s[15:45].mean(axis=0)
    raw[b] = m / m[b]  # normalize fundamental to 1

# fill missing notes by pitch-shifting nearest available template
H = np.zeros((NB, NB))
for j in range(NB):
    if j in raw:
        H[:, j] = raw[j]
    else:
        # find nearest recorded bin
        k = min(raw.keys(), key=lambda x: abs(x - j))
        t = raw[k]
        shift = j - k
        col = np.zeros(NB)
        if shift >= 0:
            col[shift:] = t[:NB - shift]
        else:
            col[:NB + shift] = t[-shift:]
        H[:, j] = col
    # suppress entries below note (should be 0 anyway)

# Normalize each column max
for j in range(NB):
    H[:, j] /= max(H[:, j].max(), 1e-12)

np.set_printoptions(precision=3, suppress=True, linewidth=250)

for fname in ['C_all.txt', 'F_all.txt', 'G_high_picking.txt', 'dm_all.txt', 'em_all.txt', 'C_high.txt']:
    s = np.loadtxt(f'spectrograms/chords/{fname}')
    g = np.loadtxt(f'groundtruths/chords/{fname}')
    gt_bins = np.where(g.sum(axis=0) > 0)[0]
    act_frames = np.where(g.sum(axis=1) > 0)[0]
    t = int(act_frames[len(act_frames)//2])
    z = s[t]
    a, res = nnls(H, z)
    top = np.argsort(a)[::-1][:8]
    print('====', fname, 'frame', t, 'residual', round(res, 4), 'norm', round(np.linalg.norm(z), 3))
    print(' gt bins:', [(int(b), index_to_notename(int(b))) for b in gt_bins])
    print(' top act:', [(int(k), index_to_notename(int(k)), round(float(a[k]), 4)) for k in top])
    print(' gt act:', [(int(b), round(float(a[b]), 4)) for b in gt_bins])
    np.set_printoptions(precision=3, suppress=True, linewidth=200)
    print(' spectrum nonzero bins:', [(int(k), round(float(z[k]), 3)) for k in np.where(z > 0.02 * z.max())[0]])

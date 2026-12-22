# Task: Develop an Online Real-Time Note Recognition Algorithm

You are an expert in digital signal processing (DSP), audio analysis, time-series processing, and numerical optimization.

Your task is to design, implement, and iteratively improve an algorithm for **real-time polyphonic note recognition from a sequence of Constant-Q Transform (CQT) spectrograms**.

The ultimate goal is to develop an algorithm that can later be integrated into a real-time VST3 audio plugin.

## 1. Problem Description

The input is a time series of spectrogram frames computed from raw audio using the Constant-Q Transform (CQT).

At every time step, the algorithm must identify which musical notes are currently being played.

More precisely:

- The input is a sequence of CQT spectrogram frames.
- Each frame represents the spectral energy at different frequencies.
- The algorithm must determine which frequency bins correspond to currently played musical notes.
- For every input frame, it must produce a binary spectrum of exactly the same shape:
  - `1` = this frequency bin belongs to an identified played note.
  - `0` = this frequency bin does not belong to an identified played note.

The algorithm must work **online**, processing the input chronologically without access to future frames.

## 2. Strict Real-Time Constraints

These constraints are fundamental and must be respected throughout the entire implementation.

1. **No lookahead:** At time step `t`, the algorithm may only use information from frames `0, ..., t`.
2. **No future information:** Do not use centered filters, symmetric smoothing windows, bidirectional filters, or any other operation that implicitly depends on future frames.
3. **Causal processing:** All temporal filtering, smoothing, state estimation, and decision-making must be causal.
4. **Immediate output:** The algorithm must produce a binary spectrum for every input frame without waiting for subsequent frames.
5. **No batch-dependent decisions:** The classification of a frame must not depend on how many future frames are eventually provided.
6. **Streaming compatibility:** The algorithm should be designed with eventual implementation in a real-time VST3 plugin in mind.

The algorithm may maintain internal state and use historical observations to improve its predictions.

### Critical distinction: Offline array processing vs. online algorithm

Although the Python function receives an entire NumPy array containing multiple time frames, **the algorithm must behave exactly as if the frames were arriving one at a time in a live audio stream.**

This distinction is essential:

- The fact that future frames are available in memory does NOT mean they may be used.
- Process the input strictly in chronological order, one frame at a time.
- The output for frame `t` must be determined exclusively by the current frame and the preceding frames.
- Never calculate statistics, thresholds, normalization factors, or other quantities using the complete sequence if doing so would incorporate future information.
- Never use information from later frames to revise, correct, or smooth earlier predictions.
- Processing a sequence in one batch must produce exactly the same results as processing the same frames sequentially in separate calls while preserving the algorithm's internal state.

**Causality must be guaranteed by the algorithm's design, not merely approximated.**

For example, an exponential moving average is suitable, whereas a centered moving average is not.

When designing the algorithm, always ask yourself:

"If this were a real-time VST3 plugin receiving one spectrogram frame at a time, could it produce this exact output without knowing anything about the future?"

If the answer is no, the approach is not acceptable.

## 3. Implementation Requirements

For now, implement everything in Python using NumPy.

The implementation must be located in:

`filter.py`

The required top-level function signature is:

```python
def filter(spectrum_sequence: np.ndarray) -> np.ndarray:
```

Requirements:

- Input: A NumPy array containing the sequence of CQT spectrogram frames.
- Output: A NumPy array containing the binary note-recognition results.
- The output must have exactly the same shape as the input.
- The output must contain only binary values (`0` and `1`).
- The implementation must be deterministic.
- Use NumPy for numerical processing. Avoid unnecessary dependencies.
- The implementation must handle the complete input sequence while respecting causality.

You may introduce helper functions, classes, and internal state structures within `filter.py` as needed.

Pay particular attention to numerical stability, computational efficiency, and memory usage.

## 4. Existing Reference Implementation

My previous attempts achieved moderate results using a Kalman-filter-based approach.

You can find this implementation in:

`kalmanfilter.py`

I recommend examining it to understand the problem and potentially reuse useful ideas.

A filter-based approach is a promising starting point, but **you are not restricted to Kalman filters**.

Explore alternative approaches if they offer better results, including, for example:

- Adaptive thresholding.
- Exponential moving averages.
- Causal low-pass and high-pass filtering.
- Hysteresis-based detection.
- State-space models.
- Bayesian filtering.
- Hidden Markov models with online inference.
- Frequency-dependent noise estimation.
- Temporal persistence and onset detection.
- Adaptive background estimation.
- Combinations of multiple filtering and classification techniques.

These are suggestions, not requirements. Choose the approach that performs best.

## 5. Benchmark and Evaluation

I have provided a benchmark script:

`benchmark.py`

You can execute it at any time using:

```bash
C:\Users\Valentin\miniconda3\envs\audio\python.exe benchmark.py
```

The benchmark evaluates the current implementation and indicates whether the algorithm has reached the required performance.

**The benchmark is the authoritative measure of success.**

Your development process must be iterative:

1. Inspect the existing files and understand the input/output conventions.
2. Examine `kalmanfilter.py` to understand the previous approach.
3. Implement an initial algorithm in `filter.py`.
4. Run `python benchmark.py`.
5. Analyze the results and identify weaknesses.
6. Modify the algorithm to address those weaknesses.
7. Run the benchmark again.
8. Repeat until the benchmark indicates that the algorithm is good enough.

Do not stop after implementing the first reasonable solution. Actively experiment with different approaches and parameter configurations.

## 6. Important: Benchmark Integrity

**Do not modify `benchmark.py` under any circumstances.**

Do not:
- Change the benchmark's evaluation logic.
- Modify its reference data or expected results.
- Introduce special cases that exploit knowledge of the benchmark implementation.
- Hardcode expected outputs.
- Detect benchmark execution and behave differently during evaluation.
- Attempt to circumvent the actual note-recognition problem.

The only legitimate way to improve the benchmark results is to improve the algorithm in `filter.py`.

You may inspect the benchmark code to understand the expected interface and evaluation criteria, but its contents must remain completely untouched.

## 7. Algorithm Design Considerations

Keep the actual musical and signal-processing problem in mind.

A good algorithm should ideally distinguish between:

- Actual played notes and background noise.
- Fundamental frequencies and harmonics.
- Newly triggered notes and sustained notes.
- Notes that have stopped playing and residual spectral energy.
- Weak notes and stronger overlapping notes.
- Transient spectral changes and stable note activity.

Since the input consists of CQT spectrograms, exploit the frequency structure of the representation wherever useful.

Consider whether identifying a note should involve multiple neighboring frequency bins rather than treating every bin independently.

Temporal consistency is particularly important. A note should not randomly switch on and off due to small fluctuations in spectral energy.

At the same time, excessive smoothing can cause delayed note detection and slow note release.

Aim for a good balance between:
- Detection accuracy.
- Temporal stability.
- Onset responsiveness.
- Release responsiveness.
- Computational efficiency.

## 8. Development Strategy

Work autonomously and iteratively.

Do not ask me for permission before trying reasonable algorithmic improvements.

Do not settle for the first approach that passes a basic sanity check.

Use the benchmark frequently to guide development. When a change improves performance, preserve it. When a change makes performance worse, investigate why and revert or modify it.

Prefer principled signal-processing solutions over arbitrary hardcoded heuristics, but do not hesitate to experiment.

Keep the implementation reasonably clean and modular so that it can eventually be translated into C++ for a VST3 plugin.

In particular:

- Avoid relying on Python-specific behavior that would be difficult to reproduce in a real-time C++ implementation.
- Favor algorithms with bounded computational complexity and predictable memory requirements.
- Avoid unnecessary allocations and operations over the entire time dimension.
- Keep the processing logic suitable for incremental, frame-by-frame execution.
- **Verify that the algorithm is genuinely causal, even though the Python interface provides the complete input sequence.**

## 9. Final Deliverable

The primary deliverable is a working `filter.py` that:

- Implements the required `filter(spectrum_sequence)` function.
- Produces binary output with exactly the same shape as its input.
- Uses only current and past information.
- Is suitable as a foundation for a real-time VST3 implementation.
- Achieves the required performance according to `python benchmark.py`.

Once the benchmark indicates success, provide a concise summary of:

1. The final algorithm and its underlying principles.
2. The most important filtering and classification mechanisms.
3. The benchmark result.
4. The main parameters and how they influence detection behavior.
5. Any remaining limitations or potential improvements.
6. Any considerations for translating the algorithm into real-time C++.

**Your priority is not merely to write an algorithm that looks reasonable. Your priority is to develop the best causally valid note-recognition algorithm you can, verified through repeated benchmark testing.**
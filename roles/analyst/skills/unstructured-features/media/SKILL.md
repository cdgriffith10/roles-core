---
name: unstructured-features-media
description: Turn images and audio into readable columns with Pillow ImageStat and quantize, scipy.io.wavfile and scipy.signal.spectrogram, using local code only.
---

Use this when: do brighter thumbnails get more clicks? Can I measure loudness or pace in a clip without a model? Which visual or sound columns can a client read?

- Start with measured columns a person can check: size, aspect ratio, brightness, contrast, color share, duration, loudness, silence share. Add model-made labels (face present, text on screen) afterwards, through the labeling skill.
- Image size and shape: `Image.open(path).size`, then `w / h`. Platforms crop by aspect ratio, so this column often explains reach by itself.
- Brightness and contrast: `ImageStat.Stat(img.convert("L"))`, then `.mean[0]` and `.stddev[0]`. Both run 0 to 255.
- Color: `img.convert("HSV")`, then the mean of the saturation channel. A dominant palette comes from `img.quantize(colors=k).getpalette()[:3 * k]`.
- Audio: `rate, x = wavfile.read(path)`, divide int16 by 32768, duration is `x.size / rate`. For stereo, average the two channels first.
- Loudness over time: root mean square in a moving window, `np.sqrt(np.convolve(x**2, np.ones(w) / w, "valid"))`. Silence share is the fraction of windows under a threshold you set by listening to three clips.
- Pitch and tone: `signal.spectrogram(x, rate, nperseg=1024)` returns frequencies, times and power. The peak frequency per time slice and the power-weighted mean frequency (the centroid) are readable columns.
- Video: take duration, frame count and cut rate from file metadata, and sample frames to image columns. Opening video files needs a decoder library that this skill's scripts did not run.
- Platforms recompress files. Extract from the same version people saw, and record it.
- Many columns against one outcome find patterns by chance. Name the three or four you will test before you see the outcome.

Computed example (script scratchpad/sub/unstructured-features/media.py):
- A 160 by 120 image, left half red (220, 40, 40), right half blue (30, 30, 200), and a 3-second clip at 16,000 Hz, a 440 Hz tone for 1.5 seconds then faint noise.
- Aspect ratio 1.333, brightness 71.5, contrast 22.5, mean saturation 212.0 of 255. The two-color palette returns the two planted colors.
- Duration 3.0 s. Peak frequency in the tone slice 437.5 Hz. Loud share 0.51. Spectral centroid 440 Hz in the tone and 4037 Hz in the noise.

Business uses: test which thumbnail brightness or aspect ratio lifts a client's views; measure silence share and pace in a client's reels; check images uploaded to the posting tool for platform size rules.

Report: each column with its unit and how it was computed, the file version used, the columns fixed before the outcome, and the held-out check.

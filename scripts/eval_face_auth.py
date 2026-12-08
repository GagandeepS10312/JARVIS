"""
Offline FAR / FRR evaluation for the Haar + LBPH face gate (PPT Slide 9).

Method (no camera / no network needed):
  For each enrolled identity G ("genuine"):
    - train LBPH on 70% of G's samples only
    - genuine trials  = remaining 30% of G's samples   -> FRR = rejected / trials
    - impostor trials = all samples of every other id  -> FAR = accepted / trials
  A trial is "accepted" when LBPH distance < threshold (same rule as recoganize.py).

Usage:  .venv/bin/python scripts/eval_face_auth.py [threshold ...]
"""
import os
import re
import sys
import glob
import random

import cv2
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SAMPLES = os.path.join(ROOT, "engine", "auth", "samples")


def load_samples():
    data = {}
    for p in glob.glob(os.path.join(SAMPLES, "face.*.*.jpg")):
        m = re.match(r"face\.(\d+)\.(\d+)\.jpg", os.path.basename(p))
        if not m:
            continue
        img = cv2.imread(p, cv2.IMREAD_GRAYSCALE)
        if img is not None:
            data.setdefault(int(m.group(1)), []).append(img)
    return data


def evaluate(threshold, data, seed=42):
    rng = random.Random(seed)
    fa = fa_n = fr = fr_n = 0
    for gid, imgs in data.items():
        imgs = imgs[:]
        rng.shuffle(imgs)
        cut = int(len(imgs) * 0.7)
        train, test = imgs[:cut], imgs[cut:]
        rec = cv2.face.LBPHFaceRecognizer_create()
        rec.train(train, np.array([gid] * len(train)))
        for img in test:
            _, dist = rec.predict(img)
            fr_n += 1
            fr += dist >= threshold
        for oid, oimgs in data.items():
            if oid == gid:
                continue
            for img in oimgs:
                _, dist = rec.predict(img)
                fa_n += 1
                fa += dist < threshold
    return 100.0 * fa / max(fa_n, 1), 100.0 * fr / max(fr_n, 1), fa_n, fr_n


if __name__ == "__main__":
    data = load_samples()
    if len(data) < 2:
        sys.exit("Need samples for at least 2 identities to measure FAR.")
    print(f"Identities: {sorted(data)}  samples: {[len(v) for v in data.values()]}")
    thresholds = [float(t) for t in sys.argv[1:]] or [40, 50, 60, 70, 80, 100]
    print(f"{'threshold':>9} | {'FAR %':>6} | {'FRR %':>6} | impostor/genuine trials")
    for t in thresholds:
        far, frr, n_imp, n_gen = evaluate(t, data)
        print(f"{t:9.0f} | {far:6.2f} | {frr:6.2f} | {n_imp}/{n_gen}")
    print("\nNote: if both enrolled ids are the same person, FAR here is pessimistic.")

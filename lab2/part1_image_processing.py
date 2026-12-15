import argparse
import csv
import random
from pathlib import Path
from typing import Callable, Dict, List, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
from skimage.color import hsv2rgb, rgb2hsv, rgb2lab
from skimage.exposure import equalize_hist

# OLED pixel power model parameters (Lab 2, Part 1)
GAMMA = 0.7755
W0 = 1.48169521e-6
WR = 2.13636845e-7
WG = 1.77746705e-7
WB = 2.14348309e-7

# Maximum Euclidean distance in CIE L*a*b* space for percentage distortion
MAX_LAB_DIST = np.sqrt(100.0**2 + 255.0**2 + 255.0**2)

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif"}

 # estimate OLED power consumption (done also at the beginning)
def compute_power(image_rgb: np.ndarray) -> float:
    img = image_rgb.astype(np.float64)
    r = img[:, :, 0]
    g = img[:, :, 1]
    b = img[:, :, 2]
    p_pixels = WR * (r ** GAMMA) + WG * (g ** GAMMA) + WB * (b ** GAMMA)
    return float(W0 + np.sum(p_pixels))

#compute the percentafe of distortion between two images pixel by pixel
def compute_distortion(image_orig: np.ndarray, image_new: np.ndarray) -> float:
    lab_orig = rgb2lab(image_orig)
    lab_new = rgb2lab(image_new)
    diff = lab_new - lab_orig
    pixel_dist = np.sqrt(np.sum(diff ** 2, axis=2))
    h, w = image_orig.shape[:2]
    return float(np.sum(pixel_dist) / (w * h * MAX_LAB_DIST) * 100.0)


# Image Transformations

#Subtract a constant value from the Blue channel
def transform_hungry_blue(image_rgb: np.ndarray, delta_b: float) -> np.ndarray:
    out = image_rgb.astype(np.float64).copy()
    out[:, :, 2] = np.clip(out[:, :, 2] - delta_b, 0.0, 255.0)
    return np.round(out).astype(np.uint8)

# Apply histogram equalization to the V (luminance) channel in HSV space.
def transform_hist_eq(image_rgb: np.ndarray) -> np.ndarray:
    hsv = rgb2hsv(image_rgb)
    hsv[:, :, 2] = equalize_hist(hsv[:, :, 2])
    rgb_out = hsv2rgb(hsv)
    return np.round(np.clip(rgb_out, 0.0, 1.0) * 255.0).astype(np.uint8)

#Scale the V channel in HSV space 
def transform_v_scaling(image_rgb: np.ndarray, scale: float) -> np.ndarray:
    hsv = rgb2hsv(image_rgb)
    hsv[:, :, 2] = np.clip(hsv[:, :, 2] * scale, 0.0, 1.0)
    rgb_out = hsv2rgb(hsv)
    return np.round(np.clip(rgb_out, 0.0, 1.0) * 255.0).astype(np.uint8)

#subtract an offset from the V channel in HSV space 
def transform_v_offset(image_rgb: np.ndarray, offset: float) -> np.ndarray:
    hsv = rgb2hsv(image_rgb)
    hsv[:, :, 2] = np.clip(hsv[:, :, 2] - offset, 0.0, 1.0)
    rgb_out = hsv2rgb(hsv)
    return np.round(np.clip(rgb_out, 0.0, 1.0) * 255.0).astype(np.uint8)

# apply gamma correction on the V channel in HSV space
def transform_v_gamma(image_rgb: np.ndarray, gamma_val: float) -> np.ndarray:
    hsv = rgb2hsv(image_rgb)
    hsv[:, :, 2] = np.clip(hsv[:, :, 2] ** gamma_val, 0.0, 1.0)
    rgb_out = hsv2rgb(hsv)
    return np.round(np.clip(rgb_out, 0.0, 1.0) * 255.0).astype(np.uint8)


# Dataset Loading & Evaluation

#Recursively load all color RGB images from ./images
def load_rgb_images(images_dir: Path) -> List[Tuple[str, np.ndarray]]:
    images: List[Tuple[str, np.ndarray]] = []
    for path in sorted(images_dir.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        with Image.open(path) as img:
            arr = np.array(img)
        if arr.ndim != 3 or arr.shape[2] < 3:
            # Skip grayscale images as suggested in Lab 2 slides
            continue
        if arr.shape[2] == 4:
            arr = arr[:, :, :3]
        images.append((str(path.relative_to(images_dir)), arr))
    return images

#return list of (family_name, param_label, transform_fn)
def build_strategies() -> List[Tuple[str, str, Callable[[np.ndarray], np.ndarray]]]:
    strategies: List[Tuple[str, str, Callable[[np.ndarray], np.ndarray]]] = []

    for db in [10, 20, 40, 60, 80, 100]:
        strategies.append((
            "Hungry-Blue",
            f"dB={db}",
            lambda img, d=db: transform_hungry_blue(img, d),
        ))

    strategies.append((
        "Hist-Eq",
        "equalize_hist",
        transform_hist_eq,
    ))

    for k in [0.95, 0.90, 0.85, 0.80, 0.70]:
        strategies.append((
            "V-Scaling",
            f"k={k:.2f}",
            lambda img, s=k: transform_v_scaling(img, s),
        ))

    for off in [0.05, 0.10, 0.15, 0.20]:
        strategies.append((
            "V-Offset",
            f"off={off:.2f}",
            lambda img, o=off: transform_v_offset(img, o),
        ))

    for g in [1.10, 1.25, 1.50, 1.80]:
        strategies.append((
            "V-Gamma",
            f"g={g:.2f}",
            lambda img, gv=g: transform_v_gamma(img, gv),
        ))

    return strategies

#evaluate every strategies and plot graphs
def evaluate_all(images: List[Tuple[str, np.ndarray]], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    examples_dir = out_dir / "examples"
    examples_dir.mkdir(exist_ok=True)

    strategies = build_strategies()
    orig_powers = {name: compute_power(arr) for name, arr in images}

    raw_rows: List[Dict[str, object]] = []
    summary_rows: List[Dict[str, object]] = []

    for family, label, fn in strategies:
        savings = []
        distortions = []
        transformed_pool: List[Tuple[str, np.ndarray]] = []

        for name, arr in images:
            new_arr = fn(arr)
            p_orig = orig_powers[name]
            p_new = compute_power(new_arr)
            saving_pct = (1.0 - p_new / p_orig) * 100.0
            dist_pct = compute_distortion(arr, new_arr)

            savings.append(saving_pct)
            distortions.append(dist_pct)
            transformed_pool.append((name, new_arr))

            raw_rows.append({
                "family": family,
                "param": label,
                "image": name,
                "power_orig_W": p_orig,
                "power_new_W": p_new,
                "power_saving_pct": saving_pct,
                "distortion_pct": dist_pct,
            })

        summary_rows.append({
            "family": family,
            "param": label,
            "avg_saving_pct": float(np.mean(savings)),
            "min_saving_pct": float(np.min(savings)),
            "max_saving_pct": float(np.max(savings)),
            "avg_dist_pct": float(np.mean(distortions)),
            "min_dist_pct": float(np.min(distortions)),
            "max_dist_pct": float(np.max(distortions)),
        })

        # Save a random pool of 3 images per strategy for visual inspection
        safe_name = f"{family}_{label}".replace("=", "_").replace(".", "p")
        for sample_name, sample_arr in random.sample(transformed_pool, min(3, len(transformed_pool))):
            stem = Path(sample_name).stem.replace(" ", "_")
            Image.fromarray(sample_arr).save(examples_dir / f"{safe_name}_{stem}.png")

    # Write CSV files
    with open(out_dir / "part1_raw.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(raw_rows[0].keys()))
        writer.writeheader()
        writer.writerows(raw_rows)

    with open(out_dir / "part1_summary.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
        writer.writeheader()
        writer.writerows(summary_rows)

    #print summary table to console
    print(f"{'Family':<14} {'Param':<14} {'AvgSave%':>9} {'MinSave%':>9} {'MaxSave%':>9} {'AvgDist%':>9} {'MaxDist%':>9}")
    print("-" * 78)
    for r in summary_rows:
        print(
            f"{r['family']:<14} {r['param']:<14} "
            f"{r['avg_saving_pct']:9.3f} {r['min_saving_pct']:9.3f} {r['max_saving_pct']:9.3f} "
            f"{r['avg_dist_pct']:9.3f} {r['max_dist_pct']:9.3f}"
        )

    #plot Pareto Curve
    fig, ax = plt.subplots(figsize=(8, 5))
    families = []
    for r in summary_rows:
        if r["family"] not in families:
            families.append(r["family"])

    for fam in families:
        pts = [r for r in summary_rows if r["family"] == fam]
        pts.sort(key=lambda x: x["avg_dist_pct"])
        xs = [p["avg_dist_pct"] for p in pts]
        ys = [p["avg_saving_pct"] for p in pts]
        ax.plot(xs, ys, "-o", label=fam)
        for p in pts:
            ax.annotate(p["param"], (p["avg_dist_pct"], p["avg_saving_pct"]),
                        textcoords="offset points", xytext=(4, 4), fontsize=7)

    for thr in [0.5, 1.0, 2.0, 3.0]:
        ax.axvline(thr, ls="--", lw=0.8, alpha=0.5, color="gray")

    ax.set_xlabel("Average Distortion [%]")
    ax.set_ylabel("Average Power Saving [%]")
    ax.set_title("Power Saving vs. Image Distortion Tradeoff (Part 1)")
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_dir / "part1_pareto.png", dpi=150)
    plt.close(fig)

# command to run : python3 part1_image_processing.py --images_dir ./images --out_dir ./results_part1
def main() -> None:
    parser = argparse.ArgumentParser(description="Lab 2 Part 1 - Image Processing for OLEDs")
    parser.add_argument("--images_dir", type=Path, required=True, help="Directory with test images")
    parser.add_argument("--out_dir", type=Path, default=Path("results_part1"), help="Output directory")
    args = parser.parse_args()

    images = load_rgb_images(args.images_dir)
    if not images:
        raise SystemExit(f"No RGB images found in {args.images_dir}")

    print(f"Loaded {len(images)} RGB images from {args.images_dir}")
    evaluate_all(images, args.out_dir)
    print(f"Results saved to {args.out_dir}")


if __name__ == "__main__":
    main()

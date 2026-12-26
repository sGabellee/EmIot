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

# Cell current and panel power model parameters (Lab 2, Part 2)
P1 = 4.251e-5
P2 = -3.029e-4
P3 = 3.024e-5
ORIG_VDD = 15.0

MAX_LAB_DIST = np.sqrt(100.0**2 + 255.0**2 + 255.0**2)
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif"}

#Compute OLED cell current matrix I_cell for each pixel
def compute_pixel_current(image_rgb: np.ndarray, vdd: float = ORIG_VDD) -> np.ndarray:
    d_rgb = image_rgb.astype(np.float64)
    return (P1 * vdd * d_rgb) / 255.0 + (P2 * d_rgb) / 255.0 + P3

#compute OLED panel power given cell currents and vdd
def compute_panel_power(i_cell: np.ndarray, vdd: float) -> float:
    i_cell_max = (P1 * vdd * 1.0) + (P2 * 1.0) + P3
    effective_current = np.minimum(i_cell, i_cell_max)
    return float(vdd * np.sum(effective_current))

#simulate the visual effect of DVS on an OLED display and Returns original_image_uint8, displayed_image_w_dvs_uint8

def displayed_image(
    i_cell: np.ndarray,
    vdd: float,
    p1: float = P1,
    p2: float = P2,
    p3: float = P3,
    orig_vdd: float = ORIG_VDD,
) -> Tuple[np.ndarray, np.ndarray]:

    i_cell_max = (p1 * vdd * 1.0) + (p2 * 1.0) + p3
    image_rgb_max = (i_cell_max - p3) / (p1 * orig_vdd + p2) * 255.0
    out = np.round((i_cell - p3) / (p1 * orig_vdd + p2) * 255.0)
    original_image = out.copy()

    out[i_cell > i_cell_max] = image_rgb_max
    return np.clip(original_image, 0, 255).astype(np.uint8), np.clip(out, 0, 255).astype(np.uint8)

#Compute percentage distortion in CIE L*a*b* space
def compute_distortion(image_orig: np.ndarray, image_new: np.ndarray) -> float:
    lab_orig = rgb2lab(image_orig)
    lab_new = rgb2lab(image_new)
    diff = lab_new - lab_orig
    pixel_dist = np.sqrt(np.sum(diff ** 2, axis=2))
    h, w = image_orig.shape[:2]
    return float(np.sum(pixel_dist) / (w * h * MAX_LAB_DIST) * 100.0)


#image Compensation Strategies

# pure DVS without image compensation.
def comp_none(image_rgb: np.ndarray, vdd: float) -> np.ndarray:
    return image_rgb

#Brightness scaling: V' = clip(V + b, 0, 1).
def comp_brightness_scaling(image_rgb: np.ndarray, vdd: float, b: float) -> np.ndarray:
    hsv = rgb2hsv(image_rgb)
    hsv[:, :, 2] = np.clip(hsv[:, :, 2] + b, 0.0, 1.0)
    return np.round(np.clip(hsv2rgb(hsv), 0.0, 1.0) * 255.0).astype(np.uint8)

#Contrast enhancement
def comp_contrast_enhancement(image_rgb: np.ndarray, vdd: float, c: float) -> np.ndarray:
    hsv = rgb2hsv(image_rgb)
    hsv[:, :, 2] = np.clip(hsv[:, :, 2] * c, 0.0, 1.0)
    return np.round(np.clip(hsv2rgb(hsv), 0.0, 1.0) * 255.0).astype(np.uint8)

#Combined Brightness Scaling + Contrast Enhancement
def comp_combined(image_rgb: np.ndarray, vdd: float, b: float, c: float) -> np.ndarray:
    hsv = rgb2hsv(image_rgb)
    hsv[:, :, 2] = np.clip(hsv[:, :, 2] * c + b, 0.0, 1.0)
    return np.round(np.clip(hsv2rgb(hsv), 0.0, 1.0) * 255.0).astype(np.uint8)

#Adaptive contrast compensation as a function of Vdd_orig and Vdd_new:
    #scales V by (1 + 0.5 * (ORIG_VDD - vdd) / ORIG_VDD).
def comp_adaptive_vdd(image_rgb: np.ndarray, vdd: float) -> np.ndarray:
    c = 1.0 + 0.5 * (ORIG_VDD - vdd) / ORIG_VDD
    return comp_contrast_enhancement(image_rgb, vdd, c)


def load_rgb_images(images_dir: Path) -> List[Tuple[str, np.ndarray]]:
    images: List[Tuple[str, np.ndarray]] = []
    for path in sorted(images_dir.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        with Image.open(path) as img:
            arr = np.array(img)
        if arr.ndim != 3 or arr.shape[2] < 3:
            continue
        if arr.shape[2] == 4:
            arr = arr[:, :, :3]
        images.append((str(path.relative_to(images_dir)), arr))
    return images


def evaluate_dvs(images: List[Tuple[str, np.ndarray]], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    examples_dir = out_dir / "examples"
    examples_dir.mkdir(exist_ok=True)

    vdd_values = [14.0, 13.0, 12.0, 11.0, 10.0, 9.0]

    comp_methods: List[Tuple[str, Callable[[np.ndarray, float], np.ndarray]]] = [
        ("No-Comp", comp_none),
        ("BS (b=0.05)", lambda img, v: comp_brightness_scaling(img, v, 0.05)),
        ("BS (b=0.10)", lambda img, v: comp_brightness_scaling(img, v, 0.10)),
        ("CE (c=1.10)", lambda img, v: comp_contrast_enhancement(img, v, 1.10)),
        ("CE (c=1.20)", lambda img, v: comp_contrast_enhancement(img, v, 1.20)),
        ("BS+CE (b=0.05,c=1.10)", lambda img, v: comp_combined(img, v, 0.05, 1.10)),
        ("Adaptive-CE", comp_adaptive_vdd),
    ]

    orig_powers = {
        name: compute_panel_power(compute_pixel_current(arr, ORIG_VDD), ORIG_VDD)
        for name, arr in images
    }

    summary_rows: List[Dict[str, object]] = []

    for comp_name, comp_fn in comp_methods:
        for vdd in vdd_values:
            savings = []
            distortions = []
            sample_indices = set(random.sample(range(len(images)), min(3, len(images))))

            for idx, (name, arr) in enumerate(images):
                comp_img = comp_fn(arr, vdd)
                i_cell_comp = compute_pixel_current(comp_img, ORIG_VDD)
                p_new = compute_panel_power(i_cell_comp, vdd)
                _, disp_img = displayed_image(i_cell_comp, vdd)

                saving_pct = (1.0 - p_new / orig_powers[name]) * 100.0
                dist_pct = compute_distortion(arr, disp_img)
                savings.append(saving_pct)
                distortions.append(dist_pct)

                # Save visual comparison for a random pool of images
                if idx in sample_indices and vdd in (12.0, 10.0):
                    safe_comp = comp_name.replace(" ", "_").replace("(", "").replace(")", "").replace(",", "_")
                    stem = Path(name).stem.replace(" ", "_")
                    Image.fromarray(disp_img).save(examples_dir / f"{safe_comp}_Vdd{int(vdd)}_{stem}.png")

            summary_rows.append({
                "compensation": comp_name,
                "vdd": vdd,
                "avg_saving_pct": float(np.mean(savings)),
                "min_saving_pct": float(np.min(savings)),
                "max_saving_pct": float(np.max(savings)),
                "avg_dist_pct": float(np.mean(distortions)),
                "max_dist_pct": float(np.max(distortions)),
            })

    with open(out_dir / "part2_summary.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
        writer.writeheader()
        writer.writerows(summary_rows)

    print(f"{'Compensation':<22} {'Vdd[V]':>6} {'AvgSave%':>9} {'AvgDist%':>9} {'MaxDist%':>9}")
    print("-" * 60)
    for r in summary_rows:
        print(
            f"{r['compensation']:<22} {r['vdd']:6.1f} "
            f"{r['avg_saving_pct']:9.3f} {r['avg_dist_pct']:9.3f} {r['max_dist_pct']:9.3f}"
        )

    #plot Power Saving vs Distortion for each compensation strategy
    fig, ax = plt.subplots(figsize=(8.5, 5.5))
    for comp_name, _ in comp_methods:
        pts = [r for r in summary_rows if r["compensation"] == comp_name]
        pts.sort(key=lambda x: x["vdd"], reverse=True)
        xs = [p["avg_dist_pct"] for p in pts]
        ys = [p["avg_saving_pct"] for p in pts]
        ax.plot(xs, ys, "-o", label=comp_name)

    for thr in [1.0, 2.0, 3.0]:
        ax.axvline(thr, ls="--", lw=0.8, alpha=0.5, color="gray")

    ax.set_xlabel("Average Distortion [%]")
    ax.set_ylabel("Average Power Saving [%]")
    ax.set_title("DVS + Image Compensation: Power Saving vs. Distortion (Part 2)")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out_dir / "part2_dvs_tradeoff.png", dpi=150)
    plt.close(fig)

# to ru it python3 part2_dvs.py --images_dir ./images --out_dir ./results_part2
def main() -> None:
    parser = argparse.ArgumentParser(description="Lab 2 Part 2 - OLED DVS + Compensation")
    parser.add_argument("--images_dir", type=Path, required=True, help="Directory with test images")
    parser.add_argument("--out_dir", type=Path, default=Path("results_part2"), help="Output directory")
    args = parser.parse_args()

    images = load_rgb_images(args.images_dir)
    if not images:
        raise SystemExit(f"No RGB images found in {args.images_dir}")

    print(f"Loaded {len(images)} RGB images from {args.images_dir}")
    evaluate_dvs(images, args.out_dir)
    print(f"Results saved to {args.out_dir}")


if __name__ == "__main__":
    main()

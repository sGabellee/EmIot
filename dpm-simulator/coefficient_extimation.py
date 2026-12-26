import numpy as np
import sys

def import_workload(filepath):
    data = np.loadtxt(filepath)
    arrivals = data[:, 0]
    durations = data[:, 1]
    return arrivals, durations


def inactive_time(arrivals, durations):
    inactive = arrivals[1:] - (arrivals[:-1] + durations[:-1])
    return np.maximum(inactive, 0.0)

def coefficient_extimation(
    inactive_times: np.ndarray,
    window_size: int = 3,
    fit_intercept: bool = True,
    ) -> tuple[np.ndarray, dict]:

    n = len(inactive_times)
    if n <= window_size:
        raise ValueError(f"Servono almeno {window_size + 1} periodi di inattività.")

    cols = []
    if fit_intercept:
        cols.append(np.ones(n - window_size))

    for lag in range(1, window_size + 1):
        cols.append(inactive_times[window_size - lag : n - lag])

    X = np.column_stack(cols)
    y = inactive_times[window_size:]

    coeffs, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    y_pred = X @ coeffs

    residuals = y - y_pred
    rmse = float(np.sqrt(np.mean(residuals ** 2)))
    mae = float(np.mean(np.abs(residuals)))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    r2 = 1.0 - float(np.sum(residuals ** 2)) / ss_tot if ss_tot > 0 else 0.0

    return coeffs, {"rmse": rmse, "mae": mae, "r2": r2}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python dpm_regression.py <percorso_workload.txt> [window_size]")
        sys.exit(1)

    wl_path = sys.argv[1]
    p = int(sys.argv[2]) if len(sys.argv) >= 3 else 3

    arr, dur = import_workload(wl_path)
    t_in = inactive_time(arr, dur)
    coeffs, metrics = coefficient_extimation(t_in, window_size=p, fit_intercept=True)

    print(f"Periodi di inattività estratti: {len(t_in)}")
    print(f"Min: {t_in.min():.2f} ms | Max: {t_in.max():.2f} ms | Media: {t_in.mean():.2f} ms")
    print("\nCoefficienti stimati:")
    print(f"  K  = {coeffs[0]:.6f}")
    for i, k in enumerate(coeffs[1:], start=1):
        print(f"  K{i} = {k:.6f}")

    print("\nMetriche di fit:")
    print(f"  RMSE = {metrics['rmse']:.2f} ms")
    print(f"  MAE  = {metrics['mae']:.2f} ms")
    print(f"  R^2  = {metrics['r2']:.4f}")

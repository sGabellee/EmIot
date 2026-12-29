import os
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns


def csv_to_df(path):
    df = pd.read_csv(path)
    print(df)
    return df


def plot_heatmaps_affiancate(df, metriche=("e_dpm", "mae", "n_trans"), shared_scale=False):
    os.makedirs("images", exist_ok=True)
    workloads = ["workload_1.txt", "workload_2.txt"]
    metric_info = {
        "e_dpm":   {"fmt": ".5f", "unit": "J",     "label": "Energy e_dpm (J)"},
        "mae":     {"fmt": ".2f", "unit": "ms",    "label": "MAE (ms)"},
        "n_trans": {"fmt": ".0f", "unit": "count", "label": "Number of transitions"},
    }

    for metrica in metriche:
        info = metric_info.get(metrica, {"fmt": ".2f", "unit": "", "label": metrica})
        fig, axes = plt.subplots(1, 2, figsize=(13.5, 4.8))
        fig.suptitle(f"Comparison of {metrica}: workload_1 vs workload_2", fontsize=14, fontweight="bold")

        pivots = [
            df[df["workload"] == wk].pivot_table(
                index="thr_idle", columns="thr_sleep", values=metrica, aggfunc="mean"
            )
            for wk in workloads
        ]
        vmin = min(p.values.min() for p in pivots) if shared_scale else None
        vmax = max(p.values.max() for p in pivots) if shared_scale else None

        for ax, wk, pivot in zip(axes, workloads, pivots):
            pmin, pmax = pivot.values.min(), pivot.values.max()
            span = pmax - pmin
            pct = (span / pmin * 100) if pmin != 0 else 0.0

            hm = sns.heatmap(
                pivot,
                annot=True,
                fmt=info["fmt"],
                cmap="viridis",
                vmin=vmin,
                vmax=vmax,
                cbar_kws={"label": info["label"]},
                ax=ax,
            )
            cbar = hm.collections[0].colorbar
            cbar.formatter.set_useOffset(False)
            cbar.formatter.set_scientific(False)
            cbar.update_ticks()

            unit_str = "" if info["unit"] in ("count", "") else f" {info['unit']}"
            ax.set_title(f"{wk} (range: {span:{info['fmt']}}{unit_str}, {pct:.3g}%)", fontsize=10.5)
            ax.set_xlabel("thr_sleep (ms)")
            ax.set_ylabel("thr_idle (ms)")

        plt.tight_layout()
        plt.savefig(f"images/heatmap_confronto_{metrica}.png", dpi=150, bbox_inches="tight")
        plt.show()


def plot_altre_metriche(df, thr_idle_sel=0.0, thr_sleep_sel=120.0):
    os.makedirs("images", exist_ok=True)
    df_sum = (
        df[(df["thr_idle"] == thr_idle_sel) & (df["thr_sleep"] == thr_sleep_sel)]
        .set_index("workload")
        .sort_index()
        .copy()
    )
    if df_sum.empty:
        raise ValueError(
            f"Nessuna riga trovata per thr_idle={thr_idle_sel}, thr_sleep={thr_sleep_sel}"
        )

    df_sum["t_active"] = df_sum["t_run"] - df_sum["t_wait"]
    filtro_txt = f"thr_idle={thr_idle_sel} ms, thr_sleep={thr_sleep_sel} ms"

    fig, axes = plt.subplots(1, 2, figsize=(12, 5.0))

    df_tempi = df_sum[["t_active", "t_wait", "t_idle", "t_sleep"]].rename(columns={
        "t_active": "Active (RUN)",
        "t_wait":   "Inactive in RUN",
        "t_idle":   "IDLE",
        "t_sleep":  "SLEEP",
    })
    colors_tempi = ["#1f77b4", "#8fd3e6", "#d62728", "#f7a8c4"]
    df_tempi.plot(kind="bar", stacked=True, ax=axes[0], color=colors_tempi, width=0.5)

    totals = df_tempi.sum(axis=1).values
    for i, tot in enumerate(totals):
        axes[0].text(i, tot + 18, f"{tot:.1f} s", ha="center", va="bottom", fontsize=9)

    axes[0].set_title(f"Workload time allocation\n({filtro_txt})")
    axes[0].set_ylabel("Time (s)")
    axes[0].set_xlabel("")
    axes[0].set_ylim(0, totals.max() * 1.13)
    axes[0].tick_params(axis="x", rotation=0)
    axes[0].legend(title="State", loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2)

    # Over-prediction vs Under-prediction
    df_pred = df_sum[["over_pred", "under_pred"]].rename(columns={
        "over_pred":  "Over-prediction",
        "under_pred": "Under-prediction",
    })
    df_pred.plot(kind="bar", ax=axes[1], color=["#4c72b0", "#dd8452"], width=0.5)
    axes[1].set_title(f"Over-prediction vs Under-prediction\n({filtro_txt})")
    axes[1].set_ylabel("Number of predictions")
    axes[1].set_xlabel("")
    axes[1].set_ylim(0, df_pred.values.max() * 1.16)
    axes[1].tick_params(axis="x", rotation=0)
    axes[1].legend(title="Type", loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2)

    for container in axes[1].containers:
        axes[1].bar_label(container, padding=2)

    plt.tight_layout()
    plt.subplots_adjust(bottom=0.22)
    plt.savefig("images/confronto_tempi_e_predizioni.png", dpi=150, bbox_inches="tight")
    plt.show()


if __name__ == "__main__":
    path = "results_history.csv"
    df = csv_to_df(path)
    plot_heatmaps_affiancate(df)          
    plot_altre_metriche(df, thr_idle_sel=0.0, thr_sleep_sel=120.0)
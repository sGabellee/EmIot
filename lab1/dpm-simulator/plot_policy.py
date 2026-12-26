import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

def csv_to_df(path):
    df = pd.read_csv(path) 
    print(df)
    return df

def plot_heatmaps_affiancate(df, metriche=("e_dpm", "mae", "n_trans")):
    workloads = ["workload_1.txt", "workload_2.txt"]
    fmt_map = {"e_dpm": ".5f", "mae": ".1f", "n_trans": ".0f"}

    for metrica in metriche:
        fig, axes = plt.subplots(1, 2, figsize=(13, 4.5))
        fig.suptitle(f"Comparison of {metrica}: workload_1 vs workload_2", fontsize=14, fontweight="bold")

        for ax, wk in zip(axes, workloads):
            df_wk = df[df["workload"] == wk]
            pivot = df_wk.pivot_table(
                index="thr_idle", columns="thr_sleep", values=metrica, aggfunc="mean"
            )
            sns.heatmap(
                pivot,
                annot=True,
                fmt=fmt_map.get(metrica, ".2f"),
                cmap="viridis",
                ax=ax,
            )
            ax.set_title(wk)

        plt.tight_layout()
        plt.savefig(f"lab1/dpm-simulator/images/heatmap_confronto_{metrica}.png", dpi=150)
        plt.show()


def plot_altre_metriche(df):
    df_sum = (
        df.drop_duplicates(subset=["workload"])
        .set_index("workload")
        .sort_index()
    )

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))

    cols_tempi = ["t_run", "t_idle", "t_sleep", "t_wait"]
    df_sum[cols_tempi].plot(kind="bar", stacked=True, ax=axes[0], colormap="tab20")
    axes[0].set_title("Workload time allocation")
    axes[0].set_ylabel("Time")
    axes[0].set_xlabel("")
    axes[0].tick_params(axis="x", rotation=0)
    axes[0].legend(title="State", loc="best")

    cols_pred = ["over_pred", "under_pred"]
    df_sum[cols_pred].plot(kind="bar", ax=axes[1], color=["#4c72b0", "#dd8452"])
    axes[1].set_title("Over-prediction vs Under-prediction")
    axes[1].set_ylabel("Number of prediction")
    axes[1].set_xlabel("")
    axes[1].tick_params(axis="x", rotation=0)
    axes[1].legend(title="Tipo", loc="best")

    for container in axes[1].containers:
        axes[1].bar_label(container, padding=2)

    plt.tight_layout()
    plt.savefig("lab1/dpm-simulator/images/confronto_tempi_e_predizioni.png", dpi=150)
    plt.show()

if __name__ == "__main__":
    path = "lab1/dpm-simulator/results_history.csv"
    df = csv_to_df(path)
    plot_heatmaps_affiancate(df)
    plot_altre_metriche(df)

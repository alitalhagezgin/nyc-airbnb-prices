"""Train and explain the price model.

- Baseline: Ridge regression (one-hot + scaled features).
- Main model: LightGBM on log_price.
- Validation: spatial GroupKFold by neighbourhood, plus a random KFold for comparison.
- Final model on all data -> global SHAP plots and importances.
- Out-of-fold (random KFold) predictions + SHAP values per listing for the web map:
  each listing is explained by a model that never saw its price.
"""

import json
import warnings

import lightgbm as lgb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
from matplotlib.colors import LinearSegmentedColormap
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import GroupKFold, KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from pipeline import config
from pipeline.features import CATEGORICAL, FEATURE_LABELS, FEATURES, NUMERIC, TARGET

N_FOLDS = 5
LGBM_PARAMS = dict(
    n_estimators=1000, learning_rate=0.03, num_leaves=63, min_child_samples=20,
    subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0,
    random_state=config.RANDOM_STATE, verbose=-1,
)

# Chart style (single blue for one series, sequential blue ramp, recessive axes)
BLUE, TEXT, MUTED, GRID = "#257de0", "#191919", "#666666", "#e6e6e6"
SEQ_BLUE = LinearSegmentedColormap.from_list("seq_blue", ["#cce3fd", "#338ced", "#0e3d7e"])
plt.rcParams.update({
    "savefig.dpi": 150, "savefig.bbox": "tight", "font.size": 10,
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": GRID,
    "axes.labelcolor": MUTED, "axes.titlecolor": TEXT, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.grid": True, "grid.color": GRID, "axes.axisbelow": True,
})


def make_ridge():
    pre = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=10), CATEGORICAL),
        ("num", make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler()), NUMERIC),
    ])
    return make_pipeline(pre, Ridge(alpha=1.0))


def make_lgbm():
    return lgb.LGBMRegressor(**LGBM_PARAMS)


def scores(y_log, pred_log):
    return {
        "r2_log": float(r2_score(y_log, pred_log)),
        "mae_usd": float(mean_absolute_error(np.expm1(y_log), np.expm1(pred_log))),
    }


def cross_validate(model_fn, X, y, splitter, groups=None):
    """Return out-of-fold predictions (log scale) for the given splitter."""
    oof = np.zeros(len(y))
    for train_idx, test_idx in splitter.split(X, y, groups):
        model = model_fn().fit(X.iloc[train_idx], y.iloc[train_idx])
        oof[test_idx] = model.predict(X.iloc[test_idx])
    return oof


def oof_shap(X, y, splitter):
    """Out-of-fold predictions + SHAP values (log space) from per-fold LightGBM models."""
    pred = np.zeros(len(y))
    values = np.zeros((len(y), X.shape[1]))
    base = np.zeros(len(y))
    for train_idx, test_idx in splitter.split(X, y):
        model = make_lgbm().fit(X.iloc[train_idx], y.iloc[train_idx])
        expl = shap.TreeExplainer(model)
        values[test_idx] = expl.shap_values(X.iloc[test_idx])
        base[test_idx] = expl.expected_value
        pred[test_idx] = model.predict(X.iloc[test_idx])
    return pred, values, base


# --- Plots -------------------------------------------------------------------

def display_frame(X):
    """Numeric copy of X for SHAP plots; categoricals become NaN (drawn in grey)."""
    Xd = X.copy()
    for c in CATEGORICAL:
        Xd[c] = np.nan
    return Xd.astype(float).rename(columns=FEATURE_LABELS)


def plot_summary(values, X, path):
    expl = shap.Explanation(values=values, data=display_frame(X).to_numpy(),
                            feature_names=[FEATURE_LABELS[c] for c in X.columns])
    plt.figure()
    with warnings.catch_warnings():  # categorical columns are all-NaN on purpose (grey dots)
        warnings.simplefilter("ignore", RuntimeWarning)
        shap.plots.beeswarm(expl, max_display=15, color=SEQ_BLUE, show=False, plot_size=(8, 6.5))
    ax = plt.gca()
    ax.set_title("What moves the predicted price (SHAP)", loc="left", fontweight="bold")
    ax.set_xlabel("SHAP value (impact on log price; +0.1 ≈ +10.5% price)")
    plt.savefig(path)
    plt.close()


def plot_bar(importance, path):
    top = importance.head(15).iloc[::-1]
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.barh(top["label"], top["mean_abs_shap"], color=BLUE, height=0.65)
    ax.set(title="Global feature importance", xlabel="Mean |SHAP value| (log price)")
    ax.grid(axis="y", visible=False)
    fig.savefig(path)
    plt.close(fig)


def plot_dependence(values, X, feature, path, xlim=None):
    i = list(X.columns).index(feature)
    effect = (np.exp(values[:, i]) - 1) * 100
    fig, ax = plt.subplots(figsize=(6.5, 3.6))
    if feature in CATEGORICAL:
        cats = X[feature].astype(str)
        order = pd.Series(effect).groupby(cats.values).median().sort_values().index
        data = [effect[cats.values == c] for c in order]
        ax.boxplot(data, orientation="horizontal", tick_labels=list(order), widths=0.5, showfliers=False,
                   patch_artist=True, boxprops=dict(facecolor="#cce3fd", color=BLUE),
                   medianprops=dict(color=TEXT), whiskerprops=dict(color=BLUE), capprops=dict(color=BLUE))
        ax.set_xlabel("Effect on price (%)")
        ax.grid(axis="y", visible=False)
    else:
        ax.scatter(X[feature], effect, s=4, color=BLUE, alpha=0.25, linewidths=0)
        ax.set(xlabel=FEATURE_LABELS[feature], ylabel="Effect on price (%)")
        if xlim:
            ax.set_xlim(*xlim)
    ax.axhline(0, color=MUTED, linewidth=0.8) if feature not in CATEGORICAL else ax.axvline(0, color=MUTED, linewidth=0.8)
    ax.set_title(f"SHAP dependence: {FEATURE_LABELS[feature]}")
    fig.savefig(path)
    plt.close(fig)


def main():
    df = pd.read_parquet(config.FEATURES)
    X, y = df[FEATURES], df[TARGET]
    groups = df["neighbourhood"].astype(str)
    print(f"Training on {len(df):,} listings, {len(FEATURES)} features")

    spatial = GroupKFold(n_splits=N_FOLDS)
    random = KFold(n_splits=N_FOLDS, shuffle=True, random_state=config.RANDOM_STATE)

    metrics = {}
    for name, fn in [("ridge", make_ridge), ("lightgbm", make_lgbm)]:
        metrics[name] = {
            "spatial_cv": scores(y, cross_validate(fn, X, y, spatial, groups)),
            "random_cv": scores(y, cross_validate(fn, X, y, random)),
        }

    print("\nModel comparison (5-fold CV)")
    print(f"  {'model':<10}{'split':<13}{'R2 (log)':>10}{'MAE ($)':>10}")
    for m, d in metrics.items():
        for split, s in d.items():
            print(f"  {m:<10}{split:<13}{s['r2_log']:>10.3f}{s['mae_usd']:>10.1f}")

    # Per-listing out-of-fold predictions + SHAP (random folds) for the web app
    pred, values_oof, base_oof = oof_shap(X, y, random)
    pd.DataFrame({"id": df["id"], "pred_log_price": pred, "base_value": base_oof}).to_parquet(
        config.PREDICTIONS, index=False)
    shap_df = pd.DataFrame(values_oof, columns=FEATURES)
    shap_df.insert(0, "id", df["id"].values)
    shap_df.to_parquet(config.SHAP_VALUES, index=False)

    # Final model on all data -> global explanation
    final = make_lgbm().fit(X, y)
    final.booster_.save_model(str(config.PROCESSED_DIR / "lgbm_model.txt"))
    values = shap.TreeExplainer(final).shap_values(X)
    importance = (pd.DataFrame({"feature": FEATURES, "mean_abs_shap": np.abs(values).mean(axis=0)})
                  .assign(label=lambda d: d.feature.map(FEATURE_LABELS))
                  .sort_values("mean_abs_shap", ascending=False))

    config.IMG_DIR.mkdir(parents=True, exist_ok=True)
    plot_summary(values, X, config.IMG_DIR / "shap_summary.png")
    plot_bar(importance, config.IMG_DIR / "shap_bar.png")
    plot_dependence(values, X, "accommodates", config.IMG_DIR / "shap_dependence_accommodates.png")
    plot_dependence(values, X, "dist_times_square_km", config.IMG_DIR / "shap_dependence_dist_times_square.png")
    plot_dependence(values, X, "room_type", config.IMG_DIR / "shap_dependence_room_type.png")
    plot_dependence(values, X, "minimum_nights", config.IMG_DIR / "shap_dependence_minimum_nights.png", xlim=(0, 60))

    out = {
        "n_listings": int(len(df)),
        "n_features": len(FEATURES),
        "cv_folds": N_FOLDS,
        "models": metrics,
        "lightgbm_params": LGBM_PARAMS,
        "oof_random_cv": scores(y, pred),
        "feature_importance": importance[["feature", "label", "mean_abs_shap"]].round(4).to_dict("records"),
    }
    config.MODEL_METRICS.write_text(json.dumps(out, indent=2))

    print("\nTop 10 features (mean |SHAP|, final model)")
    for r in importance.head(10).itertuples():
        print(f"  {r.label:<30}{r.mean_abs_shap:.3f}")
    print(f"\nSaved {config.MODEL_METRICS.relative_to(config.ROOT)} and SHAP charts in docs/img/")


if __name__ == "__main__":
    main()

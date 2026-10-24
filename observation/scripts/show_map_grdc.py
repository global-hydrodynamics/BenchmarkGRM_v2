
#!/usr/bin/env python3
"""Plot GRDC observation coverage and mean discharge on four world maps.

Uses Cartopy and Natural Earth only. No CaMa-Flood map data required.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize, LogNorm
from matplotlib.ticker import LogLocator, LogFormatterMathtext
import numpy as np
import pandas as pd
import xarray as xr


# ------------------------------------------------------------
# Safe output publication
# ------------------------------------------------------------

def check_targets(targets, overwrite):
    for target in targets:
        if target.is_symlink() or (
            target.exists() and not target.is_file()
        ):
            raise ValueError(f"Unsafe output target: {target}")
        if target.exists() and not overwrite:
            raise FileExistsError(
                f"Output exists; overwrite disabled: {target}"
            )


def publish_files(pairs, overwrite):
    """Publish PNG and CSV together, with rollback on failure."""
    check_targets([target for _, target in pairs], overwrite)

    backup = Path(tempfile.mkdtemp(
        prefix=".grdc-map-backup-",
        dir=pairs[0][1].parent,
    ))
    originals = {}
    installed = []
    retain_backup = False

    try:
        for index, (_, target) in enumerate(pairs):
            if target.exists():
                saved = backup / str(index)
                shutil.copy2(target, saved)
                originals[target] = saved

        try:
            for source, target in pairs:
                target.parent.mkdir(parents=True, exist_ok=True)
                if overwrite:
                    os.replace(source, target)
                else:
                    os.link(source, target)
                installed.append(target)

        except BaseException:
            try:
                for target in reversed(installed):
                    if target in originals:
                        os.replace(originals[target], target)
                    else:
                        target.unlink()
            except BaseException as exc:
                retain_backup = True
                raise RuntimeError(
                    f"Rollback failed; originals retained at {backup}"
                ) from exc
            raise

    finally:
        if not retain_backup:
            shutil.rmtree(backup)


# ------------------------------------------------------------
# Cartopy geographic background
# ------------------------------------------------------------

def cartopy_modules():
    """Import Cartopy and configure its Natural Earth cache."""
    try:
        import cartopy
        import cartopy.crs as ccrs
        import cartopy.feature as cfeature
    except ImportError as exc:
        raise RuntimeError(
            "Cartopy is required. Install the project requirements."
        ) from exc

    if os.environ.get("CARTOPY_DATA_DIR"):
        cartopy.config["data_dir"] = str(
            Path(os.environ["CARTOPY_DATA_DIR"]).expanduser()
        )

    return ccrs, cfeature


def draw_background(ax, cfeature, show_borders=False):
    """Draw a simple world background without ocean polygons.

    Ocean is represented by the axes background color.
    Natural Earth land and coastline features are drawn directly
    by Cartopy, avoiding custom polygon transformations.
    """
    ax.set_global()
    ax.set_facecolor("white")

    ax.add_feature(
        cfeature.NaturalEarthFeature(
            "physical", "land", "110m",
            facecolor="#e6e6e6",
            edgecolor="none",
        ),
        zorder=0,
    )

    ax.coastlines(
        resolution="110m",
        color="#666666",
        linewidth=0.35,
        zorder=1,
    )

    if show_borders:
        ax.add_feature(
            cfeature.NaturalEarthFeature(
                "cultural",
                "admin_0_boundary_lines_land",
                "110m",
                facecolor="none",
                edgecolor="#aaaaaa",
            ),
            linewidth=0.25,
            zorder=1,
        )

    ax.set_xticks([])
    ax.set_yticks([])
    ax.spines["geo"].set_linewidth(0.4)


# ------------------------------------------------------------
# Observation statistics (unchanged scientific definitions)
# ------------------------------------------------------------

def metrics(nc: Path, csv: Path, start_year: int, end_year: int):
    stations = pd.read_csv(
        csv, dtype={"station_id": "string"}
    )

    required = {"station_id", "latitude", "longitude"}
    if not required.issubset(stations.columns):
        raise ValueError(
            f"Missing columns in stations.csv: "
            f"{required - set(stations.columns)}"
        )

    if stations["station_id"].duplicated().any():
        raise ValueError("Duplicate station IDs in stations.csv")

    with xr.open_dataset(
        nc, decode_times=True, mask_and_scale=True
    ) as ds:
        if ds.attrs.get("data_profile", "daily") != "daily":
            raise ValueError(
                "Only daily (time, station) data are supported"
            )

        if "discharge" not in ds or "station_id" not in ds:
            raise ValueError(
                "discharge.nc must contain discharge and station_id"
            )

        if ds["discharge"].dims != ("time", "station"):
            raise ValueError(
                "Expected discharge(time, station)"
            )

        ids = [str(x) for x in ds.station_id.values]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate station IDs in NetCDF")

        sub = ds.sel(
            time=slice(
                f"{start_year}-01-01",
                f"{end_year}-12-31",
            )
        )

        if sub.sizes["time"] == 0:
            raise ValueError(
                f"No observations in {start_year}-{end_year}"
            )

        values = sub.discharge.load().values.astype(float)
        dates = pd.DatetimeIndex(sub.time.values)

    stations = stations.set_index("station_id").reindex(ids)

    if stations[["latitude", "longitude"]].isna().all(axis=1).any():
        raise ValueError(
            "Some NetCDF station IDs are missing from stations.csv"
        )

    lat = stations["latitude"].astype(float)
    lon = stations["longitude"].astype(float)

    if not np.all(np.isfinite(lat)) or not np.all(np.isfinite(lon)):
        raise ValueError("Station coordinates must be finite")

    valid = np.isfinite(values)
    n_valid = valid.sum(axis=0)

    # Decimal years, using actual Gregorian year lengths.
    date_array = np.asarray(
        dates.to_numpy(dtype="datetime64[ns]")
    )
    years = dates.year.to_numpy()

    years_start = pd.to_datetime(
        years.astype(str) + "-01-01"
    ).to_numpy(dtype="datetime64[ns]")

    next_start = pd.to_datetime(
        (years + 1).astype(str) + "-01-01"
    ).to_numpy(dtype="datetime64[ns]")

    decimal = years + (
        (date_array - years_start) /
        (next_start - years_start)
    ).astype(float)

    first = np.full(len(ids), np.nan)
    last = np.full(len(ids), np.nan)
    has = n_valid > 0

    if np.any(has):
        first[has] = decimal[
            np.argmax(valid[:, has], axis=0)
        ]
        last[has] = decimal[
            len(dates) - 1 -
            np.argmax(valid[::-1, has], axis=0)
        ]

    mean = np.full(len(ids), np.nan)

    if np.any(has):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            mean[has] = np.nanmean(
                np.where(valid[:, has], values[:, has], np.nan),
                axis=0,
            )

    out = stations.reset_index()[
        ["station_id", "latitude", "longitude"]
    ].copy()

    out["n_valid_days"] = n_valid
    out["available_years"] = n_valid / 365.2425
    out["first_valid_year"] = first
    out["last_valid_year"] = last
    out["mean_discharge_m3s"] = mean

    if "river_name" in stations.columns:
        out.insert(
            1, "river_name", stations["river_name"].to_numpy()
        )

    if "station_name" in stations.columns:
        out.insert(
            2, "station_name", stations["station_name"].to_numpy()
        )

    return out


# ------------------------------------------------------------
# Four-panel visualization
# ------------------------------------------------------------

def plot_map(
    stats: pd.DataFrame,
    output: Path,
    start_year: int,
    end_year: int,
    annotate=False,
    *,
    map_projection="platecarree",
    map_central_longitude=0.,
    marker_size=18.,
    marker_edge_width=.25,
    layout_columns=2,
    panel_gap=-.5,
    show_borders=False,
):
    """Render four GRDC diagnostics using Cartopy."""

    if layout_columns not in (1, 2, 4):
        raise ValueError("LAYOUT_COLUMNS must be 1, 2 or 4")

    if map_projection not in ("platecarree", "robinson"):
        raise ValueError(
            "MAP_PROJECTION must be platecarree or robinson"
        )

    if not np.isfinite([
        marker_size, marker_edge_width,
        panel_gap, map_central_longitude,
    ]).all():
        raise ValueError("Map settings must be finite")

    if marker_size <= 0 or marker_edge_width < 0:
        raise ValueError("Invalid marker size or edge width")

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "savefig.facecolor": "white",
    })

    ccrs, cfeature = cartopy_modules()

    if map_projection == "platecarree":
        projection = ccrs.PlateCarree(
            central_longitude=map_central_longitude
        )
    else:
        projection = ccrs.Robinson(
            central_longitude=map_central_longitude
        )

    data_crs = ccrs.PlateCarree()

    rows = int(np.ceil(4 / layout_columns))

    fig = plt.figure(
        figsize=(
            12 if layout_columns > 1 else 9,
            3.8 * rows + .55,
        )
    )

    hspace = max(.16, .34 + panel_gap * .12)

    grid = fig.add_gridspec(
        rows * 2,
        layout_columns,
        height_ratios=[1, .055] * rows,
        hspace=hspace,
        wspace=.08,
    )

    axes = []
    bars = []

    for index in range(4):
        row, col = divmod(index, layout_columns)

        axes.append(
            fig.add_subplot(
                grid[row * 2, col],
                projection=projection,
            )
        )
        bars.append(
            fig.add_subplot(grid[row * 2 + 1, col])
        )

    span = end_year - start_year + 1

    columns = [
        (
            "available_years",
            "Available observations (years)",
            "viridis",
            Normalize(0, span),
            False,
        ),
        (
            "first_valid_year",
            "First valid observation (decimal year)",
            "plasma",
            Normalize(start_year, end_year + 1),
            False,
        ),
        (
            "last_valid_year",
            "Last valid observation (decimal year)",
            "plasma",
            Normalize(start_year, end_year + 1),
            False,
        ),
        (
            "mean_discharge_m3s",
            "Mean discharge (m³/s)",
            "YlGnBu",
            None,
            True,
        ),
    ]

    xs = stats.longitude.to_numpy(dtype=float)
    ys = stats.latitude.to_numpy(dtype=float)

    try:
        for ax, cax, (name, label, cmap, norm, log) in zip(
            axes, bars, columns
        ):
            draw_background(
                ax, cfeature,
                show_borders=show_borders,
            )

            vals = stats[name].to_numpy(dtype=float)
            ok = np.isfinite(vals)

            if log:
                positives = vals[ok & (vals > 0)]

                if len(positives):
                    vmin = max(
                        float(np.min(positives)) * .9,
                        .001,
                    )
                    vmax = max(
                        float(np.max(positives)) * 1.1,
                        float(np.min(positives)) * 1.01,
                    )
                    norm = LogNorm(vmin=vmin, vmax=vmax)
                    plot_ok = ok & (vals > 0)
                else:
                    norm = Normalize(0, 1)
                    plot_ok = np.zeros_like(ok)

                zero = ok & (vals == 0)
                if zero.any():
                    ax.scatter(
                        xs[zero], ys[zero],
                        s=marker_size,
                        marker="o",
                        color="#eeeeee",
                        edgecolors="#222222",
                        linewidths=marker_edge_width,
                        zorder=4,
                        transform=data_crs,
                    )

                negative = ok & (vals < 0)
                if negative.any():
                    ax.scatter(
                        xs[negative], ys[negative],
                        s=marker_size,
                        marker="v",
                        color="#666666",
                        edgecolors="#222222",
                        linewidths=marker_edge_width,
                        zorder=5,
                        transform=data_crs,
                    )
            else:
                plot_ok = ok

            scatter = ax.scatter(
                xs[plot_ok],
                ys[plot_ok],
                c=vals[plot_ok],
                s=marker_size,
                edgecolors="#222222",
                linewidths=marker_edge_width,
                cmap=cmap,
                norm=norm,
                zorder=4,
                transform=data_crs,
            )

            if np.any(~ok):
                ax.scatter(
                    xs[~ok], ys[~ok],
                    marker="x",
                    color="#cc3333",
                    s=marker_size,
                    linewidths=max(marker_edge_width, .6),
                    zorder=5,
                    transform=data_crs,
                )

            if annotate:
                for i in np.flatnonzero(plot_ok):
                    r = stats.iloc[i]
                    point = projection.transform_point(
                        xs[i], ys[i], data_crs
                    )
                    ax.annotate(
                        str(r.get("river_name", r["station_id"])),
                        point,
                        xytext=(3, 3),
                        textcoords="offset points",
                        fontsize=5,
                        zorder=6,
                    )

            ax.text(
                .985, .025,
                f"N = {ok.sum()}",
                transform=ax.transAxes,
                ha="right",
                va="bottom",
                fontsize=8,
                bbox=dict(
                    facecolor="white",
                    alpha=.85,
                    edgecolor="none",
                    pad=1.5,
                ),
                zorder=6,
            )

            ax.set_title(label, fontsize=9, pad=3)

            cb = fig.colorbar(
                scatter,
                cax=cax,
                orientation="horizontal",
            )
            cb.ax.tick_params(labelsize=7, length=2)

            if log and len(positives):
                cb.locator = LogLocator(
                    base=10, numticks=5
                )
                cb.formatter = LogFormatterMathtext(base=10)
                cb.update_ticks()

        fig.canvas.draw()

        for ax, cax in zip(axes, bars):
            panel = ax.get_position()
            bar = cax.get_position()
            width = .68 * panel.width
            cax.set_position([
                panel.x0 + (panel.width - width) / 2,
                bar.y0,
                width,
                bar.height,
            ])

        height = fig.get_figheight()

        fig.suptitle(
            f"GRDC coverage and discharge | "
            f"{start_year}–{end_year} (inclusive) | "
            f"{len(stats)} stations",
            fontsize=11,
            y=1 - .025 / height,
        )

        fig.text(
            .5,
            .025 / height,
            "N = finite diagnostics (including zero); "
            "red × = missing; "
            "mean flow: gray ○ = zero, gray ▼ = negative\n"
            f"{map_projection} projection; "
            "Natural Earth 110m background",
            ha="center",
            va="bottom",
            fontsize=7,
            linespacing=1.25,
        )

        output.parent.mkdir(
            parents=True, exist_ok=True
        )
        fig.savefig(output, dpi=200)

    finally:
        plt.close(fig)


# ------------------------------------------------------------
# Main
# ------------------------------------------------------------

def main():
    p = argparse.ArgumentParser(description=__doc__)

    p.add_argument(
        "--input", type=Path, required=True,
        help="Directory containing discharge.nc and stations.csv",
    )
    p.add_argument(
        "--output", type=Path, required=True,
        help="PNG output path",
    )
    p.add_argument(
        "--start-year", type=int, default=2000
    )
    p.add_argument(
        "--end-year", type=int, default=2010
    )
    p.add_argument(
        "--annotate", action="store_true"
    )
    p.add_argument(
        "--map-projection",
        choices=["platecarree", "robinson"],
        default="platecarree",
    )
    p.add_argument(
        "--map-central-longitude", type=float, default=0.
    )
    p.add_argument(
        "--marker-size", type=float, default=18.
    )
    p.add_argument(
        "--marker-edge-width", type=float, default=.25
    )
    p.add_argument(
        "--layout-columns", type=int, default=2
    )
    p.add_argument(
        "--panel-gap", type=float, default=-.5
    )
    p.add_argument(
        "--show-borders", action="store_true"
    )
    p.add_argument(
        "--overwrite",
        choices=["true", "false"],
        default="true",
    )

    args = p.parse_args()

    if args.start_year > args.end_year:
        p.error("start-year must be <= end-year")

    table = args.output.with_name(
        args.output.stem + "_statistics.csv"
    )
    overwrite = args.overwrite == "true"

    check_targets([args.output, table], overwrite)

    stats = metrics(
        args.input / "discharge.nc",
        args.input / "stations.csv",
        args.start_year,
        args.end_year,
    )

    options = vars(args).copy()

    for key in (
        "input", "output",
        "start_year", "end_year", "overwrite",
    ):
        options.pop(key)

    args.output.parent.mkdir(
        parents=True, exist_ok=True
    )

    try:
        with tempfile.TemporaryDirectory(
            prefix=".grdc-map-",
            dir=args.output.parent,
        ) as directory:
            png = Path(directory) / args.output.name
            csv = Path(directory) / table.name

            plot_map(
                stats,
                output=png,
                start_year=args.start_year,
                end_year=args.end_year,
                **options,
            )

            stats.to_csv(
                csv, index=False, na_rep=""
            )

            publish_files(
                [(png, args.output), (csv, table)],
                overwrite,
            )

    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(
        f"Plotted {len(stats)} stations.\n"
        f"  Figure: {args.output}\n"
        f"  Statistics: {table}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

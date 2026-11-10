"""Week 9 probe figure: first camera frames of three held-out episodes, and each model's sampled chunks in 3D.

Reads the pickles that extract_rrd.py writes from the workstation's probe recordings
(outputs/train/press_100/<model>_probe.rrd, held-out episodes 88-97, 100 DDIM steps).
Usage: python probe_figure.py <pickle dir> <output dir>
"""
import io
import pickle
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

plt.rcParams.update({
    "text.usetex": True,
    "font.family": "serif",
    "font.size": 9,
    "axes.titlesize": 9,
    "axes.labelsize": 8,
    "xtick.labelsize": 7,
    "ytick.labelsize": 7,
})

MODELS = [  # (pickle, title, colour): reference palette slots 1-3
    ("default_diffusion", "LeRobot diffusion (UNet)", "#2a78d6"),
    ("custom_unet", "Custom UNet", "#1baf7a"),
    ("custom_transformer", "Cross-attention transformer", "#eb6834"),
]
EPISODES = [89, 94, 97]
SHOWN = 94
"""The episode whose camera frames are shown."""
MOMENTS = [(0, "far"), (52, "close"), (72, "pressing")]
"""Frames of SHOWN, at 10 Hz: the start, 39 mm from the press, and the press (the lowest flange point)."""
INK, MUTED = "#0b0b0b", "#52514e"
# SHOWN's region, 160 mm a side, in mm; the transformer's chunks reach past it, to the dataset's action range.
BOX = np.array([[-180.0, -20.0], [720.0, 880.0], [410.0, 570.0]])
CHUNK_EVERY = 2
"""Draw every second chunk: one per 1.6 s, as the probe samples one per 8 frames at 10 Hz."""


def clipped(points: np.ndarray) -> np.ndarray:
    """The polyline with every segment that leaves BOX broken off, for plotting only."""
    inside = np.all((points >= BOX[:, 0]) & (points <= BOX[:, 1]), axis=1)
    return np.where(inside[:, None], points, np.nan)


def episodes(data: dict) -> dict[int, dict]:
    """
    Per episode, up to the press (the lowest flange point): the flange path (n, 3) and the chunks sampled on the way,
    each cut at the press frame, in mm; and every camera frame, JPEG-encoded.
    """
    starts = [(tick, int(text.split()[1].rstrip(":"))) for tick, _, text in data["events"]]
    bounds = [tick for tick, _ in starts] + [10**12]
    out = {}
    for (start, index), end in zip(starts, bounds[1:]):
        inside = lambda key: [(tick, value) for tick, _, value in data[key] if start <= tick < end]  # noqa: E731
        tcp = inside("tcp")
        path = 1000 * np.array([value[0] for _, value in tcp])
        press = int(np.argmin(path[:, 2]))
        tcp_ticks = np.array([tick for tick, _ in tcp])
        chunks = []
        for tick, value in inside("chunks"):
            frame = int(np.searchsorted(tcp_ticks, tick, side="right")) - 1
            if frame < press:
                chunks.append(1000 * np.array(value[0])[: press - frame + 1])
        out[index] = {"path": path[: press + 1], "chunks": chunks, "pov": [v for _, v in inside("pov")], "wrist": [v for _, v in inside("wrist")]}
    return out


def cameras(plays: dict, out: Path) -> None:
    """SHOWN's frames at MOMENTS: pov in the top row, wrist in the bottom row."""
    fig, axes = plt.subplots(2, 3, figsize=(5.2, 2.5), gridspec_kw={"wspace": 0.03, "hspace": 0.04})
    for row, camera in enumerate(("pov", "wrist")):
        for column, (frame, moment) in enumerate(MOMENTS):
            ax = axes[row, column]
            ax.imshow(Image.open(io.BytesIO(plays["custom_unet"][SHOWN][camera][frame])))
            ax.set_xticks([]), ax.set_yticks([])
            for spine in ax.spines.values():
                spine.set_color(MUTED)
            if row == 0:
                ax.set_title(f"{column + 1}. {moment}, {frame / 10:.1f} s", color=INK, pad=3, fontsize=9)
            if column == 0:
                ax.set_ylabel(camera, color=INK)
    fig.savefig(out / "probe_cameras.pdf", bbox_inches="tight", pad_inches=0.02)
    fig.savefig(out / "probe_cameras.png", bbox_inches="tight", pad_inches=0.02, dpi=150)


def trajectories(plays: dict, out: Path) -> None:
    """Each model's sampled chunks over SHOWN's demonstrated flange path up to the press, in the base frame."""
    fig = plt.figure(figsize=(7.8, 3.1))
    for column, (name, title, colour) in enumerate(MODELS):
        ax = fig.add_subplot(1, 3, column + 1, projection="3d", computed_zorder=False)
        play = plays[name][SHOWN]
        path = play["path"][: MOMENTS[-1][0] + 1]
        ax.plot(*path.T, color=INK, lw=0.8, zorder=1)
        for chunk in play["chunks"][::CHUNK_EVERY]:
            chunk = clipped(chunk)
            ax.plot(*chunk.T, color=colour, lw=1.1, zorder=2)
            ax.scatter(*chunk[0], s=4, color=colour, zorder=3)
        for number, (frame, _) in enumerate(MOMENTS, start=1):
            ax.scatter(*path[frame], marker="v", s=30, color=INK, zorder=4)
            side = 1 if number == 1 else -1
            ax.text(path[frame][0] + 9 * side, path[frame][1], path[frame][2] - 4, str(number), color=INK, fontsize=8, ha="left" if side > 0 else "right", va="top", zorder=5)
        ax.set_xlim(*BOX[0]), ax.set_ylim(*BOX[1]), ax.set_zlim(*BOX[2])
        ax.set_box_aspect(np.ptp(BOX, axis=1))
        ax.view_init(elev=18, azim=-72)
        ax.set_title(title, color=INK, pad=0, y=1.0)
        ax.set_xlabel("$x$ (mm)", labelpad=-6), ax.set_ylabel("$y$ (mm)", labelpad=-6), ax.set_zlabel("$z$ (mm)", labelpad=-8)
        ax.tick_params(pad=-3)
        ax.set_xticks([-150, -100, -50]), ax.set_yticks([750, 800, 850]), ax.set_zticks([450, 500, 550])
        for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
            axis.pane.set_facecolor("white")
            axis.pane.set_edgecolor("#d6d5d0")
            axis._axinfo["grid"].update(color="#e6e5e0", linewidth=0.5)
    fig.subplots_adjust(left=0.0, right=0.96, wspace=0.22)
    fig.savefig(out / "probe_3d.pdf", bbox_inches="tight", pad_inches=0.02)
    fig.savefig(out / "probe_3d.png", bbox_inches="tight", pad_inches=0.02, dpi=150)


def main(root: Path, out: Path) -> None:
    plays = {name: episodes(pickle.load(open(root / f"{name}.pkl", "rb"))) for name, _, _ in MODELS}
    cameras(plays, out)
    trajectories(plays, out)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))

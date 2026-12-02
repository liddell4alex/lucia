import numpy as np
import matplotlib.pyplot as plt

from matplotlib.animation import FuncAnimation
from matplotlib.widgets import Button, Slider
from pathlib import Path


# ============================================================
# LOAD SIMULATIONS
# ============================================================

directory = Path(__file__).parent / "simulations"


def load_simulation(filename):
    metadata = {}
    simulations = []

    with open(filename, "r") as file:
        lines = file.readlines()

    reading_data = False
    current_matrix = []

    for line in lines:
        line = line.strip()

        if line == "[DATA]":
            reading_data = True
            continue

        if not reading_data:
            if "," in line and line != "[METADATA]":
                key, value = line.split(",", 1)
                metadata[key] = float(value)
            continue

        if line.startswith("iteration"):
            if current_matrix:
                simulations.append(np.array(current_matrix))
                current_matrix = []
            continue

        if line:
            row = [float(value) for value in line.split(",")]
            current_matrix.append(row)

    if current_matrix:
        simulations.append(np.array(current_matrix))

    return metadata, simulations


# ============================================================
# LOAD MATERIALS
# ============================================================

materials = []

for filename in directory.glob("*.csv"):

    metadata, simulations = load_simulation(filename)

    source_row = int(metadata["sourceRow"])
    source_col = int(metadata["sourceCol"])

    averages = []

    for matrix in simulations:

        total = np.sum(matrix) - matrix[source_row, source_col]
        average = total / (matrix.size - 1)

        averages.append(average)

    temperatures = [metadata["T0"]] + averages

    materials.append({
        "name": filename.stem,
        "metadata": metadata,
        "simulations": simulations,
        "averages": averages,
        "temperatures": temperatures,
        "dt": metadata["dt"],
        "alpha": metadata["alpha"]
    })


if not materials:
    raise RuntimeError("No simulation files found.")


# ============================================================
# GLOBAL CONFIGURATION
# ============================================================

total_frames = max(
    len(material["temperatures"]) for material in materials
) - 1

current_frame = 0
playing = False

min_dt = min(material["dt"] for material in materials)
interval = min_dt * 1000


# ============================================================
# FIGURE
# ============================================================

fig, (ax_line, ax_bar) = plt.subplots(
    1, 2,
    figsize=(14, 7),
    gridspec_kw={"width_ratios": [1.5, 1]}
)

fig.suptitle(
    "Average Temperature Comparison",
    fontsize=16,
    fontweight="bold"
)

plt.subplots_adjust(
    left=0.08,
    right=0.96,
    bottom=0.27,
    top=0.87,
    wspace=0.30
)


# ============================================================
# LINE GRAPH
# ============================================================

ax_line.set_title("Average Temperature Over Time")
ax_line.set_xlabel("Time (s)")
ax_line.set_ylabel("Temperature (°C)")
ax_line.grid(True, alpha=0.3)

lines = []
derivative_labels = []

for material in materials:

    temperatures = material["temperatures"]
    times = np.arange(len(temperatures)) * material["dt"]

    line, = ax_line.plot(
        [],
        [],
        marker="o",
        linewidth=2,
        label=f'{material["name"]} (α={material["alpha"]:.3e})'
    )

    lines.append(line)

    derivative_label = ax_line.annotate(
        "",
        xy=(0, temperatures[0]),
        xytext=(8, 8),
        textcoords="offset points",
        color=line.get_color(),
        fontweight="bold"
    )

    derivative_labels.append(derivative_label)


ax_line.legend()


# ============================================================
# BAR GRAPH
# ============================================================

ax_bar.set_title("Current Average Temperature")
ax_bar.set_ylabel("Temperature (°C)")
ax_bar.grid(axis="y", alpha=0.3)

names = [material["name"] for material in materials]

initial_temperatures = [
    material["temperatures"][0] for material in materials
]

bar_container = ax_bar.bar(
    names,
    initial_temperatures
)

bar_patches = list(bar_container)


# ============================================================
# BAR LABELS
# ============================================================

bar_labels = []

for bar in bar_patches:

    label = ax_bar.text(
        bar.get_x() + bar.get_width() / 2,
        bar.get_height(),
        "",
        ha="center",
        va="top",
        color="white",
        fontweight="bold"
    )

    bar_labels.append(label)


# ============================================================
# AXIS LIMITS
# ============================================================

all_temperatures = [
    temperature
    for material in materials
    for temperature in material["temperatures"]
]

global_min = min(all_temperatures)
global_max = max(all_temperatures)

margin = max(abs(global_max - global_min) * 0.15, 1)

ax_line.set_ylim(
    global_min - margin,
    global_max + margin
)

ax_bar.set_ylim(
    global_min - margin,
    global_max + margin
)

max_time = max(
    (len(material["temperatures"]) - 1) * material["dt"]
    for material in materials
)

ax_line.set_xlim(
    0,
    max_time if max_time > 0 else 1
)


# ============================================================
# UPDATE FUNCTION
# ============================================================

def update(frame):

    global current_frame

    current_frame = frame

    for index, material in enumerate(materials):

        temperatures = material["temperatures"]
        dt = material["dt"]

        material_frame = min(
            frame,
            len(temperatures) - 1
        )

        times = np.arange(len(temperatures)) * dt

        # Update line
        lines[index].set_data(
            times[:material_frame + 1],
            temperatures[:material_frame + 1]
        )

        # Current temperature
        current_temperature = temperatures[material_frame]

        # Update bar
        bar_patches[index].set_height(current_temperature)

        # Update bar label
        bar = bar_patches[index]

        if current_temperature >= 0:
            label_y = current_temperature
            vertical_alignment = "top"
        else:
            label_y = current_temperature
            vertical_alignment = "bottom"

        bar_labels[index].set_position((
            bar.get_x() + bar.get_width() / 2,
            label_y
        ))

        bar_labels[index].set_verticalalignment(
            vertical_alignment
        )

        bar_labels[index].set_text(
            f"{current_temperature:.2f} °C"
        )

        # Calculate derivative
        if material_frame == 0 or dt == 0:

            derivative_text = "dT/dt = --"

        else:

            previous_temperature = temperatures[material_frame - 1]

            derivative = (
                current_temperature - previous_temperature
            ) / dt

            derivative_text = f"{derivative:+.2f} °C/s"

        # Update derivative annotation
        tip_time = times[material_frame]

        derivative_labels[index].xy = (
            tip_time,
            current_temperature
        )

        derivative_labels[index].set_text(
            derivative_text
        )

    # Update slider
    slider.eventson = False
    slider.set_val(frame)
    slider.eventson = True

    return (
        lines
        + bar_patches
        + derivative_labels
        + bar_labels
    )


# ============================================================
# PLAY / PAUSE
# ============================================================

def animate(frame=None):

    global current_frame, playing

    if not playing:
        return (
            lines
            + bar_patches
            + derivative_labels
            + bar_labels
        )

    if current_frame >= total_frames:

        playing = False
        play_button.label.set_text("Play")

        ani.event_source.stop()

        fig.canvas.draw_idle()

        return (
            lines
            + bar_patches
            + derivative_labels
            + bar_labels
        )

    update(current_frame + 1)

    if current_frame >= total_frames:

        playing = False
        play_button.label.set_text("Play")

        ani.event_source.stop()

    return (
        lines
        + bar_patches
        + derivative_labels
        + bar_labels
    )


def toggle_animation(event):

    global playing

    if playing:

        playing = False

        ani.event_source.stop()

        play_button.label.set_text("Play")

    else:

        if current_frame >= total_frames:
            update(0)

        playing = True

        play_button.label.set_text("Pause")

        ani.event_source.start()

    fig.canvas.draw_idle()


# ============================================================
# RESET
# ============================================================

def reset_animation(event):

    global playing

    playing = False

    ani.event_source.stop()

    play_button.label.set_text("Play")

    update(0)

    fig.canvas.draw_idle()


# ============================================================
# SLIDER
# ============================================================

def slider_update(value):

    if not playing:

        update(int(value))

        fig.canvas.draw_idle()


# ============================================================
# WIDGETS
# ============================================================

# Play / Pause button
ax_button = fig.add_axes([0.35, 0.12, 0.14, 0.05])

play_button = Button(
    ax_button,
    "Play"
)

play_button.on_clicked(toggle_animation)


# Reset button
ax_reset = fig.add_axes([0.53, 0.12, 0.14, 0.05])

reset_button = Button(
    ax_reset,
    "Reset"
)

reset_button.on_clicked(reset_animation)


# Slider
ax_slider = fig.add_axes([0.15, 0.055, 0.70, 0.025])

slider = Slider(
    ax_slider,
    "Iteration",
    0,
    total_frames,
    valinit=0,
    valstep=1
)

slider.on_changed(slider_update)


# ============================================================
# ANIMATION
# ============================================================

ani = FuncAnimation(
    fig,
    animate,
    interval=interval,
    repeat=False,
    blit=False,
    cache_frame_data=False
)

ani.event_source.stop()

update(0)

fig.canvas.draw()

plt.show()

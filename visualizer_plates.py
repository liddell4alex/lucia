
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from matplotlib.widgets import Button, Slider
from matplotlib.transforms import ScaledTranslation
from pathlib import Path
import math


# --------------------------------------------------
# CARGA DE SIMULACIONES
# --------------------------------------------------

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


# --------------------------------------------------
# CARGAR MATERIALES
# --------------------------------------------------

directory = Path(__file__).parent / "simulations"
files = sorted(directory.glob("*.csv"))

if not files:
    raise FileNotFoundError(
        "No se encontraron archivos CSV en simulations/"
    )

materials = []

for filename in files:
    metadata, simulations = load_simulation(filename)

    source_row = int(metadata["sourceRow"])
    source_col = int(metadata["sourceCol"])

    averages = []

    for matrix in simulations:
        total = np.sum(matrix) - matrix[source_row, source_col]
        average = total / (matrix.size - 1)
        averages.append(average)

    materials.append({
        "name": filename.stem,
        "metadata": metadata,
        "simulations": simulations,
        "averages": averages
    })


# --------------------------------------------------
# CONFIGURACIÓN GENERAL
# --------------------------------------------------

num_materials = len(materials)

columns = math.ceil(math.sqrt(num_materials))
rows = math.ceil(num_materials / columns)

total_frames = max(
    len(material["simulations"])
    for material in materials
)

global_min = min(
    np.min(matrix)
    for material in materials
    for matrix in material["simulations"]
)

global_max = max(
    np.max(matrix)
    for material in materials
    for matrix in material["simulations"]
)

interval = materials[0]["metadata"]["dt"] * 1000

fig, axes = plt.subplots(
    rows,
    columns,
    figsize=(8 * columns, 7 * rows + 2),
    squeeze=False
)

axes = axes.flatten()

plt.subplots_adjust(
    left=0.11,
    right=0.87,
    bottom=0.30,
    top=0.88,
    hspace=1.0,
    wspace=0.25
)


# --------------------------------------------------
# CREAR PLACAS
# --------------------------------------------------

heatmaps = []
info_labels = []

for index, material in enumerate(materials):

    metadata = material["metadata"]
    simulations = material["simulations"]

    ax = axes[index]

    rows_matrix = int(metadata["rows"])
    cols_matrix = int(metadata["cols"])

    dx = metadata["dx"]
    dy = metadata["dy"]

    width = cols_matrix * dx
    height = rows_matrix * dy

    heatmap = ax.imshow(
        simulations[0],
        cmap="turbo",
        interpolation="bicubic",
        origin="upper",
        extent=[0, width, height, 0],
        aspect="equal",
        vmin=global_min,
        vmax=global_max
    )

    # Título
    ax.set_title(
        material["name"],
        pad=25
    )

    # Eje X arriba
    ax.xaxis.set_label_position("top")
    ax.xaxis.tick_top()

    ax.set_xlabel(
        "Distancia X (m)",
        labelpad=5
    )

    ax.tick_params(
        axis="x",
        top=True,
        labeltop=True,
        bottom=False,
        labelbottom=False,
        pad=3
    )

    # Eje Y a la izquierda
    ax.yaxis.set_label_position("left")
    ax.yaxis.tick_left()

    ax.set_ylabel(
        "Distancia Y (m)",
        labelpad=8
    )

    # Información debajo de la placa
    info = ax.text(
        0.5,
        0,
        "",
        transform=ax.transAxes + ScaledTranslation(
            0,
            -18 / 72,
            fig.dpi_scale_trans
        ),
        ha="center",
        va="top",
        fontsize=8,
        linespacing=1.5,
        clip_on=False
    )

    heatmaps.append(heatmap)
    info_labels.append(info)


# Ocultar subplots vacíos
for index in range(num_materials, len(axes)):
    axes[index].set_visible(False)


# --------------------------------------------------
# BARRA DE COLOR
# --------------------------------------------------

cax = fig.add_axes([0.91, 0.32, 0.018, 0.54])

colorbar = fig.colorbar(
    heatmaps[0],
    cax=cax
)

colorbar.set_label("Temperatura (°C)")


# --------------------------------------------------
# ACTUALIZAR VISUALIZACIÓN
# --------------------------------------------------

current_frame = 0
playing = False


def update(frame):

    global current_frame

    current_frame = max(
        0,
        min(frame, total_frames - 1)
    )

    for index, material in enumerate(materials):

        simulations = material["simulations"]
        metadata = material["metadata"]

        material_frame = min(
            current_frame,
            len(simulations) - 1
        )

        matrix = simulations[material_frame]

        heatmaps[index].set_data(matrix)

        elapsed_time = (
            material_frame * metadata["dt"]
        )

        average = material["averages"][material_frame]

        alpha = metadata["alpha"]

        rows_matrix = int(metadata["rows"])
        cols_matrix = int(metadata["cols"])

        width = cols_matrix * metadata["dx"]
        height = rows_matrix * metadata["dy"]

        info_labels[index].set_text(
            f"Alpha: {alpha:.3e} m²/s\n"
            f"Dimensiones: {width:.2f} x {height:.2f} m\n"
            f"Tiempo: {elapsed_time:.2f} s | "
            f"Promedio: {average:.2f} °C"
        )

    slider.eventson = False
    slider.set_val(current_frame)
    slider.eventson = True

    fig.canvas.draw_idle()

    return heatmaps + info_labels


# --------------------------------------------------
# ANIMACIÓN
# --------------------------------------------------

def animate(frame=None):

    global current_frame

    if playing:

        if current_frame < total_frames - 1:
            update(current_frame + 1)
        else:
            pause_animation()

    return heatmaps + info_labels


ani = FuncAnimation(
    fig,
    animate,
    interval=interval,
    repeat=False,
    blit=False,
    cache_frame_data=False
)

ani.event_source.stop()


# --------------------------------------------------
# CONTROLES
# --------------------------------------------------

def pause_animation():

    global playing

    playing = False
    ani.event_source.stop()
    play_button.label.set_text("Play")


def toggle_animation(event):

    global playing

    playing = not playing

    if playing:
        play_button.label.set_text("Pause")
        ani.event_source.start()
    else:
        pause_animation()

    fig.canvas.draw_idle()


def reset_animation(event):

    pause_animation()
    update(0)


def update_slider(value):

    pause_animation()
    update(int(value))


# Slider
slider_ax = fig.add_axes([0.20, 0.04, 0.60, 0.035])

slider = Slider(
    slider_ax,
    "Iteración",
    0,
    total_frames - 1,
    valinit=0,
    valstep=1
)

slider.on_changed(update_slider)


# Play/Pause
play_ax = fig.add_axes([0.15, 0.10, 0.14, 0.05])

play_button = Button(
    play_ax,
    "Play"
)

play_button.on_clicked(toggle_animation)


# Reset
reset_ax = fig.add_axes([0.75, 0.10, 0.14, 0.05])

reset_button = Button(
    reset_ax,
    "Reset"
)

reset_button.on_clicked(reset_animation)


# --------------------------------------------------
# INICIALIZAR Y MOSTRAR
# --------------------------------------------------

update(0)
plt.show()
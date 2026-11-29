"""Local Streamlit interface for separating and editing bird sounds."""

import hashlib
import io
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from audio_io import SUPPORTED_AUDIO_EXTENSIONS, audio_to_wav_bytes, load_audio
from audio_processing import selection_time_bounds
from bird_mixit import download_model, model_is_ready
from folder_batch import (
    LICENCES_FILENAME,
    list_audio_files,
    parse_recording_name,
    process_folder,
    report_rows,
)
from folder_status import (
    OUTPUT_FOLDER_NAME,
    done_sources,
    file_sha256,
    mark_done,
    output_folder_for,
    unmark_done,
    write_allowed,
)
from loudness import DEFAULT_CEILING_DBTP, DEFAULT_TARGET_LUFS, normalize_loudness


APP_DIR = Path(__file__).resolve().parent
TEST_AUDIO = APP_DIR / "XC1047941 - nötskrika - Garrulus glandarius.wav"
OUTPUT_DIR = APP_DIR / "output" / "bird_mixit"
SEPARATION_MODEL_DIR = APP_DIR / ".models" / "bird_mixit" / "output_sources4"
SEPARATION_PYTHON = APP_DIR / ".venv-separation" / "Scripts" / "python.exe"
MAX_WAVEFORM_POINTS = 100_000



@st.cache_data(show_spinner=False)
def cached_sha256(path: str, modified_ns: int, size: int) -> str:
    """Hash a source file; the timestamp and size make edits invalidate the cache."""
    return file_sha256(path)


st.set_page_config(page_title="Kvitter | Ljudseparering", page_icon="♫", layout="wide")
st.title("Kvitter")
st.caption("Separera, välj och redigera fågelljud")

target_lufs = float(
    st.sidebar.number_input(
        "Målnivå för ljudstyrka (LUFS)",
        min_value=-30.0,
        max_value=-10.0,
        value=DEFAULT_TARGET_LUFS,
        step=1.0,
        help=(
            "Alla ljud normaliseras till samma upplevda ljudstyrka. "
            f"Toppar begränsas till högst {DEFAULT_CEILING_DBTP:.0f} dBTP."
        ),
    )
)
source_folder: Path | None = None
source_mode = st.sidebar.radio(
    "Ljudkälla",
    ("Testljud", "Ladda upp ljudfil", "Välj från mapp"),
)
if source_mode == "Välj från mapp":
    folder_text = st.sidebar.text_input(
        "Mapp med ljudfiler",
        help="Klistra in sökvägen, till exempel C:\\Users\\namn\\Downloads\\fåglar\\src.",
    ).strip().strip('"')
    if not folder_text:
        st.info("Ange en mapp med ljudfiler i sidopanelen för att börja.")
        st.stop()
    source_folder = Path(folder_text).expanduser()
    try:
        folder_files = list_audio_files(source_folder)
    except ValueError as error:
        st.error(str(error))
        st.stop()
    if not folder_files:
        st.warning(f"Inga ljudfiler hittades i {source_folder}.")
        st.stop()

    output_folder = output_folder_for(source_folder)
    source_hashes = {
        path.name: cached_sha256(str(path), path.stat().st_mtime_ns, path.stat().st_size)
        for path in folder_files
    }
    done_names = done_sources(source_folder, folder_files, source_hashes)

    st.sidebar.markdown(f"📁 **{source_folder.name or source_folder}**")
    tree_indent, tree_body = st.sidebar.columns([1, 12])
    with tree_body:
        selected_file = st.radio(
            "Ljudfiler",
            folder_files,
            format_func=lambda path: ("✅ " if path.name in done_names else "◻️ ")
            + path.name,
            label_visibility="collapsed",
            key=f"folder_file_{source_folder}",
        )
        output_files = list_audio_files(output_folder) if output_folder.is_dir() else []
        st.markdown(f"📁 **{OUTPUT_FOLDER_NAME}**")
        if output_files:
            st.caption("  \n".join(f"🎵 {path.name}" for path in output_files))
        else:
            st.caption("Inga sparade ljud än.")
    st.sidebar.caption(
        f"✅ = klar ({len(done_names)} av {len(folder_files)}). Filerna i mappen ändras "
        f"aldrig; allt sparas i {OUTPUT_FOLDER_NAME}."
    )
    if selected_file.name in done_names and st.sidebar.button("Ta bort klarmarkering"):
        unmark_done(source_folder, selected_file)
        st.rerun()

    with st.sidebar.expander("Normalisera hela mappen"):
        st.caption(
            f"Sparar alla {len(folder_files)} filer som WAV med samma ljudstyrka i "
            f"{OUTPUT_FOLDER_NAME}, plus loudness_report.csv och credits.csv. "
            "Originalen ändras inte och inga ljud markeras som klara. "
            f"Inspelare och licens hämtas från {LICENCES_FILENAME} i mappen."
        )
        if st.button("Normalisera alla filer"):
            progress = st.progress(0.0)

            def update_batch(done: int, total: int, filename: str) -> None:
                progress.progress(done / total if total else 1.0, text=filename)

            try:
                batch_results = process_folder(
                    source_folder,
                    output_folder,
                    target_lufs=target_lufs,
                    progress_callback=update_batch,
                )
            except (OSError, ValueError) as error:
                st.error(f"Mappen kunde inte normaliseras: {error}")
            else:
                st.session_state["batch_report"] = report_rows(batch_results)
                st.session_state["batch_output"] = str(output_folder)
                st.rerun()

    source_name = selected_file.name
    source_bytes = selected_file.read_bytes()
elif source_mode == "Testljud":
    if not TEST_AUDIO.is_file():
        st.error(f"Testljudet saknas: {TEST_AUDIO.name}")
        st.stop()
    source_name = TEST_AUDIO.name
    source_bytes = TEST_AUDIO.read_bytes()
else:
    upload = st.sidebar.file_uploader(
        "Välj ljudfil",
        type=SUPPORTED_AUDIO_EXTENSIONS,
        help="Stöder bland annat WAV, FLAC, MP3, OGG, AIFF, AU och CAF.",
    )
    if upload is None:
        st.info("Välj en ljudfil i sidopanelen för att börja.")
        st.stop()
    source_name = upload.name
    source_bytes = upload.getvalue()

source_id = hashlib.sha256(source_bytes).hexdigest()
try:
    original_audio, original_rate = load_audio(io.BytesIO(source_bytes))
except (RuntimeError, ValueError, OSError) as error:
    st.error(f"Kunde inte läsa ljudfilen: {error}")
    st.stop()

if st.session_state.get("batch_report") and source_mode == "Välj från mapp":
    with st.expander("Resultat: normaliserad mapp", expanded=True):
        st.caption(f"Sparat i {st.session_state['batch_output']}")
        st.dataframe(st.session_state["batch_report"], hide_index=True)

recording_name = parse_recording_name(source_name)
if recording_name.latin_name:
    st.markdown(
        f"**{recording_name.name.capitalize()}** · *{recording_name.latin_name}* · "
        f"[XC{recording_name.xc_number}]({recording_name.xeno_canto_url})"
    )

original_duration = len(original_audio) / original_rate
metadata = st.columns(3)
metadata[0].metric("Längd", f"{original_duration:.2f} s")
metadata[1].metric("Samplingsfrekvens", f"{original_rate:,} Hz".replace(",", " "))
metadata[2].metric("Kanaler", str(original_audio.shape[1]))

st.subheader("1. Lyssna på originalet")
st.audio(audio_to_wav_bytes(original_audio, original_rate), format="audio/wav")

st.subheader("2. Separera med Bird-MixIT")
st.caption(
    "Modellen skapar fyra uppskattade ljudspår, inte säkert ett spår per fågel. "
    "Ett spår kan innehålla flera fåglar, bakgrundsljud eller artefakter."
)
model_ready = model_is_ready(SEPARATION_MODEL_DIR)
if not model_ready:
    st.caption("Bird-MixIT-modellen är cirka 108 MiB och hämtas bara om du begär det.")
    if st.button("Hämta Bird-MixIT-modellen"):
        progress = st.progress(0.0)
        status = st.empty()

        def update_download(done: int, total: int, filename: str) -> None:
            progress.progress(min(done / total, 1.0))
            status.write(f"Hämtar {filename}: {done / total:.0%}")

        try:
            download_model(SEPARATION_MODEL_DIR, update_download)
            status.success("Modellen hämtades och kontrollsummorna stämmer.")
            st.rerun()
        except (OSError, ValueError) as error:
            st.error(f"Modellen kunde inte hämtas: {error}")

if not SEPARATION_PYTHON.is_file():
    st.info("Installera den separata TensorFlow-miljön en gång:")
    st.code("setup_separation.bat", language="text")

separated_files: list[Path] = []
if st.session_state.get("separated_source_id") == source_id:
    separated_files = [
        Path(path)
        for path in st.session_state.get("separated_files", [])
        if Path(path).is_file()
    ]

if model_ready and SEPARATION_PYTHON.is_file():
    if st.button(
        "Separera inspelningen",
        type="primary",
        disabled=bool(separated_files),
    ):
        output_dir = OUTPUT_DIR / f"{Path(source_name).stem}_{source_id[:10]}"
        try:
            with tempfile.TemporaryDirectory(prefix="kvitter-separation-") as temp_dir:
                input_path = Path(temp_dir) / f"input{Path(source_name).suffix.lower()}"
                input_path.write_bytes(source_bytes)
                environment = os.environ.copy()
                environment["TF_CPP_MIN_LOG_LEVEL"] = "2"
                with st.spinner("Bird-MixIT separerar ljudet. Det kan ta en stund."):
                    result = subprocess.run(
                        [
                            str(SEPARATION_PYTHON),
                            str(APP_DIR / "separation_worker.py"),
                            "--input",
                            str(input_path),
                            "--model-dir",
                            str(SEPARATION_MODEL_DIR),
                            "--output-dir",
                            str(output_dir),
                        ],
                        capture_output=True,
                        text=True,
                        timeout=1800,
                        check=False,
                        env=environment,
                    )
            if result.returncode != 0:
                st.error("Separeringen misslyckades.")
                st.code(result.stderr[-4000:] or result.stdout[-4000:])
            else:
                generated_files = sorted(output_dir.glob("source_*.wav"))
                if len(generated_files) != 4:
                    st.error(
                        f"Modellen skulle skapa fyra spår men skapade "
                        f"{len(generated_files)}."
                    )
                else:
                    st.session_state["separated_files"] = [
                        str(path) for path in generated_files
                    ]
                    st.session_state["separated_source_id"] = source_id
                    st.rerun()
        except (OSError, subprocess.SubprocessError) as error:
            st.error(f"Separeringen kunde inte starta eller slutföras: {error}")

if not separated_files:
    st.info("Separera inspelningen för att välja ett modellspår och redigera det.")
    st.stop()

source_options = [path.stem.replace("_", " ") for path in separated_files]
original_option = "Originalinspelning (före separering)"
selected_label = st.selectbox(
    "Välj ljudspår",
    [*source_options, original_option],
)
if selected_label == original_option:
    selected_track_name = "original"
    model_audio, model_rate = original_audio, original_rate
else:
    selected_path = separated_files[source_options.index(selected_label)]
    selected_track_name = selected_path.stem
    track_bytes = selected_path.read_bytes()
    try:
        model_audio, model_rate = load_audio(io.BytesIO(track_bytes))
    except (RuntimeError, ValueError, OSError) as error:
        st.error(f"Kunde inte läsa det separerade ljudspåret: {error}")
        st.stop()

track_id = f"{source_id}_{selected_track_name}"
processed_key = f"processed_audio_{track_id}_{target_lufs}"
loudness_key = f"loudness_result_{track_id}_{target_lufs}"
if st.session_state.get("active_track_id") != track_id:
    st.session_state["active_track_id"] = track_id
    st.session_state.pop("selection_start", None)
    st.session_state.pop("selection_end", None)

processed_audio = st.session_state.get(processed_key, model_audio)
normalized = processed_key in st.session_state
track_duration = len(processed_audio) / model_rate
editable_duration = min(original_duration, track_duration)
if editable_duration <= 0:
    st.error("Originalet och modellspåret måste båda innehålla ljud.")
    st.stop()

st.subheader("3. Välj och normalisera ljudet")
comparison_columns = st.columns(2)
with comparison_columns[0]:
    st.markdown("**Valt ljud före normalisering**")
    st.audio(audio_to_wav_bytes(model_audio, model_rate), format="audio/wav")
with comparison_columns[1]:
    st.markdown("**Valt ljud efter normalisering**")
    if normalized:
        st.audio(audio_to_wav_bytes(processed_audio, model_rate), format="audio/wav")
    else:
        st.info("Normalisera ljudet för att jämföra resultatet här.")
if normalized:
    loudness_info = st.session_state[loudness_key]
    st.success(
        f"Normaliserat från {loudness_info['input_lufs']:.1f} till "
        f"{loudness_info['output_lufs']:.1f} LUFS, toppnivå "
        f"{loudness_info['output_true_peak_dbtp']:.1f} dBTP."
    )
    for warning in loudness_info["warnings"]:
        st.warning(warning)
else:
    st.caption(
        f"Normalisering ställer den upplevda ljudstyrkan till {target_lufs:.0f} LUFS "
        f"och begränsar toppar till {DEFAULT_CEILING_DBTP:.0f} dBTP, så att alla "
        "fåglar låter lika starka. Det sparade ljudet normaliseras igen efter klippningen."
    )
if st.button("Normalisera", disabled=normalized):
    try:
        leveled = normalize_loudness(model_audio, model_rate, target_lufs)
    except ValueError as error:
        st.error(f"Kunde inte normalisera ljudet: {error}")
    else:
        warnings = []
        if leveled.clipped_input:
            warnings.append("Ljudet verkar vara klippt (överstyrt) i originalet.")
        if leveled.heavily_limited:
            warnings.append(
                f"Topparna begränsades med {leveled.limited_db:.1f} dB. Lyssna igenom."
            )
        if leveled.output_lufs < target_lufs - 1:
            warnings.append(
                "Målnivån nås inte utan kraftig begränsning, så ljudet blir något tystare."
            )
        st.session_state[processed_key] = leveled.audio
        st.session_state[loudness_key] = {
            "input_lufs": leveled.input_lufs,
            "output_lufs": leveled.output_lufs,
            "output_true_peak_dbtp": leveled.output_true_peak_dbtp,
            "warnings": warnings,
        }
        st.rerun()

st.subheader("4. Markera och klipp en sammanhängande del")
st.caption(
    "Dra från start till slut över vågformen för att markera en del, precis som "
    "i Audacity. Välj Markera, Zooma eller Panorera med knapparna. Den markerade "
    "delen visas på bilden; du kan finjustera start och slut nedan."
)
start_key = f"start_input_{track_id}"
end_key = f"end_input_{track_id}"
default_end = min(5.0, editable_duration)
if start_key not in st.session_state:
    st.session_state[start_key] = st.session_state.get("selection_start", 0.0)
if end_key not in st.session_state:
    st.session_state[end_key] = st.session_state.get("selection_end", default_end)
marked_start = float(st.session_state[start_key])
marked_end = float(st.session_state[end_key])

plot_step = max(1, len(processed_audio) // MAX_WAVEFORM_POINTS)
plot_audio = processed_audio[::plot_step, 0]
plot_times = np.arange(len(plot_audio)) * plot_step / model_rate
figure = go.Figure(
    go.Scattergl(
        x=plot_times,
        y=plot_audio,
        mode="lines",
        line={"width": 1, "color": "#2d8a68"},
        hovertemplate="Tid: %{x:.3f} s<br>Amplitud: %{y:.4f}<extra></extra>",
    )
)
figure.add_vrect(
    x0=marked_start,
    x1=marked_end,
    fillcolor="rgba(45, 138, 104, 0.22)",
    line_width=0,
    layer="below",
)
for boundary, label in ((marked_start, "Start"), (marked_end, "Slut")):
    figure.add_vline(
        x=boundary,
        line={"color": "#176b4d", "width": 2, "dash": "dash"},
        annotation_text=label,
        annotation_position="top",
        layer="below",
    )
figure.add_annotation(
    x=1,
    y=1.16,
    xref="paper",
    yref="paper",
    text="Läge: Markera",
    showarrow=False,
    xanchor="right",
    yanchor="top",
    bgcolor="#fff3cd",
    bordercolor="#b38200",
    borderwidth=1,
    font={"color": "#674d00", "size": 12},
)
figure.update_layout(
    height=300,
    margin={"l": 35, "r": 20, "t": 50, "b": 35},
    xaxis_title="Tid (sekunder)",
    yaxis_title="Amplitud",
    dragmode="select",
    selectdirection="h",
    showlegend=False,
    uirevision=track_id,
    updatemenus=[
        {
            "type": "buttons",
            "direction": "right",
            "showactive": True,
            "active": 0,
            "x": 0,
            "xanchor": "left",
            "y": 1.16,
            "yanchor": "top",
            "bgcolor": "#f0f3f5",
            "bordercolor": "#8a949b",
            "borderwidth": 1,
            "pad": {"l": 4, "r": 4, "t": 2, "b": 2},
            "buttons": [
                {
                    "label": "Markera",
                    "method": "relayout",
                    "args": [
                        {
                            "dragmode": "select",
                            "annotations[2].text": "Läge: Markera",
                        }
                    ],
                },
                {
                    "label": "Zooma",
                    "method": "relayout",
                    "args": [
                        {
                            "dragmode": "zoom",
                            "annotations[2].text": "Läge: Zooma",
                        }
                    ],
                },
                {
                    "label": "Panorera",
                    "method": "relayout",
                    "args": [
                        {
                            "dragmode": "pan",
                            "annotations[2].text": "Läge: Panorera",
                        }
                    ],
                },
            ],
        }
    ],
)
x_axis_range_key = f"waveform_x_axis_initialized_{track_id}"
if x_axis_range_key not in st.session_state:
    figure.update_xaxes(range=[0, editable_duration])
    st.session_state[x_axis_range_key] = True
figure.update_xaxes(fixedrange=False, uirevision=track_id)
figure.update_yaxes(fixedrange=True, uirevision=track_id)
waveform_columns = st.columns([1, 3])
with waveform_columns[0]:
    st.markdown("**Spela markerad del**")
    marked_clip = processed_audio[
        round(marked_start * model_rate) : round(marked_end * model_rate)
    ]
    if len(marked_clip):
        st.audio(audio_to_wav_bytes(marked_clip, model_rate), format="audio/wav")
    else:
        st.caption("Markera en del av vågformen för att spela upp den.")

chart_key = f"waveform_{track_id}"


def update_waveform_selection() -> None:
    selection = st.session_state[chart_key].selection
    bounds = selection_time_bounds(selection)
    if bounds is None:
        return

    start, end = bounds
    selection_signature = (round(start, 6), round(end, 6))
    if end - start < 1 / model_rate:
        return

    signature_key = f"selection_signature_{track_id}"
    if st.session_state.get(signature_key) == selection_signature:
        return

    st.session_state["selection_start"] = max(0.0, min(start, editable_duration))
    st.session_state["selection_end"] = max(0.0, min(end, editable_duration))
    st.session_state[start_key] = st.session_state["selection_start"]
    st.session_state[end_key] = st.session_state["selection_end"]
    st.session_state[signature_key] = selection_signature

with waveform_columns[1]:
    st.plotly_chart(
        figure,
        key=chart_key,
        on_select=update_waveform_selection,
        selection_mode="box",
        config={"scrollZoom": True, "displayModeBar": True},
    )

boundary_columns = st.columns(2)
start_time = boundary_columns[0].number_input(
    "Start (sekunder)",
    min_value=0.0,
    max_value=editable_duration,
    step=0.001,
    format="%.3f",
    key=start_key,
)
end_time = boundary_columns[1].number_input(
    "Slut (sekunder)",
    min_value=0.0,
    max_value=editable_duration,
    step=0.001,
    format="%.3f",
    key=end_key,
)
if start_time >= end_time:
    st.error("Sluttiden måste vara större än starttiden.")
    st.stop()

original_clip = original_audio[
    round(start_time * original_rate) : round(end_time * original_rate)
]
processed_clip = processed_audio[
    round(start_time * model_rate) : round(end_time * model_rate)
]
if not len(original_clip) or not len(processed_clip):
    st.error("Den markerade delen är för kort för att spelas upp.")
    st.stop()

st.subheader("5. Jämför samma del och spara")
play_columns = st.columns(2)
with play_columns[0]:
    st.markdown("**Original**")
    st.audio(audio_to_wav_bytes(original_clip, original_rate), format="audio/wav")
with play_columns[1]:
    st.markdown("**Valt ljudspår**")
    st.audio(audio_to_wav_bytes(processed_clip, model_rate), format="audio/wav")

export_name = (
    f"{Path(source_name).stem}_{selected_track_name}_"
    f"{round(start_time * 1000)}-{round(end_time * 1000)}ms.wav"
)
with st.form("save_audio"):
    if source_folder is not None:
        destination_directory = str(output_folder_for(source_folder))
        st.caption(f"Sparas i {destination_directory}")
    else:
        destination_directory = st.text_input(
            "Sparmapp",
            value=str(Path.home() / "Downloads"),
        )
    destination_name = st.text_input("Filnamn", value=export_name)
    normalize_export = st.checkbox(
        f"Normalisera det markerade ljudet till {target_lufs:.0f} LUFS",
        value=True,
        help="Rekommenderas så att alla sparade ljud får samma ljudstyrka.",
    )
    mark_as_done = False
    if source_folder is not None:
        mark_as_done = st.checkbox(
            f"Markera {source_name} som klar (✅ i listan)",
            value=False,
            help="Bara ljud som du markerar här räknas som klara nästa gång mappen öppnas.",
        )
    save_audio = st.form_submit_button("Spara markerat ljud", type="primary")

if flash_message := st.session_state.pop("flash_message", None):
    st.success(flash_message)

if save_audio:
    filename = destination_name.strip()
    if not filename:
        st.error("Ange ett filnamn.")
    elif any(character in filename for character in '<>:"/\\|?*'):
        st.error("Filnamnet får inte innehålla sökväg eller ogiltiga tecken.")
    elif not destination_directory.strip():
        st.error("Ange en sparmapp.")
    else:
        if Path(filename).suffix.lower() != ".wav":
            filename = f"{filename}.wav"
        destination = Path(destination_directory.strip().strip('"')).expanduser()
        if not destination.is_dir() and destination.parent.is_dir():
            try:
                destination.mkdir()
            except OSError:
                pass
        target = destination / filename
        if not destination.is_dir():
            st.error(f"Sparmappen finns inte: {destination}")
        elif source_folder is not None and not write_allowed(target, source_folder):
            st.error("Ljud får bara sparas i out-mappen, så att originalen inte ändras.")
        else:
            export_clip = processed_clip
            export_ok = True
            if normalize_export:
                try:
                    leveled_clip = normalize_loudness(
                        processed_clip, model_rate, target_lufs
                    )
                except ValueError as error:
                    st.error(f"Kunde inte normalisera det markerade ljudet: {error}")
                    export_ok = False
                else:
                    export_clip = leveled_clip.audio
            if export_ok:
                try:
                    target.write_bytes(audio_to_wav_bytes(export_clip, model_rate))
                except OSError as error:
                    st.error(f"Kunde inte spara ljudfilen: {error}")
                else:
                    message = f"Ljudfilen sparades: {target}"
                    if normalize_export:
                        message += (
                            f" ({leveled_clip.output_lufs:.1f} LUFS, toppnivå "
                            f"{leveled_clip.output_true_peak_dbtp:.1f} dBTP)"
                        )
                    if mark_as_done:
                        mark_done(
                            source_folder,
                            source_folder / source_name,
                            target,
                            {
                                "track": selected_track_name,
                                "start_s": round(start_time, 3),
                                "end_s": round(end_time, 3),
                                "lufs": round(leveled_clip.output_lufs, 1)
                                if normalize_export
                                else None,
                            },
                        )
                        message += f". {source_name} är markerad som klar."
                        st.session_state["flash_message"] = message
                        st.rerun()
                    st.success(message)

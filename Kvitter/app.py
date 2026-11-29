"""Local Streamlit interface for separating and editing bird sounds."""

import hashlib
import io
from pathlib import Path
import subprocess

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from audio_io import SUPPORTED_AUDIO_EXTENSIONS, audio_to_wav_bytes, load_audio
from audio_processing import selection_time_bounds
from auto_batch import REVIEW_FILENAME, review_rows, run_folder_automatically
from bird_mixit import download_model, model_is_ready
import classifier as perch
from cleanup import DEFAULT_NOISE_STRENGTH, suggested_high_pass
from clip_builder import TARGET_SECONDS, Segment, total_length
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
from pipeline import (
    CLASSIFIER_MODEL_DIR,
    SEPARATION_MODEL_DIR,
    SEPARATION_PYTHON,
    CleanupSettings,
    analyse_track,
    build_automatic_clip,
    clean_audio,
    clip_from_segments,
    existing_separation,
    rank_tracks,
    run_separation,
    separation_folder,
)


APP_DIR = Path(__file__).resolve().parent
TEST_AUDIO = APP_DIR / "XC1047941 - nötskrika - Garrulus glandarius.wav"
MAX_WAVEFORM_POINTS = 100_000
MEMO_LIMIT = 40


@st.cache_data(show_spinner=False)
def cached_sha256(path: str, modified_ns: int, size: int) -> str:
    """Hash a source file; the timestamp and size make edits invalidate the cache."""
    return file_sha256(path)


@st.cache_resource(show_spinner="Laddar artmodellen…")
def load_classifier(model_dir: str) -> "perch.PerchClassifier":
    return perch.PerchClassifier(model_dir)


def get_classifier() -> "perch.PerchClassifier | None":
    """The Perch species model, or None until it has been downloaded."""
    if not perch.model_is_ready(CLASSIFIER_MODEL_DIR):
        return None
    try:
        return load_classifier(str(CLASSIFIER_MODEL_DIR))
    except Exception as error:  # noqa: BLE001 - shown to the user
        st.error(f"Artmodellen kunde inte laddas: {error}")
        return None


def separation_available() -> bool:
    return model_is_ready(SEPARATION_MODEL_DIR) and SEPARATION_PYTHON.is_file()


def memo(key: tuple, compute):
    """Keep expensive results between reruns of the app."""
    store = st.session_state.setdefault("_memo", {})
    if key not in store:
        if len(store) >= MEMO_LIMIT:
            store.clear()
        store[key] = compute()
    return store[key]


def leveled_for_listening(key: tuple, audio: np.ndarray, rate: int, lufs: float):
    """Audio at the target loudness for fair listening; raw if it can't be leveled."""
    def compute():
        try:
            return normalize_loudness(audio, rate, lufs).audio
        except ValueError:
            return audio

    return memo(("listen", lufs, *key), compute)


def describe_segments(segments: list[Segment]) -> str:
    return ", ".join(f"{segment.start:.1f}–{segment.end:.1f} s" for segment in segments)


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

    with st.sidebar.expander("Automatiska klipp för hela mappen"):
        remaining = [path for path in folder_files if path.name not in done_names]
        st.caption(
            f"Separerar, rensar och klipper de {len(remaining)} ljud som inte är klara "
            f"till minst {TARGET_SECONDS:.0f} s av fågeln, med samma ljudstyrka. "
            f"Klippen sparas som …_auto.wav i {OUTPUT_FOLDER_NAME} med en granskningslista "
            f"({REVIEW_FILENAME}). Inget markeras som klart; lyssna igenom och spara "
            "själv de ljud du godkänner."
        )
        folder_classifier = get_classifier()
        if not separation_available():
            st.caption("Kräver Bird-MixIT (se steg 2).")
        elif folder_classifier is None:
            st.caption("Kräver artmodellen (se steg 3).")
        elif remaining and st.button("Gör automatiska klipp"):
            progress = st.progress(0.0)

            def update_auto(done: int, total: int, filename: str) -> None:
                progress.progress(done / total if total else 1.0, text=filename)

            try:
                auto_results = run_folder_automatically(
                    source_folder,
                    folder_classifier,
                    target_lufs=target_lufs,
                    skip=done_names,
                    progress_callback=update_auto,
                )
            except (OSError, ValueError) as error:
                st.error(f"Mappen kunde inte köras: {error}")
            else:
                st.session_state["auto_review"] = review_rows(auto_results)
                st.session_state["auto_review_output"] = str(output_folder)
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
if st.session_state.get("auto_review") and source_mode == "Välj från mapp":
    with st.expander("Granskningslista: automatiska klipp", expanded=True):
        st.caption(
            f"Sparat i {st.session_state['auto_review_output']}. Välj ett ljud i listan "
            "för att lyssna, jämföra med ett eget klipp och markera det som klart."
        )
        st.dataframe(st.session_state["auto_review"], hide_index=True)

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
if not separated_files:
    separated_files = existing_separation(source_name, source_id)
    if separated_files:
        st.session_state["separated_files"] = [str(path) for path in separated_files]
        st.session_state["separated_source_id"] = source_id

if model_ready and SEPARATION_PYTHON.is_file():
    if st.button(
        "Separera inspelningen",
        type="primary",
        disabled=bool(separated_files),
    ):
        try:
            with st.spinner("Bird-MixIT separerar ljudet. Det kan ta en stund."):
                generated_files = run_separation(source_name, source_bytes, source_id)
        except RuntimeError as error:
            st.error("Separeringen misslyckades.")
            st.code(str(error))
        except (OSError, subprocess.SubprocessError) as error:
            st.error(f"Separeringen kunde inte starta eller slutföras: {error}")
        else:
            st.session_state["separated_files"] = [str(path) for path in generated_files]
            st.session_state["separated_source_id"] = source_id
            st.rerun()

if not separated_files:
    st.info("Separera inspelningen för att hitta fågeln och klippa ljudet.")
    st.stop()
st.caption(
    f"Spåren finns sparade i {separation_folder(source_name, source_id)} och "
    "återanvänds nästa gång samma fil öppnas."
)

tracks: dict[str, tuple[np.ndarray, int]] = {}
for path in separated_files:
    try:
        tracks[path.stem] = load_audio(path)
    except (RuntimeError, ValueError, OSError) as error:
        st.error(f"Kunde inte läsa det separerade ljudspåret {path.name}: {error}")
        st.stop()

st.subheader("3. Hitta fågeln i spåren")
species = recording_name.species
if not species:
    species_text = st.text_input(
        "Fågelns latinska namn",
        help="Till exempel Turdus merula. Behövs för att hitta rätt fågel i spåren.",
        key=f"species_{source_id}",
    )
    species = " ".join(species_text.split()[:2]) or None

classifier = get_classifier()
if classifier is None:
    st.caption(
        "Artmodellen Perch v2 från Google (cirka 90 MB, fri licens som tillåter "
        "kommersiellt bruk) lyssnar efter fågeln i varje spår och gör det automatiska "
        "klippet. Den hämtas bara om du begär det. Utan den väljer du spår själv."
    )
    if st.button("Hämta artmodellen"):
        progress = st.progress(0.0)

        def update_perch(done: int, total: int, filename: str) -> None:
            progress.progress(min(done / total, 1.0), text=f"Hämtar {filename}")

        try:
            perch.download_model(CLASSIFIER_MODEL_DIR, update_perch)
        except (OSError, ValueError) as error:
            st.error(f"Artmodellen kunde inte hämtas: {error}")
        else:
            st.rerun()

analyses = None
if classifier is not None and not species:
    st.info("Ange fågelns latinska namn för att hitta den i spåren.")
elif classifier is not None:
    analysis_key = (
        f"analyses_{source_id}_{perch.species_key(species)}_"
        + "_".join(sorted(tracks))
    )
    if analysis_key not in st.session_state:
        analysis_progress = st.progress(0.0, text="Lyssnar efter fågeln i spåren…")
        results = []
        for position, (name, (audio, rate)) in enumerate(tracks.items()):

            def update_analysis(done: int, total: int, position: int = position) -> None:
                analysis_progress.progress(
                    (position + done / total) / len(tracks),
                    text=f"Lyssnar efter fågeln i spår {position + 1} av {len(tracks)}",
                )

            results.append(
                analyse_track(classifier, name, audio, rate, species, update_analysis)
            )
        analysis_progress.empty()
        st.session_state[analysis_key] = results
    analyses = st.session_state[analysis_key]
    if analyses and analyses[0].scores.index_of(species) is None:
        st.warning(
            f"{species} finns inte i artmodellen. Kontrollera stavningen; "
            "du kan fortfarande välja spår och klippa själv."
        )
        analyses = None

if analyses:
    ranking = rank_tracks(analyses)
    track_names = [analysis.name for analysis in ranking]
    st.dataframe(
        [
            {
                "Spår": analysis.name.replace("_", " "),
                "Målfågeln": f"{analysis.target_score:.0%}",
                "Andra fåglar samtidigt": f"{analysis.other_score:.0%}",
                "Andra arter i spåret": ", ".join(
                    name for name, _ in analysis.other_species[:3]
                )
                or "–",
            }
            for analysis in ranking
        ],
        hide_index=True,
    )
    st.caption(
        "Spåren är sorterade med det bästa först: tydligast målfågel och minst av "
        "andra fåglar samtidigt. Procenten är modellens säkerhet i de bästa delarna."
    )
else:
    track_names = list(tracks)

selected_track_name = st.selectbox(
    "Välj ljudspår",
    track_names,
    format_func=lambda name: name.replace("_", " ")
    + (" (bäst)" if analyses and name == track_names[0] else ""),
)
model_audio, model_rate = tracks[selected_track_name]
analysis = (
    next(item for item in analyses if item.name == selected_track_name)
    if analyses
    else None
)

track_id = f"{source_id}_{selected_track_name}"
if st.session_state.get("active_track_id") != track_id:
    st.session_state["active_track_id"] = track_id
    st.session_state.pop("selection_start", None)
    st.session_state.pop("selection_end", None)

track_duration = len(model_audio) / model_rate
editable_duration = min(original_duration, track_duration)
if editable_duration <= 0:
    st.error("Originalet och modellspåret måste båda innehålla ljud.")
    st.stop()

st.subheader("4. Rensa bort bakgrundsljud")
suggested_cutoff = suggested_high_pass(recording_name.latin_name or species)
cleanup_columns = st.columns(2)
with cleanup_columns[0]:
    use_high_pass = st.checkbox(
        "Ta bort lågt muller (högpassfilter)",
        value=True,
        key=f"high_pass_on_{source_id}",
    )
    high_pass_hz = st.slider(
        "Gränsfrekvens (Hz)",
        min_value=50,
        max_value=2000,
        value=int(suggested_cutoff),
        step=10,
        disabled=not use_high_pass,
        key=f"high_pass_hz_{source_id}",
        help=(
            f"Förslag för den här fågeln: {suggested_cutoff:.0f} Hz. Ljud under "
            "gränsen, som vind och trafik, dämpas. Fåglar med låg röst får en lägre gräns."
        ),
    )
with cleanup_columns[1]:
    noise_percent = st.slider(
        "Brusreducering",
        min_value=0,
        max_value=100,
        value=int(DEFAULT_NOISE_STRENGTH * 100),
        step=5,
        format="%d %%",
        key=f"noise_strength_{source_id}",
        help=(
            "Hur mycket av det jämna bakgrundsbruset som tas bort. Bruset mäts där "
            "ingen fågel hörs. Måttliga värden låter naturligast."
        ),
    )
settings = CleanupSettings(
    high_pass_hz=float(high_pass_hz) if use_high_pass else 0.0,
    noise_strength=noise_percent / 100,
)
try:
    cleaned_audio = memo(
        ("clean", track_id, settings, species),
        lambda: clean_audio(
            model_audio,
            model_rate,
            settings,
            analysis.scores if analysis else None,
            species,
        ),
    )
except ValueError as error:
    st.error(f"Rensningen fungerar inte för det här ljudet: {error}")
    settings = CleanupSettings()
    cleaned_audio = model_audio

cleanup_players = st.columns(2)
with cleanup_players[0]:
    st.markdown("**Spåret före rensning**")
    st.audio(
        audio_to_wav_bytes(
            leveled_for_listening(("raw", track_id), model_audio, model_rate, target_lufs),
            model_rate,
        ),
        format="audio/wav",
    )
with cleanup_players[1]:
    st.markdown("**Spåret efter rensning**")
    st.audio(
        audio_to_wav_bytes(
            leveled_for_listening(
                ("clean", track_id, settings), cleaned_audio, model_rate, target_lufs
            ),
            model_rate,
        ),
        format="audio/wav",
    )
st.caption(f"Båda spelas upp med samma ljudstyrka ({target_lufs:.0f} LUFS).")


def report_quality(quality, used_cleanup: bool, what: str) -> None:
    if quality is None:
        return
    if quality.damaged:
        st.warning(
            f"Rensningen gjorde fågeln svårare att höra ({quality.before:.0%} → "
            f"{quality.after:.0%}), så {what} använder ljudet utan rensning."
        )
    elif used_cleanup:
        st.caption(
            f"Kvalitetskontroll: modellen hör fågeln {quality.before:.0%} före och "
            f"{quality.after:.0%} efter rensningen."
        )


st.subheader("5. Automatiskt klipp")
auto_clip = None
if analysis is None:
    st.info(
        "Det automatiska klippet behöver artmodellen och fågelns latinska namn (steg 3)."
    )
else:
    try:
        auto_clip = memo(
            ("auto", track_id, settings, species),
            lambda: build_automatic_clip(
                classifier,
                analyses,
                species,
                settings,
                track_name=selected_track_name,
                cleaned=cleaned_audio,
            ),
        )
    except ValueError as error:
        st.warning(f"Inget automatiskt klipp: {error}")
if auto_clip is not None:
    auto_columns = st.columns([1, 2])
    auto_columns[0].metric("Längd", f"{auto_clip.length:.1f} s")
    auto_columns[0].metric("Delar", str(len(auto_clip.segments)))
    with auto_columns[1]:
        st.audio(
            audio_to_wav_bytes(
                leveled_for_listening(
                    ("auto", track_id, settings), auto_clip.audio, model_rate, target_lufs
                ),
                model_rate,
            ),
            format="audio/wav",
        )
        st.caption(f"Delar ur spåret: {describe_segments(auto_clip.segments)}")
    if auto_clip.length < TARGET_SECONDS:
        st.warning(
            f"Fågeln hörs inte tydligt nog för {TARGET_SECONDS:.0f} s; klippet blev "
            f"{auto_clip.length:.1f} s."
        )
    report_quality(auto_clip.quality, auto_clip.used_cleanup, "det automatiska klippet")

st.subheader("6. Eget klipp")
st.caption(
    "Dra från start till slut över vågformen för att markera en del, precis som "
    "i Audacity, och lägg till den i ditt klipp. Delarna fogas ihop i listans "
    "ordning med mjuka övergångar. Välj Markera, Zooma eller Panorera med knapparna."
)
own_key = f"own_segments_{track_id}"
if own_key not in st.session_state:
    st.session_state[own_key] = []
own_segments: list[Segment] = st.session_state[own_key]

start_key = f"start_input_{track_id}"
end_key = f"end_input_{track_id}"
default_end = min(5.0, editable_duration)
if start_key not in st.session_state:
    st.session_state[start_key] = st.session_state.get("selection_start", 0.0)
if end_key not in st.session_state:
    st.session_state[end_key] = st.session_state.get("selection_end", default_end)
marked_start = float(st.session_state[start_key])
marked_end = float(st.session_state[end_key])

processed_audio = cleaned_audio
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
# Automatic parts as a blue band at the bottom, own parts as an orange band on top.
for segments, colour, y_range in (
    (auto_clip.segments if auto_clip else [], "rgba(52, 101, 164, 0.45)", (0.0, 0.06)),
    (own_segments, "rgba(222, 125, 32, 0.55)", (0.94, 1.0)),
):
    for segment in segments:
        figure.add_shape(
            type="rect",
            xref="x",
            yref="paper",
            x0=segment.start,
            x1=segment.end,
            y0=y_range[0],
            y1=y_range[1],
            fillcolor=colour,
            line_width=0,
            layer="above",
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
    original_marked = original_audio[
        round(marked_start * original_rate) : round(marked_end * original_rate)
    ]
    if len(marked_clip):
        st.audio(audio_to_wav_bytes(marked_clip, model_rate), format="audio/wav")
        if len(original_marked):
            st.caption("Samma del i originalet")
            st.audio(
                audio_to_wav_bytes(original_marked, original_rate), format="audio/wav"
            )
    else:
        st.caption("Markera en del av vågformen för att spela upp den.")
    st.caption("🟧 dina delar · 🟦 automatiska delar")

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
marking_valid = end_time - start_time >= 0.1
if not marking_valid:
    st.error("Sluttiden måste vara minst 0,1 s efter starttiden.")


def add_marked_part() -> None:
    st.session_state[own_key] = [
        *st.session_state[own_key],
        Segment(float(st.session_state[start_key]), float(st.session_state[end_key])),
    ]


def start_from_automatic(segments: list[Segment]) -> None:
    st.session_state[own_key] = list(segments)


def move_part(index: int, step: int) -> None:
    parts = list(st.session_state[own_key])
    other = index + step
    if 0 <= other < len(parts):
        parts[index], parts[other] = parts[other], parts[index]
        st.session_state[own_key] = parts


def remove_part(index: int) -> None:
    parts = list(st.session_state[own_key])
    del parts[index]
    st.session_state[own_key] = parts


def clear_parts() -> None:
    st.session_state[own_key] = []


action_columns = st.columns(3)
action_columns[0].button(
    "Lägg till markerad del",
    on_click=add_marked_part,
    disabled=not marking_valid,
    type="primary",
)
action_columns[1].button(
    "Börja från det automatiska klippet",
    on_click=start_from_automatic,
    args=(auto_clip.segments if auto_clip else [],),
    disabled=auto_clip is None,
)
action_columns[2].button("Töm listan", on_click=clear_parts, disabled=not own_segments)

for index, segment in enumerate(own_segments):
    row = st.columns([6, 1, 1, 1])
    row[0].write(
        f"{index + 1}. {segment.start:.2f}–{segment.end:.2f} s ({segment.length:.1f} s)"
    )
    row[1].button(
        "↑", key=f"up_{track_id}_{index}", on_click=move_part, args=(index, -1),
        disabled=index == 0, help="Flytta upp",
    )
    row[2].button(
        "↓", key=f"down_{track_id}_{index}", on_click=move_part, args=(index, 1),
        disabled=index == len(own_segments) - 1, help="Flytta ned",
    )
    row[3].button(
        "✕", key=f"remove_{track_id}_{index}", on_click=remove_part, args=(index,),
        help="Ta bort delen",
    )

if own_segments:
    own_parts = own_segments
elif marking_valid:
    own_parts = [Segment(float(start_time), float(end_time))]
    st.caption("Inga delar tillagda än, så ditt klipp är den markerade delen.")
else:
    own_parts = []
own_length = total_length(own_parts)
st.progress(
    min(own_length / TARGET_SECONDS, 1.0),
    text=f"Ditt klipp: {own_length:.1f} s av minst {TARGET_SECONDS:.0f} s",
)

own_clip = None
own_quality = None
own_used_cleanup = False
if own_parts:
    try:
        own_clip, own_quality, own_used_cleanup = memo(
            ("own", track_id, settings, species, tuple(own_parts)),
            lambda: clip_from_segments(
                classifier if analysis else None,
                model_audio,
                cleaned_audio,
                model_rate,
                own_parts,
                species,
                settings,
            ),
        )
    except ValueError as error:
        st.error(f"Delarna kunde inte fogas ihop: {error}")
report_quality(own_quality, own_used_cleanup, "ditt klipp")

st.subheader("7. Jämför och spara")
compare_columns = st.columns(2)
with compare_columns[0]:
    st.markdown("**Automatiskt klipp**")
    if auto_clip is not None:
        st.audio(
            audio_to_wav_bytes(
                leveled_for_listening(
                    ("auto", track_id, settings), auto_clip.audio, model_rate, target_lufs
                ),
                model_rate,
            ),
            format="audio/wav",
        )
        st.caption(f"{auto_clip.length:.1f} s · {describe_segments(auto_clip.segments)}")
    else:
        st.caption("Inget automatiskt klipp.")
with compare_columns[1]:
    st.markdown("**Ditt klipp**")
    if own_clip is not None:
        st.audio(
            audio_to_wav_bytes(
                leveled_for_listening(
                    ("own", track_id, settings, tuple(own_parts)),
                    own_clip,
                    model_rate,
                    target_lufs,
                ),
                model_rate,
            ),
            format="audio/wav",
        )
        st.caption(f"{own_length:.1f} s · {describe_segments(own_parts)}")
    else:
        st.caption("Markera eller lägg till delar i steg 6.")
st.caption(f"Båda spelas upp med samma ljudstyrka ({target_lufs:.0f} LUFS) och samma rensning.")

OWN_CHOICE, AUTO_CHOICE, BOTH_CHOICE = "Ditt klipp", "Automatiskt klipp", "Båda"
choices = [OWN_CHOICE]
if auto_clip is not None:
    choices = [AUTO_CHOICE, OWN_CHOICE, BOTH_CHOICE]
save_choice = st.radio("Vilket ljud vill du spara?", choices, horizontal=True)

stem = Path(source_name).stem
if own_segments:
    own_default = f"{stem}_{selected_track_name}_egen.wav"
else:
    own_default = (
        f"{stem}_{selected_track_name}_"
        f"{round(start_time * 1000)}-{round(end_time * 1000)}ms.wav"
    )
auto_default = f"{stem}_{selected_track_name}_auto.wav"

with st.form("save_audio"):
    if source_folder is not None:
        destination_directory = str(output_folder_for(source_folder))
        st.caption(f"Sparas i {destination_directory}")
    else:
        destination_directory = st.text_input(
            "Sparmapp",
            value=str(Path.home() / "Downloads"),
        )
    requested_names: dict[str, str] = {}
    if save_choice in (AUTO_CHOICE, BOTH_CHOICE):
        requested_names["auto"] = st.text_input(
            "Filnamn" if save_choice == AUTO_CHOICE else "Filnamn, automatiskt klipp",
            value=auto_default,
        )
    if save_choice in (OWN_CHOICE, BOTH_CHOICE):
        requested_names["egen"] = st.text_input(
            "Filnamn" if save_choice == OWN_CHOICE else "Filnamn, ditt klipp",
            value=own_default,
        )
    normalize_export = st.checkbox(
        f"Normalisera till {target_lufs:.0f} LUFS",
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
    save_audio = st.form_submit_button("Spara ljudet", type="primary")

if flash_message := st.session_state.pop("flash_message", None):
    st.success(flash_message)


def save_clips() -> None:
    clips = {"auto": auto_clip.audio if auto_clip else None, "egen": own_clip}
    segments = {"auto": auto_clip.segments if auto_clip else [], "egen": own_parts}
    if not destination_directory.strip():
        st.error("Ange en sparmapp.")
        return
    destination = Path(destination_directory.strip().strip('"')).expanduser()
    if not destination.is_dir() and destination.parent.is_dir():
        try:
            destination.mkdir()
        except OSError:
            pass
    if not destination.is_dir():
        st.error(f"Sparmappen finns inte: {destination}")
        return

    planned = []
    for version, requested in requested_names.items():
        filename = requested.strip()
        if clips[version] is None:
            st.error("Ditt klipp är tomt. Markera eller lägg till delar i steg 6.")
            return
        if not filename:
            st.error("Ange ett filnamn.")
            return
        if any(character in filename for character in '<>:"/\\|?*'):
            st.error("Filnamnet får inte innehålla sökväg eller ogiltiga tecken.")
            return
        if Path(filename).suffix.lower() != ".wav":
            filename = f"{filename}.wav"
        target = destination / filename
        if source_folder is not None and not write_allowed(target, source_folder):
            st.error("Ljud får bara sparas i out-mappen, så att originalen inte ändras.")
            return
        planned.append((version, target))
    if len({target for _, target in planned}) < len(planned):
        st.error("De två klippen behöver olika filnamn.")
        return

    messages = []
    saved = []
    for version, target in planned:
        export_clip = clips[version]
        lufs = None
        if normalize_export:
            try:
                leveled_clip = normalize_loudness(export_clip, model_rate, target_lufs)
            except ValueError as error:
                st.error(f"Kunde inte normalisera ljudet: {error}")
                return
            export_clip = leveled_clip.audio
            lufs = leveled_clip.output_lufs
        try:
            target.write_bytes(audio_to_wav_bytes(export_clip, model_rate))
        except OSError as error:
            st.error(f"Kunde inte spara ljudfilen: {error}")
            return
        message = f"Ljudfilen sparades: {target}"
        if lufs is not None:
            message += (
                f" ({lufs:.1f} LUFS, toppnivå {leveled_clip.output_true_peak_dbtp:.1f} dBTP)"
            )
        messages.append(message)
        saved.append(
            {
                "version": version,
                "file": target.name,
                "segments": [
                    [round(part.start, 3), round(part.end, 3)] for part in segments[version]
                ],
                "lufs": None if lufs is None else round(lufs, 1),
            }
        )

    if mark_as_done:
        mark_done(
            source_folder,
            source_folder / source_name,
            planned[0][1],
            {
                "track": selected_track_name,
                "high_pass_hz": settings.high_pass_hz,
                "noise_strength": settings.noise_strength,
                "saved": saved,
            },
        )
        messages.append(f"{source_name} är markerad som klar.")
        st.session_state["flash_message"] = "  \n".join(messages)
        st.rerun()
    st.success("  \n".join(messages))


if save_audio:
    save_clips()

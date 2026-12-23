"""Eternity Box: the online page for judges and visitors.

Take a photo of a pear with the phone and see its state. This works without the
laptop or the box. The box camera also works while the laptop is online.
Photos are checked in memory and are not saved.
"""
import streamlit as st

st.set_page_config(page_title="Eternity Box", page_icon="🍐", layout="wide")

import ui  # noqa: E402
from box_camera import take_box_photo  # noqa: E402
from pear_ai import LIMIT, check_photo  # noqa: E402

ui.apply_theme()
ui.banner()


def show_result(data: bytes) -> None:
    left, right = st.columns([3, 2])
    left.image(data, width="stretch")
    answer = check_photo(data)
    with right:
        if answer.problem:
            ui.result_card(None)
            st.caption(answer.problem)
            return
        ui.result_card(answer.label, answer.rejected)
        if answer.hard:
            st.caption("Tip: show the whole pear on a white paper for a better answer.")
        with st.expander("Details"):
            st.write(f"Closest training photo: **{answer.label}**")
            st.write(f"Distance: {answer.distance:.2f} (limit {LIMIT:.2f})")


def home() -> None:
    ui.pill("🍐 About the project")
    st.markdown(
        "**Eternity Box** is a smart packaging box that keeps pears fresh for longer. "
        "It uses foam and aluminium foil for insulation, an **ethylene absorber** and a "
        "**moisture absorber**. A small camera inside the box takes photos of the pear, a "
        "**temperature and humidity sensor** follows the conditions, and an **AI model** "
        "checks the pear's state."
    )
    ui.pill("📊 Expected shelf life")
    values = [("4 days", "No packaging (control)"), ("5–6 days", "Ethylene absorber"),
              ("6–7 days", "Moisture absorber"), ("7–9 days", "Both absorbers")]
    for column, (big, label) in zip(st.columns(4), values):
        with column:
            ui.card(big, label)


def box_camera() -> None:
    st.caption("Takes a photo with the camera **inside the Eternity Box**. It takes about 10 seconds.")
    if st.button("📦 Take a photo inside the box", type="primary", use_container_width=True):
        with st.spinner("The box is taking the photo..."):
            st.session_state["box"] = take_box_photo()
    box = st.session_state.get("box")
    if box is None:
        return
    if box.problem:
        st.warning(box.problem, icon="📦")
        return
    left, right = st.columns(2)
    with left:
        ui.card("--" if box.temp is None else f"{box.temp:.1f} °C", "Temperature")
    with right:
        ui.card("--" if box.hum is None else f"{box.hum:.1f} %", "Humidity")
    show_result(box.photo)


def test_a_pear() -> None:
    ui.pill("🍐 Test a pear")
    which = st.segmented_control("Camera", ["📱 Phone camera", "📦 Box camera"],
                                 default="📱 Phone camera", required=True)
    if which == "📦 Box camera":
        box_camera()
        return
    st.caption("Put **one pear on a plain white paper**, in good light and without strong shadows.")
    how = st.segmented_control("How", ["📷 Take a photo", "📁 Choose a photo"],
                               default="📷 Take a photo", required=True,
                               label_visibility="collapsed")
    if how == "📷 Take a photo":
        st.caption("Allow the camera, then use the small button on the picture to switch "
                   "to the back camera.")
        photo = st.camera_input("Take a photo of one pear", label_visibility="collapsed")
    else:
        photo = st.file_uploader("Choose a photo", type=["jpg", "jpeg", "png"],
                                 label_visibility="collapsed")
    if photo is not None:
        show_result(photo.getvalue())


page = st.segmented_control("Page", ["🍐 Test a pear", "🏠 About"], default="🍐 Test a pear",
                            required=True, label_visibility="collapsed")
if page == "🏠 About":
    home()
else:
    test_a_pear()

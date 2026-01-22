import streamlit as st
import os
import tempfile
from docx import Document
from converter import process
import logging

logging.basicConfig(level=logging.INFO)

st.set_page_config(page_title="Smart OCR Converter", layout="centered")

st.title("📄 Smart GenAI OCR Converter")
st.write("Upload an image. Enter your Gemini API key. The app will convert it into a Word document.")

# 🔑 API Key input (NO hardcoding)
api_key = st.text_input(
    "🔑 Enter your Gemini API Key",
    type="password",
    help="Your API key is used only for this session and is not stored."
)

uploaded_file = st.file_uploader("Choose an image (JPG, PNG)", type=["jpg", "jpeg", "png"])

if uploaded_file:
    st.image(uploaded_file, caption="Uploaded Image", use_column_width=True)

if st.button("🚀 Convert to Word"):
    if not api_key:
        st.error("Please enter your Gemini API key.")
        st.stop()

    if not uploaded_file:
        st.error("Please upload an image.")
        st.stop()

    with st.spinner("Processing..."):
        try:
            suffix = os.path.splitext(uploaded_file.name)[1] or ".jpg"

            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                tmp.write(uploaded_file.getvalue())
                img_path = tmp.name

            doc = Document()
            doc.add_heading(f"Source: {uploaded_file.name}", level=1)

            success = process(img_path, doc, api_key)

            os.remove(img_path)

            if success:
                with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as out:
                    doc.save(out.name)
                    out_path = out.name

                with open(out_path, "rb") as f:
                    st.download_button(
                        "📥 Download Word Document",
                        f.read(),
                        file_name=f"Converted_{uploaded_file.name}.docx",
                        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                    )

                os.remove(out_path)
                st.success("✅ Conversion complete!")
            else:
                st.error("❌ Conversion failed. Check logs.")

        except Exception as e:
            logging.error(e, exc_info=True)
            st.error(f"Error: {e}")

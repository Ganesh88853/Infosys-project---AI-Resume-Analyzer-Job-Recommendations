"""
upload_resume.py — Resume Upload Page
=======================================
Production-ready upload page with:
    - PDF / DOCX file upload
    - 5 MB size limit enforcement
    - File corruption detection
    - Real-time file details display
    - Progress spinner during parsing
    - Re-upload support (replaces previous file)
    - Delete support
    - Extracted text preview
    - Upload history with current resume info

Storage:  data/resumes/{user_id_short}_{timestamp}.{ext}
"""

import os
import streamlit as st

from backend.auth import is_logged_in
from backend.resume_parser import (
    check_file_corruption,
    extract_resume_text,
    save_resume_file,
    delete_resume_file,
)
from utils.validators import validate_file
from utils.helpers import format_file_size, format_date, truncate_text
from utils.database import get_user_by_id, update_user_resume_path


# ===========================================================================
# Helper: Render File Details Card
# ===========================================================================

def _render_file_details(uploaded_file, corruption_ok: bool) -> None:
    """Render a styled file details card."""
    name = uploaded_file.name
    size = uploaded_file.size
    ext = os.path.splitext(name)[1].lower()

    # File type icon
    icon = "📄" if ext == ".pdf" else "📝"
    type_label = "PDF Document" if ext == ".pdf" else "Word Document"
    status_color = "#22c55e" if corruption_ok else "#ef4444"
    status_text = "Valid" if corruption_ok else "Corrupted"

    st.markdown(f"""
    <div style="
        background: #ffffff;
        border: 1.5px solid #bae6fd;
        border-radius: 12px;
        padding: 1.2rem 1.5rem;
        margin: 1rem 0;
    ">
        <div style="display:flex; align-items:center; gap:14px; margin-bottom:12px;">
            <span style="font-size:2.2rem;">{icon}</span>
            <div>
                <div style="font-size:1.05rem; font-weight:600; color: #0f2748;">
                    {name}
                </div>
                <div style="font-size:0.82rem; color: #6b7280;">
                    {type_label}
                </div>
            </div>
        </div>
        <div style="display:flex; gap:24px; flex-wrap:wrap;">
            <div>
                <span style="color: #6b7280; font-size:0.78rem; text-transform:uppercase;
                            letter-spacing:0.5px;">Size</span><br/>
                <span style="color: #0f2748; font-weight:600;">{format_file_size(size)}</span>
            </div>
            <div>
                <span style="color: #6b7280; font-size:0.78rem; text-transform:uppercase;
                            letter-spacing:0.5px;">Format</span><br/>
                <span style="color: #0f2748; font-weight:600;">{ext.upper().strip('.')}</span>
            </div>
            <div>
                <span style="color: #6b7280; font-size:0.78rem; text-transform:uppercase;
                            letter-spacing:0.5px;">Integrity</span><br/>
                <span style="color:{status_color}; font-weight:600;">{status_text}</span>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)


# ===========================================================================
# Helper: Render Current Resume Info
# ===========================================================================

def _render_current_resume(resume_path: str) -> None:
    """Show the currently stored resume with a delete option."""
    if not resume_path or not os.path.exists(resume_path):
        return

    filename = os.path.basename(resume_path)
    file_size = os.path.getsize(resume_path)

    st.markdown(f"""
    <div style="
        background: linear-gradient(135deg, #f0f9ff, #eff6ff);
        border: 1.5px solid #bae6fd;
        border-radius: 12px;
        padding: 1.2rem 1.5rem;
        margin-bottom: 1rem;
    ">
        <div style="display:flex; justify-content:space-between; align-items:center;">
            <div>
                <div style="font-size:0.78rem; color: #6b7280; text-transform:uppercase;
                            letter-spacing:0.5px; margin-bottom:4px;">
                    Current Resume
                </div>
                <div style="font-size:1rem; font-weight:600; color:#22c55e;">
                    &#10003; {filename}
                </div>
                <div style="font-size:0.82rem; color: #6b7280; margin-top:2px;">
                    {format_file_size(file_size)}
                </div>
            </div>
            <div style="font-size:2rem;">&#128196;</div>
        </div>
    </div>
    """, unsafe_allow_html=True)


# ===========================================================================
# Helper: Render Parse Results
# ===========================================================================

def _render_parse_results(text: str, metadata: dict) -> None:
    """Show parsing results with extracted text preview and stats."""
    word_count = metadata.get("word_count", 0)
    char_count = metadata.get("char_count", 0)
    fmt = metadata.get("format", "Unknown")

    # Stats row
    stat_items = [
        ("Words", str(word_count)),
        ("Characters", str(char_count)),
        ("Format", fmt),
    ]

    if "page_count" in metadata:
        stat_items.insert(0, ("Pages", str(metadata["page_count"])))
    if "paragraph_count" in metadata:
        stat_items.insert(0, ("Paragraphs", str(metadata["paragraph_count"])))
    if "table_count" in metadata and metadata["table_count"] > 0:
        stat_items.append(("Tables", str(metadata["table_count"])))

    cols = st.columns(len(stat_items))
    for col, (label, value) in zip(cols, stat_items):
        col.metric(label, value)

    # Text preview
    if text:
        st.markdown("#### Extracted Text Preview")
        preview = truncate_text(text, max_length=1500)
        st.text_area(
            "Resume content (read-only preview)",
            value=preview,
            height=250,
            disabled=True,
            label_visibility="collapsed",
        )
    else:
        st.warning(
            "No text could be extracted. This may be a scanned/image-based PDF. "
            "Consider using a text-based resume format for better analysis results."
        )


# ===========================================================================
# Main Page
# ===========================================================================

def show():
    """Render the resume upload page."""

    # Auth guard
    if not is_logged_in():
        st.warning("Please log in to upload your resume.")
        return

    user_id = st.session_state.get("user_id")

    # ── Header Banner ─────────────────────────────────────────────
    st.markdown("""
    <div style="
        background: linear-gradient(135deg, #60a5fa 0%, #06b6d4 50%, #3b82f6 100%);
        padding: 2.2rem 1.5rem;
        border-radius: 14px;
        margin-bottom: 2rem;
        text-align: center;
        color: white;
        animation: fadeInUp 0.5s ease-out;
    ">
        <h1 style="font-size:2rem; font-weight:800; margin:0;">
            &#128196; Upload Resume
        </h1>
        <p style="font-size:1.05rem; opacity:0.9; margin-top:0.4rem;">
            Upload your resume in PDF or DOCX format for AI-powered analysis
        </p>
    </div>
    """, unsafe_allow_html=True)

    # ── Current Resume Section ────────────────────────────────────
    user_data = get_user_by_id(user_id)
    current_resume_path = user_data.get("resume_path") if user_data else None

    if current_resume_path and os.path.exists(current_resume_path):
        _render_current_resume(current_resume_path)

        # Delete button
        col_del1, col_del2, col_del3 = st.columns([1, 1, 1])
        with col_del2:
            if st.button("🗑️  Delete Current Resume", use_container_width=True, key="delete_resume"):
                success, msg = delete_resume_file(current_resume_path)
                if success:
                    update_user_resume_path(user_id, "")
                    st.session_state["resume_path"] = None
                    st.success("Resume deleted successfully.")
                    st.rerun()
                else:
                    st.error(msg)

        st.divider()

    # ── Upload Section ────────────────────────────────────────────
    col1, col2, col3 = st.columns([1, 3, 1])

    with col2:
        st.markdown("""
        <div style="
            background: #ffffff;
            border: 1.5px solid #bae6fd;
            border-radius: 14px;
            padding: 1.5rem 1.8rem;
            margin-bottom: 1rem;
        ">
            <h3 style="margin:0 0 0.3rem; color: #0f2748; font-size:1.15rem;">
                &#128228; Choose a File
            </h3>
            <p style="color: #6b7280; font-size:0.85rem; margin:0;">
                Supported: PDF, DOCX &bull; Max size: 5 MB
            </p>
        </div>
        """, unsafe_allow_html=True)

        uploaded_file = st.file_uploader(
            "Upload your resume",
            type=["pdf", "docx"],
            help="Supported formats: PDF (.pdf) and Word (.docx). Maximum file size: 5 MB.",
            key="resume_uploader",
            label_visibility="collapsed",
        )

        if uploaded_file is not None:
            # ── Step 1: Validate file type and size ───────────────
            is_valid, error_msg = validate_file(uploaded_file)

            if not is_valid:
                st.error(f"**Validation Failed:** {error_msg}")
                return

            # ── Step 2: Check for file corruption ─────────────────
            with st.spinner("Checking file integrity..."):
                corruption_ok, corruption_msg = check_file_corruption(uploaded_file)

            # Show file details card
            _render_file_details(uploaded_file, corruption_ok)

            if not corruption_ok:
                st.error(f"**Corrupted File:** {corruption_msg}")
                st.info("Please upload a valid, uncorrupted resume file.")
                return

            st.success("File is valid and not corrupted!")

            # ── Step 3: Upload & Parse Button ─────────────────────
            re_upload_label = "🔄  Re-upload & Replace" if current_resume_path else "🚀  Upload & Parse Resume"

            if st.button(re_upload_label, use_container_width=True, key="do_upload"):
                # Save file to filesystem
                with st.spinner("Saving resume..."):
                    save_ok, file_path, save_msg = save_resume_file(user_id, uploaded_file)

                if not save_ok:
                    st.error(f"**Save Failed:** {save_msg}")
                    return

                # Parse the resume
                with st.spinner("Extracting text from resume..."):
                    extracted_text, metadata = extract_resume_text(uploaded_file)

                # Store results in session for use by analysis page
                st.session_state["resume_path"] = file_path
                st.session_state["extracted_text"] = extracted_text
                st.session_state["resume_metadata"] = metadata

                # ── Success ───────────────────────────────────────
                st.markdown(f"""
                <div style="
                    background: linear-gradient(135deg, #059669 0%, #10b981 100%);
                    color: white;
                    padding: 1.2rem 1.5rem;
                    border-radius: 12px;
                    margin: 1rem 0;
                    text-align: center;
                ">
                    <div style="font-size:2rem; margin-bottom:0.3rem;">&#127881;</div>
                    <div style="font-size:1.1rem; font-weight:700;">
                        {save_msg}
                    </div>
                    <div style="font-size:0.85rem; opacity:0.9; margin-top:0.3rem;">
                        Saved as: {os.path.basename(file_path)}
                    </div>
                </div>
                """, unsafe_allow_html=True)

                # Show parsed results
                st.divider()
                st.subheader("Parsing Results")
                _render_parse_results(extracted_text, metadata)

                # Navigation to analysis
                st.divider()
                col_nav1, col_nav2, col_nav3 = st.columns([1, 2, 1])
                with col_nav2:
                    if st.button("🧠  Analyze This Resume", use_container_width=True, key="go_analysis"):
                        st.session_state.current_page = "analysis"
                        st.rerun()

        else:
            # No file selected — show helpful instructions
            st.markdown("""
            <div style="
                background: #f0f9ff;
                border: 2px dashed #334155;
                border-radius: 12px;
                padding: 2.5rem 1.5rem;
                text-align: center;
                margin: 1rem 0;
            ">
                <div style="font-size:3rem; margin-bottom:0.8rem; opacity:0.6;">&#128194;</div>
                <div style="color: #6b7280; font-size:1rem; font-weight:500;">
                    Drag and drop your resume here
                </div>
                <div style="color: #6b7280; font-size:0.85rem; margin-top:0.5rem;">
                    or click "Browse files" above
                </div>
                <div style="
                    display:flex; justify-content:center; gap:16px;
                    margin-top:1.2rem; flex-wrap:wrap;
                ">
                    <span style="
                        background: #ffffff; color: #6b7280; padding:6px 14px;
                        border-radius:20px; font-size:0.8rem; border: 1.5px solid #bae6fd;
                    ">&#128196; PDF</span>
                    <span style="
                        background: #ffffff; color: #6b7280; padding:6px 14px;
                        border-radius:20px; font-size:0.8rem; border: 1.5px solid #bae6fd;
                    ">&#128221; DOCX</span>
                    <span style="
                        background: #ffffff; color: #6b7280; padding:6px 14px;
                        border-radius:20px; font-size:0.8rem; border: 1.5px solid #bae6fd;
                    ">Max 5 MB</span>
                </div>
            </div>
            """, unsafe_allow_html=True)

    # ── Tips Section ──────────────────────────────────────────────
    st.divider()

    st.markdown("""
    <div style="
        background: #ffffff;
        border: 1.5px solid #bae6fd;
        border-radius: 12px;
        padding: 1.5rem;
    ">
        <h4 style="color: #0f2748; margin:0 0 0.8rem;">&#128161; Tips for Best Results</h4>
        <ul style="color: #6b7280; font-size:0.9rem; margin:0; padding-left:1.2rem; line-height:1.8;">
            <li>Use a <strong>text-based</strong> PDF or DOCX — scanned images won't extract well</li>
            <li>Include clear <strong>section headings</strong> (Education, Experience, Skills)</li>
            <li>Use <strong>standard fonts</strong> for better text extraction accuracy</li>
            <li>Keep your resume to <strong>1-2 pages</strong> for optimal AI analysis</li>
            <li>Uploading a new file <strong>replaces</strong> your previous resume automatically</li>
        </ul>
    </div>
    """, unsafe_allow_html=True)

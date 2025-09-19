import streamlit as st
import pandas as pd
import io
import json
from datetime import datetime
import numpy as np
import time
import random
import os
import re

# --- Helper Functions for File Conversion ---

def df_to_excel_bytes(df: pd.DataFrame):
    """
    Converts a DataFrame to Excel bytes.
    Returns a dictionary with content, extension, and MIME type.
    """
    excel_buffer = io.BytesIO()
    df.to_excel(excel_buffer, index=False, sheet_name='Processed_Data')
    return {
        "content_bytes": excel_buffer.getvalue(),
        "file_extension": ".xlsx",
        "mime_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    }

def df_to_csv_bytes(df: pd.DataFrame):
    """Convert DataFrame to CSV bytes"""
    csv_buffer = io.StringIO()
    df.to_csv(csv_buffer, index=False)
    return csv_buffer.getvalue().encode('utf-8')

def parse_combined_output_to_df(file_path: str) -> pd.DataFrame:
    """Parse combined_output.txt into a DataFrame with columns [filename, text]."""
    if not os.path.exists(file_path):
        return pd.DataFrame(columns=["filename", "text"])

    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Regex to capture blocks like: --- filename.pdf ---\n<text>\n
    pattern = r"--- (.*?) ---\n(.*?)(?=(--- .*? ---\n)|\Z)"
    matches = re.findall(pattern, content, flags=re.S)

    rows = []
    for m in matches:
        filename = m[0].strip()
        text = m[1].strip()
        rows.append({"filename": filename, "text": text})

    return pd.DataFrame(rows)

# --- Backend Simulation (Your Original Logic) ---

def process_single_file(uploaded_file):
    """
    Process a single PDF file using the PDF summarizer logic.
    Returns the processed data in Excel format.
    """
    try:
        # ensure archive package can be imported when running from streamlit
        import sys
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        if repo_root not in sys.path:
            sys.path.insert(0, repo_root)

        from archive.pdf_extractor import process_pdfs_in_directory
        from archive.summerizer import metadata_extraction

        # Save the uploaded file to the archive/data folder
        save_dir = os.path.abspath(os.path.join(repo_root, "archive", "data"))
        os.makedirs(save_dir, exist_ok=True)
        temp_file_path = os.path.join(save_dir, uploaded_file.name)
        with open(temp_file_path, "wb") as f:
            f.write(uploaded_file.getvalue())

        # Extract text for the single uploaded PDF
        from archive.pdf_extractor import process_single_pdf
        combined_text = process_single_pdf(temp_file_path)

        # Extract metadata using the summarizer
        metadata = metadata_extraction(combined_text, model_name="gpt-4o-mini")

        # metadata_extraction returns a dict-like object; normalize access for all schema fields
        def _get(k):
            return metadata.get(k) if isinstance(metadata, dict) else getattr(metadata, k, None)

        title = _get("title")
        dates = _get("dates")
        extent = _get("extent_and_medium")
        creators = _get("name_of_creators")
        scope = _get("scope_and_content")
        summary_field = _get("summary") or scope
        language = _get("language_scripts_of_material")
        dates_desc = _get("dates_of_descriptions")
        entities = _get("entities_mentionesd")

        # Convert metadata to DataFrame matching ArchivalMetadata + Summary
        processed_data = {
            'Document_Name': uploaded_file.name,
            'Title': title,
            'Dates': dates,
            'Extent_and_Medium': extent,
            'Creator': creators,
            'Scope_and_Content': scope,
            'Summary': summary_field,
            'Language': language,
            'Dates_of_Descriptions': dates_desc,
            'Entities_Mentioned': entities,
            'Date_Processed': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        }
        df = pd.DataFrame([processed_data])

        # Convert to Excel format for consistent backend output
        file_data = df_to_excel_bytes(df)

        return {
            "dataframe_preview": df,
            "content_bytes": file_data["content_bytes"],
            "file_extension": file_data["file_extension"],
            "mime_type": file_data["mime_type"]
        }
    except Exception as e:
        # If file reading fails, create error DataFrame
        error_data = {
            'Document_Name': uploaded_file.name,
            'Error': f'Could not process file: {str(e)}',
            'File_Type': uploaded_file.type if uploaded_file.type else 'unknown',
            'Date_Processed': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'Status': 'Failed'
        }
        error_df = pd.DataFrame([error_data])
        file_data = df_to_excel_bytes(error_df)
        
        return {
            "dataframe_preview": error_df,
            "content_bytes": file_data["content_bytes"],
            "file_extension": file_data["file_extension"],
            "mime_type": file_data["mime_type"]
        }

def compare_dataframes(df1, df2, df1_name="File 1", df2_name="File 2"):
    """Compares two dataframes and returns a results dictionary."""
    if df1.empty or df2.empty:
        return {'error': 'One or both DataFrames are empty.'}
    
    comparison_results = {
        'summary': {
            'df1_name': df1_name,
            'df2_name': df2_name,
            'shape_match': df1.shape == df2.shape
        },
        'columns': {
            'common_columns': list(set(df1.columns) & set(df2.columns))
        }
    }
    return comparison_results

# --- Main Streamlit App ---

def main():
    # Initialize session state
    if 'processed_data' not in st.session_state:
        st.session_state.processed_data = {}
    if 'selected_file' not in st.session_state:
        st.session_state.selected_file = None
    if 'compare_mode' not in st.session_state:
        st.session_state.compare_mode = False

    # --- Sidebar ---
    with st.sidebar:
        st.title("⚙️ Document Processor")
        
        st.header("1. Upload Documents")
        uploaded_documents = st.file_uploader(
            "Choose documents...", 
            accept_multiple_files=True,
            help="Upload any document - will process and return Excel format"
        )

        # Save uploaded files to /Users/pavankumartaddi/Desktop/DEEP_RECALL/archive/data
        save_dir = "/Users/pavankumartaddi/Desktop/DEEP_RECALL/archive/data"
        os.makedirs(save_dir, exist_ok=True)
        if uploaded_documents:
            for doc in uploaded_documents:
                file_path = os.path.join(save_dir, doc.name)
                with open(file_path, "wb") as f:
                    f.write(doc.getvalue())
        
        if st.button("🚀 Process Documents", type="primary", use_container_width=True, disabled=not uploaded_documents):
            st.session_state.processed_data.clear()
            st.session_state.selected_file = None
            st.session_state.compare_mode = False
            
            progress_bar = st.progress(0, "Starting processing...")
            for i, doc in enumerate(uploaded_documents):
                progress_bar.progress((i + 1) / len(uploaded_documents), f"Processing: {doc.name}")
                try:
                    st.session_state.processed_data[doc.name] = process_single_file(doc)
                except Exception as e:
                    st.error(f"Failed to process {doc.name}: {e}")
            progress_bar.empty()
            st.success("✅ Processing complete.")

        st.markdown("---")
        
        if st.session_state.processed_data:
            st.header("2. View & Download")
            for filename, data in st.session_state.processed_data.items():
                col1, col2 = st.columns([0.8, 0.2])
                with col1:
                    if st.button(f"📄 {filename}", key=f"view_{filename}", use_container_width=True):
                        st.session_state.selected_file = filename
                        st.session_state.compare_mode = False
                with col2:
                    file_basename = filename.rsplit('.', 1)[0]
                    st.download_button(
                        label="📥",
                        data=data["content_bytes"],
                        file_name=f"processed_{file_basename}.xlsx",
                        mime=data["mime_type"],
                        key=f"dl_{filename}",
                        help="Download Excel file"
                    )

    # --- Main Content Area - Only Show Excel Content ---
    st.header("Deep Recall")

    # Enhanced CSS with more specific selectors for text color
    st.markdown(
    """
    <style>
    /* Make the entire table container full width */
    .stDataFrame {
        width: 100% !important;
    }
    
    /* Light header background with dark text */
    .stDataFrame thead tr th {
        background-color: #f5f5f5 !important; /* light gray */
        border-bottom: 2px solid #ccc !important;
    }
    
    .stDataFrame thead tr th span {
        color: #222222 !important;  /* dark text */
        font-weight: bold !important;
        font-size: 15px !important;
    }
    
    /* Darker cell text for contrast */
    .stDataFrame tbody tr td {
        color: #111111 !important;  /* very dark text */
        font-size: 14px !important;
        padding: 8px !important;
        border-bottom: 1px solid #ddd !important;
    }
    
    /* Alternate row coloring */
    .stDataFrame tbody tr:nth-child(even) {
        background-color: #fafafa !important; /* very light gray */
    }
    
    .stDataFrame tbody tr:nth-child(odd) {
        background-color: #ffffff !important; /* white */
    }
    
    /* Hover effect */
    .stDataFrame tbody tr:hover {
        background-color: #eef6ff !important; /* soft blue hover */
    }
    
    /* Neat table spacing */
    .stDataFrame {
        border-collapse: collapse !important;
        border-spacing: 0 !important;
    }
    </style>
    """,
    unsafe_allow_html=True
)



    if not st.session_state.processed_data:
        st.info("👋 Welcome! Please upload and process documents using the sidebar.")
    else:
        if st.session_state.selected_file:
            selected_data = st.session_state.processed_data[st.session_state.selected_file]
            selected_df = selected_data['dataframe_preview']

            st.subheader(f"📊 Excel File: {st.session_state.selected_file}")
            st.dataframe(
                selected_df,
                use_container_width=True,  # Stretch full width
                height=1000                 # Increase visible height
            )
        else:
            st.info("👈 Select a processed file from the sidebar to view the Excel content.")

    # Additionally, always show the combined_output.txt as CSV if it exists
    combined_path = os.path.join("..", "archive", "data", "combined_output.txt")
    # normalize path relative to this file
    combined_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "archive", "data", "combined_output.txt"))
    combined_df = parse_combined_output_to_df(combined_path)
    if not combined_df.empty:
        st.markdown("---")
        st.subheader("Combined Extraction Output (from combined_output.txt)")
        st.dataframe(combined_df[['filename', 'text']], use_container_width=True, height=600)
        csv_bytes = df_to_csv_bytes(combined_df)
        st.download_button("Download combined CSV", data=csv_bytes, file_name="combined_output.csv", mime="text/csv")


# Set page config and run main function
st.set_page_config(page_title="Document Processor", page_icon="📄", layout="wide")

if __name__ == "__main__":
    main()
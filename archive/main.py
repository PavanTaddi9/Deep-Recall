import streamlit as st
import pandas as pd
import io
import json
from datetime import datetime
import numpy as np
import time
import random
import os

# --- Helper Functions for File Conversion ---

def df_to_excel_bytes(df: pd.DataFrame):
    """
    Converts a DataFrame to Excel bytes.
    Returns a dictionary with content, extension, and MIME type.
    """
    excel_buffer = io.BytesIO()
    # Use a single sheet name for the combined report
    df.to_excel(excel_buffer, index=False, sheet_name='Combined_Processed_Data')
    return {
        "content_bytes": excel_buffer.getvalue(),
        "file_extension": ".xlsx",
        "mime_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    }

# --- Backend Simulation (Your Original Logic) ---

def process_single_file(uploaded_file):
    """
    Process a single PDF file using the PDF summarizer logic.
    This function now returns only the DataFrame part of the result.
    The conversion to Excel will happen once, after all files are processed.
    """
    try:
        # ensure archive package can be imported when running from streamlit
        import sys
        # Note: Adjust this path if your script's location relative to 'archive' changes.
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

        def _get(k):
            return metadata.get(k) if isinstance(metadata, dict) else getattr(metadata, k, None)

        # Convert metadata to DataFrame matching ArchivalMetadata + Summary
        processed_data = {
            'Document_Name': uploaded_file.name,
            'Title': _get("title"),
            'Dates': _get("dates"),
            'Extent_and_Medium': _get("extent_and_medium"),
            'Creator': _get("name_of_creators"),
            'Scope_and_Content': _get("scope_and_content"),
            'Summary': _get("summary") or _get("scope_and_content"),
            'Language': _get("language_scripts_of_material"),
            'Dates_of_Descriptions': _get("dates_of_descriptions"),
            'Entities_Mentioned': _get("entities_mentionesd"),
            'Date_Processed': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'Status': 'Success' # Add a status column
        }
        return pd.DataFrame([processed_data])

    except Exception as e:
        # If file reading fails, create error DataFrame
        error_data = {
            'Document_Name': uploaded_file.name,
            'Error': f'Could not process file: {str(e)}',
            'File_Type': uploaded_file.type if uploaded_file.type else 'unknown',
            'Date_Processed': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'Status': 'Failed'
        }
        # Ensure all columns exist to allow successful concatenation
        all_cols = ['Document_Name', 'Title', 'Dates', 'Extent_and_Medium', 'Creator', 
                    'Scope_and_Content', 'Summary', 'Language', 'Dates_of_Descriptions', 
                    'Entities_Mentioned', 'Date_Processed', 'Status', 'Error', 'File_Type']
        error_df = pd.DataFrame([error_data])
        # Add missing columns with None
        for col in all_cols:
            if col not in error_df.columns:
                error_df[col] = None
        return error_df


# --- Main Streamlit App ---

def main():
    # Initialize session state for the combined result
    if 'processed_result' not in st.session_state:
        st.session_state.processed_result = None

    # --- Sidebar ---
    with st.sidebar:
        st.title("⚙️ Document Processor")
        
        st.header("1. Upload Documents")
        uploaded_documents = st.file_uploader(
            "Choose documents...", 
            accept_multiple_files=True,
            help="Upload documents to process them into a single combined Excel report."
        )
        
        # This part for saving files locally can remain if needed for your backend
        if uploaded_documents:
            save_dir = "/Users/pavankumartaddi/Desktop/DEEP_RECALL/archive/data"
            os.makedirs(save_dir, exist_ok=True)
            for doc in uploaded_documents:
                file_path = os.path.join(save_dir, doc.name)
                with open(file_path, "wb") as f:
                    f.write(doc.getvalue())
        
        if st.button("🚀 Process Documents", type="primary", use_container_width=True, disabled=not uploaded_documents):
            # Clear previous results
            st.session_state.processed_result = None
            
            results_list = [] # List to hold individual DataFrames
            progress_bar = st.progress(0, "Starting processing...")

            for i, doc in enumerate(uploaded_documents):
                progress_text = f"Processing: {doc.name} ({i+1}/{len(uploaded_documents)})"
                progress_bar.progress((i + 1) / len(uploaded_documents), text=progress_text)
                try:
                    # Process file and append the resulting DataFrame to our list
                    df_row = process_single_file(doc)
                    results_list.append(df_row)
                except Exception as e:
                    st.error(f"A critical error occurred while processing {doc.name}: {e}")
            
            progress_bar.empty()

            # After the loop, combine all DataFrames if any were created
            if results_list:
                combined_df = pd.concat(results_list, ignore_index=True)
                
                # Convert the single, combined DataFrame to Excel bytes
                file_data = df_to_excel_bytes(combined_df)

                # Store the combined result in session state
                st.session_state.processed_result = {
                    "dataframe_preview": combined_df,
                    "content_bytes": file_data["content_bytes"],
                    "file_extension": file_data["file_extension"],
                    "mime_type": file_data["mime_type"]
                }
                st.success("✅ Processing complete! View the combined report on the right.")
                st.toast('Your combined report is ready! 🎉', icon='📄') # Completion message
            else:
                st.warning("No documents were processed successfully.")

        st.markdown("---")
        
        # Display a single download button for the combined report
        if st.session_state.processed_result:
            st.header("2. Download Report")
            result_data = st.session_state.processed_result
            st.download_button(
                label="📥 Download Combined Excel",
                data=result_data["content_bytes"],
                file_name=f"combined_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
                mime=result_data["mime_type"],
                key="dl_combined",
                use_container_width=True,
                help="Download the full report with one row per document."
            )

    # --- Main Content Area ---
    st.header("Deep Recall")
    
    # Apply custom CSS for styling the table
    st.markdown(
    """
    <style>
    .stDataFrame { width: 100% !important; }
    .stDataFrame thead tr th { background-color: #f5f5f5 !important; border-bottom: 2px solid #ccc !important; }
    .stDataFrame thead tr th span { color: #222222 !important; font-weight: bold !important; font-size: 15px !important; }
    .stDataFrame tbody tr td { color: #111111 !important; font-size: 14px !important; padding: 8px !important; border-bottom: 1px solid #ddd !important; }
    .stDataFrame tbody tr:nth-child(even) { background-color: #fafafa !important; }
    .stDataFrame tbody tr:nth-child(odd) { background-color: #ffffff !important; }
    .stDataFrame tbody tr:hover { background-color: #eef6ff !important; }
    .stDataFrame { border-collapse: collapse !important; border-spacing: 0 !important; }
    </style>
    """, unsafe_allow_html=True)

    # Display the combined DataFrame if it exists
    if st.session_state.processed_result:
        combined_df = st.session_state.processed_result['dataframe_preview']
        st.subheader("📊 Combined Processed Data Report")
        st.dataframe(
            combined_df,
            use_container_width=True,
            height=1000 # You can adjust height as needed
        )
    else:
        st.info("👋 Welcome! Please upload and process documents using the sidebar to generate a combined report.")


# Set page config and run main function
st.set_page_config(page_title="Document Processor", page_icon="📄", layout="wide")

if __name__ == "__main__":
    main()
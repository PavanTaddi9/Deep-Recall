from pdf_extractor import process_pdfs_in_directory
from summerizer import metadata_extraction
model_name="gpt-4o-mini"
extracted_text=process_pdfs_in_directory("data")
print(extracted_text)
dir_summary={}
for item in extracted_text:
  metadata_extraction(item,model_name)

     
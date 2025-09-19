import os
import csv
import json
from dotenv import load_dotenv
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from pydantic import BaseModel, Field
from typing import List, Optional
import datetime

load_dotenv()

class Summary(BaseModel):
    summary: str

class ArchivalMetadata(BaseModel):
    # reference_code: Optional[str] = Field(None, description="Unique identifier for the archival unit.")
    title: str = Field(None, description="Name/title of the archival unit.")
    dates: Optional[str] = Field(None, description="Date or date range of the materials.")
    # level_of_description: Optional[str] = Field(None, description="Level (e.g., Fonds, Sub-fonds, Series, File, Item).")
    extent_and_medium: Optional[str] = Field(None, description="Volume and material type (e.g., 4 boxes, 2.5GB, photographs).")
    name_of_creators: Optional[str] = Field(None, description="Person(s), group(s), or organization(s) responsible for creation.")
    # administrative_biographical_history: Optional[str] = Field(None, description="Background of the creator.")
    # archival_history: Optional[str] = Field(None, description="Provenance and custody information.")
    # immediate_source_of_acquisition: Optional[str] = Field(None, description="How the material was acquired (e.g., donation, transfer).")
    scope_and_content: Optional[str] = Field(None, description="Summary of the content and subject matter.")
    # appraisal_destruction_scheduling: Optional[str] = Field(None, description="Info on appraisal decisions or destruction.")
    # accruals: Optional[str] = Field(None, description="Information about future additions.")
    # system_of_arrangement: Optional[str] = Field(None, description="How the materials are organized.")
    # conditions_governing_access: Optional[str] = Field(None, description="Access restrictions, if any.")
    # conditions_governing_reproduction: Optional[str] = Field(None, description="Restrictions on copying or publishing.")
    language_scripts_of_material: Optional[str] = Field(None, description="Languages and scripts used.")
    # physical_characteristics_technical_requirements: Optional[str] = Field(None, description="Details about formats and any special equipment needed.")
    # finding_aids: Optional[str] = Field(None, description="Availability of inventories or guides.")
    # existence_location_of_originals: Optional[str] = Field(None, description="Where original materials are stored.")
    # existence_location_of_copies: Optional[str] = Field(None, description="Availability of duplicates.")
    # related_units_of_description: Optional[str] = Field(None, description="References to related materials.")
    # publication_note: Optional[str] = Field(None, description="References to published works based on the materials.")
    # notes: Optional[str] = Field(None, description="Additional information that doesn't fit other categories.")
    # archivists_note: Optional[str] = Field(None, description="Who prepared the description and when.")
    # rules_or_conventions: Optional[str] = Field(None, description="Standards followed for the description.")
    dates_of_descriptions: Optional[str] = Field(None, description="When the descriptions were created or revised.")
    entities_mentionesd: Optional[List[str]] = Field(None, description="List of persons names,nouns etc. mentioned in the text.")
    



def metadata_extraction(extracted_data, model_name=None):
    metadata_parser = JsonOutputParser(pydantic_object=ArchivalMetadata)
    llm = ChatOpenAI(
    model=model_name,
    temperature=0.7,
    openai_api_key=os.getenv("OPENAI_API_KEY")
    )
    
    metadata_prompt = ChatPromptTemplate.from_messages([
        ("system", """
            You are a professional archivist extracting metadata from documents according to archival description standards.

**Instructions**:
- Analyze the document text to identify and extract relevant archival metadata fields
- Apply professional archival practices and use appropriate terminology
- Extract information that is clearly present or can be reasonably inferred from context
- Use standard archival levels of description (Fonds, Series, File, Item, etc.)

Extract comprehensive metadata that supports effective archival management and research access.

{format_instructions}
        """),
        ("user", "Please analyze the following document and extract archival metadata:\n\n{text}")
    ])
    
    metadata_chain = metadata_prompt | llm | metadata_parser
    
    metadata_result = metadata_chain.invoke({
        "text": extracted_data,
        "format_instructions": metadata_parser.get_format_instructions()
    })
    
    summary = generate_summary(extracted_data)
    metadata_result["summary"] = summary
    
    json_to_csv(metadata_result, "metadata1.csv")
    return metadata_result

def generate_summary(text):
    llm = ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0.7,
    openai_api_key=os.getenv("OPENAI_API_KEY")
    )
    summary_parser = JsonOutputParser(pydantic_object=Summary)
    
    summary_prompt = ChatPromptTemplate.from_messages([
        ("system", """
            You are a professional archivist creating content summaries for archival materials.

**Instructions**:
- Generate clear, concise summaries suitable for archival finding aids.
{format_instructions}
        """),
        ("user", "Create a professional summary for the following archival material:\n\n{text}")
    ])
    
    summary_chain = summary_prompt | llm | summary_parser
    
    result = summary_chain.invoke({
        "text": text,
        "format_instructions": summary_parser.get_format_instructions()
    })
    
    return result["summary"]

def json_to_csv(json_data, csv_filename):
    file_exists = os.path.isfile(csv_filename)
    with open(csv_filename, mode='a', newline='', encoding='utf-8') as file:
        fieldnames = [key.upper() for key in json_data.keys()]
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()
        writer.writerow({key.upper(): value for key, value in json_data.items()})
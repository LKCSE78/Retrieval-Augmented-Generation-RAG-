from pathlib import Path
#project root directory
base_dir=Path(__file__).resolve().parent

#document directories
raw_data_dir=base_dir/"data"/"raw"
processed_data_dir=base_dir/"data"/"processed"

#vector databse directory
vectorstore_dir=base_dir/"vectorstore"

#rag_configuration
chunk_size=500
chunk_overlap=100

#embedding model
embedding_model=(
  "sentence-tranformers/all-MiniLM-L6-v2"
)

#llm configuration

llm_model="llama3.1:8b"


from pathlib import Path
from ingest import ingest_pdf, get_vectorstore

class LocalUploadedFile:
    def __init__(self, path):
        self.path = Path(path)
        self.name = self.path.name

    def getvalue(self):
        return self.path.read_bytes()

# Replace with the path to your test PDF
pdf = LocalUploadedFile("test.pdf")

# Run ingestion
result = ingest_pdf(pdf)
print(result)

# Verify the stored chunks
vectorstore = get_vectorstore()
print("Total stored chunks:", vectorstore._collection.count())

# GB Tourism AI Guide

A Retrieval-Augmented Generation (RAG) chatbot that helps travellers plan
trips to **Gilgit-Baltistan, Pakistan** — Skardu, Hunza, Gilgit, Khaplu,
Shigar, Deosai, Fairy Meadows and more. Ask about places, routes, best
seasons, itineraries, budgets and travel tips, and get grounded answers
with sources instead of guesswork.

**Live demo:** https://gb-tourism-ai-guide.streamlit.app/

## Features

- Answers travel questions from a curated knowledge base built from the
  official Gilgit-Baltistan tourism website
  ([visitgilgitbaltistan.gov.pk](https://visitgilgitbaltistan.gov.pk/))
  and Wikipedia destination guides
- Covers destinations, districts, lakes, forts, national parks, roads
  (Karakoram Highway, Babusar Pass, Khunjerab Pass), seasons, sample
  itineraries, packing, altitude and safety guidance
- Honest by design: it does not invent current hotel prices, flight
  schedules or live road conditions — it gives general guidance and tells
  you to verify the latest details before travelling
- Suggested questions, source links with every answer, and a premium
  dark navy + gold Streamlit interface

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python |
| Interface | Streamlit |
| Embeddings | BAAI/bge-m3 (1024-dim, normalized) |
| Vector search | FAISS (IndexFlatIP) |
| Generation | Groq LLM (`openai/gpt-oss-120b`) |
| Scraping | Requests + BeautifulSoup |

## Architecture

```
Official GB tourism site ─┐
Wikipedia destination ────┼─> build_index.py ─> clean + chunk (~900 chars)
guides + guidance notes ──┘        │
                                   v
                        BGE-M3 embeddings ─> index.faiss + metadata.json
                                   │
User question ─> retriever.py (FAISS top-5) ─> answer_generator.py
(Groq LLM, grounded prompt) ─> answer with sources ─> Streamlit app.py
```

## Project Structure

```
app.py               Streamlit UI (dark navy + gold premium layout)
rag_pipeline.py      Retrieval + generation orchestration
retriever.py         FAISS search over the committed index
answer_generator.py  Groq LLM grounded answer generation
build_index.py       Rebuilds the knowledge base from public sources
index.faiss          Committed FAISS vector index
metadata.json        Chunk text, titles and source URLs
requirements.txt     Python dependencies
```

## Setup

```bash
git clone https://github.com/syadabrar985-ship-it/gb-tourism-ai-guide.git
cd gb-tourism-ai-guide
pip install -r requirements.txt
```

Add your Groq API key (never commit it):

```toml
# .streamlit/secrets.toml
GROQ_API_KEY = "your-groq-api-key"
```

Run the app:

```bash
streamlit run app.py
```

Rebuild the knowledge base from sources (optional):

```bash
python build_index.py
```

## Author

**Syed Abrar Hussain Shah** — Aspiring AI Engineer, Skardu, Gilgit-Baltistan

- GitHub: https://github.com/syadabrar985-ship-it
- LinkedIn: https://www.linkedin.com/in/syed-abrar-hussain-shah-335345417/
- Hugging Face: https://huggingface.co/453gdgw

Part of a Gilgit-Baltistan AI series:
[GB Government RAG Chatbot](https://gb-government-rag-chatbot.streamlit.app/) ·
[UOBS RAG Chatbot](https://uobs-rag-chatbot-dveggtdaccv8exbq3hzzl6.streamlit.app/) ·
[AbrarAI](https://abrarai-mgykzcmjykezpof7ysaemf.streamlit.app/)

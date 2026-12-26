# DoxMind AI walkthrough (personal notes)

## 1. Ek line mein
"User documents upload karta hai, aur app sirf unhi se jawab deti hai, source ke saath. Jawab na mile to I don't know."

## 2. RAG flow
RAG = Retrieval Augmented Generation. LLM ko poora document yaad karwane ke bajaye, sawaal se
jude hue tukde dhoondh kar usko dete hain.

**Upload** (`main.py` -> `store.py` -> `ingest.py`)
1. File ka SHA-256 hash nikalta hai. Same content pehle se hai to skip.
2. PDF se page-wise text (pypdf), TXT se section-wise.
3. Text ke 800 character ke chunks, 150 overlap.
4. Har chunk ka embedding (MiniLM, 384 numbers).
5. Chroma mein chunk + embedding + metadata (filename, page/section, hash).

**Question** (`rag.py`)
1. History hai to LLM sawaal ko standalone banata hai ("them" -> "annual leave days").
2. Us sawaal ka embedding, Chroma se cosine distance par top 6 chunks.
3. LLM ko numbered passages milte hain; woh JSON deta hai: found, answer, passage id + quote.
4. Server check karta hai ki quote sach mein us passage mein hai.
5. Filename/page Chroma metadata se aata hai, LLM se nahi.
6. Koi verified source nahi -> "I don't know."

## 3. Har decision ka reason
| Decision | Kyun | Trade-off |
|---|---|---|
| FastAPI + Streamlit alag | UI aur logic alag, API akele test ho sakti hai, FastAPI bonus | Do processes chalane padte hain |
| Plain Python, no LangChain | Flow chhota hai, har line samjha sakta hoon | Kuch cheezein khud likhni padi |
| ChromaDB | Local, free, disk par save, metadata support | Bade scale ke liye Qdrant jaisa server better |
| all-MiniLM-L6-v2 | Chhota, free, CPU par chalta hai, data embedding ke liye bahar nahi jata | Mainly English; bade models zyada accurate ho sakte hain |
| Cosine distance | Text ka meaning direction se compare hota hai | - |
| 800 / 150 chunk | Model ka 256 token limit; overlap se boundary wali baat nahi katti | Bahut lambi baat do chunks mein bat sakti hai |
| Page/section cross nahi | Citation ek hi jagah point kare | Page break par sentence toot sakta hai |
| Top 6 | Recall achha, token kam | Kuch irrelevant chunks bhi aate hain |
| Groq gpt-oss-120b, temperature 0 | Free tier, fast, stable output | Rate limit, internet chahiye |
| Quote verification | Banaya hua source pakda jata hai | Misquote par sahi jawab bhi reject |
| Similarity threshold nahi | Sahi threshold data par depend karta hai, galat ho to sahi jawab kat jate hain | Har sawaal par LLM call |
| Stateless server | Simple, "New chat" = list khali | History har request mein jati hai |
| SHA-256 dedup | Rename hui same file bhi pakdi jati hai | 1 byte badla to naya content |

## 4. Hallucination rokne ke layers
Teen layers: strict prompt, quote verification, aur metadata se source. **Honest baat:** ye
hallucination ko kam karta hai, khatam nahi. Quote asli ho kar bhi jawab ko support na kare, ye possible hai.

## 5. 30 minute demo plan
Demo se pehle: backend aur UI chalu, `.env` mein key, model ek baar download ho chuka ho,
`chroma_data` delete karke fresh start, `TEST_CASES.md` padha hua.

| Time | Kya karna |
|---|---|
| 0-3 | Problem aur architecture (README ka diagram) |
| 3-6 | 3 files upload, dobara upload karke duplicate dikhao |
| 6-12 | Annual leave -> "Can I carry them over?" -> source expander; PDF khol kar page 4 verify |
| 12-14 | CEO book -> I don't know; New chat |
| 14-22 | Code: ingest.py -> store.py -> rag.py (sabse zyada time rag.py) |
| 22-24 | `pytest` aur TEST_CASES.md |
| 24-30 | Limitations khud batao, phir questions |

Rate limit aaye to bolo: "Free tier limit hai, ek minute mein retry hoga."

## 6. Interview Q&A
**RAG kyun, fine-tuning kyun nahi?** Documents badalte rehte hain; RAG mein upload karte hi use hote hain aur source dikha sakte hain.

**Embedding kya hai?** Text ka vector; milte-julte meaning wale text ke vectors paas hote hain.

**"I don't know" kaise ensure hota hai?** Database khali ho, LLM found=false de, ya quote verify na ho.

**Follow-up kaise chalta hai?** Pehle rewrite, phir search. "Can I carry them over?" ko seedha embed karenge to "them" ka matlab search ko nahi pata.

**Do LLM calls mehngi nahi?** History ho tabhi do. Cost aur latency badhti hai, retrieval behtar hota hai.

**Prompt injection?** Prompt kehta hai passages data hain. Ye guarantee nahi hai.

**Scale karoge to?** Qdrant/Chroma server, background ingestion queue, authentication, per-user collections.

**Accuracy kaise badhaoge?** Hybrid search (BM25 + vector), re-ranker, bada embedding model, aur bada evaluation set.

**Scanned PDF?** Error message aata hai; OCR (Tesseract) add kar sakte hain.

**Test cases ka limitation?** Sample docs chhote hain aur check keyword-based hai, isliye ye real-world accuracy saabit nahi karta.

**AI tools use kiye?** Sach batao: kahan help li aur tumne khud kya verify kiya.

## 7. Debugging scenarios
| Problem | Kahan dekhoge |
|---|---|
| Jawab document mein hai par "I don't know" | `rag.py` mein passages aur raw LLM reply print karo: retrieval fail, found=false, ya quote mismatch? |
| Galat chunk aa raha | Chunk size, TOP_K, `standalone_question` |
| 503 | `.env` mein key nahi; server restart |
| 429 | Groq rate limit; ek minute ruko |
| 502 | Galat key, model band, network, ya LLM ka bad JSON (message padho) |
| Upload fail | Backend terminal ka log |
| UI "disconnected" | Uvicorn chal raha hai? `API_URL` sahi hai? |

Live change ke liye ready raho: TOP_K / CHUNK_SIZE `config.py` mein. CHUNK_SIZE badalne ke baad
`chroma_data` delete karke dobara upload karo, warna duplicate samajh kar skip hoga.

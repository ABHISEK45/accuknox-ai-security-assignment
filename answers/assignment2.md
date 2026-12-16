# Assignment 2

## 1. Self-rating

A = can code independently, B = can code under supervision, C = little or no understanding.

Background: B.Tech in Information Technology (USICT, GGSIPU) with a minor in AI/ML. Relevant papers: Artificial Intelligence, Machine Learning, Supervised and Deep Learning, Unsupervised Learning, Probability and Statistics, Statistical Modelling and Data Analytics, Big Data Analytics.

| Area | Rating | Why |
|---|---|---|
| LLM | **A** | I build LLM apps on my own: tool-calling agents ([Ai-Sales-Agent](https://github.com/ABHISEK45/Ai-Sales-Agent)), RAG ([multimodal-rag-agent](https://github.com/ABHISEK45/multimodal-rag-agent)), structured output with validation ([review-insights-ai](https://github.com/ABHISEK45/review-insights-ai)). At Ethara.AI I wrote evaluation rubrics and test suites for LLM agent outputs. |
| AI | **B** | Studied Artificial Intelligence as a paper; comfortable with applied AI systems end to end. For research-level work (new architectures, training from scratch) I would need guidance. |
| ML | **B** | Studied Machine Learning and Unsupervised Learning as papers. I know the standard workflow (features, train/test split, metrics, overfitting) and have used scikit-learn for preprocessing and evaluation metrics, but I have not shipped a classical ML model to production. |
| Deep Learning | **B** | Studied Supervised and Deep Learning as a paper. I understand neural networks, backpropagation, embeddings and transformers, and have built an LSTM hate-speech classifier ([HS-classifier](https://github.com/ABHISEK45/HS-classifier)) and an XLM-RoBERTa emotion classifier (PyTorch), but I would need supervision to train or fine-tune models at scale. |

---

## 2. Key architectural components of an LLM chatbot

I describe a chatbot that answers questions over a company's own documents and can take a few actions (for example, open a support ticket). Security is designed in from the start, because a chatbot is a new attack surface: anything the user types, and anything the bot reads, can try to change its behaviour.

```mermaid
flowchart LR
    U[User / Client] --> GW[API Gateway<br/>auth, rate limit]
    GW --> IG[Input guardrails<br/>prompt-injection & PII checks]
    IG --> ORC[Orchestrator<br/>conversation logic]
    ORC <--> MEM[(Conversation memory)]
    ORC --> RET[Retriever]
    RET <--> VDB[(Vector DB<br/>+ metadata filters)]
    ORC --> LLM[LLM]
    ORC --> TOOLS[Tools / APIs<br/>least privilege, allow-list]
    LLM --> OG[Output guardrails<br/>leak, toxicity, grounding checks]
    OG --> U
    ORC -.-> OBS[Logging, tracing, evals]

    subgraph Offline ingestion
      DOCS[Documents] --> CH[Clean + chunk] --> EMB[Embedding model] --> VDB
    end
```

### The components

| # | Component | What it does | Security notes |
|---|---|---|---|
| 1 | **Client + API gateway** | Chat UI or API; the gateway handles login, sessions and rate limits. | Authenticate every request; rate-limit to stop abuse and cost attacks ("denial of wallet"). |
| 2 | **Input guardrails** | Checks the message before the model sees it. | Detect prompt-injection and jailbreak patterns, mask PII and secrets, cap input length. |
| 3 | **Orchestrator** | The core logic: builds the prompt, decides whether to retrieve, calls tools, loops until there is a final answer. Frameworks like LangChain or LangGraph help, but a small hand-written loop is often clearer. | Hard limits on tool-call rounds, tokens and time, so a confused or attacked agent cannot loop forever. |
| 4 | **System prompt** | The bot's role, rules and output format. | Never put secrets in it: assume it can leak. Keep untrusted text (user input, retrieved chunks) clearly separated from instructions. |
| 5 | **Ingestion pipeline (offline)** | Loads documents, cleans them, splits them into chunks (for example 500 to 1,000 tokens with overlap), embeds each chunk and stores vector + text + metadata. | Scan documents for hidden instructions before indexing (indirect prompt injection), and keep access tags (tenant, team, role) as metadata. |
| 6 | **Embedding model** | Turns text into vectors so similar meaning ends up close together. The same model must embed documents and queries. | Embeddings can leak information about the source text, so protect the vector store like the original data. |
| 7 | **Vector database + retriever** | Finds the top-k chunks closest to the question, often mixed with keyword search (hybrid) and a re-ranker for better precision. | Filter by the user's permissions **at query time**, so one customer can never retrieve another customer's chunks. |
| 8 | **LLM** | Writes the answer from the question, the retrieved context and the conversation history. Can be a hosted API (Gemini, GPT, Claude) or a self-hosted model (Llama, Mistral) when data must stay in-house. | Treat model output as untrusted input to the next step. |
| 9 | **Tools / function calling** | Lets the bot act: look up an order, create a ticket. The model only *proposes* a call; the application validates and runs it. | Allow-list of tools, strict argument schemas, least-privilege credentials, and human approval for risky actions. |
| 10 | **Memory** | Short-term: recent turns (trimmed or summarised to fit the context window). Long-term: saved user facts in a database. | Scope memory per user; never let one user's memory reach another session. |
| 11 | **Output guardrails** | Checks the answer before the user sees it. | Block leaked secrets, PII and system-prompt text; check that the answer is grounded in the retrieved sources; validate structured output (JSON schema). |
| 12 | **Observability and evaluation** | Logs prompts, retrieved chunks, tool calls, latency and cost; offline test sets and LLM-as-judge rubrics catch regressions before release. | Audit trail for incidents; red-team test sets (injection, jailbreak, data exfiltration) run in CI. |

### Request flow (high level)

1. User sends a message; the gateway authenticates and rate-limits it.
2. Input guardrails screen it.
3. The orchestrator embeds the question and retrieves the top chunks the user is allowed to see.
4. It builds the prompt: system rules + history + retrieved context (marked as data, not instructions) + question.
5. The LLM answers, or proposes a tool call; the orchestrator validates and runs the tool and feeds the result back (bounded number of rounds).
6. Output guardrails check the answer, then it is returned with source citations.
7. Everything is logged for monitoring and evaluation.

The main risks this design answers map to the [OWASP Top 10 for LLM Applications](https://genai.owasp.org/llm-top-10/): prompt injection, sensitive information disclosure, excessive agency (tools), system prompt leakage, vector and embedding weaknesses, and unbounded consumption.

---

## 3. Vector databases

### What they are

A vector database stores **embeddings**: lists of numbers (for example 768 or 1,536 of them) that a model produces so that texts, images or code with similar *meaning* get vectors that are close to each other. Its job is to answer one question fast: *"which stored vectors are nearest to this query vector?"*

- **Similarity:** usually cosine similarity, dot product or Euclidean distance.
- **Why not compare against everything?** Exact search over millions of vectors is too slow per query. Vector databases use **Approximate Nearest Neighbour (ANN)** indexes that trade a little accuracy (recall) for a big speed-up:
  - **HNSW**: a layered graph you walk greedily towards the query. Fast and accurate, uses more memory. The most common default.
  - **IVF**: clusters the vectors and only searches the nearest clusters.
  - **Product Quantization (PQ)**: compresses vectors to save memory, at some cost in accuracy.
- **What makes it a database, not just an index:** it also stores metadata with each vector and lets you filter on it (`tenant = "acme" AND type = "policy"`), supports inserts, updates and deletes, persistence, replication, access control and backups.

```mermaid
flowchart LR
    T[Text: 'Ignore previous instructions...'] --> E[Embedding model] --> V["[0.12, -0.48, 0.33, ...]"]
    V --> Q{Vector DB<br/>ANN search + metadata filter}
    Q --> R1[Nearest 1: known jailbreak #4521, score 0.93]
    Q --> R2[Nearest 2: known jailbreak #0877, score 0.89]
```

**Typical uses:** RAG for chatbots, semantic search, recommendations, duplicate detection, and (relevant for security) matching new inputs against known attack or malware patterns.

### Common options

| Option | Type | Good at | Watch out |
|---|---|---|---|
| **FAISS** | Library (Meta) | Very fast in-memory search, great for experiments (I used it in my RAG project) | Not a database: no metadata filtering, persistence or access control on its own |
| **Chroma** | Embedded / simple server | Easiest to start with | Less suited to large, multi-tenant production |
| **pgvector** | PostgreSQL extension | One database for relational and vector data; SQL joins, transactions, Postgres security | Fine up to millions of vectors; heavy vector workloads compete with OLTP traffic |
| **Qdrant** | Dedicated, open source (Rust) | Fast HNSW with strong payload (metadata) filtering, self-hostable, multi-tenancy | One more system to run |
| **Milvus** | Dedicated, distributed | Billions of vectors, GPU indexes | More moving parts to operate |
| **Weaviate** | Dedicated, open source | Built-in hybrid (keyword + vector) search, modules for embedding | Heavier setup |
| **Pinecone** | Fully managed SaaS | Zero operations, scales automatically | Data leaves your infrastructure; cost grows with usage |

### My choice for a hypothetical problem

**Problem I define:** a *prompt-injection detection layer* for a security company's customers. Every message sent to a customer's LLM app is compared, in real time, against a library of known prompt-injection and jailbreak attempts (and their paraphrases). If the message is very similar to a known attack, it is blocked or flagged. Requirements:

- around 5 million attack embeddings, growing every week as new attacks are found
- under 50 ms for the lookup, since it sits in front of every LLM call
- multi-tenant: a shared global attack library plus each customer's private patterns, which no other customer may see
- self-hosted, because customer prompts can contain sensitive data and some customers require on-premise or in-region deployment
- filters by attack category, severity, language and date added

**Choice: Qdrant.**

1. **Filtered search is the core need.** Every query is "nearest neighbours where `tenant in (global, this_customer)` and `severity >= medium`". Qdrant applies payload filters during the HNSW search instead of filtering afterwards, so results stay fast and complete even with strict filters.
2. **Self-hosting and data control.** It is open source and runs as a single container or a cluster, inside the customer's VPC or Kubernetes, so prompts never leave their environment. That rules out a SaaS-only option like Pinecone for this case.
3. **Latency at this scale.** 5 million vectors fit comfortably in HNSW on a modest cluster, and quantization can cut memory if the library grows.
4. **Live updates.** New attack patterns can be inserted continuously without rebuilding the index, which a plain FAISS index does not handle well.
5. **Access control.** API keys and per-collection or per-tenant isolation support the "customer A must never see customer B's patterns" rule.

**When I would choose differently:**

- If the library were small (say under 1 million vectors) and the company already runs PostgreSQL, **pgvector** is simpler: one less system, and the attack metadata can join directly with existing tables.
- For a quick prototype or offline research, **FAISS** or **Chroma** is enough.
- At billions of vectors, **Milvus** is built for that scale.

**Security of the vector database itself:** in this design the vector store is a security asset, so I would also guard against *poisoning* (an attacker inserting fake "benign" vectors near real attacks, so only reviewed and signed entries are added), *tenant leakage* (filters enforced server-side, not by the client), and *embedding inversion* (embeddings can reveal parts of the original text, so they are encrypted at rest and access-controlled like the raw data).

Similarity search alone also misses brand-new attacks, so in practice it would be one layer next to a classifier model and rule-based checks.

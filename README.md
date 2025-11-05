# PolicyPal 🛡️

Production-grade Full-Stack AI service for insurance Q&A and claims triage, powered by Azure OpenAI, LangGraph, and Cosmos DB.

## 🎯 Overview

PolicyPal demonstrates a complete enterprise-ready AI service with:

- **FastAPI** backend with async/await patterns
- **LangGraph** orchestration for intelligent routing (Q&A, Premium, Triage, Chat)
- **RAG** (Retrieval-Augmented Generation) over Cosmos DB vector store
- **Azure OpenAI** for embeddings and chat completions
- **SSE streaming** for real-time responses
- **Docker + Kubernetes** deployment to AKS
- **Azure APIM** for API management with rate limiting
- **GitHub Actions** CI/CD with OIDC authentication

## 📋 Tech Stack

| Component | Technology |
|-----------|-----------|
| **Runtime** | Python 3.11 |
| **API Framework** | FastAPI + Uvicorn |
| **AI Orchestration** | LangChain + LangGraph |
| **Vector Store** | Cosmos DB for MongoDB vCore |
| **LLM/Embeddings** | Azure OpenAI (GPT-4o-mini, text-embedding-3-large) |
| **Async I/O** | httpx, aiofiles, motor |
| **Container** | Docker (multi-stage) |
| **Orchestration** | Kubernetes (AKS) |
| **API Gateway** | Azure API Management |
| **CI/CD** | GitHub Actions (OIDC) |
| **Dev Tools** | ruff, black, pytest |

## 🏗️ Architecture

```
┌─────────────┐      ┌──────────┐      ┌─────────────┐
│   Client    │─────▶│   APIM   │─────▶│ AKS Ingress │
└─────────────┘      │(Rate Lmt)│      └─────────────┘
                     └──────────┘             │
                                              ▼
                                     ┌─────────────────┐
                                     │  PolicyPal Pod  │
                                     │  (FastAPI+SSE)  │
                                     └─────────────────┘
                                        │          │
                            ┌───────────┴──┐   ┌───┴──────────┐
                            ▼              ▼   ▼              ▼
                      ┌──────────┐   ┌────────────┐   ┌──────────┐
                      │ LangGraph│   │ Cosmos DB  │   │  Azure   │
                      │Orchestr. │   │(Mongo vCore│   │  OpenAI  │
                      └──────────┘   │  Vectors)  │   └──────────┘
                                     └────────────┘
```

### LangGraph Flow

```
User Query
    │
    ▼
┌──────────────┐
│ route_intent │
└──────┬───────┘
       │
   ┌───┴────┬────────┬─────────┐
   ▼        ▼        ▼         ▼
  QA    Premium   Triage    Chat
   │        │        │         │
retrieve  tool_p   tool_t     │
_chunks   remium   riage      │
   │        │        │         │
   └────────┴────────┴─────────┘
            ▼
       ┌─────────┐
       │call_llm │ (streaming)
       └─────────┘
            │
            ▼
         Response
```

## 📁 Repository Structure

```
policypal/
├── app/
│   ├── main.py              # FastAPI app, /chat (SSE), /ingest
│   ├── deps.py              # DI: AOAI, Cosmos, config
│   ├── auth.py              # APIM subscription key validation
│   ├── models/
│   │   └── schemas.py       # Pydantic DTOs
│   ├── graph/
│   │   ├── graph.py         # LangGraph state machine
│   │   └── nodes.py         # Nodes: route, retrieve, tools, llm
│   ├── rag/
│   │   ├── retriever.py     # Cosmos $vectorSearch
│   │   ├── ingest.py        # Document chunking + embedding
│   │   └── chunkers.py      # Text splitting
│   └── tools/
│       ├── premium.py       # Premium calculator
│       └── triage.py        # Claim risk scorer
├── infra/
│   ├── docker/
│   │   └── Dockerfile       # Production container
│   ├── k8s/
│   │   ├── deployment.yaml  # K8s deployment + config
│   │   ├── service.yaml     # ClusterIP service
│   │   ├── ingress.yaml     # NGINX ingress
│   │   └── hpa.yaml         # Horizontal autoscaler
│   └── apim/
│       └── policies.xml     # APIM rate limiting
├── .github/workflows/
│   └── ci_cd.yaml           # CI/CD pipeline (OIDC)
├── tests/
│   ├── test_intent_routing.py
│   ├── test_chunkers.py
│   ├── test_premium_tool.py
│   └── test_triage_tool.py
├── .env.example
├── requirements.txt
├── pyproject.toml           # ruff + black config
└── README.md
```

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- Azure subscription with:
  - Azure OpenAI resource (GPT-4o-mini + text-embedding-3-large)
  - Cosmos DB for MongoDB vCore with vector search enabled
  - (Optional) AKS cluster, ACR, APIM

### Local Development

1. **Clone and setup environment**

```bash
git clone https://github.com/your-org/policypal.git
cd policypal

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

2. **Configure environment**

```bash
cp .env.example .env
# Edit .env with your Azure credentials
```

Required variables:
```env
AOAI_ENDPOINT=https://your-aoai.openai.azure.com
AOAI_API_KEY=your-key
AOAI_CHAT_DEPLOYMENT=gpt-4o-mini
AOAI_EMBED_DEPLOYMENT=text-embedding-3-large

COSMOS_CONN_STR=mongodb://user:pass@host:port/?ssl=true&replicaSet=...
COSMOS_DB=policypal
COSMOS_COLL=chunks

AUTH_REQUIRED=false  # Set true for APIM key validation
```

3. **Run the service**

```bash
uvicorn app.main:app --reload --port 8080
```

Service runs at `http://localhost:8080`

### Testing the Chat Endpoint (SSE Streaming)

**Policy Q&A:**
```bash
curl -N -H "Accept: text/event-stream" \
  -H "Content-Type: application/json" \
  -X POST http://localhost:8080/chat \
  -d '{
    "prompt": "Where is the travel exclusion stated?",
    "tenant_id": "manu-demo",
    "filters": {"policy_type": "Life", "jurisdiction": "CA"}
  }'
```

**Premium Calculation:**
```bash
curl -N -H "Accept: text/event-stream" \
  -H "Content-Type: application/json" \
  -X POST http://localhost:8080/chat \
  -d '{
    "prompt": "Calculate premium for a 35-year-old non-smoker with $250k coverage",
    "tenant_id": "manu-demo"
  }'
```

**Claim Triage:**
```bash
curl -N -H "Accept: text/event-stream" \
  -H "Content-Type: application/json" \
  -X POST http://localhost:8080/chat \
  -d '{
    "prompt": "Triage a $75,000 hospitalization claim with emergency surgery",
    "tenant_id": "manu-demo"
  }'
```

Response format (SSE):
```
data: {"delta": "Based"}
data: {"delta": " on"}
data: {"delta": " the"}
...
data: {"done": true}
```

### Document Ingestion

Create a sample policy document (`sample_policy.txt`):

```bash
curl -X POST http://localhost:8080/ingest \
  -H "Content-Type: application/json" \
  -d '{
    "file_path": "./sample_policy.txt",
    "tenant_id": "manu-demo",
    "policy_type": "Life",
    "jurisdiction": "CA",
    "doc_id": "policy_001"
  }'
```

Response:
```json
{
  "status": "success",
  "chunks_created": 12,
  "doc_id": "policy_001",
  "message": "Successfully ingested 12 chunks (0 duplicates skipped)"
}
```

## 🧪 Testing

Run all tests:
```bash
pytest tests/ -v
```

Run specific test suite:
```bash
pytest tests/test_intent_routing.py -v
pytest tests/test_premium_tool.py -v
```

Run with coverage:
```bash
pytest --cov=app tests/
```

## 🐋 Docker Build

```bash
docker build -f infra/docker/Dockerfile -t policypal:latest .

docker run -p 8080:8080 --env-file .env policypal:latest
```

## ☸️ Kubernetes Deployment

### Prerequisites

- AKS cluster created
- ACR registry created
- kubectl configured

### 1. Create Kubernetes Secrets

```bash
kubectl create secret generic policypal-secrets \
  --from-literal=aoai-endpoint='https://your-aoai.openai.azure.com' \
  --from-literal=aoai-api-key='your-key' \
  --from-literal=cosmos-conn-str='mongodb://...'

kubectl create secret docker-registry acr-secret \
  --docker-server=yourregistry.azurecr.io \
  --docker-username=<acr-username> \
  --docker-password=<acr-password>
```

### 2. Update Deployment

Edit `infra/k8s/deployment.yaml`:
- Replace `<ACR_NAME>` with your ACR name

### 3. Deploy

```bash
kubectl apply -f infra/k8s/deployment.yaml
kubectl apply -f infra/k8s/service.yaml
kubectl apply -f infra/k8s/ingress.yaml
kubectl apply -f infra/k8s/hpa.yaml
```

### 4. Verify

```bash
kubectl get pods -l app=policypal
kubectl get svc policypal
kubectl logs -f deployment/policypal
```

### 5. Create Vector Index on Cosmos DB

**IMPORTANT**: Create vector index on your Cosmos MongoDB collection:

```javascript
db.chunks.createIndex(
  { "embedding": "cosmosSearch" },
  { 
    cosmosSearchOptions: {
      kind: "vector-ivf",
      similarity: "COS",
      dimensions: 3072  // text-embedding-3-large
    }
  }
)

// Create compound index for filtering
db.chunks.createIndex({ "tenant_id": 1, "policy_type": 1, "jurisdiction": 1 })
```

## 🌐 Azure APIM Setup

### 1. Create API in APIM

- Import OpenAPI spec or manually create
- Base URL: `https://your-aks-ingress.com`

### 2. Apply Policy

- Navigate to APIM portal → Your API → Policies
- Paste contents of `infra/apim/policies.xml`
- Customize:
  - `<rate-limit>` calls/period
  - `<set-backend-service>` to your AKS ingress

### 3. Create Subscription

```bash
az apim subscription create \
  --resource-group rg-policypal \
  --service-name apim-policypal \
  --name policypal-subscription \
  --scope /apis/policypal
```

### 4. Test via APIM

```bash
curl -N -X POST https://apim-policypal.azure-api.net/policypal/chat \
  -H "Ocp-Apim-Subscription-Key: your-subscription-key" \
  -H "Content-Type: application/json" \
  -d '{"prompt": "What are the policy exclusions?"}'
```

## 🔄 CI/CD with GitHub Actions

### Setup OIDC

1. **Create Azure AD App Registration**

```bash
az ad app create --display-name policypal-github-actions
```

2. **Create Service Principal**

```bash
az ad sp create-for-rbac \
  --name policypal-github-actions \
  --role Contributor \
  --scopes /subscriptions/{subscription-id}/resourceGroups/rg-policypal-prod
```

3. **Configure Federated Credentials**

```bash
az ad app federated-credential create \
  --id <app-id> \
  --parameters '{
    "name": "github-actions",
    "issuer": "https://token.actions.githubusercontent.com",
    "subject": "repo:your-org/policypal:ref:refs/heads/main",
    "audiences": ["api://AzureADTokenExchange"]
  }'
```

### GitHub Secrets

Add these secrets to your GitHub repository:

```
AZURE_CLIENT_ID=<app-id>
AZURE_TENANT_ID=<tenant-id>
AZURE_SUBSCRIPTION_ID=<subscription-id>
AOAI_ENDPOINT=https://your-aoai.openai.azure.com
AOAI_API_KEY=<your-key>
COSMOS_CONN_STR=mongodb://...
ACR_USERNAME=<acr-username>
ACR_PASSWORD=<acr-password>
```

### Trigger Deployment

```bash
git add .
git commit -m "Deploy PolicyPal"
git push origin main
```

GitHub Actions will:
1. Run linting (ruff, black)
2. Run tests (pytest)
3. Build Docker image
4. Push to ACR
5. Deploy to AKS
6. Verify rollout

## 📊 Cosmos DB Data Model

### Chunks Collection

```json
{
  "_id": "policy_ABC_chunk_0",
  "tenant_id": "manu-demo",
  "doc_id": "policy_ABC",
  "section": "Exclusions > Travel",
  "text": "The policy excludes coverage for deaths occurring during...",
  "embedding": [0.0123, -0.0045, ...],  // 3072 dimensions
  "policy_type": "Life",
  "jurisdiction": "CA",
  "effective_date": "2024-01-01",
  "hash": "sha256:abc123...",
  "created_utc": "2025-01-01T00:00:00Z"
}
```

### Query Example

```javascript
db.chunks.aggregate([
  {
    $search: {
      cosmosSearch: {
        vector: [0.1, 0.2, ...],  // query embedding
        path: "embedding",
        k: 10
      }
    }
  },
  {
    $match: {
      tenant_id: "manu-demo",
      policy_type: "Life"
    }
  },
  { $limit: 6 }
])
```

## 🛠️ Development Tools

### Code Formatting

```bash
black app/ tests/
```

### Linting

```bash
ruff check app/ tests/
```

### Type Checking (Optional)

```bash
pip install mypy
mypy app/
```

## 📈 Monitoring & Observability

### Health Check

```bash
curl http://localhost:8080/health
```

### Logs (Kubernetes)

```bash
kubectl logs -f deployment/policypal --tail=100
```

### Metrics (Future)

- Add Prometheus metrics via `prometheus-fastapi-instrumentator`
- Grafana dashboards for request latency, throughput, error rates
- Azure Monitor integration

## 🔒 Security

- ✅ Non-root container user
- ✅ APIM subscription key validation
- ✅ Secrets stored in Kubernetes secrets
- ✅ TLS termination at ingress
- ✅ Rate limiting via APIM
- ✅ CORS policy configured
- ⚠️ TODO: Add JWT validation for user authentication
- ⚠️ TODO: Implement tenant isolation in Cosmos DB RLS

## 🚧 TODOs and Future Enhancements

- [ ] Add PDF ingestion support (PyPDF2)
- [ ] Implement JWT authentication
- [ ] Add OpenTelemetry tracing
- [ ] Create admin API for document management
- [ ] Add WebSocket support for bi-directional streaming
- [ ] Implement conversation history persistence
- [ ] Add A/B testing for different LLM prompts
- [ ] Create Grafana dashboards
- [ ] Add integration tests with test containers
- [ ] Implement circuit breaker for external services

## 📚 API Reference

### POST /chat

Streaming chat endpoint with SSE.

**Request:**
```json
{
  "prompt": "string",
  "tenant_id": "string (optional)",
  "filters": {
    "policy_type": "string (optional)",
    "jurisdiction": "string (optional)"
  }
}
```

**Response:** `text/event-stream`

### POST /chat-sync

Non-streaming chat endpoint (testing).

**Response:**
```json
{
  "response": "string",
  "intent": "qa|premium|triage|chat",
  "sources": ["doc_id1", "doc_id2"]
}
```

### POST /ingest

Ingest document into vector store.

**Request:**
```json
{
  "file_path": "string",
  "tenant_id": "string",
  "doc_id": "string (optional)",
  "policy_type": "string (optional)",
  "jurisdiction": "string (optional)"
}
```

**Response:**
```json
{
  "status": "success",
  "chunks_created": 12,
  "doc_id": "policy_001",
  "message": "Successfully ingested..."
}
```

### GET /health

Health check endpoint.

## 🤝 Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Run tests (`pytest tests/`)
4. Format code (`black app/ tests/`)
5. Commit changes (`git commit -m 'Add amazing feature'`)
6. Push to branch (`git push origin feature/amazing-feature`)
7. Open Pull Request

## 📄 License

MIT License - see LICENSE file for details

## 🙋 Support

- **Issues**: [GitHub Issues](https://github.com/your-org/policypal/issues)
- **Discussions**: [GitHub Discussions](https://github.com/your-org/policypal/discussions)

---

**Built with ❤️ using Azure OpenAI, LangGraph, and FastAPI**

# Azure Setup Guide for PolicyPal

This guide walks through setting up all required Azure resources for PolicyPal.

## Prerequisites

- Azure CLI installed and logged in
- Azure subscription with appropriate permissions
- Resource group created

```bash
# Login to Azure
az login

# Set subscription
az account set --subscription "Your Subscription Name"

# Create resource group
az group create --name rg-policypal-prod --location eastus
```

## 1. Azure OpenAI Service

### Create Azure OpenAI Resource

```bash
az cognitiveservices account create \
  --name aoai-policypal-prod \
  --resource-group rg-policypal-prod \
  --location eastus \
  --kind OpenAI \
  --sku S0
```

### Deploy Models

```bash
# Deploy GPT-4o-mini for chat
az cognitiveservices account deployment create \
  --name aoai-policypal-prod \
  --resource-group rg-policypal-prod \
  --deployment-name gpt-4o-mini \
  --model-name gpt-4o-mini \
  --model-version "2024-07-18" \
  --model-format OpenAI \
  --sku-capacity 50 \
  --sku-name Standard

# Deploy text-embedding-3-large for embeddings
az cognitiveservices account deployment create \
  --name aoai-policypal-prod \
  --resource-group rg-policypal-prod \
  --deployment-name text-embedding-3-large \
  --model-name text-embedding-3-large \
  --model-version "1" \
  --model-format OpenAI \
  --sku-capacity 50 \
  --sku-name Standard
```

### Get Credentials

```bash
# Get endpoint
az cognitiveservices account show \
  --name aoai-policypal-prod \
  --resource-group rg-policypal-prod \
  --query properties.endpoint \
  --output tsv

# Get API key
az cognitiveservices account keys list \
  --name aoai-policypal-prod \
  --resource-group rg-policypal-prod \
  --query key1 \
  --output tsv
```

## 2. Cosmos DB for MongoDB vCore

### Create Cosmos DB Account

```bash
az cosmosdb create \
  --name cosmos-policypal-prod \
  --resource-group rg-policypal-prod \
  --kind MongoDB \
  --server-version 5.0 \
  --locations regionName=eastus \
  --default-consistency-level Session \
  --enable-automatic-failover false
```

### Create Database and Collection

```bash
# Create database
az cosmosdb mongodb database create \
  --account-name cosmos-policypal-prod \
  --resource-group rg-policypal-prod \
  --name policypal

# Create collection
az cosmosdb mongodb collection create \
  --account-name cosmos-policypal-prod \
  --resource-group rg-policypal-prod \
  --database-name policypal \
  --name chunks \
  --shard "tenant_id" \
  --throughput 400
```

### Get Connection String

```bash
az cosmosdb keys list \
  --name cosmos-policypal-prod \
  --resource-group rg-policypal-prod \
  --type connection-strings \
  --query "connectionStrings[0].connectionString" \
  --output tsv
```

### Create Vector Index

Connect to Cosmos DB via mongosh or Azure Portal and run:

```javascript
use policypal;

// Create vector search index
db.chunks.createIndex(
  { "embedding": "cosmosSearch" },
  { 
    cosmosSearchOptions: {
      kind: "vector-ivf",
      similarity: "COS",
      dimensions: 3072
    }
  }
);

// Create compound index for filtering
db.chunks.createIndex({
  "tenant_id": 1,
  "policy_type": 1,
  "jurisdiction": 1
});

// Create hash index for deduplication
db.chunks.createIndex({ "hash": 1, "tenant_id": 1 });
```

## 3. Azure Container Registry (ACR)

### Create ACR

```bash
az acr create \
  --name acrpolicypal \
  --resource-group rg-policypal-prod \
  --sku Standard \
  --admin-enabled true
```

### Get Credentials

```bash
# Get login server
az acr show \
  --name acrpolicypal \
  --resource-group rg-policypal-prod \
  --query loginServer \
  --output tsv

# Get admin credentials
az acr credential show \
  --name acrpolicypal \
  --resource-group rg-policypal-prod
```

## 4. Azure Kubernetes Service (AKS)

### Create AKS Cluster

```bash
az aks create \
  --name aks-policypal-prod \
  --resource-group rg-policypal-prod \
  --node-count 3 \
  --node-vm-size Standard_D4s_v3 \
  --enable-addons monitoring \
  --enable-cluster-autoscaler \
  --min-count 2 \
  --max-count 10 \
  --network-plugin azure \
  --generate-ssh-keys \
  --attach-acr acrpolicypal
```

### Get Credentials

```bash
az aks get-credentials \
  --name aks-policypal-prod \
  --resource-group rg-policypal-prod \
  --overwrite-existing
```

### Install NGINX Ingress Controller

```bash
# Add Helm repo
helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx
helm repo update

# Install NGINX
helm install nginx-ingress ingress-nginx/ingress-nginx \
  --namespace ingress-nginx \
  --create-namespace \
  --set controller.service.annotations."service\.beta\.kubernetes\.io/azure-load-balancer-health-probe-request-path"=/healthz
```

### Install Cert-Manager (for TLS)

```bash
kubectl apply -f https://github.com/cert-manager/cert-manager/releases/download/v1.13.0/cert-manager.yaml
```

## 5. Azure API Management (APIM)

### Create APIM Instance

```bash
az apim create \
  --name apim-policypal-prod \
  --resource-group rg-policypal-prod \
  --publisher-email admin@policypal.com \
  --publisher-name "PolicyPal" \
  --sku-name Developer
```

**Note**: APIM creation takes 30-45 minutes.

### Import API

1. Navigate to Azure Portal → APIM → APIs
2. Click "Add API" → "OpenAPI"
3. Or manually create API with:
   - Display name: PolicyPal
   - Name: policypal
   - Base URL: Your AKS ingress URL

### Apply Policy

1. Go to APIs → PolicyPal → All operations → Policies
2. Click "Code view"
3. Paste contents from `infra/apim/policies.xml`
4. Update `<set-backend-service>` URL to your AKS ingress
5. Save

### Create Subscription

```bash
az apim subscription create \
  --resource-group rg-policypal-prod \
  --service-name apim-policypal-prod \
  --subscription-id policypal-test \
  --name "PolicyPal Test Subscription" \
  --scope /apis/policypal \
  --state active
```

### Get Subscription Key

```bash
az apim subscription show \
  --resource-group rg-policypal-prod \
  --service-name apim-policypal-prod \
  --subscription-id policypal-test \
  --query primaryKey \
  --output tsv
```

## 6. GitHub Actions Setup (OIDC)

### Create Service Principal

```bash
# Create app registration
APP_ID=$(az ad app create \
  --display-name policypal-github-actions \
  --query appId \
  --output tsv)

# Create service principal
az ad sp create --id $APP_ID

# Assign Contributor role
az role assignment create \
  --assignee $APP_ID \
  --role Contributor \
  --scope /subscriptions/$(az account show --query id -o tsv)/resourceGroups/rg-policypal-prod
```

### Configure Federated Credentials

```bash
# For main branch
az ad app federated-credential create \
  --id $APP_ID \
  --parameters '{
    "name": "github-actions-main",
    "issuer": "https://token.actions.githubusercontent.com",
    "subject": "repo:YOUR-ORG/policypal:ref:refs/heads/main",
    "audiences": ["api://AzureADTokenExchange"]
  }'

# For pull requests
az ad app federated-credential create \
  --id $APP_ID \
  --parameters '{
    "name": "github-actions-pr",
    "issuer": "https://token.actions.githubusercontent.com",
    "subject": "repo:YOUR-ORG/policypal:pull_request",
    "audiences": ["api://AzureADTokenExchange"]
  }'
```

### Get Values for GitHub Secrets

```bash
echo "AZURE_CLIENT_ID: $APP_ID"
echo "AZURE_TENANT_ID: $(az account show --query tenantId -o tsv)"
echo "AZURE_SUBSCRIPTION_ID: $(az account show --query id -o tsv)"
```

Add these to GitHub repository secrets along with:
- `AOAI_ENDPOINT`
- `AOAI_API_KEY`
- `COSMOS_CONN_STR`
- `ACR_USERNAME`
- `ACR_PASSWORD`

## 7. Environment Variables Summary

Copy to `.env`:

```bash
# Azure OpenAI
AOAI_ENDPOINT=https://aoai-policypal-prod.openai.azure.com
AOAI_API_KEY=<from-step-1>
AOAI_CHAT_DEPLOYMENT=gpt-4o-mini
AOAI_EMBED_DEPLOYMENT=text-embedding-3-large
AOAI_API_VERSION=2024-10-01-preview

# Cosmos DB
COSMOS_CONN_STR=<from-step-2>
COSMOS_DB=policypal
COSMOS_COLL=chunks

# Application
DEFAULT_TENANT=manu-demo
LOG_LEVEL=INFO
PORT=8080
AUTH_REQUIRED=true
```

## Verification

Test all components:

```bash
# Test Azure OpenAI
curl -X POST "https://aoai-policypal-prod.openai.azure.com/openai/deployments/gpt-4o-mini/chat/completions?api-version=2024-10-01-preview" \
  -H "api-key: $AOAI_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"messages": [{"role": "user", "content": "Hello"}]}'

# Test Cosmos DB
mongosh "$COSMOS_CONN_STR" --eval "db.adminCommand({ping: 1})"

# Test ACR
az acr login --name acrpolicypal
docker pull acrpolicypal.azurecr.io/hello-world || echo "No images yet"

# Test AKS
kubectl get nodes

# Test APIM (after API creation)
curl -H "Ocp-Apim-Subscription-Key: <your-key>" \
  https://apim-policypal-prod.azure-api.net/policypal/health
```

## Cost Estimates (Monthly)

- Azure OpenAI (50K TPM): ~$50-100
- Cosmos DB (400 RU/s): ~$25
- ACR (Standard): ~$20
- AKS (3x D4s_v3): ~$500
- APIM (Developer): ~$50
- **Total: ~$650/month**

For production, consider:
- APIM Production tier: +$700/month
- Higher AKS node count/size
- Cosmos DB autoscale
- Azure Monitor/Application Insights

## Next Steps

1. Deploy application to AKS (see main README.md)
2. Configure DNS for ingress
3. Set up monitoring and alerts
4. Configure backup/disaster recovery
5. Implement security scanning

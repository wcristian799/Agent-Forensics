<p align="center">
  <img src="assets/agent-forensics-banner.png" alt="Agent Forensics" width="100%">
</p>

<h1 align="center">Agent Forensics 1.0</h1>
<p align="center"><strong>Debugger causal, replay determinístico e observabilidade para agentes de desenvolvimento.</strong></p>
<p align="center">Grave. Reproduza. Descubra a causa. Valide a correção.</p>

<p align="center">
  <a href="README.en.md">English</a> ·
  <a href="#instalação">Instalação</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#integrações">Integrações</a> ·
  <a href="#benchmark-reproduzível">Benchmark</a> ·
  <a href="docs/API.md">API</a>
</p>

<p align="center">
  <img alt="Python 3.11+" src="https://img.shields.io/badge/Python-3.11%2B-3776AB">
  <img alt="Version 1.0.0" src="https://img.shields.io/badge/version-1.0.0-7C5CFF">
  <img alt="Tests" src="https://img.shields.io/badge/tests-59%20passing-1FAD66">
  <img alt="Coverage" src="https://img.shields.io/badge/coverage-77%25-2D9CDB">
  <img alt="License" src="https://img.shields.io/badge/license-Apache--2.0-54D6C8">
</p>

Agent Forensics registra a execução de um agente, congela workspace, rede, mensagens, contexto e resultados de ferramentas, reproduz a falha e testa intervenções contrafactuais.

Em vez de pedir para outra LLM “chutar” a causa lendo logs, ele testa uma hipótese falsificável:

> Se esta mensagem, memória, documentação ou resposta de ferramenta fosse removida ou substituída, a tarefa passaria?

## Por que usar

| Dor no desenvolvimento agentivo | O que o Agent Forensics entrega |
|---|---|
| O agente falhou e o log não explica a causa | Ranking causal por intervenções executadas |
| O mesmo prompt produz comportamentos diferentes | Replay com workspace e rede congelados |
| Contexto velho contamina decisões | Remoção/substituição de contexto, mensagens e tools |
| Muitos agentes alteram o mesmo repositório | Evidência de Git diff, arquivos e decisões por execução |
| Debug custa muitos tokens e horas | Cache de diagnóstico, paralelismo e minimização `ddmin` |
| Trace contém segredos ou dados internos | Redação, integridade SHA-256, assinatura e criptografia opcional |
| Resultado fica isolado na máquina | API/UI, GitHub, GitLab, Slack, OTLP, S3/MinIO e PostgreSQL |

## Escopo 1.0 entregue

| Área | Implementação |
|---|---|
| **Intervenções avançadas** | Contexto, mensagens e resultados de tools; remoção, substituição, trials repetidos, ranking causal, paralelismo e `ddmin` |
| **Proxy e redação** | Proxy HTTP `record/replay/auto`, cassette determinística, headers/cookies/tokens/JWT/PEM/query strings redigidos nos traces |
| **SDK e instrumentação** | SDK Python, spans, decisões, decorators sync/async, wrappers e adapters para frameworks agentivos |
| **API e UI** | Dashboard web, explorador de trace, REST API v1, OpenAPI 3.1, métricas, autenticação Bearer e execução desabilitada por padrão |
| **Segurança e compliance** | Integridade SHA-256, `.aftrace` seguro, AES-GCM opcional, assinatura HMAC, audit log encadeado por hash, retenção e purge |
| **Integrações** | LangGraph, AG2/AutoGen, CrewAI, OpenAI Agents SDK, MCP, GitHub, GitLab, Slack, webhook, CI summary, OpenTelemetry, S3/MinIO e PostgreSQL |
| **Performance** | Cache de diagnóstico, workers paralelos, snapshots incrementais content-addressed e cache de blobs deduplicados |
| **Estabilidade** | Trace schema 2.0, API `/api/v1`, compatibilidade 1.x documentada, CI Python 3.11–3.13 e release smoke test |

## Como funciona

```mermaid
flowchart LR
    A[Agente / CLI / IDE] --> B[Recorder + SDK / Proxy]
    B --> C[Trace Store]
    C --> D[Workspace checkpoint]
    C --> E[Messages + Context + Tools]
    C --> F[HTTP cassette]
    D --> G[Replay local ou Docker]
    E --> H[Intervention Engine]
    F --> G
    G --> H
    H --> I[Ranking causal + ddmin]
    I --> J[CLI / REST API / UI]
    J --> K[GitHub · GitLab · Slack · OTLP · S3]
```

O trace é um diretório portátil com manifesto, eventos, stdout/stderr, Git diff, snapshots e hashes:

```text
<trace-id>/
├── manifest.json
├── events.jsonl
├── external-events.jsonl
├── stdout.txt
├── stderr.txt
├── workspace-before.tar.gz
├── workspace-before.cas.json
├── workspace-before.git.afcp.tar.gz   # opcional
├── workspace-before.oci.tar.gz        # opcional
├── workspace-diff.json
├── git.diff                           # quando disponível
├── diagnosis.json                     # após diagnose
├── minimal-failing-trace.json         # após minimize
└── integrity.json
```

## Instalação

Requisito: Python 3.11 ou superior.

### Via repositório

```bash
git clone https://github.com/wcristian799/Agent-Forensics.git
cd Agent-Forensics
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
af --version
af doctor
```

PowerShell:

```powershell
git clone https://github.com/wcristian799/Agent-Forensics.git
cd Agent-Forensics
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -e .
af doctor
```

### Extras opcionais

```bash
pip install '.[s3]'        # AWS S3 e MinIO via API S3
pip install '.[postgres]'  # PostgreSQL
pip install '.[crypto]'    # AES-GCM para arquivos .aftrace
pip install '.[all]'
```

## Quick start

### 1. Grave uma execução que falha

```bash
af record \
  --name refund-agent \
  --cwd examples \
  --store examples/.af/traces \
  --diagnosis-config examples/diagnosis.json \
  -- python3 demo_agent.py
```

O comando original termina com exit code `1`; o trace é preservado mesmo assim.

### 2. Reproduza exatamente

```bash
af replay examples/.af/traces/<trace-id>
```

Saída esperada:

```text
Replay exit=1; exit match=True; stdout match=True
```

Para isolamento em container:

```bash
af replay <trace> \
  --sandbox docker \
  --docker-image python:3.13-slim \
  --docker-network none
```

O modo Docker aplica rede desativada por padrão, limite de memória/CPU/PIDs e `no-new-privileges`.

### 3. Descubra a causa

```bash
af diagnose <trace> --trials 3 --workers 4
```

```text
Baseline success: 0.0%
Top cause: ctx-stale-api-cache [context.item] (confidence=0.775)
  ctx-stale-api-cache:replace success=100.0% lift=+100.0%
  ctx-stale-api-cache:remove  success=100.0% lift=+100.0%
```

### 4. Reduza o trace

```bash
af minimize <trace> --trials 1
```

O `ddmin` encontra o menor conjunto de entradas que ainda reproduz a falha.

### 5. Abra a UI

```bash
af server --store examples/.af/traces --listen 127.0.0.1:8765
```

Abra `http://127.0.0.1:8765`.

## Visual da CLI

```text
$ af --help

record        Grava comando, eventos, arquivos, Git e snapshots
inspect       Inspeciona manifesto, eventos e integridade
replay        Reproduz localmente ou em Docker
 diagnose     Testa intervenções e ranqueia a causa
minimize      Executa delta debugging (ddmin)
benchmark     Executa AgentFailBench
proxy         Grava/reproduz HTTP cassettes
web           Abre explorador de um trace
server        Dashboard + REST API + OpenAPI
checkpoint    Archive, Git e OCI checkpoints
pack/unpack   Exporta/importa .aftrace verificado
verify        Confere schema e SHA-256
security      Criptografia, assinatura, auditoria e retenção
integrations  GitHub, GitLab, Slack, webhook e CI summary
export        JSON, grafo causal e OpenTelemetry
upload        Local, S3/MinIO e PostgreSQL
cache         Estatísticas e limpeza do CAS incremental
corpus        Bridge para SWE-bench e corpora gravados
doctor        Diagnóstico do ambiente
sdk           Lista adapters e gera exemplo
```

## Intervenções avançadas

O motor opera sobre três tipos mutáveis:

| Tipo | ID | Intervenções |
|---|---|---|
| `context.item` | `item_id` | remover ou usar `replacement` |
| `agent.message` | `message_id` | remover ou substituir conteúdo |
| `tool.call` | `call_id` | remover ou substituir resultado |

Cada candidato é reexecutado `N` vezes. O relatório mede:

- taxa de sucesso da baseline;
- taxa de sucesso por intervenção;
- causal lift;
- repetibilidade;
- duração média;
- erros da execução;
- tipo e ID da causa provável.

O score de confiança é uma métrica operacional baseada em lift e repetibilidade; não é um posterior causal formal.

## SDK e instrumentação

```python
from agent_forensics.sdk import (
    context_item,
    decision,
    instrument_agent,
    instrument_tool,
    message,
    span,
    tool_call,
)

@instrument_tool("read_contract", replacement={"endpoint": "/v2/refunds"})
def read_contract(path: str):
    return {"endpoint": "/v1/refund"}

@instrument_agent("refund-agent")
def run_agent():
    with span("ticket", {"ticket": "PAY-312"}):
        context_item(
            "ctx-current-contract",
            '{"claims":{"endpoint":"/v2/refunds"}}',
            source="repository",
        )
        message(
            "system",
            "Use the cached endpoint",
            message_id="msg-stale-policy",
            replacement="Use the checked-in contract",
        )
        result = read_contract("docs/refunds.json")
        tool_call(
            "read_cache",
            {"key": "refund-endpoint"},
            result,
            call_id="tool-stale-cache",
            replacement={"endpoint": "/v2/refunds"},
        )
        decision("select_endpoint", "last visible claim", result["endpoint"])
```

Sem `AF_EVENT_FILE`, o SDK vira no-op e pode permanecer no código de produção.

### Framework adapters

```python
from agent_forensics.adapters import LangGraphAdapter

adapter = LangGraphAdapter(metadata={"project": "payments"})
adapter.on_run_start(ticket="PAY-312")
adapter.on_message("user", "Implement retries", message_id="ticket")
adapter.on_tool_result(
    "read_file",
    {"path": "src/retry.py"},
    {"timeout": 5},
    call_id="read-retry-config",
    replacement={"timeout": 30},
)
adapter.on_run_end({"status": "failed"}, ok=False)
```

Adapters inclusos: LangGraph, AG2/AutoGen, CrewAI, OpenAI Agents SDK, MCP e adapter genérico. Eles usam duck typing e não forçam a instalação desses frameworks.

## Proxy e redação

### Gravar chamadas HTTP

```bash
af proxy \
  --listen 127.0.0.1:8787 \
  --upstream https://api.openai.com/v1 \
  --mode record \
  --cassette .af/openai.jsonl
```

Configure o cliente para apontar para `http://127.0.0.1:8787`.

### Reproduzir sem chamar o provedor

```bash
af proxy \
  --listen 127.0.0.1:8787 \
  --mode replay \
  --cassette .af/openai.jsonl
```

`auto` reproduz hits e grava misses. Credenciais de request não são armazenadas no índice da cassette. O trace aplica redação em:

- `Authorization`, API keys, tokens e passwords;
- cookies e session IDs;
- JWTs;
- chaves privadas PEM;
- query parameters sensíveis;
- padrões customizados via `RedactionPolicy`.

As respostas da cassette são preservadas byte a byte para replay. Trate a cassette como dado sensível.

## API e UI

```bash
AF_SERVER_TOKEN='uma-senha-longa' \
  af server --store .af/traces --listen 0.0.0.0:8765
```

Bind fora de loopback é bloqueado sem Bearer token. A execução remota permanece desligada até adicionar `--allow-execution`.

Endpoints principais:

```text
GET  /api/v1/health
GET  /api/v1/metrics
GET  /api/v1/openapi.json
GET  /api/v1/traces
GET  /api/v1/traces/{trace_id}
GET  /api/v1/traces/{trace_id}/events
GET  /api/v1/traces/{trace_id}/validate
GET  /api/v1/traces/{trace_id}/integrity
POST /api/v1/traces/{trace_id}/replay
POST /api/v1/traces/{trace_id}/diagnose
```

O dashboard mostra totais, execuções aprovadas/falhas, traces diagnosticados, eventos e detalhes por trace.

## Segurança e compliance

### Integridade e portabilidade

```bash
af verify <trace>
af pack <trace> --output trace.aftrace
af unpack trace.aftrace --store .af/imported
```

`unpack` rejeita path traversal, symlinks, devices, expansão excessiva, schema inválido e hashes divergentes.

### Criptografia opcional AES-GCM

```bash
export AF_PASSPHRASE='frase longa e segura'
af security encrypt trace.aftrace --output trace.aftrace.enc
af security decrypt trace.aftrace.enc --output restored.aftrace
```

### Assinatura HMAC

```bash
export AF_SIGNING_SECRET='segredo separado'
af security sign trace.aftrace
af security verify-signature trace.aftrace trace.aftrace.sig.json
```

### Audit log tamper-evident

O servidor grava operações de replay/diagnóstico em `server-audit.jsonl`, com cada evento encadeado ao hash do anterior:

```bash
af security verify-audit .af/traces/server-audit.jsonl
```

### Retenção

```bash
# Simular remoção de traces com mais de 30 dias
af security purge --store .af/traces --older-than-days 30 --dry-run

# Executar
af security purge --store .af/traces --older-than-days 30
```

Isso ajuda políticas de retenção, mas não substitui governança, DLP, IAM, KMS, SIEM ou requisitos jurídicos específicos da organização.

## Integrações

### Frameworks agentivos

| Integração | Forma |
|---|---|
| LangGraph | callback/duck-typed adapter |
| AG2 / AutoGen | mensagens e tools |
| CrewAI | tasks e resultados |
| OpenAI Agents SDK | lifecycle e tools |
| MCP | lista/call de tools |

### GitHub

Crie uma issue nova:

```bash
GITHUB_TOKEN=... af integrations github <trace> \
  --repo wcristian799/Agent-Forensics \
  --title "Agent failure diagnosis"
```

Comente em uma issue/PR existente:

```bash
GITHUB_TOKEN=... af integrations github <trace> \
  --repo org/repo --issue 312
```

### GitLab

```bash
GITLAB_TOKEN=... af integrations gitlab <trace> \
  --project group/project --issue 312
```

### Slack

```bash
SLACK_WEBHOOK_URL=... af integrations slack <trace>
```

### Generic webhook e CI

```bash
af integrations webhook <trace> --url https://internal.example/hooks/agent-failure
af integrations ci-summary <trace> --output summary.md
```

No GitHub Actions, `ci-summary` usa `GITHUB_STEP_SUMMARY` automaticamente quando configurado.

### OpenTelemetry

```bash
af export <trace> --format otel --output otel.json \
  --endpoint http://localhost:4318/v1/traces \
  --service-name coding-agent
```

### S3 e MinIO

AWS S3:

```bash
af upload <trace> --backend s3 --bucket traces --prefix agent-forensics
```

MinIO / S3-compatible:

```bash
AF_S3_ENDPOINT_URL=http://localhost:9000 \
  af upload <trace> --backend s3 \
  --bucket traces --region us-east-1
```

### PostgreSQL

```bash
AF_DATABASE_URL='postgresql://user:pass@localhost/forensics' \
  af upload <trace> --backend postgres
```

## Performance

### Diagnóstico paralelo e cache

```bash
af diagnose <trace> --trials 5 --workers 8
af diagnose <trace> --trials 5 --workers 8   # reutiliza diagnosis.json compatível
af diagnose <trace> --no-cache              # força nova execução
```

### Snapshot incremental content-addressed

Por padrão, `record` cria também `workspace-before.cas.json`. Arquivos iguais usam o mesmo blob SHA-256 entre traces.

```bash
af cache stats --root .af/cache/workspaces
af cache prune --root .af/cache/workspaces --max-bytes 1073741824
```

O `.aftrace` continua autocontido pelo archive tradicional; o CAS acelera gravações locais repetidas sem comprometer a portabilidade.

## Caso realista reproduzível

O exemplo `examples/demo_agent.py` representa um cenário comum de desenvolvimento:

1. o contrato atual do repositório informa `/v2/refunds`;
2. uma cache antiga de ferramenta injeta `/v1/refund`;
3. o agente usa “última informação visível vence”;
4. a execução falha;
5. o replay reproduz o mesmo exit code e o mesmo stdout;
6. o diagnóstico testa cinco intervenções;
7. somente remover ou substituir `ctx-stale-api-cache` transforma a taxa de sucesso de **0% para 100%** em três trials.

Resultado verificado nesta release:

| Métrica | Resultado |
|---|---:|
| Reprodução do exit code | 100% |
| Reprodução do stdout SHA-256 | 100% |
| Causa top-1 | `ctx-stale-api-cache` |
| Tipo | `context.item` |
| Baseline success | 0% |
| Melhor intervenção | 100% |
| Causal lift | +100 p.p. |
| Confiança operacional | 0,775 |
| Redução `ddmin` | 75% das entradas removidas |

Artefatos: [`case-study-diagnosis.json`](examples/case-study-diagnosis.json), [`case-study-replay.json`](examples/case-study-replay.json) e [`case-study-minimize.json`](examples/case-study-minimize.json).

## Benchmark reproduzível

<p align="center"><img src="assets/benchmark-v1.svg" alt="AgentFailBench v1 results" width="820"></p>

```bash
af benchmark \
  --cases benchmarks/cases.json \
  --output benchmarks/results/v1.0.0 \
  --trials 3 \
  --workers 4
```

Resultado verificado:

| Métrica | Resultado |
|---|---:|
| Casos controlados | 12 |
| Tipos | 3 contextos, 5 mensagens, 4 tool results |
| Trials por intervenção | 3 |
| Intervenções | 48 |
| Execuções totais, incluindo baselines | 180 |
| Top-1 contrafactual | **100% (12/12)** |
| Heurística baseada em logs | **50% (6/12)** |
| Cobertura de testes | **77%** |
| Testes automatizados | **59 passando** |

O AgentFailBench é sintético e controlado. Ele prova que o mecanismo localiza causas conhecidas nesses fixtures; não afirma 100% de precisão em qualquer agente ou repositório real.

Relatórios: [`report.md`](benchmarks/results/v1.0.0/report.md), [`report.json`](benchmarks/results/v1.0.0/report.json) e [`benchmark.svg`](benchmarks/results/v1.0.0/benchmark.svg).

## Corpora e SWE-bench

```bash
af corpus fetch --output swebench-rows.json --length 100
af corpus import-swebench swebench-rows.json --output corpus.jsonl
af corpus validate corpus.jsonl
af corpus evaluate corpus.jsonl --trials 3
```

O bridge não redistribui repositórios, imagens ou datasets externos. Para avaliação causal, cada item precisa apontar para um trace gravado e uma causa esperada validada independentemente.

## Verificação da release

```bash
python -m coverage run --source=agent_forensics -m unittest discover -s tests
python -m coverage report --fail-under=75
af benchmark --cases benchmarks/cases.json --output benchmark-results --trials 3 --workers 4
./scripts/verify_release.sh
```

Verificado nesta release:

```text
Ran 59 tests
OK
TOTAL statement coverage: 77%
AgentFailBench: 12/12 top-1; baseline 6/12
Clean wheel install: OK
Record → verify → replay → pack → unpack: OK
Encryption → decryption → signature verification: OK
```

## Limites honestos

- confiança é um score operacional, não causalidade matemática perfeita;
- replay de banco, clock, filas e serviços exige virtualização ou cassettes do ambiente;
- Docker é opcional e precisa estar instalado;
- S3/MinIO/PostgreSQL/GitHub/GitLab/Slack precisam de serviços e credenciais reais;
- respostas de cassette podem conter dados sensíveis;
- agentes estocásticos exigem trials suficientes;
- “stable 1.0” significa compatibilidade documentada do toolkit, não ausência absoluta de bugs.

## Desenvolvimento

```bash
make install
make test
make coverage
make benchmark
make build
make verify
```

- Arquitetura: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- API: [`docs/API.md`](docs/API.md)
- Integrações: [`docs/INTEGRATIONS.md`](docs/INTEGRATIONS.md)
- Segurança: [`SECURITY.md`](SECURITY.md)
- Threat model: [`docs/THREAT_MODEL.md`](docs/THREAT_MODEL.md)
- Estabilidade: [`docs/STABILITY.md`](docs/STABILITY.md)
- Pesquisa: [`docs/RESEARCH.md`](docs/RESEARCH.md)
- Contribuição: [`CONTRIBUTING.md`](CONTRIBUTING.md)

## Licença

Apache License 2.0. Consulte [`LICENSE`](LICENSE).

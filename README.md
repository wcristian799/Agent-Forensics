<p align="center">
  <img src="assets/agent-forensics-banner.png" alt="Agent Forensics" width="100%">
</p>

<h1 align="center">Agent Forensics 1.1</h1>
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
  <img alt="Version 1.1.0" src="https://img.shields.io/badge/version-1.1.0-7655F6">
  <img alt="Tests" src="https://img.shields.io/badge/tests-63%20passing-159455">
  <img alt="Coverage" src="https://img.shields.io/badge/coverage-77%25-2D9CDB">
  <img alt="Benchmark" src="https://img.shields.io/badge/AgentFailBench-12%2F12-159455">
  <img alt="License" src="https://img.shields.io/badge/license-Apache--2.0-54D6C8">
</p>

<p align="center">
  <img src="assets/readme-overview.svg" alt="Visão geral de funcionalidades, integrações e benchmark" width="100%">
</p>

Agent Forensics registra a execução de um agente, congela workspace, mensagens, contexto, resultados de ferramentas e chamadas HTTP, reproduz a falha e testa intervenções contrafactuais.

Em vez de pedir para outra LLM apenas interpretar um log, ele executa uma hipótese verificável:

> Se esta mensagem, memória, documentação ou resposta de ferramenta fosse removida ou substituída, a tarefa passaria?

O projeto é **open source**, possui núcleo sem dependências obrigatórias, CLI, SDK Python, REST API, dashboard web, benchmark reproduzível e integrações opcionais.

## Para que serve

- investigar por que um agente alterou o arquivo errado, escolheu uma API obsoleta ou ignorou um requisito;
- reproduzir uma falha com o mesmo workspace, comando, saída e estado de rede gravado;
- testar automaticamente remoções e substituições de contexto, mensagens e tool results;
- reduzir traces grandes até um conjunto mínimo que ainda causa a falha;
- publicar diagnósticos em GitHub, GitLab, Slack, CI ou OpenTelemetry;
- armazenar traces localmente, em S3/MinIO ou PostgreSQL;
- auditar, assinar, verificar, criptografar e aplicar retenção aos artefatos.

## Benefícios

| Dor no desenvolvimento agentivo | Entrega do Agent Forensics |
|---|---|
| O agente falhou e o log não prova a causa | Ranking causal baseado em intervenções realmente executadas |
| O mesmo prompt se comporta diferente | Replay com workspace e rede congelados |
| Contexto antigo contamina decisões | Remoção/substituição de contexto, mensagens e tools |
| Muitos agentes alteram o mesmo repositório | Git diff, eventos, decisões e artefatos separados por trace |
| Debug consome tokens e horas | Paralelismo, cache de diagnóstico e minimização `ddmin` |
| O trace pode conter segredos | Redação, hashes, assinatura, criptografia e retenção |
| O diagnóstico fica isolado na máquina | API/UI e integrações de colaboração, telemetria e storage |

## Escopo entregue

| Área | Implementação disponível |
|---|---|
| **Intervenções avançadas** | Contexto, mensagens e resultados de tools; `remove`, `replace`, trials repetidos, ranking causal, paralelismo e `ddmin` |
| **Proxy e redação** | Proxy HTTP `record`, `replay` e `auto`; cassette determinística; redação de headers, cookies, tokens, JWT, PEM e query strings |
| **SDK e instrumentação** | SDK Python, spans, decisões, decorators sync/async, wrappers e adapters para frameworks agentivos |
| **API e UI** | Dashboard, explorador de grafo, REST API `/api/v1`, OpenAPI 3.1, métricas, Bearer auth e execução remota desabilitada por padrão |
| **Segurança e compliance** | SHA-256, `.aftrace` seguro, AES-GCM opcional, HMAC, audit log encadeado por hash, retenção e purge |
| **Integrações** | LangGraph, AG2/AutoGen, CrewAI, OpenAI Agents SDK, MCP, GitHub, GitLab, Slack, webhook, CI, OpenTelemetry, S3/MinIO e PostgreSQL |
| **Performance** | Cache de diagnóstico, workers paralelos, snapshots incrementais content-addressed e deduplicação de blobs |
| **Estabilidade** | Trace schema 2.0, API v1, compatibilidade 1.x documentada, testes Python 3.11–3.13 e smoke test de release |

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
    J --> K[GitHub · GitLab · Slack · OTLP · S3 · PostgreSQL]
```

Cada trace é um diretório portátil:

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

Requisito: **Python 3.11 ou superior**.

### Linux e macOS

```bash
git clone https://github.com/wcristian799/Agent-Forensics.git
cd Agent-Forensics
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
af --version
af doctor
```

### Windows PowerShell

```powershell
git clone https://github.com/wcristian799/Agent-Forensics.git
cd Agent-Forensics
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -e .
af --version
af doctor
```

### Extras opcionais

```bash
pip install '.[s3]'        # AWS S3 e MinIO
pip install '.[postgres]'  # PostgreSQL
pip install '.[crypto]'    # AES-GCM
pip install '.[all]'       # todos os extras de runtime
pip install '.[dev]'       # testes, coverage e build
```

O núcleo não exige LangGraph, CrewAI, AutoGen, OpenAI Agents ou MCP. Os adapters usam duck typing e só registram eventos no formato estável do projeto.

## Quick start

### Demonstração completa em um comando

```bash
af demo
```

Esse comando executa um caso realista de ponta a ponta:

1. grava um agente com contexto deliberadamente obsoleto;
2. confirma que a execução original falha;
3. reproduz exit code e stdout;
4. localiza `ctx-stale-api-cache` como causa top-1;
5. eleva o sucesso de `0%` para `100%` ao remover/substituir a causa;
6. reduz as entradas de `4` para `1` com `ddmin`.

Saída resumida:

```text
Trace: .af/demo/traces/af_...
Original exit: 1; exact replay: True
Top cause: ctx-stale-api-cache [context.item]
Success: 0.0% -> 100.0% (lift +100.0%)
ddmin: 4 -> 1 inputs (75.0% removed)
```

### Fluxo em um projeto próprio

```bash
af record \
  --name refund-agent \
  --cwd . \
  --store .af/traces \
  --diagnosis-config diagnosis.json \
  -- python agent.py
```

```bash
af replay .af/traces/<trace-id>
af diagnose .af/traces/<trace-id> --trials 3 --workers 4
af minimize .af/traces/<trace-id>
af server --store .af/traces --listen 127.0.0.1:8765
```

## Visual da CLI

```text
record        Grava comando, eventos, stdout/stderr, Git e snapshots
inspect       Inspeciona manifesto, eventos, schema e integridade
replay        Reproduz localmente ou em Docker
diagnose      Testa intervenções e ranqueia a causa
minimize      Executa delta debugging (ddmin)
benchmark     Executa AgentFailBench
demo          Executa caso completo record → replay → diagnose → ddmin
proxy         Grava/reproduz HTTP cassettes
web           Abre explorador de um trace
server        Dashboard + REST API + OpenAPI
checkpoint    Cria/restaura archive, Git e OCI checkpoints
pack/unpack   Exporta/importa .aftrace verificado
verify        Confere schema e SHA-256
security      Criptografia, assinatura, auditoria e retenção
integrations  Status, GitHub, GitLab, Slack, webhook e CI summary
export        JSON, grafo causal e OpenTelemetry
upload        Local, S3/MinIO e PostgreSQL
cache         Estatísticas e limpeza do CAS incremental
corpus        Bridge para SWE-bench e corpora gravados
doctor        Diagnóstico do ambiente
sdk           Lista adapters e gera exemplo de instrumentação
```

## Intervenções avançadas

O motor opera sobre três tipos mutáveis:

| Tipo | Identificador | Intervenções |
|---|---|---|
| `context.item` | `item_id` | remover ou usar `replacement` |
| `agent.message` | `message_id` | remover ou substituir conteúdo |
| `tool.call` | `call_id` | remover ou substituir resultado |

Cada candidato é reexecutado `N` vezes. O relatório mede baseline, success rate, causal lift, repetibilidade, duração, erros e confiança operacional.

```bash
af diagnose <trace> --trials 5 --workers 8 --max-candidates 50
af diagnose <trace> --no-cache
```

O score de confiança não é uma prova matemática universal de causalidade; ele é uma medida operacional baseada no efeito observado e na repetibilidade dos trials.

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

### Adapters de frameworks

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

Adapters inclusos:

- `LangGraphAdapter`;
- `AG2Adapter` para AG2/AutoGen;
- `CrewAIAdapter`;
- `OpenAIAgentsAdapter`;
- `MCPClientAdapter`;
- `BaseAdapter` para frameworks próprios.

## Proxy e redação

### Gravar chamadas HTTP

```bash
af proxy \
  --listen 127.0.0.1:8787 \
  --upstream https://api.openai.com/v1 \
  --mode record \
  --cassette .af/openai.jsonl
```

Configure o `base_url` do cliente para `http://127.0.0.1:8787`.

### Reproduzir sem chamar o provedor

```bash
af proxy \
  --listen 127.0.0.1:8787 \
  --mode replay \
  --cassette .af/openai.jsonl
```

`auto` reproduz hits e grava misses. O proxy aceita GET, POST, PUT, PATCH, DELETE, HEAD e OPTIONS, com limite de request de 32 MiB.

O trace aplica redação em:

- `Authorization`, API keys, tokens e passwords;
- cookies e session IDs;
- JWTs;
- chaves privadas PEM;
- query parameters sensíveis;
- padrões customizados com `RedactionPolicy`.

As respostas da cassette são preservadas byte a byte para replay determinístico. A cassette pode conter dados sensíveis e deve ser protegida.

## API e UI

```bash
AF_SERVER_TOKEN='uma-senha-longa' \
  af server --store .af/traces --listen 0.0.0.0:8765
```

Bind fora de loopback é bloqueado sem Bearer token. Replay e diagnóstico via API permanecem desligados até adicionar `--allow-execution`.

Endpoints:

```text
GET  /api/v1/health
GET  /api/v1/metrics
GET  /api/v1/integrations
GET  /api/v1/openapi.json
GET  /api/v1/traces
GET  /api/v1/traces/{trace_id}
GET  /api/v1/traces/{trace_id}/events
GET  /api/v1/traces/{trace_id}/validate
GET  /api/v1/traces/{trace_id}/integrity
GET  /api/v1/traces/{trace_id}/artifacts/{name}
POST /api/v1/traces/{trace_id}/replay
POST /api/v1/traces/{trace_id}/diagnose
```

O dashboard mostra inventário, status, quantidade de eventos, duração, diagnósticos e links para o explorador causal de cada trace.

## Segurança e compliance

### Integridade e portabilidade

```bash
af verify <trace>
af pack <trace> --output trace.aftrace
af unpack trace.aftrace --store .af/imported
```

A importação rejeita path traversal, symlinks, devices, expansão excessiva, schema inválido e hashes divergentes.

### Criptografia AES-GCM opcional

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

```bash
af security verify-audit .af/traces/server-audit.jsonl
```

O servidor encadeia cada evento de execução ao hash do evento anterior.

### Retenção

```bash
af security purge --store .af/traces --older-than-days 30 --dry-run
af security purge --store .af/traces --older-than-days 30
```

Esses recursos ajudam controles técnicos, mas não substituem IAM, KMS, DLP, SIEM, análise jurídica ou governança da organização.

## Integrações

Veja o que está disponível e configurado na máquina, sem realizar chamadas externas:

```bash
af integrations status
af integrations status --json
```

### Frameworks agentivos

| Integração | Instrumentação |
|---|---|
| LangGraph | callbacks de run, chain, LLM, messages e tools |
| AG2 / AutoGen | mensagens entre agentes e tools |
| CrewAI | início/fim de tasks e outputs |
| OpenAI Agents SDK | lifecycle de agentes, mensagens e tools |
| MCP | descoberta e execução de tools |

### GitHub

Criar issue:

```bash
GITHUB_TOKEN=... af integrations github <trace> \
  --repo wcristian799/Agent-Forensics \
  --title "Agent failure diagnosis"
```

Comentar em issue ou PR:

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

### Webhook genérico e CI

```bash
af integrations webhook <trace> --url https://internal.example/hooks/agent-failure
af integrations ci-summary <trace> --output summary.md
```

No GitHub Actions, `ci-summary` usa `GITHUB_STEP_SUMMARY` quando a variável está disponível.

### OpenTelemetry

```bash
af export <trace> --format otel --output otel.json \
  --endpoint http://localhost:4318/v1/traces \
  --service-name coding-agent
```

### S3 e MinIO

```bash
af upload <trace> --backend s3 --bucket traces --prefix agent-forensics
```

```bash
AF_S3_ENDPOINT_URL=http://localhost:9000 \
  af upload <trace> --backend s3 --bucket traces --region us-east-1
```

### PostgreSQL

```bash
AF_DATABASE_URL='postgresql://user:pass@localhost/forensics' \
  af upload <trace> --backend postgres
```

Uma stack local de PostgreSQL, MinIO e OpenTelemetry Collector está em [`docker-compose.integrations.yml`](docker-compose.integrations.yml).

Credenciais, buckets, bancos e serviços externos não são distribuídos dentro do repositório.

## Performance

### Paralelismo e cache

```bash
af diagnose <trace> --trials 5 --workers 8
af diagnose <trace> --trials 5 --workers 8   # reutiliza cache compatível
af diagnose <trace> --no-cache
```

### Snapshots content-addressed

Por padrão, `record` cria `workspace-before.cas.json`. Arquivos iguais reutilizam o mesmo blob SHA-256 entre traces.

```bash
af cache stats --root .af/cache/workspaces
af cache prune --root .af/cache/workspaces --max-bytes 1073741824
```

O `.aftrace` continua autocontido pelo archive tradicional. O CAS acelera execuções locais repetidas sem remover a portabilidade.

## Caso realista reproduzível

O comando `af demo` simula um agente que precisa escolher o endpoint atual de reembolso:

1. o contrato do repositório informa `/v2/refunds`;
2. uma cache antiga injeta `/v1/refund`;
3. o agente adota a última informação visível;
4. a execução falha;
5. o replay reproduz a falha;
6. o diagnóstico testa intervenções;
7. remover ou substituir `ctx-stale-api-cache` corrige a tarefa.

Resultado verificado:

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

Artefato: [`examples/case-study-v1.1.json`](examples/case-study-v1.1.json).

## Benchmark reproduzível

<p align="center"><img src="assets/benchmark-v1.svg" alt="AgentFailBench v1 results" width="820"></p>

```bash
af benchmark \
  --cases benchmarks/cases.json \
  --output benchmarks/results/v1.1.0 \
  --trials 3 \
  --workers 4
```

Resultado da release:

| Métrica | Resultado |
|---|---:|
| Casos controlados | 12 |
| Tipos de causa | 3 contextos, 5 mensagens, 4 tool results |
| Trials por intervenção | 3 |
| Intervenções | 48 |
| Execuções totais, incluindo baselines | 180 |
| Top-1 contrafactual | **100% (12/12)** |
| Heurística baseada em logs | **50% (6/12)** |
| Testes automatizados | **63 passando** |
| Statement coverage | **77%** |

O AgentFailBench é sintético e controlado. Ele demonstra que o mecanismo localiza causas conhecidas nesses fixtures; não afirma 100% de precisão em qualquer agente, modelo ou repositório real.

Relatórios:

- [`report.md`](benchmarks/results/v1.1.0/report.md);
- [`report.json`](benchmarks/results/v1.1.0/report.json);
- [`benchmark.svg`](benchmarks/results/v1.1.0/benchmark.svg).

## Corpora e SWE-bench

```bash
af corpus fetch --output swebench-rows.json --length 100
af corpus import-swebench swebench-rows.json --output corpus.jsonl
af corpus validate corpus.jsonl
af corpus evaluate corpus.jsonl --trials 3
```

O bridge não redistribui datasets, repositórios ou imagens externos. Para avaliação causal, o item precisa apontar para um trace gravado e uma causa esperada validada independentemente.

## Verificação da release

```bash
python -m pytest -q
python -m coverage run --source=agent_forensics -m pytest -q
python -m coverage report --fail-under=75
af benchmark --cases benchmarks/cases.json --output benchmark-results --trials 3 --workers 4
af demo --output .af/release-demo
./scripts/runtime_smoke.sh
./scripts/verify_release.sh
./scripts/wheel_smoke.sh
```

Verificado nesta release:

```text
Ran 63 tests
OK
TOTAL statement coverage: 77%
AgentFailBench: 12/12 top-1; baseline 6/12
Built-in real subprocess demo: OK
Clean wheel install: OK
Record → verify → replay → pack → unpack: OK
Encryption → decryption → signature verification: OK
Integration readiness matrix: OK
```

## Estabilidade e limites

- trace schema estável: `2.0`;
- REST API estável: `/api/v1`;
- releases `1.x` mantêm compatibilidade conforme [`docs/STABILITY.md`](docs/STABILITY.md);
- confiança é um score operacional, não causalidade matemática perfeita;
- replay de banco, clock, filas e serviços exige virtualização ou cassettes do ambiente;
- Docker é opcional e precisa estar instalado;
- S3, MinIO, PostgreSQL, GitHub, GitLab e Slack precisam de serviços e credenciais reais;
- respostas de cassette podem conter dados sensíveis;
- agentes estocásticos exigem trials suficientes;
- “stable” significa contrato documentado e suíte de verificação, não ausência absoluta de bugs.

## Desenvolvimento

```bash
make install
make test
make coverage
make benchmark
make build
make verify
make runtime-smoke
make wheel-smoke
```

Documentação:

- [Arquitetura](docs/ARCHITECTURE.md)
- [REST API](docs/API.md)
- [Integrações](docs/INTEGRATIONS.md)
- [Performance](docs/PERFORMANCE.md)
- [Segurança e compliance](docs/SECURITY_COMPLIANCE.md)
- [Threat model](docs/THREAT_MODEL.md)
- [Trace format](docs/TRACE_FORMAT.md)
- [Estabilidade](docs/STABILITY.md)
- [Pesquisa](docs/RESEARCH.md)
- [Contribuição](CONTRIBUTING.md)
- [Autores](AUTHORS.md)
- [Governança](docs/GOVERNANCE.md)

## Autor e mantenedor

<p align="center">
  <strong>Wellington Cristian (wcristian799)</strong><br>
  Criador, autor principal e mantenedor do Agent Forensics.
</p>

<p align="center">
  <a href="https://github.com/wcristian799">
    <img src="https://img.shields.io/badge/GitHub-wcristian799-181717?logo=github" alt="GitHub de Wellington Cristian">
  </a>
  <a href="https://www.linkedin.com/in/wellington-cristian-b3b7b3b2/">
    <img src="https://img.shields.io/badge/LinkedIn-Wellington%20Cristian-0A66C2?logo=linkedin" alt="LinkedIn de Wellington Cristian">
  </a>
</p>

O **Agent Forensics** foi idealizado e inicialmente desenvolvido por **Wellington Cristian**, com foco em confiabilidade, depuração causal, reprodutibilidade e observabilidade de agentes de inteligência artificial.

O projeto é mantido como software open source e aceita contribuições da comunidade por meio de issues e pull requests.

Documentos de autoria e governança:

- [Autores](AUTHORS.md)
- [Governança](docs/GOVERNANCE.md)
- [Como contribuir](CONTRIBUTING.md)
- [Política de segurança](SECURITY.md)
- [Como citar](CITATION.cff)

## Licença

Apache License 2.0. Consulte [`LICENSE`](LICENSE).

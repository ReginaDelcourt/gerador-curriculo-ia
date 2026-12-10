# 📋 Product Requirements Document (PRD)
## Produto: Gerador de Currículos Personalizados & Radar Inteligente de Vagas com IA

* **Versão:** 1.0
* **Status:** Em Produção (Streamlit Community Cloud)
* **Product Owner / Autora:** Regina Delcourt
* **Última Atualização:** Dezembro de 2026

---

## 1. Visão Geral e Problema Resolvido

### 1.1 Contexto
Candidatos multidisciplinares — especialmente na interseção entre **Dados, Engenharia, Gestão Ágil e Sustentabilidade (ESG)** — enfrentam dois gargalos principais em processos seletivos:
1. **Descoberta ineficiente de oportunidades:** Perda de tempo filtrando vagas antigas, encerradas ou desalinhadas em múltiplos portais.
2. **Triagem automatizada (ATS) e adaptação manual:** Adaptar manualmente um currículo para cada vaga consome horas e frequentemente falha nos filtros automáticos por falta de alinhamento semântico ou formatação incompatível com leitores de PDF.

### 1.2 Proposta de Valor
Uma aplicação web centralizada em **Python + Streamlit + Google Gemini API** que:
* Mapeia automaticamente vagas abertas nos **últimos 7 dias** em portais nacionais e internacionais, ranqueando-as por aderência ao perfil real do candidato.
* Avalia objetivamente o índice de compatibilidade (*Match Score*) de qualquer vaga e gera um **currículo em PDF otimizado para ATS** sem alucinações, além de mensagens de abordagem para recrutadores e respostas estruturadas para formulários.

---

## 2. Personas e Perfis de Acesso

| Perfil | Descrição | Comportamento do Sistema |
| :--- | :--- | :--- |
| **Proprietária (Admin)** | Autora utilizando o app via GitHub Codespaces ou navegador externo (Streamlit Cloud) autenticado por senha. | Carrega automaticamente a `GEMINI_API_KEY` e o `perfil_mestre.md` completos via variáveis de ambiente ou `st.secrets`. |
| **Visitante (Portfólio / Recrutador)** | Usuário externo avaliando o projeto no link público. | Visualiza um `perfil_mestre_exemplo.md` (ou faz upload do próprio `.md`/`.txt`) e insere sua própria chave gratuita da API Gemini na sessão. |

---

## 3. Requisitos Funcionais (RF)

### Módulo 1: Gerador de Currículo & Materiais de Candidatura (Aba 1)

* **RF01 — Entrada de Vaga e Idioma:** O sistema deve permitir colar a descrição completa de uma vaga e selecionar o idioma de saída (**Português** ou **Inglês**).
* **RF02 — Cálculo de Índice de Aderência (*Match Score*):** Antes de liberar o currículo, a IA deve calcular uma nota de `0 a 100%` ponderando:
  * Requisitos técnicos e stack (50%)
  * Experiência e projetos equivalentes (30%)
  * Domínio de negócio e senioridade (20%)
* **RF03 — Trava Inteligente de Decisão (`> 75%`):**
  * **Se `score > 75%`:** O currículo personalizado e o botão de download em PDF são exibidos automaticamente.
  * **Se `score <= 75%`:** O sistema exibe o diagnóstico (justificativa, pontos fortes e lacunas) e exige confirmação explícita do usuário (*"Sim, gerar mesmo assim"* ou *"Não gerar"*) antes de gerar o documento.
* **RF04 — Fidelidade Factual e Anti-Extrapolação:** A IA está estritamente proibida de inventar experiências ou transferir o tempo total de carreira para especialidades recentes (ex: atribuir 15 anos de gestão de projetos a arquitetura de dados), bem como de incorporar requisitos da vaga ausentes no perfil_mestre.md.
* **RF05 — Continuidade Cronológica:** Experiências profissionais intermediárias não devem ser omitidas para evitar lacunas temporais (recebem 1 linha resumida quando pouco aderentes e 3–4 destaques detalhados quando altamente aderentes).
* **RF06 — Exportação PDF Otimizada para ATS (`gerador_pdf.py`):**
  * Layout linear de coluna única (sem tabelas complexas ou caixas gráficas que quebrem leitores ATS).
  * Fontes padrão universais (`Helvetica`), texto 100% selecionável e quebra de linha por palavra (`wrapmode="WORD"`).
  * Sanitização automática de caracteres Unicode/em-dash para compatibilidade com codificação `Latin-1`.
* **RF07 — Materiais Complementares Sob Demanda:**
  * **Mensagem / E-mail para Recrutador:** Gera sugestão de assunto e texto curto (máx. 3 parágrafos) conectando projetos reais às dores da vaga.
  * **Texto "Sobre Você":** Gera apresentação em primeira pessoa respeitando rigorosamente o limite máximo de **1.500 caracteres** (padrão Gupy/Workday/Greenhouse).

### Módulo 2: Radar Inteligente de Vagas (Aba 2)

* **RF08 — Busca Multi-Fonte:** O sistema deve consultar oportunidades abertas em portais do Brasil (LinkedIn Jobs, Gupy, Greenhouse, Vagas.com via `ddgs` e repositórios GitHub BR) e APIs públicas remotas (Remotive, Arbeitnow).
* **RF09 — Filtro Temporal Estrito (Últimos 7 Dias):** Apenas vagas publicadas há **no máximo 7 dias** devem ser exibidas. Vagas antigas ou com sinais de encerramento (*"vaga encerrada"*, *"no longer accepting applications"*) devem ser descartadas antes do ranqueamento.
* **RF10 — Indicador de Antiguidade:** Cada card de vaga deve exibir há quantos dias a oportunidade está aberta (`Publicada hoje`, `Há X dias` ou `Últimos 7 dias`).
* **RF11 — Filtro de Modalidade e Localidade:** O usuário pode filtrar por **Remoto**, **Híbrido**, **Presencial** ou **Todos**, aplicando filtro geográfico por cidade/estado (padrão: `Rio de Janeiro`) quando a modalidade não for exclusivamente remota.
* **RF12 — Ranqueamento Semântico:** O Gemini deve filtrar links inválidos, extrair cargo e empresa, atribuir nota de aderência (`0 a 100%`) e ordenar as top 15 vagas da maior para a menor compatibilidade.

---

## 4. Requisitos Não-Funcionais (RNF) e Arquitetura

* **RNF01 — Privacidade e Segurança de Dados:**
  * Dados pessoais (`perfil_mestre.md`) e chaves (`.env`) são bloqueados via `.gitignore` e nunca são versionados no repositório público.
  * Chaves inseridas por visitantes na barra lateral existem apenas na memória da sessão (`st.session_state`) e não são persistidas em disco ou banco de dados.
* **RNF02 — Resiliência de API e Fallback:**
  * Todas as chamadas à API do Google Gemini utilizam saída estruturada (`response_mime_type="application/json"`), baixa temperatura (`0.2`) e política de *retry* automático com *fallback* entre modelos (`gemini-2.5-flash` e `gemini-3.5-flash-lite`) em caso de indisponibilidade (`503`) ou limite de cota (`429`).
* **RNF03 — Separação de Responsabilidades:**
  * `app.py`: Interface de usuário, controle de estado, autenticação e prompts.
  * `gerador_pdf.py`: Regras tipográficas, paginação e renderização PDF.
  * `buscador_vagas.py`: Coleta web, filtro temporal/geográfico e ranqueamento de vagas.

---

## 5. Critérios de Aceite (Definition of Done)

- [x] O aplicativo diferencia automaticamente ambiente local (Codespaces), Modo Proprietário autenticado e Visitante público.
- [x] Currículos com aderência `<= 75%` bloqueiam a geração automática e solicitam confirmação explícita.
- [x] O PDF gerado não apresenta cortes horizontais de palavras nem falhas de acentuação em português ou inglês.
- [x] O texto *"Sobre você"* nunca ultrapassa 1.500 caracteres e exibe contador em tempo real.
- [x] O Radar de Vagas retorna exclusivamente oportunidades abertas nos últimos 7 dias com link direto funcional.

---

## 6. Roadmap Futuro (Backlog de Evolução)

* **v1.1 — Integração Direta Aba 2 -> Aba 1:** Botão *"Gerar Currículo para esta Vaga"* diretamente nos cards do Radar de Vagas, preenchendo automaticamente a descrição na Aba 1.
* **v1.2 — Rastreador de Candidaturas (Kanban):** Exportação em CSV/Excel ou integração com Supabase para registrar vagas aplicadas, datas e status de retorno.
* **v1.3 — Análise Comparativa de Lacunas (Skill Gap):** Sugestão automatizada de palavras-chave técnicas para adicionar ao LinkedIn com base nas últimas 10 vagas analisadas.

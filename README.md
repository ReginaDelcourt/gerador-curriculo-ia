# 📄 Gerador de Currículo Personalizado & Radar de Vagas com IA (GenAI & ATS)

Aplicação web desenvolvida em **Python** e **Streamlit**, integrada à **API oficial do Google Gemini (`google-genai`)**, para automatizar tanto a **descoberta de vagas recentes aderentes ao perfil** quanto a **triagem de aderência (*Match Score*) e geração de currículos em PDF** otimizados para sistemas de recrutamento (ATS).

---

## 🎯 Problema Resolvido

Encontrar vagas realmente compatíveis e adaptar manualmente o currículo para cada oportunidade consome horas e frequentemente falha nos filtros automáticos de palavras-chave (ATS). Esta plataforma integra duas etapas em um único fluxo:

1. **Radar Inteligente de Vagas (Aba 2):** Busca oportunidades abertas nos **últimos 7 dias** em portais nacionais e internacionais, filtrando por cargo, modalidade e localidade, e ranqueia automaticamente pela compatibilidade com o candidato.
2. **Triagem & Currículo Sob Medida (Aba 1):** Avalia objetivamente a aderência antes da candidatura e gera um currículo em **PDF** utilizando exclusivamente experiências, projetos e métricas reais do candidato relevantes para aquela posição.

---

## ✨ Funcionalidades Principais

### 🔎 Aba 1: Gerador de Currículo & Materiais de Candidatura
* **Índice de Aderência (*Match Score*):** Calcula uma nota de `0 a 100%` ponderando requisitos técnicos (50%), experiência/projetos equivalentes (30%) e domínio de negócio/senioridade (20%), exibindo justificativa, pontos fortes e lacunas.
* **Trava Inteligente de Decisão (> 75%):**
  * Se a aderência for **superior a 75%**, o currículo é gerado e liberado automaticamente.
  * Se for **igual ou inferior a 75%**, o sistema exibe o diagnóstico detalhado e pergunta se o usuário deseja gerar o currículo mesmo assim.
* **Geração de PDF Otimizado para ATS (`fpdf2`):** Exporta documento PDF limpo, paginado, com quebra inteligente de palavras (`wrapmode="WORD"`) e texto 100% selecionável.
* **Suporte Bilíngue:** Gera currículo e textos de apoio em **Português** ou **Inglês**.
* **Materiais Complementares Sob Demanda:**
  * **Mensagem / E-mail para Recrutador:** Abordagem objetiva com sugestão de assunto conectando projetos reais às necessidades da vaga.
  * **Texto "Sobre Você" (até 1.500 caracteres):** Apresentação em primeira pessoa respeitando rigorosamente o limite de caracteres de plataformas como Gupy, Workday e Greenhouse.

### 🚀 Aba 2: Radar Inteligente de Vagas
* **Busca Multi-Fonte (Brasil & Exterior):** Consulta vagas abertas em portais de recrutamento (LinkedIn Jobs, Gupy, Greenhouse, Vagas.com) e APIs públicas (GitHub Vagas BR, Remotive, Arbeitnow).
* **Filtro Temporal Estrito (Últimos 7 Dias):** Descarta vagas antigas ou encerradas e exibe há quantos dias cada oportunidade foi publicada.
* **Filtros de Modalidade e Localidade:** Suporte a busca **Remota**, **Híbrida**, **Presencial** ou **Todas**, com filtro geográfico por cidade/estado.
* **Ranqueamento Semântico com IA:** O Gemini avalia cada vaga encontrada frente ao perfil do candidato, atribuindo nota de aderência e justificativa do *match*.

### 🔐 Arquitetura Híbrida de Segurança e Acesso
* **Modo Visitante (Portfólio Público):** Permite que qualquer usuário teste a ferramenta com o perfil de exemplo ou faça upload do próprio `.md`/`.txt` utilizando sua chave gratuita do Google AI Studio.
* **Modo Proprietário & Codespaces:** Carrega automaticamente credenciais e perfil mestre via variáveis de ambiente ou `st.secrets` protegidos por senha.

---

## 🛠️ Stack Tecnológica

* **Linguagem:** Python 3.11+
* **Interface Web:** Streamlit
* **Inteligência Artificial:** Google Gemini API (`google-genai` — modelos `gemini-2.5-flash` e `gemini-3.5-flash-lite`)
* **Busca & Coleta de Vagas:** `ddgs` (DuckDuckGo Search) + APIs REST públicas (`urllib` / JSON)
* **Geração de PDF:** `fpdf2`
* **Ambiente & Deploy:** Git, GitHub, GitHub Codespaces, Streamlit Community Cloud

---

## 📂 Estrutura do Projeto

```text
gerador-curriculo-ia/
├── app.py                     # Interface Streamlit (2 abas), autenticação e orquestração Gemini
├── buscador_vagas.py          # Motor de busca de vagas (últimos 7 dias) e ranqueamento por IA
├── gerador_pdf.py             # Motor de renderização e formatação do currículo em PDF
├── perfil_mestre.md           # Base de dados completa da carreira (ignorado no Git por privacidade)
├── perfil_mestre_exemplo.md   # Modelo de estrutura para demonstração pública
├── requirements.txt           # Dependências do projeto
├── .gitignore                 # Proteção de chaves (.env) e dados pessoais
└── README.md                  # Documentação do projeto
```

---

## 🚀 Como Executar Localmente ou no Codespaces

### 1. Clone o repositório e instale as dependências
```bash
git clone https://github.com
cd gerador-curriculo-ia
pip install -r requirements.txt
```

### 2. Configure sua chave da API do Google Gemini
Crie uma variável de ambiente `GEMINI_API_KEY` (nos *Secrets* do GitHub Codespaces, no Streamlit Cloud ou em um arquivo `.env` na raiz):
```env
GEMINI_API_KEY=sua_chave_aqui
```

### 3. Inicie a aplicação
```bash
streamlit run app.py
```

---

## 👩‍💻 Autora

Desenvolvido por **Regina Delcourt** — Engenheira Civil Ambiental, Doutora e Pós-Doutora (PUC-Rio), Pós-Graduada em Data Science & Analytics e Especialista em Inteligência de Dados, Sustentabilidade (ESG/GRI) e Gestão de Projetos.

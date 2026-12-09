# gerador-curriculo-ia
# 📄 Gerador Automatizado de Currículos Personalizados com IA (GenAI & ATS)

Aplicação web desenvolvida em **Python** e **Streamlit**, integrada à **API oficial do Google Gemini (`google-genai`)**, para automatizar a triagem de aderência (*Match Score*) e a geração de currículos personalizados em **PDF** otimizados para sistemas de recrutamento (ATS).

---

## 🎯 Problema Resolvido

Adaptar manualmente um currículo para cada oportunidade consome tempo e frequentemente falha nos filtros automáticos de palavras-chave (ATS). Este sistema cruza uma base completa e estruturada de trajetória profissional (`perfil_mestre.md`) com a descrição da vaga desejada para:

1. **Avaliar objetivamente a aderência** antes da candidatura, evitando perda de tempo com vagas desalinhadas.
2. **Gerar um currículo sob medida sem alucinações**, selecionando apenas experiências, projetos e competências reais do candidato relevantes para aquela posição.
3. **Acelerar etapas complementares** da candidatura com mensagens diretas para recrutadores e respostas estruturadas para formulários.

---

## ✨ Funcionalidades Principais

* **🔍 Índice de Aderência (*Match Score*):** Calcula uma nota de `0 a 100%` ponderando requisitos técnicos (50%), experiência/projetos equivalentes (30%) e domínio de negócio/senioridade (20%), exibindo justificativa, pontos fortes e lacunas.
* **🚦 Trava Inteligente de Decisão (> 75%):**
  * Se a aderência for **superior a 75%**, o currículo é gerado e liberado automaticamente.
  * Se for **igual ou inferior a 75%**, o sistema exibe o diagnóstico detalhado e pergunta se o usuário deseja gerar o currículo mesmo assim.
* **📑 Geração de PDF Otimizado para ATS (`fpdf2`):** Exporta um documento PDF limpo, paginado, com quebra de linha inteligente (`wrapmode="WORD"`) e texto 100% selecionável para leitura por robôs de triagem.
* **🌎 Suporte Bilíngue:** Gera o currículo e os textos de apoio em **Português** ou **Inglês**.
* **✉️ Materiais Complementares Sob Demanda:**
  * **Mensagem / E-mail para Recrutador:** Gera uma abordagem objetiva com sugestão de assunto conectando projetos reais às necessidades da vaga.
  * **Texto "Sobre Você" (até 1.500 caracteres):** Gera apresentação em primeira pessoa respeitando rigorosamente o limite de caracteres exigido por plataformas de recrutamento (Gupy, Workday, Greenhouse, etc.).
* **🛡️ Resiliência de API:** Implementa saída estruturada em JSON (`response_mime_type="application/json"`), baixa temperatura para fidelidade factual e lógica automática de *retry* e *fallback* entre modelos Gemini.

---

## 🛠️ Stack Tecnológica

* **Linguagem:** Python 3.11+
* **Interface Web:** Streamlit
* **Inteligência Artificial:** Google Gemini API (`google-genai`)
* **Geração de PDF:** `fpdf2`
* **Ambiente & Versionamento:** Git, GitHub, GitHub Codespaces

---

## 📂 Estrutura do Projeto

```text
gerador-curriculo-ia/
├── app.py                     # Interface Streamlit, integração Gemini e fluxo de decisão
├── gerador_pdf.py             # Motor de renderização e formatação do currículo em PDF
├── perfil_mestre.md           # Base de dados completa da carreira (ignorado no Git por privacidade)
├── perfil_mestre_exemplo.md   # Modelo de estrutura para novos usuários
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
Crie uma variável de ambiente `GEMINI_API_KEY` (nos *Secrets* do GitHub Codespaces ou em um arquivo `.env` na raiz):
```env
GEMINI_API_KEY=sua_chave_aqui
```

### 3. Crie seu arquivo `perfil_mestre.md`
Preencha o arquivo `perfil_mestre.md` na raiz do projeto com seu resumo, experiências profissionais, projetos de portfólio, formação, certificações e habilidades técnicas.

### 4. Inicie a aplicação
```bash
streamlit run app.py
```

---

## 👩‍💻 Autora

Desenvolvido por **Regina Delcourt** — Engenheira Civil Ambiental, Doutora e Pós-Doutora (PUC-Rio), Pós-Graduada em Data Science & Analytics e Especialista em Inteligência de Dados, Sustentabilidade (ESG/GRI) e Gestão de Projetos.

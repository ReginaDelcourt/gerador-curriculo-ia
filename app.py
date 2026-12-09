import os
import json
import time
import streamlit as st
from google import genai
from google.genai import types
from gerador_pdf import criar_pdf_curriculo

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

st.set_page_config(page_title="Gerador de Currículo IA", page_icon="📄", layout="wide")

st.title("📄 Gerador de Currículo Personalizado com IA")
st.markdown("Cole a descrição da vaga abaixo para avaliar sua **aderência**, gerar o currículo em **PDF** e criar textos de candidatura.")

def carregar_perfil_local():
    for caminho in ["perfil_mestre.md", "perfil_mestre_exemplo.md"]:
        if os.path.exists(caminho):
            with open(caminho, "r", encoding="utf-8") as file:
                return file.read(), caminho
    return "", None

# --- BARRA LATERAL: CONFIGURAÇÃO DO USUÁRIO ---
with st.sidebar:
    st.header("⚙️ Configuração")
    
    # Detecta se está rodando dentro do seu GitHub Codespaces
    no_codespaces = os.environ.get("CODESPACES") == "true"
    
    # Verifica se existe senha de admin configurada nos Secrets do Streamlit Cloud
    senha_admin_secret = ""
    try:
        senha_admin_secret = st.secrets.get("ADMIN_PASSWORD", "")
    except Exception:
        pass

    senha_digitada = ""
    if senha_admin_secret and not no_codespaces:
        senha_digitada = st.text_input(
            "🔐 Modo Proprietário (opcional):", 
            type="password", 
            placeholder="Digite sua senha pessoal..."
        )

    modo_proprietario = bool(senha_admin_secret and senha_digitada == senha_admin_secret)

    if no_codespaces:
        st.success("🔑 Ambiente Codespaces: chave e perfil carregados automaticamente.")
        api_key = os.environ.get("GEMINI_API_KEY", "")
        texto_padrao, _ = carregar_perfil_local()
    elif modo_proprietario:
        st.success("✅ Modo Proprietário ativado! Usando sua chave e perfil salvos.")
        api_key = st.secrets.get("GEMINI_API_KEY", "")
        texto_padrao = st.secrets.get("PERFIL_MESTRE", "")
    else:
        # Visitante no Streamlit Cloud: vê apenas o campo para colar a própria chave
        api_key = st.text_input(
            "Sua chave da API do Google Gemini:",
            type="password",
            placeholder="Cole sua GEMINI_API_KEY aqui...",
            help="Sua chave não é armazenada; ela é usada apenas durante esta sessão."
        )
        st.caption("Crie sua chave gratuita no [Google AI Studio](https://google.com).")
        texto_padrao, _ = carregar_perfil_local()

    st.divider()
    st.subheader("👤 Perfil Base")
    
    arquivo_upload = st.file_uploader("Enviar perfil (.md ou .txt):", type=["md", "txt"])
    if arquivo_upload is not None:
        texto_padrao = arquivo_upload.read().decode("utf-8")

    perfil_mestre = st.text_area(
        "Conteúdo do Perfil Mestre:",
        value=texto_padrao,
        height=280
    )

# Inicializa estados da sessão
for chave, valor_padrao in {
    "resultado_completo": None,
    "exibir_curriculo": False,
    "idioma_gerado": "Português",
    "vaga_salva": "",
    "mensagem_recrutador": None,
    "texto_sobre_voce": None
}.items():
    if chave not in st.session_state:
        st.session_state[chave] = valor_padrao

# Função genérica de chamada com retry e fallback entre modelos
def executar_gemini(client, prompt, formato_json=True, temperatura=0.2, rapido=False):
    # Para textos curtos (mensagem e 'sobre você'), prioriza o modelo lite que responde em ~2 segundos
    if rapido:
        modelos_disponiveis = ["gemini-3.5-flash-lite", "gemini-3.8-flash"]
    else:
        modelos_disponiveis = ["gemini-3.8-flash", "gemini-3.5-flash-lite"]
    
    config_params = {"temperature": temperatura}
    if formato_json:
        config_params["response_mime_type"] = "application/json"
    if rapido:
        config_params["max_output_tokens"] = 700

    ultimo_erro = ""
    for modelo in modelos_disponiveis:
        for tentativa in range(2):
            try:
                response = client.models.generate_content(
                    model=modelo,
                    contents=prompt,
                    config=types.GenerateContentConfig(**config_params)
                )
                if formato_json:
                    return json.loads(response.text), modelo
                return response.text, modelo
            except Exception as e:
                ultimo_erro = str(e)
                if any(cod in ultimo_erro for cod in ["503", "UNAVAILABLE", "429"]):
                    time.sleep(1)
                    continue
                else:
                    break
    raise RuntimeError(f"Servidores ocupados. Detalhe: {ultimo_erro}")

def analisar_e_gerar_tudo(client, perfil, vaga, idioma):
    prompt = f"""
    Você é um especialista sênior em recrutamento técnico e sistemas ATS.
    Realize DUAS tarefas em uma única resposta JSON usando EXCLUSIVAMENTE os dados do PERFIL MESTRE:

    TAREFA 1 (Triagem de Aderência):
    Avalie o índice de aderência (0 a 100) entre o PERFIL MESTRE e a VAGA ALVO (Requisitos/Stack 50%, Experiência/Projetos 30%, Negócio/Senioridade 20%).

    TAREFA 2 (Currículo Personalizado):
    Crie o currículo otimizado para a VAGA ALVO no idioma {idioma}, sem inventar dados, priorizando experiências e projetos aderentes.

    REGRAS RÍGIDAS:
    1. NÃO INVENTE experiências, empresas, datas, ferramentas ou métricas que não estejam no Perfil Mestre.
    2. NÃO OMITA experiências profissionais intermediárias para evitar lacunas cronológicas: mantenha todas as experiências relevantes e intermediárias em ordem cronológica reversa. Para experiências muito aderentes à vaga, inclua 3 a 4 destaques detalhados; para experiências intermediárias menos aderentes (ex: gestão educacional, consultorias antigas), inclua apenas 1 destaque resumido de 1 linha. Estágios antigos podem ser omitidos.
    3. Incorpore palavras-chave da vaga naturalmente no resumo e nos tópicos.
    4. Escreva todo o conteúdo no idioma: {idioma}.

    Retorne APENAS um objeto JSON válido com esta estrutura exata:
    {{
      "analise": {{
        "score": 85,
        "justificativa": "Resumo direto de 2 linhas explicando a nota.",
        "pontos_fortes": ["Ponto forte 1", "Ponto forte 2"],
        "lacunas": ["Lacuna 1", "Lacuna 2"]
      }},
      "curriculo": {{
        "cabecalho": {{
          "nome": "Nome Completo",
          "titulo_alvo": "Cargo Alvo alinhado à vaga",
          "contato": "Cidade, Estado | Telefone | E-mail",
          "links": "LinkedIn | GitHub/Portfólio"
        }},
        "resumo": "Parágrafo objetivo de 3 a 4 linhas focado na vaga.",
        "habilidades": [
          {{"categoria": "Ex: Dados & BI", "itens": "Python, SQL, Power BI, Databricks"}}
        ],
        "experiencias": [
          {{
            "cargo": "Nome do Cargo",
            "empresa": "Nome da Empresa",
            "periodo": "MM/AAAA - MM/AAAA",
            "destaques": [
              "Verbo de ação + tarefa realizada + resultado/ferramenta."
            ]
          }}
        ],
        "projetos": [
          {{
            "nome": "Nome do Projeto (Stack)",
            "descricao": "Resumo de 1 a 2 linhas do problema resolvido e resultado."
          }}
        ],
        "formacao": [
          "Curso - Instituição (Ano)"
        ],
        "certificacoes": [
          "Nome do Curso/Certificação - Instituição (Ano)"
        ]
      }}
    }}

    ---
    PERFIL MESTRE:
    {perfil}

    ---
    VAGA ALVO:
    {vaga}
    """
    return executar_gemini(client, prompt, formato_json=True, temperatura=0.2)

def gerar_mensagem_recrutador(client, perfil, vaga, idioma):
    prompt = f"""
    Você é um especialista em recolocação e comunicação estratégica para profissionais de tecnologia e dados.
    Escreva uma mensagem curta, objetiva e cordial para enviar por e-mail ou LinkedIn ao recrutador/gestor desta vaga, usando EXCLUSIVAMENTE fatos reais do PERFIL MESTRE.

    Regras:
    - Idioma: {idioma}.
    - Inclua uma sugestão de Assunto (Subject) na primeira linha.
    - Vá direto ao ponto: conecte a dor principal da vaga a 1 ou 2 projetos/experiências concretas do candidato.
    - Tom profissional, humano e sem clichês ("venho por meio desta", "sou apaixonado por desafios").
    - Máximo de 3 parágrafos curtos + chamada para conversa.

    ---
    PERFIL MESTRE:
    {perfil}

    ---
    VAGA ALVO:
    {vaga}
    """
    return executar_gemini(client, prompt, formato_json=False, temperatura=0.4, rapido=True)

def gerar_sobre_voce(client, perfil, vaga, idioma):
    prompt = f"""
    Você é um especialista em processos seletivos. Responda à pergunta de formulário de candidatura:
    "A empresa quer saber mais sobre você."

    Regras RÍGIDAS:
    - Idioma: {idioma}.
    - LIMITE MÁXIMO ABSOLUTO: 1400 caracteres (com espaços). Nunca ultrapasse 1500 caracteres.
    - Escreva em primeira pessoa ("Eu..."), de forma envolvente, clara e profissional.
    - Conecte sua trajetória, transição/evolução para dados e projetos práticos diretamente aos requisitos da VAGA ALVO, sem inventar informações que não estejam no PERFIL MESTRE.
    - Retorne apenas o texto pronto para colar no formulário, sem títulos ou comentários extras.

    ---
    PERFIL MESTRE:
    {perfil}

    ---
    VAGA ALVO:
    {vaga}
    """
    return executar_gemini(client, prompt, formato_json=False, temperatura=0.35, rapido=True)

# Layout em duas colunas
col1, col2 = st.columns([1, 1])

with col1:
    st.subheader("1. Descrição da Vaga")
    descricao_vaga = st.text_area(
        "Cole aqui os requisitos, responsabilidades e descrição completa da vaga:",
        height=350,
        placeholder="Ex: Buscamos Analista de Dados Pleno com experiência em SQL, Python, Power BI..."
    )
    
    idioma_saida = st.selectbox("Idioma de saída:", ["Português", "Inglês"])
    
    analisar_btn = st.button("🔍 Analisar Aderência e Gerar", type="primary", use_container_width=True)

with col2:
    st.subheader("2. Diagnóstico e Materiais da Candidatura")
    
    if analisar_btn:
        if not api_key:
            st.error("Por favor, informe sua chave da API do Gemini.")
        elif not perfil_mestre:
            st.error("Arquivo `perfil_mestre.md` não encontrado na raiz do projeto.")
        elif not descricao_vaga.strip():
            st.warning("Cole a descrição da vaga antes de analisar.")
        else:
            st.session_state.resultado_completo = None
            st.session_state.exibir_curriculo = False
            st.session_state.mensagem_recrutador = None
            st.session_state.texto_sobre_voce = None
            st.session_state.idioma_gerado = idioma_saida
            st.session_state.vaga_salva = descricao_vaga
            
            client = genai.Client(api_key=api_key)
            
            with st.spinner("Analisando aderência e preparando currículo..."):
                try:
                    resultado, modelo_usado = analisar_e_gerar_tudo(client, perfil_mestre, descricao_vaga, idioma_saida)
                    st.session_state.resultado_completo = resultado
                    score = resultado.get("analise", {}).get("score", 0)
                    
                    if score > 75:
                        st.session_state.exibir_curriculo = True
                        st.toast(f"Concluído com {modelo_usado}!", icon="✅")
                except Exception as e:
                    st.error(f"Erro ao processar: {e}")

    # Exibe o diagnóstico e controla a regra dos 75%
    if st.session_state.resultado_completo:
        analise = st.session_state.resultado_completo.get("analise", {})
        dados = st.session_state.resultado_completo.get("curriculo", {})
        score = analise.get("score", 0)
        
        st.metric(
            label="Índice de Aderência à Vaga",
            value=f"{score}%",
            delta="Alta aderência (> 75%)" if score > 75 else "Abaixo do corte (<= 75%)",
            delta_color="normal" if score > 75 else "inverse"
        )
        st.progress(min(max(int(score), 0), 100) / 100)
        st.info(analise.get("justificativa", ""))
        
        with st.expander("Ver pontos fortes e lacunas identificadas", expanded=(score <= 75)):
            st.markdown("**✅ Pontos Fortes:**")
            for pf in analise.get("pontos_fortes", []):
                st.markdown(f"- {pf}")
            st.markdown("**⚠️ Lacunas / Pontos de Atenção:**")
            for lac in analise.get("lacunas", []):
                st.markdown(f"- {lac}")

        # Regra: se <= 75% e ainda não confirmou, pergunta antes de mostrar/baixar
        if score <= 75 and not st.session_state.exibir_curriculo:
            st.warning(f"⚠️ A aderência calculada foi de **{score}%** (igual ou inferior a 75%). Gostaria de gerar o currículo mesmo assim?")
            
            col_sim, col_nao = st.columns(2)
        # Regra: se <= 75% e ainda não confirmou, pergunta antes de mostrar/baixar
        if score <= 75 and not st.session_state.exibir_curriculo:
            st.warning(f"⚠️ A aderência calculada foi de **{score}%** (igual ou inferior a 75%). Gostaria de gerar o currículo mesmo assim?")
            
            col_sim, col_nao = st.columns(2)
            with col_sim:
                if st.button("✅ Sim, gerar mesmo assim", type="primary", use_container_width=True):
                    st.session_state.exibir_curriculo = True
                    st.rerun()
            with col_nao:
                if st.button("❌ Não gerar", use_container_width=True):
                    st.session_state.resultado_completo = None
                    st.session_state.exibir_curriculo = False
                    st.rerun()

        # Exibe o currículo, download e botões extras se aprovado (>75%) ou confirmado
        if st.session_state.exibir_curriculo and dados:
            st.divider()
            pdf_bytes = criar_pdf_curriculo(dados, st.session_state.idioma_gerado)
            nome_arquivo = f"Curriculo_{dados.get('cabecalho', {}).get('nome', 'Candidato').replace(' ', '_')}.pdf"
            
            st.download_button(
                label="📥 Baixar Currículo em PDF",
                data=pdf_bytes,
                file_name=nome_arquivo,
                mime="application/pdf",
                type="primary",
                use_container_width=True
            )
            
            # --- NOVOS BOTÕES DE TEXTOS COMPLEMENTARES ---
            st.markdown("#### ✨ Materiais Complementares")
            col_msg, col_sobre = st.columns(2)
            
            with col_msg:
                if st.button("✉️ Gerar mensagem para recrutador?", use_container_width=True):
                    client = genai.Client(api_key=api_key)
                    with st.spinner("Escrevendo mensagem/e-mail..."):
                        try:
                            msg_texto, _ = gerar_mensagem_recrutador(
                                client, perfil_mestre, st.session_state.vaga_salva, st.session_state.idioma_gerado
                            )
                            st.session_state.mensagem_recrutador = msg_texto
                        except Exception as e:
                            st.error(f"Erro ao gerar mensagem: {e}")

            with col_sobre:
                if st.button("📝 Gerar texto 'Sobre você' (até 1500 carac.)?", use_container_width=True):
                    client = genai.Client(api_key=api_key)
                    with st.spinner("Escrevendo apresentação..."):
                        try:
                            sobre_texto, _ = gerar_sobre_voce(
                                client, perfil_mestre, st.session_state.vaga_salva, st.session_state.idioma_gerado
                            )
                            st.session_state.texto_sobre_voce = sobre_texto[:1500]
                        except Exception as e:
                            st.error(f"Erro ao gerar texto: {e}")

            # Exibe a Mensagem para Recrutador, se gerada
            if st.session_state.mensagem_recrutador:
                st.markdown("**✉️ Mensagem / E-mail para Recrutador (clique no ícone à direita para copiar):**")
                st.code(st.session_state.mensagem_recrutador, language=None)

            # Exibe o Texto "Sobre Você", se gerado
            if st.session_state.texto_sobre_voce:
                qtd_chars = len(st.session_state.texto_sobre_voce)
                st.markdown(f"**📝 Resposta: 'A empresa quer saber mais sobre você' ({qtd_chars}/1500 caracteres):**")
                st.code(st.session_state.texto_sobre_voce, language=None)
            
            st.divider()
            
            # Pré-visualização limpa do currículo na tela
            cab = dados.get("cabecalho", {})
            st.markdown(f"### {cab.get('nome', '')}")
            st.caption(f"**{cab.get('titulo_alvo', '')}** | {cab.get('contato', '')}")
            st.write(dados.get("resumo", ""))
            
            st.markdown("**Habilidades Técnicas**")
            for h in dados.get("habilidades", []):
                st.markdown(f"- **{h.get('categoria')}:** {h.get('itens')}")
                
            st.markdown("**Experiência Profissional**")
            for exp in dados.get("experiencias", []):
                st.markdown(f"**{exp.get('cargo')}** | {exp.get('empresa')} *({exp.get('periodo')})*")
                for d in exp.get("destaques", []):
                    st.markdown(f"  - {d}")
                    
            if dados.get("projetos"):
                st.markdown("**Projetos Relevantes**")
                for proj in dados.get("projetos", []):
                    st.markdown(f"- **{proj.get('nome')}:** {proj.get('descricao')}")

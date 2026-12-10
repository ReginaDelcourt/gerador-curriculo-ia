import os
import json
import time
import streamlit as st
from google import genai
from google.genai import types
from gerador_pdf import criar_pdf_curriculo
from buscador_vagas import buscar_vagas_web, ranquear_vagas_com_gemini

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

st.set_page_config(page_title="Gerador de Currículo & Radar IA", page_icon="📄", layout="wide")

st.title("📄 Gerador de Currículo & Radar de Vagas com IA")
st.markdown("Avalie sua **aderência**, gere currículos em **PDF** otimizados para ATS e descubra novas vagas alinhadas ao seu perfil.")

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
        api_key = st.text_input(
            "Sua chave da API do Google Gemini:",
            type="password",
            placeholder="Cole sua GEMINI_API_KEY aqui...",
            help="Sua chave não é armazenada; ela é usada apenas durante esta sessão."
        )
        st.caption("Crie sua chave gratuita no [Google AI Studio](https://google.com).")
        texto_padrao, arquivo_origem = carregar_perfil_local()
        if arquivo_origem == "perfil_mestre_exemplo.md":
            st.info("ℹ️ Perfil de exemplo carregado. Cole seus dados abaixo ou envie um arquivo `.md`/`.txt`.")

    st.divider()
    st.subheader("👤 Perfil Base")
    
    arquivo_upload = st.file_uploader("Enviar perfil (.md ou .txt):", type=["md", "txt"])
    if arquivo_upload is not None:
        texto_padrao = arquivo_upload.read().decode("utf-8")

    perfil_mestre = st.text_area(
        "Conteúdo do Perfil Mestre:",
        value=texto_padrao,
        height=280,
        help="Base de dados completa da sua trajetória usada pela IA."
    )

# Inicializa estados da sessão
for chave, valor_padrao in {
    "resultado_completo": None,
    "exibir_curriculo": False,
    "idioma_gerado": "Português",
    "vaga_salva": "",
    "mensagem_recrutador": None,
    "texto_sobre_voce": None,
    "vagas_encontradas": None
}.items():
    if chave not in st.session_state:
        st.session_state[chave] = valor_padrao

# Função genérica de chamada com retry e fallback entre modelos
def executar_gemini(client, prompt, formato_json=True, temperatura=0.2, rapido=False):
    modelos_disponiveis = ["gemini-3.5-flash-lite",
        "gemini-3-flash-preview",
        "gemini-2.5-pro",]
       
    config_params = {"temperature": temperatura}
    if formato_json:
        config_params["response_mime_type"] = "application/json"
    if rapido:
        config_params["max_output_tokens"] = 700

    ultimo_erro = ""
    for modelo in modelos_disponiveis:
        for _ in range(2):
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
                    time.sleep(1.2)
                    continue
                else:
                    break
    raise RuntimeError(f"Servidores ocupados. Detalhe: {ultimo_erro}")

def analisar_e_gerar_tudo(client, perfil, vaga, idioma):
    prompt = f"""
    Você é um auditor técnico rigoroso de currículos e sistemas ATS.
    Sua prioridade absoluta é a VERACIDADE FACTUAL. Inventar ou exagerar qualquer dado invalida a resposta.

    PASSO 1 — EXTRAÇÃO FACTUAL (antes de escrever qualquer texto):
    Leia o PERFIL MESTRE e identifique:
    - Tempo total de carreira e em quais áreas exatas ele foi construído (ex: gestão de projetos, engenharia ambiental, pesquisa).
    - Tempo real e experiências concretas especificamente em Dados / Analytics / IA.
    - Quais requisitos da VAGA ALVO NÃO existem no PERFIL MESTRE (ex: IT/OT, SAP, etc.).

    PASSO 2 — TRIAGEM DE ADERÊNCIA (0 a 100):
    Calcule o score real sem inflar notas (Requisitos/Stack 50%, Experiência/Projetos 30%, Negócio/Senioridade 20%).

    PASSO 3 — CURRÍCULO PERSONALIZADO ({idioma}):
    Regras inegociáveis:
    1. PROIBIDO dizer "mais de 15 anos de experiência em dados / engenharia de dados / arquitetura de soluções / integração de sistemas". Se mencionar os 15 anos, deixe explícito que são em **gestão de projetos, engenharia e sustentabilidade**, enquanto a atuação em **Ciência/Engenharia de Dados e Analytics** é a etapa mais recente da carreira.
    2. PROIBIDO mencionar termos da vaga que NÃO estão no PERFIL MESTRE (ex: nunca escreva "IT/OT", "arquitetura de plataforma" ou ferramentas ausentes do perfil).
    3. Use apenas verbos, tecnologias e resultados comprovados no PERFIL MESTRE.
    4. Mantenha todas as experiências profissionais relevantes e intermediárias em ordem cronológica reversa (3-4 tópicos para as aderentes; 1 tópico de 1 linha para as intermediárias menos aderentes).

    Retorne APENAS um JSON válido com esta estrutura exata:
    {{
      "auditoria_factual": {{
        "anos_carreira_geral_area": "Ex: +15 anos em gestão de projetos, engenharia ambiental e sustentabilidade",
        "experiencia_real_dados": "Resumo fiel do tempo e atuação real em dados",
        "termos_da_vaga_proibidos_no_cv": ["Lista de termos pedidos na vaga que o candidato NÃO tem"]
      }},
      "analise": {{
        "score": 72,
        "justificativa": "Resumo honesto de 2 linhas.",
        "pontos_fortes": ["Ponto forte real 1", "Ponto forte real 2"],
        "lacunas": ["Lacuna real 1", "Lacuna real 2"]
      }},
      "curriculo": {{
        "cabecalho": {{
          "nome": "Nome Completo",
          "titulo_alvo": "Título fiel ao perfil real",
          "contato": "Cidade, Estado | Telefone | E-mail",
          "links": "LinkedIn | GitHub/Portfólio"
        }},
        "resumo": "Parágrafo de 3 a 4 linhas 100% fiel aos fatos auditados no Passo 1.",
        "habilidades": [
          {{"categoria": "Categoria", "itens": "Ferramentas reais do perfil"}}
        ],
        "experiencias": [
          {{
            "cargo": "Nome do Cargo",
            "empresa": "Nome da Empresa",
            "periodo": "MM/AAAA - MM/AAAA",
            "destaques": [
              "Verbo de ação + tarefa real + resultado/ferramenta."
            ]
          }}
        ],
        "projetos": [
          {{
            "nome": "Nome do Projeto",
            "descricao": "Resumo fiel do projeto."
          }}
        ],
        "formacao": [
          "Curso - Instituição (Ano)"
        ],
        "certificacoes": [
          "Certificação - Instituição (Ano)"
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
        resultado, modelo_usado = executar_gemini(client, prompt, formato_json=True, temperatura=0.0, rapido=False)
    
    # Trava determinística em Python contra transferência dos 15 anos para Engenharia/Arquitetura de Dados
    curriculo = resultado.get("curriculo", {})
    resumo_gerado = curriculo.get("resumo", "")
    padroes_proibidos = [
        "15 anos de experiência em engenharia",
        "15 anos de experiência em arquitetura",
        "15 anos de experiência em dados",
        "15 anos de experiência na engenharia",
    ]
    for padrao in padroes_proibidos:
        if padrao in resumo_gerado.lower():
            resumo_gerado = resumo_gerado.replace(
                "15 anos de experiência",
                "15 anos de experiência em gestão de projetos, engenharia e análise operacional, com atuação recente em"
            )
    curriculo["resumo"] = resumo_gerado
    return resultado, modelo_usado

    return executar_gemini(client, prompt, formato_json=True, temperatura=0.0, rapido=False)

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
    - VERACIDADE ESTRITA: Não transfira os anos totais de carreira para a área de dados/tecnologia e nunca mencione tecnologias, sistemas (como IT/OT) ou domínios da VAGA ALVO que não estejam comprovados no PERFIL MESTRE. Valorize a trajetória real e a transição/evolução para dados.
    - Retorne apenas o texto pronto para colar no formulário, sem títulos ou comentários extras.


    ---
    PERFIL MESTRE:
    {perfil}

    ---
    VAGA ALVO:
    {vaga}
    """
    return executar_gemini(client, prompt, formato_json=False, temperatura=0.35, rapido=True)

# --- ABAS PRINCIPAIS ---
aba_curriculo, aba_radar = st.tabs([
    "📄 1. Gerar Currículo & Candidatura",
    "🔎 2. Radar de Vagas Aderentes"
])

# ==============================================================================
# ABA 1: GERADOR DE CURRÍCULO E MATERIAIS DE CANDIDATURA
# ==============================================================================
with aba_curriculo:
    col1, col2 = st.columns([1, 1])

    with col1:
        st.subheader("1. Descrição da Vaga")
        descricao_vaga = st.text_area(
            "Cole aqui os requisitos, responsabilidades e descrição completa da vaga:",
            height=350,
            placeholder="Ex: Buscamos Analista de Dados Pleno/Sênior com experiência em SQL, Python, Power BI..."
        )

        idioma_saida = st.selectbox("Idioma de saída:", ["Português", "Inglês"])

        analisar_btn = st.button("🔍 Analisar Aderência e Gerar", type="primary", use_container_width=True)

    with col2:
        st.subheader("2. Diagnóstico e Materiais da Candidatura")

        if analisar_btn:
            if not api_key:
                st.error("Por favor, informe sua chave da API do Gemini na barra lateral.")
            elif not perfil_mestre.strip():
                st.error("Por favor, carregue ou cole seu Perfil Mestre na barra lateral.")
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

                if st.session_state.mensagem_recrutador:
                    st.markdown("**✉️ Mensagem / E-mail para Recrutador (clique no ícone à direita para copiar):**")
                    st.code(st.session_state.mensagem_recrutador, language=None)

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

# ==============================================================================
# ABA 2: RADAR INTELIGENTE DE VAGAS
# ==============================================================================
with aba_radar:
    st.subheader("🔎 Radar Inteligente de Vagas (Últimos 7 Dias)")
    st.markdown("Busca vagas recentes em plataformas como **LinkedIn, Gupy, Sólides, Greenhouse, Vagas.com** e portais corporativos (**Radix, Vale**, etc.), ranqueando automaticamente pelo seu Perfil Mestre.")

    col_f1, col_f2, col_f3 = st.columns([2, 1, 1])
    with col_f1:
        cargos_input = st.text_input(
            "Cargos / Palavras-chave (separados por vírgula):",
            value="Analista de Dados, Engenheiro de Dados, Especialista ESG Dados, Analytics"
        )
    with col_f2:
        modelo_trabalho = st.selectbox("Modalidade:", ["Remoto", "Híbrido", "Presencial", "Todos"])
    with col_f3:
        localidade_input = st.text_input(
            "Cidade / Estado (para Híbrido/Presencial):",
            value="Rio de Janeiro"
        )

    empresas_input = st.text_input(
        "Empresas-Alvo para busca dedicada (separadas por vírgula):",
        value="Radix, Vale, Petrobras, Engie, Eneva"
    )

    preferencias_extras = st.text_input(
        "Filtros ou preferências extras para a IA priorizar (opcional):",
        placeholder="Ex: Priorizar vagas sênior, setor de energia, sustentabilidade ou Python/Power BI"
    )

    if st.button("🚀 Buscar e Ranquear Vagas Agora", type="primary", use_container_width=True):
        if not api_key:
            st.error("Informe sua chave da API do Gemini na barra lateral.")
        elif not perfil_mestre.strip():
            st.error("Carregue seu Perfil Mestre na barra lateral.")
        else:
            lista_cargos = [c.strip() for c in cargos_input.split(",") if c.strip()]
            lista_empresas = [e.strip() for e in empresas_input.split(",") if e.strip()]
            with st.spinner("Buscando vagas na web (LinkedIn, Gupy, Sólides, Vale, Radix...) e avaliando aderência..."):
                try:
                    brutas = buscar_vagas_web(
                        lista_cargos,
                        modelo_trabalho=modelo_trabalho,
                        localidade=localidade_input,
                        empresas_alvo=lista_empresas
                    )
                    ranqueadas = ranquear_vagas_com_gemini(api_key, perfil_mestre, brutas, preferencias_extras)
                    st.session_state.vagas_encontradas = ranqueadas
                except Exception as e:
                    st.error(f"Erro na busca: {e}")

    if st.session_state.vagas_encontradas is not None:
        vagas = st.session_state.vagas_encontradas
        if len(vagas) == 0:
            st.warning("Nenhuma vaga aberta nos últimos 7 dias encontrada com esses filtros. Tente mudar a modalidade para 'Todos' ou ampliar os cargos.")
        else:
            st.success(f"✅ {len(vagas)} vagas recentes encontradas e ranqueadas!")
            for v in vagas:
                score_v = v.get("score", 0)
                dias_aberta = v.get("dias_aberta", "Últimos 7 dias")
                cor_badge = "🟢" if score_v > 75 else ("🟡" if score_v >= 55 else "⚪")
                with st.container(border=True):
                    c1, c2 = st.columns([4, 1])
                    with c1:
                        st.markdown(f"### {cor_badge} {v.get('cargo', 'Vaga')} — *{v.get('empresa', '')}*")
                        st.write(v.get("motivo_match", ""))
                        st.caption(f"🕒 Aberta: **{dias_aberta}**")
                    with c2:
                        st.metric("Aderência", f"{score_v}%")
                        if v.get("link"):
                            st.link_button("🔗 Abrir Vaga", v["link"], use_container_width=True)

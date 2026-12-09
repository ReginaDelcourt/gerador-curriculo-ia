import json
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from google import genai
from google.genai import types


def buscar_vagas_web(cargos_chave, modelo_trabalho="Remoto", limite_por_busca=12):
    """
    Busca vagas abertas na web via Google News RSS direcionado para plataformas de recrutamento
    (Gupy, LinkedIn, Greenhouse, Lever, Vagas, Glassdoor) sem precisar de chaves de busca extras.
    """
    vagas_brutas = []
    links_vistos = set()

    # Plataformas de vagas mais comuns no Brasil e exterior
    plataformas = "(site:gupy.io OR site:https://linkedin.com OR site:greenhouse.io OR site:lever.co OR site:vagas.com.br)"
    filtro_modelo = f'"{modelo_trabalho}"' if modelo_trabalho and modelo_trabalho != "Todos" else ""

    for cargo in cargos_chave:
        cargo_limpo = cargo.strip()
        if not cargo_limpo:
            continue

        query = f'"{cargo_limpo}" {filtro_modelo} {plataformas}'.strip()
        query_encoded = urllib.parse.quote(query)
        url = f"https://google.com{query_encoded}&hl=pt-BR&gl=BR&ceid=BR:pt-419"

        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0 (compatible; JobMatcherBot/1.0)"}
            )
            with urllib.request.urlopen(req, timeout=8) as response:
                xml_data = response.read()

            root = ET.fromstring(xml_data)
            items = root.findall(".//item")[:limite_por_busca]

            for item in items:
                titulo = item.findtext("title", "").strip()
                link = item.findtext("link", "").strip()
                pub_date = item.findtext("pubDate", "").strip()
                fonte = item.findtext("source", "").strip()

                if link and link not in links_vistos:
                    links_vistos.add(link)
                    vagas_brutas.append({
                        "titulo": titulo,
                        "link": link,
                        "data_publicacao": pub_date,
                        "fonte": fonte,
                        "termo_busca": cargo_limpo
                    })
        except Exception:
            # Se uma consulta falhar por timeout, continua para o próximo cargo
            continue

    return vagas_brutas


def ranquear_vagas_com_gemini(api_key, perfil_mestre, vagas_brutas, preferencias_extras=""):
    """
    Usa o Gemini para filtrar, classificar e ranquear as vagas encontradas de acordo com o Perfil Mestre.
    """
    if not vagas_brutas:
        return []

    client = genai.Client(api_key=api_key)
    modelos = ["gemini-3.5-flash-lite", "gemini-3.8-flash"]

    prompt = f"""
    Você é um headhunter técnico especializado em Dados, Analytics, Engenharia e Sustentabilidade (ESG).
    Analise a lista de VAGAS ENCONTRADAS abaixo e compare cada uma com o PERFIL MESTRE do candidato.

    Preferências adicionais do candidato: {preferencias_extras or "Nenhuma especificada."}

    Tarefas:
    1. Descarte links que claramente NÃO sejam vagas de emprego (ex: artigos de blog, notícias genéricas, cursos).
    2. Para cada vaga válida, calcule um índice de aderência (score de 0 a 100) baseado no título, empresa/fonte e aderência ao PERFIL MESTRE.
    3. Extraia o nome limpo do cargo e da empresa (se identificável no título).
    4. Escreva uma justificativa curta (1 frase) explicando por que a vaga combina com o perfil.
    5. Retorne as vagas ordenadas do maior score para o menor score (máximo 15 melhores).

    Retorne APENAS um JSON válido com esta estrutura exata:
    {{
      "vagas_ranqueadas": [
        {{
          "cargo": "Nome limpo da vaga",
          "empresa": "Nome da empresa ou plataforma",
          "score": 88,
          "motivo_match": "Resumo de 1 linha conectando a vaga ao perfil.",
          "data_publicacao": "Data original informada",
          "link": "URL exata da vaga"
        }}
      ]
    }}

    ---
    PERFIL MESTRE:
    {perfil_mestre[:6000]}

    ---
    VAGAS ENCONTRADAS:
    {json.dumps(vagas_brutas, ensure_ascii=False)}
    """

    ultimo_erro = ""
    for modelo in modelos:
        for _ in range(2):
            try:
                response = client.models.generate_content(
                    model=modelo,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=0.2,
                        response_mime_type="application/json"
                    )
                )
                resultado = json.loads(response.text)
                return resultado.get("vagas_ranqueadas", [])
            except Exception as e:
                ultimo_erro = str(e)
                if any(cod in ultimo_erro for cod in ["503", "UNAVAILABLE", "429"]):
                    time.sleep(1.5)
                    continue
                else:
                    break

    raise RuntimeError(f"Erro ao ranquear vagas com Gemini: {ultimo_erro}")

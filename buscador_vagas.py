import json
import re
import time
import urllib.parse
import urllib.request
from google import genai
from google.genai import types

def _get_json(url, timeout=8):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))

def _buscar_apis_publicas(cargos_chave):
    """Consulta APIs públicas gratuitas de vagas (Remotive e Arbeitnow)."""
    vagas = []
    termos_lower = [c.lower() for c in cargos_chave]
    palavras_chave = set()
    for t in termos_lower:
        palavras_chave.update([p for p in t.split() if len(p) > 2])

    # 1. API Remotive (Vagas Remotas Globais / Tech & Dados)
    for termo in cargos_chave[:3]:
        try:
            q = urllib.parse.quote(termo)
            data = _get_json(f"https://remotive.com{q}&limit=10")
            for job in data.get("jobs", []):
                vagas.append({
                    "titulo": f"{job.get('title', '')} - {job.get('company_name', '')}",
                    "link": job.get("url", ""),
                    "data_publicacao": job.get("publication_date", "")[:10],
                    "fonte": f"Remotive ({job.get('candidate_required_location', 'Remoto')})",
                    "descricao_curta": re.sub(r"<[^>]+>", " ", job.get("description", ""))[:350]
                })
        except Exception:
            continue

    # 2. API Arbeitnow (Vagas Tech / Dados / Europa & Remoto)
    try:
        data = _get_json("https://arbeitnow.com")
        for job in data.get("data", [])[:60]:
            titulo_job = job.get("title", "")
            tags = " ".join(job.get("tags", []))
            texto_busca = f"{titulo_job} {tags}".lower()
            if any(p in texto_busca for p in palavras_chave):
                vagas.append({
                    "titulo": f"{titulo_job} - {job.get('company_name', '')}",
                    "link": job.get("url", ""),
                    "data_publicacao": "Recente",
                    "fonte": f"Arbeitnow ({job.get('location', 'Remoto')})",
                    "descricao_curta": re.sub(r"<[^>]+>", " ", job.get("description", ""))[:350]
                })
    except Exception:
        pass

    return vagas

def _buscar_portais_brasil(cargos_chave, modelo_trabalho):
    """Busca vagas indexadas no Brasil (Gupy, LinkedIn, Greenhouse, Vagas.com) via DuckDuckGo Lite."""
    vagas = []
    filtro_mod = modelo_trabalho if modelo_trabalho and modelo_trabalho != "Todos" else ""

    for cargo in cargos_chave[:4]:
        query = f'{cargo} {filtro_mod} (site:gupy.io OR site:https://linkedin.com OR site:vagas.com.br OR site:greenhouse.io)'
        data = urllib.parse.urlencode({"q": query}).encode("utf-8")
        req = urllib.request.Request(
            "https://duckduckgo.com",
            data=data,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Content-Type": "application/x-www-form-urlencoded"
            }
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                html = resp.read().decode("utf-8", errors="ignore")

            # Extrai links e títulos dos resultados do DuckDuckGo Lite
            links = re.findall(r'<a[^>]+class="result-link"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', html, re.S)
            snippets = re.findall(r'<td[^>]+class="result-snippet"[^>]*>(.*?)</td>', html, re.S)

            for idx, (href, raw_title) in enumerate(links[:8]):
                titulo_limpo = re.sub(r"<[^>]+>", "", raw_title).strip()
                snippet_limpo = re.sub(r"<[^>]+>", "", snippets[idx]).strip() if idx < len(snippets) else ""

                # Limpa redirecionamento do DuckDuckGo se houver
                if "uddg=" in href:
                    parsed = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
                    href = parsed.get("uddg", [href])[0]

                if href.startswith("http") and titulo_limpo:
                    vagas.append({
                        "titulo": titulo_limpo,
                        "link": href,
                        "data_publicacao": "Ativa na web",
                        "fonte": "Portal Brasil / Web",
                        "descricao_curta": snippet_limpo[:350]
                    })
            time.sleep(0.5)
        except Exception:
            continue

    return vagas

def buscar_vagas_web(cargos_chave, modelo_trabalho="Remoto", limite_por_busca=12):
    """Combina vagas do Brasil (Gupy, LinkedIn, Vagas) e vagas internacionais remotas."""
    todas = []
    links_vistos = set()

    resultados_br = _buscar_portais_brasil(cargos_chave, modelo_trabalho)
    resultados_global = _buscar_apis_publicas(cargos_chave) if modelo_trabalho in ["Remoto", "Todos"] else []

    for item in resultados_br + resultados_global:
        link = item.get("link", "")
        if link and link not in links_vistos:
            links_vistos.add(link)
            todas.append(item)

    return todas[:35]

def ranquear_vagas_com_gemini(api_key, perfil_mestre, vagas_brutas, preferencias_extras=""):
    """Usa o Gemini para filtrar, classificar e ranquear as vagas encontradas de acordo com o Perfil Mestre."""
    if not vagas_brutas:
        return []

    client = genai.Client(api_key=api_key)
    modelos = ["gemini-3.5-flash-lite", "gemini-3.8-flash"]

    prompt = f"""
    Você é um headhunter técnico especializado em Dados, Analytics, Engenharia e Sustentabilidade (ESG).
    Analise a lista de VAGAS ENCONTRADAS abaixo e compare cada uma com o PERFIL MESTRE do candidato.

    Preferências adicionais do candidato: {preferencias_extras or "Nenhuma especificada."}

    Tarefas:
    1. Descarte apenas links que claramente NÃO sejam vagas de emprego (ex: páginas de login genéricas, artigos de blog).
    2. Para cada vaga válida, calcule um índice de aderência (score de 0 a 100) baseado no título, descrição/snippet e aderência ao PERFIL MESTRE.
    3. Extraia o nome limpo do cargo e da empresa/fonte.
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
          "data_publicacao": "Data ou status informado",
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

